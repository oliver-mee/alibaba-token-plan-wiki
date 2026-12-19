"""Offline tests for integrations/ (AA refresh + CLI checks). No network,
no keys, no live CLI. Fixtures are synthetic and labelled as such."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_here = Path(__file__).resolve().parent
INT = _here if (_here / "aa_refresh.py").exists() else _here.parent / "integrations"
ROOT = INT.parent
sys.path.insert(0, str(INT))


def load(name):
    spec = importlib.util.spec_from_file_location(name, INT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


aa = load("aa_refresh")
cli = load("cli_checks")
common = load("common")


def fixture(name):
    return json.loads((INT / "fixtures" / name).read_text())


class AaTests(unittest.TestCase):
    def build(self):
        fx = fixture("aa_free_page.json")
        return aa.build(fx["intelligence_index_version"], fx["data"],
                        json.loads((INT / "aa_aliases.json").read_text()),
                        json.loads(Path(aa.default_models_json()).read_text()),
                        "fixture", "fixture")

    def test_23_models_all_resolved_attribution_everywhere(self):
        r = self.build()
        self.assertEqual(r["model_count"], 23)
        self.assertEqual(r["unresolved"], [])
        flash = next(x for x in r["models"] if x["model_id"] == "qwen3.8-flash")
        self.assertEqual(flash["aa_slug"], "qwen3-8-flash-next")
        self.assertIsNone(flash["intelligence_index"])
        self.assertIn("Artificial Analysis", r["attribution"])
        self.assertTrue(all("Artificial Analysis" in m["attribution"]
                            for m in r["models"]))
        self.assertEqual(r["version_label"], "AA Intelligence Index v5.1")

    def test_derived_metrics_and_coding_null_not_substituted(self):
        r = self.build()
        m = next(x for x in r["models"] if x["model_id"] == "qwen4-max")
        self.assertEqual(m["credits_per_1m_blended"], 1500.0)  # 3:1, RMB*100
        self.assertAlmostEqual(m["intelligence_per_1k_credits"],
                               m["intelligence_index"] / 1.5, places=3)
        self.assertIsNone(m["coding_per_1k_credits"])
        self.assertIn("no Coding Index", m["coding_index_note"])

    def test_pareto_and_chart_points(self):
        r = self.build()
        self.assertTrue(r["pareto_frontier"])
        self.assertTrue(all(p["pareto"] == (p["model_id"] in
                                            r["pareto_frontier"])
                            for p in r["chart"]["points"]))

    def test_duplicate_join_key_fails_loud(self):
        rows = [{"id": "1", "name": "X (Max)", "slug": "x",
                 "evaluations": {}},
                {"id": "2", "name": "X (Max)", "slug": "x",
                 "evaluations": {}}]
        with self.assertRaises(aa.Fail):
            aa.index_rows(rows)

    def test_missing_key_fails_clear_and_writes_nothing(self):
        env = {k: v for k, v in os.environ.items() if k != "AA_API_KEY"}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out.json"
            r = subprocess.run([sys.executable, str(INT / "aa_refresh.py"),
                                "--out", str(out)], capture_output=True,
                               text=True, env=env)
            self.assertEqual(r.returncode, 2)
            self.assertIn("AA_API_KEY absent", r.stderr)
            self.assertFalse(out.exists())

    def test_atomic_write(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.json"
            aa.atomic_write(p, {"a": 1})
            self.assertEqual(json.loads(p.read_text()), {"a": 1})
            self.assertFalse(list(Path(d).glob("*.tmp")))


class CliTests(unittest.TestCase):
    def test_tokenplan_parse_and_unpurchased(self):
        editions = cli.parse_tokenplan_list(fixture("tokenplan_list.json"))
        self.assertEqual(editions["team"],
                         ["glm-5.2", "kimi-k2.5", "qwen4-max"])
        with self.assertRaises(cli.Fail):
            cli.parse_tokenplan_list({"authenticated": False, "sections": []})

    def test_seat_pii_never_emitted(self):
        fx = fixture("qwencloud_status.json")
        summary = cli.summarise_seats(fx["seats"])
        blob = json.dumps(common.assert_no_pii(common.redact(summary)))
        self.assertNotIn("example.com", blob)
        self.assertNotIn("Fake Person", blob)
        self.assertEqual(summary["seat_count"], 2)

    def test_empty_seats_is_zero_not_schema_error(self):
        # Live 2026-12-19 shape for an account with no Team seats.
        s = cli.summarise_seats({"items": [], "filter": {"status": "all"},
                                 "pagination": {"totalCount": 0}})
        self.assertEqual(s["seat_count"], 0)
        self.assertEqual(s["pagination_total"], 0)

    def test_redact_account_and_subscription_ids(self):
        out = common.redact({"user": {"aliyunId": "1234567890"},
                             "subscriptionId": "sub-1",
                             "commodityCode": "c", "specCode": "s",
                             "scope": {"id": "ws-1", "region": "ap-southeast-1"},
                             "status": "active", "usedPct": 70.9})
        blob = json.dumps(out)
        for leaked in ("1234567890", "sub-1", "ws-1"):
            self.assertNotIn(leaked, blob)
        self.assertEqual(out["status"], "active")
        self.assertEqual(out["usedPct"], 70.9)

    def test_redact_keeps_token_counts(self):
        out = common.redact({"max_tokens": 16, "tokenPlan": {"x": 1},
                             "email": "a@b.co", "api_key": "FAKEKEYVALUE"})
        self.assertEqual(out["max_tokens"], 16)
        self.assertEqual(out["tokenPlan"], {"x": 1})
        self.assertEqual(out["email"], "[redacted]")

    def test_bl_detail_absent_not_no(self):
        fx = fixture("bailian_cn.json")
        d = cli.parse_bl_detail(fx["details"]["qwen3.7-max"])
        flags = d["qwen3.7-max"]["flags"]
        self.assertEqual(flags["function_calling"], "YES")
        self.assertEqual(flags["batch"], "ABSENT")

    def test_anthropic_bare_dry_run_default_and_parse(self):
        r = subprocess.run([sys.executable, str(INT / "cli_checks.py"),
                            "anthropic-bare", "qwen4-max"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("dry-run", r.stdout)
        fx = fixture("anthropic_bare.json")
        parsed = cli.parse_anthropic_bare(fx["http"], fx["body"])
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["content"], "OK")

    def test_pins(self):
        self.assertEqual(common.PINNED, {"bl": "2.25.0",
                                         "qwencloud": "1.10.0"})


if __name__ == "__main__":
    unittest.main()
