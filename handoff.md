## What I built
- Local Python CLI named `agent-ready` / `python -m agent_ready_scan`.
- Deterministic public URL scanner using safe HTTP GET probes only.
- Agent-readiness scoring across docs, auth, API discovery, tooling, onboarding, access model, friction, and evidence quality.
- Markdown, JSON, evidence, fixes, and scan log report bundle generation.
- Offline fixture mode for tests covering good, partial, and blocked sites.

## Files created
- `pyproject.toml`
- `README.md`
- `src/agent_ready_scan/__init__.py`
- `src/agent_ready_scan/__main__.py`
- `src/agent_ready_scan/cli.py`
- `src/agent_ready_scan/http_client.py`
- `src/agent_ready_scan/models.py`
- `src/agent_ready_scan/discovery.py`
- `src/agent_ready_scan/probes.py`
- `src/agent_ready_scan/scoring.py`
- `src/agent_ready_scan/report.py`
- `src/agent_ready_scan/util.py`
- `tests/conftest.py`
- `tests/test_cli_smoke.py`
- `tests/test_scoring.py`
- `tests/test_discovery.py`
- `tests/fixtures/good_site/*`
- `tests/fixtures/partial_site/*`
- `tests/fixtures/blocked_site/*`

## Verification results
- [x] `.\.venv\Scripts\python -m pytest`
- [x] `.\.venv\Scripts\python -m agent_ready_scan --help`
- [x] `.\.venv\Scripts\python -m agent_ready_scan scan https://example.com --max-pages 3 --output .agent-ready\runs\example-smoke`
- [x] `.\.venv\Scripts\python -B -m pytest -p no:cacheprovider`
- [x] `.\.venv\Scripts\python -B -m agent_ready_scan --help`
- [x] `.\.venv\Scripts\agent-ready.exe scan https://fixture.test --fixture-dir tests\fixtures\good_site --output .agent-ready\runs\fixture-hardening-smoke --fail-under 85`
- [x] Unsafe URL checks exit non-zero before scanning.

## Acceptance checklist
- [x] New repo created outside MindBridge.
- [x] Python package skeleton created.
- [x] CLI command works.
- [x] URL normalization works.
- [x] Safe HTTP client works.
- [x] Candidate paths probed.
- [x] Relevant links extracted.
- [x] `llms.txt` detection works.
- [x] `auth.md` detection works.
- [x] OAuth metadata detection works.
- [x] `agent_auth` metadata detection works.
- [x] API docs detection works.
- [x] OpenAPI detection works.
- [x] MCP docs/hints detection works.
- [x] CLI/SDK detection works.
- [x] pricing/free tier detection works.
- [x] signup friction detection works.
- [x] deterministic scoring works.
- [x] Markdown report written.
- [x] JSON report written.
- [x] evidence JSON written.
- [x] fixes Markdown written.
- [x] scan log written.
- [x] good/partial/blocked fixtures exist.
- [x] pytest passes.
- [x] README written.
- [x] handoff.md written.

## Sample output
```text
$ .\.venv\Scripts\python -m pytest
10 passed in 0.15s

$ .\.venv\Scripts\python -m agent_ready_scan --help
usage: agent-ready [-h] {scan} ...

Scan a public SaaS/devtool URL for AI-agent readiness.

positional arguments:
  {scan}
    scan      scan one public URL

options:
  -h, --help  show this help message and exit

$ .\.venv\Scripts\python -m agent_ready_scan scan https://example.com --max-pages 3 --output .agent-ready\runs\example-smoke
Agent Ready Score: 19/100 (blocked)
Target: https://example.com
Report: .agent-ready\runs\example-smoke\summary.md

Top fixes:
1. Publish /llms.txt with short links to docs, API reference, auth.md, OpenAPI schema, pricing, quickstart, CLI, and MCP docs.
2. Link API reference and first-call examples from the homepage, docs, and /llms.txt.
3. Make pricing, free tier, trial, or sandbox access visible from public docs.
```

## Report artifacts
- `.agent-ready/runs/example-smoke/summary.md`
- `.agent-ready/runs/example-smoke/report.json`
- `.agent-ready/runs/example-smoke/evidence.json`
- `.agent-ready/runs/example-smoke/fixes.md`
- `.agent-ready/runs/example-smoke/scan.log`

## What did not work
- No failing verification remains.
- Live smoke reports `example.com` as `blocked`, which is expected for a non-devtool placeholder site with little public integration evidence.

## Remaining risks
- Detection is rule-based and intentionally shallow, so some sites may need scoring calibration after dogfood scans.
- The scanner does not parse JavaScript-rendered docs in MVP because browser automation is out of scope.
- The live smoke validates CLI execution and artifact creation, not benchmark accuracy or market quality; live scores may vary as public sites change.
- DNS names are not resolved in v0, so hostnames that resolve to private IPs are not detected by the public URL safety guard.

## Product notes
- The scanner intentionally stays HTTP GET-only and does not automate signup, submit forms, request credentials, send POST requests, run browser automation, start MCP servers, or call an LLM.
- `--fixture-dir` is available for offline tests and is hidden from normal CLI help.
- `--format json` and `--format markdown` narrow report output, while the default writes the full bundle.

## Follow-up ideas
- Add richer OpenAPI quality scoring after the MVP.
- Add an explicit consent-only MCP endpoint health check later.
- Add an `auth.md` template generator later.
