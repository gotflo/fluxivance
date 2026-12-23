"""Contrôles de la copie hors VM sur une sauvegarde synthétique, sans réseau ni PostgreSQL."""
import gzip
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from unittest.mock import patch

from scripts.cloud.fetch_backup import build, check_sums, extract, latest, prune
from scripts.cloud.verify_bundle import verify_files

STAMP = "20261220T0317Z"


class FetchBackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.references = set()
        members = {}
        for number in range(3):
            body = json.dumps({"synthetic": number}).encode()
            sha = hashlib.sha256(body).hexdigest()
            name = f"archive/patient_quebec/{sha[:2]}/{sha}.json.gz"
            members[name] = gzip.compress(body, mtime=0)
            self.references.add((sha, "data/" + name))
        # Capture arrivée entre le dump et l'archive, puis entrée hostile : aucune n'est citée par la base.
        self.references.discard(next(iter(sorted(self.references))))
        members["../../intrus.txt"] = b"intrus"
        self.tarball = self.root / f"archive-{STAMP}.tgz"
        with tarfile.open(self.tarball, "w:gz") as archive:
            for name, body in members.items():
                info = tarfile.TarInfo(name)
                info.size = len(body)
                archive.addfile(info, io.BytesIO(body))
        self.dump = self.root / f"fluxivance-{STAMP}.dump"
        self.dump.write_bytes(b"dump synthetique")
        self.write_sums()

    def write_sums(self, *paths):
        lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  /var/backups/fluxivance/{p.name}"
                 for p in paths or (self.tarball, self.dump)]
        (self.root / f"SHA256SUMS-{STAMP}").write_text("\n".join(lines) + "\n", encoding="ascii")

    def build(self, rights="PASS", references=None):
        @contextmanager
        def restored(dump):
            yield dump

        found = {"raw_snapshot": {"rows": 2, "sha256": "0" * 64}}, rights, "0005", references or self.references
        with patch("scripts.check_archive_restore.restored", restored), \
                patch("scripts.check_archive_restore.describe", return_value=found):
            return build(self.root, STAMP, partial(extract, self.tarball))

    def test_latest_ignores_unfinished_backup(self):
        names = ["SHA256SUMS-20261219T0317Z", f"SHA256SUMS-{STAMP}", "fluxivance-20261221T0317Z.dump", "SHA256SUMS-x"]
        self.assertEqual(latest(names), STAMP)
        with self.assertRaisesRegex(ValueError, "Aucune sauvegarde"):
            latest(["fluxivance-20261221T0317Z.dump"])

    def test_altered_or_missing_file_is_refused(self):
        check_sums(self.root, STAMP)
        self.dump.write_bytes(b"dump synthetiquE")
        with self.assertRaisesRegex(ValueError, "altérée"):
            check_sums(self.root, STAMP)
        self.write_sums(self.dump)
        with self.assertRaisesRegex(ValueError, "ne couvre pas"):
            check_sums(self.root, STAMP)

    def test_bundle_is_accepted_by_the_recovery_check(self):
        manifest = self.build()
        _, receipt = verify_files(self.root / "bundle", self.root / "manifest.json")
        self.assertEqual(receipt, json.loads((self.root / "receipt.json").read_bytes()))
        self.assertEqual(len(manifest["copied_blobs"]), 2)
        self.assertEqual(list(self.root.parent.glob("intrus.txt")), [])

    def test_missing_capture_bad_reference_and_rights_are_refused(self):
        sha = "a" * 64
        with self.assertRaisesRegex(ValueError, "1 capture"):
            extract(self.tarball, {(sha, f"data/archive/patient_quebec/aa/{sha}.json.gz")}, self.root / "b")
        with self.assertRaisesRegex(ValueError, "non canonique"):
            extract(self.tarball, {(sha, "data/../../intrus.txt")}, self.root / "c")
        with self.assertRaisesRegex(ValueError, "Droits"):
            self.build(rights="FAIL")
        self.assertFalse((self.root / "manifest.json").exists())

    def test_prune_keeps_the_newest_and_leaves_other_folders(self):
        copies = self.root / "copies"
        for name in ("20261218T0317Z", "20261219T0317Z", STAMP, "notes", "20261217T0317Z.partiel"):
            (copies / name).mkdir(parents=True)
        self.assertEqual(prune(copies, 2), 1)
        self.assertEqual(sorted(p.name for p in copies.iterdir()),
                         ["20261217T0317Z.partiel", "20261219T0317Z", STAMP, "notes"])


if __name__ == "__main__":
    unittest.main()
