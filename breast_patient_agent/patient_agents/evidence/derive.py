"""Write the aggregate tables for a snapshot from its raw files.

    PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.evidence.derive

Outputs go to `data/<snapshot>/derived/` and are tracked; they hold counts,
proportions and Kaplan-Meier estimates, never patient rows.
"""
from __future__ import annotations

import argparse
import json

from patient_agents.evidence import fetch, metabric, registry

REGISTRIES = {"katherine_registry": "katherine", "ea1131_registry": "ea1131"}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dumps(value), encoding="utf-8")


def dumps(value):
    return json.dumps(value, indent=1, sort_keys=True) + "\n"


def build(snapshot=fetch.SNAPSHOT):
    """The derived tables, computed from verified raw files, without writing them."""
    problems = fetch.verify(snapshot)
    if problems:
        raise RuntimeError("Raw files do not match the manifest: " + "; ".join(problems))
    base = fetch.root(snapshot)
    sources = json.loads((base / "manifest.json").read_text(encoding="utf-8"))["sources"]
    out = {}
    out["metabric_settings"] = metabric.summarize(
        base / sources["metabric_patient"]["path"], base / sources["metabric_sample"]["path"])
    out["metabric_settings"]["raw_sha256"] = {
        name: sources[name]["sha256"] for name in ("metabric_patient", "metabric_sample")}
    for name, short in REGISTRIES.items():
        study = json.loads((base / sources[name]["path"]).read_text(encoding="utf-8"))
        table = registry.summary(study, sources[name]["requested_url"])
        table["raw_sha256"] = sources[name]["sha256"]
        out[short + "_registry"] = table
    return out


def derive(snapshot=fetch.SNAPSHOT):
    out = build(snapshot)
    for name, value in out.items():
        write(fetch.root(snapshot) / "derived" / (name + ".json"), value)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--snapshot", default=fetch.SNAPSHOT)
    args = parser.parse_args(argv)
    for name in derive(args.snapshot):
        print("Wrote derived/{}.json".format(name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
