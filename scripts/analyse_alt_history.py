"""Re-derive the post hoc ALT finding from saved pipeline_validation rows.

Reads a `feedback.pipeline_validation` report (JSON, or gzipped JSON) and runs
`matched_continuation_study.alt_history_diagnostic` on its stage-1 and final
stage rows, with each pair's error taken against the integrated
complete-follow-up reference. It never refits anything.

The archived input for the 2026-10-08 finding is
`~/Documents/TreatmentRx-archives/coverage-diagnosis-baseline-rows-202810081.json.gz`
(SHA-256 0c3204adabc6e043157c6cc6c4de1ba90261118574b81f0c2bcbad9e03810682):
`pipeline_validation --replications 20 --base-seed 202810081`, the diagnosis
baseline. That analysis was post hoc; `docs/ALT_HISTORY_TEST_20261008.md` is the
pre-registered test it motivated.

    PYTHONPATH=src python3 scripts/analyse_alt_history.py <report.json[.gz]>
"""

from __future__ import annotations

import gzip
import json
import sys

from treatmentrx.feedback.matched_continuation_study import alt_history_diagnostic


def _rows(report: dict) -> list[dict]:
    """Pipeline rows in the shape the diagnostic reads."""
    rows = []
    for replicate in report["replicates"]:
        for row in replicate["rows"]:
            pairs = [
                {"arm": p["arm"], "comparator": p["comparator"],
                 "estimation_error": p["difference"] - p["references"]["complete_followup"]}
                for p in row["pairs"] if p.get("difference") is not None
            ]
            rows.append({"stage": row["stage_index"], "features": row["features"], "pairs": pairs})
    return rows


def main(path: str) -> None:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as handle:
        report = json.load(handle)
    rows = _rows(report)
    result = {str(stage): alt_history_diagnostic(rows, stage) for stage in (1, 2)}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
