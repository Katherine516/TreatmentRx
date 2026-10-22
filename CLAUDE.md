# CLAUDE.md

TreatmentRx: a research-stage clinical decision-support framework with a legacy
RA prototype and a generic sequential-policy research engine. New application
development is breast-focused; no breast treatment workflow is registered.
See `docs/BREAST_FOCUS_PROTOCOL_20261020.md`. **Research scaffolding, not a
medical device.** Nothing here is clinically validated; the synthetic cohort is a
test fixture, not evidence.

## Project language

Keep project-authored documentation, Markdown files, reports, code comments, and
user-facing messages in English unless the user explicitly requests otherwise.
Preserve filenames, identifiers, numerical results, links, and source data when
translating prose; do not translate raw data or quoted source material in place.

## Commands

```bash
PYTHONPATH=src python3 -m unittest discover -s tests    # 1518 tests, optional research tests need terminal-research extras
PYTHONPATH=src python3 -m treatmentrx.cli demo          # one patient end to end
PYTHONPATH=src python3 -m treatmentrx.cli evaluate      # estimator scorecard
PYTHONPATH=src python3 -m treatmentrx.cli regimens      # synthetic dose-aware study + HTML case; research-only
PYTHONPATH=src python3 -m treatmentrx.cli stability     # k-fold + seed sweep (~10s)
PYTHONPATH=src python3 -m treatmentrx.cli inference     # sandwich vs bootstrap (~35s)
PYTHONPATH=src python3 -m treatmentrx.cli audit         # layer-by-layer evaluation (~5s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage      # do the 95% intervals cover? (~76s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage --candidate-set  # does the set hold the best arm? (~40s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage --multiplicity   # what the all-pairs correction costs (~60s)
PYTHONPATH=src python3 -m treatmentrx.cli coverage --stages         # coverage at every stage, not only terminal (~40s)
PYTHONPATH=src python3 -m treatmentrx.cli misspecification  # estimator robustness (~15s)
PYTHONPATH=src python3 -m treatmentrx.cli misspecification --omitted-modifier  # blip basis too small (~4m)
PYTHONPATH=src python3 -m treatmentrx.cli misspecification --extra-modifier    # blip basis too big (~40s)
PYTHONPATH=src python3 -m treatmentrx.cli power          # data needed vs abstention (~85s, 4 cohort draws per size)
PYTHONPATH=src python3 -m treatmentrx.cli subgroups      # who does it abstain on? (~4s)
PYTHONPATH=src python3 -m treatmentrx.cli transfer       # fit at site A, score at site B (~50s)
PYTHONPATH=src python3 -m treatmentrx.cli specification  # is the blip basis missing a modifier? (~3s)
PYTHONPATH=src python3 -m treatmentrx.feedback.decision_surface   # what each decision rule costs (~4m)
PYTHONPATH=src python3 -m treatmentrx.feedback.ensemble_agreement  # do the two serving members converge? (~6m)
PYTHONPATH=src python3 -m treatmentrx.feedback.nuisance_headroom   # what could a better propensity buy? (~3m)
PYTHONPATH=src python3 -m treatmentrx.cli serve           # HTTP on 127.0.0.1:8371, stdlib only
```

```bash
curl -s localhost:8371/model | python3 -m json.tool          # what it was fit on, what it won't say
curl -s -XPOST localhost:8371/recommend -d @bundle.json      # a FHIR bundle in, a Recommendation out
```

Research studies are opt-in and never on the serving path. Each has a protocol
and results document in `docs/`; `docs/RESEARCH_STATUS.md` says what each does
not establish.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.pipeline_validation     # refit the whole workflow; all-pair coverage against three references (~3m)
PYTHONPATH=src python3 -m treatmentrx.feedback.coverage_diagnosis      # one suspected cause of undercoverage per variant (~25m with 8 jobs)
PYTHONPATH=src python3 -m treatmentrx.feedback.matched_continuation_study --output-dir artifacts/matched-continuation-v1
# independent frozen-policy targets, bounded terminal models and durable bootstrap records
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_inference --output-dir artifacts/terminal-inference-v1
# terminal-stage interval diagnosis: oracle SD, B=40/80/400, t(B-1), sandwich (~25m with 12 jobs)
PYTHONPATH=src python3 -m treatmentrx.feedback.stage_inference --output-dir artifacts/stage-inference-v1
# stage-1 diagnosis, fixed frozen policy, B=200 t(199) vs oracle SD (~4h on 3.9; run detached)
PYTHONPATH=src python3 -m treatmentrx.feedback.support_sizing --output-dir artifacts/support-sizing-v1
# terminal coverage vs per-arm stage-2 support, five entry sizes (~70m)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.transport_calibration --output-dir artifacts/transport-v1
# auxiliary retention transport: constant, slope and arm-only source shifts; B=40 t(39)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.transport_diagnostic --output-dir artifacts/transport-diagnostic-v1
# size/power of the arm-level transport score test (source error carried) (~3m)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.arm_calibration --output-dir artifacts/arm-calibration-v1
# arm-aware calibration and a re-gated estimator, judged on contrast coverage (~1h)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_variation --output-dir artifacts/policy-variation-v1
# stage-1 coverage across ten learned policies (~30m)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.stage_zero_inference --output-dir artifacts/stage-zero-v1
# stage-0 diagnosis: joint-path rule in every draw, B=40 t(39) vs oracle SD (~50m with compiled paths)
PYTHONPATH=src python3.11 -m treatmentrx.feedback.policy_reuse --output-dir artifacts/policy-reuse-v1
# one cohort: policy on the same data, a random half, or an independent cohort (~2h)
# add --version policy-reuse-v2 for the N=800 stage-1 replication with the empty-cell fallback (~1.5h)
# or --version policy-reuse-v3 for stage-0 reuse, independent vs same_data, prior-TNF rule (~2h)
# Long studies: run with python3.11 (bit-identical to 3.9; never 3.12+, whose float sum()
# differs), detached from the session, from a worktree at the frozen commit.
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing --output-dir artifacts/terminal-sharing-dev-v1 --jobs 8
# kappa x omitted-modifier x N phase diagram of stage pooling; exact values, no rollout error (~5m)
PYTHONPATH=src python3 -m treatmentrx.feedback.target_alignment        # stage-specific target diagnostics; feedback only
PYTHONPATH=src python3 -m treatmentrx.feedback.priority_study          # reference bridges, paired selection, support stress worlds, sizing
PYTHONPATH=src python3 -m treatmentrx.feedback.benefit_stability       # assignment stabilisation and augmented continuation
PYTHONPATH=src python3 -m treatmentrx.feedback.patient_benefit_study   # three-stage fictional patient-benefit world
PYTHONPATH=src python3 -m treatmentrx.feedback.oncology_readiness --profile breast_hr_positive_her2_negative_metastatic
#   draft oncology data contract; registers nothing
PYTHONPATH=src python3 -m treatmentrx.feedback.contrast_revision       # dose-contrast selection
PYTHONPATH=src python3 -m treatmentrx.feedback.profile_audit_sizing    # prospective audit sizing
PYTHONPATH=src python3 -m treatmentrx.feedback.switching_revision      # boundary-aware continuation
PYTHONPATH=src python3 -m treatmentrx.feedback.assignment_profiles     # assignment ridge/temperature and profile checks
PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_stability    # partial-pooling stabilisation ablation
PYTHONPATH=src python3 -m treatmentrx.feedback.sequential_revision     # continuation redesign diagnostic
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_v3          # prespecified v3 uncertainty study
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_revision    # v2 diagnostic comparison
PYTHONPATH=src python3 -m treatmentrx.feedback.uncertainty_validation  # uncertainty milestone
```

## Current status

- **2026-10-20 breast-focused preparation.** New clinical application work is
  breast-focused, with no serving changes or breast disease registration. The
  review checklist, source matrix, research-only decision audit and fictional
  one-decision fixture are documented in `docs/BREAST_FOCUS_PROTOCOL_20261020.md`.
  All 80 development datasets complete; voting matches selected-single in 78/80,
  and one weak-support refit loses value. No efficacy or superiority claim.
  All 1,489 tests pass. Twelve clinical choices and three reviewer records are
  pending, and no eligible longitudinal cohort exists. Generic continuation
  precision remains unresolved. See `docs/BREAST_FOCUS_IMPLEMENTATION_RESULTS_20261020.md`.

- **2026-10-20 stage-score / outer-training-size diagnosis.** The ordered
  follow-up in `docs/TERMINAL_STAGE_FOLD_PROTOCOL_20261020.md` adds observational
  spline-score traces, own-policy conditional controls, exact terminal nuisance
  substitution, and a fresh paired K=3/K=5 screen. All four development cohorts
  complete with passing whole-policy reference/audit checks. Five folds are
  not uniformly better: mean selected gains are +0.02259 (K=3) / -0.00296 (K=5)
  in this small two-world screen. Early conditional-reference precision remains
  insufficient in all eight probes; no strong early-stage attribution or
  default promotion. All 1,461 tests pass; 3,229 files across seven prior roots
  remain unchanged. Next: bounded validated feature reuse, tighter conditional
  references, then reviewed objective/loss tradeoffs and a fresh broader pilot.
  See `docs/TERMINAL_STAGE_FOLD_RESULTS_20261020.md`. Serving is unchanged.

- **2026-10-19 repeated cross-fitting / persistent-role follow-up.** New opt-in
  modules score all patients honestly in two repeated three-fold splits and
  compare shuffled versus patient-ID-persistent internal backward-fit roles.
  Protocol: `docs/TERMINAL_CROSSFIT_ROLES_PROTOCOL_20261019.md`. All 16 cohorts
  complete without failed fits; numerical gates and raw reconstructions pass.
  Spline repeated-score RMSE falls to 0.06007/0.03789 for shuffled/persistent
  aggregates, but the primary selector retains selected-single in all 16.
  Persistent roles reduce action flips without reducing adverse value-change
  magnitude; no promotion. A separately recorded post-screen guard refuses
  sizing from the degenerate zero-gain pilot. All 1,442 current regression tests
  pass. Six completed study roots, 2,884 files, remain unchanged. Next: stage-
  resolved score diagnosis and a controlled outer-training-size-gap test.
  See `docs/TERMINAL_CROSSFIT_ROLES_RESULTS_20261019.md`. Serving is unchanged.

- **2026-10-19 backward stability and score precision.** Separate opt-in modules
  add three-fit backward policy aggregation and train-standardized, regularized
  fixed-policy continuation scoring. The new matched-size/seed screen is defined
  in `docs/TERMINAL_STABILITY_PRECISION_PROTOCOL_20261019.md`; its source and seed
  namespace are separate from all completed evaluations. No serving changes.
  All 8 diagnostic and 16 independent cohorts completed without failures; checks
  and raw-audit reconstructions pass. Observed seed/size absolute value changes
  fall 38.5%/64.1%, but negative size-change magnitude barely improves. Richer
  scoring reduces aggregate contrast RMSE 25.4%, without changing any independent
  selection: 3/16 switches, all negative gains, mean selected gain -0.00659.
  Aggregate mean gain over selected-single is -0.00055, not superiority.
  All 1,424 regression tests pass; 2,176 historical artifacts are unchanged.
  Results and next priorities: `docs/TERMINAL_STABILITY_PRECISION_RESULTS_20261019.md`.
  Next: honest full-patient scoring and a persistent-role refit ablation, not
  post hoc penalty tuning or default promotion.

- **2026-10-18 selection follow-up (completed 2026-10-19).** Exact outer-fold policies
  are now retained for separate score-error and full-refit diagnostics, with an
  independent randomized score audit and same-cohort seed sensitivity control.
  Repeated-patient scoring and a prespecified consensus selector are research
  candidates only. Protocol: `docs/TERMINAL_SELECTION_PROTOCOL_20261018.md`.
  Completed evaluations are immutable; new artifacts use a separate directory
  and seed namespace. All 16 diagnostic and 24 independent datasets completed
  without failures; numerical checks and all 40 raw-audit reconstructions pass.
  Consensus reduces harmful policy switches from 4/24 to 2/24 and improves the
  stage-specialist mean gain from -0.0447 to +0.0849, but still loses in two
  worlds. The two-SE rule has zero observed losses, with 22/24 anchor selections
  and a missed useful gain. Large backward-refit shifts remain. Full regression
  passed all 1,408 tests; no source or serving changes during evaluation.
  Results: `docs/TERMINAL_SELECTION_RESULTS_20261018.md`.
  No serving changes or superiority claim.

- **2026-10-18 mechanism and nested selection.** Matched-core controls, richer
  continuation nuisance regression, honest role rotation and nested selection
  among complete single/global/backward procedures are implemented. No serving
  changes. The initial reference precision gate blocked later phases; the
  separately recorded 16,384-draw repair passes all 32 mechanism datasets and
  preserves every policy value/audit hash. All phases are complete: 32 mechanism,
  16 development and 80 independent datasets, zero recorded fit failures. A
  stale-lock recovery resumed only eight missing runs and preserved all 72
  completed independent records. Checksums/re-summarization/source checks pass.
  All 105 focused tests and the full 1,393-test regression suite passed.
  Rotation gains +0.1092 (MCSE 0.0198) in stage specialists; the primary selector
  gains +0.0502 (0.0232), without established consistent superiority. Next:
  distinguish outer-score error from full-refit instability before adding models.
  See `docs/TERMINAL_MECHANISM_RESULTS_20261018.md` and the implementation record.

- **2026-10-17 ensemble revision.** The original independent evaluation remains
  frozen in its own worktree. Separate opt-in revision modules add exact vote
  deduplication, repeat-cross-fitted regularization, simulation-only headroom
  diagnostics and honest backward common-continuation vote/contrast learners.
  `docs/TERMINAL_ENSEMBLE_REVISION_PROTOCOL_20261017.md` fixes the primary method,
  data roles, fresh seed namespaces and staged evaluation. No serving changes.
  Verified on 2026-10-18: development 32/32, sensitivity 32/32 and independent
  160/160 complete with zero failures; source/environment/protocol and numerical
  checks pass. Full regression: 1,375 tests passed. Primary global voting does
  not establish superiority; backward contrast gains +0.0932 (MCSE 0.0131) in
  stage specialists but loses on average in the other seven worlds. Findings and
  controlled ablations: `docs/TERMINAL_ENSEMBLE_REVISION_RESULTS_20261017.md`.
  Preserve completed stores; future methods require fresh evaluation seeds.

- **2026-10-17 terminal-outcome research track.** Four decisions at months
  0/6/12/18, endpoint B24, no dropout/death, known sequential randomization.
  Seven candidate Q learners feed a global weighted vote trained on held-out
  sequential terminal value. Opt-in only; no serving imports or promotion.
  Protocol: `docs/TERMINAL_ENSEMBLE_PROTOCOL_20261017.md`. Run with
  `PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_study --help`.
  The optional `terminal-research` extra supplies pinned numerical/forest
  libraries; all core runtime dependencies remain empty. Historical notes below
  describe the separate RA studies, not the objective of this new track.
  The 120-dataset pilot completes without failures, but does not clearly beat
  selecting one learner. See `docs/TERMINAL_ENSEMBLE_PILOT_RESULTS_20261017.md`.
  The frozen independent evaluation completed 240/240 datasets, zero failures;
  numerical and planned precision checks pass, but superiority is not established.
  Results: `artifacts/terminal_implementation_20261017/INDEPENDENT_RESULTS.md`.

Research scaffolding; every clinical gate is closed. The per-study notes that
used to fill this section are in `docs/RESEARCH_STATUS.md`, and the defect record
is in `docs/INVARIANTS.md`.

- **2026-10-12 evaluation-integrity follow-up.** The completed 200-worker v3
  stage-zero store was recovered and independently re-summarised; same-data
  stage-zero coverage is 96.0% complete and 96.5% retained. Numerical checks
  pass. The old seed block was reachable from smoke fixtures, so this remains
  development evidence, not untouched confirmation. See
  `docs/POLICY_REUSE_STAGE_ZERO_RESULTS_20261012.md`.
  The v2 deployment screen now separates estimator potential from operational
  actions, requires complete numerical audits and reference precision, records
  raw bootstrap draws, and isolates serving errors from candidate ingestion.
  Candidate-owned held-out calibration is absent: operational actions remain
  REVIEW/BLOCKED, not borrowed from serving. Fixture seeds are separate;
  `docs/EVALUATION_INTEGRITY_20261012.md` records the fresh study block and scope.

- **Serving.** `Q-Pooled` and `dWOLS-Shared` are averaged only where they
  estimate the same thing, at the final visit. Before it, `Q-Pooled` decides
  alone and the exclusion is recorded on the audit event (invariant 87).
  `RECOMMEND` needs a singleton simultaneous candidate set and a smallest
  simultaneous lower bound above the care-goal threshold.
- **The served intervals undercover, and that is the open problem.** Refitting
  the whole workflow 20 times, the share of patients whose every arm-pair
  interval holds the reference is far below the nominal 95% for the family,
  at stage 1 especially, against either dropout target (invariant 87,
  `docs/COVERAGE_DIAGNOSIS.md`). Most of the serving model's stage-1 error
  tracks current ALT, which its blip basis cannot represent (invariant 89).
- **Abstention is high, not proof of safety**: the fresh 202810081 diagnostic
  block gives 117 recommendations among 800 assessments; 12 fail the legacy
  reference's minimum-benefit margin. This is not an integrated-target error
  rate or a measurement of clinician fallback.
- **Six decisions block the next study**, including what dropout means and what
  to do with comorbid problem lists: `docs/OPEN_CLINICAL_DECISIONS.md`.
- **Prior matched-policy research did not clear the inference gate.** The independent
  20-fit study completed 8,000 bootstrap refits. Bounded terminal regression
  reduced high-clamp RMSE by 38.4%, but complete-follow-up stage-1 family coverage
  remained 81.5%. See `docs/MATCHED_CONTINUATION_RESULTS_20261008.md`. The next
  focus at that checkpoint was conditional continuation regression; serving is unchanged and
  confirmation remains on hold. Professor email sending remains on hold too.
- **Conditional integration improves accuracy, with incomplete inference.** The
  new 20-fit screen reduced stage-1 RMSE by 63.7% / 66.2% for complete / retained
  targets, but operational family coverage was 85.5% / 82.5%. See
  `docs/AGENT_LAYER_STATE_CONDITIONAL_INTEGRATION_20261008.md`. Next: shared
  terminal EM convergence, action-history support and fresh calibration. Serving
  and clinical gates are unchanged; available-interval coverage is not the
  operational denominator.
- **Fresh paired stability screen completed.** The opt-in likelihood solver
  resolves both historical EM failures, but the affected cells contain only one
  independent patient and remain regularization-sensitive. At N=800, all 2,880
  baseline bootstrap fits complete; integrated stage-1 coverage is 95.0% complete
  and 81.7% retained. Coarse stage-0 stress integration misses its precision
  budget. See `docs/CONTINUATION_STABILITY_RESULTS_20261008.md`; next priority is
  retained-benefit inference and local identification, not serving promotion.
- **Retention estimation contributes to retained-benefit error.** A pre-registered fresh
  20-triple test: substituting true P(return) cuts retained stage-1 RMSE 45%,
  half-width 0.051 to 0.032, and doubles recommendations (15 to 32/100); a
  logistic link modestly improves accuracy and raises coverage with wider
  intervals. Oracle substitution removes bias and sampling error together; it
  does not isolate precision. Next: retention precision, judged on RMSE and width as well as coverage. See
  `docs/RETENTION_DIAGNOSIS_20261008.md`.
- **Retention precision follow-up completed.** Fresh 20-dataset comparison:
  synthetic grouping cuts stage-1 value RMSE 34.9% versus full logistic;
  independent retention N=3,200 versus N=800 cuts it 28.3% and narrows intervals
  26.7%. All 11,200 candidate bootstrap evaluations complete. Grouped/large-cohort
  stage-1 coverage is 95%/93%, while common terminal coverage is 92%; no release
  claim follows. See `docs/RETENTION_PRECISION_REVIEW_RESULTS_20261008.md`.
  Next: grouping/transport robustness, clinical dropout semantics, then local
  support and stage 0. Grouping is synthetic only; serving remains unchanged.
- **Figures in `docs/INVARIANTS.md` are historical**: each describes the rules
  when it was measured. Check its recorded protocol and artifact before quoting
  it; do not repeat completed experiments solely to recover their results.
- **Retention robustness is not established.** The five-world screen completes
  40 datasets and 11,200 candidate bootstrap evaluations. Hard grouping covers
  only 8.3% under violated grouping; stage-pooled full logistic covers 70.8%
  under stage shift. Incompatible auxiliary follow-up covers 79.2% despite
  precision gains. Joint-path stage-zero checks pass on eight fresh and 12
  historical target/profiles, but sparse cells remain. See
  `docs/RETENTION_ROBUSTNESS_RESULTS_20261008.md`. Next: stage conditioning and
  target-population auxiliary calibration; no hard-group promotion, serving
  change or confirmation. Clinical decisions and email remain on hold.
- **2026-10-09 stage/transport follow-up is complete.** New stage-aware models,
  target-logit calibration and separate observation-weight ablation complete
  24 datasets and 7,680 candidate bootstrap evaluations without failures. In
  changed auxiliary follow-up, target N=800 calibration reduces value RMSE
  32.4% and improves observed coverage from 66.7% to 95.8%. The stage model's
  accuracy prediction fails: stage-shift value RMSE worsens 9.3% despite wider
  intervals and greater coverage. Small-calibration width prediction also
  fails. Terminal family coverage remains 83.3–91.7% across worlds with the
  shared backbone. See `docs/STAGE_RETENTION_RESULTS_20261009.md`. Next:
  terminal interval-tail/bootstrap diagnosis, retention event-support and
  transport validation, then whole-horizon inference. No promotion. The frozen
  run's misleading equal-spacing identifier has a documented metadata erratum;
  the current identifier correctly states variable visit intervals.
- **Terminal undercoverage is diagnosed** (`docs/TERMINAL_INFERENCE_RESULTS_20261009.md`).
  At N=800 the terminal fit is unbiased and its B=400 bootstrap covers 95.3%;
  B=40 with z covers 92.5%, so the v5/v6 terminal gap is bootstrap Monte Carlo
  noise, fixed by t(B-1) (95.5%). At N=400 the SE itself varies too much
  (B=400 92.1%), plausibly thin stage-2 arm support (untested). Next: t(B-1), B >= 200 for
  whole-horizon inference before attributing stage-1 error. No promotion.
- **Stage-1 inference holds for one frozen policy once bootstrap noise is removed**
  (`docs/STAGE_INFERENCE_RESULTS_20261010.md`). N=800 baseline, 100 datasets,
  B=200 t(199): complete 94.5%, retained 96.8%, oracle 95.9% / 95.0%. All 12
  predictions met. B=40 + t(39) matches B=200 + t(199), so screens may use it.
  Untested: variation between learned policies. Terminal sizing
  (`docs/SUPPORT_SIZING_RESULTS_20261010.md`): no sharp threshold; ~45 per-arm
  stage-2 support keeps family coverage near 94%, ~90 for nominal pairs.
- **Auxiliary retention transport** (`docs/TRANSPORT_CALIBRATION_RESULTS_20261010.md`):
  intercept calibration repairs a constant source shift; a new response-slope
  term partly repairs a slope shift (coverage 88.7% to 94.3%). An arm-only
  source shift drops calibrated contrast coverage to 31-34% (target-only 97%)
  while pooled probe RMSE looks *better*. Pooled calibration cannot certify
  transport; next is an arm-level diagnostic. Target-only stays the default.
- **Transport gate and repair, and policy variation (2026-10-11).** An arm-level
  score test (source error carried) holds size at 4% and detects a 1.0 log-odds
  arm shift 99.5% of the time, but a 0.5 shift only 43%
  (`docs/TRANSPORT_DIAGNOSTIC_RESULTS_20261010.md`). Arm-aware calibration covers
  94.5-96.5% in every world with 12-20% lower RMSE than target-only; a re-gated
  estimator is valid but about as wide as target-only, and a decide-once gate is
  unsafe (`docs/ARM_CALIBRATION_RESULTS_20261011.md`). Stage-1 coverage holds
  across ten learned policies (96% pooled, between-policy SD 0;
  `docs/POLICY_VARIATION_RESULTS_20261011.md`).
- **Stage 0 is qualified too** (`docs/STAGE_ZERO_INFERENCE_RESULTS_20261011.md`):
  joint-path rule in every draw, 80 datasets, B=40 t(39): complete 97.0%,
  retained 96.8% (oracle 97.0% / 95.3%), SE ratio 1.00, all 10 predictions met.
  Every stage is now qualified for frozen policies at N=800 in the baseline
  world. Integration margin is ~20%.
- **Single-cohort reuse is qualified at stage 1** (`docs/POLICY_REUSE_RESULTS_20261012.md`,
  `docs/POLICY_REUSE_REPLICATION_RESULTS_20261012.md`). Learning the policy and
  estimating on the same N=800 cohort covers 96.3% for both targets over 100
  datasets, +0.4 ± 0.5 points versus an independent policy; v1's -2.8 did not
  replicate. An empty-cell fallback (exact here) rescues splitting, but split
  intervals are 1.5x wider and recommend 4.5x less often. Stage-0 reuse was
  untested at that checkpoint; the recovered v3 results are recorded above.
  The prior-TNF transition is deterministic by contract, so it need
  not be estimated.

## Hard constraints

- **Python 3.9 runtime.** Every module starts with `from __future__ import
  annotations`; keep it. No `match`, no PEP 604 unions outside annotations, no
  `X | Y` in `isinstance`.
- **Zero third-party dependencies.** `dependencies = []` is deliberate. Linear
  algebra lives in `estimation/linalg.py`. Do not reach for numpy/scipy without
  the user asking — the constraint is what keeps the prototype auditable and
  installable anywhere.
  Exception explicitly authorized for the 2026-10-17 terminal research track:
  lazy numpy/sklearn imports in `estimation/terminal_ensemble.py` only, installed
  through the pinned optional `terminal-research` extra. This module is never
  imported by serving; tests retain the zero-dependency core boundary.
- **Determinism.** The cohort is seeded (`training.COHORT_SEED`) and models are
  fit lazily once per process. A given commit must always produce the same
  recommendation for the same patient. The only wall-clock value anywhere is the
  audit-event timestamp, and `test_orchestrator.py` enforces that.

## Input data

`docs/INPUT_DATA.md` specifies what a record must contain — the FHIR subset the
adapter reads, the observation codes with their units and plausible ranges, which
six of them actually reach the estimators, the rejection rules, and the separate
and much larger contract a *training* cohort has to satisfy. Read it before
changing `data/fhir.py`, `data/contract.py`, `data/units.py` or either basis in
`estimation/basis.py`; they have to agree and the doc is where that agreement is
written down.

Three things a real deployment must set or supply, each with a seam and a
measured default: the **endpoint** (`data/endpoints.py` — what a stage's outcome
*is*), the **units** (`data/units.py` — checked, converted, or rejected), and
the **propensity** (`estimation/propensity.py` — fitted, never the generator's).

A fourth has a seam and an *unmeasured* default, which is the difference worth
knowing: **how old a covariate may be** (`SAFETY_LAB_MAX_AGE_DAYS`). The other
three carry numbers this cohort produced; this one cannot, because every
simulated observation is drawn fresh at every visit. `docs/OPEN_CLINICAL_DECISIONS.md`
collects it with the three other parameters only a clinician can set.

## Layout

One package, six layers, one direction:

```text
treatmentrx/
  domain.py      clinical objects (PatientRecord, StageRecord, SafetyFlag, ...)
  contracts.py   the six layer handoffs (PatientState, RegimeEstimate, Decision,
                 SafeDecision, Recommendation, FeedbackReceipt)
  arms.py        the canonical treatment-arm vocabulary
  formulary.py   the molecules each arm may be prescribed as, and their hazards
  simulation/    the cohort with known blips, plus a FHIR exporter so
                 simulated patients re-enter through Layer 1;
                 `survival_cohort.py` is the same contract for a
                 time-to-event endpoint, with `estimation/survival_dwols.py`
                 the estimator scored against it; both wired to nothing yet;
                 `population/` holds seeded streams and versioned demographic
                 tables, research-only and kept off the serving path by
                 `tests/test_baseline_pins.py`
  data/          Layer 1  → PatientState
  estimation/    Layer 2  → RegimeEstimate[]
  decision/      Layer 3  → Decision
  safety/        Layer 4  → SafeDecision
  agent/         Layer 5  → Recommendation
  feedback/      Layer 6  → FeedbackReceipt, plus the opt-in research studies
                 above; `qualified_reference.py` is the integrated reference
                 the coverage studies score against
  orchestrator/  sequencing only, no clinical logic
  diseases.py    registered disease definitions; unsupported diagnoses fail closed
  service.py     HTTP transport only, no clinical logic
```

There was previously a second package (`precisionrx_agent`) implementing the same
agent. It is gone. If you are tempted to add a parallel path, don't — the fork
produced a real clinical divergence, and the notes below are the scar tissue.

## Invariants — do not break these silently

The record itself, one defect per entry with the measurement that found it, is
`docs/INVARIANTS.md`. It is long on purpose and it is not loaded here; read the
entries a row below points to before changing that component.

### Where to look first

The invariants in `docs/INVARIANTS.md` are one defect each, in the order each was found. That is
the right order for the record and the wrong one for a reader about to change
something — `q_values` alone appears in **seventeen** entries, spread from 5 to 87.
So this is the other index: the thing you are touching, and every invariant that
has already gone wrong on it. Read the row before the diff, not after.

| touching | read |
| --- | --- |
| `q_values`, and anything that ranks from them | 5, 9, 32, 40, 45, 46, 53, 54, 55, 56, 58, 68, 71, 73, 79, 85, 87 |
| `recommended_arm` / `top_scored_arm` | 2, 5, 36, 46, 48, 59, 79 |
| what the card decomposes | 32, 54, 56, 57, 58, 60, 71 |
| standard errors and the covariance | 38, 58, 65, 66, 68, 74, 82 |
| `linalg` | 23, 38, 66, 67, 68, 72, 74, 77 |
| the serving ensemble | 16, 18, 19, 42, 46, 53, 56, 71, 82, 87 |
| the candidate set and the abstention rate | 21, 22, 24, 32, 55, 77, 84, 87 |
| the arm and molecule vocabularies | 3, 62, 63 |
| Layer 1 ingestion and the contract | 6, 13, 51, 64, 85 |
| policy value and off-policy evaluation | 30, 39, 41, 42, 43, 83, 86 |
| the validation gate | 14, 25, 41, 79, 80 |
| the blip basis | 57, 68, 72, 89 |
| the safety layer | 1, 35, 54, 61, 70, 81 |
| `cli audit` and the layer sections | 2, 33, 36, 62, 65, 66, 69 |
It reaches **64 of 89**. The rest are one-offs — a single
component, found once, unlikely to be what you are holding — and they are not
listed here because a row of one is not an index, it is a search result.
`tests/test_docs.py` derives this table from the invariant bodies and fails when
it goes stale, which is the only thing that makes an index worth having.

## Conventions

- Docstrings explain *why* a method was chosen and what it does not guarantee —
  match that register. Comments earn their place by explaining a clinical or
  statistical reason, not by restating the code.
- Dataclasses are `frozen=True`; construct new ones with `replace()` or
  `StageRecord(**(record.__dict__ | {...}))` rather than mutating.
- Tests assert on quantities (parameter recovery, policy value, calibration,
  standard errors), not on plumbing. When behaviour changes, prefer making a test
  data-driven over hard-coding the new answer.
- Anything that refits from scratch (stability, bootstrap) is a CLI command, not
  something on the inference path.
