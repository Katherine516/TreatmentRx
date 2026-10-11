"""Deterministic recomputation of a secondary statistic the diagnostic study omitted.

`TRANSPORT_DIAGNOSTIC_PROTOCOL_20261010.md` promised to report the
known-offset (source treated as fixed) version of the primary arm test, but
the frozen worker stored only the source-uncertainty version. This refits the
same datasets from the same seeds with the frozen code and reports both p-values
for the three size worlds. It generates no new data and changes no primary
result. Run it with PYTHONPATH pointing at a worktree of the frozen commit.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor

from treatmentrx.estimation.retention_precision import PrecisionRetentionModel
from treatmentrx.estimation.stage_retention import TargetCalibratedRetentionModel, arm_transport_test
from treatmentrx.feedback import transport_diagnostic as td
from treatmentrx.simulation import retention_worlds

WORLDS = ("baseline", "auxiliary_followup", "auxiliary_response_slope")


def one(args):
    world, index = args
    config = td.protocol()
    seed = config["blocks"][world]+10*index
    window, floor = config["observation_window_id"], config["retention_probability_floor"]
    source = PrecisionRetentionModel(
        retention_worlds.cohort(config["source_size"], seed+config["source_seed_offset"], world, auxiliary=True),
        stage_terms="intercept", window_id=window, probability_floor=floor)
    target = retention_worlds.cohort(config["cohort_size"], seed+1, world)
    slope = TargetCalibratedRetentionModel(source, target, window, probability_floor=floor, terms="response",
                                           slope_penalty=config["slope_penalty"])
    test = arm_transport_test(slope, target)
    return {"world": world, "index": index, "p_value": test["p_value"],
            "known_offset_p_value": test["known_offset_p_value"],
            "inflation": test["known_offset_statistic"]/max(test["statistic"], 1e-12)}


def main():
    config = td.protocol()
    jobs = [(w, i) for w in WORLDS for i in range(config["datasets"])]
    with ProcessPoolExecutor(max_workers=int(sys.argv[1]) if len(sys.argv) > 1 else 8) as pool:
        rows = list(pool.map(one, jobs))
    summary = {}
    for world in WORLDS:
        mine = [r for r in rows if r["world"] == world]
        ratios = sorted(r["inflation"] for r in mine)
        summary[world] = {"datasets": len(mine),
                          "rejection_rate_source_uncertainty": sum(r["p_value"] < .05 for r in mine)/len(mine),
                          "rejection_rate_known_offset": sum(r["known_offset_p_value"] < .05 for r in mine)/len(mine),
                          "median_statistic_inflation": ratios[len(ratios)//2]}
    json.dump({"scope": "deterministic_recomputation_of_omitted_secondary_statistic", "worlds": summary},
              sys.stdout, indent=2, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
