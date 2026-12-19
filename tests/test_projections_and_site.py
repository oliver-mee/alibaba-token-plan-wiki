import csv
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProjectionsTest(unittest.TestCase):
    def test_projections_are_fresh(self):
        result = subprocess.run(
            [sys.executable, "scripts/generate-projections.py", "--check"],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_slim_and_csv_match_catalogue(self):
        catalogue = json.loads((ROOT / "data/models.json").read_text())
        slim = json.loads((ROOT / "data/models-slim.json").read_text())
        rows = list(csv.DictReader(
            io.StringIO((ROOT / "data/models.csv").read_text())))
        ids = [m["id"] for m in catalogue["models"]]
        self.assertEqual([m["id"] for m in slim["models"]], ids)
        self.assertEqual([r["id"] for r in rows], ids)
        self.assertEqual(slim["updated"], catalogue["updated"])
        self.assertIn("Artificial Analysis",
                      slim["attribution"]["artificial_analysis"])
        for model in slim["models"]:
            if model["aa_intelligence"] is not None:
                self.assertIn("artificialanalysis.ai",
                              model["aa_attribution"])
                self.assertTrue(model["aa_index_version"])


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "index.html").read_text()

    def test_document_shell_and_labels(self):
        for marker in ('<!DOCTYPE html>', '<html lang="en">',
                       'name="viewport"', 'name="description"',
                       'class="skip"', '<main', 'for="mix"',
                       'for="price-search"', 'for="price-tier"',
                       'for="price-vendor"', 'for="price-sort"',
                       '<caption>', 'scope="col"', 'aria-live="polite"',
                       ':focus-visible', 'overflow-x:hidden',
                       '@media (max-width:640px)'):
            self.assertIn(marker, self.html)
        # script belongs inside the document, not after </html>
        self.assertLess(self.html.index("<script>"),
                        self.html.index("</body>"))

    def test_search_filter_drawer_hooks(self):
        for marker in ('id="price-tier"', 'id="price-scored"',
                       'id="frontier-only"', '<dialog id="drawer"',
                       "openDrawer", "buildRows", "<details>",
                       'fetchJSON("data/models.json")',
                       'fetchJSON("integrations/generated/'
                       'intelligence-vs-credits.json")',
                       "FALLBACK_POINTS", "markerPath"):
            self.assertIn(marker, self.html)

    def test_aa_attribution_with_logo(self):
        self.assertIn("assets/artificial-analysis/aa_horizontal_purple.svg",
                      self.html)
        self.assertIn(
            "assets/artificial-analysis/aa_horizontal_purple_white.svg",
            self.html)
        self.assertIn("https://artificialanalysis.ai/", self.html)
        for name in ("aa_horizontal_purple.svg",
                     "aa_horizontal_purple_white.svg"):
            self.assertTrue(
                (ROOT / "assets/artificial-analysis" / name).exists())

    def test_aa_v51_chart_scores(self):
        for marker in ("AA Intelligence Index v5.1",
                       "captured 19 December 2026",
                       '{model_id:"deepseek-v4.1-flash-1214", x:323.3, y:38, '
                       'pareto:true, effort:"max"',
                       '{model_id:"kimi-k3.1-pro", x:3019.1, y:43, '
                       'pareto:true, effort:"none"',
                       "117.6 points per 1,000 credits/task",
                       "no AA Intelligence Index v5.1 score",
                       'id="cache"', 'id="legacy"',
                       "Credits per task (log)", "AA cost per task",
                       "legacy, version not recorded",
                       "excluded from Pareto"):
            self.assertIn(marker, self.html)

    def test_promo_ghosts_and_seat_calculator(self):
        for marker in ('id="pricing"', 'id="promo-live"', "PROMO_RULES",
                       "promoFactor", "Promo ghost", "promoLiveNow",
                       "DeepSeek off-peak LIVE", 'id="seat"', 'id="seat-model"',
                       "AA-task equivalents", "Break-even",
                       '["Team Standard",20,25000]', '["Team Max",180,250000]',
                       '["Personal Pro",43,200000]'):
            self.assertIn(marker, self.html)

    def test_backend_terms_not_in_headline_chips(self):
        self.assertEqual(self.html.count("Not for backends"), 1)
        self.assertGreater(self.html.index("Not for backends"),
                           self.html.index('id="tbody"'))

    def test_no_undated_july_current_claims(self):
        self.assertNotIn("capture of 16 December 2026\n      (index v5.0.2",
                         self.html)
        self.assertNotIn("Four of these fourteen", self.html)


if __name__ == "__main__":
    unittest.main()
