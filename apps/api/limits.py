"""Limite de lectures par visiteur : celui qui en demande trop ne prive pas les autres du site.

Derrière le serveur web, toutes les connexions viennent de lui. L'adresse du visiteur est alors celle qu'il annonce dans
X-Forwarded-For. Elle n'est crue que si la connexion vient d'un réseau de FLUXIVANCE_TRUSTED_PROXIES : sinon, il suffirait
d'en inventer une à chaque demande pour ne jamais atteindre la limite.

L'adresse ne sert qu'à compter. Elle reste en mémoire deux minutes environ et n'est écrite nulle part.
"""
import math
import os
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

    def allow(self, client):
        """Lecture acceptée ou non, et secondes à attendre avant la prochaine."""
        if self.per_minute <= 0:
            return True, 0
        with self.lock:
            elapsed = self.clock() - self.started
            if elapsed >= 60:
                self.previous = self.current if elapsed < 120 else {}
                self.current = {}
                self.started += elapsed // 60 * 60
                elapsed %= 60
            seen, before = self.current.get(client, 0), self.previous.get(client, 0)
            room = self.per_minute - 1 - seen
            if before * (1 - elapsed / 60) <= room:
                self.current[client] = seen + 1
                return True, 0
        if room >= 0:
            wait = 60 * (1 - room / before) - elapsed
        else:
            wait = 60 - elapsed + 60 * (1 - (self.per_minute - 1) / seen)
        return False, max(1, math.ceil(wait))
