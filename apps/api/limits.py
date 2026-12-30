"""Limite de lectures par visiteur : celui qui en demande trop ne prive pas les autres du site.

Derrière le serveur web, toutes les connexions viennent de lui. L'adresse du visiteur est alors celle qu'il annonce dans
X-Forwarded-For. Elle n'est crue que si la connexion vient d'un réseau de FLUXIVANCE_TRUSTED_PROXIES : sinon, il suffirait
d'en inventer une à chaque demande pour ne jamais atteindre la limite.

L'adresse ne sert qu'à compter. Elle reste en mémoire deux minutes environ et n'est écrite nulle part.

Toutes les lectures ne demandent pas le même travail : chacune compte selon ce qu'elle fait faire à la machine, et une
réponse déjà calculée ne compte que pour une.
"""
import asyncio
import math
import os
from collections import Counter
from ipaddress import ip_address, ip_network
from threading import Lock
from time import monotonic


def networks(text):
    return tuple(ip_network(part.strip()) for part in text.split(",") if part.strip())


TRUSTED = networks(os.getenv("FLUXIVANCE_TRUSTED_PROXIES", ""))


def _address(text):
    try:
        address = ip_address(text.strip().partition("%")[0])
    except ValueError:
        return None
    return getattr(address, "ipv4_mapped", None) or address


def visitor(request, trusted=TRUSTED):
    """Clé sous laquelle compter cette lecture."""
    peer = request.client.host if request.client else "unknown"
    address = _address(peer)
    if address and any(address in network for network in trusted):
        # La dernière adresse est celle que notre serveur web a vue ; les précédentes viennent du visiteur.
        announced = ",".join(request.headers.getlist("x-forwarded-for")).rpartition(",")[2]
        address = _address(announced) or address
    if address is None:
        return peer
    # Un abonné IPv6 dispose d'un bloc /64 entier : en changer l'adresse ne remet pas le compteur à zéro.
    return str(ip_network((address, 64), strict=False)) if address.version == 6 else str(address)


def _whole(text):
    return int(text) if text and text.isascii() and text.isdigit() and len(text) < 6 else 0


def cost(path, asked):
    """Nombre de lectures que vaut un calcul : une unité représente environ 25 ms du processeur de la petite VM."""
    if path == "/api/v1/validation/metrics":
        # Un établissement ou un indicateur précis divise le travail par trois.
        return 60 // 3 ** sum(bool(asked.get(name)) for name in ("site", "metric"))
    if path == "/api/v1/reports/export":
        return 20
    if path == "/api/v1/assistant/query":
        # Une question peut demander le bilan d'un indicateur.
        return 25
    if path == "/api/v1/context":
        return 10 if asked.get("from") else 1
    if path.endswith(("/history", "/forecasts")):
        return 3 + min(_whole(asked.get("limit")), 10_000) // 100
    return 1


HEAVY = {"/api/v1/validation/metrics", "/api/v1/reports/export"}


class Together:
    """Demandes en cours par visiteur, de l'arrivée à la fin de l'envoi.

    Un calcul commencé va à son terme même si le visiteur s'en va : sans cette borne, il suffirait de demander et de
    raccrocher deux cents fois pour que l'API n'ait plus de place pour personne.
    """

    def __init__(self, per_visitor):
        self.per_visitor = per_visitor
        self.present = Counter()

    def enter(self, client):
        if self.present[client] >= self.per_visitor:
            return False
        self.present[client] += 1
        return True

    def leave(self, client):
        self.present[client] -= 1
        if not self.present[client]:
            del self.present[client]


class Queue:
    """Un seul gros calcul à la fois, quelques autres patientent, le reste est prié de revenir.

    Sans cette file, des demandes venues de nombreuses adresses prendraient ensemble le processeur et les connexions.
    """

    def __init__(self, waiting=6, patience=12):
        self.waiting, self.patience = waiting, patience
        self.present = 0
        self.turn = asyncio.Semaphore(1)

    async def run(self, compute):
        """Résultat du calcul, ou None si la file est pleine ou l'attente trop longue."""
        if self.present > self.waiting:
            return None
        self.present += 1
        try:
            try:
                await asyncio.wait_for(self.turn.acquire(), self.patience)
            except TimeoutError:
                return None
            try:
                return await compute()
            finally:
                self.turn.release()
        finally:
            self.present -= 1


class RateLimiter:
    """Une rafale de `per_minute` lectures au plus, puis ce rythme en moyenne, pour chaque visiteur (HTTP 429 au-delà).

    Deux compteurs suffisent : la minute en cours, et la précédente dont le poids diminue de seconde en seconde. Un
    visiteur ne coûte qu'un nombre, et ceux qui ne reviennent pas sont oubliés sans parcourir la liste.
    """

    def __init__(self, per_minute, clock=monotonic):
        self.per_minute = per_minute
        self.clock = clock
        self.started = clock()
        self.current, self.previous = {}, {}
        self.lock = Lock()

    def allow(self, client, units=1):
        """Lecture acceptée ou non, et secondes à attendre avant la prochaine."""
        if self.per_minute <= 0:
            return True, 0
        units = min(units, self.per_minute)
        with self.lock:
            elapsed = self.clock() - self.started
            if elapsed >= 60:
                self.previous = self.current if elapsed < 120 else {}
                self.current = {}
                self.started += elapsed // 60 * 60
                elapsed %= 60
            seen, before = self.current.get(client, 0), self.previous.get(client, 0)
            room = self.per_minute - units - seen
            if before * (1 - elapsed / 60) <= room:
                self.current[client] = seen + units
                return True, 0
        if room >= 0:
            wait = 60 * (1 - room / before) - elapsed
        else:
            wait = 60 - elapsed + 60 * (1 - (self.per_minute - units) / seen)
        return False, max(1, math.ceil(wait))
