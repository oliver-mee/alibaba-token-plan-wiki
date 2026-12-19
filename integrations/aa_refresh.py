#!/usr/bin/env python3
"""Single-capture Artificial Analysis refresh for the 23 Token Plan chat models.

Every AA effort variant of each model is captured as its own row/point
(aa_aliases.json variants[]: -low/-medium/-high/-xhigh/-max/-reasoning/
-non-reasoning, audited by slug suffix and name-base grouping). Scored
variants become chart points; unscored variants stay in models[] with
intelligence_index null + reason. Different builds/distinct models are
not variants (excluded_aa_rows in the alias table). Each capture is
audited for undeclared variant candidates, reported in variant_audit
rather than silently included or dropped. All variants of a model share
AA cost per task (artificial_analysis_intelligence_index_cost.
cost_per_task, USD, actual eval token usage incl. reasoning/cache):
effort variants differ in x as well as y, AA method. Converted to
Token Plan credits by blended-rate ratio (TP credits/1M at 99/1, 95%
cache over AA USD/1M at same blend); blend only scales price level.

Official API only, no scraping: GET https://artificialanalysis.ai/api/v2/
language/models/free (any valid key; Pro endpoint /language/models with
--tier pro). Key comes ONLY from env AA_API_KEY, never argv/chat/files.
MCP alternative for agents: https://mcp.artificialanalysis.ai/mcp (OAuth
sign-in, or x-api-key for deployed agents). An MCP capture (all pages of
aa_language_models_free, fields-projected) can be fed in with
--capture-file {intelligence_index_version, data[], captured_at,
data_origin}; it goes through the same build/audit path as a live fetch.

One capture = all pages fetched in one run, one intelligence_index_version,
score+evidence written atomically (tmp + os.replace) so a chart never mixes
index versions or half a refresh. Derived metrics use a stated workload:
credits per 1M blended tokens at 99:1 input:output with 95% of input
cache-hit (measured aggregate interactive-agent workload; percentages
only, no raw usage published), 1 credit = 0.01 RMB,
RMB/1M from data/models.json cost.input/output (published card rates, not
measured plan coefficients -- labelled as such in output).

AA no longer publishes a Coding Index (docs: coding/agentic indices are
always null). coding_per_1k_credits therefore emits null + reason when the
field is null; it never substitutes another benchmark silently. Free rows
carry no legacy/older-version intelligence field (FreeEvaluations schema,
checked 2026-12-19: intelligence + coding/agentic + six capability
indices; the index version is response-level, not per-row), so a null
intelligence_index is never backfilled from an older index or a
capability score; non-null capability indices are recorded separately.

Usage:
  AA_API_KEY=... ./aa_refresh.py --out generated/intelligence-vs-credits.json
  ./aa_refresh.py --fixture fixtures/aa_free_page.json --dry-run
  ./aa_refresh.py --capture-file /tmp/aa-capture.json
Exit: 0 ok, 2 cannot run (incl. AA_API_KEY absent), 1 unresolved variants.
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
# Parentheticals that are efforts. Anything else (e.g. the 0902 build date
# in "Qwen3.8 Max (0902)") is not an effort.
EFFORTS = {"none", "minimal", "low", "medium", "high", "xhigh", "max",
           "reasoning", "non-reasoning"}
EFFORT_RANK = {"non-reasoning": 0, "minimal": 1, "low": 2, "medium": 3,
               "high": 4, "xhigh": 5, "max": 6, "reasoning": 7, "none": 8}
CAPABILITY_FIELDS = ["finance_and_accounting", "strategy_and_ops", "legal",
                     "healthcare_and_medical", "engineering", "economics"]
WORKLOAD = {"input_share": 0.99, "output_share": 0.01,
            "cache_hit_share_of_input": 0.95,
            "basis": "credits per 1M blended tokens, 99% input / 1% "
                     "output, 95% of input cache-hit; measured aggregate "
                     "interactive-agent workload (all-history aggregate "
                     "99.5% input and 95.7% cache-hit, recent aggregate "
                     "99.6% input and 98.5% cache-hit; percentages only, "
                     "no raw usage published), 1 credit = 0.01 RMB, "
                     "RMB/1M card rates from models.json",
            "effort_note": "chart x is credits per AA task: AA "
                           "cost_per_task USD (actual eval usage incl. "
                           "reasoning) scaled by TP/AA blended rate "
                           "ratio at 99/1, 95% cache; effort variants "
                           "differ in x and y. Blend retained for "
                           "table rate column only."}


def effort_of(name):
    m = EFFORT_RE.search(name or "")
    if not m:
        return "none"
    effort = m.group(1).strip().lower()
    return effort if effort in EFFORTS else "none"


def name_base(name):
    """Name minus trailing parenthetical: effort variants of one build
    share a base (GLM-5.4 (Max)/(High)/(Low)); different builds usually
    differ in the base (DeepSeek V4 Pro 0813 vs 0424)."""
    return EFFORT_RE.sub("", name or "").strip().lower()


def variant_candidates(rows, canonical_slug):
    """Rows that look like effort variants of the canonical row: same
    name base, or slug = canonical + '-' + an effort token. Callers
    subtract declared variants and excluded_aa_rows; what remains is an
    undeclared candidate to audit, never auto-included."""
    idx = {r["slug"]: r for r in rows}
    canonical = idx.get(canonical_slug)
    if canonical is None:
        return []
    base = name_base(canonical["name"])
    out = []
    for r in rows:
        if r["slug"] == canonical_slug:
            continue
        suffix = r["slug"][len(canonical_slug) + 1:] \
            if r["slug"].startswith(canonical_slug + "-") else None
        if name_base(r["name"]) == base or suffix in EFFORTS:
            out.append(r)
    return out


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
    """Join key = slug alone. AA slugs are unique per effort variant:
    lower efforts get suffixed slugs (glm-5-4-low), the canonical slug
    carries the highest/default effort (GLM-5.4 (Max) = glm-5-4).
    Verified 2026-12-19: 812 free rows, 0 duplicate slugs. Effort is
    recorded from the row name for comparability, never joined on."""
    idx = {}
    for r in rows:
        require_keys(r, ["id", "name", "slug", "evaluations"], "AA row")
        if r["slug"] in idx:
            raise Fail(f"duplicate AA slug {r['slug']}; alias table needs "
                       "a disambiguator before refresh can proceed")
        idx[r["slug"]] = r
    return idx


def blended_credits(cost):
    if not cost or cost.get("input") is None or cost.get("output") is None:
        return None
    cache = cost.get("cache_hit")
    if cache is None:
        cache = (cost.get("per_1m_rmb") or {}).get("cache_hit")
    hit = WORKLOAD["cache_hit_share_of_input"] if cache is not None else 0
    effective_input = (1 - hit) * cost["input"] + hit * (cache or 0)
    rmb = WORKLOAD["input_share"] * effective_input + \
        WORKLOAD["output_share"] * cost["output"]
    return round(rmb * 100, 2)  # 1 credit = 0.01 RMB


def aa_blended_usd(pricing):
    if not pricing or pricing.get("price_1m_input_tokens") is None \
            or pricing.get("price_1m_output_tokens") is None:
        return None
    cache = pricing.get("price_1m_cache_hit_tokens")
    hit = WORKLOAD["cache_hit_share_of_input"] if cache is not None else 0
    eff_in = (1 - hit) * pricing["price_1m_input_tokens"] + hit * (cache or 0)
    return (WORKLOAD["input_share"] * eff_in
            + WORKLOAD["output_share"] * pricing["price_1m_output_tokens"])


def credits_per_task(row, tp_credits_per_1m):
    """AA cost/task USD -> TP credits/task via blended rate ratio."""
    cost = (row.get("artificial_analysis_intelligence_index_cost") or {})
    usd = (cost.get("cost_per_task") or {}).get("total_cost")
    aa_blend = aa_blended_usd(row.get("pricing"))
    if usd is None or not aa_blend or not tp_credits_per_1m:
        return None, usd
    return round(usd * tp_credits_per_1m / aa_blend, 1), usd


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
    out, unresolved, undeclared = [], [], []
    for a in aliases["models"]:
        mid = a["model_id"]
        variants = a.get("variants") or [
            {"aa_slug": a["aa_slug"], "aa_effort": a["aa_effort"]}]
        declared = {v["aa_slug"] for v in variants}
        excluded = {x["aa_slug"] for x in a.get("excluded_aa_rows", [])}
        for cand in variant_candidates(rows, a["aa_slug"]):
            if cand["slug"] not in declared | excluded:
                undeclared.append({"model_id": mid, "aa_slug": cand["slug"],
                                   "aa_name": cand["name"],
                                   "aa_effort": effort_of(cand["name"])})
        credits = blended_credits(costs.get(mid))
        for v in variants:
            slug = v["aa_slug"]
            row = idx.get(slug) if slug else None
            if row is None:
                unresolved.append({"model_id": mid, "aa_slug": slug,
                                   "aa_effort": v["aa_effort"]})
                out.append({"model_id": mid, "aa_slug": slug,
                            "aa_effort": v["aa_effort"],
                            "effort": v["aa_effort"],
                            "status": "unresolved",
                            "reason": a["resolution"],
                            "intelligence_index": None,
                            "intelligence_index_version": version,
                            "intelligence_index_note":
                                "declared AA variant slug absent from "
                                "this capture; no score emitted",
                            "credits_per_1m_blended": credits,
                            "pareto": False,
                            "attribution": ATTRIBUTION})
                continue
            ev = row["evaluations"]
            require_keys(ev, ["artificial_analysis_intelligence_index"],
                         f"AA evaluations {slug}")
            intel = ev["artificial_analysis_intelligence_index"]
            coding = ev.get("artificial_analysis_coding_index")
            # Capability indices are recorded as evidence only; they are
            # not the Intelligence Index and never substitute for it.
            capability = {f: ev[f"artificial_analysis_{f}_index"]
                          for f in CAPABILITY_FIELDS
                          if ev.get(f"artificial_analysis_{f}_index")
                          is not None}
            cr_task, aa_usd_task = credits_per_task(row, credits)
            per = (lambda val: round(val / cr_task * 1000, 4)
                   if val is not None and cr_task else None)
            effort = effort_of(row["name"])
            out.append({
                "model_id": mid, "status": "resolved",
                "aa_slug": slug, "aa_effort": effort, "effort": effort,
                "canonical": slug == a["aa_slug"],
                "aa_id": row["id"], "aa_name": row["name"],
                "aa_release_date": row.get("release_date"),
                "aa_url": f"https://artificialanalysis.ai/models/{slug}",
                "intelligence_index": intel,
                "intelligence_index_version": version,
                "intelligence_index_note": None if intel is not None else
                    f"no AA Intelligence Index v{version} score published "
                    "for this row (field null upstream in this capture); "
                    "free rows carry no legacy/older-version index field, "
                    "so nothing is substituted -- older-index scores "
                    "elsewhere are not comparable and are not mixed in",
                "capability_indices": capability,
                "coding_index": coding,
                "coding_index_note": None if coding is not None else
                    "AA publishes no Coding Index (field null upstream); "
                    "not substituted",
                "credits_per_1m_blended": credits,
                "aa_cost_per_task_usd": aa_usd_task,
                "credits_per_task": cr_task,
                "credits_per_task_method": (
                    "AA cost_per_task USD (actual Intelligence Index "
                    "eval token usage incl. reasoning/cache) x TP "
                    "blended credits/1M / AA blended USD/1M, both at "
                    "99/1 input/output, 95% cache-hit; AA method, "
                    "Token Plan price level" if cr_task else
                    "AA cost_per_task unavailable in capture"),
                "intelligence_per_1k_credits": per(intel),
                "coding_per_1k_credits": per(coding),
                "shared_slug": a["shared_slug"],
                "evidence": {"captured_at": captured_at, "origin": origin,
                             "source": BASE + "/free",
                             "index_version": version,
                             "scope": "AA configuration as named; not proof "
                                      "of gateway reasoning parity, not a "
                                      "measured Token Plan charge"},
                "attribution": ATTRIBUTION})
    out.sort(key=lambda r: (r["model_id"],
                            EFFORT_RANK.get(r["aa_effort"], 9),
                            r["aa_slug"] or ""))
    scored = [r for r in out if r["status"] == "resolved"
              and r["intelligence_index"] is not None
              and r.get("credits_per_task")]
    for r in scored:
        r["pareto"] = not any(
            o is not r
            and o["credits_per_task"] <= r["credits_per_task"]
            and o["intelligence_index"] >= r["intelligence_index"]
            and (o["credits_per_task"] < r["credits_per_task"]
                 or o["intelligence_index"] > r["intelligence_index"])
            for o in scored)
    for r in out:
        r.setdefault("pareto", False)
    pareto = sorted({r["model_id"] for r in scored if r["pareto"]})
    scored_ids = {r["model_id"] for r in scored}
    implied = sorted(
        r["credits_per_task"] / r["credits_per_1m_blended"]
        for r in scored if r["credits_per_1m_blended"])
    median_mtok = implied[len(implied) // 2] if implied else None
    legacy_points = []
    for m in catalogue["models"]:
        if (m.get("kind") != "chat" or m["id"] in scored_ids
                or m.get("aa_intelligence") is None):
            continue
        evidence = m.get("aa_evidence") or {}
        slug = (m.get("aa_url") or "").rstrip("/").rsplit("/", 1)[-1] or None
        legacy_points.append({
            "model_id": m["id"], "aa_slug": slug,
            "aa_name": evidence.get("name"), "effort": "unspecified",
            "aa_effort": "unspecified",
            "x": (round(blended_credits(costs.get(m["id"])) * median_mtok, 1)
                  if blended_credits(costs.get(m["id"])) and median_mtok
                  else None),
            "x_estimated": True,
            "x_method": "estimated: blended credits/1M x median "
                        "implied M tokens/task of scored v5.1 points; "
                        "no AA cost/task for legacy scores",
            "y": m["aa_intelligence"], "pareto": False, "legacy": True,
            "legacy_version": evidence.get("index_version_guess"),
            "legacy_captured_at": evidence.get("captured_at"),
            "legacy_label": ("legacy " + evidence["index_version_guess"]
                             if evidence.get("index_version_guess")
                             else "legacy, version not recorded")})
    return {"attribution": ATTRIBUTION, "data_origin": origin,
            "captured_at": captured_at,
            "intelligence_index_version": version,
            "version_label": f"AA Intelligence Index v{version}",
            "legacy_index_note":
                "AA free rows carry no legacy/older-version intelligence "
                "field (FreeEvaluations: intelligence, coding/agentic "
                "always-null, six capability indices; version is "
                "response-level intelligence_index_version, not per-row, "
                "schema checked 2026-12-19). Null intelligence_index "
                "values are therefore left null with a reason, never "
                "backfilled from an older index version.",
            "workload": WORKLOAD,
            "model_count": len(alias_ids), "variant_count": len(out),
            "scored_variant_count": len(scored),
            "unscored_variant_count": len(out) - len(scored),
            "unresolved": unresolved,
            "variant_audit": {
                "undeclared_candidates": undeclared,
                "note": "rows matching a canonical row by name base or "
                        "effort slug suffix that are neither declared "
                        "variants nor excluded_aa_rows; audit and declare "
                        "or exclude them in aa_aliases.json -- they are "
                        "not included in models[]/chart until declared"},
            "catalogue_extra_chat": extra_chat,
            "pareto_frontier": pareto,
            "chart": {"x": "credits_per_task (log)",
                      "y": "intelligence_index",
                      "points": [{"model_id": r["model_id"],
                                  "aa_slug": r["aa_slug"],
                                  "aa_name": r["aa_name"],
                                  "effort": r["aa_effort"],
                                  "aa_effort": r["aa_effort"],
                                  "x": r["credits_per_task"],
                                  "aa_cost_per_task_usd":
                                      r["aa_cost_per_task_usd"],
                                  "y": r["intelligence_index"],
                                  "pareto": r["pareto"]}
                                 for r in scored],
                      "legacy_points": legacy_points},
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
    ap.add_argument("--capture-file",
                    help="captured AA rows JSON {intelligence_index_version,"
                         " data[], captured_at, data_origin}, e.g. from "
                         "the AA MCP aa_language_models_free tool")
    ap.add_argument("--dry-run", action="store_true",
                    help="print, write nothing")
    ap.add_argument("--tier", choices=["free", "pro"], default="free")
    ap.add_argument("--models-json", default=default_models_json())
    args = ap.parse_args()
    aliases = json.loads((HERE / "aa_aliases.json").read_text())
    catalogue = json.loads(Path(args.models_json).read_text())
    if args.fixture or args.capture_file:
        body = json.loads(Path(args.fixture or args.capture_file)
                          .read_text())
        require_keys(body, ["intelligence_index_version", "data"], "fixture")
        version, rows = body["intelligence_index_version"], body["data"]
        origin = (body.get("data_origin", "live AA API via capture file")
                  if args.capture_file else "fixture (not live AA data)")
        captured = body.get("captured_at", "fixture")
    else:
        key = os.environ.get("AA_API_KEY")
        if not key:
            raise Fail("AA_API_KEY absent. Set it in the environment from "
                       "1Password (never paste in chat/argv); or use "
                       "--fixture/--capture-file offline. Nothing "
                       "fetched/written.")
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
              "model_count": result["model_count"],
              "variant_count": result["variant_count"],
              "chart_points": len(result["chart"]["points"]),
              "unresolved": result["unresolved"],
              "undeclared_candidates":
                  result["variant_audit"]["undeclared_candidates"],
              "pareto_frontier": result["pareto_frontier"],
              "attribution": ATTRIBUTION})
    return 1 if result["unresolved"] else 0


if __name__ == "__main__":
    sys.exit(main_guard(run))
