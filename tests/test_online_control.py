"""Contrôle en ligne : résumé, historique en ajout seulement et reprise après refus de poussée."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts import online_control
from services.collectors.online import DirectoryStore, PushRejected


def synthetic_report(hours=40, status="INCOMPLET"):
    # Comme dans l'archive réelle : des lots arrivent sans nombre de patients.
    sites = {site: {name: {"covered_hours": hours - lost, "expected_hours": 168} for name, lost in (
        ("batch", 0), ("occupancy_pct", 0), ("patients_waiting", 10), ("patients_present", 10))}
        for site in ("100", "200")}
    return {
        "as_of": {"at": "2026-12-08T03:52:10.000001Z", "database": "fluxivance"},
        "integrity": {"status": "PASS", "verified_distinct_gzip": 12},
        "raw_snapshots": 12,
        "online_runs": {"journal_available": True, "counts": {"ok": 11, "failed": 1}},
        "latest_readable_snapshot": {"received_at": "2026-12-08T03:49:02Z", "provider_batch_at": "2026-12-08T03:20:00Z"},
        "g1": {"status": status, "review_points": ["couverture_horaire"] if status == "INCOMPLET" else [],
               "start_utc": "2026-12-01T03:00:00Z", "end_exclusive_utc": "2026-12-08T03:00:00Z",
               "polling": {"missed_intervals": 3}, "job_hours": {"expected_hours": 168},
               "site_hours": sites},
    }


class RejectOnce(DirectoryStore):
    def __init__(self, root):
        super().__init__(root)
        self.calls = 0

    def publish(self, changes, message):
        self.calls += 1
        if self.calls == 1:
            raise PushRejected("non-fast-forward")
        return super().publish(changes, message)


class OnlineControlTests(unittest.TestCase):
    def test_summary_is_readable_and_plain(self):
        text = online_control.summary(synthetic_report(), {"100": "Site synthétique"}, "1.1", "abcdef123", 0).decode()
        self.assertIn("| Statut G1 | INCOMPLET |", text)
        self.assertIn("heures sans lot ou sans valeur sur les 168 de la fenêtre", text)
        self.assertIn("| 100 | Site synthétique | 40 | 40 | 30 | 30 |", text)
        self.assertIn("| 200 | inconnu | 40 | 40 | 30 | 30 |", text)
        self.assertIn("du 2026-12-01 03:00 UTC au 2026-12-08 03:00 UTC", text)
        self.assertIn("`abcdef1`", text)
        for forbidden in (chr(0x2014), chr(0x2192), "None"):
            self.assertNotIn(forbidden, text)
        ready = online_control.summary(synthetic_report(168, "PRÊT_POUR_REVUE"), {}, "2.1", None, 1).decode()
        self.assertIn("| Statut G1 | Prêt pour la revue |", ready)
        self.assertIn("| Points de revue | aucun |", ready)
        self.assertIn("lignes à reprendre (code 1)", ready)
        self.assertIn("# État de l'archive en ligne", text)
        service = online_control.summary(synthetic_report(), {}, "vm", "abc", 0, "service").decode()
        self.assertIn("# État de la base en service", service)
        self.assertIn("captures de son collecteur", service)
        self.assertNotIn("seules les captures de la collecte en ligne", service)

    def test_documented_decision_replaces_the_computed_status_but_not_a_failure(self):
        reference = "docs/decisions/g1.md"
        report = synthetic_report(165, "À_REVOIR")
        accepted = online_control.summary(report, {}, "1", "abc", 0, decision=reference).decode()
        self.assertIn(f"| Statut G1 | Accepté par décision ({reference}) |", accepted)
        self.assertIn("| Résultat du calcul | À revoir |", accepted)
        self.assertIn("| Points à surveiller |", accepted)
        report["g1"]["status"] = "FAIL"
        failed = online_control.summary(report, {}, "1", "abc", 0, decision=reference).decode()
        self.assertIn("| Statut G1 | FAIL |", failed)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sources.yaml"
            self.assertIsNone(online_control.g1_decision(path))
            for enabled, expected in ((False, None), (True, reference)):
                path.write_text(json.dumps({"forecasting": {"enabled": enabled, "g1_decision": reference}}))
                self.assertEqual(online_control.g1_decision(path), expected)

    def test_history_is_appended_and_readme_extended_once(self):
        with tempfile.TemporaryDirectory() as folder:
            store = DirectoryStore(folder)
            store.publish({"README.md": b"# Archive\n"}, "init")
            for hours in (40, 41):
                report = synthetic_report(hours)
                line = online_control.history_line(report, f"run-{hours}", "abc", 0)
                online_control.publish(store, b"{}\n", b"# Etat\n", line, "Contrôle")
            history = [json.loads(l) for l in (Path(folder) / online_control.HISTORY).read_text("utf-8").splitlines()]
            self.assertEqual([h["batch_hours"]["100"] for h in history], [40, 41])
            self.assertEqual(history[0]["value_hours"]["100"],
                             {"occupancy_pct": 40, "patients_waiting": 30, "patients_present": 30})
            self.assertEqual(history[0]["online_runs"], {"ok": 11, "failed": 1})
            readme = (Path(folder) / "README.md").read_text("utf-8")
            self.assertEqual(readme.count("## Contrôle en ligne"), 1)

    def test_rejected_push_is_replayed_on_the_new_head(self):
        with tempfile.TemporaryDirectory() as folder:
            store = RejectOnce(folder)
            line = online_control.history_line(synthetic_report(), "run", None, 0)
            online_control.publish(store, b"{}\n", b"# Etat\n", line, "Contrôle", sleep=lambda _: None)
            self.assertEqual(store.calls, 2)
            self.assertEqual(len((Path(folder) / online_control.HISTORY).read_text("utf-8").splitlines()), 1)


class VmArchiveModesTests(unittest.TestCase):
    """Modes Compose de la VM : import de la branche archive puis contrôle écrit sur le volume."""

    def test_commands_are_fixed_and_environment_is_validated(self):
        from infra import entrypoint
        self.assertEqual(entrypoint.archive_command("import-archive", {}),
                         ["-m", "scripts.import_online_archive", "--archive-dir", "/archive", "--root", "/app"])
        self.assertEqual(entrypoint.archive_command("controle", {}),
                         ["-m", "scripts.online_control", "--out-dir", "/app/data/local", "--scope", "service",
                          "--import-code", "0"])
        command = entrypoint.archive_command("controle", {"FLUXIVANCE_IMPORT_CODE": "1",
                                                          "FLUXIVANCE_CODE_VERSION": "82d1544abc"})
        self.assertEqual(command[-4:], ["--import-code", "1", "--code-version", "82d1544abc"])
        for bad in ({"FLUXIVANCE_IMPORT_CODE": "1 --remote=x"}, {"FLUXIVANCE_CODE_VERSION": "--remote=x"},
                    {"FLUXIVANCE_IMPORT_CODE": ""}):
            with self.subTest(env=bad), self.assertRaises(SystemExit):
                entrypoint.archive_command("controle", bad)
        self.assertEqual(entrypoint.MODES["import-archive"], "worker")
        self.assertEqual(entrypoint.MODES["controle"], "worker")


if __name__ == "__main__":
    unittest.main()
