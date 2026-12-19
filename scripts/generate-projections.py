#!/usr/bin/env python3
"""Generate slim projections of data/models.json.

Outputs (deterministic, no network):
  data/models-slim.json  flat per-model records for dashboards/apps
  data/models.csv        same records, one row per model

The canonical catalogue stays data/models.json; these are derived views.
Regenerate after every catalogue change:

    python3 scripts/generate-projections.py           # rewrite outputs
    python3 scripts/generate-projections.py --check   # exit 1 if stale

Artificial Analysis fields (aa_*) are © Artificial Analysis
(https://artificialanalysis.ai/); attribution travels with the data in
`aa_attribution` / the slim file's `attribution` block. See NOTICE.md.
Legacy scores without an index version are kept but labelled
`unlabelled in source`; do not compare them across index versions.
"""
from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "models.json"
SLIM = ROOT / "data" / "models-slim.json"
CSV_OUT = ROOT / "data" / "models.csv"

AA_ATTRIBUTION = "Data: Artificial Analysis (https://artificialanalysis.ai/)"

FIELDS = [
    "id", "kind", "vendor", "status", "tiers", "released", "retires",
    "context", "max_output", "input_modalities", "output_modalities",
    "reasoning", "tool_call", "structured_output",
    "aa_intelligence", "aa_captured_at", "aa_index_version", "aa_url",
    "aa_attribution", "last_verified",
]


def _scalar(value):
    """Flatten capability values that may be dicts ({state, reason})."""
    if isinstance(value, dict):
        return value.get("state")
    return value


def project(model: dict) -> dict:
    limit = model.get("limit") or {}
    caps = model.get("capabilities") or {}
    modalities = model.get("modalities") or {}
    evidence = model.get("aa_evidence") or {}
    has_aa = model.get("aa_intelligence") is not None
    return {
        "id": model["id"],
        "kind": model.get("kind"),
        "vendor": model.get("vendor"),
        "status": model.get("status"),
        "tiers": model.get("tiers") or [],
        "released": model.get("released"),
        "retires": model.get("retires"),
        "context": limit.get("context"),
        "max_output": limit.get("output"),
        "input_modalities": modalities.get("input") or [],
        "output_modalities": modalities.get("output") or [],
        "reasoning": _scalar(caps.get("reasoning")),
        "tool_call": _scalar(caps.get("tool_call")),
        "structured_output": _scalar(caps.get("structured_output")),
        "aa_intelligence": (
            round(model["aa_intelligence"], 1) if has_aa else None
        ),
        "aa_captured_at": (
            str(evidence["captured_at"])[:10]
            if has_aa and evidence.get("captured_at") else None
        ),
        "aa_index_version": (
            (evidence.get("index_version_guess") or "unlabelled in source")
            if has_aa else None
        ),
        "aa_url": model.get("aa_url") if has_aa else None,
        "aa_attribution": AA_ATTRIBUTION if has_aa else None,
        "last_verified": model.get("last_verified"),
    }


def build(catalogue: dict) -> tuple[str, str]:
    rows = [project(m) for m in catalogue["models"]]
    slim = {
        "updated": catalogue.get("updated"),
        "source": "data/models.json",
        "generated_by": "scripts/generate-projections.py",
        "note": (
            "Slim projection of the canonical catalogue; trust "
            "data/models.json where they disagree. AA scores without an "
            "index version are legacy/unlabelled and are not directly "
            "comparable across index versions."
        ),
        "attribution": {
            "artificial_analysis": AA_ATTRIBUTION,
            "notice": "NOTICE.md",
        },
        "models": rows,
    }
    slim_text = json.dumps(slim, indent=2, ensure_ascii=False) + "\n"

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({
            key: (";".join(row[key]) if isinstance(row[key], list)
                  else "" if row[key] is None
                  else str(row[key]).lower() if isinstance(row[key], bool)
                  else row[key])
            for key in FIELDS
        })
    return slim_text, buf.getvalue()


def main() -> int:
    catalogue = json.loads(SOURCE.read_text())
    slim_text, csv_text = build(catalogue)
    if "--check" in sys.argv:
        stale = [p.name for p, text in ((SLIM, slim_text), (CSV_OUT, csv_text))
                 if not p.exists() or p.read_text() != text]
        if stale:
            print(f"stale projections: {', '.join(stale)}; "
                  "run scripts/generate-projections.py", file=sys.stderr)
            return 1
        print("projections up to date")
        return 0
    SLIM.write_text(slim_text)
    CSV_OUT.write_text(csv_text)
    print(f"models-slim.json + models.csv: {len(catalogue['models'])} models")
    return 0


if __name__ == "__main__":
    sys.exit(main())
