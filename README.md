# Ateve Search for Hermes Agent

Real-time web search provider plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent), powered by the [Ateve Search API](https://docs.ateve.ai/search/search-api-guide).

- **1,000 free Search API requests/day** — get an API key at [ateve.ai/keys](https://ateve.ai/keys) ([pricing](https://ateve.ai/pricing))
- **Built for AI agents** — ranked web results with titles, URLs, and clean snippets through Hermes' native `web_search` tool
- **Lightweight & zero extra dependencies** — uses Hermes' built-in `services.http` and `services.secrets`

## Example Search Result

When Hermes invokes `web_search` backed by Ateve:

```json
{
  "success": true,
  "data": {
    "web": [
      {
        "title": "Hermes Agent Plugin System",
        "url": "https://github.com/NousResearch/hermes-agent",
        "description": "Install community web search providers and configure search_backend in ~/.hermes/config.yaml.",
        "position": 1
      }
    ]
  }
}
```

## Quick Start

### 1. Install and enable the plugin

```bash
hermes plugins install zoe-ateve/hermes-ateve-search
hermes plugins enable ateve-search
```

### 2. Configure with the setup wizard (recommended)

Get your free API key (1,000 requests/day) at **[ateve.ai/keys](https://ateve.ai/keys)**, then run:

```bash
hermes tools
```

Go to **Web Search & Extract**, select **Ateve Search**, and enter your `ATEVE_API_KEY`.

### Or configure manually

Add your key to `~/.hermes/.env`:

```env
ATEVE_API_KEY=your-ateve-api-key
```

Set `ateve` as your search backend in `~/.hermes/config.yaml`:

```yaml
web:
  search_backend: "ateve"
```

> **Note:** This plugin provides `web_search` only (not `web_extract`). Pair it with any extract backend you prefer in `~/.hermes/config.yaml`.

## Privacy & Security

- Network: each search sends only the query text, result limit, and your `ATEVE_API_KEY` to `https://api.ateve.ai/v1/search` through Hermes' `services.http`.
- Attribution: requests include `User-Agent: ateve-hermes/0.1.0`. No user or device identifiers, no separate analytics requests.
- Credentials: `ATEVE_API_KEY` is read exclusively via Hermes' `services.secrets`. No file access, shell commands, background processes, or extra dependencies.

## Development

```bash
pip install -e /path/to/hermes-agent pytest
pytest tests
hermes plugins manifest . --check
hermes plugins validate . --require-sdk
```

MIT licensed.
