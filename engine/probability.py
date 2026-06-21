"""Grade and confidence classification from the 0-100 score."""

from __future__ import annotations


def grade_for_score(score: int) -> str:
    """Return the letter grade for a score (A+ / A / B / C / IGNORE)."""
    if score >= 90:
        return "A+"
    if score >= 80:
        return "A"
    if score >= 70:
        return "B"
    if score >= 60:
        return "C"
    return "IGNORE"


def confidence_for_score(score: int) -> str:
    """Return the probability bucket for a score.

    High   : score >= 80
    Medium : score >= 70
    Low    : score <  70
    """
    if score >= 80:
        return "High"
    if score >= 70:
        return "Medium"
    return "Low"


def is_recommendable(score: int) -> bool:
    """Scores below 60 are ignored (no recommendation)."""
    return score >= 60
