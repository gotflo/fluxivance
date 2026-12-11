"""Crée la VM gratuite Oracle en réessayant tant que la capacité Ampere manque.

Dans la région de départ, la forme VM.Standard.A1.Flex est souvent indisponible
(« Out of host capacity »). Le script retente à intervalle régulier et s'arrête dès
que l'instance tourne. Avant chaque essai, il vérifie qu'aucune instance active ne
porte déjà le même nom : il ne crée jamais de doublon.

Il ne demande que des tailles comprises dans l'offre gratuite (2 OCPU et 12 Go au
plus depuis la réduction de 2026, disque de 50 à 200 Go). Il lit la clé d'API dans
~/.oci/config, hors du dépôt, et écrit son journal et l'adresse IP obtenue sous
data/local/, qui n'est pas suivi.

Une seule boucle à la fois : un verrou sous data/local/ empêche une seconde copie,
par exemple celle que relance la tâche Windows (oracle_launch_task.ps1). Une fois la
VM enregistrée dans data/local/oracle_vm.json, le script ne fait plus rien.

Avec --micro, le script crée à la place une VM x86 VM.Standard.E2.1.Micro (1 OCPU,
1 Go), elle aussi toujours gratuite et prise sur un autre stock que l'Ampere : nom,
verrou, journal et état distincts, pour qu'elle serve en attendant sans arrêter la
boucle Ampere.

Le kit Oracle (paquet oci) n'est pas une dépendance du produit : il s'installe dans
un environnement séparé (voir infra/DEPLOIEMENT_GRATUIT.md).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHAPE = "VM.Standard.A1.Flex"
MICRO_SHAPE = "VM.Standard.E2.1.Micro"
# Offre Always Free Ampere réduite en 2026 : 1 500 OCPU-heures et 9 000 Go-heures par mois,
# soit 2 OCPU et 12 Go en continu pour l'ensemble du compte.
FREE_OCPUS = 2
FREE_MEMORY_GB = 12
ACTIVE_STATES = {"PROVISIONING", "STARTING", "RUNNING", "STOPPING", "STOPPED", "CREATING_IMAGE", "MOVING"}


def parse_shapes(text):
    """« 2:12,1:6 » donne [(2, 12), (1, 6)], par ordre de préférence, limité à l'offre gratuite."""
    shapes = []
    for item in text.split(","):
        ocpus, _, memory = item.strip().partition(":")
        try:
            pair = (float(ocpus), float(memory))
        except ValueError:
            raise ValueError(f"Taille illisible : {item!r} (attendu OCPU:Go).") from None
        if not (1 <= pair[0] <= FREE_OCPUS and 1 <= pair[1] <= FREE_MEMORY_GB):
            raise ValueError(f"Taille hors de l'offre gratuite : {item!r}.")
        if not (1 <= pair[1] / pair[0] <= 64):
            raise ValueError(f"Mémoire par OCPU hors des limites Ampere : {item!r}.")
        shapes.append(pair)
    if not shapes:
        raise ValueError("Aucune taille demandée.")
    return shapes


def classify_error(status, code, message):
    """capacity : réessayer plus tard ; throttled : ralentir ; fatal : arrêter et corriger."""
    text = f"{code or ''} {message or ''}".lower()
    if status == 429 or "toomanyrequests" in text:
        return "throttled"
    if status in (500, 503) and "capacity" in text:
        return "capacity"
    return "fatal"


def is_transient(status):
    """Hors création : limitation de débit ou panne passagère d'Oracle, à réessayer."""
    return status == 429 or (status or 0) >= 500


def pick_image(images):
    """Image Ubuntu complète la plus récente (pas la variante Minimal)."""
    for image in images:
        if "minimal" not in (image.display_name or "").lower():
            return image
    return None


def next_delay(interval, jitter, throttled=False, rng=random):
    base = interval * 3 if throttled else interval
    return base + rng.uniform(0, jitter)


def single_instance(path):
    """Verrou exclusif tenu tant que le fichier reste ouvert ; None si une autre boucle le tient."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Journal:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def __call__(self, message):
        line = f"{utc_now()} {message}"
        print(line, flush=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--micro", action="store_true", help="VM x86 E2.1.Micro (1 OCPU, 1 Go) au lieu de l'Ampere")
    parser.add_argument("--name", help="fluxivance, ou fluxivance-micro avec --micro")
    parser.add_argument("--vcn", default="fluxivance-vcn", help="réseau créé par l'assistant Oracle")
    parser.add_argument("--shapes", default="2:12,1:6", help="OCPU:Go par ordre de préférence")
    parser.add_argument("--boot-gb", type=int, default=50)
    parser.add_argument("--ssh-key", type=Path, default=Path.home() / ".ssh" / "fluxivance_oracle.pub")
    parser.add_argument("--interval", type=int, default=600, help="secondes entre deux séries d'essais")
    parser.add_argument("--jitter", type=int, default=60)
    parser.add_argument("--max-rounds", type=int, default=0, help="0 : sans limite")
    parser.add_argument("--state", type=Path, help="data/local/oracle_vm.json (_micro avec --micro)")
    parser.add_argument("--log", type=Path, help="data/local/oracle_launch.log (_micro avec --micro)")
    parser.add_argument("--lock", type=Path, help="data/local/oracle_launch.lock (_micro avec --micro)")
    parser.add_argument("--dry-run", action="store_true", help="résout tout sans rien créer")
    return parser


def parse_args(argv=None):
    """Valeurs par défaut propres à chaque forme : la VM Micro ne partage rien avec la boucle Ampere."""
    args = build_parser().parse_args(argv)
    suffix = "_micro" if args.micro else ""
    local = ROOT / "data" / "local"
    args.shape = MICRO_SHAPE if args.micro else SHAPE
    args.name = args.name or ("fluxivance-micro" if args.micro else "fluxivance")
    args.state = args.state or local / f"oracle_vm{suffix}.json"
    args.log = args.log or local / f"oracle_launch{suffix}.log"
    args.lock = args.lock or local / f"oracle_launch{suffix}.lock"
    return args


def resolve(oci, config, args):
    # Un essai égale un appel : pas de relance interne du kit ni de disjoncteur, la boucle gère le rythme.
    once = {"retry_strategy": oci.retry.NoneRetryStrategy(),
            "circuit_breaker_strategy": oci.circuit_breaker.NoCircuitBreakerStrategy()}
    tenancy = config["tenancy"]
    identity = oci.identity.IdentityClient(config, **once)
    compute = oci.core.ComputeClient(config, **once)
    network = oci.core.VirtualNetworkClient(config, **once)
    ad = identity.list_availability_domains(tenancy).data[0].name
    images = compute.list_images(
        tenancy, operating_system="Canonical Ubuntu", operating_system_version="24.04",
        shape=args.shape, sort_by="TIMECREATED", sort_order="DESC",
    ).data
    image = pick_image(images)
    if image is None:
        raise SystemExit(f"Aucune image Ubuntu 24.04 pour la forme {args.shape}.")
    vcns = [v for v in network.list_vcns(tenancy, display_name=args.vcn).data if v.lifecycle_state == "AVAILABLE"]
    if len(vcns) != 1:
        raise SystemExit(f"Réseau {args.vcn!r} introuvable ou ambigu ({len(vcns)}).")
    subnets = [s for s in network.list_subnets(tenancy, vcn_id=vcns[0].id).data
               if s.lifecycle_state == "AVAILABLE" and not s.prohibit_public_ip_on_vnic]
    if len(subnets) != 1:
        raise SystemExit(f"Sous-réseau public introuvable ou ambigu ({len(subnets)}).")
    return {"tenancy": tenancy, "compute": compute, "network": network, "ad": ad,
            "image": image, "subnet": subnets[0]}


def active_instance(compute, tenancy, name):
    for instance in compute.list_instances(tenancy, display_name=name).data:
        if instance.lifecycle_state in ACTIVE_STATES:
            return instance
    return None


def public_ip(compute, network, tenancy, instance_id):
    for attachment in compute.list_vnic_attachments(tenancy, instance_id=instance_id).data:
        if attachment.lifecycle_state == "ATTACHED":
            return network.get_vnic(attachment.vnic_id).data.public_ip
    return None


def wait_settled(oci, compute, instance_id, journal):
    """Attend RUNNING, ou un arrêt pendant le démarrage ; au-delà de 15 min, rend l'état courant."""
    try:
        return oci.wait_until(
            compute, compute.get_instance(instance_id), max_wait_seconds=900,
            evaluate_response=lambda r: r.data.lifecycle_state in ("RUNNING", "STOPPED", "TERMINATED"),
        ).data
    except oci.exceptions.MaximumWaitTimeExceeded:
        journal("Démarrage plus long que 15 min : état relevé tel quel.")
        return compute.get_instance(instance_id).data


def record(args, ctx, instance, journal, rounds):
    instance = ctx["compute"].get_instance(instance.id).data
    ip = public_ip(ctx["compute"], ctx["network"], ctx["tenancy"], instance.id)
    state = {
        "name": instance.display_name, "instance_id": instance.id, "state": instance.lifecycle_state,
        "public_ip": ip, "shape": instance.shape,
        "ocpus": instance.shape_config.ocpus, "memory_gb": instance.shape_config.memory_in_gbs,
        "recorded_at": utc_now(), "rounds": rounds,
    }
    args.state.parent.mkdir(parents=True, exist_ok=True)
    args.state.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    journal(f"VM prête : {instance.lifecycle_state}, {state['ocpus']:g} OCPU, {state['memory_gb']:g} Go, IP {ip}.")
    return state


def launch_details(models, ctx, args, ocpus, memory, ssh_key):
    """Demande de création ; la taille ne se règle que sur une forme Flex, la Micro est fixe."""
    flexible = args.shape.endswith(".Flex")
    return models.LaunchInstanceDetails(
        availability_domain=ctx["ad"], compartment_id=ctx["tenancy"], display_name=args.name, shape=args.shape,
        shape_config=models.LaunchInstanceShapeConfigDetails(ocpus=ocpus, memory_in_gbs=memory) if flexible else None,
        source_details=models.InstanceSourceViaImageDetails(image_id=ctx["image"].id, boot_volume_size_in_gbs=args.boot_gb),
        create_vnic_details=models.CreateVnicDetails(subnet_id=ctx["subnet"].id, assign_public_ip=True),
        metadata={"ssh_authorized_keys": ssh_key},
    )


def launch(oci, ctx, args, ocpus, memory, ssh_key):
    details = launch_details(oci.core.models, ctx, args, ocpus, memory, ssh_key)
    return ctx["compute"].launch_instance(details).data


def main(argv=None):
    args = parse_args(argv)
    # La Micro a une taille fixe (1 OCPU, 1 Go) : --shapes ne vaut que pour l'Ampere.
    shapes = [(1.0, 1.0)] if args.micro else parse_shapes(args.shapes)
    if not 50 <= args.boot_gb <= 200:
        raise SystemExit("Disque hors de l'offre gratuite (50 à 200 Go).")
    ssh_key = args.ssh_key.read_text(encoding="ascii").strip()
    if not ssh_key.startswith(("ssh-rsa ", "ssh-ed25519 ", "ecdsa-")):
        raise SystemExit("Clé SSH publique illisible.")

    lock = None
    if not args.dry_run:
        lock = single_instance(args.lock)
        if lock is None:
            print("Une autre boucle tourne déjà : rien à faire.")
            return 0
        if args.state.exists():
            print(f"VM déjà enregistrée dans {args.state} : rien à faire.")
            return 0

    import oci  # environnement séparé, pas une dépendance du produit

    config = oci.config.from_file()
    oci.config.validate_config(config)
    journal = Journal(args.log)
    if sys.stderr is None:  # lancé sans console (pythonw) : les erreurs imprévues vont au journal
        sys.stderr = args.log.open("a", encoding="utf-8")
    ctx = resolve(oci, config, args)
    journal(f"Cible : {args.name}, {ctx['ad']}, image {ctx['image'].display_name}, "
            f"sous-réseau {ctx['subnet'].display_name}, "
            f"{'forme ' + args.shape if args.micro else 'tailles ' + args.shapes}, disque {args.boot_gb} Go.")
    if args.dry_run:
        existing = active_instance(ctx["compute"], ctx["tenancy"], args.name)
        journal(f"Essai à blanc : instance active existante : {existing.lifecycle_state if existing else 'aucune'}.")
        return 0

    rounds = 0
    while True:
        rounds += 1
        try:
            outcome = run_round(oci, ctx, args, shapes, ssh_key, journal, rounds)
        except oci.exceptions.ServiceError as error:
            if not is_transient(error.status):
                journal(f"Arrêt : {error.status} {error.code}, {error.message}")
                return 2
            journal(f"Série {rounds} : erreur passagère d'Oracle ({error.status} {error.code}).")
            outcome = "throttled" if error.status == 429 else "retry"
        except (oci.exceptions.RequestException, oci.exceptions.ConnectTimeout, OSError) as error:
            journal(f"Série {rounds} : réseau indisponible ({type(error).__name__}).")
            outcome = "retry"
        if outcome == "done":
            return 0
        if args.max_rounds and rounds >= args.max_rounds:
            journal(f"Arrêt après {rounds} séries sans capacité.")
            return 1
        delay = next_delay(args.interval, args.jitter, outcome == "throttled")
        journal(f"Prochaine série dans {delay / 60:.0f} min.")
        time.sleep(delay)


def shape_for_round(shapes, rounds):
    """Un seul essai par série, en alternant les tailles : Oracle refuse (429) les créations rapprochées."""
    return shapes[(rounds - 1) % len(shapes)]


def run_round(oci, ctx, args, shapes, ssh_key, journal, rounds):
    """Une série : « done », « retry » ou « throttled ». Une erreur à corriger remonte."""
    existing = active_instance(ctx["compute"], ctx["tenancy"], args.name)
    if existing is not None:
        journal(f"Instance {args.name!r} déjà présente ({existing.lifecycle_state}) : aucun nouvel essai.")
        if existing.lifecycle_state in ("PROVISIONING", "STARTING"):
            existing = wait_settled(oci, ctx["compute"], existing.id, journal)
        record(args, ctx, existing, journal, rounds)
        return "done"
    ocpus, memory = shape_for_round(shapes, rounds)
    try:
        instance = launch(oci, ctx, args, ocpus, memory, ssh_key)
    except oci.exceptions.ServiceError as error:
        kind = classify_error(error.status, error.code, error.message)
        journal(f"Série {rounds}, {ocpus:g} OCPU {memory:g} Go : {kind} ({error.status} {error.code}).")
        if kind == "fatal":
            raise
        return "throttled" if kind == "throttled" else "retry"
    journal(f"Création acceptée : {ocpus:g} OCPU {memory:g} Go, attente du démarrage.")
    settled = wait_settled(oci, ctx["compute"], instance.id, journal)
    if settled.lifecycle_state == "TERMINATED":
        journal("Instance supprimée par Oracle pendant le démarrage : nouvel essai à la série suivante.")
        return "retry"
    record(args, ctx, settled, journal, rounds)
    return "done"


if __name__ == "__main__":
    sys.exit(main())
