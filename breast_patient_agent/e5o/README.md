# E5o · Joint protection, net forecasts and search

[Protocol](../docs/STUDY_E5O_DEVELOPMENT_PROTOCOL_20261214.md) · [Results](../docs/STUDY_E5O_DEVELOPMENT_RESULTS_20261214.md) · [Audit](../docs/e5o_replay/audit.json)

## What changes

- [Policy](policy.py) trains a separate synthetic usual-care forecast once per worker and checks the fit through the replay manifest. Its training seed is 191212000. The individual cohort models still supply all non-net forecasts, the reference T floors and the original ranking. For corrected net forecasts the candidate ranking is recomputed with the fixed floors. A legacy ranking must pass verification for the assigned model before it can serve as an incumbent.
- The [restricted solver](../e5n/solver.py) uses groups active in its continuous relaxation. The [wider solver](wide.py) considers every grouped switch under the same constraints at eight nodes and a 1% relative gap. Each proposal is checked with [E5m's verifier](../e5m/policy.py). Rejected, missing and tied results leave the incumbent in place. Summing the restricted times in both R and W on the common queue would count that work twice.
- [Replay](experiment.py) reuses the verified first queue for all three paired draws, after comparing input fingerprints. It compares each substitution with D on HHH prefixes followed by D on each resulting path. It independently simulates the four complete schedules, plus HHH and DDD. Every arm must use the same quotas. The original restricted summaries, individual visit effects and allocation statistics must reconcile with E5n.
- [The month-18 evaluator](../e5o_analysis/calibration.py) reconstructs HHH after the scheduler has committed its assignments. It uses current disease and latent traits only to evaluate the forecasts. The patient model is unchanged. No TreatmentRx serving code uses these policies.

## Reproduce

Use the project root, Python 3.9.7, NumPy 1.26.4 and SciPy 1.13.1 with the E5n project dependencies and original archived E5i through E5n inputs. Check the [launch manifest](../docs/e5o_replay/audit.json) before substituting local copies. Give each run its own directories. Adjust worker counts as needed. For a partial replay use the identical inputs and add `--resume` to the first replay command. The calibration cache can be populated as blocks finish using `--watch` or after the replay finishes. The verification command takes the E5n search comparison as its second argument if the reports are in different locations.

```bash
export PYTHONPATH=src:breast_patient_agent
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -W error::RuntimeWarning -m unittest discover -s breast_patient_agent/tests -p 'test_e[45]*.py'
R=artifacts/study-e5o-reproduction
python3 -W error::RuntimeWarning -m e5o.run artifacts "$R" --jobs 14
python3 -W error::RuntimeWarning -m e5o_analysis.cache "$R" "$R/cache" --jobs 2
python3 -W error::RuntimeWarning -m e5o_analysis.report artifacts "$R" "$R/cache" "$R/report"
python3 -m e5o_analysis.verify "$R/report" --benchmark breast_patient_agent/docs/e5n_broad/windows.csv
python3 -m e5o_analysis.sensitivity "$R/report" "$R/sensitivity"
python3 -m e5o_analysis.figure "$R/report" "$R/comparison.png"
```

The figure requires Matplotlib. Compare scientific fields across reproductions. Timestamps, recorded solver seconds and the corresponding provenance hashes vary. Source snapshots exclude the large raw block files. The exported tables support independent verification without rerunning optimization.

## Reading the tables

- [Full outcomes](../docs/e5o_replay/results.csv) contain levels per service, cohort, repeated draw and arm. [Contrasts](../docs/e5o_replay/effects.csv) are signed differences. Rates are proportions. Multiply event and reach differences by 10,000 for differences per 10,000 members of the specified population. A negative advanced or persistent difference means fewer events. A positive any_request difference means more distinct agents reached.
- [Window data](../docs/e5o_replay/windows.csv) distinguish the local HHH queue from the own-policy queue. The latter starts at month 12. Month 6 belongs to both and is recorded once. [Activity](../docs/e5o_replay/activity.csv) uses the arm's net forecast relative to the archived H gain. The common column rescores the same choices with the original net model. [Solver summaries](../docs/e5o_replay/solver.csv) report gains, missed proposals, retries and summed seconds.
- [Visit effects](../docs/e5o_replay/visits.csv) and [reliability](../docs/e5o_replay/reliability.csv) use separate one-visit interventions. The later policy is D. Avoid adding gains across visits. The changed column counts replacements versus the corresponding restricted search. Replaced measures changes from OR.
- [Decomposition inputs](../docs/e5o_replay/components.csv) and [fixed assignments](../docs/e5o_replay/fixed.csv) cross each final assignment with both net models. Pred uses observed information, truth substitutes the current disease, exact also uses the simulator transition law conditional on underlying traits, and actual uses paired draws. The [two decompositions](../docs/e5o_replay/decomposition.csv) each sum to actual minus predicted. Disease, function, joint and cost partition the endpoint. State, transition and random partition the error by substitution. These substitutions depend on ordering.
- [Individual summaries](../docs/e5o_replay/pools.csv) and [strata](../docs/e5o_replay/strata.csv) describe the marginal effect of one request versus none. Removed patients retain the request-minus-none sign here. Allocation contrasts subtract their effects. Pools include all eligible agents and the switches, additions and removals of OR relative to D. Group suffixes encode function band (0 below baseline, 1 at baseline 2, 2 at baseline 3, 3 above), prior reconciled disease (history), last treatment (order) and visible report. Group means weight nonempty cohort-draw cells equally. Rank is the mean within-cell Spearman correlation with the exact conditional expectation where defined. These descriptive summaries have a different unit from the per-starter schedule effects.
