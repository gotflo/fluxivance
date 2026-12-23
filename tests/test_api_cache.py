"""Mémoire courte des lectures publiques : un seul calcul pour des lecteurs simultanés, aucune erreur gardée."""
import asyncio
import gzip
import sys
import unittest
from unittest.mock import patch

if sys.version_info < (3, 12):
    raise unittest.SkipTest("L'API utilise l'environnement Python 3.12.")

from fastapi.testclient import TestClient
from starlette.responses import StreamingResponse

from apps.api import main
from apps.api.cache import SHARED, ResponseCache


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
        with patch("apps.api.cache.monotonic", return_value=111):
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

    async def test_memory_is_bounded(self):
        cache, source = ResponseCache(10, max_bytes=20), Source(delay=0)
        for key in "abcd":
            await cache.serve(key, source)
        self.assertEqual(sorted(cache.saved), ["a", "b"])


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
            self.assertEqual((first.status_code, first.json()), (second.status_code, second.json()))
            self.assertEqual(second.headers["content-type"], "application/json")
            client.get("/api/v1/sources?x=1")
            self.assertEqual(len(main.cache.saved), 2)


if __name__ == "__main__":
    unittest.main()
