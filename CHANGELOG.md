# Changelog
Monthly snapshot tags (`vYYYY.MM`) mark catalogue state; per-move changes are in git history. Downstreams should cite a tag or commit.
## Unreleased
- Table headers raised to 11.5px and mobile cell padding to 8px for legibility; EN key-label wording ("secondary") and the renewal/quota-reset policy entry re-verified against the 2026-12-25 captures.
- Site search/filter/compare and accessibility pass (labels, focus, contrast, table semantics).
- Slim/CSV catalogue projections (`data/models-slim.json`, `data/models.csv`) via `scripts/generate-projections.py`.
- Artificial Analysis logo attribution wherever AA data is shown.

## v2026.12 — 2026-12-19
- Catalogue 38 active models, Team 23 chat / Personal 15 chat.
- Probe batteries deepseek-v4.1-flash-1214, glm-5.4, audio models (5111356).
- llms.txt/llms-full.txt, context7.json, docs pages, CI + secret scanning added.
