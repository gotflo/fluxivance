"""Mémoire courte des lectures publiques : un seul calcul pour des lecteurs simultanés, aucune erreur gardée."""
import asyncio
import gzip
import json
import sys
import unittest
from unittest.mock import patch

if sys.version_info < (3, 12):
    raise unittest.SkipTest("L'API utilise l'environnement Python 3.12.")

from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse

from apps.api import main
from apps.api.cache import KNOWN, SHARED, ResponseCache, key_of


class Source:
    """Lecture simulée : compte ses appels et rend un corps numéroté."""

    def __init__(self, status=200, delay=0.02):
        self.status, self.delay, self.calls = status, delay, 0

    async def __call__(self):
        self.calls += 1
        number = self.calls
        await asyncio.sleep(self.delay)
        return StreamingResponse(iter([b"lecture ", str(number).encode()]), self.status, {"x-essai": "oui"})


class ResponseCacheTests(unittest.IsolatedAsyncioTestCase):
    async def test_simultaneous_readers_share_one_computation_until_it_expires(self):
        cache, source = ResponseCache(10), Source()
        with patch("apps.api.cache.monotonic", return_value=100):
            answers = await asyncio.gather(*(cache.serve("a", source) for _ in range(50)))
            again = await cache.serve("a", source)
        self.assertEqual({(r.status_code, r.body, r.headers["x-essai"]) for r in (*answers, again)},
                         {(200, b"lecture 1", "oui")})
        self.assertEqual(source.calls, 1)
        with patch("apps.api.cache.monotonic", return_value=171):
            self.assertEqual((await cache.serve("a", source)).body, b"lecture 2")
        self.assertEqual((await cache.serve("b", source)).body, b"lecture 3")

    async def test_errors_are_shared_with_waiting_readers_but_never_kept(self):
        cache, source = ResponseCache(10), Source(status=503)
        answers = await asyncio.gather(*(cache.serve("a", source) for _ in range(5)))
        self.assertEqual(([r.status_code for r in answers], source.calls, cache.saved), ([503] * 5, 1, {}))
        await cache.serve("a", source)
        self.assertEqual(source.calls, 2)

    async def test_interrupted_reader_does_not_block_the_others(self):
        cache, source = ResponseCache(10), Source()
        first = asyncio.create_task(cache.serve("a", source))
        await asyncio.sleep(0)
        others = [asyncio.create_task(cache.serve("a", source)) for _ in range(3)]
        await asyncio.sleep(0)
        others[0].cancel()
        first.cancel()
        done = await asyncio.gather(first, *others, return_exceptions=True)
        self.assertTrue(all(isinstance(d, asyncio.CancelledError) for d in done[:2]))
        self.assertEqual([d.status_code for d in done[2:]], [200, 200])
        self.assertEqual(cache.pending, {})

    async def test_large_answer_is_compressed_once_and_only_for_those_who_accept_it(self):
        async def compute():
            return StreamingResponse(iter([b"prevision " * 1_000]), 200, {"content-length": "10000"})

        cache = ResponseCache(10)
        with patch("apps.api.cache.gzip.compress", wraps=gzip.compress) as compress:
            answers = await asyncio.gather(*(cache.serve("a", compute, gzipped=i % 2 == 0) for i in range(10)))
        self.assertEqual(compress.call_count, 1)
        for i, answer in enumerate(answers):
            self.assertEqual(answer.headers.get("content-encoding"), "gzip" if i % 2 == 0 else None)
            self.assertEqual(answer.headers["content-length"], str(len(answer.body)))
            self.assertEqual(answer.headers["vary"], "Accept-Encoding")
            body = gzip.decompress(answer.body) if i % 2 == 0 else answer.body
            self.assertEqual(body, b"prevision " * 1_000)

    async def test_previous_answer_is_served_while_one_task_recomputes(self):
        cache, source = ResponseCache(10, grace=60), Source()
        with patch("apps.api.cache.monotonic", return_value=100):
            await cache.serve("a", source)
        with patch("apps.api.cache.monotonic", return_value=150):
            answers = await asyncio.gather(*(cache.serve("a", source) for _ in range(50)))
            self.assertEqual({a.body for a in answers}, {b"lecture 1"})
            await cache.pending["a", None]
            self.assertEqual((await cache.serve("a", source)).body, b"lecture 2")
        self.assertEqual(source.calls, 2)
        # Au-delà de la minute, l'ancienne réponse n'est plus montrée : le lecteur attend la nouvelle.
        with patch("apps.api.cache.monotonic", return_value=221):
            self.assertEqual((await cache.serve("a", source)).body, b"lecture 3")

    async def test_un_nouveau_releve_ecarte_les_reponses_d_avant(self):
        cache, source = ResponseCache(10, grace=60), Source()
        cache.follow("14 h 50")
        self.assertEqual((await cache.serve("a", source)).body, b"lecture 1")
        cache.follow("15 h 50")
        self.assertEqual((await cache.serve("a", source)).body, b"lecture 2")

    async def test_failed_recomputation_keeps_the_previous_answer_for_a_minute_only(self):
        cache, source = ResponseCache(10, grace=60), Source()

        async def broken():
            raise OSError("base injoignable")

        with patch("apps.api.cache.monotonic", return_value=100):
            await cache.serve("a", source)
        source.status = 503
        with patch("apps.api.cache.monotonic", return_value=150), self.assertLogs("fluxivance.api", "ERROR"):
            for compute in (source, broken):
                self.assertEqual((await cache.serve("a", compute)).status_code, 200)
                await asyncio.wait([cache.pending["a", None]])
        with patch("apps.api.cache.monotonic", return_value=171):
            self.assertEqual((await cache.serve("a", source)).status_code, 503)
            with self.assertRaises(OSError), self.assertLogs("fluxivance.api", "ERROR"):
                await cache.serve("a", broken)
        self.assertEqual(cache.pending, {})

    async def test_very_long_answer_is_given_but_not_kept(self):
        async def compute():
            return StreamingResponse(iter([b"x" * 1_000_001]), 200)

        cache = ResponseCache(10)
        self.assertEqual(len((await cache.serve("a", compute)).body), 1_000_001)
        self.assertEqual(cache.saved, {})

    async def test_memory_is_bounded_and_the_oldest_answer_leaves_first(self):
        cache, source = ResponseCache(10, max_bytes=20), Source(delay=0)
        for second, key in enumerate("abcd"):
            with patch("apps.api.cache.monotonic", return_value=100 + second):
                await cache.serve(key, source)
        self.assertEqual(sorted(key for key, _ in cache.saved), ["c", "d"])
        cache = ResponseCache(10, max_bytes=5)
        await cache.serve("a", source)
        self.assertEqual(cache.saved, {})


class SharedPathTests(unittest.TestCase):
    def test_only_anonymous_reads_are_shared(self):
        for path in ("territories", "sites", "sites/51218394/latest", "sites/51218394/forecasts", "engine", "context",
                     "validation/metrics", "archive/coverage", "health/collections"):
            self.assertIsNotNone(SHARED.fullmatch("/api/v1/" + path), path)
        for path in ("health", "admin/jobs", "admin/overview", "assistant/query", "reports/export"):
            self.assertIsNone(SHARED.fullmatch("/api/v1/" + path), path)

    def test_service_reuses_a_read_and_separates_parameters(self):
        with patch.object(main, "cache", ResponseCache(10)), TestClient(main.app) as client:
            first = client.get("/api/v1/sources")
            with patch.object(main, "source_registry", side_effect=AssertionError("lecture inattendue")):
                second = client.get("/api/v1/sources")
                self.assertEqual(client.get("/api/v1/sources?x=1&_=99").json(), first.json())
            self.assertEqual((first.status_code, first.json()), (second.status_code, second.json()))
            self.assertEqual(second.headers["content-type"], "application/json")
            self.assertEqual(len(main.cache.saved), 1)
            client.get("/api/v1/sources?limit=1")
            self.assertEqual(len(main.cache.saved), 2)

    def test_same_read_has_one_key_whatever_the_order(self):
        def key(query):
            return key_of(Request({"type": "http", "path": "/api/v1/sites", "query_string": query, "headers": []}))
        self.assertEqual(key(b"metric=a&site=b"), key(b"x=1&site=b&metric=a"))
        self.assertNotEqual(key(b"metric=a"), key(b"metric=b"))
        self.assertNotEqual(key(b"metric=a&metric=b"), key(b"metric=b&metric=a"))
        self.assertNotEqual(key(b"site="), key(b""))

    def test_crafted_address_cannot_change_what_others_read(self):
        """« metric=a#&metric=b » a déjà fait servir les chiffres de b à ceux qui demandaient a."""
        async def route(scope, receive, send):
            asked = Request(scope).query_params
            await JSONResponse({"metric": asked.get("metric"), "path": scope["path"]})(scope, receive, send)

        async def read(api, path, query):
            answer = []

            async def receive():
                return {"type": "http.request", "body": b"", "more_body": False}

            async def send(message):
                answer.append(message)

            await api({"type": "http", "method": "GET", "path": path, "query_string": query, "headers": [], "scheme": "http",
                       "client": ("203.0.113.7", 1), "server": ("api", 80)}, receive, send)
            return answer[0]["status"], json.loads(answer[1]["body"])

        async def scenario():
            api, page = main.Observe(route), "/api/v1/sites/1/forecasts"
            for crafted in (b"metric=a#&metric=b", b"metric=a%23&metric=b", b"metric=a&metric=b", b"metric=a;metric=b"):
                await read(api, page, crafted)
                self.assertEqual(await read(api, page, b"metric=a"), (200, {"metric": "a", "path": page}), crafted)
            for ending in ("\n", "\r", "\t", "\x00", "\x7f"):
                self.assertEqual((await read(api, page + ending, b""))[0], 404)
                self.assertEqual((await read(api, page[:15] + ending + page[15:], b""))[0], 404)
            self.assertEqual((await read(api, page, b""))[1]["path"], page)

        with patch.object(main, "cache", ResponseCache(10)):
            asyncio.run(scenario())

    def test_every_parameter_of_a_shared_read_is_known(self):
        """Un paramètre oublié dans KNOWN ferait servir la réponse d'une autre question."""
        paths = main.app.openapi()["paths"]
        used = {p["name"] for path, item in paths.items() if SHARED.fullmatch(path.replace("{", "").replace("}", ""))
                for p in item.get("get", {}).get("parameters", []) if p["in"] == "query"}
        self.assertTrue(used)
        self.assertEqual(used - KNOWN, set())

    def test_shared_reads_keep_their_errors_and_their_log_line(self):
        with patch.object(main, "cache", ResponseCache(10)), TestClient(main.app) as client:
            with self.assertLogs("fluxivance.api", "INFO") as journal:
                self.assertEqual(client.get("/api/v1/sites/inconnu/chemin").status_code, 404)
                self.assertEqual(client.get("/api/v1/sources").status_code, 200)
            self.assertEqual([json.loads(r.getMessage())["status"] for r in journal.records], [404, 200])
            self.assertEqual([key[0][0] for key in main.cache.saved], ["/api/v1/sources"])


if __name__ == "__main__":
    unittest.main()
