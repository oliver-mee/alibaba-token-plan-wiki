#!/usr/bin/env python3
"""Single-capture Artificial Analysis refresh for the 23 Token Plan chat models.

Official API only, no scraping: GET https://artificialanalysis.ai/api/v2/
language/models/free (any valid key; Pro endpoint /language/models with
--tier pro). Key comes ONLY from env AA_API_KEY, never argv/chat/files.
MCP alternative for agents: https://mcp.artificialanalysis.ai/mcp (OAuth
sign-in, or x-api-key for deployed agents) -- this script is the
reproducible batch path; MCP is interactive and not used for captures.

One capture = all pages fetched in one run, one intelligence_index_version,
score+evidence written atomically (tmp + os.replace) so a chart never mixes
index versions or half a refresh. Derived metrics use a stated workload:
credits per 1M blended tokens at 3:1 input:output, 1 credit = 0.01 RMB,
RMB/1M from data/models.json cost.input/output (published card rates, not
measured plan coefficients -- labelled as such in output).

AA no longer publishes a Coding Index (docs: coding/agentic indices are
always null). coding_per_1k_credits therefore emits null + reason when the
field is null; it never substitutes another benchmark silently.

Usage:
  AA_API_KEY=... ./aa_refresh.py --out generated/intelligence-vs-credits.json
  ./aa_refresh.py --fixture fixtures/aa_free_page.json --dry-run
Exit: 0 ok, 2 cannot run (incl. AA_API_KEY absent), 1 unresolved models.
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ATTRIBUTION, Fail, emit, main_guard, require_keys  # noqa: E402

HERE = Path(__file__).resolve().parent


def default_models_json():
    # wiki: integrations/../data/models.json
    # omevps canonical: tools/integrations/../../reference/models.json
    for cand in (HERE.parent / "data" / "models.json",
                 HERE.parent.parent / "reference" / "models.json"):
        if cand.exists():
            return str(cand)
    return str(HERE.parent / "data" / "models.json")
BASE = "https://artificialanalysis.ai/api/v2/language/models"
EFFORT_RE = re.compile(r"\(([^)]+)\)\s*$")
WORKLOAD = {"input_share": 0.75, "output_share": 0.25,
            "basis": "credits per 1M blended tokens, 3:1 input:output, "
                     "1 credit = 0.01 RMB, RMB/1M card rates from models.json"}


def effort_of(name):
    m = EFFORT_RE.search(name or "")
    return m.group(1).strip().lower() if m else "unspecified"


def fetch_all(key, tier="free"):
    url = BASE + ("/free" if tier == "free" else "")
    rows, version, page = [], None, 1
    while True:
        req = urllib.request.Request(f"{url}?page={page}",
                                     headers={"x-api-key": key})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
        require_keys(body, ["tier", "intelligence_index_version",
                            "pagination", "data"], f"AA page {page}")
        if version is None:
            version = body["intelligence_index_version"]
        elif body["intelligence_index_version"] != version:
            raise Fail("index version changed mid-capture; aborting, "
                       "nothing written")
        rows += body["data"]
        if not body["pagination"].get("has_more"):
            return version, rows
        page += 1
        if page > 50:
            raise Fail("pagination runaway (>50 pages)")


def index_rows(rows):
    """Join key = slug + effort-from-name. Duplicate key = fail loud."""
    idx = {}
    for r in rows:
        require_keys(r, ["id", "name", "slug", "evaluations"], "AA row")
        key = (r["slug"], effort_of(r["name"]))
        if key in idx:
            raise Fail(f"duplicate AA join key {key}; alias table needs "
                       "a disambiguator before refresh can proceed")
        idx[key] = r
    return idx


def blended_credits(cost):
    if not cost or cost.get("input") is None or cost.get("output") is None:
        return None
    rmb = WORKLOAD["input_share"] * cost["input"] + \
        WORKLOAD["output_share"] * cost["output"]
    return round(rmb * 100, 2)  # 1 credit = 0.01 RMB


def build(version, rows, aliases, catalogue, captured_at, origin):
    idx = index_rows(rows)
    costs = {m["id"]: m.get("cost") for m in catalogue["models"]
             if m.get("kind") == "chat"}
    alias_ids = {a["model_id"] for a in aliases["models"]}
    if len(alias_ids) != 23:
        raise Fail(f"alias table has {len(alias_ids)} models, expected 23")
    missing = alias_ids - set(costs)
    if missing:
        raise Fail(f"alias models absent from catalogue: {sorted(missing)}")
    extra_chat = sorted(set(costs) - alias_ids)  # retired/router on omevps
    out, unresolved = [], []
    for a in aliases["models"]:
        mid, slug, effort = a["model_id"], a["aa_slug"], a["aa_effort"]
        row = idx.get((slug, effort)) if slug else None
        if row is None and slug and effort == "unspecified":
            # accept a single named-effort row, but record the real effort
            cands = [r for (s, _), r in idx.items() if s == slug]
            if len(cands) == 1:
                row = cands[0]
            elif len(cands) > 1:
                raise Fail(f"{mid}: slug {slug} has {len(cands)} effort "
                           "rows; pin aa_effort in aa_aliases.json")
        credits = blended_credits(costs.get(mid))
        if row is None:
            unresolved.append(mid)
            out.append({"model_id": mid, "aa_slug": slug, "aa_effort": effort,
                        "status": "unresolved",
                        "reason": a["resolution"],
                        "credits_per_1m_blended": credits,
                        "attribution": ATTRIBUTION})
            continue
        ev = row["evaluations"]
        require_keys(ev, ["artificial_analysis_intelligence_index"],
                     f"AA evaluations {slug}")
        intel = ev["artificial_analysis_intelligence_index"]
        coding = ev.get("artificial_analysis_coding_index")
        per = (lambda v: round(v / credits * 1000, 4)
               if v is not None and credits else None)
        out.append({
            "model_id": mid, "status": "resolved",
            "aa_slug": slug, "aa_effort": effort_of(row["name"]),
            "aa_id": row["id"], "aa_name": row["name"],
            "aa_url": f"https://artificialanalysis.ai/models/{slug}",
            "intelligence_index": intel,
            "intelligence_index_version": version,
            "coding_index": coding,
            "coding_index_note": None if coding is not None else
                "AA publishes no Coding Index (field null upstream); "
                "not substituted",
            "credits_per_1m_blended": credits,
            "intelligence_per_1k_credits": per(intel),
            "coding_per_1k_credits": per(coding),
            "shared_slug": a["shared_slug"],
            "evidence": {"captured_at": captured_at, "origin": origin,
                         "source": BASE + "/free",
                         "index_version": version,
                         "scope": "AA configuration as named; not proof of "
                                  "gateway reasoning parity, not a measured "
                                  "Token Plan charge"},
            "attribution": ATTRIBUTION})
    scored = [r for r in out if r["status"] == "resolved"
              and r["intelligence_index"] is not None
              and r["credits_per_1m_blended"]]
    pareto = [r["model_id"] for r in scored if not any(
        o is not r and o["credits_per_1m_blended"] <= r["credits_per_1m_blended"]
        and o["intelligence_index"] >= r["intelligence_index"]
        and (o["credits_per_1m_blended"] < r["credits_per_1m_blended"]
             or o["intelligence_index"] > r["intelligence_index"])
        for o in scored)]
    return {"attribution": ATTRIBUTION, "data_origin": origin,
            "captured_at": captured_at,
            "intelligence_index_version": version,
            "version_label": f"AA Intelligence Index v{version}",
            "workload": WORKLOAD, "model_count": len(out),
            "unresolved": unresolved, "catalogue_extra_chat": extra_chat,
            "pareto_frontier": sorted(pareto),
            "chart": {"x": "credits_per_1m_blended (log)",
                      "y": "intelligence_index",
                      "points": [{"model_id": r["model_id"],
                                  "x": r["credits_per_1m_blended"],
                                  "y": r["intelligence_index"],
                                  "pareto": r["model_id"] in pareto}
                                 for r in scored]},
            "models": out}


def atomic_write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def run():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(HERE / "generated" /
                                         "intelligence-vs-credits.json"))
    ap.add_argument("--fixture", help="offline AA page JSON (dry-run)")
    ap.add_argument("--dry-run", action="store_true",
                    help="print, write nothing")
    ap.add_argument("--tier", choices=["free", "pro"], default="free")
    ap.add_argument("--models-json", default=default_models_json())
    args = ap.parse_args()
    aliases = json.loads((HERE / "aa_aliases.json").read_text())
    catalogue = json.loads(Path(args.models_json).read_text())
    if args.fixture:
        body = json.loads(Path(args.fixture).read_text())
        require_keys(body, ["intelligence_index_version", "data"], "fixture")
        version, rows, origin = (body["intelligence_index_version"],
                                 body["data"], "fixture (not live AA data)")
        captured = body.get("captured_at", "fixture")
    else:
        key = os.environ.get("AA_API_KEY")
        if not key:
            raise Fail("AA_API_KEY absent. Set it in the environment from "
                       "1Password (never paste in chat/argv); or use "
                       "--fixture for a dry run. Nothing fetched/written.")
        version, rows = fetch_all(key, args.tier)
        origin = "live AA API"
        captured = datetime.now(timezone.utc).isoformat()
    result = build(version, rows, aliases, catalogue, captured, origin)
    if args.dry_run:
        emit(result)
    else:
        atomic_write(args.out, result)
        emit({"ok": True, "wrote": args.out,
              "version_label": result["version_label"],
              "unresolved": result["unresolved"],
              "pareto_frontier": result["pareto_frontier"],
              "attribution": ATTRIBUTION})
    return 1 if result["unresolved"] else 0


if __name__ == "__main__":
    sys.exit(main_guard(run))
