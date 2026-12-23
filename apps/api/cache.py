"""Mémoire courte des lectures publiques, partagée entre les lecteurs.

Les données changent au plus toutes les quelques minutes, alors que chaque lecture coûte plusieurs requêtes SQL. Des
lecteurs simultanés de la même adresse attendent donc un seul calcul et reçoivent la même réponse, gardée quelques
secondes. Seules les lectures sans identité y passent : ni l'administration, ni l'assistant, ni les exports, ni l'état
de santé. Une erreur n'est jamais gardée.

Une réponse un peu ancienne reste servie pendant une minute au plus, le temps qu'une seule tâche la recalcule : sur une
petite machine dont le processeur est bridé, personne n'attend ce calcul, et une panne passagère de la base ne se voit pas.
Dès qu'un nouveau relevé est connu, les réponses calculées avant lui ne servent plus.

Une liste de prévisions dépasse 400 Ko : elle est compressée une seule fois, pour tous ceux qui l'acceptent.
"""
import asyncio
import gzip
import logging
import re
from dataclasses import dataclass
from time import monotonic

from starlette.responses import Response

SHARED = re.compile(r"/api/v1/(territories|sites(/.+)?|archive/coverage|health/collections|sources|engine|context|"
                    r"validation/metrics|forecasts/.+)")
PACK_FROM = 1_000
log = logging.getLogger("fluxivance.api")


@dataclass(frozen=True)
class Copy:
    status: int
    headers: dict
    body: bytes
    packed: bytes | None = None

    @classmethod
    async def read(cls, response):
        body = b"".join([chunk async for chunk in response.body_iterator])
        headers = {k: v for k, v in response.headers.items() if k != "content-length"}
        packed = None
        if len(body) >= PACK_FROM and "content-encoding" not in headers:
            # Hors de la boucle : les autres lecteurs ne patientent pas pendant la compression.
            packed = await asyncio.to_thread(gzip.compress, body, 6, mtime=0)
            headers["vary"] = "Accept-Encoding"
        return cls(response.status_code, headers, body, packed)

    @property
    def size(self):
        return len(self.body) + len(self.packed or b"")

    def response(self, gzipped=False):
        if gzipped and self.packed:
            return Response(self.packed, self.status, {**self.headers, "content-encoding": "gzip"})
        return Response(self.body, self.status, self.headers)


class ResponseCache:
    def __init__(self, seconds, max_bytes=16_000_000, grace=60):
        self.seconds = seconds
        self.grace = grace
        self.max_bytes = max_bytes
        self.saved = {}
        self.pending = {}
        self.reading = None

    def accepts(self, request):
        return self.seconds > 0 and request.method == "GET" and SHARED.fullmatch(request.url.path) is not None

    def follow(self, reading):
        """Heure du dernier relevé, lue par l'état de santé : elle fait partie de la clé des réponses."""
        self.reading = reading

    def keep(self, key, copy):
        now = monotonic()
        self.saved = {k: v for k, v in self.saved.items() if k != key and v[0] + self.grace > now}
        size = copy.size + sum(v[1].size for v in self.saved.values())
        # Mémoire pleine : la réponse la plus ancienne laisse sa place.
        for old in sorted(self.saved, key=lambda k: self.saved[k][0]):
            if size <= self.max_bytes:
                break
            size -= self.saved.pop(old)[1].size
        if size <= self.max_bytes:
            self.saved[key] = (now + self.seconds, copy)

    async def refresh(self, key, compute):
        try:
            copy = await Copy.read(await compute())
            if copy.status == 200:
                self.keep(key, copy)
            return copy
        except Exception:
            # Sans lecteur en attente, personne d'autre ne signalerait l'échec.
            log.exception("Recalcul en échec : %s", key[0][0])
            raise
        finally:
            del self.pending[key]

    async def serve(self, key, compute, gzipped=False):
        key, now = (key, self.reading), monotonic()
        until, copy = self.saved.get(key, (0, None))
        if copy and until > now:
            return copy.response(gzipped)
        task = self.pending.get(key)
        if task is None:
            task = self.pending[key] = asyncio.create_task(self.refresh(key, compute))
            task.add_done_callback(lambda done: done.cancelled() or done.exception())
        if copy and until + self.grace > now:
            return copy.response(gzipped)
        # `shield` : un lecteur qui abandonne n'interrompt pas le calcul attendu par les autres.
        return (await asyncio.shield(task)).response(gzipped)
