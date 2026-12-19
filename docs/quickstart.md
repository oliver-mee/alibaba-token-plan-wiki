# Quickstart
Token Plan keys start `sk-sp-` (Personal and Team share the prefix; tier is not derivable from the key). They are not DashScope pay-as-you-go or Coding Plan keys.
- Global OpenAI-compatible: `https://token-plan.maas.qwencloudapi.com/compatible-mode/v1`
- CN OpenAI-compatible: `https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1`
- Anthropic surface: `https://token-plan.maas.qwencloudapi.com/apps/anthropic` (CN: `qianwenaiapi.com` host)
```bash
export ALIBABA_TOKEN_PLAN_API_KEY=sk-sp-...
curl "$BASE/models" -H "Authorization: Bearer $ALIBABA_TOKEN_PLAN_API_KEY"
```
Current model ids/tiers: `../llms-full.txt` or `../data/models.json`. Context7: `/oliver-mee/alibaba-token-plan-wiki`.
