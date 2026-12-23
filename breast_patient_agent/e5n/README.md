# E5n · Grouped search under nested reassessment protections

[Protocol](../docs/STUDY_E5N_DEVELOPMENT_PROTOCOL_20261213.md) · [Study results](../docs/STUDY_E5N_DEVELOPMENT_RESULTS_20261213.md) · [Gate](../docs/e5n_replay/decision.json)

## How the study works

The [runner](run.py) verifies the original E5m gate, its source hashes and earlier manifests. The [simulator wrapper](experiment.py) replays HHH and DDD on the same E5l archived futures. It checks visit counts, first states through the shared history, archived outcomes and the original E5m H/A/B window summaries. The patient simulator, disease and function transitions, treatment, reassessment service, and provider-facing code are unchanged. The scheduler uses observable history and training-only forecasts. Group labels for latent recovery are evaluator-only.

[Search](solver.py) produces three nested assignments on the same incoming HHH queue. NH uses the demographic and prior-request constraints of the original H. NA adds counts for each observable function band × previous-request status. NB adds a nonnegative forecast progression reduction by function band across both request statuses in the window. See [E5m](../e5m/README.md) for the bands, counts and cell-level safeguards. In each changed demographic cell, enforce a strictly positive net improvement, the original buffered progression floor, nonnegative function and sustained-decline protection. Month 12 requires at least T's nonnegative sustained-decline prevention.

- An integer variable counts switches among identical candidates within a demographic cell, function band and local D status, with equal forecasts. Binary activation flags apply the cell-level floors. D itself always permits zero switches.
- Compute the continuous relaxation on all grouped switches. Use its objective as an optimistic bound. The integer search considers groups used by this relaxation. Try rounded-up switch counts as caps, ignoring mass ≤ 1e−8. On unresolved or non-improving results, permit the full counts in those groups, doubling the 16-node cap (32 at month 12). HiGHS uses one thread and a 1% relative gap. The search has no time cutoff. Within identical groups, add lowest ties and remove highest ties.
- Verify each integer witness on the original patient scores. Preserve the legacy assignment or a better verified tighter assignment as an incumbent outside the solver. NB can seed NA, and NA can seed NH. Numerical failure triggers a continuous retry without presolve. If it also fails, keep the incumbent and report a loose bound equal to the sum of all positive switch contributions ignoring constraints.
- The difference between verified objectives describes attainable gains under this search. It may include search error. A nonzero relaxation gap does not guarantee an available integer improvement. A failed search cannot establish that a useful policy is impossible.

## Reproduce from the completed snapshot

Use the project root, the E5l environment and the local E5i, E5j, E5k and E5l replay archives. Match archived dependency versions and retain manifests. Each task saves after every future. Reduce workers if necessary. Use `--resume` on an interrupted run with identical inputs. Output directories must otherwise be unused.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
R=artifacts/e5n-replay-copy
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
python3 -W error::RuntimeWarning -m e5n.run artifacts "$R" --jobs 13
python3 -W error::RuntimeWarning -m e5n_analysis.replay "$R" artifacts "$R/report"
python3 -m e5n_analysis.verify "$R/report"
python3 -m e5n_analysis.figure "$R/report" "$R/comparison.png"
python3 -m e5n_analysis.contrasts artifacts "$R/report" "$R/contrasts"
python3 -m e5n_analysis.broad artifacts "$R/cache" "$R/report" "$R/broad" --jobs 13
```

The last two commands produce the [additional paired comparisons](../docs/e5n_contrasts/effects.csv) and [search sensitivity](../docs/e5n_broad/summary.csv) after the gate. The latter uses E5m's four diagnostic blocks and extends the eight-node search to the other 36 on their first future. It retries failed continuous solves without presolve. Use a dedicated cache per archive and code version. The wider search can take longer than the primary replay. Its results describe local forecasts only.

The figure needs Matplotlib. Timings, timestamps and checkout IDs vary. Compare scientific fields excluding seconds, manifests and provenance hashes. The conditional runner requires an eligible rule in the locked [decision](../docs/e5n_replay/decision.json), the same source snapshot and the corresponding original `artifacts/study-e5n-replay-v1/completed.json`. A null selection stops the experiment. If the gate qualifies, run the following with the original lock.

```bash
F=artifacts/e5n-dev-copy
python3 -W error::RuntimeWarning -m e5n.run artifacts "$F" --fresh --jobs 13
python3 -W error::RuntimeWarning -m e5n_analysis.report "$F" artifacts "$F/report"
python3 -m e5n_analysis.verify breast_patient_agent/docs/e5n_replay --fresh "$F" "$F/report"
```

## Tables

- [Window records](../docs/e5n_replay/windows.csv) count month 6 once per cohort-service and months 12 and 18 once per future. A batch has one window, rolling has ten. Each record has a local D comparator. The original forecast gain for the corresponding prior rule is `original`. `h` is always the legacy H gain. `net` is the retained verified gain. `upper` is the unrestricted bound. `seconds` covers that search, including verification and retry. Timings sum across concurrent workers.
- [Feasibility](../docs/e5n_replay/feasibility.csv) reports the four diagnostic blocks as pilot, the 36 remaining blocks, and all 40. `share`, `original_share` and `bound_share` are ratios of total gains to H’s gain over local D. `rate` is the proportion of D slots reassigned. `active` counts blocks with some verified improvement over D. `better` counts windows improving on the corresponding legacy rule. `unchanged` counts windows retaining D. `fallback` counts unchanged flexible cells. `unresolved` includes searches that failed to verify a better assignment and did not finish the bounded search normally. `unclosed` counts all positive gaps above 1e−7 between the unrestricted bound and the best verified assignment. `limited` refers to the last integer attempt. Rejected proposals cannot be assigned.
- [Forecast pairs](../docs/e5n_replay/forecasts.csv) compare an optimized decision at one visit with local D on the identical HHH prefix. D then responds independently on each future path. [Reliability](../docs/e5n_replay/reliability.csv) reports prediction, realization and signed residual (realized minus predicted). RMSE and correlation use block means. Positive reduction means fewer advanced outcomes. The historical forecast assumes approximate continuation and the evaluation uses the realized oldest-first continuation.
- [Full paths](../docs/e5n_replay/full.csv) give one paired difference per block, service, rule and future. [Rollouts](../docs/e5n_replay/rollouts.csv) estimate NA and NB minus DDD, so negative advanced and persistent differences are favorable. Each comparison reacts to its own incoming histories. Use the complete trajectories for the value gate. Summing forecasts across visits would count parts of the future repeatedly.
- Average paired futures within each block before forming unadjusted two-sided t intervals. Services share trajectories and are sensitivity comparisons. The 36 blocks were not in the exploratory E5m solver diagnostic but were previously used in development. This experiment does not validate clinical effects.
