"""Shared guards for AA + CLI integration scripts. Stdlib only.

Privacy rule: never emit raw CLI/config/seat payloads. Everything leaving
these scripts passes redact() + assert_no_pii().
"""
import json
import os
import re
import subprocess
import sys

ATTRIBUTION = ("Data provided by Artificial Analysis "
               "(https://artificialanalysis.ai/). Attribution required for all use.")
PINNED = {"bl": "2.25.0", "qwencloud": "1.10.0"}

# Telemetry: neither bl 2.25.0 nor qwencloud 1.10.0 documents an opt-out flag
# in --help (checked on omevps 2026-12-19). Set every conventional switch,
# omit bl --biz-from (usage-analytics attribution), and say so in output.
TELEMETRY_ENV = {
    "DO_NOT_TRACK": "1",
    "ALIBABA_CLOUD_CLI_TELEMETRY_DISABLE": "1",
    "NO_UPDATE_NOTIFIER": "1",
    "CI": "1",
}
TELEMETRY_NOTE = ("telemetry: DO_NOT_TRACK/ALIBABA_CLOUD_CLI_TELEMETRY_DISABLE/"
                  "NO_UPDATE_NOTIFIER set, --biz-from omitted; no documented "
                  "opt-out flag in bl 2.25.0 / qwencloud 1.10.0 --help, so "
                  "this is best-effort, not verified off")

PII_KEYS = re.compile(
    r"(email|phone|mobile|account_?id|account_?name|member_?id|user_?id|"
    r"^uid$|^id$|aliyun_?id|subscription_?id|commodity_?code|spec_?code|"
    r"org_?id|workspace_?id|workspace_?name|seat_?id|instance_?code|"
    r"session_?ref|display_?name|nick_?name|"
    r"access_?token|refresh_?token|security_?token|secret|access_?key|"
    r"api_?key|password|credential|owner|assignee|member_?name|real_?name)",
    re.I)
PII_VALUE = re.compile(
    r"([\w.+-]+@[\w-]+\.[\w.]+|sk-[A-Za-z0-9_-]{8,}|LTAI[A-Za-z0-9]{8,}|"
    r"\b1[3-9]\d{9}\b)")


class Fail(Exception):
    pass


def redact(obj):
    if isinstance(obj, dict):
        return {k: ("[redacted]" if PII_KEYS.search(str(k)) else redact(v))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        return PII_VALUE.sub("[redacted]", obj)
    return obj


def assert_no_pii(obj, where="output"):
    blob = json.dumps(obj, ensure_ascii=False, default=str)
    hit = PII_VALUE.search(blob)
    if hit:
        raise Fail(f"PII/secret pattern survived redaction in {where}: "
                   f"{hit.group(0)[:4]}... (value withheld)")
    return obj


def emit(obj):
    print(json.dumps(assert_no_pii(redact(obj)), indent=2, ensure_ascii=False))


def require_keys(obj, keys, where):
    if not isinstance(obj, dict):
        raise Fail(f"{where}: expected object, got {type(obj).__name__}")
    missing = [k for k in keys if k not in obj]
    if missing:
        raise Fail(f"{where}: schema drift, missing {missing}; "
                   f"present={sorted(obj)[:20]}")
    return obj


def cli_env():
    env = dict(os.environ)
    env.update(TELEMETRY_ENV)
    return env


def run_cli(argv, timeout=120, allow_nonzero_json=False):
    """Run a pinned CLI, parse stdout as JSON, fail loud otherwise."""
    tool = argv[0]
    ver = subprocess.run([tool, "--version"], capture_output=True, text=True,
                         env=cli_env(), timeout=30)
    got = (ver.stdout + ver.stderr).strip().split()[-1] if (ver.stdout or ver.stderr) else ""
    if PINNED.get(tool) and got != PINNED[tool]:
        raise Fail(f"{tool} version {got!r} != pinned {PINNED[tool]}; "
                   "re-verify command shapes before bumping the pin")
    r = subprocess.run(argv, capture_output=True, text=True,
                       env=cli_env(), timeout=timeout)
    if r.returncode != 0 and not allow_nonzero_json:
        raise Fail(f"{' '.join(argv[:4])} exit {r.returncode}: "
                   f"{redact((r.stderr or r.stdout).strip()[:300])}")
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        raise Fail(f"{' '.join(argv[:4])}: stdout is not JSON "
                   f"(first 200 chars withheld from logs: {len(r.stdout)} chars)")


def load_fixture(path):
    with open(path) as f:
        return json.load(f)


def main_guard(fn):
    try:
        return fn()
    except Fail as e:
        print(json.dumps({"ok": False, "cannot_run": True, "error": str(e)}),
              file=sys.stderr)
        return 2
