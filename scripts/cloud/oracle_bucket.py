"""Créer l'espace privé des sauvegardes chez Oracle et un lien limité pour y écrire ou y lire.

À lancer sur le poste avec data/local/oci-venv, qui lit ~/.oci/config hors du dépôt. Le lien vaut un mot de
passe : il est écrit dans un fichier, jamais affiché. Le lien d'écriture ne permet ni de lire ni de supprimer.
"""
import argparse
from datetime import UTC, datetime, timedelta
from pathlib import Path


BUCKET = "fluxivance-sauvegardes"
KEEP_DAYS = 30


def ensure_bucket(oci, storage, namespace, compartment):
    """Espace privé dont aucun fichier ne peut être remplacé ni supprimé pendant 30 jours."""
    models = oci.object_storage.models
    try:
        bucket = storage.get_bucket(namespace, BUCKET).data
        created = False
    except oci.exceptions.ServiceError as exc:
        if exc.status != 404:
            raise
        bucket = storage.create_bucket(namespace, models.CreateBucketDetails(
            name=BUCKET, compartment_id=compartment, storage_tier="Standard", public_access_type="NoPublicAccess")).data
        created = True
    if bucket.public_access_type != "NoPublicAccess":
        raise ValueError(f"L'espace {BUCKET} est public : rien n'y sera envoyé.")
    if not storage.list_retention_rules(namespace, BUCKET).data.items:
        storage.create_retention_rule(namespace, BUCKET, models.CreateRetentionRuleDetails(
            display_name="conserver-30-jours", duration=models.Duration(time_amount=KEEP_DAYS, time_unit="DAYS")))
    return created


def create_link(oci, storage, namespace, usage, days):
    models = oci.object_storage.models
    writing = usage == "ecriture"
    now = datetime.now(UTC)
    link = storage.create_preauthenticated_request(namespace, BUCKET, models.CreatePreauthenticatedRequestDetails(
        name=f"{usage}-{now:%Y%m%dT%H%M%SZ}", access_type="AnyObjectWrite" if writing else "AnyObjectRead",
        bucket_listing_action=None if writing else "ListObjects", time_expires=now + timedelta(days=days))).data
    return link.full_path or storage.base_client.endpoint + link.access_uri, link.time_expires


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("usage", choices=("ecriture", "lecture"))
    parser.add_argument("--out", type=Path, required=True, help="Fichier du lien, hors du dépôt ou sous data/local.")
    parser.add_argument("--days", type=int, help="Durée du lien : 730 jours en écriture, 1 en lecture.")
    args = parser.parse_args()
    import oci

    config = oci.config.from_file()
    storage = oci.object_storage.ObjectStorageClient(config, timeout=(10, 60))
    namespace = storage.get_namespace().data
    created = ensure_bucket(oci, storage, namespace, config["tenancy"])
    url, expires = create_link(oci, storage, namespace, args.usage,
                               args.days or (730 if args.usage == "ecriture" else 1))
    with args.out.open("x", encoding="ascii", newline="\n") as out:
        out.write(url + "\n")
    print(f"Espace {BUCKET} : {'créé' if created else 'déjà présent'}, privé, {config['region']}.")
    print(f"Lien {'de lecture' if args.usage == 'lecture' else "d'écriture"} écrit, valable jusqu'au {expires:%Y-%m-%d}.")


if __name__ == "__main__":
    main()
