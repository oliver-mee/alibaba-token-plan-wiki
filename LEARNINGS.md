# Project learnings (public)

What we have learned from keeping this catalogue measured against the live
gateway rather than against vendor pages. Every claim here comes from a
probe or a dated observation recorded in [`data/models.json`](data/models.json).

## Vendor pages disagree with the gateway, in both directions

- Alibaba's own model cards are written for Model Studio (pay-as-you-go), not
  for Token Plan. A feature listed on a card means the model supports it
  somewhere; it does not mean the Token Plan gateway serves it.
- The 2026-07-17 audit found the console wrong on 10 of 14 models and the
  community catalogue models.dev wrong on 6 of 14 for structured output alone.
- Worked example: `deepseek-v4.1-flash`'s card advertises structured outputs,
  but the plan gateway rejects strict `json_schema` with a 400 while
  `json_object` works. The card is true for Model Studio; the catalogue is
  true for the plan.

## The gateway is the only entitlement authority

- A model appearing in the platform changelog is not on the Token Plan until
  `GET /models` lists it. Third-party models typically land on the plan days
  to weeks after their changelog entry.
- `/models` is tier-aware and costs nothing. Personal is a strict subset of
  Team; both tiers use the same `sk-sp-` key prefix, so tier cannot be
  inferred from the key.
- A dated snapshot id (e.g. `qwen3.8-max-0902`) can 404 on the plan even while
  the stable alias (`qwen3.8-max`) serves that exact snapshot. Dated variants
  need their own probe and their own card; never inherit the base model's
  rates or behaviour.

## The subscription catalogue can run ahead of the gateway

- On 2026-12-19 the vendor's own subscription supported-models list
  (`qwencloud subscription tokenplan list --edition all --include-models`:
  Individual 29 / Team 39) was exactly the active catalogue plus
  `qwen4-35b-a3b` in both editions — while the free `GET /models` matrix
  the same day was unchanged (Team 35 / Personal 25 / CN Team 35) with no
  `qwen4-35b-a3b` on any keyed plan. A chat model entitled on either
  edition would list, so the model is watchlisted as
  subscription-listed-not-on-gateway: no row, no tier claim, no price.
- The same list correctly omitted exactly the four retired catalogue
  rows, so it is a real signal — just not an entitlement authority.
  Promotion still requires a `/models` listing.
- The plan docs then caught up with that list. On 2026-12-22 both
  editions' supported-model tables (Individual and Team, EN and CN, on
  both doc properties) gained a `qwen4-35b-a3b` row, and the Token Plan
  product updates carry an entry dated 2026-12-17 announcing it. The
  gateway was still unchanged on 2026-12-23 (Team 35 / Personal 25 /
  CN Team 35, no `qwen4-35b-a3b`), so the gap is now
  documentation-versus-discovery rather than subscription-versus-docs.
  The watchlist decision does not move with it: a chat model the plan
  entitles would list, and a catalogue row `/models` does not serve would
  read as drift on every check. Plan tables are also not a discovery
  mirror — the Individual table lists the three HappyHorse async video ids
  `/models` never carries — so a table row alone never promotes a model here.
- The two vendor CLIs cross-check quota: `qwencloud` subscription status
  and `bl usage token-plan` reported the same monthly percentage and
  reset instant. Seat/member payloads are reduced to counts before
  anything is recorded; account and subscription ids are never emitted.

## Promotions are time-sensitive and inconsistently applied

- Advertised discounts are honoured unevenly: one model's 50% off applied to
  billed credits, a sibling's 20% off did not, on the same date, on the same
  tier. Measure per model; a doc claim of a discount is not a billed
  discount.
- Night-window (22:00-08:00) half-price rosters change per model release and
  differ between Personal and Team (e.g. `qwen3.8-max` has the night promo on
  Personal only). Re-verify the roster rather than assuming it follows the
  supported-models table.

## Capability contracts move without notice

- A probe is true on the date it was taken. The same request has returned 400,
  200, and 403 for the same model across weeks as vendor entitlements
  changed (`deepseek-v4-flash` on `/responses`: unsupported 2026-07-24,
  working 2026-08-14, Personal-tier 403 2026-09-16).
- Published ceilings are not always enforced by the gateway (max_tokens and
  thinking_budget both accepted beyond the card numbers). Treat ceilings as
  contract, not as tested boundaries.
- Two OpenAI-compatible surfaces behave differently: the Chat Completions
  surface and the Anthropic-compatible surface (no listing, but every chat
  model callable by id) disagree on forced-tool structured output. Claude
  Code users live on the second surface and need that in mind.

## Catalogue hygiene

- A model that leaves `/models` should be pulled or marked `unlisted` in the
  same pass; a selectable-but-dead row is a worse outcome than a missing row.
- `unlisted` has two distinct meanings in this data: callable by exact id but
  absent from the listing (e.g. `deepseek-v4-pro-0813`), versus async-only
  endpoints that never list (all video models).
- Unknown fields stay labelled unknown. This catalogue prefers an explicit
  gap over a plausible value, and dates its evidence so staleness is visible.

## Promotions and seat prices move; date every figure (2026-12-19 review)

- The `qwen3.7-max` 50%-off card campaign that the July 2026 chart was
  built around had ended by the 2026-09-15 card re-check. A chart that
  folds a limited-time discount into its base rates silently becomes
  wrong; base rates and promotions are now recorded separately.
- Credits promotions are a different layer from card promotions and move
  on their own schedule: DeepSeek's 50%-off-Credits window widened from
  nightly 22:00-08:00 to full off-peak hours on 2026-12-18 (vendor
  changelog 2026-12-14), while some overview pages captured 2026-12-19
  still printed the old window. The later, more specific source wins,
  and the divergence itself is worth recording.
- Qwen3.8's 60%-off-Credits night discount is Personal-only. Promotion
  rosters differ by tier; never generalise one tier's list to the other.
- Team seat prices fell between July and December 2026 ($30/$100/$200
  to $20/$75/$180) with quotas unchanged. Seat economics quoted from a
  console capture expire like any other price.
- Artificial Analysis rescaled its Intelligence Index (v5.0.2 by the
  2026-12-16 capture): scores are not comparable with the June/July 2026
  figures the original chart used, and most older plan models have no
  score in the current capture. Unscored stays unscored; do not mix
  index versions on one axis.
- CN Personal remains unkeyed by design. Vendor docs describing all
  four plans do not make the fourth one measured; coverage wording must
  say which plans are gateway-checked and which are docs-only.
