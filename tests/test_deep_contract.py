"""Essais de contrat uniquement. Toutes les réponses des modèles sont synthétiques."""

import sys
import unittest

if sys.version_info < (3, 12):
    raise unittest.SkipTest("Le contrat des challengers utilise le venv Python 3.12.")

import hashlib
import json
import math
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from ml.deep import challengers

NOW = datetime(2024, 11, 3, 5, 40, tzinfo=UTC)


def snapshot():
    return {
        "version": "hospital-asof-1",
        "metric": "patients_waiting",
        "source_revision_ids": [4, 5],
        "origin_at": NOW.isoformat(),
        "latest_known_at": (NOW + timedelta(minutes=1)).isoformat(),
        "cutoff_at": (NOW + timedelta(minutes=2)).isoformat(),
        "current_stale": False,
        "hourly_lags": list(range(169)),
    }


ARGS = {"context_hours": 24, "horizon": 3, "generated_at": NOW + timedelta(minutes=3)}


def tensor(shape, last):
    array = MagicMock()
    array.shape = shape
    array.__getitem__.return_value.tolist.return_value = last
    return array


class DeepContractTests(unittest.TestCase):
    def test_context_preserves_mask_utc_grid_and_target(self):
        data = snapshot()
        data["hourly_lags"][1] = None
        window = challengers.prepare_window(data, **ARGS)
        self.assertEqual(window.values[:2], (23, 22))
        self.assertEqual(window.values[-2:], (None, 0))
        self.assertEqual(window.observed_mask[-2:], (False, True))
        self.assertEqual(window.target_at, datetime(2024, 11, 3, 8, 40, tzinfo=UTC))
        for changes in (
            {"latest_known_at": (NOW + timedelta(hours=1)).isoformat()},
            {"current_stale": True},
            {"metric": "unknown"},
            {"source_revision_ids": []},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                challengers.prepare_window({**data, **changes}, **ARGS)

    def test_chronos_requests_three_quantiles_and_preserves_nan(self):
        model = Mock()
        model.predict_quantiles.return_value = ([tensor((1, 3, 3), [-1.0, 10.0, 12.0])], [None])
        torch = SimpleNamespace(tensor=lambda seq, dtype: seq, float32="float32")
        data = snapshot()
        data["hourly_lags"][1] = None
        with patch.dict(sys.modules, {"torch": torch}):
            output = challengers.Challenger("chronos2", model, "synthetic").forecast(data, **ARGS)
        params = model.predict_quantiles.call_args.kwargs
        self.assertTrue(math.isnan(params["inputs"][0][-2]))
        self.assertEqual(params["quantile_levels"], [0.1, 0.5, 0.9])
        self.assertEqual((output["q10"], output["point"], output["q90"]), (0, 10, 12))
        self.assertIsNone(output["risk"])

    def test_timesfm_deciles_and_refusal_of_internal_interpolation(self):
        model = Mock()
        model.forecast.return_value = (
            None,
            tensor((1, 3, 10), [999, 100, 101, 102, 103, 104, 105, 106, 107, 108]),
        )
        np = SimpleNamespace(asarray=lambda seq, dtype: seq, float32="float32")
        data = {**snapshot(), "metric": "occupancy_pct"}
        adapter = challengers.Challenger("timesfm25", model, "synthetic")
        with patch.dict(sys.modules, {"numpy": np}):
            output = adapter.forecast(data, **ARGS)
            self.assertEqual(
                (output["q10"], output["point"], output["q90"], output["unit"]), (100, 104, 108, "%")
            )
            data["hourly_lags"][4] = None
            with self.assertRaisesRegex(ValueError, "interpolation"):
                adapter.forecast(data, **ARGS)
        self.assertEqual(model.forecast.call_count, 1)

    def test_timesfm_batch_skips_incomplete_windows_and_keeps_order(self):
        model = Mock()
        batch = MagicMock()
        batch.shape = (2, 3, 10)
        batch.__getitem__.side_effect = lambda key: SimpleNamespace(
            tolist=lambda: [0, 10 * key[0] + 1, 0, 0, 0, 10 * key[0] + 5, 0, 0, 0, 10 * key[0] + 9]
        )
        model.forecast.return_value = (None, batch)
        np = SimpleNamespace(asarray=lambda seq, dtype: seq, float32="float32")
        adapter = challengers.Challenger("timesfm25", model, "synthetic")
        with patch.dict(sys.modules, {"numpy": np}):
            out = adapter.quantiles([(1.0, 2.0), (1.0, None), (3.0, 4.0)], 3)
        self.assertEqual(model.forecast.call_args.kwargs["inputs"], [(1.0, 2.0), (3.0, 4.0)])
        self.assertEqual(out, [(1.0, 5.0, 9.0), None, (11.0, 15.0, 19.0)])

    def test_invalid_shapes_nan_and_crossing_fail_closed(self):
        model = Mock()
        adapter = challengers.Challenger("chronos2", model, "synthetic")
        with patch.dict(sys.modules, {"torch": SimpleNamespace(tensor=lambda seq, dtype: seq, float32=None)}):
            for shape, row in [((1, 2, 3), [0, 1, 2]), ((1, 3, 3), [0, math.nan, 2]), ((1, 3, 3), [1, 3, 2])]:
                model.predict_quantiles.return_value = ([tensor(shape, row)], [])
                with self.subTest(shape=shape, row=row), self.assertRaises(ValueError):
                    adapter.forecast(snapshot(), **ARGS)

    def test_local_loader_checks_exact_weights_and_uses_local_only(self):
        with tempfile.TemporaryDirectory() as temp:
            here = Path(temp)
            model_dir = here / "checkpoint"
            model_dir.mkdir()
            weights = b"weights explicitly synthetic for contract testing"
            config = b'{"synthetic":true}'
            (model_dir / "config.json").write_bytes(config)
            weights_path = model_dir / "model.safetensors"
            weights_path.write_bytes(weights)
            manifest = here / "fixture.json"
            spec = {
                "package": "fixture",
                "package_version": "1",
                "revision": "9" * 40,
                "config_sha256": hashlib.sha256(config).hexdigest(),
                "weights_sha256": hashlib.sha256(weights).hexdigest(),
                "weights_bytes": len(weights),
            }
            manifest.write_text(json.dumps({k: spec for k in ("chronos2", "timesfm25")}), encoding="utf-8")
            chronos, timesfm = Mock(), Mock()
            with (
                patch.object(challengers, "CHECKPOINTS", manifest),
                patch.object(challengers, "version", return_value="1"),
                patch.dict(sys.modules, {"chronos": chronos, "timesfm": timesfm}),
                patch("socket.socket.connect", side_effect=AssertionError("Requête réseau inattendue")),
            ):
                challenger = challengers.Challenger.load("chronos2", model_dir)
                self.assertEqual(challenger.revision, spec["revision"])
                chronos.Chronos2Pipeline.from_pretrained.assert_called_once_with(
                    str(model_dir.resolve()),
                    local_files_only=True,
                    trust_remote_code=False,
                    use_safetensors=True,
                    device_map="cpu",
                )
                challengers.Challenger.load("timesfm25", model_dir)
                timesfm.TimesFM_2p5_200M_torch.return_value.load_checkpoint.assert_called_once_with(
                    str(weights_path.resolve()), torch_compile=False
                )
                with (
                    patch.object(challengers, "version", return_value="2"),
                    self.assertRaisesRegex(ValueError, "version"),
                ):
                    challengers.Challenger.load("chronos2", model_dir)
                weights_path.write_bytes(b"x" * len(weights))
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    challengers.Challenger.load("chronos2", model_dir)
                (model_dir / "adapter_config.json").write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "étrangers"):
                    challengers.Challenger.load("chronos2", model_dir)

    def test_fetch_downloads_pinned_revision_once_and_rejects_altered_bytes(self):
        import io

        from scripts import fetch_checkpoints

        payload = {"config.json": b'{"synthetic":true}', "model.safetensors": b"weights explicitly synthetic"}
        spec = {
            "repository": "fixture/model",
            "revision": "7" * 40,
            "config_sha256": hashlib.sha256(payload["config.json"]).hexdigest(),
            "weights_sha256": hashlib.sha256(payload["model.safetensors"]).hexdigest(),
            "weights_bytes": len(payload["model.safetensors"]),
        }
        urls = []

        def urlopen(url, timeout):
            urls.append(url)
            return io.BytesIO(payload[url.rsplit("/", 1)[1]])

        with tempfile.TemporaryDirectory() as temp, patch("urllib.request.urlopen", urlopen):
            out = Path(temp)
            root, downloaded = fetch_checkpoints.fetch("chronos2", spec, out)
            self.assertTrue(downloaded)
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["config.json", "model.safetensors"])
            self.assertIn("/fixture/model/resolve/" + "7" * 40 + "/model.safetensors", urls[1])
            self.assertFalse(fetch_checkpoints.fetch("chronos2", spec, out)[1])
            self.assertEqual(len(urls), 2)
            payload["model.safetensors"] = b"x" * spec["weights_bytes"]
            (root / "model.safetensors").unlink()
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                fetch_checkpoints.fetch("chronos2", spec, out)
