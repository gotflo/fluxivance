"""Émission des prévisions dans le registre en ajout seulement : modèles simples et modèles en ombre."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from ml.baselines.hospital import predict
from packages.features.hospital import as_utc, build, digest


def require_fixture(db, production=False):
    """Hors base synthétique, l'écriture exige l'appel explicite du worker après la décision G1."""
    name = db.execute("SELECT current_database()").fetchone()[0]
    if name == "fluxivance_synthetic":
        return
    if not production:
        raise ValueError("L’écriture de prévisions en phase G1 exige la base fluxivance_synthetic.")


def register_model(db, version, family, configuration, production=False):
    """Inscrit une version de modèle une seule fois. Une fiche différente sous le même nom est refusée."""
    with db.transaction():
        require_fixture(db, production)
        db.execute("""INSERT INTO model_registry (version,family,configuration) VALUES (%s,%s,%s)
                      ON CONFLICT (version) DO NOTHING""", (version, family, Jsonb(configuration)))
        stored = db.execute("SELECT family,configuration FROM model_registry WHERE version=%s", (version,)).fetchone()
        if stored != (family, configuration):
            raise ValueError("Cette version est déjà inscrite avec une autre fiche.")


def seal(*, run_id, context, generated_at, target_at, horizon, model, point, lower, upper, baseline, status, reason):
    """Empreinte d'une prévision : tout ce qui l'identifie, et ce qu'elle annonce."""
    return digest(
        {
            "run": str(run_id),
            "context": context,
            "generated_at": generated_at.isoformat(),
            "target_at": target_at.isoformat(),
            "horizon": horizon,
            "model": model,
            "point": point,
            "q10": lower,
            "q90": upper,
            "baseline": baseline,
            "status": status,
            "reason": reason,
        }
    )


def issue(db, *, source, site, metric, cutoff_at, generated_at, horizon, model, run_id, production=False,
          predictor=None):
    """Émet une prévision scellée. `predictor` remplace le modèle simple et porte la version `model`."""
    if predictor is not None and predictor.version != model:
        raise ValueError("Le modèle chargé ne porte pas la version demandée.")
    cutoff = as_utc(cutoff_at)
    generated = as_utc(generated_at)
    run_id = UUID(str(run_id))
    if cutoff > generated:
        raise ValueError("Le cutoff est postérieur à l’émission.")
    with db.transaction():
        require_fixture(db, production)
        snapshot = build(db, source, site, metric, cutoff)
        if snapshot is None:
            raise ValueError("Aucune origine observable à ce cutoff.")
        lower = upper = None
        if predictor is None:
            point, reason = predict(snapshot, generated, horizon, model)
        else:
            prediction, reason = predictor.predict(snapshot, generated, horizon)
            point, lower, upper = ((None, None, None) if reason
                                   else (prediction.q50, prediction.q10, prediction.q90))
        baseline = predict(snapshot, generated, horizon, "persistence-v1")[0]
        origin = datetime.fromisoformat(snapshot["origin_at"])
        target = origin + timedelta(hours=horizon)
        snapshot_hash = digest(snapshot)
        db.execute(
            """
            INSERT INTO feature_snapshot (source_id,site_id,metric,origin_at,cutoff_at,latest_known_at,
                feature_version,feature_values,source_revision_ids,sha256)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (sha256) DO NOTHING
        """,
            (
                source,
                site,
                metric,
                origin,
                cutoff,
                snapshot["latest_known_at"],
                snapshot["version"],
                Jsonb(snapshot),
                snapshot["source_revision_ids"],
                snapshot_hash,
            ),
        )
        feature_id = db.execute(
            "SELECT id FROM feature_snapshot WHERE sha256=%s", (snapshot_hash,)
        ).fetchone()[0]
        status = "abstained" if reason else "experimental"
        fingerprint = seal(run_id=run_id, context=snapshot_hash, generated_at=generated, target_at=target,
                           horizon=horizon, model=model, point=point, lower=lower, upper=upper, baseline=baseline,
                           status=status, reason=reason)
        db.execute(
            """
            INSERT INTO forecast (id,run_id,source_id,site_id,metric,origin_at,cutoff_at,generated_at,target_at,
                horizon_h,model_version,feature_id,point,q10,q90,baseline,status,abstention_reason,sha256)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (run_id,source_id,site_id,metric,horizon_h) DO NOTHING
        """,
            (
                uuid4(),
                run_id,
                source,
                site,
                metric,
                origin,
                cutoff,
                generated,
                target,
                horizon,
                model,
                feature_id,
                point,
                lower,
                upper,
                baseline,
                status,
                reason,
                fingerprint,
            ),
        )
        result = db.execute(
            """
            SELECT id,sha256 FROM forecast WHERE run_id=%s AND source_id=%s AND site_id=%s AND metric=%s AND horizon_h=%s
        """,
            (run_id, source, site, metric, horizon),
        ).fetchone()
        if result[1] != fingerprint:
            raise ValueError("Cette clé d’émission correspond déjà à une prévision différente.")
        return result[0]
