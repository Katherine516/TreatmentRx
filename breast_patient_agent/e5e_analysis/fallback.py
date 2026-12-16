"""Post hoc slot counts on T's actual queues. No new counterfactual simulation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def summarize(folder, report):
    audit = json.loads((report / "audit.json").read_text())
    if sha(folder / "launch.json") != audit["completed"]["launch_sha"]:
        raise ValueError("Unexpected launch")
    cases = []
    for name, digest in audit["completed"]["records"].items():
        path = folder / "blocks" / name
        if sha(path) != digest:
            raise ValueError("Block checksum mismatch")
        cases.append(json.loads(path.read_text())["result"]["scenarios"])
    rows = []
    for service in sorted(cases[0]):
        for t in range(3):
            cells = [
                c
                for x in cases
                for w in x[service]["T"]["queues"][t]
                for c in w["cells"]
            ]
            positive = [c for c in cells if c["target"] > 0]
            fallback = [c for c in cells if c["ranking"] is None]
            missed = [c for c in fallback if c["target"] > 0]
            rows.append(
                dict(
                    service=service,
                    month=6 * (t + 1),
                    slots=sum(c["quota"] for c in cells),
                    positive_target_cells=len(positive),
                    positive_target_slots=sum(c["quota"] for c in positive),
                    fallback_slots=sum(c["quota"] for c in fallback),
                    missed_cells=len(missed),
                    missed_cell_slots=sum(c["quota"] for c in missed),
                )
            )
    out = report / "exploratory"
    out.mkdir(exist_ok=False)
    path = out / "fallback.csv"
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (out / "audit.json").write_text(
        json.dumps(
            dict(
                post_hoc=True,
                source=sha(report / "audit.json"),
                table=sha(path),
                script=sha(Path(__file__)),
            ),
            sort_keys=True,
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("report", type=Path)
    a = parser.parse_args()
    summarize(a.folder, a.report)
