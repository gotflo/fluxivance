"""Télécharger les poids épinglés de Chronos-2 et de TimesFM 2.5, puis vérifier leur taille et leurs empreintes.

  python -m scripts.fetch_checkpoints                  # les deux modèles, dans data/models
  python -m scripts.fetch_checkpoints timesfm25 --out D:/modeles

Les fichiers viennent de la révision exacte inscrite dans ml/deep/checkpoints.json. Un dossier déjà conforme n'est
pas retéléchargé. Un fichier dont l'empreinte diffère fait échouer la commande : le modèle ne sera pas chargé.
"""
import argparse
import json
import shutil
import sys
import urllib.request
from pathlib import Path

from ml.deep.challengers import CHECKPOINTS, check_files

FILES = ("config.json", "model.safetensors")


def fetch(key, spec, out):
    target = out / key
    try:
        return check_files(target, spec), False
    except (OSError, ValueError):
        pass
    target.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        url = f"https://huggingface.co/{spec['repository']}/resolve/{spec['revision']}/{name}"
        partial = target / f"{name}.part"
        with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as file:
            shutil.copyfileobj(response, file, 1 << 20)
        partial.replace(target / name)
    return check_files(target, spec), True


def main(argv=None):
    manifest = json.loads(CHECKPOINTS.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("models", nargs="*", metavar="MODELE", help="Parmi " + ", ".join(sorted(manifest)))
    parser.add_argument("--out", type=Path, default=Path("data/models"))
    args = parser.parse_args(argv)
    if unknown := sorted(set(args.models) - set(manifest)):
        parser.error("Modèle inconnu : " + ", ".join(unknown))
    args.models = args.models or sorted(manifest)
    for key in args.models:
        try:
            root, downloaded = fetch(key, manifest[key], args.out)
        except ValueError as error:
            print(f"{key} : {error}", file=sys.stderr)
            return 1
        state = "téléchargé et vérifié" if downloaded else "déjà présent et conforme"
        print(f"{key} : {state}, révision {manifest[key]['revision'][:12]}, {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
