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
                       'for="cat-search"', 'for="price-search"',
                       'for="price-vendor"', 'for="price-sort"',
                       '<caption>', 'scope="col"', 'aria-live="polite"',
                       ':focus-visible'):
            self.assertIn(marker, self.html)

    def test_search_filter_compare_hooks(self):
        for marker in ('id="cat-kind"', 'id="cat-tier"', 'id="price-scored"',
                       'id="compare"', "toggleCompare", "renderCat"):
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

    def test_no_undated_july_current_claims(self):
        self.assertNotIn("capture of 16 December 2026\n      (index v5.0.2",
                         self.html)
        self.assertNotIn("Four of these fourteen", self.html)


if __name__ == "__main__":
    unittest.main()
