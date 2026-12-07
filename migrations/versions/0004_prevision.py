"""Prépare le registre de prévision et de vérification, sans programmer de worker."""

from alembic import op

revision = "0004_prevision"
down_revision = "0003_contrat_requis"


def upgrade():
    op.execute("""
        CREATE TABLE model_registry (
            version text PRIMARY KEY, family text NOT NULL, configuration jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        );
        INSERT INTO model_registry (version,family,configuration) VALUES
            ('persistence-v1','baseline','{"period_hours": 0}'),
            ('daily-naive-v1','baseline','{"period_hours": 24,"required_valid_hours": 168}'),
            ('weekly-naive-v1','baseline','{"period_hours": 168,"required_valid_hours": 168}');
        CREATE TABLE feature_snapshot (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_id text NOT NULL, site_id text NOT NULL,
            metric text NOT NULL CHECK (metric IN ('patients_waiting','patients_present','occupancy_pct')),
            origin_at timestamptz NOT NULL, cutoff_at timestamptz NOT NULL, latest_known_at timestamptz NOT NULL,
            feature_version text NOT NULL, feature_values jsonb NOT NULL,
            source_revision_ids bigint[] NOT NULL CHECK (cardinality(source_revision_ids)>0),
            sha256 text UNIQUE NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            FOREIGN KEY (source_id,site_id) REFERENCES site,
            CHECK (origin_at<=latest_known_at AND latest_known_at<=cutoff_at),
            UNIQUE (id,source_id,site_id,metric,origin_at,cutoff_at)
        );
        CREATE FUNCTION verify_feature_sources() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF (SELECT count(*) FROM ed_observation o WHERE o.id=ANY(NEW.source_revision_ids)
                AND o.source_id=NEW.source_id AND o.site_id=NEW.site_id AND o.known_at<=NEW.cutoff_at
                AND o.observed_at<=o.known_at AND o.observed_at<=NEW.origin_at) <> cardinality(NEW.source_revision_ids)
               OR (SELECT max(known_at) FROM ed_observation WHERE id=ANY(NEW.source_revision_ids))
                  IS DISTINCT FROM NEW.latest_known_at
               OR (SELECT max(observed_at) FROM ed_observation WHERE id=ANY(NEW.source_revision_ids))
                  IS DISTINCT FROM NEW.origin_at THEN
                RAISE EXCEPTION 'Provenance temporelle du contexte invalide' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER feature_sources BEFORE INSERT ON feature_snapshot
        FOR EACH ROW EXECUTE FUNCTION verify_feature_sources();
        CREATE TABLE forecast (
            id uuid PRIMARY KEY, run_id uuid NOT NULL, source_id text NOT NULL, site_id text NOT NULL, metric text NOT NULL,
            origin_at timestamptz NOT NULL, cutoff_at timestamptz NOT NULL, generated_at timestamptz NOT NULL,
            target_at timestamptz NOT NULL, horizon_h int NOT NULL CHECK (horizon_h IN (1,3,6,12,24)),
            lead_min double precision GENERATED ALWAYS AS (extract(epoch FROM (target_at-generated_at))/60) STORED,
            model_version text NOT NULL REFERENCES model_registry, feature_id bigint NOT NULL,
            point double precision CHECK (point>=0 AND point<'Infinity'::float8),
            baseline double precision CHECK (baseline>=0 AND baseline<'Infinity'::float8),
            q10 double precision, q90 double precision, risk double precision CHECK (risk BETWEEN 0 AND 1),
            status text NOT NULL CHECK (status IN ('experimental','qualified','abstained')), abstention_reason text,
            sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            FOREIGN KEY (feature_id,source_id,site_id,metric,origin_at,cutoff_at)
                REFERENCES feature_snapshot(id,source_id,site_id,metric,origin_at,cutoff_at),
            CHECK (origin_at<=cutoff_at AND cutoff_at<=generated_at AND generated_at<target_at),
            CHECK (target_at-origin_at = horizon_h * interval '1 hour'),
            CHECK ((status='abstained')=(point IS NULL) AND (status='abstained')=(abstention_reason IS NOT NULL)),
            CHECK ((q10 IS NULL)=(q90 IS NULL) AND
                (q10 IS NULL OR (point IS NOT NULL AND q10>=0 AND q10<=point AND q90>=point AND q90<'Infinity'::float8))),
            UNIQUE (run_id,source_id,site_id,metric,horizon_h)
        );
        CREATE TABLE observation_target (
            source_id text NOT NULL, site_id text NOT NULL, metric text NOT NULL,
            observed_at timestamptz NOT NULL, target_at timestamptz NOT NULL,
            PRIMARY KEY (source_id,site_id,metric,observed_at),
            CHECK (abs(extract(epoch FROM (observed_at-target_at))) <= 600)
        );
        CREATE TABLE evaluation (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, forecast_id uuid NOT NULL REFERENCES forecast,
            revision int NOT NULL CHECK (revision>=1), evaluator_version text NOT NULL,
            status text NOT NULL CHECK (status IN ('pending','verified','missing','invalid','conflict')),
            observation_id bigint REFERENCES ed_observation, matched_at timestamptz NOT NULL,
            actual double precision, error double precision, delta_seconds double precision,
            abs_error double precision GENERATED ALWAYS AS (abs(error)) STORED,
            sq_error double precision GENERATED ALWAYS AS (error*error) STORED,
            covered boolean, reason text, sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            CHECK ((status='verified')=(actual IS NOT NULL) AND (status='verified')=(error IS NOT NULL)),
            CHECK ((status='verified')=(observation_id IS NOT NULL) AND (status='verified')=(delta_seconds IS NOT NULL)),
            CHECK (abs(delta_seconds)<=600), UNIQUE (forecast_id,revision)
        );
        CREATE INDEX forecast_by_target ON forecast (target_at,source_id,site_id,metric,horizon_h,model_version);
        CREATE FUNCTION verify_evaluation_observation() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            f forecast%ROWTYPE;
            actual_value double precision;
            sample_time timestamptz;
        BEGIN
            SELECT * INTO STRICT f FROM forecast WHERE id=NEW.forecast_id;
            IF f.status='abstained' OR NEW.matched_at<f.target_at THEN
                RAISE EXCEPTION 'Prévision inéligible au rapprochement' USING ERRCODE='23514';
            END IF;
            IF NEW.status='verified' THEN
                SELECT CASE f.metric WHEN 'patients_waiting' THEN o.patients_waiting
                    WHEN 'patients_present' THEN o.patients_present ELSE o.occupancy_pct END, o.observed_at
                INTO actual_value,sample_time FROM ed_observation o JOIN observation_target t
                    ON t.source_id=o.source_id AND t.site_id=o.site_id AND t.observed_at=o.observed_at
                WHERE o.id=NEW.observation_id AND o.source_id=f.source_id AND o.site_id=f.site_id
                    AND o.known_at<=NEW.matched_at AND o.observed_at>f.generated_at AND o.known_at>f.generated_at
                    AND o.observed_at<=NEW.matched_at AND t.metric=f.metric AND t.target_at=f.target_at;
                IF NOT FOUND OR actual_value IS NULL OR actual_value IS DISTINCT FROM NEW.actual OR
                    NEW.delta_seconds IS DISTINCT FROM extract(epoch FROM (sample_time-f.target_at))::float8 OR
                    NEW.error IS DISTINCT FROM f.point-actual_value OR
                    NEW.covered IS DISTINCT FROM (actual_value BETWEEN f.q10 AND f.q90) THEN
                    RAISE EXCEPTION 'Observation ou calcul incompatible avec la prévision' USING ERRCODE='23514';
                END IF;
            ELSIF NEW.status IN ('missing','invalid','conflict') AND
                  NEW.matched_at-f.target_at < interval '24 hours' THEN
                RAISE EXCEPTION 'Délai de grâce en cours' USING ERRCODE='23514';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER verify_match BEFORE INSERT ON evaluation FOR EACH ROW EXECUTE FUNCTION verify_evaluation_observation();
        CREATE FUNCTION reject_ledger_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Registre en ajout seulement' USING ERRCODE='55000';
        END $$;
    """)
    for table in ("model_registry", "feature_snapshot", "forecast", "observation_target", "evaluation"):
        op.execute(f"""
            CREATE TRIGGER immutable_{table} BEFORE UPDATE OR DELETE OR TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION reject_ledger_mutation()
        """)


def downgrade():
    raise RuntimeError("Conserver les observations et leurs preuves de prévision et d’évaluation.")
