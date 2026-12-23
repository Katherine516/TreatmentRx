"""Post hoc cutoff analysis of the 20 archived E1 pilot fits only."""

import csv
import json
from pathlib import Path
import numpy as np
from selection_timing.evaluate import Experiment, read_fit
from selection_timing.snapshots import sha
from selection_timing.tree import Tree

ROOT = Path(__file__).resolve().parents[1]


def main():
    folder = ROOT / "artifacts/selection-timing-e1-pilot-v1"
    hashes = json.loads((folder / "fit_hashes.json").read_text())
    tree = Tree()
    rows = []
    for i in range(20):
        label = f"e1-s1-v1-pilot-{i:02d}"
        assert sha(folder / "fits" / (label + ".json")) == hashes[label]
        _, grid = read_fit(folder, label)
        exp = Experiment(tree, grid)
        exp.core()
        for policy in ("LG", "SG", "LR", "LA"):
            for ref in ("U", "S-full"):
                change = exp.classes[policy] - exp.classes[ref]
                for cutoff in (0.005, 0.01, 0.02):
                    share = tree.weights @ (change <= -cutoff)
                    rows.append([i, policy, ref, cutoff, share])
    old = ROOT / "breast_patient_agent/docs/e1_pilot/arms.csv"
    with old.open() as f:
        source = {r["policy"]: r for r in csv.DictReader(f)}
    for policy in ("LG", "SG", "LR", "LA"):
        for ref in ("U", "S-full"):
            for cutoff in (0.005, 0.01, 0.02):
                a = [r[-1] for r in rows if r[1:4] == [policy, ref, cutoff]]
                if cutoff == 0.01:
                    np.testing.assert_allclose(
                        np.mean(a),
                        float(source[policy]["vs_" + ref + "_loss"]),
                        atol=1e-12,
                    )
                print(policy, ref, cutoff, np.mean(a), max(a))
    with (ROOT / "paper/data/pilot_loss.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("pilot_index", "policy", "reference", "cutoff", "loss_share"))
        writer.writerows(rows)


if __name__ == "__main__":
    main()
