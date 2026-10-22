"""Reconstruct the saved fictional screen independently; never alter records."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics

from treatmentrx.simulation.breast_pilot import exact_value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    repo = Path(__file__).resolve().parents[1]
    plan = json.loads((root/"run_plan.json").read_text())
    for name, digest in plan["source"].items():
        if hashlib.sha256((repo/name).read_bytes()).hexdigest() != digest:
            raise ValueError("Live source differs; use the archived source for analysis")
    records = [json.loads(p.read_text()) for p in sorted((root/"records").glob("*.json"))]
    keys = {(r["world"], r["replicate"]) for r in records}
    expected = {(w, r) for w in plan["config"]["worlds"] for r in range(plan["config"]["replicates"])}
    if keys != expected or len(keys) != len(records):
        raise ValueError("Missing, extra or duplicated scheduled datasets")
    reported = json.loads((root/"summary.json").read_text())
    def close(a, b):
        if not math.isclose(a, b, abs_tol=1e-12, rel_tol=1e-12):
            raise ValueError(f"Saved audit reconstruction differs: {a} vs {b}")
    for r in records:
        if r["status"] != "completed":
            continue
        for name, actions in r["policies"].items():
            close(r["values"][name], exact_value(r["world"], actions))
        close(r["frozen_gain"], r["values"]["weighted_vote"]-r["values"]["selected_single"])
        refit_gain = exact_value(r["world"], r["refit_policies"]["weighted_vote"])-exact_value(r["world"], r["refit_policies"]["selected_single"])
        close(r["refit_gain"], refit_gain)
        close(r["refit_shift"], refit_gain-r["frozen_gain"])
        for method, bank in r["raw_audit_terms"].items():
            for name, terms in bank.items():
                if len(terms) != plan["config"]["split"][2] or not all(math.isfinite(t) for t in terms):
                    raise ValueError("Invalid raw audit contributions")
                close(r["audit"][method]["policy_value_errors"][name], statistics.mean(terms)-r["values"][name])
            contrast = statistics.mean(a-b for a, b in zip(bank["weighted_vote"], bank["selected_single"]))
            close(r["audit"][method]["contrast"]["mean"], contrast)
            close(r["audit"][method]["contrast_error"], contrast-r["frozen_gain"])
    worlds = {}
    for world in plan["config"]["worlds"]:
        rows = [r for r in records if r["world"] == world and r["status"] == "completed"]
        if not rows:
            worlds[world] = {"completed": 0}
            continue
        close(reported["worlds"][world]["frozen_gain"]["mean"], statistics.mean(r["frozen_gain"] for r in rows))
        close(reported["worlds"][world]["refit_gain"]["mean"], statistics.mean(r["refit_gain"] for r in rows))
        worlds[world] = dict(
            different_frozen_policies=sum(r["policies"]["weighted_vote"] != r["policies"]["selected_single"] for r in rows),
            harmful_refit_contrasts=sum(r["refit_gain"] < -1e-12 for r in rows),
            minimum_training_cell_observed=min(c["observed"] for r in rows for c in r["support"]["train"]),
            policy_value_rmse={method: {name: math.sqrt(statistics.mean(r["audit"][method]["policy_value_errors"][name]**2 for r in rows))
                                        for name in rows[0]["values"]} for method in ("aipw", "ipw")})
    result = dict(raw_reconstruction=True, records=len(records), worlds=worlds,
                  note="Policy-value errors remain informative when identical policies have zero contrast error",
                  clinical_release=False)
    with (root/"derived_analysis.json").open("x") as handle:
        json.dump(result, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
