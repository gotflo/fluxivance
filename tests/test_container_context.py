"""L'image applicative embarque chaque module Python réellement importé par l'API et les workers.

Le contexte Docker est une liste blanche (.dockerignore) : un module oublié ne casse qu'au démarrage
du conteneur. Ce test reproduit la règle « le dernier motif correspondant l'emporte ».
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINTS = ("apps.api.main", "services.collectors.worker", "services.forecasting.worker", "infra.entrypoint",
               "scripts.import_online_archive", "scripts.online_control", "ml.classical.bundle", "ml.classical.train")
PROJECT = {"apps", "services", "packages", "ml", "infra", "scripts", "migrations"}


def pattern(text):
    parts, i = [], 0
    while i < len(text):
        if text.startswith("**/", i):
            parts.append("(?:.*/)?")
            i += 3
        elif text.startswith("**", i):
            parts.append(".*")
            i += 2
        elif text[i] == "*":
            parts.append("[^/]*")
            i += 1
        else:
            parts.append(re.escape(text[i]))
            i += 1
    return re.compile("".join(parts) + "(?:/.*)?")


def included(relative, rules):
    keep = True
    for negate, regex in rules:
        if regex.fullmatch(relative):
            keep = negate
    return keep


class ContainerContext(unittest.TestCase):
    def test_imported_modules_are_in_the_image(self):
        rules = []
        for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                rules.append((line.startswith("!"), pattern(line.lstrip("!").rstrip("/"))))
        copied = {source.rstrip("/") for line in (ROOT / "infra/App.Dockerfile").read_text(encoding="utf-8").splitlines()
                  if line.startswith("COPY ") and "--from" not in line for source in line.split()[1:-1]}
        # Interpréteur neuf : les modules déjà importés par d'autres tests ne doivent pas compter.
        probe = "\n".join([
            "import importlib, json, sys",
            f"for name in {ENTRYPOINTS!r}:",
            "    importlib.import_module(name)",
            "print(json.dumps([m.__file__ for m in list(sys.modules.values()) if getattr(m, '__file__', None)]))",
        ])
        result = subprocess.run([sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True,
                                encoding="utf-8", timeout=120, check=True)
        files = {Path(f).resolve() for f in json.loads(result.stdout.strip().splitlines()[-1])}
        local = sorted(f.relative_to(ROOT).as_posix() for f in files if f.is_relative_to(ROOT)
                       and f.relative_to(ROOT).parts[0] in PROJECT
                       # Un __init__.py vide est équivalent à un paquet d'espace de noms.
                       and not (f.name == "__init__.py" and not f.read_text(encoding="utf-8").strip()))
        self.assertIn("ml/evaluation/scores.py", local)
        self.assertIn("services/forecasting/worker.py", local)
        # Lus au démarrage du service de prévision, sans être importés : la décision G1 et les versions verrouillées.
        registry = json.loads((ROOT / "config/sources.yaml").read_text(encoding="utf-8"))
        for path in [*local, registry["forecasting"]["g1_decision"], "ml/classical/requirements.txt"]:
            with self.subTest(path=path):
                self.assertTrue(included(path, rules), f"{path} exclu du contexte Docker")
                self.assertTrue(any(path == c or path.startswith(c + "/") for c in copied),
                                f"{path} non copié par App.Dockerfile")

    def test_every_migration_reaches_the_image(self):
        # Alembic ne voit que les révisions présentes, et l'entrée Compose vise la dernière.
        rules = [(line.startswith("!"), pattern(line.lstrip("!").rstrip("/")))
                 for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
                 if line.strip() and not line.startswith("#")]
        migrations = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "migrations/versions").glob("*.py"))
        self.assertIn("migrations/versions/0005_collecte_en_ligne.py", migrations)
        for path in migrations:
            with self.subTest(path=path):
                self.assertTrue(included(path, rules), f"{path} exclu du contexte Docker")
        revisions = [re.search(r'^revision = "([^"]+)"', (ROOT / p).read_text(encoding="utf-8"), re.M)[1]
                     for p in migrations]
        target = re.search(r'^TARGET = "([^"]+)"', (ROOT / "infra/entrypoint.py").read_text(encoding="utf-8"), re.M)
        self.assertEqual(target[1], revisions[-1], "L'entrée Compose doit viser la dernière migration.")


if __name__ == "__main__":
    unittest.main()
