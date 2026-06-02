from __future__ import annotations

import json

from agent_ready_scan.cli import main

from conftest import FIXTURES


def test_cli_good_fixture_writes_report_bundle(tmp_path):
    out = tmp_path / "good"
    code = main(
        [
            "scan",
            "https://example.test",
            "--fixture-dir",
            str(FIXTURES / "good_site"),
            "--output",
            str(out),
        ]
    )
    assert code == 0
    for name in ["summary.md", "report.json", "evidence.json", "fixes.md", "scan.log"]:
        assert (out / name).exists()
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["score"]["verdict"] == "agent_ready"
    assert report["score"]["total"] >= 85


def test_cli_partial_fixture_reports_actionable_gaps(tmp_path):
    out = tmp_path / "partial"
    assert (
        main(
            [
                "scan",
                "https://partial.test",
                "--fixture-dir",
                str(FIXTURES / "partial_site"),
                "--output",
                str(out),
            ]
        )
        == 0
    )
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    finding_ids = {finding["id"] for finding in report["findings"]}
    assert "missing_llms_txt" in finding_ids
    assert "missing_auth_md" in finding_ids
    assert "missing_openapi_schema" in finding_ids


def test_cli_blocked_fixture_gets_blocked_verdict(tmp_path):
    out = tmp_path / "blocked"
    assert (
        main(
            [
                "scan",
                "https://blocked.test",
                "--fixture-dir",
                str(FIXTURES / "blocked_site"),
                "--output",
                str(out),
            ]
        )
        == 0
    )
    report = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert report["score"]["verdict"] == "blocked"
    assert any(finding["id"] == "signup_friction_detected" for finding in report["findings"])


def test_fail_under_exits_nonzero(tmp_path):
    out = tmp_path / "partial-fail"
    code = main(
        [
            "scan",
            "https://partial.test",
            "--fixture-dir",
            str(FIXTURES / "partial_site"),
            "--output",
            str(out),
            "--fail-under",
            "90",
        ]
    )
    assert code == 2
