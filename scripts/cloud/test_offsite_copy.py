"""Copie vers l'espace de stockage puis reprise depuis celui-ci, contre un serveur local qui l'imite."""
import base64
import gzip
import hashlib
import io
import json
import tarfile
import tempfile
import threading
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from scripts.cloud.fetch_backup import check_sums, download, latest, listing
from scripts.cloud.offsite_copy import copy, send

STAMP = "20261221T0317Z"
PREFIX = "/p/secret/o/"


class Store(BaseHTTPRequestHandler):
    def do_PUT(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.puts += 1
        name = self.path.removeprefix(PREFIX)
        digest = base64.b64encode(hashlib.md5(body).digest()).decode()
        if self.server.failures:
            code = self.server.failures.pop(0)
        elif self.headers["If-None-Match"] != "*" or self.headers["Content-MD5"] != digest:
            code = 400
        elif name in self.server.objects:
            return self.answer(*self.server.present)
        else:
            self.server.objects[name] = body
            code = 200
        self.answer(code, b"")

    def do_GET(self):
        if self.server.failures:
            return self.answer(self.server.failures.pop(0), b"")
        url = urlsplit(self.path)
        name = url.path.removeprefix(PREFIX)
        if name:
            return self.answer(200 if name in self.server.objects else 404, self.server.objects.get(name, b""))
        query = parse_qs(url.query)
        names = sorted(n for n in self.server.objects
                       if n.startswith(query["prefix"][0]) and n >= query.get("start", [""])[0])
        page = {"objects": [{"name": n} for n in names[:2]]}
        if names[2:]:
            page["nextStartWith"] = names[2]
        self.answer(200, json.dumps(page).encode())

    def answer(self, code, body):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class OffsiteCopyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.backups, self.state = self.root / "sauvegardes", self.root / "etat"
        self.backups.mkdir()
        self.state.mkdir()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Store)
        self.server.objects, self.server.failures, self.server.puts = {}, [], 0
        # Réponse relevée sur le vrai service le 23 décembre 2026, tant que la règle de conservation s'applique.
        self.server.present = 403, b'{"code":"RetentionRuleViolation","message":"The operation was blocked"}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.link = f"http://127.0.0.1:{self.server.server_port}{PREFIX}"

    def backup(self, stamp, bodies, damaged=()):
        names = {}
        with tarfile.open(self.backups / f"archive-{stamp}.tgz", "w:gz") as archive:
            for body in bodies:
                sha = hashlib.sha256(body).hexdigest()
                names[sha] = f"archive/patient_quebec/{sha[:2]}/{sha}.json.gz"
                content = gzip.compress(b"autre" if body in damaged else body, mtime=0)
                info = tarfile.TarInfo(names[sha])
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
            info = tarfile.TarInfo("archive/patient_quebec/quarantaine/x.json.gz")
            archive.addfile(info, io.BytesIO(b""))
        (self.backups / f"fluxivance-{stamp}.dump").write_bytes(b"base " + stamp.encode())
        lines = [f"{hashlib.sha256((self.backups / n).read_bytes()).hexdigest()}  /var/backups/fluxivance/{n}"
                 for n in (f"archive-{stamp}.tgz", f"fluxivance-{stamp}.dump")]
        (self.backups / f"SHA256SUMS-{stamp}").write_text("\n".join(lines) + "\n", encoding="ascii")
        return names

    def test_each_capture_is_sent_once_and_the_copy_can_be_read_back(self):
        self.backup("20261220T0317Z", [b"un", b"deux"])
        self.assertEqual(copy(self.link, self.backups, self.state, ())["new_captures"], 2)
        names = self.backup(STAMP, [b"un", b"deux", b"trois"])
        report = copy(self.link, self.backups, self.state, ())
        self.assertEqual((report["status"], report["new_captures"], report["captures"]), ("ok", 1, 3))
        self.assertEqual(self.server.puts, 2 + 2 + 1 + 2)
        self.assertEqual(json.loads((self.state / "copie.json").read_text()), report)

        found = [name.removeprefix("bases/") for name in listing(self.link, "bases/")]
        self.assertEqual((len(found), latest(found)), (4, STAMP))
        received = self.root / "recu"
        received.mkdir()
        for name in (f"SHA256SUMS-{STAMP}", f"fluxivance-{STAMP}.dump"):
            (received / name).write_bytes(self.server.objects["bases/" + name])
        check_sums(received, STAMP, base_only=True)
        self.server.failures = [503]
        records = download(self.link, {(sha, "data/" + name) for sha, name in names.items()}, received, (0,))
        self.assertEqual(len(records), 3)
        for sha, name in names.items():
            self.assertEqual(hashlib.sha256(gzip.decompress((received / "data" / name).read_bytes())).hexdigest(), sha)

    def test_existing_file_is_never_replaced_even_without_local_journal(self):
        self.backup(STAMP, [b"un"])
        copy(self.link, self.backups, self.state, ())
        before = dict(self.server.objects)
        for present in (self.server.present, (412, b"")):
            with self.subTest(code=present[0]):
                self.server.present = present
                (self.state / "copie-captures.txt").unlink()
                self.assertEqual(copy(self.link, self.backups, self.state, ())["status"], "ok")
                self.assertEqual(self.server.objects, before)

    def test_refused_link_is_an_error(self):
        self.server.failures = [403]
        with self.assertRaises(urllib.error.HTTPError):
            send(self.link, "captures/a", b"x", ())

    def test_temporary_failure_is_retried_and_refusal_is_not(self):
        self.server.failures = [503, 429]
        self.assertTrue(send(self.link, "captures/a", b"x", (0, 0)))
        self.server.failures, self.server.puts = [404, 404], 0
        with self.assertRaises(urllib.error.HTTPError) as caught:
            send(self.link, "captures/b", b"x", (0, 0))
        self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(self.server.puts, 1)

    def test_interrupted_copy_is_not_marked_complete(self):
        self.backup(STAMP, [b"un", b"deux"])
        self.server.failures = [404]
        with self.assertRaises(urllib.error.HTTPError):
            copy(self.link, self.backups, self.state, ())
        self.assertFalse((self.state / "copie.json").exists())
        self.assertNotIn(f"bases/SHA256SUMS-{STAMP}", self.server.objects)
        self.assertEqual(copy(self.link, self.backups, self.state, ())["captures"], 2)

    def test_damaged_capture_is_reported_but_does_not_block_the_rest(self):
        self.backup(STAMP, [b"un", b"deux"], damaged=(b"deux",))
        report = copy(self.link, self.backups, self.state, ())
        self.assertEqual((report["status"], report["captures"]), ("altered", 1))
        self.assertEqual(report["altered_captures"], [hashlib.sha256(b"deux").hexdigest()])
        self.assertIn(f"bases/fluxivance-{STAMP}.dump", self.server.objects)


if __name__ == "__main__":
    unittest.main()
