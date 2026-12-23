# Does the ensemble still win when treatment is not randomized? Protocol

Date: 2026-12-07. Status: **design approved by the project owner, implemented,
not frozen.** No development, gate or stress data exist. It was written and
implemented while the
[two-part gate study](TERMINAL_LOSS_STACK_PROTOCOL_20261116.md) (below, "the
randomized study") was running, before any of its value results had been looked
at. Modules: `terminal_confounding.py` in `simulation/`, `estimation/` and
`feedback/`; tests in `tests/test_terminal_confounding.py`.

Research only: the fictional terminal B24 worlds. No serving, clinical or
breast-cancer claim.

## Question

In real records, sicker patients get different treatments, and nobody records
the probability of the choice. Both methods currently rely on a known
probability of 0.5.

> When treatment depends on measured severity and its probabilities must be
> estimated from the data, does the ensemble still pass the two-part gate?

## What changes and what does not

Only the training data change. The worlds, outcome, N = 1,000, eleven-learner
library, weight rules and evaluator stay the same. A policy's true value does not depend on how
the training patients were treated, so the exact optimum and the assessment
trees remain valid in every scenario.

Where the current code relies on 0.5:

| Place | What it does now | What this study uses |
| --- | --- | --- |
| `validate_cohort` | rejects any other probability | a new cohort check |
| `dr_forest` | 0.5 in its contrast targets | estimated probability |
| `score_actions` (Stack-11 and the CV-chosen learner) | recorded probability, always 0.5 | estimated probability |
| LS-11's pseudo-outcome | 0.5 | estimated probability |
| The other ten learners | never use it | unchanged; they adjust only through their outcome models |

These modules are frozen, so the new versions go in new files. At probability
0.5 the new code must reproduce the frozen code exactly.

## Assignment scenarios

With h the observed history at decision t, define

`s(h) = -0.8 tanh(biomarker / 1.5) - 0.4 state - 0.3 x + 0.4 (2 previous - 1) [t > 0]`.

A lower biomarker, a worse state or a lower x makes action 1 more likely, and
patients tend to stay on their last treatment. The probability of action 1 is:

| Scenario | Probability of action 1 | Role |
| --- | --- | --- |
| **Moderate** | expit(s) | **The gate** |
| Randomized | 0.5, but still estimated | Reference |
| Poor overlap | expit(1.75 s) | Stress test, no pass/fail |
| Hidden confounder | expit(s - U) | Stress test, no pass/fail |

**The hidden confounder.** U is a fresh standard normal at each visit and is
never recorded. It also makes up part of that visit's outcome noise:
noise = 0.25 U + sqrt(0.25 - 0.0625) e, with e standard normal. The noise SD
stays 0.5, so every policy's true value is exactly unchanged; only the records
mislead. No method here can correct for U. The test shows how much is lost, not
whether a method passes.

## Design check (2026-12-07)

Simulated assignments and fixed policies only.

**Overlap** (20,000 patients per world and scenario). "Matching patients" is the
effective number per 1,000 whose four treatments all match the optimal policy.

| Scenario | 1st-99th percentile of the probability | Matching patients, range over worlds |
| --- | ---: | ---: |
| Randomized | 0.50 | 59-63 |
| Moderate | 0.14-0.87 | 19-48 |
| expit(2.5 s), rejected as too extreme | 0.01-0.99 | 1-9 |

In the shared world, expit(1.75 s) leaves about 3 matching patients per 1,000,
with 19% of observed-treatment probabilities outside 0.1-0.9. The hidden
confounder shifts the apparent effect of action 1 by about -0.18 per visit, as
large as many real effects in these worlds.

**Scores of fixed policies** (shared world, 40 cohorts of 1,000, four fixed
policies, five-fold scoring). Values are the largest absolute bias and the
largest SD over the four policies.

| Scenario | Probability used | Largest bias | Largest SD |
| --- | --- | ---: | ---: |
| Moderate | 0.5 (confounding ignored) | 0.150 | 0.134 |
| Moderate | Estimated | 0.011 | 0.186 |
| Moderate | True | 0.025 | 0.135 |
| Poor overlap | 0.5 (confounding ignored) | 0.224 | 0.134 |
| Poor overlap | Estimated | 0.251 | 1.593 |
| Poor overlap | True | 0.057 | 0.597 |
| Hidden confounder | 0.5 (confounding ignored) | 0.519 | 0.126 |
| Hidden confounder | Estimated | 0.396 | 0.123 |
| Hidden confounder | True (unknowable in practice) | 0.063 | 0.269 |

With 40 cohorts, the largest standard error of a bias is about 0.02-0.03 in the
moderate rows, 0.02-0.04 in the hidden-confounder rows and 0.02-0.25 in the
poor-overlap rows. Clear bias appears in every 0.5 row and in the
hidden-confounder row with estimated probabilities. The other three worlds
planned for this check were not completed.

Three consequences:

1. Ignoring confounding is not an option. Its bias is several times the 0.01-0.05
   gains this project tests for.
2. Poor overlap mainly threatens Stack-11 and the CV-chosen learner. Their scores
   multiply weights over four visits. LS-11's loss uses one visit's weight at a
   time. **LS-11 therefore stays in this study even if it fails the current
   one.**
3. Adjusting for recorded severity removes only about a quarter of the hidden
   confounder's largest bias (0.52 to 0.40).

## Estimating the probabilities

- One logistic regression per visit, on biomarker/5, x, y, state and previous
  treatment, with ridge penalty 1 and an unpenalized intercept. It is written in
  numpy through `backend()`, with no new third-party import.
- A patient's probability always comes from a model fitted without that patient:
  the fold's training patients for scoring and for LS-11, and the opposite half
  inside `dr_forest`.
- Estimates are clipped to 0.05-0.95. The share clipped is reported.
- The model omits the tanh curve, so it is slightly wrong, as a real one would
  be. In a 40,000-patient check with no outcome model at all, it left a bias of
  0.08 in the last visit's treatment contrast. The methods also use outcome
  models, which can remove more.

## The gate

The approved two-part gate, unchanged, applied to the **moderate** scenario with
estimated probabilities:

- **Part 1.** Averaged equally over the eight worlds, the method beats each of
  the eleven fixed learners.
- **Part 2.** Against the CV-chosen learner, it is better in each of the four GO
  worlds and less than 0.01 worse in each of the other four.
- Every test is one-sided at 0.05 and all must pass. The second method is tested
  only if the first passes.

The GO worlds were chosen under randomization. Confounding may remove the room
for improvement in one of them. That would be a real finding and would count as
a failure.

**Which method goes first** is decided by the development phase: the one with
the higher average value over the eight worlds, fixed before the study.

## Phases

| Phase | Datasets | Purpose | Time on 8 workers |
| --- | ---: | --- | ---: |
| Development | 320 (40 per world, moderate) | Order the methods, measure the spread, check for no gain | about 2-4 h |
| Gate | Sized as below, at most 2,500 | The test above | about 8-15 h if near 1,300 |
| Stress tests | 960 (40 per world in three scenarios) | Randomized, poor overlap, hidden confounder | about 6-11 h |

- **Sizing.** The expected gains come from the randomized study: half its gain in
  each GO world, and 0.01 plus any negative mean in the others. The spread is 1.1
  times the development SD. Joint Part 2 power is 0.90, with at least 100
  datasets per world. Only the method tested first is sized.
- **Stop rule.** Nothing launches if the first method's development gain is zero
  or negative in a GO world, if the randomized study leaves no gain to plan on,
  if the gate needs more than 2,500 datasets, or if either input is incomplete or
  fails its integrity checks. The owner then decides what to do next, and the
  development result is reported either way.
- **Correction made during implementation, before any data.** The approved draft
  used 20 development datasets per world for the expected gain as well, with a
  cap of 500 per world. A simulation from the first Stack-11 study's means and
  SDs showed that this would stop the study 65% of the time even if nothing had
  changed, and 89% of the time with a 25% larger SD. A gain of about 0.01 is too
  small to estimate from a small pilot.
- Development seeds are separate from all others, so development data never
  enter the test.
- Stress datasets reuse the random numbers of the first 40 gate datasets per
  world, so scenarios are compared on the same simulated patients.

## Also reported, no pass/fail

- On the first 40 gate datasets per world, the same methods using 0.5 and the
  true probability. This shows what adjustment buys and what estimation costs.
- The value lost in each stress scenario, per method and per fixed learner.
- How often a method loses more than 0.02 to the CV-chosen learner.
- The value of usual care. Beating it here is weak evidence: in all
  eight worlds the assignment rule does no better than a coin flip.
- Probability calibration, the share clipped and the number of matching patients.

## Predictions, written before any fit

- **C1.** In the moderate scenario, Stack-11 with estimated probabilities has a
  higher eight-world average value than Stack-11 scored with 0.5.
- **C2.** Under poor overlap, LS-11 has a higher eight-world average value than
  Stack-11.
- **C3.** Stack-11 loses more than 0.02 to the CV-chosen learner more often under
  poor overlap than in the randomized scenario, averaged over worlds.
- **C4.** With the hidden confounder, every method and every fixed learner has a
  lower eight-world average value than in the moderate scenario.

## Patient-agent world, separate

The patient-agent world (S1) already has severity-based usual care, but its
agent is given the true probabilities. A secondary run there would estimate them
instead, on 100 cohorts of 1,000, and compare the combination with the CV-chosen
learner. It uses a different four-learner library, so it cannot confirm Stack-11
or LS-11 and is not part of the gate. In 20 earlier cohorts the difference was
-0.0006 (SE 0.0047).

## Required tests

- At probability 0.5, with the same weight banks, the new scoring, `dr_forest` and LS-11 reproduce the frozen
  code bit for bit.
- Every probability comes from a model that excluded the patient; corrupting
  that raises.
- The logistic fit recovers known coefficients in a large sample.
- With true probabilities and good overlap, fixed-policy scores are unbiased even
  when the outcome model is wrong. With 0.5 they are not.
- The hidden confounder leaves the noise mean and SD unchanged.
- Estimation code never reads the true probability or U, except in the labelled
  true-probability comparison.
- The gate, stop rule, sizing and launch lock give the prespecified answers on
  synthetic inputs.

## Integrity

As in the current study: failed datasets stay in the denominator, at most 1% per
world may fail, any learner failure makes the verdict inconclusive, and the same
numerical checks apply. Launching needs a manifest and an explicit go-ahead.

## Decisions

The project owner approved items 1, 2 and 4 on 2026-12-07. Item 3 is open and does
not hold up this study.

1. **Gate scenario.** Moderate only. Poor overlap and the hidden
   confounder are reported without pass/fail.
2. **Gate rule.** The same two-part gate and 0.01 margin.
3. **Severity rule.** The weights in s(h) are invented. An oncologist should say
   whether "sicker patients are more often intensified" fits the decisions to be
   studied.
4. **Order of methods.** Set by the development phase.

## What this study would not establish

- That a real dataset has no important unmeasured confounder. No simulation can
  show that.
- Anything about censoring, death, missing visits or irregular visit times,
  which real data will have and these worlds do not.
- Any claim about breast cancer, real data or clinical use.
