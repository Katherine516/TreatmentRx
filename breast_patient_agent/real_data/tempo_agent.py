"""The TreatmentRx agent that sees disease tempo, against the blind one (protocol Section 12).

msk1-v3 showed the deployed agent, blind to the five tempo proxies, stays safe but
loses coverage as the cohort grows: the bias from what it cannot see does not
shrink. Here the same agent is given the seven tempo columns (history and full
learners, propensity, nuisances, balance, positivity and five more allowance
groups) and refitted:

1. on the real cohort, as in results-v2;
2. on the same 40 msk1-v3 cohorts per size as the blind agent, paired by cohort.

A row shows the measures to the agent only under the key `tempo`; the worlds read
their own columns, so their truth is identical for both agents.

    PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.tempo_agent \\
        --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json \\
        --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/tempo-agent-v1
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import math
import pathlib
import shutil
import statistics
import time

from real_data import agent as ag
from real_data import sensitivity as sn
from real_data import study as st
from real_data import world_v3 as v3

PAIRED = ("system gate on", "recommended gate on", "wrong gate on", "allowance", "coverage inflated")


def with_tempo(r):
    """The row with its seven tempo columns shown to the agent."""
    return dict(r, tempo=[r[k] for k in v3.KEYS])


def seeing(world):
    """The same world, whose patient agents show their tempo columns to the agent."""
    return dataclasses.replace(world, rows=[with_tempo(r) for r in world.rows])


def _pair(values):
    values = [v for v in values if v is not None]
    if len(values) < 2:
        return None
    return dict(mean=round(statistics.mean(values), 5),
                se=round(statistics.stdev(values) / math.sqrt(len(values)), 5),
                share_positive=round(sum(v > 0 for v in values) / len(values), 3), pairs=len(values))


def paired(blind, sees):
    """Seeing minus blind, cohort by cohort; regret differences are signed so negative means seeing is better."""
    out = {}
    for key in PAIRED:
        out[key] = _pair([None if b[key] is None or s[key] is None else s[key] - b[key] for b, s in zip(blind, sees)])
    for name in ["selector " + x for x in ag.SELECTORS] + list(ag.LEARNERS) + ["cv_single"]:
        out["regret " + name] = _pair([(s["oracle"] - s[name]) - (b["oracle"] - b[name]) for b, s in zip(blind, sees)])
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", required=True)
    parser.add_argument("--raw", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--replicates", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--large", type=int, default=2800)
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out)
    if "artifacts" not in out.resolve().parts:
        raise SystemExit("refusing to write outside the git-ignored artifacts/ folder")
    if out.exists():
        raise SystemExit("output folder exists; completed result roots are immutable")
    out.mkdir(parents=True)
    shutil.copytree(pathlib.Path(__file__).resolve().parent, out / "source",
                    ignore=shutil.ignore_patterns("__pycache__"))
    rows = json.loads(pathlib.Path(args.cohort).read_text())
    t0 = time.time()
    report = dict(protocol="docs/BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md Section 12", cohort=len(rows))

    def save():
        report["seconds"] = round(time.time() - t0, 1)
        (out / "report.json").write_text(json.dumps(report, indent=2))

    augmented = v3.augment(rows, sn.proxies(pathlib.Path(args.raw), rows))
    report["real_fit"], _, _ = st.real_fit([with_tempo(r) for r in augmented])
    save()

    blind_world, _ = v3.fit(augmented)
    sees_world = seeing(blind_world)
    report["world"] = dict(label=blind_world.label, interaction_penalty=blind_world.interaction_penalty)
    report["gate"] = []
    for n in (len(rows), args.large):
        blind = st.run_replicates(blind_world, n, args.replicates, args.jobs)
        sees = st.run_replicates(sees_world, n, args.replicates, args.jobs)
        report["gate"].append(dict(n=n, blind=st.summarize(blind_world, n, blind),
                                   seeing=st.summarize(sees_world, n, sees),
                                   seeing_minus_blind=paired(blind, sees)))
        save()
    print(json.dumps(report["real_fit"]["status"], indent=2))


if __name__ == "__main__":
    main()
