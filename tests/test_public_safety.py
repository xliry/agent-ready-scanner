from __future__ import annotations

from agent_ready_scan.cli import main
from agent_ready_scan.http_client import SafeHttpClient


def test_cli_rejects_private_targets_before_scan(capsys):
    code = main(["scan", "http://127.0.0.1"])
    captured = capsys.readouterr()
    assert code != 0
    assert "Safety error:" in captured.err


def test_http_client_blocks_unsafe_redirect_without_reading_body():
    class FakeResponse:
        def __init__(self, url: str, status_code: int, location: str | None = None):
            self.url = url
            self.status_code = status_code
            self.headers = {"location": location} if location else {}
            self.encoding = "utf-8"

        @property
        def is_redirect(self) -> bool:
            return 300 <= self.status_code < 400

        @property
        def content(self) -> bytes:
            raise AssertionError("unsafe redirect body should not be read")

    class FakeClient:
        def __init__(self):
            self.urls: list[str] = []

        def get(self, url: str) -> FakeResponse:
            self.urls.append(url)
            return FakeResponse(url, 302, "http://127.0.0.1/private")

        def close(self) -> None:
            return None

    client = SafeHttpClient()
    fake = FakeClient()
    client._client = fake
    result = client.get("https://example.com")
    assert result.evidence.ok is False
    assert "unsafe redirect blocked" in (result.evidence.error or "")
    assert fake.urls == ["https://example.com"]
