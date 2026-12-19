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
- Join key is `aa_slug` alone (`aa_aliases.json`, 23 chat models): AA slugs are unique per effort variant, canonical slug = highest/default effort, lower efforts suffixed. `aa_effort` records the row's named effort for comparability.
  `qwen3.8-flash` maps to candidate slug `qwen3-8-flash-next` (score null on v5.1; identity not proven).
  `deepseek-v4-pro`/`-0813` and `deepseek-v4.1-flash`/`-1214` share slugs.
- Derived: intelligence and coding per 1k credits at 99% input / 1%
  output with 95% of input cache-hit. Basis is measured aggregate
  interactive-agent percentages only (99.5% input / 95.7% cached
  overall; recent aggregate 99.6% / 98.5%), no raw usage published.
  Site sliders adjust blend and cache-hit. 1 credit = 0.01 RMB.
- Stored older AA scores for models without a current-version score
  are emitted as `chart.legacy_points`: opt-in faded layer on the
  site, version-labelled where recorded, never rescaled and excluded
  from Pareto.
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
python3 integrations/cli_checks.py bailian-cn qwen3.7-max glm-5.2   # domestic
python3 integrations/cli_checks.py bailian-cn --console-site international \
    --console-region ap-southeast-1 qwen4-35b-a3b qwen4-max         # Global
python3 integrations/cli_checks.py modelstudio-openapi
python3 integrations/cli_checks.py anthropic-bare qwen4-max            # dry-run
python3 integrations/cli_checks.py anthropic-bare qwen4-max --live --confirm-spend
```

Live-verified 2026-12-19 (omevps, both CLIs authenticated):

- `tokenplan-models`: individual 29 / team 39 — exactly the active
  catalogue rows plus `qwen4-35b-a3b` in both editions. The gateway
  `/models` matrix the same day (35/25/35) does not list it, so it is
  watchlisted as subscription-listed-not-on-gateway, not catalogued.
  The surface answers anonymously; listed-but-unpurchased needs
  `--purchased` (owned edition from `qwencloud-status`).
- `qwencloud-status`: auth is whitelisted (account id never emitted),
  seat output is counts only (including zero seats), PII keys/values
  are redacted and scanned. Individual monthly-Credits percentage and
  reset agree with `bl usage token-plan` on the international profile.
- `bailian-cn` replaces the camofox console-flag audit with
  `bl model list --model <id>` features. `ABSENT` ≠ `NO`. Catalogue
  prices print as-is; basis/currency is not in the payload and they do
  not always match card rates, so never substitute them. Domestic
  usage needs a domestic OAuth profile; the international profile is
  refused for that target. A stale console session exits 3 once and
  renews on retry (script retries once).
- Telemetry: no documented opt-out flag in either CLI's `--help`;
  scripts set `DO_NOT_TRACK` etc. and omit `bl --biz-from`. Best-effort,
  not verified off.
- Version drift fails loud; re-verify shapes before bumping pins.

## Oliver's remaining steps (agent must not do these)

1. AA key: on omevps, inject from 1Password into the environment only,
   e.g. `AA_API_KEY=$(op read 'op://<vault>/<item>/<field>') python3
   integrations/aa_refresh.py`. Never paste the key in chat or argv.
   AA scores are public on artificialanalysis.ai and via the official
   API/MCP; publish them with attribution (logo + credit line, capture
   date, index version, effort variant), per Oliver's direction
   2026-12-19. Fixture/synthetic scores must never be published as AA data.
2. QwenCloud: DONE 2026-12-19 — device-flow login, `server_verified:
   true`. The token expires 2026-12-21; confirm renewal/refresh then.
   Re-login if needed: `qwencloud auth login` on omevps.
3. Bailian CN: saved `bl` OAuth is international-site
   (ap-southeast-1) and reads Global quota live. For CN plan usage run
   on omevps: `bl --config cn auth login --oauth` (domestic default;
   `--no-browser` if no local browser, paste the callback URL). A
   separate profile is required: the CLI refuses a domestic target
   under the international OAuth profile (verified 2026-12-19), and no
   `cn` profile exists yet, so CN quota/seats are still unread. Prefer
   OAuth STS over permanent AK/SK. Then `bailian-cn --bl-profile cn`
   verifies.
4. ModelStudio OpenAPI (only if CLI paths prove insufficient): primary
   account grants a RAM user `AliyunTokenPlanReadOnlyAccess` +
   `AliyunBSSReadOnlyAccess`, assigns the Subscription plan role in
   Model Studio Account Management, and provides credentials via env /
   `bl` OAuth STS. No credentials are handled by these scripts.
5. Anthropic bare probe live run: approve model + region + 1 request
   (max_tokens 16) explicitly; key via env only.
