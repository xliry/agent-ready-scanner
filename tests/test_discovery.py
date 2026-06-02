from __future__ import annotations

from agent_ready_scan.discovery import (
    candidate_urls,
    extract_relevant_links,
    normalize_url,
    public_url_safety_error,
)


def test_normalize_url_adds_https_and_strips_trailing_root_slash():
    assert normalize_url("example.com/") == "https://example.com"
    assert normalize_url("https://Example.com/docs/foo") == "https://example.com/docs/foo"


def test_candidate_urls_include_required_paths():
    urls = candidate_urls("https://example.com/docs")
    assert "https://example.com/llms.txt" in urls
    assert "https://example.com/auth.md" in urls
    assert "https://example.com/.well-known/oauth-protected-resource" in urls
    assert "https://example.com/openapi.json" in urls


def test_extract_relevant_links_keeps_same_domain_and_docs_subdomain():
    html = """
    <a href="/docs">Docs</a>
    <a href="https://docs.example.com/api">API Reference</a>
    <a href="https://evil.example.net/api">API</a>
    <a href="mailto:help@example.com">API help</a>
    <a href="/blog">Blog</a>
    """
    links = extract_relevant_links("https://example.com", html)
    assert "https://example.com/docs" in links
    assert "https://docs.example.com/api" in links
    assert all("evil" not in link for link in links)
    assert all(not link.startswith("mailto") for link in links)


def test_public_url_safety_rejects_internal_targets():
    assert public_url_safety_error("http://127.0.0.1")
    assert public_url_safety_error("http://[::1]")
    assert public_url_safety_error("http://10.0.0.1")
    assert public_url_safety_error("http://169.254.169.254")
    assert public_url_safety_error("http://localhost")
    assert public_url_safety_error("http://app.localhost")
    assert public_url_safety_error("ftp://example.com")
    assert public_url_safety_error("https:///missing-host")
    assert public_url_safety_error("https://example.com") is None
