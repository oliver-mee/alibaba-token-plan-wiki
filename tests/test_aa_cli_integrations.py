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


def aliases():
    return json.loads((INT / "aa_aliases.json").read_text())


def fixture_rows_with_variants():
    """Fixture holds canonical rows only; synthesise each declared
    variant row from its canonical (same synthetic score, effort in the
    name) so multi-effort build paths run offline."""
    fx = fixture("aa_free_page.json")
    rows = {r["slug"]: r for r in fx["data"]}
    for a in aliases()["models"]:
        canon = rows[a["aa_slug"]]
        for v in a["variants"]:
            if v["aa_slug"] not in rows:
                row = json.loads(json.dumps(canon))
                row["id"] = f"fixture-{v['aa_slug']}"
                row["slug"] = v["aa_slug"]
                row["name"] = (canon["name"] if v["aa_effort"] == "none"
                               else f"{canon['name']} "
                                    f"({v['aa_effort'].title()})")
                rows[v["aa_slug"]] = row
    return fx["intelligence_index_version"], list(rows.values())


class AaTests(unittest.TestCase):
    def build(self, rows=None):
        version, fixture_rows = fixture_rows_with_variants()
        return aa.build(version, fixture_rows if rows is None else rows,
                        aliases(),
                        json.loads(Path(aa.default_models_json()).read_text()),
                        "fixture", "fixture")

    def test_23_models_all_variants_resolved_attribution_everywhere(self):
        r = self.build()
        self.assertEqual(r["model_count"], 23)
        self.assertEqual(r["variant_count"], 41)
        self.assertEqual(len(r["models"]), 41)
        self.assertEqual(r["unresolved"], [])
        self.assertEqual(r["variant_audit"]["undeclared_candidates"], [])
        flash = next(x for x in r["models"] if x["model_id"] == "qwen3.8-flash")
        self.assertEqual(flash["aa_slug"], "qwen3-8-flash-next")
        self.assertIsNone(flash["intelligence_index"])
        self.assertIn("no legacy", flash["intelligence_index_note"])
        self.assertIn("Artificial Analysis", r["attribution"])
        self.assertTrue(all("Artificial Analysis" in m["attribution"]
                            for m in r["models"]))
        self.assertEqual(r["version_label"], "AA Intelligence Index v5.1")

    def test_every_variant_is_a_point_or_null_with_reason(self):
        r = self.build()
        points = {(p["model_id"], p["aa_slug"]) for p in r["chart"]["points"]}
        for m in r["models"]:
            if m["intelligence_index"] is None:
                self.assertNotIn((m["model_id"], m["aa_slug"]), points)
                self.assertTrue(m["intelligence_index_note"])
                self.assertFalse(m["pareto"])
            else:
                self.assertIn((m["model_id"], m["aa_slug"]), points)
        # Multi-effort models really do contribute multiple points.
        glm = [p for p in r["chart"]["points"] if p["model_id"] == "glm-5.4"]
        self.assertEqual({p["effort"] for p in glm},
                         {"max", "high", "low"})
        self.assertTrue(all(p["x"] == glm[0]["x"] for p in glm),
                        "variants share the model credit rate")
        self.assertIn("effort changes output", r["workload"]["effort_note"])

    def test_null_intelligence_keeps_capability_evidence_unsubstituted(self):
        version, rows = fixture_rows_with_variants()
        row = next(x for x in rows if x["slug"] == "glm-5-4-low")
        row["evaluations"]["artificial_analysis_intelligence_index"] = None
        row["evaluations"]["artificial_analysis_engineering_index"] = 34
        r = self.build(rows)
        m = next(x for x in r["models"] if x["aa_slug"] == "glm-5-4-low")
        self.assertIsNone(m["intelligence_index"])
        self.assertEqual(m["capability_indices"], {"engineering": 34})
        self.assertNotIn("glm-5-4-low",
                         {p["aa_slug"] for p in r["chart"]["points"]})

    def test_effort_of_ignores_build_date_parenthetical(self):
        self.assertEqual(aa.effort_of("Qwen3.8 Max (0902)"), "none")
        self.assertEqual(aa.effort_of("GLM-5.4 (Max)"), "max")
        self.assertEqual(aa.effort_of("Kimi K2.6 (Non-reasoning)"),
                         "non-reasoning")
        self.assertEqual(aa.effort_of("Qwen4 Max"), "none")

    def test_undeclared_variant_candidate_is_audited_not_included(self):
        version, rows = fixture_rows_with_variants()
        rows.append({"id": "fixture-new", "name": "glm-5-4 (Medium)",
                     "slug": "glm-5-4-medium",
                     "evaluations":
                         {"artificial_analysis_intelligence_index": 99}})
        # Excluded older build must not be flagged.
        rows.append({"id": "fixture-old", "name": "qwen3-8-max",
                     "slug": "qwen3-8-max-0803",
                     "evaluations":
                         {"artificial_analysis_intelligence_index": None}})
        r = self.build(rows)
        cands = r["variant_audit"]["undeclared_candidates"]
        self.assertEqual([(c["model_id"], c["aa_slug"]) for c in cands],
                         [("glm-5.4", "glm-5-4-medium")])
        self.assertNotIn("glm-5-4-medium",
                         {m["aa_slug"] for m in r["models"]})

    def test_derived_metrics_and_coding_null_not_substituted(self):
        r = self.build()
        m = next(x for x in r["models"] if x["model_id"] == "qwen4-max")
        self.assertEqual(m["credits_per_1m_blended"], 126.53)  # 99/1, 95% cache-hit
        self.assertAlmostEqual(m["intelligence_per_1k_credits"],
                               m["intelligence_index"] / 0.12653, places=3)
        self.assertIsNone(m["coding_per_1k_credits"])
        self.assertIn("no Coding Index", m["coding_index_note"])

    def test_workload_and_legacy_points(self):
        r = self.build()
        self.assertEqual(r["workload"]["input_share"], 0.99)
        self.assertEqual(r["workload"]["cache_hit_share_of_input"], 0.95)
        self.assertIn("percentages only", r["workload"]["basis"])
        # Fixture scores every variant, so no legacy layer is needed.
        self.assertEqual(r["chart"]["legacy_points"], [])

    def test_pareto_and_chart_points(self):
        r = self.build()
        self.assertTrue(r["pareto_frontier"])
        by_key = {(m["model_id"], m["aa_slug"]): m for m in r["models"]}
        for p in r["chart"]["points"]:
            self.assertEqual(p["pareto"],
                             by_key[(p["model_id"], p["aa_slug"])]["pareto"])
            if p["pareto"]:
                self.assertIn(p["model_id"], r["pareto_frontier"])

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
