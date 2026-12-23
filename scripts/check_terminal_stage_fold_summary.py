"""Read-only reconstruction of the report's secondary descriptive summaries."""
from __future__ import annotations

import argparse
import gzip
import json

from treatmentrx.estimation.terminal_ensemble import backend


def reconstruct(root):
    np = backend()
    analysis = json.loads((root/"analysis.json").read_text())
    rows = [json.loads(p.read_text()) for p in sorted((root/"development/records").glob("*.json"))]
    if any(r["status"] != "ok" for r in rows) or len(rows) != 4:
        raise ValueError("This report describes exactly four successful cohorts")
    controls, terminal_max, support = [], [], []
    for row in analysis["datasets"]:
        for design in row["designs"].values():
            for name in ("shuffled", "persistent"):
                controls.append(design["exact_terminal_control"][name])
                terminal_max.append(int(np.argmax(design[name]["diagonal_variances"]) == 4))
    for path in sorted((root/"development/audits").glob("*.json.gz")):
        with gzip.open(path, "rt") as handle:
            audit = json.load(handle)
        for design in audit["designs"].values():
            for repeat in (0, 1):
                total = np.zeros(3, dtype=int)
                for fold, trace in zip(design["fit"]["folds"], design["traces"]):
                    if fold["repeat"] == repeat:
                        total += (np.asarray(trace["weights"])[-1] > 0).sum(axis=0)
                support.extend(total.tolist())
    return dict(
        primary_mean_gain={k: float(np.mean([r["metrics"][k]["selection"]["spline"]["consensus"]["gain"]["mean"]
                                             for r in rows])) for k in ("3", "5")},
        terminal_largest_diagonal_count=sum(terminal_max), contrast_designs=len(terminal_max),
        exact_terminal_control=dict(
            original_rmse=float(np.sqrt(np.mean([v["original_error"]**2 for v in controls]))),
            controlled_rmse=float(np.sqrt(np.mean([v["controlled_error"]**2 for v in controls]))),
            lower_absolute_error=sum(abs(v["controlled_error"]) < abs(v["original_error"]) for v in controls),
            lower_empirical_se=sum(v["exact_terminal_control"]["mcse"] < v["original"]["mcse"] for v in controls),
            mean_original_empirical_se=float(np.mean([v["original"]["mcse"] for v in controls])),
            mean_controlled_empirical_se=float(np.mean([v["exact_terminal_control"]["mcse"] for v in controls]))),
        complete_path_counts_per_repeat=dict(min=min(support), max=max(support), denominator=1000),
        elapsed_seconds=[r["elapsed_seconds"] for r in rows],
        mean_terminal_q_rmse={k: float(np.mean([r["metrics"][k]["conditional"]["terminal_full_heldout_rmse"]
                                               for r in rows])) for k in ("3", "5")},
        max_reference_halfwidth=max(r["metrics"][k]["numerical"]["max_paired_half_width"]
                                    for r in rows for k in ("3", "5")))


def main():
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    root = parser.parse_args().root
    if reconstruct(root) != json.loads((root/"derived_summary.json").read_text()):
        raise ValueError("Derived report summary differs from saved numerical evidence")
    print("All secondary report summaries reconstruct exactly")


if __name__ == "__main__":
    main()
