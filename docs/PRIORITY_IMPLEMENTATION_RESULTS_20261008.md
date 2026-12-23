# Priority Implementation and Evaluation Results

Started 2026-10-07; evaluated 2026-10-08. Research only; clinical release closed.

## Executive assessment

The next-priority research infrastructure is implemented: real Q/dWOLS reference
bridges, explicit frozen-continuation Q evaluation, precision-aware selection,
optional boundary-aware missing-continuation fitting, support/missingness stress
worlds, and prospective confirmation sizing. Existing serving defaults were not
replaced. Implementing an option is not evidence that it improves inference.

The real-model bridge detects effect-modifier misspecification. The first-stage
boundary augmentation has only a tiny change in the completed point-estimation
screen, insufficient to justify promotion. Large confirmation and human review
of the real-data protocol remain outstanding, not silently marked complete.

The finite-world precision screen completed 240 independent datasets and 960
paired method records. The full regression suite passed **1,084 tests in 494.734
seconds**, including 29 new priority-specific regressions. Software correctness
does not establish statistical calibration or clinical validity.

## 1. Implemented changes and boundaries

| Priority | Implementation | What it does not establish |
| --- | --- | --- |
| Actual-model reference bridge | Calls the real `QLearningModel` and `DWOLSModel`; raw Q total values use an explicit frozen policy; dWOLS remains terminal-only | Validation of the old cross-stage RA ensemble or its clinical references |
| Frozen scientific target | Q accepts a continuation callable and versioned identity, validates feasibility and preserves them in refits and facade metadata | Uncertainty about learning that continuation or optimal-policy value |
| More reliable selection | Optional paired one-SE rule; prespecified g-computation/linear references; finite-lab bootstrap refits the entire selector | A significance test, automatic superiority or repaired causal identification |
| Continuation switching terms | Optional 44-term bridge, including current-state proxies for frozen next-policy margins and hinges; patient cross-fitting retained | Direct observation of missing next states or a demonstrated first-stage improvement |
| Support and loss stress | Threshold-adjacent assignment, beneficial rare actions, rare terminal actions and informative loss | General support-screen accuracy or robustness to unmeasured confounding |
| Confirmation planning | Executable Monte Carlo and binomial cell-count sizing | Completed large confirmation or approved clinical recruitment numbers |
| Governance | Existing real-data review protocol remains pending; silent/research boundaries unchanged | Human sign-off, lawful data access or authority to deploy |

Code entry points:

- [Actual estimator bridge](../src/treatmentrx/estimation/reference_bridge.py)
- [Paired risk selection](../src/treatmentrx/estimation/selection_precision.py)
- [Continuation augmentation](../src/treatmentrx/estimation/benefit_continuation.py)
- [Frozen study runner and sizing](../src/treatmentrx/feedback/priority_study.py)
- [New regression tests](../tests/test_priority_bridge.py)

## 2. Actual Q/dWOLS bridge: completed

Eighty independent datasets were planned: 20 in each of four worlds, N=1,200.
All 60 datasets in the three supported worlds fitted. All 20 observation-loss
datasets were deliberately refused by the adapter rather than reusing an
unvalidated censoring model. This is an adapter scope restriction, not evidence
that dWOLS terminal inference itself fails whenever observation loss occurs.

The following numbers are contrast RMSE in fictional utility units. Profile
errors are paired within datasets; the profile count is not an independent
replication count.

| World | Stage | Saturated actual Q | Omitted-effect-modifier Q | Terminal-only dWOLS |
| --- | ---: | ---: | ---: | ---: |
| Stochastic/clamped | 0 | 0.02224 | 0.01903 | Excluded |
| Stochastic/clamped | 1 | 0.02014 | 0.02316 | 0.02014 |
| Treatment switching | 0 | 0.02351 | 0.03232 | Excluded |
| Treatment switching | 1 | 0.02356 | 0.15208 | 0.02356 |
| Absorbing death | 0 | 0.05329 | 0.04556 | Excluded |
| Absorbing death | 1 | 0.02396 | 0.02461 | 0.02396 |

The simpler model is not universally worse: variance can dominate when effect
heterogeneity is small. Conversely, the switching world exposes the serious
consequence of omitted effect modifiers. This motivates a selection rule that
respects evidence and precision, not a universal preference for complexity.

The deterministic unit world checks every action at both stages against exact
values. Separate literal tests of the real three-stage rollout check every
starting stage, absorption and horizon termination, plus a stochastic death
process with independently derived expected utility. These qualify control flow,
not the entire clinical simulation kernel or the old RA stochastic reference.
No bridge confidence-interval validation is claimed from this point screen.

### Absorbing-state defect found and fixed

The initial bridge design removed action effects after death but retained living
prognostic slopes. Source review identified that this could make the absorbing
death value depend on history. All living columns are now zero after death;
regression tests verify the absorbing basis and a fitted value of -1 independent
of history/action. Initial evidence and interrupted progress were preserved;
the final studies used disjoint fresh seed blocks. Benefit margins, alpha and
clinical gates were not changed to improve results.

## 3. Three-stage continuation screen: completed

Four independent training/selection datasets were evaluated with both bridge
variants, giving eight paired method records. Training N=2,000, selection N=500,
loss=0.25; one frozen policy was learned on 1,500 separate patients. All eight
fits completed. Both variants used one-SE linear/nonlinear selection and the
prespecified lean/ridge-16 assignment fit. The study was conditional on that
one learned policy, not an evaluation of the entire policy-learning process.

| Assignment | Stage | Original bridge RMSE | Boundary-aware bridge RMSE |
| --- | ---: | ---: | ---: |
| Randomized | 0 | 0.05708 | 0.05691 |
| Randomized | 1 | 0.03601 | 0.03605 |
| Randomized | 2 | 0.02766 | 0.02766 |
| Observational | 0 | 0.07755 | 0.07713 |
| Observational | 1 | 0.03626 | 0.03636 |
| Observational | 2 | 0.03047 | 0.03047 |

References used 2,048 draws per profile/stage; the largest separate reference
MC SE at stage 0 was 0.00391. The tiny observed differences, only two datasets
per assignment and shared noisy references do not establish an improvement.
No bootstrap intervals, coverage or recommendation claims were produced by
this component. The observational first-stage error remains a priority.

**Decision: retain boundary-aware augmentation as an opt-in candidate, not a
new serving default.** More terms alone have not solved the first-stage problem.

## 4. Independent precision/support screen

Completed: eight worlds, 30 independent datasets/world and 59 requested
patient-bootstrap resamples per dataset. There were 14,160 distinct requested
resamples, of which 5,263 failed and remained in the denominator. The four
methods share resamples; do not multiply these counts by four. See the
[frozen protocol](PRIORITY_BRIDGE_PROTOCOL_20261007.md) for exact targets,
partitions, failure denominators, interval family and fallback definitions.

### Coverage, availability and support

All entries use 30 planned datasets. Fits and interval availability coincide
across methods because they share nuisance/support checks. Coverage entries
mean whole six-contrast families contained, not average marginal coverage.

| World | Point fits | Available intervals | g-computation covered | IPW covered | Minimum-risk selected covered | One-SE selected covered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supported/clamped | 30 | 30 | 28 | 29 | 30 | 30 |
| Treatment switching | 30 | 30 | 29 | 29 | 30 | 30 |
| Death and MAR loss | 30 | 30 | 27 | 26 | 27 | 27 |
| Baseline probability 0.045 | 8 | 0 | Unavailable | Unavailable | Unavailable | Unavailable |
| Baseline probability 0.055 | 24 | 1 | 1 | 1 | 1 | 1 |
| Beneficial rare action, 0.02 | 0 | 0 | Unavailable | Unavailable | Unavailable | Unavailable |
| Rare terminal action, 0.02 | 0 | 0 | Unavailable | Unavailable | Unavailable | Unavailable |
| Informative loss sensitivity | 30 | 30 | 1 | 19 | 15 | 10 |

Zero available intervals means conditional coverage is undefined, not zero
uncertainty. At 0.055, conditional coverage is 1/1 but operational coverage is
only 1/30; presenting 100% without availability would be misleading.

At a true baseline probability of 0.045, 8/30 original point fits passed an
estimated-probability screen despite the population value being below 0.05.
All intervals were withheld after failed bootstrap draws. The point screen
therefore cannot certify population support. Just above the floor, 24/30 point
fits completed but only 1/30 obtained an interval: support and inference
availability are distinct sample-size constraints. The rare terminal case
shows why acceptable baseline support does not guarantee a supported sequence.

The MAR-loss coverage of 27/30 is 90%, with a pointwise 95% Wilson interval of
approximately 74.4%–96.5%. These small screens do not establish 95% calibration.
There were no false research benefit claims in the tested datasets, but with
zero events among 30 independent datasets the two-sided 95% Wilson upper bound
is still 11.35% per method/scenario. This is not a clinical risk certificate.

### Selection tradeoff and full-system consequences

In the supported/clamped world, the one-SE rule increased baseline research
recommendations from 30/60 to 43/60 profile assessments and reduced mean regret
from 0.05625 to 0.03125 against the best current action under the same frozen
continuation. Fixed g-computation remained stronger here: 54/60 recommendations,
regret 0.01125. The one-SE baseline RMSE was 0.02748/0.02686 versus
0.03624/0.03229 for minimum-risk selection across the two histories.

Those improvements did not generalize to every assumption. With observation
depending on the unobserved next state, one-SE family coverage was only 10/30,
versus 15/30 for minimum-risk selection; fixed g-computation covered 1/30.
The apparent precision advantage of g-computation cannot compensate for the
wrong missingness/transition assumption. **Do not promote one-SE, g-computation
or boundary augmentation as a universal default on these results.**

In the beneficial rare-action and rare-terminal worlds, complete abstention
left mean full-system regret 0.1125 under the declared fixed-A fallback. Unlike
the previous weak-support world, this explicitly measures the cost of declining
a useful option. It does not justify overriding the support guard. Conversely,
zero regret in the death/MAR world reflects that fallback A is already optimal
at baseline, not superior agent decision-making. All values are fictional
utility, not clinical effect sizes or evidence about clinician-led fallback.

## 5. Prospective sizing and uncompleted confirmation

The executable planner gives the following illustrative requirements:

- Approximately 1,825 independent outer datasets **per scenario** for a 95%
  coverage rate with a nominal 95% interval half-width of one percentage point;
  9,604 using worst-case binomial variance. These are normal-approximation plans.
- With zero events, 299 independent datasets give a one-sided 95% upper bound
  below 1% for a single prespecified event probability. This does not certify
  simultaneous risk across methods or scenarios.
- For at least 15 observations in each of eight planned cells with a union-bound
  joint count assurance of 95%, illustrative per-patient cell probabilities
  0.07, 0.0028 and 0.01 require 371, 9,421 and 2,634 patients, respectively.

The probabilities are fictional products of history prevalence, survival,
retention, state probability and treatment assignment. They are NOT clinical
recruitment targets. More patients improve counts but cannot make a genuinely
unsupported treatment probability exceed the declared floor.

Large confirmation was not executed. Its prerequisite is a frozen candidate and
reviewed numerical acceptance criteria for bias/width, interval availability,
false-benefit risk and full-system utility. Given the still-unresolved candidate
performance, spending a large confirmation seed block now would not constitute
a defensible final validation. The runnable screens and sizing calculations are
complete implementations; the confirmation result is an outstanding milestone.

## 6. Evidence and next decision

All four final study/planning outputs passed read-only source/protocol and
accounting checks; their protocols bind 123 package source files. The new
regressions cover actual model identity, exact action values, frozen versus
greedy continuation, refit identity, feasibility, death absorption, loss refusal,
paired selection, support worlds, precision sizing and real rollout control
flow. The documentation tests also passed 21/21. The initial full-suite run was
intentionally interrupted before the absorbing-state repair; it is not counted
as a completed passing run. No regression or source-change guard was weakened.
The final end-to-end workflow audit also passed all eight dose scenarios,
eleven malformed-input rejections and artifact round-trip equality, with the
research gate closed. This is integration evidence, not dose-effect validation.

The final outputs are under
`artifacts/priority_bridge_20261007.ws6uCu/`. Artifacts are Git-ignored; a Git-only
copy does not preserve the complete evaluation record. Original project files
were not deleted, and pre-change source/tests/docs/scripts are backed up there.

- [Final bridge results](../artifacts/priority_bridge_20261007.ws6uCu/final_bridge.json)
- [Final continuation results](../artifacts/priority_bridge_20261007.ws6uCu/final_continuation.json)
- [Final precision/support results](../artifacts/priority_bridge_20261007.ws6uCu/final_precision.json)
- [Prospective sizing](../artifacts/priority_bridge_20261007.ws6uCu/final_confirmation_plan.json)
- [Development repair disclosure](../artifacts/priority_bridge_20261007.ws6uCu/DEVELOPMENT_REPAIR.md)
- [Read-only evidence validator](../scripts/validate_priority_evidence.py)
- [Final end-to-end workflow audit](../artifacts/priority_bridge_20261007.ws6uCu/final_workflow_audit.json)
- [Real-data feasibility review requirements](REAL_DATA_FEASIBILITY_PROTOCOL.md)

Final result SHA256 values:

| Artifact | SHA256 |
| --- | --- |
| Bridge | `c39c204fcd5417e59a9d3d1157cbbfc88757a726298a0b8bada193eb8aa5a865` |
| Continuation | `d826529604005905ae570aa88379f28f6e17125ef717502cc30ba09b52c9d7a0` |
| Precision/support | `e94b8c19b96e20bf27b5b2c7112f3777c80ba3f51898c6daaf9cf7fc9e1c0633` |
| Confirmation sizing | `927ad22958baed4a696049587208684929ae8d51be9b01146df57bbd2ddc9bac` |

Before real-data acquisition or clinical expansion, the professor must review
the estimand, support restrictions, policy-learning versus fixed-policy
uncertainty, multiplicity family and acceptable error/availability tradeoff.
The clinical specialist must define exposure/dose, endpoint, benefit margin and
safety/freshness rules; the custodian and privacy/ethics team must establish
obtainable fields and lawful access. No external messages or data requests were
sent. Persona remains presentation-only.

### Next decision after this implementation

1. **Missingness assumptions and identification first.** Define the defensible
   observation history, distinguish MAR from informative-loss sensitivity, and
   prespecify bounds/sensitivity parameters where required. Smaller standard
   errors cannot repair the informative-loss failure.
2. **First-stage error decomposition before more features.** Separate observed
   transition/observation error, continuation-value approximation and selection
   noise. Boundary proxies alone produced negligible change in this screen.
3. **Support-aware prospective design.** Size for raw probability precision,
   dose/history cells, later-stage survivors and bootstrap availability. Do not
   lower the support floor or accept failed resamples to improve availability.
4. **Freeze an eligible candidate and acceptance criteria, then confirm.** Keep
   the current results as consumed research-screen evidence. A large independent
   study must include full refitting and, if that is the intended target, an
   outer policy-learning loop; it cannot recycle these seeds or select the best
   method using its final truth comparisons.
