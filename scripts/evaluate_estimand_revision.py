"""Preserve a fresh full-service diagnostic without reusing prior evidence.

The reference remains approximate: this is an execution/regression diagnostic,
not a calibrated treatment-effect or clinical performance certificate.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from treatmentrx.feedback.exact_policy_study import source_hashes
from treatmentrx.feedback.pipeline_validation import evaluate_serving_pipeline


def run(directory):
    directory = Path(directory)
    paths = [directory/"ra_diagnostic.protocol.json", directory/"ra_diagnostic.json"]
    if any(p.exists() for p in paths):
        raise ValueError("Refusing to overwrite existing diagnostic evidence")
    directory.mkdir(parents=True, exist_ok=True)
    protocol = {"replications": 20, "cohort_size": 400, "patients": 40, "base_seed": 202710071,
                "source_sha256": source_hashes(), "clinical_release": False,
                "scope": "fresh_six_layer_diagnostic_not_confirmation",
                "reference": "legacy_mean_path_approximation_not_exact_stochastic_truth"}
    with paths[0].open("x") as stream:
        json.dump(protocol, stream, indent=2)
    print("Protocol saved; starting 20 isolated fits and 800 fresh patient assessments", flush=True)
    result = evaluate_serving_pipeline(**{k: protocol[k] for k in ("replications", "cohort_size", "patients", "base_seed")})
    # Source should remain frozen while the independent diagnostic executes.
    if protocol["source_sha256"] != source_hashes():
        raise RuntimeError("Source changed during diagnostic")
    result["revision_protocol"] = protocol
    with paths[1].open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps({k: v for k, v in result.items() if k not in ("replicates", "revision_protocol")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", required=True)
    run(parser.parse_args().directory)
