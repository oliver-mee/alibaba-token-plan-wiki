# Current Token Plan policy notes

Evidence checked 2026-12-19 against the vendor doc captures of that date
(EN/CN Personal and Team overviews, FAQs, management and quick-start pages),
reconciling the October 21-28 captures, with the renewal/quota-reset FAQ entry
and the EN key-label wording re-checked on the 2026-12-25 captures. These
current notes supersede older
cycle-reset and pack-limit descriptions, not historical measurements.
Vendor policy claims below are not measured credit coefficients or account
health. No paid inference was used for this update.

## Coverage: what is keyed and what is docs-only

Global Personal, Global Team and CN Team are covered by gateway keys and
`GET /models` evidence. **CN Personal is documented by the vendor but unkeyed
in this project**: statements about it here and in the catalogue are
docs-only, not gateway-measured, and must not be read as verified parity
with the other three plans.

## Personal subscriptions (Global, as published 2026-12-19)

- Tiers: Lite $6/month for 20,000 Credits, Essential $10 for 45,000,
  Standard $18 for 80,000, Pro $43 for 200,000. A limited-time new-user
  price ($3 Lite / $5 Essential) was shown on the same page; treat it as a
  promotion, not the list price.
- A **renewal does not reset the monthly quota** (vendor FAQ entry added 2026-12-25, EN and CN, on both the
  Individual and Team FAQ pages and all four help mirrors): while the current subscription month is still in
  progress, a manual or automatic renewal only extends the subscription; the monthly quota returns when the next
  subscription month begins, and the reset date follows the **subscription date**, not the payment date ("check
  the start date of your plan"). The Team FAQ already said this on 2026-10-28; the December 25 entry states it on
  the Individual pages as well. This documents existing behaviour — no quota size, price or credit coefficient
  moved.
- An upgrade does **not** reset the subscription cycle. Pay the monthly price **difference**, prorated for remaining days; the extra current-cycle Credits are the monthly quota **difference**, prorated for remaining days. The full new tier's monthly quota starts next subscription month.
- Credit Packs add **20,000 Credits per pack** ($15/pack/month as published 2026-12-19), outside the monthly quota, with at most **five held simultaneously**. A valid subscription is required. Packs are valid one month, expire without rollover/refund, and are consumed after the plan allowance. Service pauses only when both plan allowance and available pack Credits are exhausted. The sales label per month is not a recurring addition to the plan quota.
- Personal is single-user only. Account/API-key sharing between people is prohibited. One account may hold up to **5 API keys** (2026-12-23): a primary key plus up to four derived keys, which the same user may map to separate devices or tools and reset independently.
- The October 22 CN Personal supported-tool wording drops Trae and Lingma. The EN list was unchanged then. This is regional documentation divergence, not a model delisting or evidence that those clients cannot connect. It was not re-verified in the 2026-12-19 captures (nav presence of a tool page is not a supported-tools list).

## Key lifecycle

As published 2026-12-23 and rewritten across every plan page on 2026-12-24, Individual accounts and Team seats each support **up to 5 API keys**: one primary key (created with the subscription, or auto-generated when a seat is assigned) and up to four derived keys — labelled "secondary" throughout the EN pages since 2026-12-25 (captures before that said "derived" on the overviews), 主 / 副 on the CN pages. All keys on a subscription or seat share its Credits and the same model access. Keys are created, renamed, reset and (derived keys only) deleted individually; the primary key cannot be deleted, and resetting it leaves derived keys working. A new value is displayed in full exactly once. Usage is counted at subscription or seat level and is not split per key.

Expiry, renewal and repurchase do not rotate or discard keys: expiry makes them temporarily unavailable, and renewal or repurchase restores every key without tool reconfiguration. Replacing a key is an explicit per-key Reset. On Team, seat reclamation, role change and member removal apply to all keys under that seat — reclaimed keys go unavailable but are not deleted, member removal revokes them immediately, and an unassigned seat cannot create or reset keys. This is vendor policy, not an instruction to rotate credentials or evidence of current account health.

## Team subscriptions

- Seat prices and quotas as published 2026-12-19: Standard **$20/seat/month
  for 25,000 Credits**, Pro **$75 for 100,000**, Max **$180 for 250,000**
  Credits/seat/subscription month. (July 2026 console prices were
  $30/$100/$200 for the same quotas; the December figures supersede them.)
  Quotas reset at the next subscription month, not immediately on mid-cycle
  renewal. A shared Team Credit Pack contains **625,000 Credits** ($700/pack
  as published 2026-12-19), valid one month; seat quota is consumed before
  shared packs and unused quota does not roll over. These are quota/price
  disclosures, not changed per-model credit coefficients.
- Team concurrency is explicitly dynamic, adjusted to resource load. Published TPM/RPM are not a static promised agent/concurrency count.
- Seat downgrades are unsupported. On member removal, a seat returns to the reusable pool only if the member used zero Credits; a used seat does not return. Do not generalise an older unconditional seat-reclaim sentence to member removal.
- A shared-pack member cap can be changed only once every 24 hours and only for a seated member. Available quota is the smaller of the configured cap and organisation shared-pack balance.

## Documented Credits promotions (not in the base price chart)

- DeepSeek: `deepseek-v4-pro-0813`, `deepseek-v4-flash-0731`,
  `deepseek-v4.1-flash`, `deepseek-v4.1-flash-1017` and
  `deepseek-v4.1-flash-1214` get **50% off Credits** in off-peak hours.
  Until 2026-12-17 that meant 22:00-08:00 UTC+8 nightly; the vendor
  changelog notice of 2026-12-14 (model-updates/118983, "Longer off-peak
  hours for DeepSeek models") widened it from 2026-12-18 to Mon-Fri
  00:00-09:00, 12:00-14:00 and 18:00-24:00 UTC+8 plus all day at weekends
  and Chinese statutory holidays. Some overview pages captured 2026-12-19
  still print the old 22:00-08:00 wording; the changelog is the later,
  more specific source. Billing was not re-measured for this note.
- Qwen: on **Personal only**, `qwen3.8-max` and `qwen3.8-flash` get **60%
  off Credits** between 22:00 and 08:00 UTC+8 (Personal overviews,
  captured 2026-12-19). The Team overview does not list them.
- Card promotions are separate from Credits promotions: the
  `qwen3.7-max` 50%-off card campaign had ended by the 2026-09-15 card
  re-check (base rates only), and the `qwen3.7-plus` 20%-off card campaign
  was still shown then but was measured in July 2026 **not** to reach the
  credit bill; its current state is unverified. See
  `data/model-studio-pricing-cn.md`.

## Purchase visibility

The EN overview explicitly says purchase and use are Singapore-only: switch the Model Studio console to Singapore. The 2026-12-19 Personal overview likewise states the only available region is Singapore with Global deployment and cross-border data transfer. A hidden entry in another region is not proof of product retirement. CN remains a distinct Beijing product/authentication realm.

## Primary sources

Captured 2026-12-19, reconciling October 21-28 captures:

- [EN Personal overview](https://docs.qwencloud.com/token-plan/personal/token-plan-personal-overview) and [EN Team overview](https://docs.qwencloud.com/token-plan/team/token-plan-team-overview): tier/seat prices and quotas, Credit Packs, night/off-peak discount lists, Singapore region wording.
- [EN Personal FAQ](https://www.alibabacloud.com/help/en/model-studio/token-plan-personal-faq), capture `cloud-en-token-plan-personal-faq.txt`: monthly quota and pack sections, upgrade proration, sharing and multiple-device answers.
- [CN Personal FAQ](https://help.aliyun.com/zh/model-studio/token-plan-personal-faq), capture `cloud-cn-token-plan-personal-faq.txt`.
- [EN overview](https://www.alibabacloud.com/help/en/model-studio/token-plan-overview), capture `cloud-en-token-plan-overview.txt`: Singapore notice, pack pricing and quota footnotes.
- [EN Team FAQ](https://www.alibabacloud.com/help/en/model-studio/token-plan-team-faq), capture `cloud-en-token-plan-team-faq.txt`: dynamic concurrency, no downgrade, seat quotas and shared pack.
- [EN Team management](https://www.alibabacloud.com/help/en/model-studio/token-plan-team-management), capture `cloud-en-token-plan-team-management.txt`: member removal and shared-pack cap.
- [CN Personal overview](https://platform.qianwenai.com/docs/token-plan/personal/token-plan-personal-overview) and [EN Personal overview](https://docs.qwencloud.com/token-plan/personal/token-plan-personal-overview): separately captured supported-tool lists (October wording; see caveat above).
- Vendor changelog 2026-12-14, model-updates/118983: longer DeepSeek off-peak hours, effective 2026-12-18.
