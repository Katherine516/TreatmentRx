# Terminal ensemble revision: implementation and execution record

## Scope and preservation

The original 240-dataset independent study completed unchanged at
`artifacts/terminal_confirmation_20261017`, from frozen worktree
`/Users/dongli/.codex/worktrees/terminal-ensemble-pilot/TreatmentRx`.
Its source SHA-256 remains
`14edf7dafa37c208404881d32a20dab4578dfb3768870318710a7dea9a6d00b7`.
All source-file hashes were rechecked against its manifest after revision work.
Neither its seed plan nor its result records were edited. Serving is unchanged.

All 240 datasets completed without failures; numerical checks pass. The maximum
prespecified paired MCSE is 0.01578284, below 0.02. Checksum verification and
independent re-summarization from the original frozen worktree agree. The study
does not establish ensemble superiority over selected-single learning.

Evidence lineage: the earlier v1 pilot and interim v1 diagnosis motivated this
revision. Thus v1 results cannot validate v2. "Not tuning data" in the revision
protocol means that the ongoing v1 results were not used to adapt the frozen
revision schedule or parameters after launch; the revision has fresh evaluation
namespaces. The fixture prompted only a reporting fix, not a method change.

The revision source is separately frozen at
`artifacts/terminal_revision_20261017/source`, SHA-256
`25285b10cc31f79f25d3cc72868cafee6214372daf82074540981d0720533108`.
This is a checksummed source copy, not a new Git commit; existing user changes
and the Git index were preserved. The revision protocol is separately hashed
in each study manifest. Numerical packages remain pinned and optional.

## Implemented priorities

1. **Headroom diagnostic:** fit only observed-data policies; use 8,000 separate
   simulated patients to select a diagnostic candidate and 4,000 different
   patients to assess it. Compare best simulated single, best original voting
   candidate and best expanded voting candidate. This is not an exact upper bound
   and no oracle information enters any fitted method.
2. **Stable global ensemble:** exact deduplication over all binary proposal
   patterns, both tie rules, two five-fold partitions, patient-paired score
   penalties, saved raw scores/proposals and OOF-to-refit disagreement. Original
   voting and selected-single algorithms remain explicit controls. The empirical
   score penalty has no confidence-interval or clinical-safety interpretation.
3. **Backward continuation alignment:** shared, pooled, stage-specific and forest
   regressions target the same learned future ensemble. Disjoint core, anchor and
   four stage-selection samples prevent current validation outcomes entering
   future-policy learning. Vote and treatment-contrast combinations each produce
   one action; validation patients are not silently reused for final refitting.
4. **Stress scenarios and sizing:** all six original worlds are unchanged; new
   stage-specialist and region-specialist scenarios, N=500/1,000/2,000, separate
   random streams, paired policy comparisons, numerical checks and approximate
   replication requirements for a fictional 0.01-unit benefit difference.
5. **Frozen follow-through:** 32 development datasets, 32 sample-size sensitivity
   datasets, then 160 independent datasets. Regularized global voting is the
   prespecified primary revision. Numerical failures stop later phases; negative
   treatment-value differences do not trigger tuning or optional extension.

Code: `estimation/terminal_revision.py`, `simulation/terminal_revision.py`,
`feedback/terminal_revision.py`, and `scripts/terminal_revision_pipeline.py`.
The only change to the original estimator module is a lazy forest factory for
the revision; the original fit function and its behavior are unchanged.

## Validation completed before the study launch

- 27 revision tests passed, including exact agreement of the legacy comparator
  with the original algorithm, stochastic action-tree/rollout equality, both tie
  rules, no oracle access in training, disjoint continuation validation, terminal
  outcome counting, failure denominators and explicit independent-run approval.
- 33 existing terminal tests and four original follow-through tests passed.
- 23 documentation/dependency tests passed after the count was updated to 1,375.
- The complete 1,375-test repository suite was not rerun at this checkpoint.
- The existing six-layer CLI audit ran successfully; its validation gate remains
  closed and retraining is not authorized. These are the historical RA checks,
  not independent validation of the new terminal-outcome research method.
- A full-size fixture completed its model fitting and reference checks. Its
  single-replication power report initially failed because an SD is unavailable.
  That reporting bug was fixed, tested, and returns `null` rather than inventing
  precision. The original fixture records remain intact under
  `artifacts/terminal_revision_fixture_20261017`; that first coordinator run was
  not a fully completed/checksummed study and is not confirmation evidence.

In that one fixture, global voting and regularized voting matched the selected
single; backward vote/contrast differences were -0.27535/-0.24783. The original
voting-class headroom diagnostic found no improvement. This isolated diagnostic
is not a basis for choosing the primary method or claiming general inferiority.

## Execution and completed results

The one-shot process was launched from the frozen revision source, initially
with two workers and numerical threads limited to one per worker. After v1
finished and all 32 revision development datasets completed, the revision runner
was checkpoint-resumed with six workers. All 34 then-completed worker records
(32 development, two sensitivity) were hash-checked before resumption; none were
changed or discarded. Two active worker executions were interrupted and unsaved
work could be recomputed with the same planned seeds. This is an operational
restart, not an estimator-fit failure or a data-dependent exclusion. The stale
lock was archived, not deleted. The methods, source, environments and statistical
plan were unchanged. `worker_restart_01.json` and `resume_launch_01.json` retain
the interruption and launch evidence under the revision artifact root.
Original launch provenance is in
`artifacts/terminal_revision_20261017/launch.json`; the locked study sequence is
`artifacts/terminal_revision_20261017/study/locked_plan.json`.

- Status: `artifacts/terminal_revision_20261017/study/status.json`
- Progress logs: `artifacts/terminal_revision_20261017/pipeline.log` and
  `artifacts/terminal_revision_20261017/pipeline-resume-01.log`
- Per-phase stores: `study/development`, `study/sensitivity`, `study/independent`
- Per-phase reports appear only after that phase is complete and re-summarized.
- Each complete store includes compressed patient audits, worker records, a
  manifest, summary, planning requirements and checksum inventory.

Verified on 2026-10-18: development and sensitivity are complete (32 datasets
each), and the independent phase is complete (160 datasets). All 224 planned
datasets completed without failures and pass numerical checks. All three stores
were checksum-verified and independently re-summarized; their source, numerical
environment and protocol hash match the frozen implementation. All 34 records
completed before the operational restart retain their original hashes.

The full repository suite completed successfully: 1,375 tests in 2,117.766
seconds, ending `OK`. The original full log is preserved as
`artifacts/terminal_revision_20261017/full_regression_20261017.log`. The earlier
prelaunch test record above remains historical; the full suite includes those
focused tests. No further model fitting or source changes were needed to verify
these results.

The primary regularized global vote does not establish superiority over selected
single. Backward contrast gains +0.09322 (MCSE 0.01314) in the stage-specialist
world, with losses in the other seven worlds. See
`TERMINAL_ENSEMBLE_REVISION_RESULTS_20261017.md` for the complete evaluation,
precision limits and next controlled ablations.

Do not describe launched work as completed, fixture results as independent
evidence, stage-wise conditional scores as complete-policy values, or a
numerically qualified simulation as clinical validation. Full results and their
limitations must be assessed before recommending another model revision.
