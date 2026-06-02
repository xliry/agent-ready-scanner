from __future__ import annotations

from .models import Finding, ProbeResult, ScoreBreakdown


def verdict_for(score: int) -> str:
    if score >= 85:
        return "agent_ready"
    if score >= 70:
        return "mostly_ready"
    if score >= 50:
        return "partially_ready"
    if score >= 25:
        return "not_ready"
    return "blocked"


def summarize_score(categories: list[ProbeResult]) -> ScoreBreakdown:
    total = sum(category.points for category in categories)
    max_total = sum(category.max_points for category in categories)
    normalized = round((total / max_total) * 100) if max_total else 0
    return ScoreBreakdown(
        total=normalized,
        max_total=100,
        verdict=verdict_for(normalized),
        categories=categories,
    )


def missing_finding(
    id_: str,
    title: str,
    detail: str,
    recommendation: str,
    evidence: list[str],
    severity: str = "medium",
) -> Finding:
    return Finding(
        id=id_,
        severity=severity,
        title=title,
        detail=detail,
        evidence=evidence,
        recommendation=recommendation,
    )
