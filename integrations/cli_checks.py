#!/usr/bin/env python3
"""CLI integration checks. Pinned: bl 2.25.0, qwencloud 1.10.0 (omevps).

Subcommands (all read-only; --fixture for offline dry-run):
  tokenplan-models  anonymous qwencloud subscription tokenplan list
                    --edition all --include-models (the listTokenPlanModels
                    surface; no login) diffed vs gateway /models ids,
                    docs ids and data/models.json. Flags
                    listed-but-unpurchased when --purchased is given.
  qwencloud-status  auth status + subscription tokenplan status/seats +
                    usage summary, seat PII redacted to counts only.
  bailian-cn        bl auth status + bl usage token-plan (domestic by
                    default; --console-site international
                    --console-region ap-southeast-1 for the Global
                    profile) + bl model list detail per model:
                    features/prices replacing the camofox console-flag
                    audit. Absent feature = ABSENT, never NO.
  modelstudio-openapi  read-only RAM prep: prints required policies +
                    ACS3 signing skeleton. No credentials read or sent.
  anthropic-bare    Anthropic Messages bare probe for parity battery.
                    Dry-run by default; live needs --live --confirm-spend
                    and TOKEN_PLAN_API_KEY in env. One model, max_tokens 16.

Exit: 0 clean, 1 drift/flags, 2 cannot run (schema/auth/version).
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (PINNED, TELEMETRY_NOTE, Fail, emit, load_fixture,  # noqa: E402
                    main_guard, redact, require_keys, run_cli)

HERE = Path(__file__).resolve().parent


def default_models_json():
    # wiki: integrations/../data/models.json
    # omevps canonical: tools/integrations/../../reference/models.json
    for cand in (HERE.parent / "data" / "models.json",
                 HERE.parent.parent / "reference" / "models.json"):
        if cand.exists():
            return str(cand)
    return str(HERE.parent / "data" / "models.json")


def ids_from(path):
    if not path:
        return None
    d = json.loads(Path(path).read_text())
    if isinstance(d, list):
        return {x["id"] if isinstance(x, dict) else x for x in d}
    if "data" in d:  # OpenAI /models shape
        return {x["id"] for x in d["data"]}
    if "models" in d:
        return {x["id"] if isinstance(x, dict) else x for x in d["models"]}
    raise Fail(f"{path}: unrecognised id-list shape {sorted(d)[:10]}")


def parse_tokenplan_list(body):
    require_keys(body, ["authenticated", "sections"], "tokenplan list")
    editions = {}
    for s in body["sections"]:
        require_keys(s, ["edition", "plans"], "tokenplan section")
        models = set()
        for p in s["plans"]:
            require_keys(p, ["supportedModels"], "tokenplan plan")
            for m in p["supportedModels"]:
                require_keys(m, ["modelId"], "supportedModel")
                models.add(m["modelId"])
        editions[s["edition"]] = sorted(models)
    if set(editions) != {"individual", "team"}:
        raise Fail(f"editions {sorted(editions)} != individual+team")
    return editions


def cmd_tokenplan_models(args):
    body = load_fixture(args.fixture) if args.fixture else run_cli(
        ["qwencloud", "subscription", "tokenplan", "list", "--edition",
         "all", "--include-models", "--format", "json"])
    editions = parse_tokenplan_list(body)
    catalogue = ids_from(args.models_json)
    gateway, docs = ids_from(args.gateway_models), ids_from(args.docs_models)
    purchased = set(args.purchased.split(",")) if args.purchased else None
    listed = set().union(*[set(v) for v in editions.values()])
    flags = {}
    if purchased is not None:
        unp = set()
        for ed, models in editions.items():
            if ed not in purchased:
                unp |= set(models)
        bought = set().union(*[set(editions[e]) for e in purchased]) \
            if purchased else set()
        flags["listed_but_unpurchased"] = sorted(unp - bought)
    else:
        flags["listed_but_unpurchased"] = \
            "unknown: pass --purchased individual,team (anonymous poll " \
            "cannot see subscriptions)"
    for name, ref in [("catalogue", catalogue), ("gateway_models", gateway),
                      ("docs", docs)]:
        if ref is not None:
            flags[f"listed_not_in_{name}"] = sorted(listed - ref)
            flags[f"in_{name}_not_listed"] = sorted(ref - listed)
    drift = any(isinstance(v, list) and v for v in flags.values())
    emit({"ok": not drift, "authenticated": body["authenticated"],
          "cli": f"qwencloud {PINNED['qwencloud']}",
          "telemetry": TELEMETRY_NOTE,
          "editions": {k: {"count": len(v), "models": v}
                       for k, v in editions.items()},
          "flags": flags})
    return 1 if drift else 0


def summarise_seats(body):
    """Counts only. Seat rows carry member PII; never emit them.

    Live shape 2026-12-19: {items: [], pagination: {totalCount: 0}, ...}
    for an account with no Team seats -- an empty list is a valid answer,
    not a schema error (the old `or` chain treated [] as missing).
    """
    if isinstance(body, list):
        rows = body
    else:
        rows = next((body[k] for k in ("seats", "items", "data")
                     if isinstance(body.get(k), list)), None)
    if rows is None:
        raise Fail(f"seats: no seat list in keys {sorted(body)[:15]}")
    by = {}
    for r in rows:
        key = (r.get("seatType") or r.get("specType") or "?",
               r.get("status") or "?", bool(r.get("assigned") or
                                            r.get("memberId")))
        by[str(key)] = by.get(str(key), 0) + 1
    out = {"seat_count": len(rows), "by_type_status_assigned": by}
    if isinstance(body, dict):
        page = body.get("pagination") or {}
        if "totalCount" in page:
            out["pagination_total"] = page["totalCount"]
    return out


def cmd_qwencloud_status(args):
    if args.fixture:
        fx = load_fixture(args.fixture)
        auth, status, seats, usage = (fx["auth"], fx["status"],
                                      fx["seats"], fx["usage"])
    else:
        auth = run_cli(["qwencloud", "auth", "status", "--format", "json"],
                       allow_nonzero_json=True)  # exit 2 = unauthenticated
        if not auth.get("authenticated"):
            raise Fail("qwencloud not authenticated. Oliver: run "
                       "`qwencloud auth login` on omevps (PKCE/device "
                       "flow) -- agent must not handle the login.")
        status = run_cli(["qwencloud", "subscription", "tokenplan",
                          "status", "--edition", "all", "--format", "json"])
        seats = run_cli(["qwencloud", "subscription", "tokenplan", "seats",
                         "--page-size", "100", "--format", "json"])
        usage = run_cli(["qwencloud", "usage", "summary", "--period",
                         "week", "--format", "json"])
    # Auth payload carries the account id; whitelist, never redact-and-hope.
    auth_out = {k: auth.get(k) for k in
                ("authenticated", "server_verified", "auth_mode")}
    tok = auth.get("token") or {}
    auth_out["token_expires_at"] = tok.get("expires_at")
    auth_out["token_scopes"] = tok.get("scopes")
    emit({"ok": True, "cli": f"qwencloud {PINNED['qwencloud']}",
          "telemetry": TELEMETRY_NOTE, "auth": auth_out,
          "status": redact(status), "seats": summarise_seats(seats),
          "usage": redact(usage),
          "privacy": "seat rows reduced to counts; PII keys/values redacted"})
    return 0


FLAG_FEATURES = {"function_calling": "function-calling",
                 "structured_output": "structured-outputs",
                 "web_search": "web-search", "context_cache": "cache",
                 "prefix_completion": "prefix-completion",
                 "batch": "batch", "finetune": "fine-tuning"}


def parse_bl_detail(body):
    require_keys(body, ["items"], "bl model list detail")
    out = {}
    for it in body["items"]:
        require_keys(it, ["model", "features"], "bl detail item")
        feats = set(it["features"])
        out[it["model"]] = {
            "flags": {k: ("YES" if v in feats else "ABSENT")
                      for k, v in FLAG_FEATURES.items()},
            "features": sorted(feats),
            "capabilities": it.get("capabilities"),
            "modalities": it.get("modalities"),
            "context_window": it.get("contextWindow"),
            "max_output_tokens": it.get("maxOutputTokens"),
            "max_input_tokens": it.get("maxInputTokens"),
            "prices": [{"type": p.get("type"), "price": p.get("price"),
                        "unit": p.get("priceUnit")}
                       for p in it.get("prices", [])],
            "price_note": "bl catalogue price as printed; currency/basis "
                          "not stated in payload, do not equate with "
                          "Token Plan Credits without verification"}
    return out


def cmd_bailian_cn(args):
    if args.fixture:
        fx = load_fixture(args.fixture)
        auth, usage, details = fx["auth"], fx["usage"], fx["details"]
    else:
        prof = ["--config", args.bl_profile] if args.bl_profile else []
        auth = run_cli(["bl", *prof, "auth", "status", "--output", "json"])
        # Plan usage for the profile's console site. Domestic needs a
        # domestic OAuth profile: the international profile is refused
        # with "Console target differs from the OAuth profile"
        # (verified 2026-12-19; no cn profile exists on omevps yet, so
        # CN quota is still unread -- the international profile reads
        # the Global Individual quota fine). A stale console session
        # exits 3 once and renews on the retry (also 2026-12-19).
        argv = ["bl", *prof, "usage", "token-plan", "--console-site",
                args.console_site, "--console-region", args.console_region,
                "--output", "json"]
        try:
            usage = run_cli(argv)
        except Fail as e:
            if "Console session" not in str(e):
                raise
            usage = run_cli(argv)
        details = {}
        for mid in args.models:
            details[mid] = run_cli(["bl", "model", "list", "--model", mid,  # public, no profile
                                    "--output", "json"])
    emit({"ok": True, "cli": f"bl {PINNED['bl']}",
          "telemetry": TELEMETRY_NOTE,
          "console_site": args.console_site,
          "console_region": args.console_region,
          "auth": {k: auth.get(k) for k in ("authenticated", "config")},
          "token_plan_usage": redact(usage),
          "model_details": {m: parse_bl_detail(d)
                            for m, d in details.items()},
          "replaces": "tools/audit-console-flags.py (camofox): features "
                      "come from the public bl catalogue, no browser; "
                      "ABSENT means not in features list, not NO"})
    return 0


def cmd_modelstudio_openapi(args):
    emit({"ok": True, "mode": "prep only, no credentials read or sent",
          "required_ram_policies": [
              "AliyunTokenPlanReadOnlyAccess",
              "AliyunBSSReadOnlyAccess (My Subscriptions visibility)",
              "AliyunModelStudioReadOnlyAccess / AliyunBailianReadOnlyAccess"
              " as needed for workspace reads"],
          "console_role": "Model Studio Account Management: assign "
                          "Administrator or Subscription plan role to the "
                          "RAM user (primary account does this)",
          "read_only_operations": [
              {"action": "GetSubscriptionStats", "method": "GET",
               "path": "/tokenplan/subscription/stats"},
              {"action": "GetSubscriptionSeatDetails", "method": "GET",
               "path": "/tokenplan/subscription/seat-detail"},
              {"action": "ListOrganizationMembers", "method": "GET",
               "path": "/tokenplan/organization/members",
               "privacy": "returns member email/name: counts only, "
                          "never persist raw"}],
          "endpoint": "https://modelstudio.cn-beijing.aliyuncs.com",
          "version": "2026-02-10",
          "signing": "ACS3-HMAC-SHA256; headers x-acs-action, "
                     "x-acs-version, x-acs-date, x-acs-content-sha256, "
                     "x-acs-signature-nonce, Authorization. Use the "
                     "alibabacloud_modelstudio20260210 SDK or bl OAuth "
                     "STS instead of hand-signing.",
          "preferred": "bl auth login --oauth (temporary STS, no permanent "
                       "AccessKey) over creating AK/SK",
          "skeleton": "client = Client(Config(access_key_id=env, "
                      "access_key_secret=env, security_token=env, "
                      "endpoint=...)); client.get_subscription_stats("
                      "GetSubscriptionStatsRequest())  # env only, "
                      "never argv/chat"})
    return 0


ANTHROPIC_BASES = {
    "global": "https://token-plan.maas.qwencloudapi.com/apps/anthropic",
    "cn": "https://token-plan.maas.qianwenaiapi.com/apps/anthropic"}


def anthropic_bare_payload(model):
    return {"model": model, "max_tokens": 16,
            "messages": [{"role": "user",
                          "content": "Reply with exactly one word: OK"}]}


def parse_anthropic_bare(code, resp):
    blocks = resp.get("content") or []
    text = "".join(b.get("text", "") for b in blocks
                   if isinstance(b, dict) and b.get("type") == "text")
    return {"http": code, "ok": code == 200 and bool(text.strip()),
            "served_model": resp.get("model"),
            "stop_reason": resp.get("stop_reason"),
            "content": text[:40], "usage": resp.get("usage"),
            "error": None if code == 200 else
            str(resp.get("error", resp))[:160]}


def cmd_anthropic_bare(args):
    payload = anthropic_bare_payload(args.model)
    url = f"{ANTHROPIC_BASES[args.region]}/v1/messages"
    if args.fixture:
        fx = load_fixture(args.fixture)
        emit({"ok": True, "mode": "fixture",
              "result": parse_anthropic_bare(fx["http"], fx["body"])})
        return 0
    if not (args.live and args.confirm_spend):
        emit({"ok": True, "mode": "dry-run (default)",
              "would_post": url, "payload": payload,
              "headers": ["x-api-key from env (value never printed)",
                          "anthropic-version: 2023-06-01"],
              "spend": "1 request, max_tokens 16, real plan credits",
              "to_run": "--live --confirm-spend with explicit approval "
                        "for this model/region"})
        return 0
    key = os.environ.get("TOKEN_PLAN_API_KEY")
    if not key:
        raise Fail("TOKEN_PLAN_API_KEY absent from env; not retrieving "
                   "any key. Dry-run is the default for a reason.")
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            code, resp = r.status, json.load(r)
    except urllib.error.HTTPError as e:
        code, resp = e.code, json.loads(e.read() or b"{}")
    result = parse_anthropic_bare(code, resp)
    emit({"ok": result["ok"], "mode": "live", "result": result})
    return 0 if result["ok"] else 1


def run():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("tokenplan-models")
    p.add_argument("--fixture")
    p.add_argument("--models-json", default=default_models_json())
    p.add_argument("--gateway-models", help="/models capture JSON")
    p.add_argument("--docs-models", help="docs id list JSON")
    p.add_argument("--purchased", help="e.g. individual or individual,team")
    p.set_defaults(fn=cmd_tokenplan_models)
    p = sub.add_parser("qwencloud-status")
    p.add_argument("--fixture")
    p.set_defaults(fn=cmd_qwencloud_status)
    p = sub.add_parser("bailian-cn")
    p.add_argument("--fixture")
    p.add_argument("--bl-profile", help="bl config profile holding the "
                                         "domestic OAuth login, e.g. cn")
    p.add_argument("--console-site", choices=["domestic", "international"],
                   default="domestic")
    p.add_argument("--console-region", default="cn-beijing",
                   help="cn-beijing (domestic) or ap-southeast-1 "
                        "(international)")
    p.add_argument("models", nargs="*", default=["qwen3.7-max"])
    p.set_defaults(fn=cmd_bailian_cn)
    p = sub.add_parser("modelstudio-openapi")
    p.set_defaults(fn=cmd_modelstudio_openapi)
    p = sub.add_parser("anthropic-bare")
    p.add_argument("model")
    p.add_argument("--region", choices=list(ANTHROPIC_BASES),
                   default="global")
    p.add_argument("--fixture")
    p.add_argument("--live", action="store_true")
    p.add_argument("--confirm-spend", action="store_true")
    p.set_defaults(fn=cmd_anthropic_bare)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main_guard(run))
