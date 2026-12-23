"""The simple scoring formula used by Data Quality Detective."""

# Each weight is the importance of one quality area.
# The weights add up to 1.00 (or 100%).
SCORE_WEIGHTS = {
    "completeness": 0.35,
    "uniqueness": 0.25,
    "validity": 0.20,
    "consistency": 0.20,
}


def dimension_score(total_records, affected_records, severity=1.0):
    """Give one quality area a score from 0 to 100."""
    if total_records <= 0:
        return 100.0

    # More affected records means a larger penalty.
    penalty = (affected_records / total_records) * 100 * severity
    penalty = min(penalty, 100)
    return round(100 - penalty, 1)


def weighted_quality_score(dimensions):
    """Combine the four area scores using their weights."""
    total = 0
    for name, weight in SCORE_WEIGHTS.items():
        total += dimensions[name] * weight
    return round(total)
