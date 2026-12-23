# Ateve Search for Hermes Agent

Search-only web provider for [Hermes Agent](https://github.com/NousResearch/hermes-agent) backed by the
[Ateve Search API](https://docs.ateve.ai/search/search-api-guide), which returns ranked results with titles, URLs and snippets.

Maintained by the Ateve team. Ateve's free tier includes 1,000 Search API requests per day ([pricing](https://ateve.ai/pricing)).

Search requests identify the integration and version via `User-Agent: ateve-hermes/0.1.0`. This adds no user or device identifier and sends no separate analytics request.

## Install

```bash
hermes plugins install zoe-ateve/hermes-ateve-search
hermes plugins enable ateve-search
```

Create a key at <https://ateve.ai/keys> and set `ATEVE_API_KEY` (for example through `hermes tools`).
Then select the provider:

```yaml
# ~/.hermes/config.yaml
web:
  search_backend: "ateve"
```

It is never selected automatically ahead of your existing choice. It does not provide `web_extract`; pair it
with an extract backend.

## Disclosure

- Network: each search sends the query text and your API key to `https://api.ateve.ai/v1/search` (through Hermes' `services.http`).
- The key is read only through `services.secrets` (`ATEVE_API_KEY`). No files, other credentials, telemetry, background processes or shell commands are used.
- No self-updating code, binaries or extra dependencies.

## Development

```bash
pip install -e /path/to/hermes-agent pytest
pytest tests
hermes plugins manifest . --check
hermes plugins validate . --require-sdk
```

MIT licensed.
MIT licensed.
