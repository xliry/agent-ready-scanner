from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class HttpEvidence:
    url: str
    method: str = "GET"
    status_code: int | None = None
    final_url: str | None = None
    content_type: str | None = None
    ok: bool = False
    error: str | None = None
    snippet: str | None = None
    bytes_read: int = 0


@dataclass
class FetchResult:
    evidence: HttpEvidence
    text: str = ""


@dataclass
class Finding:
    id: str
    severity: str
    title: str
    detail: str
    evidence: list[str] = field(default_factory=list)
    recommendation: str = ""


@dataclass
class ProbeResult:
    category: str
    points: int
    max_points: int
    signals: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)


@dataclass
class ScoreBreakdown:
    total: int
    max_total: int
    verdict: str
    categories: list[ProbeResult]


@dataclass
class ScanReport:
    target_url: str
    normalized_url: str
    generated_at: str
    score: ScoreBreakdown
    findings: list[Finding]
    discovered_urls: list[str]
    evidence: dict[str, HttpEvidence]
    logs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScanConfig:
    target_url: str
    normalized_url: str
    output_dir: str | None = None
    max_pages: int = 12
    timeout: float = 8.0
    format: str = "all"
    fail_under: int | None = None
    fixture_dir: str | None = None
