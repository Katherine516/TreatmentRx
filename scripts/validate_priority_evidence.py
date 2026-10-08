"""Read-only validation of priority research evidence, not certification."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from treatmentrx.feedback.exact_policy_study import decision, source_hashes, summarize
from treatmentrx.feedback.priority_study import (PRECISION_WORLDS, PRECISION_METHODS,
    BRIDGE_WORLDS, summarize_bridge)
from treatmentrx.simulation.exact_two_stage import enumerated_values, bellman_values


def validate(path):
    path = Path(path)
    result = json.loads(path.read_text())
    protocol = json.loads(path.with_suffix(".protocol.json").read_text())
    assert result["protocol"] == protocol
    assert protocol["source_sha256"] == source_hashes(), "Source differs from frozen study"
    assert result["clinical_release"] is False and result["recommended_action"] is None
    config, component, rows = protocol["config"], protocol["component"], result["results"]
    if component != "plan":
        progress = [json.loads(line) for line in path.with_suffix(".progress.jsonl").read_text().splitlines()]
        assert progress == rows
    if component == "precision":
        assert len(rows) == len(PRECISION_WORLDS)*config["replications"]
        assert len({r["seed"] for r in rows}) == len(rows)
        for row in rows:
            world = next(w for w in PRECISION_WORLDS if w.name == row["world"])
            truth = enumerated_values(world)
            assert truth == bellman_values(world)
            assert len(row["records"]) == len(PRECISION_METHODS)
            assert {m["method"] for m in row["records"]} == set(PRECISION_METHODS)
            for method in row["records"]:
                assert method["bootstrap_completed"]+len(method["bootstrap_failures"]) == config["bootstrap_draws"]
                assert method["interval_available"] == (method["point_fit_available"] and not method["bootstrap_failures"])
                for cell in method["profiles"]:
                    p = tuple(cell["profile"])
                    expected = float(truth[(*p, 1)]-truth[(*p, 0)])
                    assert abs(cell["truth"]-expected) < 1e-12
                    band = cell["interval"]
                    assert (band is not None) == method["interval_available"]
                    assert (cell["research_action"], cell["reason"]) == decision(band, config["benefit_margin"])
                    assert cell["covered"] == bool(band and band[0] <= expected <= band[1])
                    a = cell["research_action"]
                    assert cell["false_benefit_claim"] == (a is not None and (1 if a else -1)*expected <= config["benefit_margin"])
                assert method["family_covered"] == all(c["covered"] for c in method["profiles"])
                assert method["any_false_recommendation"] == any(c["false_benefit_claim"] for c in method["profiles"])
                actions = [c["research_action"] if c["research_action"] is not None else 0 for c in method["profiles"][:2]]
                system = method["full_system"]
                assert system["implemented_baseline_actions"] == actions
                assert abs(system["value"]-sum(float(truth[(0,h,-1,actions[h])]) for h in (0,1))/2) < 1e-12
                assert abs(system["value"]-system["fallback_value"]-system["value_gain_vs_fallback"]) < 1e-12
        assert result["summary"] == summarize(rows, PRECISION_WORLDS, PRECISION_METHODS)
    elif component == "bridge":
        assert len(rows) == len(BRIDGE_WORLDS)*config["replications"]
        assert len({r["seed"] for r in rows}) == len(rows)
        for row in rows:
            truth = enumerated_values(next(w for w in BRIDGE_WORLDS if w.name == row["world"]))
            assert bool(row["methods"]) == (row["status"] == "fit_completed")
            for m in row["methods"]:
                assert m["interval_validation"] is False
                for p in m["profiles"]:
                    key = tuple(p["profile"])
                    assert abs(p["truth"]-float(truth[(*key,1)]-truth[(*key,0)])) < 1e-12
                    if m["method"] == "dwols_terminal":
                        assert key[0] == 1 and m["fixed_baseline_A_value"] is None
        assert result["summary"] == summarize_bridge(rows)
    elif component == "continuation":
        assert len(rows) == 4*config["replications"]
        assert len({(r["seed"], r["boundary_aware"]) for r in rows}) == len(rows)
        for r in rows:
            assert r["interval_available"] is False
            assert bool(r["contrasts"]) == (r["status"] == "fit_completed")
            if r["status"] == "fit_completed":
                assert r["bridge_terms"] == (44 if r["boundary_aware"] else 32)
                assert r["selection"]["selection_precision"]["rule"] == "one_se"
    else:
        assert component == "plan" and not rows
    print(f"PASS {component}: {len(rows)} records, frozen source/protocol and accounting; clinical release closed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+", type=Path)
    for path in parser.parse_args().reports:
        validate(path)
