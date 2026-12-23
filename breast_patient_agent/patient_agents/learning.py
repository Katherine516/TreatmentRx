"""Learning from data: can backward Q-learning recover the best same-information policy?

For each world and clinician, independent training cohorts of N observed records
are drawn, a regularized backward Q policy is fitted to each, and that policy is
valued exactly by the engine. Nothing is estimated on the evaluation side, so the
spread across replicates is the learner's own sampling variability.

Reported per cell: the exact values of the comparators (fixed reference, simple
rule, the logging clinician itself, the best same-information policy) and of the
learned policy, its regret against the best same-information policy, and how
often it beats the reference and the simple rule. Every parameter is fictional;
these are methods results about a demo world, not clinical findings.

    PYTHONPATH=src:breast_patient_agent python3 -m patient_agents.learning --replicates 20 --jobs 8
"""
from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor

from patient_agents import datasets, engine, learners, policies
from patient_agents.world import WORLDS, World

N = 1000
REPLICATES = 20


def value(world, policy):
    return engine.evaluate(world, policy)["all"]["r24"]


def benchmarks(world_name):
    world = World(world_name)
    return dict(best=value(world, engine.optimal_policy(world)),
                privileged=value(world, engine.optimal_policy(world, privileged=True)),
                reference=value(world, policies.REFERENCE), simple=value(world, policies.SIMPLE),
                **{f"clinician_{c}": value(world, p) for c, p in datasets.CLINICIANS.items()})


def replicate(job):
    world_name, clinician, index, n = job
    records = datasets.generate(world_name, clinician, n, datasets.dataset_seed(world_name, clinician, index))
    policy = learners.q_learning(records)
    return dict(world=world_name, clinician=clinician, replicate=index, value=value(World(world_name), policy),
                penalty1=policy.stage1.penalty, penalty2=policy.stage2.penalty)


def summarize(bench, runs):
    values = [r["value"] for r in runs]
    k = len(values)
    mean = sum(values)/k
    sd = math.sqrt(sum((v - mean)**2 for v in values)/(k - 1)) if k > 1 else 0.
    return dict(replicates=k, learned=mean, mcse=sd/math.sqrt(k), regret=bench["best"] - mean,
                worst_regret=bench["best"] - min(values),
                beats_reference=sum(v > bench["reference"] for v in values)/k,
                beats_simple=sum(v > bench["simple"] for v in values)/k)


def run(worlds=WORLDS, clinicians=tuple(datasets.CLINICIANS), replicates=REPLICATES, n=N, jobs=1):
    jobs_list = [(w, c, i, n) for w in worlds for c in clinicians for i in range(replicates)]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            runs = list(pool.map(replicate, jobs_list))
            bench = dict(zip(worlds, pool.map(benchmarks, worlds)))
    else:
        runs = [replicate(j) for j in jobs_list]
        bench = {w: benchmarks(w) for w in worlds}
    cells = {f"{w}/{c}": summarize(bench[w], [r for r in runs if r["world"] == w and r["clinician"] == c])
             for w in worlds for c in clinicians}
    return dict(n=n, replicates=replicates, benchmarks=bench, cells=cells, runs=runs)


def render(result):
    lines = [f"Backward Q-learning, N={result['n']} records, {result['replicates']} training cohorts per cell",
             "Exact 24-month values (R24). Regret is against the best same-information policy.", ""]
    for w, b in result["benchmarks"].items():
        lines.append(f"{w}: best same-info {b['best']:.4f}   privileged {b['privileged']:.4f}   "
                     f"reference {b['reference']:.4f}   simple rule {b['simple']:.4f}")
        for c in datasets.CLINICIANS:
            cell = result["cells"].get(f"{w}/{c}")
            if cell is None:
                continue
            lines.append(f"  {c:<17} clinician {b['clinician_' + c]:.4f}   learned {cell['learned']:.4f} "
                         f"± {cell['mcse']:.4f}   regret {cell['regret']:.4f} (worst {cell['worst_regret']:.4f})   "
                         f"beats reference {cell['beats_reference']:.0%}   beats simple {cell['beats_simple']:.0%}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--worlds", nargs="+", default=list(WORLDS))
    parser.add_argument("--clinicians", nargs="+", default=list(datasets.CLINICIANS))
    parser.add_argument("--replicates", type=int, default=REPLICATES)
    parser.add_argument("--patients", type=int, default=N)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--json")
    args = parser.parse_args(argv)
    result = run(tuple(args.worlds), tuple(args.clinicians), args.replicates, args.patients, args.jobs)
    print(render(result))
    if args.json:
        with open(args.json, "w") as handle:
            json.dump(result, handle, indent=2, sort_keys=True)


if __name__ == "__main__":
    main()
