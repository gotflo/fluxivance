"""Mémoire courte des lectures publiques, partagée entre les lecteurs.

Les données changent au plus toutes les quelques minutes, alors que chaque lecture coûte plusieurs requêtes SQL. Des
lecteurs simultanés de la même adresse attendent donc un seul calcul et reçoivent la même réponse, gardée quelques
secondes. Seules les lectures sans identité y passent : ni l'administration, ni l'assistant, ni les exports, ni l'état
de santé. Une erreur n'est jamais gardée.
"""
import asyncio
import re
from dataclasses import dataclass
from time import monotonic

from starlette.responses import Response

SHARED = re.compile(r"/api/v1/(territories|sites(/.+)?|archive/coverage|health/collections|sources|engine|context|"
                    r"validation/metrics|forecasts/.+)")


@dataclass(frozen=True)
class Copy:
    status: int
    headers: dict
    body: bytes

    @classmethod
    async def read(cls, response):
        body = b"".join([chunk async for chunk in response.body_iterator])
        return cls(response.status_code, dict(response.headers), body)

    def response(self):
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
        if sum(len(v[1].body) for v in self.saved.values()) + len(copy.body) <= self.max_bytes:
            self.saved[key] = (now + self.seconds, copy)

    async def serve(self, key, compute):
        saved = self.saved.get(key)
        if saved and saved[0] > monotonic():
            return saved[1].response()
        if key in self.pending:
            # `shield` : un lecteur qui abandonne n'annule pas l'attente des autres.
            copy = await asyncio.shield(self.pending[key])
            return copy.response() if copy else await compute()
        pending = self.pending[key] = asyncio.get_running_loop().create_future()
        copy = None
        try:
            copy = await Copy.read(await compute())
            if copy.status == 200:
                self.keep(key, copy)
            return copy.response()
        finally:
            # Calcul interrompu : ceux qui attendaient reçoivent None et lisent par eux-mêmes.
            del self.pending[key]
            pending.set_result(copy)
