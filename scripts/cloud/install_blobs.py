"""Copier les gzip dans un volume Compose vierge et vérifier les octets installés."""
import argparse
import json
import shutil
from pathlib import Path

from scripts.cloud.verify_bundle import ARCHIVE, verify_files


def install(bundle, report, receipt_path, data):
    _, origin = verify_files(bundle, report)
    if origin != json.loads(receipt_path.read_bytes()):
        raise ValueError("Le reçu du lot source ne correspond pas.")
    if data.is_symlink() or not data.is_dir():
        raise ValueError("Le montage du nouveau volume est manquant.")
    for entry in data.iterdir():
        if entry.is_symlink() or entry.name not in ("archive", "local") or not entry.is_dir() or any(entry.iterdir()):
            raise ValueError("Le volume contient déjà des fichiers ou des répertoires d’une autre collecte.")
    (data / ARCHIVE).mkdir(parents=True, exist_ok=False)
    for uri in origin["compressed_sha256_by_uri"]:
        destination = data / Path(uri).relative_to("data")
        destination.parent.mkdir(exist_ok=True)
        with (bundle / uri).open("rb") as source, destination.open("xb") as target:
            shutil.copyfileobj(source, target)
    _, actual = verify_files(bundle, report, data)
    if origin != actual:
        raise ValueError("Les octets installés diffèrent du lot d’origine.")
    print(f"{len(origin['compressed_sha256_by_uri'])} gzip copiés et vérifiés.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("bundle", "manifest", "receipt", "data"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    install(args.bundle, args.manifest, args.receipt, args.data)
