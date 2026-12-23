"""Post hoc check of treatment scheduling differences by hidden recovery propensity."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
from e5k.experiment import ARMS, SEEDS, SERVICES
from e5k.run import read
from selection_timing.snapshots import atomic, sha

from .statistics import tt, variance


def export(raw, report, out):
    audit = read(report / "audit.json")
    data = []
    for file, h in sorted(audit["completed"]["records"].items()):
        path = raw / "blocks" / file
        if sha(path) != h:
            raise ValueError("Changed block")
        data.append(read(path))
    results = []
    for source in (*SEEDS, "all"):
        for svc in SERVICES:
            subset = [
                x
                for x in data
                if x["service"] == svc and source in ("all", x["source"])
            ]
            for a in ARMS[1:]:
                for m in ("advanced", "persistent", "request", "any_request"):

                    def diff(draw, flag):
                        result = draw["results"]
                        group = f"slow_recovery={flag}"
                        return (
                            result[a]["groups"][group][m]
                            - result["D"]["groups"][group][m]
                        )

                    slow, other = [
                        np.array([[diff(d, f) for d in x["draws"]] for x in subset])
                        for f in (1, 0)
                    ]
                    for name, y in (
                        ("slow", slow),
                        ("other", other),
                        ("slow_minus_other", slow - other),
                    ):
                        results.append(
                            dict(
                                source=source,
                                service=svc,
                                arm=a,
                                reference="D",
                                metric=m,
                                recovery=name,
                                **tt(y.mean(axis=1)),
                                **variance(y),
                            )
                        )
    out.mkdir(parents=True, exist_ok=False)
    path = out / "recovery.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list(results[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(results)
    atomic(
        out / "audit.json",
        dict(
            status="exploratory",
            study_sha=sha(report / "audit.json"),
            script_sha=sha(Path(__file__)),
            table_sha=sha(path),
            rows=len(results),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("raw", "report", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    export(args.raw, args.report, args.out)
