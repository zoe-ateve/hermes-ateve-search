"""Ateve web search provider for Hermes Agent (search only)."""

from __future__ import annotations

from typing import Any

from hermes_sdk import Plugin
from hermes_sdk.providers import WebSearchProvider
from hermes_sdk.services import HttpError

ENDPOINT = "https://api.ateve.ai/v1/search"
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
        return bool(self._api_key())

    def supports_search(self) -> bool:
        return True

    def supports_extract(self) -> bool:
        return False

    def get_setup_schema(self) -> dict[str, Any]:
        return {
            "name": "Ateve Search",
            "badge": "free tier",
            "tag": "Web search API for AI agents. Free tier: 1,000 Search API requests/day.",
            "env_vars": [
                {
                    "key": KEY_ENV,
                    "prompt": "Ateve API key",
                    "url": "https://ateve.ai/keys",
                }
            ],
        }

    def search(self, query: str, limit: int = 5) -> dict[str, Any]:
        api_key = self._api_key()
        if not api_key:
            return {"success": False, "error": f"{KEY_ENV} is not set"}
        query = (query or "").strip()
        if not query:
            return {"success": False, "error": "query must not be empty"}
        try:
            count = max(1, min(int(limit), MAX_RESULTS_CAP))
        except (TypeError, ValueError):
            count = 5
        try:
            response = self._services.http.request(
                "POST",
                ENDPOINT,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": "ateve-hermes/0.1.0",
                },
                json={"query": query[:2000], "max_results": count},
                timeout=TIMEOUT_SECONDS,
            )
        except HttpError as exc:
            return {"success": False, "error": f"Ateve request failed: {exc}"}
        if response.status != 200:
            return {"success": False, "error": _error_message(response)}
        try:
            payload = response.json()
        except ValueError:
            return {"success": False, "error": "Ateve returned a response that is not valid JSON"}
        raw = payload.get("results") if isinstance(payload, dict) else None
        web = []
        for item in (raw if isinstance(raw, list) else [])[:count]:
            if not isinstance(item, dict) or not item.get("url"):
                continue
            web.append(
                {
                    "title": str(item.get("title") or ""),
                    "url": str(item["url"]),
                    "description": str(item.get("snippet") or ""),
                    "position": len(web) + 1,
                }
            )
        return {"success": True, "data": {"web": web}}


def _error_message(response: Any) -> str:
    detail = ""
    try:
        body = response.json()
        error = body.get("error") if isinstance(body, dict) else None
        if isinstance(error, dict):
            detail = " ".join(
                str(part) for part in (error.get("code"), error.get("message")) if part
            )
    except ValueError:
        pass
    suffix = f": {detail}" if detail else ""
    return f"Ateve Search API returned HTTP {response.status}{suffix}"


plugin.provider(AteveWebSearchProvider)
