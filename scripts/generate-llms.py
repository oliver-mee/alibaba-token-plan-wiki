#!/usr/bin/env python3
"""Generate llms.txt + llms-full.txt from data/models.json. No network."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
d = json.loads((ROOT/"data/models.json").read_text())
models = [m for m in d["models"] if m.get("status")=="active"]
chat = [m for m in models if m.get("kind")=="chat"]
team = [m for m in chat if "team" in m.get("tiers",[])]
personal = [m for m in chat if "personal" in m.get("tiers",[])]
llms = f"""# Alibaba Token Plan Wiki

> Measured reference for Alibaba Cloud / Qwen Cloud Token Plan: model catalogue, tier entitlements, capability probes and credit pricing. Catalogue updated {d['updated']}; trust data/models.json over prose. Team {len(team)} chat models, Personal {len(personal)} (strict subset). 1 credit = 0.01 RMB (measured).

## Docs
- [Full catalogue for agents](llms-full.txt): every active model id, tier, limits, capabilities
- [Machine-readable catalogue](data/models.json): canonical JSON
- [Quickstart](docs/quickstart.md): endpoints, key types, first call
- [Choosing a model](docs/choosing-a-model.md): tier and capability guidance
- [Errors and traps](docs/errors.md): listing vs entitlement, tier inference, dated ids
- [Policy](POLICY.md): subscription and Credit Pack policy
- [Learnings](LEARNINGS.md): evidence and catalogue hygiene lessons
- [Context7](https://context7.com/oliver-mee/alibaba-token-plan-wiki): library /oliver-mee/alibaba-token-plan-wiki

## Notes
- Same sk-sp- key prefix for Personal and Team; tier is not derivable from the key.
- /models listing is not proof of inference entitlement.
- CN Personal mirrors Global Personal per vendor docs; gateway-checked plans are Global Personal, Global Team, CN Team.
- Artificial Analysis scores, where shown, are © Artificial Analysis (https://artificialanalysis.ai), non-commercial use with attribution; see NOTICE.md.
"""
def row(m):
    lim=m.get("limit") or {}; cap=m.get("capabilities") or {}
    aa=""
    if m.get("aa_intelligence") is not None:
        ev=m.get("aa_evidence") or {}
        aa=f" AA intelligence {m['aa_intelligence']:.1f} (Artificial Analysis, captured {str(ev.get('captured_at','unknown'))[:10]}, index version {ev.get('index_version_guess') or 'unlabelled in source'}, {m.get('aa_url','')})"
    return (f"- {m['id']} | {m.get('kind')} | tiers {','.join(m.get('tiers',[]))} | vendor {m.get('vendor')} "
            f"| context {lim.get('context')} | max output {lim.get('output')} "
            f"| structured_output {cap.get('structured_output')} | reasoning {cap.get('reasoning')} "
            f"| tool_call {cap.get('tool_call')} | input {','.join((m.get('modalities') or {}).get('input',[]))}{aa}")
full = [f"# Alibaba Token Plan — full catalogue ({d['updated']})","",
 f"Team {len(team)} chat, Personal {len(personal)} chat (strict subset), {len(models)} active models total.",
 "Endpoints: Global https://token-plan.maas.qwencloudapi.com/compatible-mode/v1 ; CN https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1",
 "Anthropic surface: Global https://token-plan.maas.qwencloudapi.com/apps/anthropic ; CN https://token-plan.maas.qianwenaiapi.com/apps/anthropic",
 "1 credit = 0.01 RMB (measured). Tier not derivable from sk-sp- key. /models listing != entitlement.",
 "CN Personal mirrors Global Personal per vendor docs (docs-only, unkeyed in this project).",
 "Artificial Analysis scores © Artificial Analysis https://artificialanalysis.ai — non-commercial, attribution required, capture date/version per row; see NOTICE.md.","",
 "## Active models"] + [row(m) for m in models] + [""]
(ROOT/"llms.txt").write_text(llms)
(ROOT/"llms-full.txt").write_text("\n".join(full))
print(f"llms.txt + llms-full.txt: {len(models)} active, team {len(team)}, personal {len(personal)}")
