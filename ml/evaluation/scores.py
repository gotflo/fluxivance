"""Mesures agrégées sur les seules émissions échues et leur dernière évaluation."""

import math
from collections import Counter


def summarize(rows):
    """Une ligne par émission échue : statut émission, statut évaluation, point, réel, bornes."""
    counts = Counter()
    errors = []
    covered = []
    widths = []
    for forecast_status, state, point, actual, lower, upper in rows:
        if forecast_status == "abstained":
            counts["abstained"] += 1
            continue
        counts["eligible"] += 1
        counts[state or "pending"] += 1
        if state == "verified":
            errors.append(point - actual)
            if lower is not None and upper is not None:
                covered.append(lower <= actual <= upper)
                widths.append(upper - lower)
    return {
        **{
            name: counts[name]
            for name in ("eligible", "verified", "pending", "missing", "invalid", "conflict", "abstained")
        },
        "n": len(errors),
        "match_rate": len(errors) / counts["eligible"] if counts["eligible"] else None,
        "mae": math.fsum(abs(e) for e in errors) / len(errors) if errors else None,
        "rmse": math.sqrt(math.fsum(e * e for e in errors) / len(errors)) if errors else None,
        "bias": math.fsum(errors) / len(errors) if errors else None,
        "interval_n": len(covered),
        "interval_coverage": sum(covered) / len(covered) if covered else None,
        "interval_mean_width": math.fsum(widths) / len(widths) if widths else None,
    }
