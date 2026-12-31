"""Limite de lectures par visiteur : comptage, oubli, adresses inventées, coût des calculs et file d'attente."""
import asyncio
import random
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

if sys.version_info < (3, 12):
    raise unittest.SkipTest("L'API utilise l'environnement Python 3.12.")

import yaml
from fastapi.testclient import TestClient
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse

from apps.api import main
from apps.api.cache import ResponseCache
from apps.api.limits import Queue, RateLimiter, Together, cost, networks, visitor
from services.agent import routes as assistant

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = yaml.safe_load((ROOT/"infra/compose.yaml").read_text(encoding="utf-8"))
DOCKER = networks(COMPOSE["services"]["api"]["environment"]["FLUXIVANCE_TRUSTED_PROXIES"])
PROXY, ALICE, BOB = "172.19.0.4", "203.0.113.7", "198.51.100.20"


class Clock:
    def __init__(self):
        self.now = 1_000.0

    def __call__(self):
        return self.now


class Peer:
    """Le strict nécessaire d'une requête : l'adresse de la connexion et les en-têtes."""

    def __init__(self, host, *announced):
        self.client = type("Client", (), {"host": host})() if host else None
        self.headers = Headers(raw=[(b"x-forwarded-for", a.encode()) for a in announced])


class CountingTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()

    def limiter(self, per_minute):
        return RateLimiter(per_minute, self.clock)

    def test_each_visitor_has_its_own_count(self):
        limiter = self.limiter(5)
        self.assertEqual([limiter.allow(ALICE)[0] for _ in range(7)], [True]*5+[False]*2)
        self.assertEqual([limiter.allow(BOB)[0] for _ in range(6)], [True]*5+[False])

    def test_announced_wait_is_enough_and_not_exaggerated(self):
        draw = random.Random(20261229)
        for _ in range(300):
            limiter, refused = self.limiter(draw.choice((1, 2, 7, 60, 600))), None
            for _ in range(2_000):
                self.clock.now += draw.random()*0.4
                allowed, wait = limiter.allow(ALICE)
                if not allowed:
                    refused = self.clock.now
                    break
            if refused is None:
                continue
            self.assertGreaterEqual(wait, 1)
            self.assertLessEqual(wait, 120)
            if wait > 2:
                self.clock.now = refused+wait-2
                self.assertFalse(limiter.allow(ALICE)[0])
            self.clock.now = refused+wait
            self.assertTrue(limiter.allow(ALICE)[0])

    def test_insisting_visitor_stays_at_the_rate(self):
        limiter, accepted = self.limiter(60), 0
        for _ in range(6_000):
            accepted += limiter.allow(ALICE)[0]
            self.clock.now += 0.1
        self.assertGreaterEqual(accepted, 60*9)
        self.assertLessEqual(accepted, 60*11)

    def test_visitors_who_leave_are_forgotten(self):
        limiter = self.limiter(600)
        for n in range(50_000):
            limiter.allow(f"visiteur-{n}")
        self.clock.now += 61
        limiter.allow(ALICE)
        self.clock.now += 60
        limiter.allow(ALICE)
        self.assertEqual(set(limiter.current) | set(limiter.previous), {ALICE})

    def test_long_silence_clears_everything(self):
        limiter = self.limiter(2)
        for _ in range(3):
            limiter.allow(ALICE)
        self.clock.now += 3_600.5
        self.assertEqual([limiter.allow(ALICE)[0] for _ in range(3)], [True, True, False])

    def test_heavy_readings_count_for_more(self):
        limiter = self.limiter(100)
        self.assertEqual([limiter.allow(ALICE, 30)[0] for _ in range(4)], [True]*3+[False])
        self.assertEqual([limiter.allow(ALICE)[0] for _ in range(11)], [True]*10+[False])
        allowed, wait = limiter.allow(ALICE, 30)
        self.assertFalse(allowed)
        self.clock.now += wait
        self.assertTrue(limiter.allow(ALICE, 30)[0])
        self.assertTrue(self.limiter(5).allow(BOB, 60)[0])

    def test_zero_disables_the_limit(self):
        limiter = self.limiter(0)
        self.assertTrue(all(limiter.allow(ALICE)[0] for _ in range(2_000)))

    def test_simultaneous_readings_are_all_counted(self):
        limiter = self.limiter(500)
        with ThreadPoolExecutor(16) as pool:
            accepted = sum(pool.map(lambda _: limiter.allow(ALICE)[0], range(4_000)))
        self.assertEqual(accepted, 500)


class QueueTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_at_a_time_and_the_rest_is_refused(self):
        queue, together, peak = Queue(waiting=3), 0, 0

        async def compute():
            nonlocal together, peak
            together += 1
            peak = max(peak, together)
            await asyncio.sleep(0.01)
            together -= 1
            return "fait"

        done = await asyncio.gather(*(queue.run(compute) for _ in range(10)))
        self.assertEqual((peak, done.count("fait"), done.count(None)), (1, 4, 6))
        self.assertEqual((await queue.run(compute), queue.present), ("fait", 0))

    async def test_failure_and_long_wait_free_the_place(self):
        queue = Queue(patience=0.02)

        async def broken():
            raise RuntimeError("panne")

        async def slow():
            await asyncio.sleep(0.1)
            return "fait"

        with self.assertRaises(RuntimeError):
            await queue.run(broken)
        self.assertEqual(await asyncio.gather(queue.run(slow), queue.run(slow)), ["fait", None])
        self.assertEqual((queue.present, await queue.run(slow)), (0, "fait"))


class CostTests(unittest.TestCase):
    def test_cost_follows_the_work(self):
        metrics = "/api/v1/validation/metrics"
        self.assertEqual([cost(metrics, asked) for asked in ({}, {"metric": "a"}, {"metric": "a", "site": "b"}, {"site": ""})],
                         [60, 20, 6, 60])
        self.assertGreater(cost("/api/v1/reports/export", {}), cost("/api/v1/sites/1/history", {}))
        self.assertGreater(cost("/api/v1/sites/1/history", {}), cost("/api/v1/sites", {}))
        lists = [cost("/api/v1/sites/1/forecasts", {"limit": text}) for text in ("60", "600", "2000", "9"*40, "x", "²", "-5")]
        self.assertEqual(lists, [3, 9, 23, 3, 3, 3, 3])
        self.assertEqual([cost("/api/v1/context", asked) for asked in ({}, {"from": "2026-01-01"})], [1, 10])


class AddressTests(unittest.TestCase):
    def test_address_announced_by_our_web_server(self):
        self.assertEqual(visitor(Peer(PROXY, ALICE), DOCKER), ALICE)
        self.assertEqual(visitor(Peer("::ffff:"+PROXY, ALICE), DOCKER), ALICE)

    def test_invented_address_is_ignored_outside_our_web_server(self):
        self.assertEqual(visitor(Peer(BOB, ALICE), DOCKER), BOB)
        self.assertEqual(visitor(Peer(PROXY, ALICE), ()), PROXY)

    def test_only_the_last_address_counts(self):
        self.assertEqual(visitor(Peer(PROXY, f"8.8.8.8, 1.1.1.1, {ALICE}"), DOCKER), ALICE)
        self.assertEqual(visitor(Peer(PROXY, "8.8.8.8", ALICE), DOCKER), ALICE)

    def test_unreadable_address_falls_back_to_the_connection(self):
        for announced in ("", " ", "inconnu", "203.0.113.7:4431", "999.1.1.1", ALICE+",", "é"):
            with self.subTest(announced):
                self.assertEqual(visitor(Peer(PROXY, announced), DOCKER), PROXY)
        self.assertEqual(visitor(Peer(PROXY), DOCKER), PROXY)
        self.assertEqual(visitor(Peer("testclient", ALICE), DOCKER), "testclient")
        self.assertEqual(visitor(Peer(None), DOCKER), "unknown")

    def test_ipv6_subscriber_is_one_visitor(self):
        block = {visitor(Peer(PROXY, a), DOCKER) for a in ("2001:db8:1:2::1", "2001:db8:1:2:ffff:abcd:1:9")}
        self.assertEqual(block, {"2001:db8:1:2::/64"})
        self.assertNotIn(visitor(Peer(PROXY, "2001:db8:1:3::1"), DOCKER), block)
        self.assertEqual(visitor(Peer(PROXY, "::ffff:"+ALICE), DOCKER), ALICE)
        self.assertEqual(visitor(Peer(PROXY, "fe80::1%eth0"), DOCKER), "fe80::/64")

    def test_trusted_networks_are_private(self):
        self.assertTrue(DOCKER)
        self.assertTrue(all(n.is_private for n in DOCKER))
        self.assertEqual(networks(""), ())
        with self.assertRaises(ValueError):
            networks("partout")

    def test_web_server_replaces_the_visitor_header(self):
        """Caddy remplace X-Forwarded-For tant que personne n'est déclaré digne de confiance devant lui."""
        for name in ("Caddyfile", "Caddyfile.public"):
            text = (ROOT/"infra"/name).read_text(encoding="utf-8")
            self.assertNotIn("trusted_proxies", text)
            self.assertNotIn("X-Forwarded-For", text)


class RouteTests(unittest.TestCase):
    """Le vrai passage de l'API, avec des lectures sans base de données."""

    def setUp(self):
        for change in (patch.object(main, "limiter", RateLimiter(3)),
                       patch.object(main, "visitor", lambda request: visitor(request, DOCKER))):
            change.start()
            self.addCleanup(change.stop)
        self.api = main.Observe(PlainTextResponse("ok"))

    def read(self, peer, announced=None, path="/api/v1/essai"):
        client = TestClient(self.api, client=(peer, 40_000))
        return client.get(path, headers={"X-Forwarded-For": announced} if announced else {})

    def test_one_greedy_visitor_does_not_block_the_others(self):
        self.assertEqual([self.read(PROXY, ALICE).status_code for _ in range(5)], [200]*3+[429]*2)
        self.assertEqual(self.read(PROXY, BOB).status_code, 200)
        refusal = self.read(PROXY, ALICE)
        self.assertEqual(refusal.json()["detail"]["status"], "rate_limited")
        self.assertGreaterEqual(int(refusal.headers["retry-after"]), 1)

    def test_inventing_addresses_does_not_help(self):
        direct = [self.read(BOB, f"10.0.0.{n}").status_code for n in range(5)]
        through = [self.read(PROXY, f"10.0.0.{n}, {ALICE}").status_code for n in range(5)]
        self.assertEqual(direct, [200]*3+[429]*2)
        self.assertEqual(through, [200]*3+[429]*2)

    def test_pages_of_the_site_are_not_counted(self):
        self.assertEqual({self.read(BOB, path="/assets/index.js").status_code for _ in range(10)}, {200})

    def test_free_dates_do_not_buy_endless_calculations(self):
        with patch.object(main, "limiter", RateLimiter(600)), patch.object(main, "cache", ResponseCache(10)):
            varied = [self.read(PROXY, ALICE, f"/api/v1/validation/metrics?from=2026-01-01T00:00:{n:02}Z").status_code
                      for n in range(20)]
            same = [self.read(PROXY, BOB, "/api/v1/validation/metrics").status_code for _ in range(100)]
        self.assertEqual(varied, [200]*10+[429]*10)
        self.assertEqual(set(same), {200})

    def test_visitor_who_hangs_up_still_occupies_its_place(self):
        async def scenario():
            started, release, codes = 0, asyncio.Event(), []

            async def route(scope, receive, send):
                nonlocal started
                started += 1
                await release.wait()
                await PlainTextResponse("ok")(scope, receive, send)

            async def read(peer):
                async def receive():
                    return {"type": "http.disconnect"}

                async def send(message):
                    if message["type"] == "http.response.start":
                        codes.append(message["status"])

                await api({"type": "http", "method": "GET", "path": "/api/v1/health", "query_string": b"", "headers": [],
                           "scheme": "http", "client": (peer, 1), "server": ("api", 80)}, receive, send)

            api = main.Observe(route)
            waiting = [asyncio.create_task(read(BOB)) for _ in range(5)]
            await asyncio.sleep(0.01)
            self.assertEqual((started, codes), (3, [429, 429]))
            other = asyncio.create_task(read(ALICE))
            await asyncio.sleep(0.01)
            self.assertEqual(started, 4)
            release.set()
            await asyncio.gather(*waiting, other)
            self.assertEqual(sorted(codes), [200]*4+[429]*2)

        with patch.object(main, "limiter", RateLimiter(600)), patch.object(main, "together", Together(3)):
            asyncio.run(scenario())
            self.assertEqual(dict(main.together.present), {})

    def test_full_queue_answers_come_back_later(self):
        with patch.object(main, "limiter", RateLimiter(600)), patch.object(main, "calculations", Queue(waiting=-1)):
            for path in ("/api/v1/reports/export", "/api/v1/validation/metrics"):
                answer = self.read(PROXY, ALICE, path)
                self.assertEqual((answer.status_code, answer.json()["detail"]["status"]), (503, "busy"))
                self.assertEqual(answer.headers["retry-after"], "5")
            self.assertEqual(self.read(PROXY, ALICE, "/api/v1/sites").status_code, 200)

    def test_address_is_never_written_to_the_log(self):
        with self.assertLogs("fluxivance.api", "INFO") as journal:
            self.read(PROXY, ALICE)
        self.assertNotIn(ALICE, "".join(journal.output))


class AssistantTests(unittest.TestCase):
    PATH = "/api/v1/assistant/query"

    def setUp(self):
        change = patch.object(main, "limiter", RateLimiter(600))
        change.start()
        self.addCleanup(change.stop)

    def test_huge_question_is_refused_before_being_read(self):
        read = 0

        def flood():
            nonlocal read
            for _ in range(1_000):
                read += 1
                yield b"x"*4_000

        with TestClient(main.app) as client:
            self.assertEqual(client.post(self.PATH, content=b"x"*16_001).status_code, 413)
            self.assertEqual(client.post(self.PATH, json={"question": "x"*801}).status_code, 422)

        async def announced_nowhere():
            chunks, answer = flood(), []

            async def receive():
                return {"type": "http.request", "body": next(chunks), "more_body": True}

            async def send(message):
                answer.append(message)

            scope = {"type": "http", "method": "POST", "path": self.PATH, "raw_path": self.PATH.encode(), "root_path": "",
                     "query_string": b"", "headers": [(b"content-type", b"application/json")], "scheme": "http",
                     "http_version": "1.1", "client": (BOB, 1), "server": ("api", 8000), "app": main.app}
            await main.app(scope, receive, send)
            return answer[0]["status"]

        self.assertEqual(asyncio.run(announced_nowhere()), 413)
        self.assertLess(read, 10)

    def test_nested_question_is_refused_cleanly(self):
        with TestClient(main.app) as client:
            for depth in (10, 1_000, 2_000, 4_000, 7_900):
                for opening, closing in ("[", "]"), ('{"question":', "}"), ('{"question":[', "]}"):
                    body = (opening*depth + "1" + closing*depth)
                    if len(body) > main.MAX_BODY:
                        continue
                    with self.subTest(depth=depth, opening=opening):
                        answer = client.post(self.PATH, content=body, headers={"content-type": "application/json"})
                        self.assertIn(answer.status_code, (400, 422))
            answer = client.post(self.PATH, json={"question": ["texte recopié"]})
            self.assertEqual(answer.json()["detail"][0]["loc"], ["body", "question"])
            self.assertNotIn("texte recopié", answer.text)

    def test_one_visitor_does_not_take_every_place(self):
        with assistant.turn(ALICE), assistant.turn(ALICE):
            with self.assertRaises(assistant.HTTPException) as refused, assistant.turn(ALICE):
                self.fail("troisième question acceptée")
            self.assertEqual(refused.exception.status_code, 429)
            with assistant.turn(BOB):
                pass
        with self.assertRaises(RuntimeError), assistant.turn(ALICE):
            raise RuntimeError("panne")
        self.assertEqual(dict(assistant.asking), {})


if __name__ == "__main__":
    unittest.main()
