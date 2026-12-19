# Agent guide
- Start: `llms.txt`, then `llms-full.txt`; canonical data `data/models.json` (trust its `updated`).
- Context7 library: `/oliver-mee/alibaba-token-plan-wiki`.
- Tier not derivable from `sk-sp-` key. `/models` listing ≠ entitlement.
- CN Personal mirrors Global Personal per vendor docs (docs-only here).
- AA scores: attribution + capture date/version, see `NOTICE.md`.
- Regenerate agent files: `python3 scripts/generate-llms.py` after catalogue changes.
- Regenerate projections: `python3 scripts/generate-projections.py` (slim JSON + CSV); `--check` in CI.
- AA logo/attribution: unmodified files in `assets/artificial-analysis/`, shown wherever AA data appears (site, README, NOTICE, llms, projections).
- Probes spend credits: `probe-capabilities.py` requires `--yes`; never run without explicit approval.
