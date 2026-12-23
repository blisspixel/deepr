"""Regression tests for the DuckDuckGo free-search backend.

The legacy ``duckduckgo_search`` package was renamed to ``ddgs`` and its old
endpoint now returns nothing, which silently broke the only keyless web-search
path (and with it $0 fresh-context expert maintenance). These pin the new
behavior: prefer ``ddgs``, map its fields, and degrade gracefully on error.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
import types

import httpx
import pytest

from deepr.tools.web_search import WebSearchTool, _retry_async


def test_httpx_brotli_decoder_security_posture_offline():
    """Verify httpx brotli decoding safety or complete absence of brotli packages.

    ddgs 9.16.1 switched HTTP transport from httpx[brotli] to primp, dropping
    brotli/brotlicffi from uv.lock. If neither package is installed, GHSA-9v8h-qqgm-4m35
    is unreachable; if either is present in an environment, verify chunked decode and
    invalid-stream rejection.
    """
    spec = importlib.util.find_spec("brotli") or importlib.util.find_spec("brotlicffi")
    if spec is None:
        assert importlib.util.find_spec("brotli") is None
        assert importlib.util.find_spec("brotlicffi") is None
        return

    brotli_mod = importlib.import_module(spec.name)
    payload = b'{"results":[{"title":"Python release","url":"https://example.com/"}]}'
    compressed = brotli_mod.compress(payload)
    for chunk_size in (1, 7, 4096):
        chunks = [compressed[offset : offset + chunk_size] for offset in range(0, len(compressed), chunk_size)]
        response = httpx.Response(200, headers={"Content-Encoding": "br"}, content=chunks)
        assert response.read() == payload
        assert response.json()["results"][0]["title"] == "Python release"

    bad_response = httpx.Response(200, headers={"Content-Encoding": "br"}, content=[b"not a brotli stream"])
    with pytest.raises(httpx.DecodingError):
        bad_response.read()


@pytest.fixture(autouse=True)
def _clear_proxy_environment(monkeypatch):
    for name in (
        "DDGS_PROXY",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ):
        monkeypatch.delenv(name, raising=False)


def _install_fake_ddgs(monkeypatch, *, rows=None, error=None, fail_first=None, attempts=None):
    """Install a fake ``ddgs`` module.

    ``error`` raises on every call unless ``fail_first`` is set, in which case it
    raises only on the first ``fail_first`` calls and then returns ``rows``.
    ``attempts`` (a list) records each call so a test can assert the retry count.
    """
    module = types.ModuleType("ddgs")
    fail_through = fail_first if fail_first is not None else 10**9

    class _FakeDDGS:
        init_kwargs = []
        text_kwargs = []

        def __init__(self, **kwargs):
            type(self).init_kwargs.append(kwargs)

        def text(self, query, max_results=10, **kwargs):
            type(self).text_kwargs.append(kwargs)
            if attempts is not None:
                attempts.append(query)
            call_index = len(attempts) if attempts is not None else 1
            if error is not None and call_index <= fail_through:
                raise error
            return list(rows or [])

    module.DDGS = _FakeDDGS
    monkeypatch.setitem(sys.modules, "ddgs", module)


class TestDuckDuckGoBackend:
    async def test_maps_ddgs_fields(self, monkeypatch):
        _install_fake_ddgs(
            monkeypatch,
            rows=[{"title": "Codex CLI", "href": "https://example.com/codex", "body": "snippet text"}],
        )
        result = await WebSearchTool()._search_duckduckgo("agentic CLIs", 5)
        assert result.success
        assert result.data[0] == {
            "title": "Codex CLI",
            "url": "https://example.com/codex",
            "snippet": "snippet text",
        }
        assert result.metadata["backend"] == "duckduckgo"
        ddgs_class = sys.modules["ddgs"].DDGS
        assert ddgs_class.init_kwargs == [{"proxy": None}]
        assert ddgs_class.text_kwargs == [{"backend": "duckduckgo"}]

    @pytest.mark.parametrize(
        "proxy_var",
        ["DDGS_PROXY", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"],
    )
    async def test_proxy_environment_blocks_before_client_construction(self, monkeypatch, proxy_var):
        _install_fake_ddgs(monkeypatch, rows=[])
        monkeypatch.setenv(proxy_var, "http://paid-proxy.example")

        result = await WebSearchTool()._search_duckduckgo("q", 3)

        assert result.success is False
        assert proxy_var in result.error
        assert sys.modules["ddgs"].DDGS.init_kwargs == []

    async def test_shared_remote_cache_blocks_before_client_construction(self, monkeypatch):
        _install_fake_ddgs(monkeypatch, rows=[])
        ddgs_class = sys.modules["ddgs"].DDGS
        ddgs_class._network_client = object()

        result = await WebSearchTool()._search_duckduckgo("q", 3)

        assert result.success is False
        assert "shared DDGS remote cache is active" in result.error
        assert ddgs_class.init_kwargs == []

    async def test_network_error_degrades_gracefully(self, monkeypatch):
        monkeypatch.setattr("deepr.tools.web_search._DDG_BACKOFF_BASE_S", 0.0)
        attempts: list[str] = []
        _install_fake_ddgs(monkeypatch, error=RuntimeError("rate limited"), attempts=attempts)
        result = await WebSearchTool()._search_duckduckgo("q", 3)
        assert not result.success
        assert result.data is None
        assert "rate limited" in result.error
        assert "after 3 attempts" in result.error
        assert len(attempts) == 3  # retried before degrading

    async def test_retries_then_succeeds_on_transient_rate_limit(self, monkeypatch):
        monkeypatch.setattr("deepr.tools.web_search._DDG_BACKOFF_BASE_S", 0.0)
        attempts: list[str] = []
        _install_fake_ddgs(
            monkeypatch,
            rows=[{"title": "T", "href": "https://example.com", "body": "b"}],
            error=RuntimeError("rate limited"),
            fail_first=2,
            attempts=attempts,
        )
        result = await WebSearchTool()._search_duckduckgo("q", 3)
        assert result.success
        assert result.data[0]["url"] == "https://example.com"
        assert len(attempts) == 3  # failed twice, succeeded on the third

    async def test_missing_package_reports_install_hint(self, monkeypatch):
        # The reviewed ddgs package is not importable.
        monkeypatch.setitem(sys.modules, "ddgs", None)
        result = await WebSearchTool()._search_duckduckgo("q", 3)
        assert not result.success
        assert "pip install ddgs" in result.error

    async def test_unreviewed_ddgs_version_fails_before_client_construction(self, monkeypatch):
        _install_fake_ddgs(monkeypatch, rows=[])
        monkeypatch.setattr("deepr.tools.web_search.package_version", lambda _name: "9.99.0")

        result = await WebSearchTool()._search_duckduckgo("q", 3)

        assert result.success is False
        assert "requires reviewed ddgs 9.16.1" in result.error
        assert sys.modules["ddgs"].DDGS.init_kwargs == []


class TestRetryAsync:
    async def _no_sleep(self, _delay):
        return None

    async def test_returns_on_first_success_without_sleeping(self):
        slept: list[float] = []

        async def sleep(delay):
            slept.append(delay)

        async def op():
            return 42

        assert await _retry_async(op, attempts=3, base_delay=1.0, sleep=sleep) == 42
        assert slept == []

    async def test_retries_then_succeeds(self):
        calls = {"n": 0}

        async def op():
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("transient")
            return "ok"

        assert await _retry_async(op, attempts=3, base_delay=0.0, sleep=self._no_sleep) == "ok"
        assert calls["n"] == 3

    async def test_reraises_last_error_after_exhausting_attempts(self):
        async def op():
            raise RuntimeError("always")

        with pytest.raises(RuntimeError, match="always"):
            await _retry_async(op, attempts=3, base_delay=0.0, sleep=self._no_sleep)

    async def test_backoff_grows_exponentially(self):
        slept: list[float] = []

        async def sleep(delay):
            slept.append(delay)

        async def op():
            raise RuntimeError("x")

        with pytest.raises(RuntimeError):
            await _retry_async(op, attempts=3, base_delay=1.5, sleep=sleep)
        # Two sleeps between three attempts: 1.5 * 2**0, 1.5 * 2**1.
        assert slept == [1.5, 3.0]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
