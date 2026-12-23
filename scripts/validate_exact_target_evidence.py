"""Read-only integrity/accounting validation, not statistical certification."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from treatmentrx.estimation.exact_policy import METHODS, PROFILES, TARGET, contrasts
from treatmentrx.feedback.exact_policy_study import decision, source_hashes, summarize
from treatmentrx.simulation.exact_two_stage import WORLDS, enumerated_values, bellman_values


def validate(path):
    path = Path(path)
    report = json.loads(path.read_text())
    protocol = json.loads(path.with_suffix(".protocol.json").read_text())
    assert report["protocol"] == protocol
    assert protocol["source_sha256"] == source_hashes(), "Source differs from evaluated version"
    assert protocol["target"] == json.loads(json.dumps(asdict(TARGET)))
    assert protocol["target_fingerprint"] == TARGET.fingerprint
    assert protocol["clinical_release"] is report["clinical_release"] is False
    assert protocol["recommended_action"] is report["recommended_action"] is None
    config, fits = protocol["config"], report["results"]
    assert len(fits) == config["replications"]*len(WORLDS)
    identities, roles = set(), set()
    for fit in fits:
        identity = (fit["world"], fit["seed"])
        assert identity not in identities
        identities.add(identity)
        for seed in (fit["seed"], fit["seed"]+1, fit["seed"]+2):
            assert seed not in roles
            roles.add(seed)
        world = next(w for w in WORLDS if w.name == fit["world"])
        truth = enumerated_values(world)
        assert truth == bellman_values(world)
        reference = [float(x) for x in contrasts(truth)]
        assert {r["method"] for r in fit["records"]} == set(METHODS)
        assert len(fit["records"]) == len(METHODS)
        for row in fit["records"]:
            assert row["bootstrap_requested"] == config["bootstrap_draws"]
            assert row["bootstrap_completed"] + len(row["bootstrap_failures"]) == row["bootstrap_requested"]
            assert row["interval_available"] == (row["point_fit_available"] and not row["bootstrap_failures"])
            assert len(row["profiles"]) == len(PROFILES)
            for i, cell in enumerate(row["profiles"]):
                assert cell["profile"] == list(PROFILES[i])
                assert abs(cell["truth"]-reference[i]) < 1e-14
                band = cell["interval"]
                assert (band is not None) == row["interval_available"]
                assert cell["covered"] == bool(band and band[0] <= cell["truth"] <= band[1])
                assert (cell["research_action"], cell["reason"]) == decision(band, config["benefit_margin"])
                action = cell["research_action"]
                false = action is not None and (1 if action else -1)*cell["truth"] <= config["benefit_margin"]
                assert cell["false_benefit_claim"] == false
            assert row["family_covered"] == all(c["covered"] for c in row["profiles"])
            assert row["any_false_recommendation"] == any(c["false_benefit_claim"] for c in row["profiles"])
            actions = [c["research_action"] if c["research_action"] is not None else 0 for c in row["profiles"][:2]]
            assert row["full_system"]["implemented_baseline_actions"] == actions
            expected = sum(float(truth[(0, h, -1, actions[h])]) for h in (0, 1))/2
            assert abs(row["full_system"]["value"]-expected) < 1e-14
    assert report["summary"] == summarize(fits)
    progress = [json.loads(line) for line in path.with_suffix(".progress.jsonl").read_text().splitlines()]
    assert progress == fits
    print(f"PASS: {len(fits)} unique datasets, {len(fits)*len(METHODS)} method records, source/target/protocol identity, exact references, failure denominators, decisions and fixed-fallback value; clinical gate closed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    validate(parser.parse_args().report)
