# Stage sharing: P6 mechanism probe and confirmation sizing. Protocol

Date: 2026-10-21. Written and committed before the probe's outcomes were
generated, except for the one disclosed check below. Research only. Follows
[the development results](TERMINAL_SHARING_RESULTS_20261021.md). Module:
`feedback/terminal_sharing_probe.py`.

## Decision already made

**CV argmax is frozen as the primary selector** (user decision, 2026-10-21).
The accepted cost is a 15-20% chance of losing more than .02 to sharing at
N = 300 when sharing is right. The one-SE rule stays a reported secondary. No
selector is retuned in this probe.

## Question

Development prediction P6 failed: the omitted x*y modifier enlarged sharing's
loss when kappa > 0 (shared regret +.25 versus +.13 for least pooling at
kappa = 1, N = 300). The interaction appeared at both N = 300 and N = 1000 and
not at kappa = 0. Two explanations:

- **Structural.** The Y-basis learners cannot see x*y, so the omitted term
  barely changes what they learn; it changes how costly each wrong decision is.
  Averaging stage departures then misclassifies more states that carry large
  effects. Prediction: the interaction persists with effectively infinite data.
- **Estimation.** The omitted term adds residual noise that hurts a pooled fit
  more than a stage-specific one. Prediction: the interaction shrinks toward
  zero as N grows.

**Disclosed prior look.** Before writing this, a single timing check fitted
shared and least-pooled learners at N = 40,000 with kappa = 1, omitted in
{0, .6}, one ad hoc seed outside every study namespace. The interaction was
about +.09. No prediction below concerns that cell; Part A recomputes it on
the probe namespace and reports it, but does not count it as a test.

## Part A: large-N limits (structure versus estimation)

N = 40,000, three seeds per setting, learners shared, pool_30 and pool_0.1,
valued exactly. kappa in {0, .25, .5, 1}; omitted in {0, .3, .6, .9}; two
shapes of the omitted modifier: **constant** (`omitted * x*y` at every stage,
the development shape) and **stage-varying** (`omitted * s_t * x*y`, reversing
between early and late stages like the departure). Let
`D(kappa, omitted) = regret(shared) - regret(least pooled)`; the interaction is
`I = D(kappa, omitted) - D(kappa, 0)`.

## Part B: fresh-seed replication at study sizes

The development pipeline unchanged (CV argmax primary, one-SE secondary), on
the fresh `probe` seed namespace: kappa in {0, .25, .5, 1} x {omitted 0,
omitted .6 constant, omitted .6 stage-varying} x N in {300, 1000}, 20 datasets
per cell, 480 datasets. Failures stay in the denominator.

## Predictions

- **Q1 (replication).** At kappa = 1 with the constant modifier, adding it
  raises CV argmax's mean contrast with sharing by more than .02 at both N.
- **Q2 (structural).** At N = 40,000, the constant-modifier interaction
  `I(kappa = .5, omitted = .6)` exceeds .02, and `|I(0, omitted)|` is below .01
  for every omitted level.
- **Q3 (learners are blind to x*y).** At N = 40,000 with the constant modifier
  at .6, the shared and least-pooled decision tables agree with their
  omitted = 0 tables in at least 90% of (stage, state) cells at every kappa.
- **Q4 (dose response).** At N = 40,000, kappa = .5 and kappa = 1, the
  constant-modifier interaction increases monotonically over omitted
  .3, .6, .9.
- **Q5 (shape).** The stage-varying modifier's interaction at N = 40,000,
  kappa = 1, omitted = .6 has the same sign as the constant modifier's.
- **Q6 (direction is robust).** In every Part B cell with kappa >= .5, CV
  argmax's mean contrast with sharing is positive.

## Confirmation sizing (computed, not launched)

The confirmation's primary hypotheses, for CV argmax against sharing:

- **H1 gain.** In each kappa >= .5 cell, mean contrast > 0; one-sided, Holm
  across cells, familywise .05.
- **H2 non-inferiority without heterogeneity.** At kappa = 0, omitted = 0, each
  N: mean contrast > -.01; one-sided, Holm with H1.
- **H3 loss tail.** At kappa <= .25, N = 300, each omitted setting: the true
  frequency of losses beyond .02 is below .25. That is the accepted 15-20%
  plus a .05 margin, which is this protocol's choice and is flagged for review.
  Exact one-sided binomial bound at .05.

Replicates per cell are sized for 80% power per hypothesis, using paired SDs
and loss frequencies pooled from the development and Part B records
(planning only; neither is confirmation evidence). H1 and H2 use a
Bonferroni-sized critical value, conservative for Holm. H3 plans with a loss
frequency of max(observed, .20), the top of the accepted range, because 20-40
datasets estimate it poorly. A cell whose planning mean is on the wrong side
of its null is reported as not sizable rather than given a huge N. The
confirmation grid is the Part B grid. The confirmation then uses
the maximum over primary cells, rounded up to a multiple of 10, a new seed
namespace, a frozen source commit and its own protocol. Launching it needs a
separate go-ahead.

## Scope

Development and mechanism evidence only. No default, serving or clinical
change. If the mechanism is structural, P6's claim (that misspecification
leaves the sharing contrast unchanged) was the wrong expectation, and the
confirmation's claims are stated per misspecification setting, not pooled.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing_probe --output-dir artifacts/terminal-sharing-probe-v1 --jobs 8
```
