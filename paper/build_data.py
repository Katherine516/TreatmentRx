"""Write the small data files the figures read, from the project's stored results.

    python3 paper/build_data.py                       # benchmark worlds, from artifacts/
    python3 paper/build_data.py --loop replication.json   # plus the closed-loop replication

The replication file comes from a deterministic run:
    PYTHONPATH=src:breast_patient_agent python3 -m agent_loop.replication \
        --replicates 20 --sizes 300 500 1000 4000 --jobs 8 --json replication.json

`artifacts/` is git-ignored, so the outputs in paper/data/ are kept with the paper.
The unfinished two-part gate study (artifacts/terminal-loss-stack-v1) is never read here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "data"
PINNED = {
    "terminal-stack-learning-v1": "2d55ea1f08a0b9cc8bfe07e8014fd3296d68770d5864525582eb14b127c39634",
    "terminal-headroom-v1": "a0f420fd3796bb0b91192696ac9d19e8962f6b1ab2401587a11d783fabe2b432",
}
WORLDS = ("complementary", "region_specialists", "stage_specialists", "nonlinear",
          "shared", "near_ties", "stage_varying", "delayed")


def summary(name):
    raw = (ROOT / "artifacts" / name / "summary.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINNED[name]:
        raise SystemExit("{}: summary.json differs from the pinned hash".format(name))
    return json.loads(raw)


def benchmark():
    learned, screen = summary("terminal-stack-learning-v1"), summary("terminal-headroom-v1")
    lines = ["row ceiling ceiling_ci best best_ci cv cv_ci equal equal_ci"]
    for i, world in enumerate(WORLDS):
        g = learned["groups"][world]
        cells = (screen["groups"][world]["families"]["stack_11"]["headroom"], g["primary_difference"],
                 g["versus"]["single"], g["versus"]["equal_stack"])
        lines.append(" ".join([str(len(WORLDS) - i)] + ["{:.5f} {:.5f}".format(c["mean"], 1.96*c["mcse"]) for c in cells]))
    (OUT / "benchmark.dat").write_text("\n".join(lines) + "\n")


def loop(path):
    results = json.loads(Path(path).read_text())["results"]
    sizes = sorted({r["n"] for r in results})
    lines = ["n replicate x_model x_system model system best_single cv_optimism recommends precision harmed"]
    for k, n in enumerate(sizes, 1):
        rows = sorted((r for r in results if r["n"] == n), key=lambda r: r["replicate"])
        for j, r in enumerate(rows):
            jitter = ((j*7) % len(rows) / (len(rows) - 1) - .5)*.22
            usual = r["usual_care"]
            lines.append("{} {} {:.4f} {:.4f} {:.6f} {:.6f} {:.6f} {:.6f} {:.4f} {} {:.6f}".format(
                n, r["replicate"], k - .18 + jitter, k + .18 + jitter, r["exact"]["combination"] - usual,
                r["system"] - usual, r["exact"][r["best_single"]] - usual, r["cv_optimism"],
                r["recommend_per_patient"],
                "nan" if r["recommend_precision"] is None else "{:.4f}".format(r["recommend_precision"]),
                r["system_effect"]["share_harmed_material"]))
    (OUT / "loop.dat").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", help="replication.json from agent_loop.replication")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    benchmark()
    if args.loop:
        loop(args.loop)
