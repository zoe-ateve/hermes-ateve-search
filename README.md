# Ateve Search for Hermes Agent

> Use web search to find out what happens when a task in a Python TaskGroup fails. Link to the docs and the PEP behind exception groups.

**Example search results** · Illustrative snippets. Live results may vary.

1. [Coroutines and Tasks — Task Groups](https://docs.python.org/3/library/asyncio-task.html#task-groups)

   When a task raises an exception other than cancellation, the group cancels the remaining tasks and waits for them to finish.
2. [PEP 654 – Exception Groups and except*](https://peps.python.org/pep-0654/)

   Python can raise related exceptions together and let callers handle each matching type separately.

**[1,000 free Search API requests per day](https://ateve.ai/pricing)** · [Get your API key](https://ateve.ai/keys)

## Install on Hermes Agent 1.0.6 or later

Save your key as `ATEVE_API_KEY` in the environment that runs Hermes. Keep it out of chat and shell history.

```sh
hermes plugins install zoe-ateve/hermes-ateve-search
hermes plugins enable ateve-search
```

Set `search_backend` under `web` in `~/.hermes/config.yaml`. If you already have a `web` section, update that section and keep your other settings.

```yaml
web:
  search_backend: ateve
```

Start a new Hermes session and try the question above. Look for a web search with linked titles and short descriptions. Ateve returns up to 20 results per search and uses the first 2,000 characters of your query. Ateve provides search only. Keep your existing `web_extract` backend for reading full pages.

## What gets sent

Hermes sends your search query, result limit and API key to `https://api.ateve.ai/v1/search`. The User-Agent identifies the plugin and version. The plugin uses Hermes’ secret and HTTP services and sends no separate analytics requests.

[Source code](https://github.com/zoe-ateve/hermes-ateve-search) · [Search API guide](https://docs.ateve.ai/search/search-api-guide) · MIT

## Development

```bash
pip install -e /path/to/hermes-agent pytest
pytest tests
hermes plugins manifest . --check
hermes plugins validate . --require-sdk
```
