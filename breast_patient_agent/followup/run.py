"""Reproduce the development sequence in a fresh directory, never in E1."""
from __future__ import annotations

import argparse
from pathlib import Path

from selection_timing.snapshots import atomic, sha
from . import bridge, choice, report, timing, worlds


def run(output, pilot):
    output.mkdir(parents=True, exist_ok=False)
    sources = {p.name: sha(p) for p in Path(__file__).parent.glob("*.py")}
    atomic(output/"sources.json", sources)
    timing.run(pilot, output)
    atomic(output/"worlds.json", {w: worlds.screen(w) for w in worlds.WORLDS})
    blocks = []
    for i in range(3):
        for world in ("S1", "S3"):
            print("Learner development", world, i, flush=True)
            result = bridge.block(world, i)
            atomic(output/f"bridge-{world}-{i}.json", result)
            blocks.append(result)
    atomic(output/"bridge.json", blocks)
    atomic(output/"choice.json", choice.experiment())
    atomic(output/"veto.json", {w: worlds.screen(w, veto=True) for w in worlds.WORLDS})
    if sources != {p.name: sha(p) for p in Path(__file__).parent.glob("*.py")}:
        raise ArithmeticError("Follow-up code changed during reproduction")
    report.export(output, output/"export")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=timing.PILOT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.output, args.pilot)
