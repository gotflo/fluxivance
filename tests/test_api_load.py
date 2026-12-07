"""Mesure locale T10, activée explicitement sur une archive en lecture seule."""
import asyncio
import json
import math
import os
import platform
import socket
import sys
import threading
import time
import unittest
from datetime import UTC, datetime
from pathlib import Path

if sys.version_info < (3, 12):
    raise unittest.SkipTest("La mesure T10 utilise l’environnement Python 3.12.")

import httpx
import uvicorn

from apps.api.main import app


@unittest.skipUnless(os.getenv("FLUXIVANCE_TEST_LIVE_READS") == "1", "Mesure locale T10 sur demande.")
class LocalReadLoadTests(unittest.TestCase):
    def test_fifty_concurrent_readers(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(128)
            base_url = f"http://127.0.0.1:{sock.getsockname()[1]}"
            server = uvicorn.Server(uvicorn.Config(app, lifespan="on", access_log=False, log_level="error"))
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
            thread.start()
            try:
                start = time.monotonic()
                while not server.started and thread.is_alive() and time.monotonic()-start < 6:
                    time.sleep(0.05)
                self.assertTrue(server.started)
                asyncio.run(self.measure(base_url))
            finally:
                server.should_exit = True
                thread.join(timeout=10)
                self.assertFalse(thread.is_alive())

    async def measure(self, base_url):
        async with httpx.AsyncClient(base_url=base_url, timeout=15, trust_env=False) as client:
            sites = (await client.get("/api/v1/sites")).raise_for_status().json()["items"]
            self.assertEqual(len(sites), 3)
            paths = [f"/api/v1/sites/{s['id']}/latest" for s in sites]
            (await client.get(paths[0])).raise_for_status()

            async def read(index):
                start = time.perf_counter()
                response = await client.get(paths[index % len(paths)])
                self.assertEqual(response.status_code, 200)
                self.assertIn("raw_sha256", response.json())
                return (time.perf_counter()-start)*1000

            times = sorted(await asyncio.gather(*(read(i) for i in range(50))))
            p95 = times[math.ceil(0.95*len(times))-1]
            evidence_path = os.getenv("FLUXIVANCE_LOAD_REPORT")
            if evidence_path:
                path = Path(evidence_path)
                path.parent.mkdir(exist_ok=True, parents=True)
                evidence = {"measured_at": datetime.now(UTC).isoformat(), "platform": platform.system(),
                            "python": platform.python_version(), "server": "Uvicorn, un processus sur loopback",
                            "endpoint": "/api/v1/sites/{id}/latest", "site_ids": [s["id"] for s in sites],
                            "warmup_requests": 1, "concurrent_requests": len(times), "http_200": len(times),
                            "p50_ms": times[24], "p95_ms": p95, "max_ms": times[-1],
                            "latencies_ms_sorted": times, "percentile_method": "nearest rank",
                            "p95_target_ms": 1000, "passed": p95 < 1000}
                with path.open("x", encoding="utf-8") as output:
                    output.write(json.dumps(evidence, ensure_ascii=False, indent=2)+"\n")
            print(f"T10 local, 50 lectures HTTP 200 : p50={times[24]:.2f} ms, "
                  f"p95={p95:.2f} ms, max={times[-1]:.2f} ms.")
            self.assertLess(p95, 1000, "Objectif p95 de lecture sur la machine mesurée")
