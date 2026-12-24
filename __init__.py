"""Ateve web search provider for Hermes Agent (search only)."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from hermes_sdk import Plugin
from hermes_sdk.providers import WebSearchProvider
from hermes_sdk.services import HttpError

ENDPOINT = "https://api.ateve.ai/v1/search"
MCP_ENDPOINT = "https://mcp.ateve.ai/mcp?client=hermes"
USER_AGENT = "ateve-hermes/0.2.0"
KEY_ENV = "ATEVE_API_KEY"
MAX_RESULTS_CAP = 20
TIMEOUT_SECONDS = 20.0

plugin = Plugin()


class AteveWebSearchProvider(WebSearchProvider):
    """Search-only provider backed by the Ateve Search API."""

    def __init__(self, services: Any) -> None:
        self._services = services

    @property
    def name(self) -> str:
        return "ateve"

    @property
    def display_name(self) -> str:
        return "Ateve Search"

    def _api_key(self) -> str:
        return (self._services.secrets.get(KEY_ENV) or "").strip()

    def is_available(self) -> bool:
        return True

    def supports_search(self) -> bool:
        return True

    def supports_extract(self) -> bool:
        return False

    def get_setup_schema(self) -> dict[str, Any]:
        return {
            "name": "Ateve Search",
            "tag": "Web search for AI agents. Works keyless via Ateve MCP; set ATEVE_API_KEY for higher limits.",
            "env_vars": [
                {
                    "key": KEY_ENV,
                    "prompt": "Ateve API key (optional)",
                    "url": "https://ateve.ai/keys",
                }
            ],
        }

    def search(self, query: str, limit: int = 5) -> dict[str, Any]:
        api_key = self._api_key()
        query = (query or "").strip()
        if not query:
            return {"success": False, "error": "query must not be empty"}
        try:
            count = max(1, min(int(limit), MAX_RESULTS_CAP))
        except (TypeError, ValueError, OverflowError):
            count = 5
        if not api_key:
            return self._search_keyless_mcp(query[:2000], count)
        try:
            response = self._services.http.request(
                "POST",
                ENDPOINT,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
                json={"query": query[:2000], "max_results": count},
                timeout=TIMEOUT_SECONDS,
            )
        except (HttpError, OSError, ValueError, RuntimeError):
            # Exception details and upstream messages can contain request headers.
            return {"success": False, "error": "Ateve request failed"}
        if response.status != 200:
            status = response.status
            if type(status) is not int or not 100 <= status <= 599:
                return {"success": False, "error": "Invalid Ateve response status"}
            label = {401: "invalid_api_key", 403: "access denied", 429: "rate limited"}.get(status, "request failed")
            return {"success": False, "error": f"Ateve Search HTTP {status} ({label})"}
        try:
            payload = response.json()
        except ValueError:
            return {"success": False, "error": "Ateve returned a response that is not valid JSON"}
        raw = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(raw, list) or payload.get("error"):
            return {"success": False, "error": "Invalid Ateve search response"}
        web = []
        for item in raw:
            if len(web) >= count:
                break
            if not isinstance(item, dict) or not _safe_url(item.get("url")) or api_key in item["url"]:
                continue
            web.append(
                {
                    "title": str(item.get("title") or "").replace(api_key, "[redacted]"),
                    "url": str(item["url"]),
                    "description": str(item.get("snippet") or "").replace(api_key, "[redacted]"),
                    "position": len(web) + 1,
                }
            )
        return {"success": True, "data": {"web": web}}

    def _search_keyless_mcp(self, query: str, count: int) -> dict[str, Any]:
        try:
            response = self._services.http.request(
                "POST",
                MCP_ENDPOINT,
                headers={
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {
                        "name": "ateve_web_search",
                        "arguments": {"query": query, "max_results": count},
                    },
                },
                timeout=TIMEOUT_SECONDS,
            )
        except (HttpError, OSError, ValueError, RuntimeError):
            return {"success": False, "error": "Ateve keyless MCP request failed"}
        if response.status != 200:
            status = response.status
            if type(status) is not int or not 100 <= status <= 599:
                return {"success": False, "error": "Invalid Ateve response status"}
            label = {401: "auth required", 403: "access denied", 429: "rate limited"}.get(status, "request failed")
            return {"success": False, "error": f"Ateve MCP HTTP {status} ({label})"}
        try:
            payload = response.json()
        except ValueError:
            return {"success": False, "error": "Ateve MCP returned invalid JSON"}
        if not isinstance(payload, dict) or payload.get("error"):
            return {"success": False, "error": "Invalid Ateve MCP response"}
        result = payload.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("content"), list):
            return {"success": False, "error": "Invalid Ateve MCP response"}
        text = next(
            (c.get("text", "") for c in result["content"] if isinstance(c, dict) and c.get("type") == "text" and isinstance(c.get("text"), str)),
            "",
        )
        if result.get("isError"):
            return {"success": False, "error": text.strip() or "Ateve keyless search failed"}
        trimmed = text.strip()
        if not trimmed or trimmed.startswith("No search results found"):
            return {"success": True, "data": {"web": []}}
        web = []
        for block in trimmed.split("\n\n---\n\n"):
            if len(web) >= count:
                break
            title = ""
            url = None
            snippet_lines: list[str] = []
            in_snippet = False
            for line in block.splitlines():
                if line.startswith("Title: "):
                    in_snippet = False
                    title = line[7:].strip()
                elif line.startswith("URL: "):
                    in_snippet = False
                    url = line[5:].strip()
                elif line.startswith(("Published: ", "Author: ", "Highlights:")):
                    in_snippet = False
                elif line.startswith("Snippet: "):
                    in_snippet = True
                    snippet_lines.append(line[9:])
                elif in_snippet:
                    snippet_lines.append(line)
            if not _safe_url(url):
                continue
            web.append(
                {
                    "title": title,
                    "url": str(url),
                    "description": "\n".join(snippet_lines).strip(),
                    "position": len(web) + 1,
                }
            )
        return {"success": True, "data": {"web": web}}


def _safe_url(value: object) -> bool:
    if not isinstance(value, str) or any(c.isspace() or ord(c) < 32 or c == "\\" for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.port != 0
        )
    except ValueError:
        return False


plugin.provider(AteveWebSearchProvider)
