"""Journal des exécutions de la collecte en ligne rejouées dans l'archive locale.

Le worker local garde son propre journal (job_run) et sa logique d'échéance. Les exécutions
en ligne sont importées ici, une ligne par ligne de manifeste, en ajout seulement. Une
capture importée pointe vers son raw_snapshot ; ses observations portent known_at = fetched_at.
"""
from alembic import op

revision = "0005_collecte_en_ligne"
down_revision = "0004_prevision"


def upgrade():
    op.execute("""
        CREATE TABLE online_run (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_id text NOT NULL REFERENCES source,
            collected_by text NOT NULL,
            run_id text NOT NULL,
            run_started_at timestamptz NOT NULL,
            requested_at timestamptz,
            fetched_at timestamptz,
            status text NOT NULL
                CHECK (status IN ('ok','stale','failed','suspended','skipped','out_of_order')),
            http_status int,
            error_code text,
            rows int NOT NULL DEFAULT 0 CHECK (rows >= 0),
            attempts int NOT NULL CHECK (attempts >= 0),
            sha256 text CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            raw_id bigint UNIQUE REFERENCES raw_snapshot,
            next_attempt_at timestamptz,
            manifest_sha256 text NOT NULL UNIQUE CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
            imported_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CHECK ((status IN ('ok','stale')) = (raw_id IS NOT NULL)),
            CHECK ((status = 'skipped') = (requested_at IS NULL)),
            CHECK (requested_at IS NULL OR fetched_at IS NOT NULL),
            CHECK (requested_at IS NULL OR (run_started_at <= requested_at AND requested_at <= fetched_at)),
            CHECK (fetched_at IS NULL OR fetched_at <= imported_at)
        );
        CREATE INDEX online_run_source_time ON online_run (source_id, requested_at);
        CREATE TRIGGER immutable_online_run BEFORE UPDATE OR DELETE OR TRUNCATE ON online_run
        FOR EACH STATEMENT EXECUTE FUNCTION reject_ledger_mutation();
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fluxivance_worker') THEN
                GRANT SELECT, INSERT ON online_run TO fluxivance_worker;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'fluxivance_reader') THEN
                GRANT SELECT ON online_run TO fluxivance_reader;
            END IF;
        END $$;
    """)


def downgrade():
    raise RuntimeError("Conserver le journal des collectes en ligne et les captures qu'il relie.")
