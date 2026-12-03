"""Archive des relevés hospitaliers de la phase S1."""
from alembic import op

revision = "0001_collecte"
down_revision = None


def upgrade():
    op.execute("""
        CREATE TABLE territory (id text PRIMARY KEY, timezone text NOT NULL);
        CREATE TABLE source (
            id text PRIMARY KEY, url text NOT NULL, attribution text NOT NULL
        );
        CREATE TABLE site (
            source_id text REFERENCES source, id text, territory_id text REFERENCES territory,
            name text NOT NULL, lat double precision NOT NULL, lon double precision NOT NULL,
            PRIMARY KEY (source_id, id)
        );
        CREATE TABLE raw_snapshot (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_id text NOT NULL REFERENCES source, fetched_at timestamptz NOT NULL,
            http_status int NOT NULL, sha256 text NOT NULL, uri text NOT NULL,
            schema_version text NOT NULL, provider_fetched_at timestamptz NOT NULL,
            provider_stale boolean NOT NULL, stale_at_fetch boolean NOT NULL,
            UNIQUE (source_id, fetched_at, sha256)
        );
        CREATE TABLE ed_observation (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, source_id text NOT NULL,
            site_id text NOT NULL, observed_at timestamptz NOT NULL, known_at timestamptz NOT NULL,
            ingested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            revision int NOT NULL CHECK (revision >= 1), raw_id bigint NOT NULL REFERENCES raw_snapshot,
            measure_sha256 text NOT NULL, patients_present int, patients_waiting int,
            stretchers_functional int, occupied int, occupancy_pct double precision,
            over24h int, over48h int, stay_stretcher_h double precision,
            stay_ambulatory_h double precision, quality_flags text[] NOT NULL,
            FOREIGN KEY (source_id, site_id) REFERENCES site,
            UNIQUE (source_id, site_id, observed_at, revision)
        );
        CREATE TABLE job_run (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, source_id text NOT NULL REFERENCES source,
            started_at timestamptz NOT NULL DEFAULT clock_timestamp(), finished_at timestamptz,
            status text NOT NULL, rows int, error_code text, http_status int,
            raw_id bigint REFERENCES raw_snapshot, next_attempt_at timestamptz NOT NULL
        );
        CREATE INDEX job_source_time ON job_run (source_id, started_at DESC)
    """)


def downgrade():
    raise RuntimeError("Cette migration contient des observations archivées. Conserver la base.")
