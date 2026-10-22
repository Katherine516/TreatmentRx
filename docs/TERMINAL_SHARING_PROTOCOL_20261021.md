# When does sharing a treatment effect across stages help? Protocol

Date: 2026-10-21. Status: prospective development protocol, written and
committed before any outcome of this study was generated. Research only; no
serving, clinical or breast-cancer claim. Module:
`feedback/terminal_sharing.py`; simulator `simulation/terminal_sharing.py`;
estimators `estimation/terminal_sharing.py`.

## Why this study, and what it replaces

Seven terminal-track screens (2026-10-17 to 2026-10-20) compared discrete
learners, votes and selectors across discrete worlds. Their stable findings:
voting does not beat choosing one learner; stage-adaptive learning helps in the
stage-specialist world and loses elsewhere; data-driven selection leaves that
gain unrealized and its validation gains do not survive refitting. Each screen
then refined the selector. This study stops that loop and asks the question
those results were circling, with two continuous dials instead of discrete
worlds and learners:

> Under stage heterogeneity of the treatment effect and an uncertain disease
> model, when is sharing (or partially sharing) the treatment contrast across
> decisions more reliable than estimating it separately per stage, and does a
> data-driven choice of how much to share keep its value, its post-selection
> score honesty, and a bounded loss tail when the model is wrong and when
> the policy meets a shifted population?

Scope decisions, made here because the user deferred them to defaults:

- "Sharing" means sharing **across decision stages**. Sharing across patient
  subgroups or sites is a separate axis and is not studied.
- "New patients" means **a shifted baseline population** scored with frozen
  policies. Online updating as patients accrue is out of scope.
- "Safety" means the **loss tail relative to the shared model** in benefit
  units: the frequency of losses beyond 0.02 and 0.05 and the worst observed
  loss. These are synthetic margins, not a clinical MCID or clinical safety.
- "Coverage" is **secondary**: whether the naive CV score of the selected
  candidate, plus or minus 1.96 patient-level SE, holds that candidate's exact
  value. This is post-selection and descriptive; the frozen-policy coverage
  questions were already addressed by the RA-track stage studies.

## World

Four decisions at months 0/6/12/18, endpoint B24, two actions, known uniform
randomization, no dropout or death; history, transition of the binary state and
baseline distribution as in `terminal-benefit-v1`. The treatment effect at
stage t is

`effect_t = .3 + .5x + .25z + kappa * s_t * (.2 + .6x - .5y) + omitted * x*y`,

with `s = (1, 1, -1, -1)`. kappa = 0 is exactly shared; kappa = 1 reverses the
departure between early and late stages. The departure is representable in the
Y basis; `x*y` is not, so `omitted > 0` is a disease-model error that no dial
member can fix. Earlier-stage Q functions are only approximately linear even at
`omitted = 0`, because future values depend on the state transition.

Every studied policy acts on (stage, x, y, state, previous treatment) only and
the state transition never reads the biomarker. Policy values are therefore
computed by exact finite-state recursion, as is the optimal value. There is no
rollout Monte Carlo error; every MCSE is between-dataset variation. Each fitted
model's choices on its own training rows are checked against its value table;
any mismatch is reported.

Shifted population: x levels weighted (.1, .2, .3, .4), y levels (.4, .3, .2,
.1) over (-1, -.5, .5, 1); training is uniform. Selection never sees it.

## Learners

The dial is the existing partially pooled Y learner with its stage-departure
penalty exposed: lam in {0.1, 1, 3, 10, 30, 100, 300, 1000, 3000}, plus the
exact shared model (lam = infinity). All dial members use the same joint
fixed-point fit, so moving along the dial changes only how much is shared. The
historical default (lam = 50) is unchanged for every earlier study.

Reported comparators: shared; least pooled (lam = 0.1); backward stage-specific
Y Q-learning, which also changes the fitting scheme and is therefore not a dial
member; and three dial choices:

- **CV argmax** (primary): five patient-level folds, held-out sequential
  augmented scores with known propensities, highest mean; ties toward more
  pooling.
- **CV one-SE** (secondary): the most pooled candidate within one paired SE of
  the best on the same scores.
- **Oracle lambda** (achievable, not deployable): the dial member with the best
  exact value for that dataset, chosen with hindsight. The best fixed lam for a
  whole cell is also reported.

## Design

Development: kappa in {0, .25, .5, 1} x omitted in {0, .6} x N in {300, 1000},
20 independently seeded datasets per cell, 320 datasets. Seeds are SHA-256
derived from `terminal-sharing-v1/development/...`, disjoint from every earlier
namespace; tests use `fixture` only. Failures stay in the attempted
denominator and are listed. The runner refuses to overwrite an output root and
resumes only with an identical source, configuration and protocol.

## Primary and secondary quantities

Primary: regret (exact optimal minus exact policy value) of CV argmax, and its
paired contrast with the shared model, per cell. Secondary: the share of the
shared-to-oracle-lambda regret gap that CV closes; loss frequency beyond each
margin; worst loss; the same contrasts in the shifted population; naive
selected-score coverage of the fold-policy value (what the score scored) and of
the full refit (what would be used); selection distributions.

## Predictions, written before the pilot

Evaluated mechanically by `predictions()`; failures are retained and reported.

- **P1** At kappa = 0, omitted = 0, least pooling is no better than sharing at
  both sizes (mean contrast <= 0).
- **P2** At kappa = 1, omitted = 0, N = 1000, least pooling beats sharing.
- **P3** At kappa .25 or .5 (omitted = 0), the best fixed lam for some cell is
  interior: neither least pooled nor shared.
- **P4** At kappa = 1, omitted = 0, N = 1000, CV argmax closes at least half of
  the shared-to-oracle-lambda regret gap.
- **P5** In every cell with kappa <= .25, the one-SE rule loses more than 0.02
  to sharing no more often than CV argmax.
- **P6** Adding the omitted modifier changes CV argmax's mean contrast with
  sharing by less than 0.02 in every (kappa, N) cell: the sharing conclusion is
  robust to this model error.
- **P7** In every cell where CV argmax's contrast with sharing exceeds two
  MCSE, its sign is the same in the shifted population.
- **P8** The selected candidate's CV score exceeds the exact value of the
  fold-trained policies it scored, on average, in every cell (winner's curse).

## What this study cannot establish

Twenty datasets per cell is a development screen: it can locate a crossover, not
confirm one. A confirmation needs a frozen source hash, a reviewed primary
contrast and loss tolerance, and replicate counts sized from this pilot's
paired SDs. No result here licenses a default change, a serving change, or a
clinical or breast-cancer claim.

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing --output-dir artifacts/terminal-sharing-dev-v1 --jobs 8
```
