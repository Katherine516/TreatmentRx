"""Post-gate matched contrasts on the same archive, without any new decisions."""

import argparse
from pathlib import Path
import numpy as np
from e5k.run import read
from e5l_analysis.effects import estimate
from e5m.feasibility import write
from e5m_analysis.verify import require, table
from selection_timing.snapshots import SUB, sha, atomic


def run(archives, folder, out):
    for f, h in read(folder / "decision.json")["hashes"].items():
        require(sha(folder / f) == h, f)
    archive = archives / "study-e5l-replay-v1"
    previous = read(SUB / "docs/e5l_replay/audit.json")["completed"]["records"]
    x = {}
    metrics = ("net", "advanced", "function", "persistent", "any_request")
    for r in table(folder, "full"):
        key = (r["service"], r["source"], int(r["block"]), int(r["rep"]))
        x[key, r["rule"]] = {k: float(r[k]) for k in metrics}
    for name, h in previous.items():
        path = archive / "blocks" / name
        require(sha(path) == h, name)
        z = read(path)
        for d in z["draws"][:3]:
            key = (z["service"], z["source"], z["block"], d["rep"])
            a = d["arms"]
            x[key, "HHH"] = {
                k: a["HHH"]["summary"][k] - a["DDD"]["summary"][k] for k in metrics
            }
    effects = []
    for subset, blocks in (
        ("pilot", range(2)),
        ("remaining", range(2, 20)),
        ("all", range(20)),
    ):
        for svc in ("base", "rolling"):
            for a, b in (("NB", "NA"), ("NA", "HHH"), ("NB", "HHH"), ("HHH", "DDD")):
                for metric in metrics:

                    def difference(s, i, j):
                        k = (svc, s, i, j)
                        return x[k, a][metric] - (
                            x[k, b][metric] if b != "DDD" else 0.0
                        )

                    arr = np.array(
                        [
                            [difference(s, i, j) for j in range(3)]
                            for s in ("e5i", "e5j")
                            for i in blocks
                        ]
                    )
                    effects.append(
                        dict(
                            subset=subset,
                            service=svc,
                            arm=a,
                            reference=b,
                            metric=metric,
                            **estimate(arr),
                        )
                    )

    def idx(r):
        return r["source"], r["block"], r["service"], r["month"], r["window"]

    pilot = {
        idx(r): r
        for r in table(folder, "windows")
        if r["rep"] == "0" and r["rule"] == "NB" and r["subset"] == "pilot"
    }
    old = SUB / "docs/e5m_bounds"
    require(sha(old / "bounds.csv") == read(old / "audit.json")["data"], "Diagnostic")
    rows = table(old, "bounds")
    require(len(rows) == len(pilot) == 132, "Comparable pilot windows")
    summary = []
    for service in ("base", "rolling"):
        for month in ("6", "12", "18"):
            matched = [
                z for z in rows if z["month"] == month and z["service"] == service
            ]
            for z in matched:
                now = pilot[idx(z)]
                for k in ("h", "upper", "original"):
                    require(abs(float(z[k]) - float(now[k])) < 1e-7, k)
            den = sum(float(z["h"]) for z in matched)
            broad = np.array(
                [max(float(z["original"]), float(z["integer"])) for z in matched]
            )
            restricted = np.array([float(pilot[idx(z)]["net"]) for z in matched])
            summary.append(
                dict(
                    service=service,
                    month=month,
                    windows=len(matched),
                    earlier=broad.sum() / den,
                    current=restricted.sum() / den,
                    combined=np.maximum(broad, restricted).sum() / den,
                    earlier_wins=int((broad > restricted + 1e-10).sum()),
                    current_wins=int((restricted > broad + 1e-10).sum()),
                )
            )
    out.mkdir(parents=True, exist_ok=False)
    write(out / "effects.csv", effects)
    write(out / "diagnostic.csv", summary)
    atomic(
        out / "audit.json",
        dict(
            status="exploratory",
            code=sha(Path(__file__)),
            decision=sha(folder / "decision.json"),
            pilot=sha(old / "bounds.csv"),
            hashes={p.name: sha(p) for p in out.glob("*.csv")},
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("archives", "folder", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    run(a.archives, a.folder, a.out)
