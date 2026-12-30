FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 PYTHONPATH=/app
WORKDIR /app
COPY apps/api/requirements.txt /tmp/api.txt
COPY services/collectors/requirements.txt /tmp/collectors.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check --require-hashes -r /tmp/api.txt -r /tmp/collectors.txt && python -m pip check
COPY apps/api/ apps/api/
COPY packages/ packages/
COPY ml/ ml/
COPY services/ services/
COPY config/ config/
# La porte des prévisions exige le fichier de la décision G1.
COPY docs/decisions/ docs/decisions/
COPY migrations/ migrations/
COPY scripts/__init__.py scripts/provision_reader.py scripts/import_online_archive.py scripts/online_control.py scripts/verify_archive.py scripts/
COPY alembic.ini .
COPY infra/entrypoint.py infra/entrypoint.py
RUN groupadd --gid 10001 fluxivance && useradd --no-create-home --uid 10001 --gid 10001 fluxivance && mkdir -p data/archive data/local && chown -R 10001:10001 data
USER 10001:10001
ENTRYPOINT ["python", "-m", "infra.entrypoint"]

# Service de prévision : la même image avec LightGBM, dont la bibliothèque OpenMP manque à l'image Python allégée.
# Le collecteur et l'API gardent l'image légère.
FROM app AS forecast
USER 0
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir --disable-pip-version-check --require-hashes -r ml/classical/requirements.txt && python -m pip check
USER 10001:10001
