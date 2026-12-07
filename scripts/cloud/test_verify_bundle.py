"""Contrôles du vérificateur sur un lot synthétique isolé."""
import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.cloud.install_blobs import install
from scripts.cloud.verify_bundle import verify_files


class SyntheticTransferTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        content = b'{"synthetic":true}'
        self.sha = hashlib.sha256(content).hexdigest()
        self.relative = f"data/archive/patient_quebec/{self.sha[:2]}/{self.sha}.json.gz"
        self.blob = self.root / self.relative
        self.blob.parent.mkdir(parents=True)
        self.blob.write_bytes(gzip.compress(content, mtime=0))
        dump = b"dump synthetique"
        (self.root / "fluxivance.dump").write_bytes(dump)
        self.report = self.root / "rapport.json"
        self.manifest = {"status": "PASS", "worker_privileges": "PASS",
                         "dump_bytes": len(dump), "dump_sha256": hashlib.sha256(dump).hexdigest(),
                         "copied_blobs": [{"uri": self.relative, "sha256": self.sha,
                                           "compressed_bytes": self.blob.stat().st_size}]}

    def run_check(self):
        self.report.write_text(json.dumps(self.manifest), encoding="utf-8")
        return verify_files(self.root, self.report)[1]

    def test_same_size_gzip_header_change_detected_by_receipt(self):
        before = self.run_check()
        changed = bytearray(self.blob.read_bytes())
        changed[4] ^= 1
        self.blob.write_bytes(changed)
        self.assertNotEqual(before, self.run_check())

    def test_extra_and_missing_archives(self):
        extra = self.blob.with_suffix(".other")
        extra.write_bytes(b"synthetic")
        with self.assertRaisesRegex(ValueError, "absentes du manifeste"):
            self.run_check()
        extra.unlink()
        self.blob.unlink()
        with self.assertRaisesRegex(ValueError, "manquant"):
            self.run_check()

    def test_manifest_traversal_and_duplicate(self):
        item = self.manifest["copied_blobs"][0]
        item["uri"] = "../../other/file.gz"
        with self.assertRaisesRegex(ValueError, "non canonique"):
            self.run_check()
        item["uri"] = self.relative
        self.manifest["copied_blobs"].append(item)
        with self.assertRaisesRegex(ValueError, "dupliquée"):
            self.run_check()

    def test_dump_and_decompressed_body(self):
        original = (self.root / "fluxivance.dump").read_bytes()
        (self.root / "fluxivance.dump").write_bytes(b"x" * len(original))
        with self.assertRaisesRegex(ValueError, "dump"):
            self.run_check()
        (self.root / "fluxivance.dump").write_bytes(original)
        self.blob.write_bytes(gzip.compress(b"modified", mtime=0))
        self.manifest["copied_blobs"][0]["compressed_bytes"] = self.blob.stat().st_size
        with self.assertRaisesRegex(ValueError, "Contenu du gzip"):
            self.run_check()

    def test_publish_only_to_a_virgin_volume_and_verify_compressed_bytes(self):
        receipt = self.root / "receipt.json"
        receipt.write_text(json.dumps(self.run_check()), encoding="utf-8")
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / "archive").mkdir()
            (target / "local").mkdir()
            marker = target / "local" / "worker.pid"
            marker.write_text("synthetic", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "volume contient"):
                install(self.root, self.report, receipt, target)
            marker.unlink()
            install(self.root, self.report, receipt, target)
            installed = target / Path(self.relative).relative_to("data")
            self.assertEqual(installed.read_bytes(), self.blob.read_bytes())
            with self.assertRaisesRegex(ValueError, "volume contient"):
                install(self.root, self.report, receipt, target)
            self.assertEqual(installed.read_bytes(), self.blob.read_bytes())
