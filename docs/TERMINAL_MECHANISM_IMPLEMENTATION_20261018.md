# Terminal mechanism and complete-policy selection implementation

Implemented in the priority order recommended by the completed revision review.
This is a synthetic, opt-in research branch. No clinical serving behavior, legacy
RA estimator, completed study result or old frozen source snapshot is changed.

## 1. Separate the sources of backward-learning error

`src/treatmentrx/estimation/terminal_mechanism.py` adds matched-core controls and
a continuation-nuisance variant. Every original base learner is fit on N=1,000
and on the exact 50% core used by backward learning. A fixed nonlinear learner
inside the backward recursion must reproduce the same-core nonlinear Q learner.
The legacy variant reproduces the previous backward-contrast algorithm.

The rich variant replaces the linear-prognostic nonlinear-blip continuation
nuisance with action-specific regression on the nonlinear feature basis and
current biomarker. Its candidate blip library and regularization settings are
unchanged. This is one nuisance-family change, affecting both augmentation and
recursive propagation; it does not separately identify these two mechanisms.

For the diagnostic, both nuisance families evaluate the same frozen learned
legacy suffix. At stage 3, action values are exact. At earlier stages, conditional
simulation retains stochastic transitions and all biomarker innovations in future
histories. A known-zero-mean noise control variate reduces reference variance
without replacing the actual future decision histories with their means.
An analytic threshold-policy test verifies this distinction.

## 2. Improve patient reuse and tune global regularization honestly

Three complete rich backward policies rotate patients through the disjoint core,
anchor and stage-selection blocks. Every patient reaches a fitting core at least
once. Their action-majority aggregate is a new complete policy; the component
validation results are not reused as an unbiased evaluation of the aggregate.
The regression core remains approximately half the cohort in each component.

Global voting candidates use penalties 0, 0.5 and 1. Selection among them happens
inside the same whole-procedure validation used for the other candidate methods.
The present implementation uses three inner folds and one partition; it does not
silently reuse the previous five-fold, two-repeat results as matched controls.

## 3. Select entire procedures, not incompatible intermediate scores

The candidate procedures are selected single, three global-vote penalties, legacy
backward contrast, rich backward contrast and the rotated rich-policy aggregate.
Three outer patient folds refit each entire procedure using only the outer
training patients. Policy-specific fitted evaluation and sequential augmentation
score each procedure on the outer held-out patients.

The primary selector maximizes the mean paired gain over selected-single minus
one empirical paired-score standard error. The unpenalized selector is a
prespecified control. This standard error is a regularization heuristic, not a
valid post-selection confidence interval. Outer scores train the selector; they
are not independent final evidence of its performance.

All candidate procedures are refit on full N. The exact procedure chosen by the
outer selector is then assessed on separate simulated patients. The metalearner
may choose selected-single: this is an allowed result, not a failed fit.

## 4. Freeze and independently evaluate

The prospective protocol is
[TERMINAL_MECHANISM_PROTOCOL_20261018.md](TERMINAL_MECHANISM_PROTOCOL_20261018.md).
It schedules 32 mechanism, 16 development and 80 independent datasets. All eight
worlds are retained, with N=1,000 and 3,000 paired assessment patients per fit.
The final screen has ten datasets per world and is not a powered paper trial.
No method tuning is allowed after the scheduled results are observed.

Source snapshot:
`artifacts/terminal_mechanism_20261018/source`.

Source identity:
`ead1a84e20410e9a63a6e72e7053732b1f03eecd55238bc445c78377116398a9`.

The study runner in `src/treatmentrx/feedback/terminal_mechanism.py` records:

- Separate fixture, mechanism, development and independent seed namespaces.
- Configuration, environment, source and protocol hashes.
- The original and previous-revision independent-store hashes.
- Every planned worker, including failures, without automatic failed-fit retries.
- Compressed patient-level fold, selection-score and weight audits.
- Immutable completed-worker records, resumable incomplete runs, checksums and
  independent re-summarization.
- Phase gates: a failed worker or numerical check blocks the next phase.

The two full-size implementation fixtures and all 105 focused tests passed
before launch. The complete regression suite for this unchanged source also
passed: 1,393 tests in 1,228.441 seconds. Its log and machine-readable record are
`artifacts/terminal_mechanism_20261018/full_regression.log` and
`full_regression.json`, separate from the prior 1,375-test result.

## Reproduction and inspection

Do not rerun completed studies simply to inspect results. The executable source
must match the frozen manifest. The initial blocked invocation is recorded in
`artifacts/terminal_mechanism_20261018/execution.json`; the amended study's completed
resume invocation is in `reference_repair_resume_execution.json` under that root.
To verify the completed study from its snapshot:

```bash
cd artifacts/terminal_mechanism_20261018/source
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 -c 'from treatmentrx.feedback.terminal_mechanism import verify; from pathlib import Path; root=Path("../study"); print({p: verify(root/p)["numerical_pass"] for p in ("mechanism", "development", "independent")})'
```

`scripts/analyze_terminal_mechanism.py` performs descriptive post-run analysis
without refitting or selecting a policy. It distinguishes apparent outer-score
gains from independent full-refit gains. Its assessment-sample maxima are
explicitly exploratory and optimistically selected, not validated oracle values.

All scheduled phases are complete. The results and remaining priorities are in
[TERMINAL_MECHANISM_RESULTS_20261018.md](TERMINAL_MECHANISM_RESULTS_20261018.md).
Future methods motivated by these results require a new frozen protocol and
fresh evaluation seeds.

## Reference-only amendment

The initial mechanism phase found conditional-reference Monte Carlo errors above
the 0.03 threshold. The original store and threshold are preserved. The separate
[precision amendment](TERMINAL_MECHANISM_REFERENCE_AMENDMENT_20261018.md) uses
16,384 reference draws and a new `study_reference_precision_v2` output namespace,
without changing estimator source or reserved later-phase seeds. The coordinator
is `scripts/terminal_mechanism_reference_repair.py`; its frozen copy and amendment
are included in the source snapshot. `matched_repair.json` must certify exact
equality of policy values and fitted-policy audit hashes before later phases run.
The inspection command above applies to the amended root after replacing
`../study` with `../study_reference_precision_v2`. The initial store remains a
record of a blocked numerical gate, not a successful final study.

## Completion and checkpoint recovery

The amended study completed 32 mechanism, 16 development and 80 independent
datasets with zero recorded fit failures and passing numerical checks. After an
operational interruption, the coordinator and workers were confirmed absent; its
stale lock was moved outside the store, and 248 existing files were hashed.
Resumption computed only the eight unfinished independent records, preserving
all 72 completed records and their audits exactly. The recovery record is
`artifacts/terminal_mechanism_20261018/recovery_20261018.json` and final verification
is `final_verification.json` under the same root. No source, settings, seed block
or completed result was changed for recovery.
