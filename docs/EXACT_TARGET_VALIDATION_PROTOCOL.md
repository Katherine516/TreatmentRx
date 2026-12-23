# Exact Target and Independent Evaluation Protocol

Status: implemented research protocol; no clinical authorization. This is a
finite-world reference benchmark, not confirmation of the RA, dose, survival,
or three-stage patient-benefit models. Existing evidence remains preserved.

## 1. Scientific target and scope

The primary contrast is the expected total remaining utility under current
action B versus A, followed by an externally fixed continuation policy. The
two-stage world has a binary baseline history, two actions, and two possible
terminal states. The continuation policy chooses A in terminal state 0 and B
in state 1. It is not estimated or asserted to be optimal. The baseline history
distribution has equal mass on its two values.

Immediate utility is earned at stage zero. Death before the next decision adds
a utility of -1, ends the clinical process, and prevents a subsequent action.
Observation loss hides the next state and outcome but does not stop the
underlying utility process. Loss is conditionally independent of future state
and outcome given observed baseline history and initial action in this lab.
Terminal utility is clamped to [0, 1] after drawing its finite noise value.
These numbers are fictional research choices, not clinical utility weights.

Two baseline and four terminal history-specific contrasts form the fixed
six-contrast family. Terminal contrasts refer to a patient who is alive and
presenting at that state; they do not assign a terminal decision after death.
The fixed baseline-A complete policy value is a separate, pointwise secondary
endpoint and is not included in the six-contrast simultaneous family.

## 2. Reference verification before fitting

`simulation/exact_two_stage.py` supplies rational-probability full-path
enumeration. A separate Bellman recursion must give exactly the same answer
for every action in every declared world. Tests also use manually calculated
literal values, so agreement between two implementations sharing a local law
is not the only check. In particular, averaging clamped 0.7 and 1.1 gives 0.85,
not the noise-free clamp of their mean, 0.9.

Verification proceeds through deterministic transitions, stochastic transitions
and clamping, absorbing death, and observation loss. Paired generation checks
that changing observation loss cannot change clinical draws. Hidden future
states cannot be stored in an unobserved record. Exact references have no Monte
Carlo integration error; this does not validate the legacy approximate RA or
survival references, which remain explicitly unqualified for treatment-effect
coverage claims.

## 3. Target-compatible estimators and selection

The implemented candidates are saturated tabular g-computation and sequential
inverse-probability weighting. They read only observed patient records. Neither
may access the generating transition law, assignment probabilities or reference
values. Both target the same frozen-policy utility, information, actions and
horizon. These are transparent validation baselines, not ports of Q-Pooled or
dWOLS and not a claim of global double robustness.

Training estimates baseline assignment, terminal assignment, observation
probabilities and terminal conditional means. G-computation integrates the
observed transition distribution with fitted terminal values; IPW estimates
continuation using the fitted observation and terminal-action probabilities.
The selected procedure minimizes held-out augmented contrast risk using
training-only nuisances. Selection uses no reference values or independent
audit outcomes. This compares complete action-plus-continuation strategies on
a common target rather than mixing immediate and sequential scores.

All patient identities are disjoint between training and selection. There is
no calibration/tuning partition because interval construction, support rule,
margin and candidate library are prespecified, not tuned in this study. The
bootstrap resamples patients separately within training and selection, refits
nuisances and candidates, and repeats selection. It does not relearn the
externally fixed continuation or fallback.

## 4. Locked independent benchmark

Default design, frozen before the numerical run:

| Component | Specification |
| --- | --- |
| Worlds | Deterministic; stochastic/clamped; death and loss; near tie; weak support |
| Independent datasets | 60 per world, 300 total; methods are paired, not independent replications |
| Training / selection patients | 1,000 / 400 per dataset |
| Bootstrap draws | 99 requested per dataset, including after failed point fits |
| Base seed | 205610071; world/replication offsets recorded in the machine protocol |
| Candidate methods | g-computation, sequential IPW, held-out selected procedure |
| Raw assignment floor | 0.05; all declared history/action cells are checked |
| Minimum action-cell count | 5; observation support is also checked |
| Research benefit margin | 0.02 in declared utility units |
| Intervals | Normal patient-bootstrap bands; Bonferroni over six contrasts |
| Failure handling | Any failed requested bootstrap prevents interval reporting; no successful-only renormalization |
| Clinical recommendation | Always disabled |

Numerical intervals receive an outward envelope of
`16 * ulp(max(1, abs(point_estimate)))`, approximately 3.6e-15 at unit scale.
This prevents a zero-variance deterministic contrast such as `0.3 - 0.2` from
missing the exact rational 0.1 solely through binary rounding. It is separate
from statistical uncertainty and cannot conceal substantive bias. A regression
test bounds its width below 1e-13 and verifies that a 1e-9 discrepancy remains
outside. No significance level, support floor or benefit margin changes.

The initial run using seed block 202610071 was stopped after this numerical
defect was reproduced analytically. Its protocol and partial progress are
preserved as interrupted development evidence, not confirmation. The revised
run uses the disjoint seed block above and an unused output stem.

The weak-support world has a true baseline action probability of 0.02 in one
history group, below this lab's fixed 0.05 rule. This is not a structural zero
and is not the 0.025 rule in the separate patient-benefit experiment. Report
false acceptance relative to the declared rule separately from rejection due
to inadequate finite-sample counts or estimated probabilities.

The study is locked and independent of the development examples, but its size
is deliberately a precision-limited benchmark. Sixty datasets give an MCSE of
about 2.8 percentage points for a coverage rate near 95%. Zero adverse claims
in 60 datasets do not prove a risk below 5%. Multiple methods, worlds and
profiles do not increase the independent replication count. Report Wilson
intervals for dataset-level events; these are pointwise Monte Carlo summaries,
not simultaneous claims after comparing methods. No clinical gate can pass
based on this benchmark, even with favorable results.

Execute with an unused output path:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.exact_policy_study --output artifacts/exact_target_independent_v2_20261007.json
```

Source hashes and settings are written before execution. Existing evidence
cannot be overwritten. Per-dataset results are appended as execution proceeds.
Source changes during the run invalidate completion; keep those partial
records as development evidence and use a new protocol/seed block if rerunning.
Once results are inspected, their seeds are consumed, not reusable as a new
confirmation set after tuning.

Validate source/protocol identity, exact references, unique seeds, all failure
denominators, decision logic and fixed-fallback value without modifying evidence:

```bash
PYTHONPATH=src python3 scripts/validate_exact_target_evidence.py artifacts/exact_target_independent_v2_20261007.json
```

This validator checks integrity and arithmetic, not nominal statistical coverage.

## 5. Required evaluation outputs

- Point-fit and interval availability with all attempted datasets in the denominator.
- Pointwise bias/RMSE by stage and history, conditional on available point fits,
  with that denominator stated.
- Conditional family coverage among available intervals AND operational family
  coverage including unavailable intervals as failures.
- Interval width, failed bootstrap counts/reasons, and rare-action counts.
- Dataset-level any false research recommendation, recommendation counts,
  errors among recommendations, and abstention reasons by history and stage.
- Fixed complete-policy value estimation and its separate pointwise interval.
- Complete-system value, gain and regret under the explicitly fixed fallback.

For this laboratory only, abstention at baseline implements A and then follows
the fixed continuation. The actual implemented action is recorded. Evaluating
this known fallback does not estimate clinician-led usual care. The legacy
agent's human-agent value remains unidentified without observed clinician
actions, doses, subsequent treatment, follow-up and outcomes. Terminal probe
recommendations are diagnostics; the full-system experiment does not replace
its frozen continuation with those recommendations.

## 6. Legacy workflow containment

Every estimate now carries an adapter-owned `ScoreTarget`. Compatibility covers
outcome, stage horizon, information set, feasible actions, continuation policy,
scale, population and observation strategy. Q's continuation identifier also
binds its fitted coefficients. A common upstream estimand label cannot override
these fields. A declaration is necessary but requires implementation/reference
tests; it is not evidence of unbiasedness.

Immediate dWOLS is excluded from intermediate sequential RA scores and
intervals, with the exclusion recorded in the audit. At the terminal stage it
can combine with Q only after target matching; its homogeneity and model-fit
assumptions remain unvalidated. Missing selected-member intervals cause review,
not silent reweighting. No single-Q inference is relabeled as a valid ensemble
interval. Historical mixed-target diagnostic variants are excluded on affected
stages rather than reproduced as current serving behavior.

`PolicyScoreEnsemble` is the canonical class. The old `BayesianModelAverager`
import is a compatibility alias, not a Bayesian claim. Historical `bma_weight:`
serialized keys remain readable. Softmax component-policy scores are heuristic
weights; their weighted mean is not an OPE estimate of the ensemble's policy
value. Weighted component bands are display summaries, not inference bands.

## 7. Expansion and human review

See [the real-data feasibility protocol](REAL_DATA_FEASIBILITY_PROTOCOL.md).
No new disease, real cohort, clinical threshold, guideline or dataset approval
is supplied by this implementation. Communication profiles remain
presentation-only. Demographic matching changes a population-composition
scenario; it does not identify effects or make selected imaging cohorts
representative of patients at a treatment decision.

The next scientific bridge is to test the actual sequential estimators against
verified reference cases, then independently evaluate the three-stage
patient-benefit pipeline and its weak-support/misspecification scenarios.
Success in this finite laboratory must never be substituted for those studies.
