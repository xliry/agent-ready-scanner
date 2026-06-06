![Agent-Ready Scanner whiteboard explainer](assets/agent-ready-scanner-whiteboard.png)

# Agent-Ready Readiness Scanner

Like Lighthouse, but for AI agents.

Agent-Ready Readiness Scanner is a local-first CLI that checks whether a public SaaS/devtool website exposes enough public evidence for an AI agent to discover docs, auth, APIs, tooling, onboarding, access model, and likely friction.

It produces a short terminal summary plus local Markdown and JSON artifacts.

## What It Checks

- `/llms.txt` and `/llms-full.txt`
- `/auth.md` or `/AUTH.md`
- OAuth protected resource metadata
- OAuth authorization server metadata and `agent_auth`
- API docs and OpenAPI/Swagger schemas
- MCP docs or endpoint hints
- CLI and SDK install docs
- quickstart, examples, first API call, and troubleshooting docs
- pricing, free tier, trial, rate limit, and quota clarity
- captcha, bot detection, waitlist, contact-sales, and login-required friction signals

## What It Does Not Do

It does not create accounts.
It does not request API keys.
It does not bypass captcha.
It does not start MCP servers.
It does not run an LLM.
It does not submit forms.
It does not send POST requests.
It does not store raw page HTML by default.

## Install

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e .[dev]
```

## Usage

Windows non-activated venv:

```powershell
.\.venv\Scripts\agent-ready.exe scan https://example.com
.\.venv\Scripts\agent-ready.exe scan https://example.com --output .agent-ready\runs\example
.\.venv\Scripts\agent-ready.exe scan https://example.com --max-pages 12 --timeout 8
.\.venv\Scripts\agent-ready.exe scan https://example.com --format json
.\.venv\Scripts\agent-ready.exe scan https://example.com --format markdown
.\.venv\Scripts\agent-ready.exe scan https://example.com --fail-under 70
```

Activated shell or globally installed usage:

```powershell
agent-ready scan https://example.com
agent-ready scan https://example.com --output .agent-ready\runs\example
agent-ready scan https://example.com --max-pages 12 --timeout 8
agent-ready scan https://example.com --format json
agent-ready scan https://example.com --format markdown
agent-ready scan https://example.com --fail-under 70
```

You can also run the module directly:

```powershell
.\.venv\Scripts\python -m agent_ready_scan scan https://example.com --max-pages 3
```

## Sample Output

```text
Agent Ready Score: 19/100 (blocked)
Target: https://example.com
Report: .agent-ready\runs\example-smoke\summary.md

Top fixes:
1. Publish /llms.txt with short links to docs, API reference, auth.md, OpenAPI schema, pricing, quickstart, CLI, and MCP docs.
2. Link API reference and first-call examples from the homepage, docs, and /llms.txt.
3. Make pricing, free tier, trial, or sandbox access visible from public docs.
```

## Output Artifacts

Default output goes to:

```text
.agent-ready/runs/YYYYMMDD-HHMMSS-domain/
```

The run directory contains:

- `summary.md`
- `report.json`
- `evidence.json`
- `fixes.md`
- `scan.log`

## Score Categories

| Category | Max | Meaning |
|---|---:|---|
| `agent_docs` | 15 | Agent-readable site indexes and Markdown docs |
| `agent_auth` | 20 | auth.md, OAuth metadata, and agent_auth discovery |
| `api_discovery` | 15 | API docs, OpenAPI/Swagger, and examples |
| `tooling` | 10 | CLI, SDK, MCP, and tool schema docs |
| `onboarding` | 10 | quickstart, examples, first API call, troubleshooting |
| `access_model` | 10 | pricing, free tier, rate limits, basic-use clarity |
| `friction` | 10 | starts at 10 and subtracts public friction signals |
| `evidence_quality` | 10 | probe coverage and report confidence |

Verdicts:

- `agent_ready`: 85-100
- `mostly_ready`: 70-84
- `partially_ready`: 50-69
- `not_ready`: 25-49
- `blocked`: 0-24

## Safety Boundary

The scanner performs safe public HTTP GET probes only. It never submits forms, never creates accounts, never requests credentials, never posts to `/agent/auth`, never starts MCP servers, and never executes code found on scanned websites.

The scanner rejects obvious private/internal initial targets before scanning: non-HTTP(S) schemes, empty hostnames, `localhost`, `.localhost`, and IP literals that are loopback, private, link-local, multicast, reserved, or unspecified. Redirects to those targets are blocked before reading response bodies. DNS names are not resolved in v0, so hostnames that resolve to private IPs are not detected yet.

## Development

```powershell
.\.venv\Scripts\python -B -m pytest -p no:cacheprovider
.\.venv\Scripts\python -B -m agent_ready_scan --help
.\.venv\Scripts\python -B -m agent_ready_scan scan https://example.com --max-pages 3 --output .agent-ready\runs\example-smoke
```

Offline fixture tests cover good, partial, and blocked sites. Live scans are smoke checks only and are not part of default pytest. A live smoke confirms CLI execution and artifact writing; it does not validate benchmark accuracy, and scores may vary as public sites change or redirect behavior changes.

## Roadmap

- GitHub repo scanning
- hosted badge
- CI/GitHub Action
- competitor comparison
- authenticated self-scan mode
- OpenAPI schema quality scoring
- MCP endpoint live health check with explicit consent
- `auth.md` template generator
- docs PR generator
- LLM-written executive summary
- agent simulation mode
