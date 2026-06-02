from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .discovery import normalize_url, public_url_safety_error
from .models import ScanConfig
from .probes import run_scan
from .report import write_report_bundle
from .util import default_output_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-ready",
        description="Scan a public SaaS/devtool URL for AI-agent readiness.",
    )
    subparsers = parser.add_subparsers(dest="command")
    scan = subparsers.add_parser("scan", help="scan one public URL")
    scan.add_argument("url", help="target URL, for example https://example.com")
    scan.add_argument("--output", help="output run directory")
    scan.add_argument("--max-pages", type=int, default=12, help="maximum discovered links to fetch")
    scan.add_argument("--timeout", type=float, default=8.0, help="timeout per request in seconds")
    scan.add_argument("--format", choices=["all", "json", "markdown"], default="all", help="report format to write")
    scan.add_argument("--fail-under", type=int, help="exit non-zero if score is below this value")
    scan.add_argument("--fixture-dir", help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "scan":
        parser.print_help()
        return 0
    normalized = normalize_url(args.url)
    safety_error = public_url_safety_error(normalized)
    if safety_error:
        print(f"Safety error: {safety_error} ({normalized})", file=sys.stderr)
        return 2
    output_dir = args.output or default_output_dir(normalized)
    config = ScanConfig(
        target_url=args.url,
        normalized_url=normalized,
        output_dir=output_dir,
        max_pages=args.max_pages,
        timeout=args.timeout,
        format=args.format,
        fail_under=args.fail_under,
        fixture_dir=args.fixture_dir,
    )
    report = run_scan(config)
    write_report_bundle(report, output_dir, args.format)
    _print_summary(report, Path(output_dir))
    if args.fail_under is not None and report.score.total < args.fail_under:
        return 2
    return 0


def _print_summary(report, output_dir: Path) -> None:
    report_path = output_dir / ("summary.md" if (output_dir / "summary.md").exists() else "report.json")
    print(f"Agent Ready Score: {report.score.total}/100 ({report.score.verdict})")
    print(f"Target: {report.normalized_url}")
    print(f"Report: {report_path}")
    print("")
    print("Top fixes:")
    fixes = [finding for finding in report.findings if finding.recommendation]
    if not fixes:
        print("1. No top fixes; keep public agent-readiness docs current.")
        return
    for index, finding in enumerate(fixes[:3], 1):
        print(f"{index}. {finding.recommendation}")
