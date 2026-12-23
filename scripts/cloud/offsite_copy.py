"""Envoyer la dernière sauvegarde de la VM dans l'espace de stockage privé, par un lien d'écriture.

Lancé chaque nuit par fluxivance-copie.timer. Les captures ne changent jamais : chacune part une seule fois.
La base part ensuite, puis sa liste d'empreintes, qui marque une copie complète. Bibliothèque standard seulement.
"""
import argparse
import base64
import gzip
import hashlib
import json
import os
import re
import sys
import tarfile
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from scripts.cloud.fetch_backup import REMOTE, WAITS, call, check_sums, latest


CAPTURE = re.compile(r"archive/patient_quebec/([0-9a-f]{2})/(\1[0-9a-f]{62})\.json\.gz")


def send(link, name, body, waits=WAITS):
    """Déposer un fichier sans jamais en remplacer un. Le serveur recalcule l'empreinte du contenu reçu."""
    headers = {"If-None-Match": "*", "Content-Type": "application/octet-stream",
               "Content-MD5": base64.b64encode(hashlib.md5(body, usedforsecurity=False).digest()).decode()}
    try:
        call(urllib.request.Request(link + name, data=body, headers=headers, method="PUT"), waits)
    except urllib.error.HTTPError as exc:
        # Fichier déjà présent : 412, ou 403 quand la règle de conservation de l'espace répond la première.
        if exc.code != 412 and b"RetentionRuleViolation" not in exc.read():
            raise
        return False
    return True


def copy(link, backups, state, waits=WAITS):
    stamp = latest(os.listdir(backups))
    check_sums(backups, stamp)
    journal = state / "copie-captures.txt"
    sent = set(journal.read_text(encoding="ascii").split()) if journal.exists() else set()
    new, damaged = 0, []
    with tarfile.open(backups / f"archive-{stamp}.tgz", "r|gz") as archive, \
            journal.open("a", encoding="ascii", newline="\n") as done:
        for member in archive:
            match = CAPTURE.fullmatch(member.name) if member.isreg() else None
            if match is None or match[2] in sent:
                continue
            body = archive.extractfile(member).read()
            try:
                intact = hashlib.sha256(gzip.decompress(body)).hexdigest() == match[2]
            except (OSError, EOFError):
                intact = False
            if not intact:
                damaged.append(match[2])
                continue
            send(link, f"captures/{match[1]}/{match[2]}.json.gz", body, waits)
            done.write(match[2] + "\n")
            done.flush()
            sent.add(match[2])
            new += 1
    for name in (f"fluxivance-{stamp}.dump", f"SHA256SUMS-{stamp}"):
        send(link, "bases/" + name, (backups / name).read_bytes(), waits)
    report = {"at": datetime.now(UTC).isoformat(), "status": "altered" if damaged else "ok", "backup": stamp,
              "new_captures": new, "captures": len(sent), "altered_captures": damaged}
    partial = state / "copie.json.partiel"
    partial.write_text(json.dumps(report) + "\n", encoding="utf-8")
    partial.replace(state / "copie.json")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--link", type=Path, default=Path("/etc/fluxivance/copie.url"))
    parser.add_argument("--backups", type=Path, default=Path(REMOTE))
    parser.add_argument("--state", type=Path, default=Path("/var/lib/fluxivance"))
    args = parser.parse_args()
    report = copy(args.link.read_text(encoding="ascii").strip(), args.backups, args.state)
    print(json.dumps(report))
    sys.exit(report["status"] != "ok")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, tarfile.TarError) as exc:
        print(f"ÉCHEC de la copie hors de la VM : {exc}", file=sys.stderr)
        sys.exit(1)
