"""Frozen three-world v6 development screen with one global worker limit."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.feedback.study_artifacts import StudyStore

WORLDS = ("baseline","stage_shift","auxiliary_followup")


def run(root, jobs=8):
    if type(jobs) is not int or jobs<1:
        raise ValueError("Positive global worker limit required")
    configs,stores,records,pending = {},{},{},[]
    for index,world in enumerate(WORLDS):
        config = study.protocol(replications=8,cohort_size=800,patients=3,bootstrap_replicates=40,
            reference_draws=3200,base_seed=204010091+100000*index,version="v6",scenario=world)
        configs[world] = config
        stores[world],records[world] = StudyStore(Path(root)/world,config),[]
        for i in range(config["replications"]):
            seed = config["base_seed"]+10*i
            saved = stores[world].read((seed,))
            if saved is None:
                pending.append((world,seed))
            else:
                records[world].append(saved)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(study._run_one,seed,configs[world]):(world,seed) for world,seed in pending}
        for future in as_completed(futures):
            world,seed = futures[future]
            record = future.result()
            stores[world].save((seed,),record)
            records[world].append(record)
            print(world,seed,"completed" if record["result"] else "failed",flush=True)
    for world,attempts in records.items():
        results = sorted([r["result"] for r in attempts if r["result"]],key=lambda r:r["seed"])
        failures = sorted([r["failure"] for r in attempts if r["failure"]],key=lambda r:r["seed"])
        stores[world].finish(study.summarise(results,failures,configs[world]))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",required=True)
    parser.add_argument("--jobs",type=int,default=8)
    args = parser.parse_args()
    run(args.output_dir,args.jobs)
