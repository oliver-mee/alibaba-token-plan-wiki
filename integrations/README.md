# AA + CLI integrations

Data provided by Artificial Analysis (https://artificialanalysis.ai/).
Attribution required for all use. Fixture scores in `fixtures/` and the
seed `generated/intelligence-vs-credits.json` are synthetic dry-run data,
labelled `data_origin: fixture` — never publish them as AA data. A live
refresh overwrites the generated file atomically.

## Artificial Analysis

- Official API only, no scraping. `aa_refresh.py` calls
  `GET /api/v2/language/models/free` (all pages, one capture, one
  `intelligence_index_version`); `--tier pro` uses `/language/models`.
- Key only from env `AA_API_KEY`. Absent key = exit 2, nothing written.
- Join key is `aa_slug + aa_effort` (`aa_aliases.json`, 23 chat models).
  `qwen3.8-flash` is unresolved (no recorded AA row) and exits 1.
  `deepseek-v4-pro`/`-0813` and `deepseek-v4.1-flash`/`-1214` share slugs.
- Derived: intelligence and coding per 1k credits at a stated 3:1
  input:output workload, 1 credit = 0.01 RMB, card RMB/1M rates.
  AA publishes no Coding Index now (field null upstream), so
  `coding_per_1k_credits` is null with a reason, never substituted.
- MCP alternative for interactive agents:
  `https://mcp.artificialanalysis.ai/mcp` (OAuth sign-in, or `x-api-key`
  for deployed agents). Captures use REST for reproducibility.

```bash
python3 integrations/aa_refresh.py --fixture integrations/fixtures/aa_free_page.json --dry-run
AA_API_KEY=... python3 integrations/aa_refresh.py   # from 1Password, not chat
```

## CLI checks (pinned bl 2.25.0, qwencloud 1.10.0)

```bash
python3 integrations/cli_checks.py tokenplan-models [--purchased individual,team]
python3 integrations/cli_checks.py qwencloud-status
python3 integrations/cli_checks.py bailian-cn qwen3.7-max glm-5.2
python3 integrations/cli_checks.py modelstudio-openapi
python3 integrations/cli_checks.py anthropic-bare qwen4-max            # dry-run
python3 integrations/cli_checks.py anthropic-bare qwen4-max --live --confirm-spend
```

- `tokenplan-models` is anonymous (no login): both editions, diffed vs
  `data/models.json` plus optional `--gateway-models` / `--docs-models`
  captures. Listed-but-unpurchased needs `--purchased`.
- Seat output is counts only; PII keys/values are redacted and scanned.
- `bailian-cn` replaces the camofox console-flag audit with
  `bl model list --model <id>` features. `ABSENT` ≠ `NO`. Catalogue
  prices print as-is; basis/currency is not in the payload.
- Telemetry: no documented opt-out flag in either CLI's `--help`;
  scripts set `DO_NOT_TRACK` etc. and omit `bl --biz-from`. Best-effort,
  not verified off.
- Version drift fails loud; re-verify shapes before bumping pins.

## Oliver's remaining steps (agent must not do these)

1. AA key: on omevps, inject from 1Password into the environment only,
   e.g. `AA_API_KEY=$(op read 'op://<vault>/<item>/<field>') python3
   integrations/aa_refresh.py`. Never paste the key in chat or argv.
   Confirm the key's tier covers the free endpoint (any valid key does)
   and that external publication of AA-derived chart data is within the
   key's licence (free tier is internal use with attribution;
   redistribution needs a commercial agreement).
2. QwenCloud: on omevps run `qwencloud auth login` and complete the
   PKCE/device flow in a browser. Currently `authenticated: false`.
   Then `qwencloud-status` and `tokenplan-models --purchased ...` run
   without further input.
3. Bailian CN: saved `bl` OAuth is international-site
   (ap-southeast-1). For CN plan usage run on omevps:
   `bl --config cn auth login --oauth` (domestic default; `--no-browser`
   if no local browser, paste the callback URL). A separate profile is
   required: the CLI refuses a domestic target under the international
   OAuth profile (verified 2026-12-19). Prefer OAuth STS over permanent
   AK/SK. Then `bailian-cn --bl-profile cn` verifies.
4. ModelStudio OpenAPI (only if CLI paths prove insufficient): primary
   account grants a RAM user `AliyunTokenPlanReadOnlyAccess` +
   `AliyunBSSReadOnlyAccess`, assigns the Subscription plan role in
   Model Studio Account Management, and provides credentials via env /
   `bl` OAuth STS. No credentials are handled by these scripts.
5. Anthropic bare probe live run: approve model + region + 1 request
   (max_tokens 16) explicitly; key via env only.
