from __future__ import annotations

import ipaddress
from urllib.parse import urldefrag, urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup


CANDIDATE_PATHS = [
    "/llms.txt",
    "/llms-full.txt",
    "/auth.md",
    "/AUTH.md",
    "/.well-known/oauth-protected-resource",
    "/.well-known/oauth-authorization-server",
    "/openapi.json",
    "/swagger.json",
    "/api/openapi.json",
    "/api/swagger.json",
    "/docs",
    "/documentation",
    "/api",
    "/developers",
    "/developer",
    "/pricing",
    "/signup",
    "/login",
    "/cli",
    "/docs/cli",
    "/mcp",
    "/docs/mcp",
]

RELEVANT_LINK_KEYWORDS = [
    "docs",
    "documentation",
    "api",
    "developer",
    "developers",
    "openapi",
    "swagger",
    "cli",
    "sdk",
    "mcp",
    "llms",
    "auth",
    "pricing",
    "signup",
    "login",
    "quickstart",
    "getting-started",
    "reference",
]


def normalize_url(raw: str) -> str:
    value = raw.strip()
    if "://" not in value:
        value = "https://" + value
    parsed = urlparse(value)
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/")
    if not path:
        path = ""
    return urlunparse((scheme, netloc, path, "", "", ""))


def public_url_safety_error(url: str) -> str | None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return "target URL must use http or https"
    if not parsed.hostname:
        return "target URL must include a hostname"
    hostname = parsed.hostname.lower().rstrip(".")
    if hostname == "localhost" or hostname.endswith(".localhost"):
        return "target hostname must not be localhost"
    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        return None
    if (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        return "target IP address is not public"
    return None


def origin_for(url: str) -> str:
    parsed = urlparse(url)
    return urlunparse((parsed.scheme, parsed.netloc, "", "", "", ""))


def candidate_urls(base_url: str) -> list[str]:
    origin = origin_for(base_url)
    return [urljoin(origin, path) for path in CANDIDATE_PATHS]


def relevant_link_allowed(base_url: str, candidate: str) -> bool:
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        return False
    base = urlparse(base_url)
    host = parsed.netloc.lower()
    base_host = base.netloc.lower()
    return host == base_host or host == f"docs.{base_host}" or host.endswith(f".docs.{base_host}")


def clean_link(base_url: str, href: str) -> str | None:
    if not href:
        return None
    href = href.strip()
    if href.lower().startswith(("mailto:", "javascript:", "tel:")):
        return None
    absolute = urljoin(base_url, href)
    absolute, _fragment = urldefrag(absolute)
    parsed = urlparse(absolute)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    path = parsed.path.rstrip("/") or ""
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path, "", parsed.query, ""))


def extract_relevant_links(base_url: str, html: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a"):
        href = anchor.get("href") or ""
        text = anchor.get_text(" ", strip=True)
        combined = f"{href} {text}".lower()
        if not any(keyword in combined for keyword in RELEVANT_LINK_KEYWORDS):
            continue
        link = clean_link(base_url, href)
        if not link or not relevant_link_allowed(base_url, link) or link in seen:
            continue
        seen.add(link)
        links.append(link)
    return links
