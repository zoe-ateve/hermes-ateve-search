# Ateve Search and Fetch for Hermes

A web provider for search results and Markdown page extraction. It works without an API key through Ateve's hosted MCP endpoint. An optional `ATEVE_API_KEY` uses the REST API instead.

## Install and choose a provider

```sh
hermes plugins install zoe-ateve/hermes-ateve-search
hermes plugins enable ateve-search
```

To select Ateve explicitly, update the existing `web` section in `~/.hermes/config.yaml`:

```yaml
web:
  search_backend: ateve
  extract_backend: ateve
```

Restart the Hermes session. Installation does not edit your configuration or select Ateve over an existing provider. Search and extraction can use different providers.

On hosts exposing the SDK's `is_keyless_available` capability, the plugin reports credentialed availability only when a key is configured and separately reports keyless availability. Participation in an automatic keyless rotation depends on the host's selection policy and plugin proxy support. Older hosts without this capability keep the plugin available for the existing explicit keyless setup. This plugin does not change the host's rotation order.

## Optional credentials and limits

Configure `ATEVE_API_KEY` through the Hermes secret service for higher limits. Keep credentials out of chat, source files, URLs and shell history. With no key, both search and extraction use MCP. With a key, both use REST; an invalid key is reported instead of silently switching to anonymous access.

Anonymous access is limited by Ateve per public IP. Search and extraction share the server's daily and short-term quota. Current server defaults are 100 requests per UTC day and 2 requests per second; deployed settings can differ. Daily quota exhaustion, short-term rate limits and HTTP 429 are reported as rate-limit errors so a compatible host can fail over. The plugin makes one request per search or extracted URL and does not retry automatically. Extraction returns one result or error per supplied URL. A batch consumes one request for each valid URL attempted.

Search accepts up to 20 results and sends the first 2,000 query characters. Successful results contain title, URL, description and position. Fetch accepts HTTP(S) URLs without credentials and returns title and Markdown content. Hermes applies its normal website and private-network policies before calling the provider. Other integrations calling the provider directly must apply their own destination policy.

## Data sent and attribution

Search sends the query and result limit. Fetch sends the requested URL. Without a key these go to `https://mcp.ateve.ai/mcp?client=hermes`, using `ateve_web_search` or `ateve_fetch`. With a key these go to `https://api.ateve.ai/v1/search` or `/v1/fetch`, with the key in the authorization header. Both transports send `User-Agent: ateve-hermes/0.3.0` to identify the plugin version. There are no separate analytics requests, installation identifiers or personal identifiers added by the plugin.

## Development

Use a Python version supported by Hermes and install its SDK and pytest:

```sh
pip install -e /path/to/hermes-agent pytest
pytest tests
hermes plugins manifest . --check
hermes plugins validate . --require-sdk
```

The tests use mock HTTP responses. They cover both transports, search and extraction, legacy availability, rate-limit normalization, invalid responses, URL validation and credential redaction. They do not make live searches or fetch pages.
