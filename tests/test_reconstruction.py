"""F23 : reconstitution des prévisions depuis les captures brutes, et falsifications qu'elle doit repérer.

Base isolée fluxivance_synthetic uniquement. Les lots sont synthétiques."""
import gzip
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

if sys.version_info < (3, 12):
    raise unittest.SkipTest("La reconstitution utilise le venv Python 3.12.")

from ml.evaluation.backtest import Prediction
from scripts.reconstruct_forecasts import SOURCE, Shelf, reconstruct
from services.collectors import worker
from services.collectors.hospital import archive_body, parse_batch
from services.forecasting.ledger import issue, register_model
from services.forecasting.synthetic_demo import isolated_schema
from services.validation.ledger import reconcile
from test_online_collect import SITES, synthetic_body, synthetic_registry

HOUR, MIN = timedelta(hours=1), timedelta(minutes=1)
START = datetime(2026, 3, 2, 4, 50, tzinfo=UTC)
SITE = SITES[0]


@unittest.skipUnless(os.environ.get("PGDATABASE") == "fluxivance_synthetic",
                     "Définir PGDATABASE=fluxivance_synthetic sur une instance PostgreSQL locale de test.")
class Reconstruction(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        opened = isolated_schema()
        self.db, _ = opened.__enter__()
        self.addCleanup(opened.__exit__, None, None, None)
        self.db.execute("SET TIME ZONE 'UTC'")
        self.db.execute("INSERT INTO source VALUES (%s,'https://synthetic.invalid','synthetic')", (SOURCE,))
        self.registry = synthetic_registry()

    def receive(self, hour, waiting, delay=5 * MIN):
        """Reçoit un lot par le vrai chemin d'écriture du collecteur, à une heure de réception choisie."""
        observed = START + hour * HOUR
        fetched = observed + delay
        body = synthetic_body(observed, waiting)
        sha, path = archive_body(body, self.root / "data/archive" / SOURCE)
        self.db.execute(f"ALTER TABLE ed_observation ALTER ingested_at SET DEFAULT '{fetched.isoformat()}'")
        worker.persist(self.db, self.registry, parse_batch(body, SITES, fetched), fetched, sha,
                       path.relative_to(self.root))
        return path

    def emit(self, hour, horizon=1, model="persistence-v1", predictor=None):
        at = START + hour * HOUR + 10 * MIN
        return issue(self.db, source=SOURCE, site=SITE, metric="patients_waiting", cutoff_at=at, generated_at=at,
                     horizon=horizon, model=model, run_id=uuid4(), predictor=predictor)

    def story(self):
        """Trente lots, une correction du fournisseur, des prévisions vérifiées, en attente et abstenues."""
        paths = [self.receive(hour, 5 + hour % 7) for hour in range(30)]
        self.receive(28, 9, delay=90 * MIN)
        first = self.emit(29)
        self.emit(29, horizon=3)
        for model in ("daily-naive-v2", "weekly-naive-v2"):
            self.db.execute("INSERT INTO model_registry VALUES (%s,'baseline','{}') ON CONFLICT DO NOTHING", (model,))
            self.emit(29, model=model)
        paths.append(self.receive(30, 8))
        reconcile(self.db, first, START + 30 * HOUR + 6 * MIN)
        return paths

    def check(self):
        with redirect_stderr(StringIO()):
            return reconstruct(self.db, self.root, self.root / "models", SITES)

    def test_every_forecast_is_rebuilt_from_raw_files(self):
        self.story()
        result = self.check()
        self.assertEqual(result["statut"], "PASS", result)
        self.assertEqual(result["captures"], {"relue": 32})
        self.assertEqual(result["contextes"], {"identique": 1})
        self.assertEqual(result["prévisions"], {"identique": 3, "abstention identique": 1})
        self.assertEqual(result["évaluations"], {"identique": 1})

    def test_value_altered_in_the_database_is_detected(self):
        for hour in range(3):
            self.receive(hour, 5)
        self.db.execute("ALTER TABLE ed_observation DISABLE TRIGGER USER")
        self.db.execute("UPDATE ed_observation SET patients_waiting=6 WHERE site_id=%s AND observed_at=%s",
                        (SITE, START + HOUR))
        self.emit(2)
        result = self.check()
        self.assertEqual(result["statut"], "FAIL")
        self.assertEqual(result["contextes"], {"empreinte différente": 1})
        self.assertEqual(result["prévisions"], {"contexte non refait": 1})

    def test_forecast_and_evaluation_rewritten_after_the_fact_are_detected(self):
        self.story()
        digest = "sha256=repeat('0',64)"
        for changes, forecasts, evaluations in (
                # La valeur seule, l'empreinte seule : chacune doit suffire à se trahir.
                (("point=point+1", "error=error-1"), 3, 1), ((digest, digest), 4, 1)):
            with self.subTest(changes), self.db.transaction(force_rollback=True):
                for table, change in zip(("forecast", "evaluation"), changes):
                    self.db.execute(f"ALTER TABLE {table} DISABLE TRIGGER USER")
                    self.db.execute(f"UPDATE {table} SET {change} WHERE {change.split('=')[0]} IS NOT NULL")
                result = self.check()
                self.assertEqual(result["statut"], "FAIL")
                self.assertEqual((result["prévisions"]["différente"], result["évaluations"]),
                                 (forecasts, {"différente": evaluations}))
        self.assertEqual(self.check()["statut"], "PASS")

    def test_reading_received_but_left_out_of_the_context_is_detected(self):
        for hour in range(4):
            self.receive(hour, 5 + hour)
        self.emit(3)
        # Un relevé reçu avant le calcul, mais rangé en base comme s'il était arrivé après : le choix doit être revu.
        self.receive(1, 11, delay=2 * HOUR)
        result = self.check()
        self.assertEqual(result["contextes"], {"choix des relevés différent": 1})
        self.assertEqual(result["statut"], "FAIL")

    def test_damaged_or_missing_capture_is_reported(self):
        paths = self.story()
        paths[3].write_bytes(gzip.compress(b"{}", mtime=0))
        paths[5].unlink()
        result = self.check()
        self.assertEqual(result["statut"], "FAIL")
        self.assertEqual(result["captures"], {"illisible": 2, "relue": 30})
        self.assertEqual(result["contextes"], {"relevé introuvable dans le brut": 1})

    def test_missing_model_makes_the_check_incomplete_not_successful(self):
        for hour in range(3):
            self.receive(hour, 5)
        version = "lightgbm-20260301T0000Z-000000000000"
        register_model(self.db, version, "lightgbm", {"role": "shadow"})
        self.emit(2, model=version, predictor=SimpleNamespace(
            version=version, predict=lambda *_: (Prediction(6.0, 4.0, 9.0), None)))
        result = self.check()
        self.assertEqual(result["statut"], "INCOMPLET")
        self.assertEqual(result["prévisions"], {"modèle absent": 1})

    def test_last_decimal_from_another_processor_is_accepted_and_reported(self):
        for hour in range(3):
            self.receive(hour, 5)
        version = "lightgbm-20260301T0000Z-000000000000"
        register_model(self.db, version, "lightgbm", {"role": "shadow"})

        def model(point):
            return SimpleNamespace(version=version, predict=lambda *_: (Prediction(point, 4.0, 9.0), None))

        self.emit(2, model=version, predictor=model(6.1))
        for point, outcome, status in ((6.1, "identique", "PASS"), (6.1 + 1e-13, "même valeur, dernière décimale "
                                       "différente", "PASS"), (6.11, "différente", "FAIL")):
            with self.subTest(point), patch.object(Shelf, "predictor", lambda *_: model(point)):
                result = self.check()
                self.assertEqual((result["prévisions"], result["statut"]), ({outcome: 1}, status))

    def test_empty_ledger_is_not_a_success(self):
        self.receive(0, 5)
        self.assertEqual(self.check()["statut"], "INCOMPLET")


if __name__ == "__main__":
    unittest.main()
