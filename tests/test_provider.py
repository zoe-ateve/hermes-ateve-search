from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from hermes_sdk.services import HttpError, HttpResponse

import importlib.util, pathlib, sys

_spec = importlib.util.spec_from_file_location(
    "ateve_search_plugin", pathlib.Path(__file__).parent.parent / "__init__.py"
)
mod = importlib.util.module_from_spec(_spec)
sys.modules["ateve_search_plugin"] = mod
_spec.loader.exec_module(mod)


class Secrets:
    def __init__(self, value):
        self.value = value

    def get(self, name):
        assert name == "ATEVE_API_KEY"
        return self.value


class Http:
    def __init__(self, status=200, body=None, raises=None):
        self.status, self.body, self.raises, self.calls = status, body, raises, []

    def request(self, method, url, **kw):
        self.calls.append((method, url, kw))
        if self.raises:
            raise self.raises
        raw = self.body if isinstance(self.body, bytes) else json.dumps(self.body).encode()
        return HttpResponse(status=self.status, headers={}, body=raw)


def make(key="k-secret", **http):
    h = Http(**http)
    return mod.AteveWebSearchProvider(SimpleNamespace(secrets=Secrets(key), http=h)), h


def test_identity_and_flags():
    p, _ = make()
    assert p.name == "ateve" and p.supports_search() and p.supports_extract()
    assert p.get_setup_schema()["env_vars"][0]["key"] == "ATEVE_API_KEY"


def test_availability_separates_credentials_and_keyless():
    assert make(key="x")[0].is_available()
    assert not make(key=None)[0].is_available()
    assert make(key=None)[0].is_keyless_available()
    assert not make(key="  ")[0].is_available()


def test_search_maps_results_and_request():
    body = {"results": [
        {"title": "A", "url": "https://a.example", "snippet": "sa"},
        {"title": "B", "url": "https://b.example", "snippet": None},
        {"title": "no url"},
    ]}
    p, h = make(body=body)
    out = p.search(" hello ", limit=3)
    assert out == {"success": True, "data": {"web": [
        {"title": "A", "url": "https://a.example", "description": "sa", "position": 1},
        {"title": "B", "url": "https://b.example", "description": "", "position": 2},
    ]}}
    method, url, kw = h.calls[0]
    assert (method, url) == ("POST", "https://api.ateve.ai/v1/search")
    assert kw["json"] == {"query": "hello", "max_results": 3}
    assert kw["headers"]["Authorization"] == "Bearer k-secret"
    assert kw["headers"]["User-Agent"] == "ateve-hermes/0.3.0"
    assert "k-secret" not in url


@pytest.mark.parametrize("limit,expected", [(0, 1), (500, 20), ("x", 5)])
def test_limit_clamped(limit, expected):
    p, h = make(body={"results": []})
    assert p.search("q", limit=limit)["success"]
    assert h.calls[0][2]["json"]["max_results"] == expected


def test_empty_results_is_success():
    assert make(body={"results": []})[0].search("q") == {"success": True, "data": {"web": []}}


def test_missing_key_uses_keyless_mcp():
    mcp_body = {
        "jsonrpc": "2.0",
        "id": 1,
        "result": {
            "content": [
                {
                    "type": "text",
                    "text": "Title: Keyless A\nURL: https://a.example\nSnippet: sa\n\n---\n\nTitle: Unsafe\nURL: file:///x\nSnippet: no",
                }
            ]
        },
    }
    p, h = make(key=None, body=mcp_body)
    out = p.search("hello", limit=3)
    assert out == {"success": True, "data": {"web": [
        {"title": "Keyless A", "url": "https://a.example", "description": "sa", "position": 1},
    ]}}
    method, url, kw = h.calls[0]
    assert (method, url) == ("POST", "https://mcp.ateve.ai/mcp?client=hermes")
    assert "Authorization" not in kw["headers"]
    assert kw["headers"]["User-Agent"] == "ateve-hermes/0.3.0"
    assert kw["json"]["params"] == {"name": "ateve_web_search", "arguments": {"query": "hello", "max_results": 3}}


def test_keyless_mcp_rate_limit_error():
    p, _ = make(
        key=None,
        body={"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": [{"type": "text", "text": "Daily limit reached"}]}},
    )
    out = p.search("q")
    assert out["success"] is False and "rate limit" in out["error"]


def test_blank_query_sends_nothing():
    p, h = make()
    assert p.search("   ")["success"] is False and not h.calls


def test_api_error_envelope_without_key_leak():
    p, _ = make(status=401, body={"id": "r", "error": {"code": "invalid_api_key", "message": "Missing or invalid API key."}})
    out = p.search("q")
    assert out["success"] is False and "401" in out["error"] and "invalid_api_key" in out["error"]
    assert "k-secret" not in out["error"]


def test_non_json_error_body():
    p, _ = make(status=502, body=b"<html>bad gateway</html>")
    assert "502" in p.search("q")["error"]


def test_transport_failure():
    p, _ = make(raises=HttpError("timed out", "failed"))
    out = p.search("q")
    assert out["success"] is False and "request failed" in out["error"]


def test_invalid_json_success_body():
    p, _ = make(status=200, body=b"nope")
    assert p.search("q")["success"] is False


@pytest.mark.parametrize("status", [401, 403, 429, 500])
def test_does_not_forward_upstream_text(status):
    echo = "Bearer k-secret"
    p, _ = make(status=status, body={"error": {"code": echo, "message": echo}})
    out = p.search("q")
    assert not out["success"] and str(status) in out["error"]
    assert "k-secret" not in str(out)


def test_does_not_forward_exception_details():
    p, _ = make(raises=HttpError("Authorization: Bearer k-secret", "failed"))
    out = p.search("q")
    assert not out["success"] and "k-secret" not in str(out)


@pytest.mark.parametrize("body", [None, {}, {"results": {}}, {"error": "failed", "results": []}])
def test_protocol_error(body):
    assert not make(body=body)[0].search("q")["success"]


def test_safe_hits_and_query_limit():
    hits = [{"url": url} for url in ("file:///x", "https://", "https://u:p@test", "https://a/k-secret")]
    hits.append({"url": "https://example.org", "title": "k-secret", "snippet": "k-secret"})
    p, h = make(body={"results": hits})
    out = p.search("x" * 2001, 1)
    assert out["data"]["web"][0]["url"] == "https://example.org"
    assert "k-secret" not in str(out)
    assert len(h.calls[0][2]["json"]["query"]) == 2000


def test_legacy_host_preserves_explicit_keyless(monkeypatch):
    monkeypatch.delattr(mod.WebSearchProvider, 'is_keyless_available')
    assert make(key=None)[0].is_available()


@pytest.mark.parametrize('key', [None, 'k-secret'])
def test_extract_uses_matching_transport(key):
    page = {'title': 'Example', 'content': '# Example'}
    body = page if key else {'result': {'structuredContent': page, 'content': []}}
    p, h = make(key=key, body=body)
    out = p.extract(['https://example.org'], format='markdown')
    assert out == [{'url': 'https://example.org', 'title': 'Example', 'content': '# Example', 'raw_content': '# Example'}]
    method, url, kw = h.calls[0]
    assert method == 'POST'
    assert kw['headers']['User-Agent'] == 'ateve-hermes/0.3.0'
    if key:
        assert url == 'https://api.ateve.ai/v1/fetch'
        assert kw['json'] == {'url': 'https://example.org'}
        assert kw['headers']['Authorization'] == 'Bearer k-secret'
    else:
        assert url == mod.MCP_ENDPOINT
        assert 'Authorization' not in kw['headers']
        assert kw['json']['params'] == {'name': 'ateve_fetch', 'arguments': {'url': 'https://example.org'}}


def test_extract_text_json_fallback():
    p, _ = make(key=None, body={'result': {'content': [{'type': 'text', 'text': '{"title":"A","content":"B"}'}]}})
    assert p.extract(['http://example.org'])[0]['content'] == 'B'


@pytest.mark.parametrize('url', ['file:///tmp/x', 'https://u:p@example.org', 'https://example.org:bad', 'https://example.org\\evil', 'https://example.org\n'])
def test_extract_bad_urls_send_nothing(url):
    p, h = make()
    assert p.extract([url])[0]['error']
    assert not h.calls


@pytest.mark.parametrize('message', ["You've reached Ateve's daily free MCP request limit.", '429', 'quota exceeded', 'Daily limit reached'])
def test_daily_limit_is_rate_limit_for_search_and_extract(message):
    p, _ = make(key=None, body={'result': {'isError': True, 'content': [{'type': 'text', 'text': message}]}})
    assert p.search('q')['error'] == 'Ateve rate limit reached'
    assert p.extract(['https://example.org'])[0]['error'] == 'Ateve rate limit reached'


def test_keyless_mcp_error_text_not_echoed():
    p, _ = make(key=None, body={'result': {'isError': True, 'content': [{'type': 'text', 'text': 'private upstream details'}]}})
    assert 'private' not in str(p.search('q'))
    assert 'private' not in str(p.extract(['https://example.org']))


def test_extract_redacts_key_and_network_errors():
    p, _ = make(body={'title': 'k-secret', 'content': 'k-secret'})
    assert 'k-secret' not in str(p.extract(['https://example.org']))
    p, _ = make(raises=HttpError('Authorization: Bearer k-secret', 'failed'))
    assert 'k-secret' not in str(p.extract(['https://example.org']))


@pytest.mark.parametrize("text", ["", "unexpected upstream data", "URL: file:///etc/example"])
def test_unrecognized_mcp_data_is_never_a_successful_empty_search(text):
    p, _ = make(key=None, body={"result": {"content": [{"type": "text", "text": text}]}})
    assert p.search("q") == {"success": False, "error": "Invalid Ateve MCP search results"}


def test_explicit_empty_mcp_search():
    p, _ = make(key=None, body={"result": {"content": [{"type": "text", "text": "No search results found."}]}})
    assert p.search("q") == {"success": True, "data": {"web": []}}


@pytest.mark.parametrize("status", [401, 403, 429, 503])
def test_anonymous_http_errors_preserve_failover_status(status):
    p, _ = make(key=None, body={"error": "sensitive"}, status=status)
    out = p.search("q")
    assert not out["success"] and out["error"].startswith(f"HTTP {status}")
    assert "sensitive" not in out["error"]
