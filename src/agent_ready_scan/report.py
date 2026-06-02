from __future__ import annotations

import json
from pathlib import Path

from .models import ScanReport


def render_summary_markdown(report: ScanReport) -> str:
    works = [signal for category in report.score.categories for signal in category.signals if category.points > 0]
    gaps = report.findings[:6]
    lines: list[str] = [
        "# Agent-Ready Scanner Report",
        "",
        f"**Target:** {report.normalized_url}",
        f"**Score:** {report.score.total}/100",
        f"**Verdict:** `{report.score.verdict}`",
        "",
        "## What Works",
        "",
    ]
    if works:
        for item in works[:8]:
            lines.append(f"- {item}.")
    else:
        lines.append("- No strong public agent-readiness signals were found.")
    lines.extend(["", "## Main Gaps", ""])
    if gaps:
        for index, finding in enumerate(gaps, 1):
            lines.append(f"{index}. {finding.title}.")
    else:
        lines.append("1. No major gaps found by the deterministic scanner.")
    lines.extend(
        [
            "",
            "## Score Breakdown",
            "",
            "| Category | Points | Max |",
            "|---|---:|---:|",
        ]
    )
    for category in report.score.categories:
        lines.append(f"| `{category.category}` | {category.points} | {category.max_points} |")
    lines.extend(["", "## Top Fixes", ""])
    fixes = [finding for finding in report.findings if finding.recommendation]
    if fixes:
        for index, finding in enumerate(fixes[:5], 1):
            lines.append(f"{index}. {finding.recommendation}")
    else:
        lines.append("1. Keep agent-readable docs, auth, API schema, and pricing links current.")
    lines.extend(["", "## Findings", ""])
    if not report.findings:
        lines.append("- No findings.")
    for finding in report.findings:
        lines.append(f"- **{finding.severity.upper()} {finding.title}**")
        lines.append(f"  - {finding.detail}")
        if finding.recommendation:
            lines.append(f"  - Recommendation: {finding.recommendation}")
        for evidence in finding.evidence[:4]:
            lines.append(f"  - Evidence: {evidence}")
    lines.extend(["", "## Discovered URLs", ""])
    if report.discovered_urls:
        for url in report.discovered_urls[:30]:
            lines.append(f"- {url}")
    else:
        lines.append("- No relevant links discovered from fetched HTML.")
    lines.append("")
    return "\n".join(lines)


def render_fixes_markdown(report: ScanReport) -> str:
    lines = ["# Agent-Ready Fixes", ""]
    fixes = [finding for finding in report.findings if finding.recommendation]
    if not fixes:
        lines.append("No prioritized fixes.")
    for index, finding in enumerate(fixes, 1):
        lines.append(f"{index}. **{finding.title}**")
        lines.append(f"   - {finding.recommendation}")
        if finding.evidence:
            lines.append(f"   - Evidence: {finding.evidence[0]}")
    lines.append("")
    return "\n".join(lines)


def write_report_bundle(report: ScanReport, output_dir: str, format_: str = "all") -> None:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    if format_ in {"all", "markdown"}:
        (out / "summary.md").write_text(render_summary_markdown(report), encoding="utf-8")
        (out / "fixes.md").write_text(render_fixes_markdown(report), encoding="utf-8")
    if format_ in {"all", "json"}:
        (out / "report.json").write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    if format_ != "markdown":
        (out / "evidence.json").write_text(
            json.dumps({k: v.__dict__ for k, v in report.evidence.items()}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    else:
        (out / "evidence.json").write_text(
            json.dumps({k: v.__dict__ for k, v in report.evidence.items()}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
    (out / "scan.log").write_text("\n".join(report.logs) + "\n", encoding="utf-8")
