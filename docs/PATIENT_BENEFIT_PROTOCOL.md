# Synthetic Patient Benefit Research Protocol

This opt-in study implements the user's decision to prioritize patient benefit
over utility observed while patients remain in follow-up. It separates the
scientific target, clinical events, observation loss, model selection, and
evaluation. It is a new synthetic research profile, not a clinical approval,
validated inference method, or replacement for the existing RA service.

The endpoint is a fictional utility accumulated over **three decision stages**.
It has no calendar-time interpretation. In particular, three stages must not be
reported as 90 days. The existing serving contract is retained as a legacy
comparison; it has not been silently redefined.

## Implementation priorities

| Priority | Implemented change | Boundary |
| --- | --- | --- |
| P0 | Immutable target and observed-data contracts; frozen policy identity; explicit stage horizon | A model cannot be relabeled as another endpoint, policy, or clinical protocol |
| P0 | Separate clinical progression, toxicity, discontinuation, death, and observation loss | Complete latent trajectories are rejected by estimation APIs |
| P1 | Stochastic paired reference evaluation with numerical Monte Carlo error | Reference quantities enter feedback only, not fitting or selection |
| P1 | Two outcome model specifications for one common continuation target | Immediate-effect estimates cannot be mixed into these nonterminal contrasts |
| P1 | Independent patient partitions, observed-data contrast selection, whole-patient bootstrap with reselection | Uncertainty is conditional on the frozen policy; failed resamples invalidate interval diagnostics |
| P2 | Paired observation-loss scenarios, randomized and observational assignment, frozen run protocol, failure accounting | Development screen only; no release or clinical recommendation |

All source and documentation in this implementation are English. The work keeps
the class-level RA service, dose research workflow, and oncology approval gates
separate. The new six-action synthetic profile does **not** add an oncology
workflow, real dose catalog, clinical safety specification, or real cohort.

## Statistical target

For stage `j`, observed decision state `H`, current action `a`, and frozen
continuation policy `pi`, the target is:

```text
Q_j^pi(H, a) = E[sum of U_t from t=j to 2
                 under A_j=a and A_t=pi(H_t,t) for t>j | H_j=H]
Delta_j^pi(H; a,b) = Q_j^pi(H,a) - Q_j^pi(H,b)
```

The sum stops after clinical death because the process is absorbing. It does
not stop after loss to follow-up. Values are total remaining utility, not
divided by the number of remaining stages and not forced into `[0,1]`.
Observed per-stage utility lies in `[-1,1]`; zero utility after death is known
by this fictional endpoint definition, whereas utility after loss is unknown.

The target fingerprint records the policy identity, world version, safety
version, horizon, summary measure, clinical-event strategy, and observation
strategy. World and safety versions must change if the endpoint, clinical
dynamics, action meanings, or feasibility rules change. The run protocol also
hashes every package source file. It must not be treated as a clinical estimand
approved by the professor or a disease specialist.

## Frozen continuation policy

An independent cohort develops a stage-specific nonlinear regression policy.
At each future stage, it chooses the feasible action with the greatest predicted
**immediate** utility, with a deterministic tie rule. The fitted policy is then
frozen. This is a learned, myopic anchor policy, not a claim to have found the
optimal dynamic treatment regime.

This distinction is deliberate: one fixed continuation policy makes different
outcome estimators comparable against the same patient-benefit target. Learning
an improved sequential policy, quantifying policy-learning uncertainty, or
estimating optimal-policy value requires a separate development protocol.
The bootstrap does not relearn this anchor policy.

## Clinical and observation processes

The simulator reuses the legacy synthetic baseline features and response
functions, but introduces a **new** fictional clinical world. Its event rates,
utility penalties, and laboratory thresholds are engineering assumptions, not
medical evidence or prescribing guidance.

| Process | Clinical effect | Observation effect |
| --- | --- | --- |
| Serious toxicity | Subtracts 0.25 utility and permanently excludes the current action from later menus | Current event and utility remain observed; toxicity also predicts later observation loss |
| Progression | Persists in the clinical state, reduces later response by 0.08, and incurs a 0.10 utility penalty from the progression visit onward | Not automatically classified as censoring |
| Treatment discontinuation | Triggered by serious toxicity; the discontinued action cannot be reused | Treatment discontinuation is not loss to follow-up |
| Death | Utility is -1 at death; the clinical trajectory terminates with zero subsequent utility | Explicit clinical terminal status, never observation loss |
| Loss to follow-up | Does not alter future clinical states, actions, or utility in the latent world | Stops the observed prefix and hides future states and outcomes |
| Horizon end | Ends the third stage | Distinguished from early loss and death |

For a current response `r`, baseline state, and current action, the fictional
event probabilities are:

```text
toxicity    = min(0.25, 0.015 + 0.0006*max(ALT-40,0)
                       + 0.025*I(hepatotoxic action))
progression = 0.025 + 0.12*(1-r), if not already progressed
death       = 0.003 + 0.012*I(previous progression) + 0.015*I(current toxicity)
```

The response includes Gaussian noise and is clamped to `[0,1]`. Living utility
is the response minus the specified penalties, floored at zero. Clinical
transitions remain stochastic. The fictional feasible menu excludes previously
discontinued actions and excludes methotrexate optimization and JAK inhibitor
actions when ALT exceeds 90 or eGFR is below 35. These are not the production
clinical safety library.

Conditional next-visit observation probability is:

```text
p_observed = 1 - min(0.85, loss_level *
                    (0.5 + 0.5*(1-max(current utility,0))
                         + 0.25*I(current serious toxicity)))
```

Clinical and observation draws use separate random-number streams. Complete
trajectories are generated first and masked afterward. Paired loss scenarios
therefore have exactly the same complete clinical trajectories. Tests verify
that changing loss alone cannot change primary patient-benefit reference values.
The lower-level `loss_level` is a mechanism parameter, not an asserted observed
dropout percentage.

## Observed data estimation

Models receive only immutable observed patient prefixes: decision states,
actions, observed utility and events, observation status, and a next state only
when the next visit is observed. Patient IDs must be unique. Policy development,
inference training, and model selection patients must be disjoint.

Both outcome specifications fit separate action regressions at each stage,
backward from the terminal stage, using ridge 0.5:

| Specification | Design |
| --- | --- |
| Linear | 14 terms: intercept, six scaled clinical covariates, progression status, and six indicators identifying discontinued actions |
| Nonlinear | The same 14 terms plus squared activity, positive-part ALT, squared ALT, and activity by prior TNF exposure |

Action-specific coefficients already allow treatment effect modification.
Discontinued-action identity is included because the number of discontinued
actions alone would collapse states with different future feasible menus.
These two candidates are a deliberately small target-compatible research
library, not replacements for all algorithms in the existing dose workflow.

Backward regression uses the observed-data estimating contribution:

```text
current utility + I(next visit observed) / estimated p_observed
                  * fitted next-stage value at the frozen feasible action
```

The observation nuisance is estimated from training data using a logistic model
with decision state, stage, current action, current utility, and current events.
Current utility and events precede the next observation decision; they are
nuisance predictors, not covariates available before the current treatment.
With no observation loss, the fitted observation probability is one.

A zero weighted continuation contribution on a lost row is part of an
inverse-probability estimating equation. It does **not** assert zero future
clinical benefit. The method needs observation exchangeability conditional on
the included history, sufficient observation support, and adequate nuisance and
outcome specifications. The probability floor is 0.05 and its use is reported;
truncation can introduce bias. This implementation does not claim double
robustness for the complete recursively fitted procedure.

## Model selection and uncertainty

The independent selection cohort is scored at the first stage against common,
training-only sequential action-contrast pseudo-targets. The nonlinear outcome
fit and an estimated masked multinomial assignment model provide the nuisance
quantities. Each patient's loss averages over its feasible unordered action
pairs. The selected specification is the one with the smaller mean contrast
loss; ties favor the linear model. No simulation reference, latent outcome, or
oracle probability participates in this choice.

Every stage/action regression requires at least 15 observed actions. Every
feasible first-stage action for every selection patient must have an estimated
raw assignment probability of at least 0.025. A violation fails the entire
selection fit; patients are not trimmed after seeing results. These are
engineering screens, **not** proofs of local overlap, identifiability, or
adequate sample size at all continuation histories.

An optional equal average is permitted only when the two models share exactly
the same target fingerprint and action menu. The study compares its point
errors with the individual and selected estimators. It does not give the
average an inherited confidence interval or select weights using the reference.

Bootstrap draws resample whole patients independently within the training and
selection partitions. They refit both candidates, nuisance models, and model
selection while holding the anchor policy fixed. All failures are recorded. If
any requested draw fails, the selected fit has no reported interval diagnostic.
No failed draw is replaced with a zero standard error or silently retried.

For a complete nondegenerate bootstrap, the experimental interval uses the
bootstrap contrast standard deviation and a normal critical value with a
Bonferroni correction across the feasible unordered pairs for **one profile
and stage**. This does not cover all profiles, stages, scenarios, or future
patients simultaneously. Ordinary bootstrap after selection, ridge bias,
recursive nuisance fitting, and a small number of draws all remain validation
concerns. Nineteen draws are only an execution screen, not an adequate basis
for a calibrated 95% coverage claim.

## Independent stochastic reference evaluation

Feedback rolls out each feasible current action and then the frozen feasible
continuation policy. Common random numbers pair current-action contrasts.
Each contrast reports its simulated mean and Monte Carlo standard error computed
from paired rollout differences. This numerical error is distinct from the
fitted model's sampling standard error.

Supplementary utility accrued while still observed is also reported and clearly
labeled. It is not substituted for primary patient benefit. Even if it agrees
better with a model, that would not justify changing the primary target.

Intervals are checked both against the Monte Carlo mean and against a separate
numerical reference band. Results distinguish containment of that band,
disjointness, and ambiguous boundary overlap. Neither a noisy reference mean
nor a finite Monte Carlo band is exact truth. Reference draws, action pairs,
and repeated probes are not independent fitted datasets.

## Development evaluation and reproducibility

Run from the project root:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.patient_benefit_study \
  --output artifacts/patient_benefit_development_20261003.json
```

The defaults predeclare 1,000 independent policy-development patients, 1,000
training patients, 240 selection patients, two outer dataset replications for
each assignment mechanism, 19 bootstrap draws per successful fit, and 4,096
reference rollouts per action/profile/stage. Each outer dataset is evaluated
under paired loss levels zero and 0.25. Randomized and observational assignment
are separate scenarios; the randomized control is not evidence that an
observational cohort has adequate support.

Three fixed synthetic profiles at all three stages generate 135 contrast
assessments per completed fit. They do not represent 135 independent patients
or fits. The same frozen policy is used throughout. The small screen evaluates
execution, failure accounting, error patterns, and target separation, not
population coverage or clinical efficacy.

The runner writes a protocol with configuration, seeds, feature definitions,
support rules, source hashes, and an identity hash before generating any study
data. It refuses to overwrite an existing report, protocol, or progress file.
Per-fit progress records preserve successful and failed attempts. A protocol
written before a development run is not independent study registration and
does not make a subsequently inspected run confirmatory.
After this named run exists, choose a different `--output` path for a new run.

The preimplementation snapshot is retained at
`artifacts/patient_benefit_baseline_20261003.tar.gz`, SHA256
`aa63fb904eb73414482558ab13f06cbb775ff54b11e20c7e7104da7a426776a9`.
Earlier development smoke seeds 310001 through 310004 and 310011 through
310014 are consumed development seeds. The first exploratory observational
selection attempt failed raw support for 2 of 240 selection patients before
the final feature specification was frozen. It is not a result from the
prespecified screen. The screen uses the fresh base seed 620000.

## Remaining decisions and release restrictions

Before extending this profile, review failures and target-specific error by
stage. Prioritize overlap and nuisance diagnostics before widening intervals
or enlarging the model library. A larger independent simulation should size
outer replications for coverage Monte Carlo precision, increase bootstrap and
reference draws, include more histories and misspecification scenarios, and
prespecify success criteria. The present code does not automate that approval.

Professor and disease-specialist review is still needed for real clinical
utility weights, death and competing-event handling, calendar horizon, disease
population, actions and doses, safety rules, and error tolerance. Oncology also
requires its own approved estimand and longitudinal data feasibility review.
The legacy 0.02 benefit threshold is not transferred onto this new total-utility
scale, and this study does not issue a treatment recommendation.
No real cohort has been obtained, no clinical gate has been enabled, and every
study report has `clinical_release: false` and `recommended_action: null`.
