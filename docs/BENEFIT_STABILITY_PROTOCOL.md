# Assignment Stabilization and Continuation Revision Protocol

This opt-in implementation addresses the two priorities from the
[patient-benefit results](PATIENT_BENEFIT_RESULTS.md): unstable assignment
probabilities and inaccurate first-stage continuation values. It retains the
previous implementation as a paired comparator. No clinical or oncology
workflow is enabled, and the scientific target remains unchanged.

All three methods estimate total remaining fictional patient utility over
three decision stages under one independently learned and frozen feasible
continuation policy. This is not a calendar-time endpoint or optimal-policy
claim. The six class-level actions, clinical events, observation process, and
utility definitions are unchanged from the
[patient-benefit protocol](PATIENT_BENEFIT_PROTOCOL.md).

## Implementation order and comparisons

| Method | Assignment model | Outcome and continuation estimator |
| --- | --- | --- |
| Baseline | Full 14-term design with ridge 0.5 | Previous backward inverse-observation-weighted estimator and contrast selection |
| Stable assignment | Independently selected feature specification and ridge, refitted on inference-training data | Same previous outcome estimators; only assignment specification changes |
| Augmented continuation | Same selected assignment specification | Cross-fitted augmentation of missing next-state value and target-compatible contrast selection |

Paired methods use the same training/selection patients, continuation policy,
bootstrap draws, assessment profiles, and stochastic references. Paired loss
scenarios use the same complete clinical trajectories. Changing the estimator
does not change its target or substitute a different treatment policy.

## Assignment specification development

The new assignment module selects among six prespecified specifications:

| Feature specification | Terms | Candidate ridge strengths |
| --- | --- | --- |
| Lean | Intercept, disease activity, anti-CCP, prior TNF exposure, progression, and six discontinued-action indicators | 0.5, 4, 16 |
| Full | The existing 14-term design, including CRP, eGFR, and ALT slopes | 0.5, 4, 16 |

The lean specification has 11 terms. Excluding a laboratory slope from the
assignment regression does not remove that laboratory's role in the feasible
action menu. Infeasible actions retain exact probability zero; probabilities
are normalized across feasible actions. Neither specification uses outcomes,
future states, simulator probabilities, or reference treatment values.

Three deterministic patient folds of an independent assignment-development
cohort provide held-out multinomial log loss. A candidate must complete every
fold. The minimum-loss candidate is selected; exact ties prefer the leaner
specification and then stronger regularization. All candidate failures remain
in the development report. Support-screen pass rate is **not** a tuning
criterion, and probabilities are not raised to make that screen pass.

The selected specification and development-patient identity are frozen before
inference training or bootstrap. Coefficients are refitted on each relevant
training sample and bootstrap sample, but the feature/ridge choice is not
retuned. This targets uncertainty conditional on an independent development
choice, not uncertainty over the entire specification-development process.

A separate assignment-audit cohort supplies observed-label log loss, Brier
score, raw support frequencies, and fixed feasible-action reliability bins for
the baseline and selected specifications. Empty bins are reported as empty.
The audit does not retune the selected specification or provide a clinical
release gate. Descriptive reliability at a few bins does not establish local
calibration, positivity, or absence of unmeasured confounding.

These candidate feature sets are synthetic research choices. On real data,
mandatory confounders must be determined scientifically; predictive log loss
alone is not sufficient justification for omitting a confounder.

## Augmentation of missing continuation

The previous nonterminal regression contribution is:

```text
R + O / p_hat(Z) * V_hat_next(H_next)
```

Here `R` is the currently observed utility, `O` indicates that the next visit
is observed, and `Z` comprises current state, current action, current utility,
and current clinical events. These variables are observed before next-visit
loss. Future outcomes and states are never supplied when the next visit is
unobserved.

The revised contribution is:

```text
R + m_hat(Z) + O / p_hat(Z) * (V_hat_next(H_next) - m_hat(Z))
```

The bridge `m_hat` predicts next-stage value from the current observed record.
Only its residual is inverse-probability weighted. A lost record contributes
its predicted continuation rather than a zero-valued clinical future.
For death or horizon end, continuation is exactly zero by the endpoint
definition and the contribution is simply `R`.

The bridge has 32 terms: the 18-term nonlinear state basis, five current-action
indicators, current utility, toxicity, incident progression, utility by disease
activity, and five toxicity by action interactions. It is fitted on observed
transitions with ridge 4. It has no simulator transition model or access to
unobserved next states. This is an auxiliary post-treatment nuisance model;
its current utility and event inputs do not enter the current treatment
decision's covariates.

For a fixed next-value function `W`, let `m(Z)=E[W|Z]`. Under conditional
observation exchangeability and positivity, the expectation of the
augmentation term is:

```text
E[m_hat + O/p_hat * (W-m_hat) | Z]
    = m_hat + (p_true/p_hat) * (m-m_hat)
```

Thus the missing-observation contribution is correctly centered if either
`p_hat=p_true` or `m_hat=m`, without probability truncation. This is a
**component identity**, not a global double-robustness result for the complete
agent. Estimated next-stage values can still be biased, the outcome regression
can be misspecified, the bridge is penalized, and finite-sample model selection
and bootstrap can remain unreliable. The observation floor remains 0.05;
truncation changes the displayed identity when it is invoked.

## Cross fitting and patient identity

Two deterministic folds partition inference-training patients. Within each
complementary fold, the method fits the observation nuisance and a backward
augmented nonlinear value model, including its continuation bridges. These
nuisances create targets only for the held-out fold. Final linear and nonlinear
action regressions are fitted on the assembled out-of-fold targets.

Both final specifications use the same cross-fitted nuisance recipe. For
independent model-selection patients, full-training bridges predict the
selected continuation value and provide a common nonlinear sequential
pseudo-target. The minimum patient-averaged unordered action-contrast loss
selects the final specification. The report also records the paired
nonlinear-minus-linear risk difference and its patient-level standard error.
That standard error describes selection-loss precision, not treatment-effect
uncertainty or a new significance-based selection rule.

Patient resampling retains all observed visits together. Bootstrap copies get
unique row identifiers but retain their **original patient identity** for fold
assignment. Repeated copies of one patient cannot appear in both a nuisance
training fold and its held-out fold. Original identities are also checked
against reserved policy and assignment-development partitions.

The terminal regression is unchanged: its target remains the observed current
utility. A regression test checks that terminal predictions match the previous
implementation exactly. No target is divided by the remaining horizon or
clamped into a probability range.

## Support and uncertainty restrictions

The first-stage raw assignment support floor remains 0.025 for every feasible
action of every selection patient. The stage/action count minimum remains 15.
The continuation bridge additionally requires more than 32 observed
transitions. These are numerical screens, not formal sample-size or overlap
certificates. Patient grouping protects cross-fitting independence; bootstrap
draw counts do not create additional independent patients.

The three methods retain separate failures. A failed baseline fit does not
prevent evaluation of a revised method, and a failed revised fit does not
replace a successful baseline result. Bootstrap attempts are recorded even
when the corresponding original point fit failed, so bootstrap stability is
not summarized only among successful original fits.

Experimental intervals require a successful original fit and every requested
bootstrap draw to succeed, with nonzero bootstrap spread. They remain normal
bootstrap bands corrected across 15 unordered pairs for one profile and stage.
They are conditional on the frozen policy and frozen assignment specification.
No interval or clinical conclusion is produced by silently dropping a failed
draw, changing a support threshold, or using a zero standard error.

## Prespecified development screen

Run from the project root:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.benefit_stability \
  --output artifacts/benefit_stability_development_20261003.json
```

The runner writes its configuration, candidate library, seeds, source hashes,
and protocol identity before generating data. It refuses to overwrite a
report, protocol, or progress file. Choose a new output filename for a rerun.

The default study uses:

- One independent 1,000-patient policy-development cohort.
- For each assignment mechanism, 1,200 assignment-development patients and
  600 independent audit patients.
- Two independent 1,000-patient training and 240-patient selection datasets
  per assignment mechanism, each evaluated at loss levels zero and 0.25.
- Three paired estimator methods and nine common patient-bootstrap draws
  per dataset/loss setting.
- Three fixed profiles at all three stages, and 4,096 paired stochastic
  reference rollouts per action/profile/stage.

There are four independent training/selection datasets, eight dataset/loss
settings, and 24 planned method fits. Repeated methods, loss settings, profiles,
stages, pairs, and bootstrap draws must not be counted as independent outer
datasets. The fixed reference policy and clinical world are shared throughout.

Nine bootstrap draws deliberately limit this execution and failure-diagnosis
screen's computational cost. They are fewer than the previous screen's 19,
and neither number is adequate to validate confidence-band calibration.
Interval containment and width are exploratory only. This screen cannot serve
as the planned large independent coverage study or supply a clinical pass.

Base seed 840000 is new. Debugging and unit-test seeds in the 830000 through
832999 range are consumed development seeds and are not used as the final
screen's outer datasets. References are confined to feedback; outcomes of this
screen must not retroactively select the assignment specification or estimator.

## Preservation and remaining limits

The previous source, documents, tests, and user edits are retained in
`artifacts/benefit_stability_baseline_20261003.tar.gz`, SHA256
`cd33f4b07bf089f82b24e42d72af2d65b384bc498f80af15f2b79efee00ea389`.
The previous patient-benefit estimator and runner are not rewritten. New
implementation modules are `estimation/benefit_assignment.py`,
`estimation/benefit_continuation.py`, and `feedback/benefit_stability.py`.

Assignment calibration is restricted to stage zero because that is the
assignment nuisance used by this selection procedure. Later-stage treatment
values remain outcome-regression dependent. The revision does not establish
sequential treatment exchangeability, solve clinical-event measurement,
quantify uncertainty over learning the policy, or validate optimal treatment
recommendations. Existing RA serving, dose research, and oncology restrictions
remain unchanged; every report has `clinical_release: false` and
`recommended_action: null`.
