"""Mémoire courte des lectures publiques, partagée entre les lecteurs.

Les données changent au plus toutes les quelques minutes, alors que chaque lecture coûte plusieurs requêtes SQL. Des
lecteurs simultanés de la même adresse attendent donc un seul calcul et reçoivent la même réponse, gardée quelques
secondes. Seules les lectures sans identité y passent : ni l'administration, ni l'assistant, ni les exports, ni l'état
de santé. Une erreur n'est jamais gardée.

Une liste de prévisions dépasse 400 Ko : elle est compressée une seule fois, pour tous ceux qui l'acceptent.
"""
import asyncio
import gzip
import re
from dataclasses import dataclass
from time import monotonic

from starlette.responses import Response

SHARED = re.compile(r"/api/v1/(territories|sites(/.+)?|archive/coverage|health/collections|sources|engine|context|"
                    r"validation/metrics|forecasts/.+)")
PACK_FROM = 1_000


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
    def __init__(self, seconds, max_bytes=16_000_000):
        self.seconds = seconds
        self.max_bytes = max_bytes
        self.saved = {}
        self.pending = {}

    def accepts(self, request):
        return self.seconds > 0 and request.method == "GET" and SHARED.fullmatch(request.url.path) is not None

    def keep(self, key, copy):
        now = monotonic()
        self.saved = {k: v for k, v in self.saved.items() if v[0] > now}
        if sum(v[1].size for v in self.saved.values()) + copy.size <= self.max_bytes:
            self.saved[key] = (now + self.seconds, copy)

    async def serve(self, key, compute, gzipped=False):
        saved = self.saved.get(key)
        if saved and saved[0] > monotonic():
            return saved[1].response(gzipped)
        if key in self.pending:
            # `shield` : un lecteur qui abandonne n'annule pas l'attente des autres.
            copy = await asyncio.shield(self.pending[key])
            return copy.response(gzipped) if copy else await compute()
        pending = self.pending[key] = asyncio.get_running_loop().create_future()
        copy = None
        try:
            copy = await Copy.read(await compute())
            if copy.status == 200:
                self.keep(key, copy)
            return copy.response(gzipped)
        finally:
            # Calcul interrompu : ceux qui attendaient reçoivent None et lisent par eux-mêmes.
            del self.pending[key]
            pending.set_result(copy)
