"""Préparer les secrets du projet Compose sans modifier les secrets existants."""
import os
import re
import secrets
import subprocess
from pathlib import Path


FOLDER = Path(__file__).resolve().parents[1]/"data/compose-secrets"


def main():
    FOLDER.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "nt":
        # Les noms d'utilisateur peuvent contenir des espaces ou des accents.
        identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"], encoding="utf-8",
                                           errors="replace")
        sid = re.search(r"S-1-[0-9-]+", identity)
        if not sid:
            raise RuntimeError("Identifiant de sécurité Windows indisponible.")
        subprocess.run(["icacls", str(FOLDER), "/inheritance:r", "/grant:r",
                        f"*{sid[0]}:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F"],
                       stdout=subprocess.DEVNULL, check=True)
    else:
        FOLDER.chmod(0o700)
    for name in ("db_admin", "db_worker", "db_reader", "operator_token"):
        path = FOLDER/name
        if path.is_symlink() or path.exists() and not re.fullmatch(r"[0-9a-f]{64}", path.read_text().strip()):
            raise RuntimeError(f"Secret existant {name} non conforme. Conserver la version associée au volume.")
        if not path.exists():
            with os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), "w", encoding="ascii") as out:
                out.write(secrets.token_hex(32)+"\n")
        if os.name != "nt":
            # Le répertoire hôte est privé. Le fichier est monté individuellement
            # en lecture seule pour le UID de chaque service autorisé.
            path.chmod(0o444)
    print("Les quatre secrets Compose sont prêts dans le répertoire privé data/compose-secrets.")


if __name__ == "__main__":
    main()
