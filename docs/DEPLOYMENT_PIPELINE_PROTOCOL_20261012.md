# Deployment v2: estimator comparison and separate operational-gate audit

## Prospective amendment following the implementation review

This section supersedes the retained v1 draft below. Version
`deployment-pipeline-v2` uses fresh block **205130091**. Old block 205110091 is
retired because it was reachable through smoke fixtures. Test blocks now live
in a separate namespace. No v2 study outcomes were inspected when these rules
were specified. Confirmation block 203010081 is not used.

The original N=800, 40 datasets per world, three worlds, eight profiles per
stage, B=40/t(39), 512/4,096 integration paths, and 8,000 reference draws remain
fixed. The completed stage-zero prerequisite is now reported in
`POLICY_REUSE_STAGE_ZERO_RESULTS_20261012.md`; its seed-exposure limitation is
carried forward rather than silently erased.

### What is compared

1. **Estimator screen:** full six-arm pairwise contrasts against explicitly
   named frozen-policy targets. Statistical recommendation potential is
   labelled unconstrained and is not a served recommendation. D2 remains a
   descriptive comparison across different continuation targets, not proof of
   algorithmic superiority on a common policy-value estimand.
2. **Operational gate audit:** candidate contrasts are separately passed
   through the existing decision and safety rules. Candidate-owned held-out
   outcome calibration is unavailable, so this gate cannot recommend; it does
   not borrow the legacy calibration. Stage 0 is unavailable operationally.
   Serving's published actions and safety/feasibility checks remain intact.
3. **Not measured:** complete-system policy value with safety-filtered future
   actions and clinician fallback. No end-to-end qualification is claimed.

Shared ingestion happens before either model is evaluated. An ingestion
failure stays in both denominators. A downstream serving failure does not
erase candidate features or silently replace its missing matched reference
with the optimal reference. Raw bootstrap draws and failure causes are saved.

### Required qualification gates

Every expected worker/assessment reference must be present and finite, with
3.5 times its Monte Carlo SE <= 0.002. Every scheduled method-level integration
audit must be present and finite, with contrast change <= 0.001. Neither an
empty audit set nor a pooled maximum from only the successful methods passes.

`raw_predictions` records the original D1-D8 arithmetic. If any required
numerical check fails or is missing, official predictions are null and
qualification is **inconclusive**, regardless of observed coverage. Fixture
runs cannot qualify as study evidence. If numerical checks and D1/D4/D7 pass,
the strongest verdict is `passed_estimator_screen`; `whole_pipeline_qualified`
and `clinical_release` remain false. D8 is null when no statistical
recommendations are made. Recommendation and abstention denominators are
reported, and no iid patient-level conditional error interval is asserted.

No numerical budget is enlarged after seeing coverage. An inconclusive result
requires a separately documented numerical diagnosis, not post-hoc promotion.
Shared numerical and regression tests must pass before the full run. Run from
a frozen source snapshot and retain its source/protocol manifest; do not alter
serving while the run proceeds. See `EVALUATION_INTEGRITY_20261012.md`.

---

## Superseded v1 draft, retained for provenance (not the execution protocol)

Written before any outcome of this study was generated. It is step 3 of the
next steps in `POLICY_REUSE_REPLICATION_RESULTS_20261012.md`. Research only:
the serving process, its defaults and outputs are unchanged, nothing is
promoted, and confirmation block 203010081, clinical decisions and the email
are untouched. Changing what serving uses needs the user's sign-off and the
open clinical decisions (`docs/OPEN_CLINICAL_DECISIONS.md`).

## Question

Each component of the integrated pipeline has been qualified on a fixed panel
of 12 baseline profiles. Does the whole pipeline, run as it would be deployed,
hold its intervals on assessment patients drawn from the same world? And how
does it compare with the serving path, whose stage-1 intervals cover the
family for about half of patients (`docs/COVERAGE_DIAGNOSIS.md`)?

## Pipelines

- **Candidate** (`feedback/deployment_pipeline.py`): one cohort of N=800. The
  continuation policy is learned on it (pooled Q-learning, frozen greedy
  snapshot; the `same_data` design). Integrated continuation models are fitted
  on the same cohort with target-only retention, in three variants:
  `integrated_complete` (complete follow-up), `integrated_retained_full`
  (stage-pooled logistic retention, the qualified model) and
  `integrated_retained_stage` (stage-intercept retention). Prior-TNF transitions
  come from `prior_tnf_after`. B=40 cohort resamples with the policy held
  fixed, t(39) at the per-pair Bonferroni level for 15 pairs, and all three
  decisions: stage 0 by 512 joint paths, stages 1-2 by the nested rule.
- **Serving**: the actual orchestrator, refitted in the worker on the
  **same** cohort. As deployed, it trains on its training split and keeps the
  rest for selection and calibration. Its served simultaneous pair intervals
  and recommendation are recorded. Serving has no stage-0 service.

## Assessment

For each dataset, a fresh pool of trajectories is generated from the same world.
In generation order, the first 8 provide stage-0 profiles (baseline features).
The next 8 that reach stage 1 are exported through stage 1, and the next 8 that
complete three stages are exported through stage 2. Selection never looks at
outcomes after the assessed decision. Stage-1 and stage-2 features come from
ingesting the bundle, and both pipelines use the same features. An item that
fails ingestion stays in both pipelines' denominators as non-covering.

## References

- **Candidate:** each contrast against its own frozen learned policy's
  continuation (8,000 paired draws; stage 2 exact).
- **Serving:** against the optimal continuation, as in every earlier serving
  diagnostic, **and** against its own frozen greedy `Q-Pooled` continuation.
  The second separates estimand mismatch from interval failure.
- At stage 2 no continuation is involved and all references coincide (exact).
- The candidate is also scored against the optimal continuation at stages 1-2,
  descriptively only.

## Worlds and size

`baseline`, `stage_shift` (dropout log-odds -0.7 after stage 0, +0.7 after
stage 1) and `group_violation` (arm- and response-dependent deviations).
Worlds that change only an auxiliary source are identical to baseline for a
target-only pipeline and are not run. 40 datasets per world (seed block
205110091), 8 profiles per stage per dataset, 120 workers. The first 3 datasets
per world audit stage 0 at 4,096 paths.

Coverage is the share of a dataset's 8 profiles at a stage whose whole family
holds the reference. It is averaged over datasets, with dataset-level MCSE
(about 1-1.5 points near 95%). This is a screen, not a confirmation.

## Predictions frozen before the run

1. **D1:** in baseline, candidate family coverage >= 93% at every stage for
   `integrated_complete` and `integrated_retained_full`.
2. **D2:** in baseline at stage 1, candidate complete-follow-up coverage
   exceeds serving's (optimal reference, complete follow-up) by >= 20 points,
   paired by dataset.
3. **D3:** in baseline at stage 1, serving's coverage against its own matched
   continuation (complete follow-up) is < 85%. Its undercoverage is then not
   estimand mismatch alone (invariant 89: the blip basis misses current ALT).
4. **D4:** in baseline at stage 2, candidate complete-follow-up coverage is
   >= 93% and at least serving's on the same exact reference.
5. **D5:** in `stage_shift`, `integrated_retained_full` falls below 90% at
   stage 0 or 1, while `integrated_retained_stage` holds >= 93% at both.
6. **D6:** in `group_violation`, `integrated_retained_full` holds >= 93% at
   every stage.
7. **D7:** `integrated_complete` holds >= 93% at every stage in every world.
8. **D8:** no candidate recommendation in baseline fails the 0.02 margin
   against its own reference.

## Decision rules fixed in advance

- **D1, D4 and D7 hold:** the single-cohort integrated pipeline is qualified end
  to end on assessment patients for the complete-follow-up target in these
  worlds. With D2, it is the leading research replacement for the served
  intervals. The next step would be a confirmation protocol (documents only)
  and the user's decision on dropout semantics (§5). No serving change follows
  from this study.
- **D5 holds:** a retained-benefit target, if chosen, needs stage-aware
  retention whenever dropout may vary by stage. **D5 fails because the stage
  model also undercovers:** no target-only retained model is robust to stage
  shift yet. **D5 fails because the full model holds:** stage shift of this size
  is tolerable.
- **D6 fails:** arm-dependent target dropout breaks the qualified retained
  model, which must be resolved before a retained target is served.
- **D1 or D7 fails at a stage:** assessment histories differ from the panel
  where it matters. Read the support and signed error at that stage before any
  further claim.
- **D3 fails:** serving's stage-1 undercoverage is mostly estimand mismatch. That
  redirects the serving diagnosis toward the continuation definition.
- Failed workers and unavailable intervals count as non-covering. Nothing is
  retried into success.

## Execution

`PYTHONPATH=src python3.11 -m treatmentrx.feedback.deployment_pipeline --output-dir <new-dir> --jobs 8`,
detached, from a worktree at the frozen commit. About 9 minutes per worker
under load, so about 2.5 hours with 8 jobs.
