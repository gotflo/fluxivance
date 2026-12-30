"""Limite de lectures par visiteur : comptage, oubli, adresses inventées."""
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
from apps.api.limits import RateLimiter, networks, visitor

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

    def test_zero_disables_the_limit(self):
        limiter = self.limiter(0)
        self.assertTrue(all(limiter.allow(ALICE)[0] for _ in range(2_000)))

    def test_simultaneous_readings_are_all_counted(self):
        limiter = self.limiter(500)
        with ThreadPoolExecutor(16) as pool:
            accepted = sum(pool.map(lambda _: limiter.allow(ALICE)[0], range(4_000)))
        self.assertEqual(accepted, 500)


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

    def test_address_is_never_written_to_the_log(self):
        with self.assertLogs("fluxivance.api", "INFO") as journal:
            self.read(PROXY, ALICE)
        self.assertNotIn(ALICE, "".join(journal.output))


if __name__ == "__main__":
    unittest.main()
