from __future__ import annotations

import json
from dataclasses import dataclass, field
from urllib.parse import urlparse

from .discovery import candidate_urls, extract_relevant_links, normalize_url, origin_for
from .http_client import FixtureHttpClient, SafeHttpClient
from .models import FetchResult, Finding, HttpEvidence, ProbeResult, ScanConfig, ScanReport
from .scoring import missing_finding, summarize_score
from .util import contains_any, utc_timestamp


TEXT_PATTERNS = [
    "OpenAPI",
    "Swagger",
    "API reference",
    "API key",
    "Bearer token",
    "SDK",
    "CLI",
    "npm install",
    "pip install",
    "brew install",
    "curl",
    "MCP",
    "Model Context Protocol",
    "llms.txt",
    "auth.md",
    "agent auth",
    "agentic registration",
    "free tier",
    "pricing",
    "rate limit",
    "captcha",
    "bot detection",
    "contact sales",
    "waitlist",
]


@dataclass
class SignalState:
    fetched: dict[str, FetchResult]
    discovered_urls: list[str]
    logs: list[str]
    all_text: str = ""
    root_ok: bool = False
    llms_url: str | None = None
    llms_full: bool = False
    auth_url: str | None = None
    protected_metadata: bool = False
    authorization_metadata: bool = False
    agent_auth: bool = False
    register_uri: bool = False
    credential_lifecycle: bool = False
    api_docs: bool = False
    api_reference: bool = False
    openapi_schema: bool = False
    curl_examples: bool = False
    rate_limit_or_auth_header: bool = False
    cli_docs: bool = False
    sdk_docs: bool = False
    mcp_docs: bool = False
    tool_schema_language: bool = False
    quickstart: bool = False
    examples: bool = False
    first_api_call: bool = False
    troubleshooting: bool = False
    pricing_page: bool = False
    free_tier: bool = False
    contact_sales: bool = False
    waitlist: bool = False
    captcha_or_bot: bool = False
    docs_require_login: bool = False
    markdown_docs: bool = False
    developer_links: bool = False


def run_scan(config: ScanConfig) -> ScanReport:
    client = FixtureHttpClient(config.fixture_dir) if config.fixture_dir else SafeHttpClient(config.timeout)
    try:
        state = _collect(config, client)
        categories, findings = _score_and_findings(state)
        report = ScanReport(
            target_url=config.target_url,
            normalized_url=config.normalized_url,
            generated_at=utc_timestamp(),
            score=summarize_score(categories),
            findings=findings,
            discovered_urls=state.discovered_urls,
            evidence={url: result.evidence for url, result in state.fetched.items()},
            logs=state.logs,
        )
        return report
    finally:
        client.close()


def _collect(config: ScanConfig, client: SafeHttpClient | FixtureHttpClient) -> SignalState:
    fetched: dict[str, FetchResult] = {}
    logs: list[str] = []
    discovered: list[str] = []

    def fetch(url: str) -> FetchResult:
        if url in fetched:
            return fetched[url]
        result = client.get(url)
        fetched[url] = result
        status = result.evidence.status_code if result.evidence.status_code is not None else "error"
        logs.append(f"GET {url} -> {status}")
        return result

    root = fetch(config.normalized_url)
    for url in candidate_urls(config.normalized_url):
        fetch(url)

    html_sources = [
        (url, result.text)
        for url, result in fetched.items()
        if result.evidence.ok and _looks_like_html(result.evidence, result.text)
    ]
    seen_links: set[str] = set()
    for source_url, html in html_sources:
        for link in extract_relevant_links(source_url, html):
            if link not in fetched and link not in seen_links:
                seen_links.add(link)
                discovered.append(link)

    for link in discovered[: max(config.max_pages, 0)]:
        fetch(link)

    state = SignalState(fetched=fetched, discovered_urls=sorted(set(discovered)), logs=logs)
    state.root_ok = root.evidence.ok
    state.all_text = "\n".join(result.text for result in fetched.values() if result.evidence.ok)
    _derive_signals(config.normalized_url, state)
    return state


def _looks_like_html(evidence: HttpEvidence, text: str) -> bool:
    content_type = (evidence.content_type or "").lower()
    return "html" in content_type or "<html" in text[:500].lower() or "<a " in text[:1000].lower()


def _json_from(result: FetchResult) -> dict:
    try:
        parsed = json.loads(result.text)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _ok_path(state: SignalState, suffixes: tuple[str, ...]) -> list[tuple[str, FetchResult]]:
    return [
        (url, result)
        for url, result in state.fetched.items()
        if result.evidence.ok and urlparse(url).path in suffixes
    ]


def _derive_signals(base_url: str, state: SignalState) -> None:
    lower_text = state.all_text.lower()
    links_text = "\n".join(state.discovered_urls).lower()

    for url, _result in _ok_path(state, ("/llms.txt",)):
        state.llms_url = url
    state.llms_full = bool(_ok_path(state, ("/llms-full.txt",))) or "llms-full" in links_text

    for url, _result in _ok_path(state, ("/auth.md", "/AUTH.md")):
        state.auth_url = url

    for _url, result in _ok_path(state, ("/.well-known/oauth-protected-resource",)):
        metadata = _json_from(result)
        state.protected_metadata = bool(metadata.get("resource") or metadata.get("authorization_servers"))

    for _url, result in _ok_path(state, ("/.well-known/oauth-authorization-server",)):
        metadata = _json_from(result)
        state.authorization_metadata = bool(metadata)
        agent_auth = metadata.get("agent_auth")
        if isinstance(agent_auth, dict):
            state.agent_auth = True
            state.register_uri = bool(agent_auth.get("register_uri") or agent_auth.get("registration_uri"))
            state.credential_lifecycle = bool(
                agent_auth.get("claim_uri") or agent_auth.get("revocation_uri") or "events_supported" in agent_auth
            )

    state.markdown_docs = ".md" in links_text or "markdown" in lower_text
    state.developer_links = any(word in links_text for word in ["docs", "api", "developer", "quickstart"])
    state.api_docs = any(word in links_text for word in ["api", "reference", "developers"]) or any(
        _ok_path(state, (path,)) for path in ("/api", "/developers", "/developer")
    )
    state.api_reference = "api reference" in lower_text or "reference" in links_text
    state.openapi_schema = bool(
        _ok_path(state, ("/openapi.json", "/swagger.json", "/api/openapi.json", "/api/swagger.json"))
    ) or "openapi" in links_text or "swagger" in links_text
    state.curl_examples = "curl" in lower_text or "http " in lower_text
    state.rate_limit_or_auth_header = contains_any(lower_text, ["rate limit", "quota", "authorization: bearer", "bearer token"])
    state.cli_docs = any(word in lower_text or word in links_text for word in [" cli", "/cli", "npm install", "pip install", "brew install"])
    state.sdk_docs = "sdk" in lower_text or "sdk" in links_text
    state.mcp_docs = contains_any(lower_text + links_text, ["mcp", "model context protocol"])
    state.tool_schema_language = contains_any(lower_text, ["tool schema", "input schema", "resources", "structured output"])
    state.quickstart = contains_any(lower_text + links_text, ["quickstart", "getting started", "getting-started"])
    state.examples = contains_any(lower_text + links_text, ["examples", "tutorial", "tutorials"])
    state.first_api_call = contains_any(lower_text, ["first api call", "make your first request", "curl"])
    state.troubleshooting = contains_any(lower_text + links_text, ["troubleshooting", "errors", "error codes"])
    state.pricing_page = bool(_ok_path(state, ("/pricing",))) or "pricing" in links_text
    state.free_tier = contains_any(lower_text, ["free tier", "free trial", "developer plan", "sandbox"])
    state.contact_sales = contains_any(lower_text, ["contact sales", "talk to sales", "sales only"])
    state.waitlist = "waitlist" in lower_text
    state.captcha_or_bot = contains_any(lower_text, ["captcha", "bot detection", "bot protection"])
    state.docs_require_login = contains_any(lower_text, ["docs require login", "sign in to view docs", "login required"])
    if not state.register_uri:
        state.register_uri = contains_any(lower_text, ["register_uri", "agentic registration", "/agent/auth"])
    if not state.credential_lifecycle:
        state.credential_lifecycle = contains_any(lower_text, ["claim", "revocation", "credential expires", "expiry"])


def _score_and_findings(state: SignalState) -> tuple[list[ProbeResult], list[Finding]]:
    categories = [
        _agent_docs_score(state),
        _agent_auth_score(state),
        _api_discovery_score(state),
        _tooling_score(state),
        _onboarding_score(state),
        _access_model_score(state),
        _friction_score(state),
        _evidence_quality_score(state),
    ]
    return categories, _findings(state)


def _probe(category: str, max_points: int, pairs: list[tuple[bool, int, str, str]]) -> ProbeResult:
    points = sum(points for present, points, _signal, _evidence in pairs if present)
    signals = [signal for present, _points, signal, _evidence in pairs if present]
    evidence = [evidence for present, _points, _signal, evidence in pairs if present and evidence]
    return ProbeResult(category=category, points=min(points, max_points), max_points=max_points, signals=signals, evidence=evidence)


def _agent_docs_score(state: SignalState) -> ProbeResult:
    return _probe(
        "agent_docs",
        15,
        [
            (bool(state.llms_url), 7, "/llms.txt is readable", state.llms_url or ""),
            (state.llms_full, 2, "/llms-full.txt exists or is linked", "llms-full signal"),
            (state.markdown_docs, 3, "Markdown/plaintext docs signal found", "Markdown docs signal"),
            (state.developer_links, 3, "Agent/developer quick links found", "Relevant docs/developer links"),
        ],
    )


def _agent_auth_score(state: SignalState) -> ProbeResult:
    return _probe(
        "agent_auth",
        20,
        [
            (bool(state.auth_url), 6, "/auth.md is readable", state.auth_url or ""),
            (state.protected_metadata, 3, "OAuth protected resource metadata found", "/.well-known/oauth-protected-resource"),
            (state.authorization_metadata, 3, "OAuth authorization server metadata found", "/.well-known/oauth-authorization-server"),
            (state.agent_auth, 5, "agent_auth metadata block found", "agent_auth"),
            (state.register_uri, 2, "Registration URI or registration docs found", "registration signal"),
            (state.credential_lifecycle, 1, "Credential lifecycle signal found", "claim/revocation signal"),
        ],
    )


def _api_discovery_score(state: SignalState) -> ProbeResult:
    return _probe(
        "api_discovery",
        15,
        [
            (state.api_docs, 4, "API docs link found", "API docs signal"),
            (state.api_reference, 3, "API reference page fetched or linked", "API reference signal"),
            (state.openapi_schema, 5, "OpenAPI/Swagger schema discovered", "OpenAPI/Swagger signal"),
            (state.curl_examples, 2, "curl/code samples found", "curl/example signal"),
            (state.rate_limit_or_auth_header, 1, "Rate limit or auth header docs found", "rate limit/auth signal"),
        ],
    )


def _tooling_score(state: SignalState) -> ProbeResult:
    return _probe(
        "tooling",
        10,
        [
            (state.cli_docs, 3, "CLI install docs found", "CLI signal"),
            (state.sdk_docs, 2, "SDK docs found", "SDK signal"),
            (state.mcp_docs, 3, "MCP docs or endpoint hints found", "MCP signal"),
            (state.tool_schema_language, 2, "Tool/resource/schema language found", "tool schema signal"),
        ],
    )


def _onboarding_score(state: SignalState) -> ProbeResult:
    return _probe(
        "onboarding",
        10,
        [
            (state.quickstart, 4, "Quickstart/getting-started page found", "quickstart signal"),
            (state.examples, 3, "Examples/tutorials found", "examples signal"),
            (state.first_api_call, 2, "First API call docs found", "first API call signal"),
            (state.troubleshooting, 1, "Troubleshooting/errors page found", "troubleshooting signal"),
        ],
    )


def _access_model_score(state: SignalState) -> ProbeResult:
    return _probe(
        "access_model",
        10,
        [
            (state.pricing_page, 3, "Pricing page found", "pricing signal"),
            (state.free_tier, 3, "Free tier/trial language found", "free tier signal"),
            (state.rate_limit_or_auth_header, 2, "Rate limits/quotas documented", "rate limit signal"),
            (not state.contact_sales and not state.waitlist, 2, "Basic use does not appear contact-sales/waitlist only", "access model signal"),
        ],
    )


def _friction_score(state: SignalState) -> ProbeResult:
    penalties: list[str] = []
    points = 10
    if state.captcha_or_bot:
        points -= 3
        penalties.append("captcha/bot detection text found")
    if state.waitlist:
        points -= 4
        penalties.append("waitlist-only language found")
    if state.contact_sales:
        points -= 3
        penalties.append("contact-sales language found")
    if state.docs_require_login:
        points -= 4
        penalties.append("docs require login signal found")
    if not state.pricing_page:
        points -= 2
        penalties.append("pricing hidden or not discovered")
    return ProbeResult(
        category="friction",
        points=max(points, 0),
        max_points=10,
        signals=[] if penalties else ["No major friction signals found"],
        evidence=penalties,
    )


def _evidence_quality_score(state: SignalState) -> ProbeResult:
    success_count = sum(1 for result in state.fetched.values() if result.evidence.ok)
    attempted_count = len(state.fetched)
    confidence_not_low = state.root_ok and success_count >= 2
    return _probe(
        "evidence_quality",
        10,
        [
            (state.root_ok, 2, "Root page fetched successfully", "root fetch"),
            (attempted_count >= 5, 2, "At least 5 relevant pages/probes attempted", f"{attempted_count} probes attempted"),
            (success_count >= 3, 2, "At least 3 pages/probes fetched successfully", f"{success_count} probes succeeded"),
            (True, 2, "Findings include evidence URLs or attempted probes", "finding evidence policy"),
            (confidence_not_low, 2, "Report confidence is not low", f"{success_count} successes"),
        ],
    )


def _attempts(state: SignalState, path_parts: list[str]) -> list[str]:
    matches = [url for url in state.fetched if any(part in url for part in path_parts)]
    return matches or ["No matching probe recorded"]


def _findings(state: SignalState) -> list[Finding]:
    findings: list[Finding] = []
    if not state.llms_url:
        findings.append(
            missing_finding(
                "missing_llms_txt",
                "No /llms.txt discovered",
                "The scanner did not find a readable /llms.txt site index.",
                "Publish /llms.txt with short links to docs, API reference, auth.md, OpenAPI schema, pricing, quickstart, CLI, and MCP docs.",
                _attempts(state, ["/llms.txt"]),
            )
        )
    auth_matters = state.api_docs or state.api_reference or state.openapi_schema or state.register_uri or state.auth_url
    if auth_matters and not state.auth_url:
        findings.append(
            missing_finding(
                "missing_auth_md",
                "No /auth.md discovered",
                "API/auth signals exist, but the scanner did not find a readable auth.md file.",
                "Publish /auth.md describing how an agent can register, claim ownership, receive credentials, use credentials, and handle expiry/revocation.",
                _attempts(state, ["/auth.md", "/AUTH.md"]),
            )
        )
    if auth_matters and not state.agent_auth:
        findings.append(
            missing_finding(
                "missing_agent_auth_metadata",
                "No agent_auth metadata discovered",
                "OAuth authorization server metadata did not expose an agent_auth block.",
                "Add an agent_auth block to authorization server metadata so agents can discover registration and claim endpoints without scraping docs.",
                _attempts(state, ["oauth-authorization-server"]),
            )
        )
    if state.api_docs and not state.openapi_schema:
        findings.append(
            missing_finding(
                "missing_openapi_schema",
                "No OpenAPI or Swagger schema discovered",
                "API docs were discoverable, but no OpenAPI/Swagger schema was found in candidate paths or relevant links.",
                "Expose an OpenAPI schema at a stable URL and link it from docs and /llms.txt.",
                _attempts(state, ["openapi", "swagger"]),
            )
        )
    if not state.api_docs:
        findings.append(
            missing_finding(
                "api_docs_not_found",
                "API docs were not discoverable",
                "The scanner did not find public API docs or developer reference links.",
                "Link API reference and first-call examples from the homepage, docs, and /llms.txt.",
                _attempts(state, ["/api", "/developers", "/developer"]),
            )
        )
    if not state.pricing_page:
        findings.append(
            missing_finding(
                "pricing_not_found",
                "Pricing or free-tier page was not discovered",
                "The scanner could not find a public pricing page or clear access model signal.",
                "Make pricing, free tier, trial, or sandbox access visible from public docs.",
                _attempts(state, ["/pricing"]),
            )
        )
    if state.captcha_or_bot or state.waitlist or state.contact_sales or state.docs_require_login:
        findings.append(
            missing_finding(
                "signup_friction_detected",
                "Signup or docs friction detected",
                "The public text includes friction signals such as captcha, waitlist, contact sales, or login-required docs.",
                "Document the human-only signup step explicitly, and provide an agent-readable path for sandbox credentials or claim flow if possible.",
                ["friction text matched in fetched public pages"],
                severity="high",
            )
        )
    if not state.mcp_docs:
        findings.append(
            missing_finding(
                "mcp_not_discoverable",
                "MCP support was not discoverable",
                "The scanner did not find MCP documentation or endpoint hints.",
                "If MCP is supported, publish a docs page with server URL/transport, tools overview, auth requirements, and examples.",
                _attempts(state, ["/mcp"]),
                severity="low",
            )
        )
    if not state.cli_docs:
        findings.append(
            missing_finding(
                "cli_not_found",
                "CLI install path was not discoverable",
                "The scanner did not find CLI docs or install commands.",
                "Add a CLI quickstart with npm, pip, brew, or binary install instructions when a CLI exists.",
                _attempts(state, ["/cli"]),
                severity="low",
            )
        )
    if sum(1 for result in state.fetched.values() if result.evidence.ok) < 3:
        findings.append(
            missing_finding(
                "low_evidence_coverage",
                "Low public evidence coverage",
                "Fewer than three pages/probes were fetched successfully, so the report has limited confidence.",
                "Improve public docs discoverability and ensure key docs are not blocked by login.",
                [f"{len(state.fetched)} probes attempted"],
                severity="high",
            )
        )
    return findings
