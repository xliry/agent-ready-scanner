from __future__ import annotations

from agent_ready_scan.models import ProbeResult
from agent_ready_scan.scoring import missing_finding, summarize_score, verdict_for


def test_verdict_for_ranges():
    assert verdict_for(90) == "agent_ready"
    assert verdict_for(70) == "mostly_ready"
    assert verdict_for(50) == "partially_ready"
    assert verdict_for(25) == "not_ready"
    assert verdict_for(24) == "blocked"


def test_summarize_score_normalizes_to_100():
    score = summarize_score(
        [
            ProbeResult(category="a", points=5, max_points=10),
            ProbeResult(category="b", points=10, max_points=10),
        ]
    )
    assert score.total == 75
    assert score.verdict == "mostly_ready"


def test_missing_finding_includes_evidence_and_recommendation():
    finding = missing_finding(
        "missing_llms_txt",
        "No /llms.txt discovered",
        "No readable file.",
        "Publish /llms.txt.",
        ["https://example.com/llms.txt"],
    )
    assert finding.id == "missing_llms_txt"
    assert finding.evidence
    assert finding.recommendation
