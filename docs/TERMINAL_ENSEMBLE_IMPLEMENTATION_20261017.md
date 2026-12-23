# Terminal-outcome ensemble: implementation and execution record

Date: 2026-10-17. Research only. Clinical gates remain closed.

## Priority status

| Priority | Implementation | Execution status |
| --- | --- | --- |
| P0: scientific target | Versioned B24 target, five observations/four decisions, no death/dropout | Complete |
| P1: simulator/reference | Six fictional worlds, exact finite-state optimal recursion and independent checks | Complete; two- and three-action smoke runs pass |
| P2: library | Seven shared/unshared/pooled/nonlinear/random-forest Q candidates | Complete for the initial library |
| P3: ensemble | 103 global simplex candidates, patient-level OOF sequential value, policy-specific continuation evaluation | Complete; no clinical authorization |
| P4: pilot | N=1,000, 20 datasets per world, six worlds, 4,000 independent evaluation patients per dataset | Complete: 120/120; zero failures; numerical checks pass |
| P5: independent evaluation | Pilot-based precision sizing, separate seeds, locked plan, checksums and independent re-summarization | Running: 240 fresh datasets, after pilot and test verification |
| P6: real-data feasibility | Endpoint, timing, causal assumptions, support, missingness and governance checklist | Documented; no real cohort or external review available |

The completed findings are in `TERMINAL_ENSEMBLE_PILOT_RESULTS_20261017.md`.
Learned voting does not clearly outperform selecting one learner in any world.
The independent study is running on 240 new datasets after source-matched
regression verification; its live status is linked below.

Sequential dWOLS is deliberately not relabeled as a terminal-target learner.
Stage-specific ensemble weights and patient-specific weighting remain extensions.
The initial implementation does not claim uniform superiority or clinical validity.

## Files and entry points

- `src/treatmentrx/simulation/terminal_benefit.py`: data contract, generation,
  optimal reference and independent paired intervention rollouts.
- `src/treatmentrx/estimation/terminal_ensemble.py`: observed-data fitting,
  shared/pooled fixed-point convergence checks, voting and cross-fitted evaluation.
- `src/treatmentrx/feedback/terminal_study.py`: durable workers, manifests,
  summaries, failure denominators, source/environment checks and sample sizing.
- `scripts/terminal_followthrough.py`: one-shot ordered pilot verification and
  independent evaluation. It cannot promote a clinical gate.
- `scripts/validate_terminal_snapshot.py`: frozen full regression suite plus
  final focused tests, with source-matched validation evidence.
- `docs/TERMINAL_ENSEMBLE_PROTOCOL_20261017.md`: scientific and numerical protocol.
- `docs/TERMINAL_REAL_DATA_FEASIBILITY.md`: later real-data review requirements.

The serving data, decision, safety, agent, service and training modules were not
changed. Optional numpy/sklearn imports are confined to the opt-in research
estimator and remain lazy. The core retains `dependencies = []`.

## Frozen execution

- Commit: `947030d51c2ce1719f587d7bf49972cef44c230c`.
- Worktree: `/Users/dongli/.codex/worktrees/terminal-ensemble-pilot/TreatmentRx`.
- Study source fingerprint: `14edf7dafa37c208404881d32a20dab4578dfb3768870318710a7dea9a6d00b7`.
- Python 3.9.7; numpy 1.26.4; scipy 1.13.1; scikit-learn 1.6.1;
  joblib 1.5.3; threadpoolctl 3.6.0. Existing local packages were reused.
- BLAS/OMP threads: one per worker. Study workers: four.
- Main branch and index were not changed; a separate commit object/worktree
  preserves the source snapshot, including pre-existing repository changes.

Live generated records (not tracked by Git):

- `artifacts/terminal_implementation_20261017/pipeline_status.json`.
- `artifacts/terminal_implementation_20261017/validation_progress.json` and
  `validation.json` when completed.
- `artifacts/terminal_pilot_20261017/workers/`, `manifest.json` and, on completion,
  `summary.json` and `checksums.json`.
- `artifacts/terminal_implementation_20261017/confirmation_plan.json` after
  verified pilot completion and precision sizing.
- `artifacts/terminal_confirmation_20261017/` when independent evaluation begins.
- `artifacts/terminal_implementation_20261017/INDEPENDENT_RESULTS.md` when complete.

The coordinator verifies every worker checksum, independently recomputes the
summary, requires passing source-matched tests, and enforces a 2,000-dataset local
workload cap. Sizing targets paired Monte Carlo SE 0.02, not superiority power.
It reports achieved precision and does not silently add datasets after viewing
independent results. Missing/failed evidence blocks progression.

## Verification and limits

The 33 terminal tests and four coordinator tests pass. A separate Python 3.11
run verifies the dependency-free portion; optional learner tests are explicitly
skipped there because the extras are absent. Three two-action smoke datasets and
one three-action smoke dataset complete with numerical checks passing. The
clinical serving audit completes with its validation gate still closed.

The initial full suite ran 1,341 tests: 1,340 passed and the sole failure was the
test-count assertion (the process had cached the earlier test discovery while
new tests were being added). The final fresh runs cover all 37 terminal/coordinator
tests and the 23 documentation tests, including the corrected discovery count of
1,348. A redundant frozen full-suite retry was stopped; its partial log is retained
and is not counted as a pass. The source-matched `validation.json` records this
full-regression-plus-focused-rerun verification, rather than claiming that the
initial full run was failure-free.

These worlds have continuous biomarker noise but finite baseline/dynamic state
and an affine biomarker transition. They are a correctness/development benchmark,
not a realistic disease model. Shared instantaneous treatment effects do not
imply that every stage's full terminal Q-function is exactly linear/shared.
The weight search is finite, not a global continuous optimizer. No individual
confidence interval, post-selection OOF interval, or clinical superiority is
claimed. Fitted policies are evaluated independently; simulation does not certify
real-data identification, patient safety or clinician fallback value.
