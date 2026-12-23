"""Run the prespecified five-world screen with durable per-world worker stores."""
from __future__ import annotations

import argparse
from pathlib import Path

from treatmentrx.feedback import integrated_continuation_study as study
from treatmentrx.simulation.retention_worlds import SCENARIOS


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",required=True)
    parser.add_argument("--jobs",type=int,default=4)
    args = parser.parse_args()
    for index,world in enumerate(SCENARIOS):
        config = study.protocol(replications=8,cohort_size=800,patients=3,bootstrap_replicates=40,
            reference_draws=3200,base_seed=203410081+100000*index,version="v5",scenario=world)
        study.run(config,Path(args.output_dir)/world,args.jobs)
        print("completed world",world,flush=True)
