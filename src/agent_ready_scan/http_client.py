from __future__ import annotations

from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from .discovery import public_url_safety_error
from .models import FetchResult, HttpEvidence
from .util import snippet


USER_AGENT = "AgentReadyScanner/0.1 (+local audit)"
MAX_BYTES_PER_PAGE = 1_000_000


class SafeHttpClient:
    def __init__(self, timeout: float = 8.0):
        self.timeout = timeout
        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            headers={"User-Agent": USER_AGENT},
        )

    def get(self, url: str) -> FetchResult:
        current_url = url
        try:
            for _redirect in range(20):
                response = self._client.get(current_url)
                if response.is_redirect and response.headers.get("location"):
                    next_url = urljoin(str(response.url), response.headers["location"])
                    safety_error = public_url_safety_error(next_url)
                    if safety_error:
                        return FetchResult(
                            evidence=HttpEvidence(
                                url=url,
                                status_code=response.status_code,
                                final_url=next_url,
                                ok=False,
                                error=f"unsafe redirect blocked: {safety_error}",
                            )
                        )
                    current_url = next_url
                    continue
                break
            else:
                return FetchResult(
                    evidence=HttpEvidence(url=url, final_url=current_url, ok=False, error="too many redirects")
                )
            safety_error = public_url_safety_error(str(response.url))
            if safety_error:
                return FetchResult(
                    evidence=HttpEvidence(
                        url=url,
                        status_code=response.status_code,
                        final_url=str(response.url),
                        ok=False,
                        error=f"unsafe final URL blocked: {safety_error}",
                    )
                )
            body = response.content[:MAX_BYTES_PER_PAGE]
            encoding = response.encoding or "utf-8"
            text = body.decode(encoding, errors="replace")
            evidence = HttpEvidence(
                url=url,
                status_code=response.status_code,
                final_url=str(response.url),
                content_type=response.headers.get("content-type"),
                ok=200 <= response.status_code < 300,
                snippet=snippet(text),
                bytes_read=len(body),
            )
            return FetchResult(evidence=evidence, text=text if evidence.ok else "")
        except httpx.HTTPError as exc:
            return FetchResult(
                evidence=HttpEvidence(url=url, ok=False, error=f"{type(exc).__name__}: {exc}")
            )

    def close(self) -> None:
        self._client.close()


class FixtureHttpClient:
    """Offline fixture client used by tests; it still models GET-only probes."""

    def __init__(self, fixture_dir: str):
        self.fixture_dir = Path(fixture_dir)

    def get(self, url: str) -> FetchResult:
        parsed = urlparse(url)
        path = parsed.path.strip("/")
        if not path:
            filename = "index.html"
        else:
            filename = path.replace("/", "__")
        file_path = self.fixture_dir / filename
        if not file_path.exists() and path:
            file_path = self.fixture_dir / Path(path).name
        if not file_path.exists():
            return FetchResult(
                evidence=HttpEvidence(
                    url=url,
                    status_code=404,
                    final_url=url,
                    ok=False,
                    error="fixture not found",
                )
            )
        text = file_path.read_text(encoding="utf-8")
        content_type = "application/json" if file_path.suffix == ".json" else "text/html"
        if file_path.suffix in {".txt", ".md"}:
            content_type = "text/plain"
        return FetchResult(
            evidence=HttpEvidence(
                url=url,
                status_code=200,
                final_url=url,
                content_type=content_type,
                ok=True,
                snippet=snippet(text),
                bytes_read=len(text.encode("utf-8")),
            ),
            text=text,
        )

    def close(self) -> None:
        return None
