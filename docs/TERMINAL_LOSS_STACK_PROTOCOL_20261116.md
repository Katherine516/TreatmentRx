# Does the ensemble decide better than any single algorithm? Two-part gate: protocol

Drafted 2026-11-16 for the loss-fitted stack (LS-11). Revised 2026-12-07, when
the project owner approved the two-part gate below. **No study data exist.**
The code and one fixture run exist (see "Implementation notes").

Freezing means writing `docs/results/terminal_loss_stack_manifest.json`, which
pins the source, this text and the configuration. Launching is a separate act
that needs `--launch` and an explicit go-ahead.

**Disclosure.** The gate was written after the first Stack-11 study had been
seen, including a post hoc check that those data would meet it. It is softer
than "beat the best learner in every world", which Stack-11 did not meet. That
is why it is tested only on new datasets. The professor has not yet been told of
this gate and should be. If the gate fails, the failure is reported and the gate
is not adjusted.

Research only: the fictional terminal B24 worlds. No serving, clinical or
breast-cancer claim. Planned modules: `estimation/terminal_loss_stack.py` and
`feedback/terminal_loss_stack.py`; tests in `tests/test_terminal_loss_stack.py`.

## Why this study

The [learned Stack-11 study](TERMINAL_STACK_LEARNING_RESULTS_20261023.md) chose
weights as the highest cross-validated policy value among 854 fixed vectors. The
evidence locates its shortfall in that search, not in refitting:

- The selected candidate's cross-validated score exceeded its assessment value
  on average in every world.
- In the [score audit](TERMINAL_SCORE_AUDIT_RESULTS_20261023.md), the
  cross-validated relative-gain error was 0.010-0.104, against 0.003-0.007 for
  independent scoring.
- The 854-vector bank was more optimistic than a 12-vector bank in every world.
  More candidates meant more noise rewarded.

The value of an argmax policy is a step function of the weights, so small score
noise decides which vector wins. This study makes **one change**: the weights
are fitted to a smooth cross-validated loss on the treatment contrast, pulled
toward equal weights. The learners, folds, deployment rule and evaluator are
unchanged.

The study now tests two methods, in this order: the existing learned Stack-11,
then LS-11.

> Does the ensemble lead to better decisions than every fixed algorithm,
> averaged over the eight worlds? And compared with the learner a practitioner
> would pick by cross-validation, is it better where learners complement each
> other and less than 0.01 worse elsewhere?

## Why the loss is honest here

Every stage is randomized with known probability 0.5. Let Γ be the doubly robust
contrast pseudo-outcome (`terminal_headroom.aipw_contrast`), built from any
outcome models μ̂0 and μ̂1 fitted without the patient. Then E[Γ | h] is the true
contrast τ0(h) whatever μ̂0 and μ̂1 are, so for any candidate contrast τ

`E[(Γ - τ(h))^2] = E[(τ0(h) - τ(h))^2] + E[Var(Γ | h)]`.

The held-out squared error therefore ranks candidate contrasts by their mean
squared error, up to a constant that does not depend on the candidate. The
outcome models change only its variance.

Two limits are declared:

- At stages before the last, τ0 is the contrast under the continuation built
  into the pseudo-outcome (below), so the property holds only as far as that
  continuation is right.
- Contrast error is a surrogate. Decisions depend on the contrast's sign near
  zero, which the loss weights no more than anywhere else. The study measures
  decisions; it does not assume the surrogate tracks them.

## World, data and learners (unchanged)

- The same eight worlds: nonlinear, complementary, stage specialists and region
  specialists are the **GO worlds**; shared, delayed, near ties and stage-varying
  are the **no-harm worlds**.
- N = 1,000, decisions at months 0/6/12/18, two actions, known uniform
  randomization, outcome B24.
- The same eleven learners from `terminal_headroom.fit_library`, with the same
  failure rule.
- The fold design and fold fits are exactly those of `terminal_stack.fit_stack`:
  two repeats of five patient folds. They are obtained through its existing
  `trace` argument, so the new method, learned Stack-11 and the CV-chosen learner
  share every fit.

## Method: loss-fitted Stack-11 (LS-11)

**Level-one data.** For repeat r, each held-out patient i of fold f, and each
stage t = 0..3, take that fold's learners, which were fitted without i:

- τ_k = Q_k(h_t, 1) - Q_k(h_t, 0) for each available learner k.
- μ̄_a = the mean over learners of Q_k(h_t, a), for a = 0 and 1.
- **Continuation pseudo-outcome.** Ỹ_3 = B24. For t < 3:
  Ỹ_t = B24 + Σ_{s>t} [max(τ^β_s, 0) - A_s τ^β_s], where τ^β_s = Σ_k β_k τ_k at
  stage s. This is the observed outcome plus the estimated regret of the
  observed later actions relative to the stack's own later actions, the same
  backward correction dWOLS uses.
- Γ_t = `aipw_contrast(μ̄_0, μ̄_1, A_t, Ỹ_t)` with propensity 0.5.

This gives 2 repeats × 1,000 patients × 4 stages = 8,000 rows per dataset, with
11 columns.

**Fit.** Find β ≥ 0 minimizing

`Σ_rows (Γ - Σ_k β_k τ_k)^2 + λ Σ_k (β_k - β̄)^2`, where β̄ is the mean of β.

- This is solved as nonnegative least squares on the augmented system
  (Lawson-Hanson), in numpy through `backend()`, with no new third-party import.
- β has a free scale because the regret terms need it. Actions use only the
  sign, so the deployed weights are w = β / Σβ.
- λ = λ0 × the mean diagonal of the level-one Gram matrix, with
  λ0 ∈ {0, 0.01, 0.03, 0.1, 0.3, 1, 3, 10, ∞}. Here ∞ means equal weights with a
  fitted scale.
- λ0 is chosen by 5-fold cross-validation over patients on the level-one rows.
  All of a patient's rows go to one inner fold, split from the `inner` stream.
  The smallest held-out loss wins, and ties within 1e-12 relative go to the
  larger λ0.

**Passes.**

- Pass 1 builds Ỹ with the equal-weight stack's contrast.
- Passes 2 and 3 rebuild Ỹ with the previous pass's β and refit, λ0 included.
- Pass 3's weights are deployed. The L1 change in w from pass 2 to pass 3 is
  recorded as a convergence diagnostic and changes nothing.

**Fallback.** If Σβ = 0, equal weights are deployed and the event is recorded.

**Deployment, as for Stack-11.** The eleven learners are refitted on all 1,000
patients (`fit_stack`'s full fit). Each stage acts on the sign of Σ w_k τ_k, and
an exact zero chooses action 0. The fitted loss is a training criterion, not
evidence of performance.

**Secondary methods.** These come from the same level-one data at no extra
fitting cost:

- **NNLS-11:** λ0 fixed at 0. It shows whether the pull toward equal weights
  matters.
- **Loss-chosen single:** the learner whose one-column fit has the smallest
  cross-validated level-one loss.

## Comparators

All comparators are refitted on the full cohort and valued on the same
particles.

- **Part 1 of the gate:** each of the eleven fixed learners.
- **Part 2 of the gate:** the CV-chosen single learner. This is the best single
  learner by the completed study's cross-validated value scores (`fit_stack`'s
  `single`), unchanged.
- **Also from `fit_stack`, unchanged and descriptive:** one-SE Stack-11 and the
  equal stack.
- **Descriptive only:** the hindsight-best fixed learner in each world (the
  largest mean assessment value, chosen after the run), and the exact optimum.

## Evaluation

As in the completed study, each dataset draws one 8,000-particle assessment
tree. Every policy is valued along its exact action paths on the same
particles, so all comparisons are paired.

No selection tree is drawn, and no simulator-chosen stack is computed. Where a
share of headroom is reported, it uses the screen's pinned headroom values.

## The gate (approved 2026-12-07)

> **Part 1.** Averaged equally over the eight worlds, the ensemble's mean benefit
> is higher than that of each of the 11 fixed algorithms.
>
> **Part 2.** Compared with the learner picked by cross-validation, the
> ensemble's mean benefit is higher in each of the four complementary worlds, and
> less than 0.01 lower in each of the other four.
>
> Every test is one-sided at 0.05, and all must pass. Stack-11 is tested first;
> LS-11 is tested only if Stack-11 passes. Failed datasets and numerical checks
> follow the existing integrity rules.

"The four complementary worlds" are the GO worlds, fixed earlier by the separate
headroom screen. The same tests apply to each method m (Stack-11, LS-11).

- **Part 1, eleven tests.** For learner k, let δ_wk be the mean of V(m) - V(k) in
  world w. H0: (1/8) Σ_w δ_wk ≤ 0. The estimate is the unweighted mean of the
  eight world means, whatever their dataset counts. Its standard error is
  stratified by world, with Welch degrees of freedom.
- **Part 2, eight tests.** Δ_w is the mean of V(m) - V(CV-chosen single). H0 is
  Δ_w ≤ 0 in each GO world and Δ_w ≤ -0.01 in each no-harm world. Each is a
  one-sided paired t-test with R_w - 1 degrees of freedom.
- **No multiplicity correction.** A method passes only if all 19 nulls are
  rejected, so wrongly passing it requires wrongly rejecting a true null, at
  most 0.05. The fixed order keeps that bound across the two methods. The
  individual tests are not separate claims.
- **Verdicts.** Each method is `passed`, `failed` or, if integrity fails,
  `inconclusive`. If Stack-11 does not pass, LS-11 is `not_tested` and its
  results are descriptive.

The 0.01 margin was fixed before the first Stack-11 results. It is synthetic,
about 1% of the outcome's random SD, and not clinical. It applies to a world's
**average**, not to each dataset: how often a dataset loses more than 0.02 is
reported but is not pass/fail.

## Integrity, fixed now

- **Failures.** Failed datasets stay in every denominator. If more than 1% of a
  world's datasets fail, that world's Part 2 test and all of Part 1 are not
  rejected.
- **Learner failures.** A learner missing from any dataset cannot be claimed
  beaten, and any learner failure makes the verdict inconclusive.
- **Numerical checks per dataset, as before:**
  - (a) the exact optimal policy's particle value lies within 3 MCSE of its exact
    value;
  - (b) the vectorized evaluator equals direct evaluation for every learner, for
    LS-11 and for learned Stack-11.
- **Disposition of (a), declared before any run.** The completed study left two
  such flags unresolved. About 0.27% of checks exceed 3 MCSE by chance.
  - Integrity holds if no check exceeds 5 MCSE, and if the number beyond 3 MCSE
    is at most the 99.9th percentile of Binomial(D, 0.0027) for D completed
    datasets. That percentile is 10 at the planned D = 1,295 and is recomputed
    for the final D.
  - Every flag is still reported.
  - Any mismatch in (b) fails integrity.
- **Level-one honesty.** Every level-one row comes from a fold model whose
  training ids exclude that patient. This is asserted, and corrupting it raises.
- **Truth.** The estimation module reads observed trajectories only. Truth,
  particle trees and reference values are reachable only from the feedback
  module, after every fit in a dataset is complete.

## Secondary quantities

Per world, each with its between-dataset MCSE:

- **Paired differences:** LS-11 minus each of learned Stack-11, one-SE Stack-11,
  the equal stack, NNLS-11, the loss-chosen single learner and each learner.
  Also LS-11 minus the hindsight-best learner, which is descriptive and is the
  summary the email promised.
- **Loss tail:** the share of datasets with d_i < -0.02 and with d_i < -0.05,
  and the worst d_i. The same is reported for learned Stack-11 against the
  CV-chosen learner.
- **Weights:** the chosen λ0; how often the fit is near a single learner (largest
  w ≥ 0.95); the number of learners with w > 0.05; and the change from pass 2 to
  pass 3.
- **Headroom realized:** in GO worlds, LS-11 minus the hindsight-best learner,
  divided by the screen's Stack-11 headroom.
- **Oracle regret** of every policy.

## Predictions, written before any run

These are evaluated mechanically. Failures are retained and reported.

- **L1.** LS-11's loss tail (d_i < -0.02 against the CV-chosen learner) is
  smaller than learned Stack-11's in at least three of the four no-harm worlds.
- **L2.** LS-11 minus learned Stack-11 is at least 0 on average in at least
  three of the four no-harm worlds.
- **L3.** In every GO world, LS-11 keeps at least half of learned Stack-11's
  mean gain over the CV-chosen learner.
- **L4.** In every world, LS-11 is near a single learner less often than learned
  Stack-11.
- **L5.** Inner cross-validation picks λ0 > 0 in more than half the datasets in
  every world. LS-11's loss tail is no larger than NNLS-11's in at least three of
  the four no-harm worlds.

## Sizing

Planning inputs come from the completed study's paired differences of learned
Stack-11 against the CV-chosen learner. They are used only for planning; nothing
is tested on those datasets.

- **Planning SD:** 1.25 × that SD, because LS-11's own spread is unknown.
- **Planning effect, GO worlds:** half of learned Stack-11's mean gain over the
  CV-chosen learner.
- **Planning effect, no-harm worlds:** the distance to the margin, assuming LS-11
  is no better than learned Stack-11, that is 0.01 + min(0, its mean).
- **Requirement:** one-sided α = 0.05 per test, because all must pass. R_w is
  set per world so that the joint power of the eight independent Part 2 tests is
  at least 0.90, with a floor of 100 datasets per world so that loss tails can be
  estimated.

| World | Stack-11 − CV-chosen (completed) | Its SD | Planning SD | Planning effect | n at 90% | R_w | Power at R_w |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Nonlinear | +0.0101 | 0.0227 | 0.0284 | 0.0051 | 271 | 396 | 0.971 |
| Complementary | +0.0532 | 0.0427 | 0.0534 | 0.0266 | 35 | 100 | 1.000 |
| Stage specialists | +0.0212 | 0.0380 | 0.0475 | 0.0106 | 173 | 253 | 0.971 |
| Region specialists | +0.0398 | 0.0397 | 0.0496 | 0.0199 | 54 | 100 | 0.991 |
| Shared | +0.0021 | 0.0165 | 0.0206 | 0.0100 | 37 | 100 | 0.999 |
| Delayed | -0.0045 | 0.0150 | 0.0187 | 0.0055 | 100 | 146 | 0.971 |
| Near ties | +0.0013 | 0.0063 | 0.0079 | 0.0100 | 6 | 100 | 1.000 |
| Stage-varying | -0.0001 | 0.0190 | 0.0238 | 0.0099 | 50 | 100 | 0.994 |

- **Total:** 1,295 datasets, with a joint Part 2 power of 0.901 for one method.
  Passing both methods is less likely than passing the first.
- **Part 1 is not sized separately.** In the completed study, Stack-11's smallest
  average gain over a fixed learner was many standard errors above zero.
- **Runtime:** about 15 hours on 8 workers at the fixture's 330 s per dataset.
- **Binding worlds:** nonlinear, stage specialists and delayed.
- **Pinned input:** `artifacts/terminal-stack-learning-v1/summary.json`,
  SHA-256 `2d55ea1f08a0b9cc8bfe07e8014fd3296d68770d5864525582eb14b127c39634`.
  The headroom values come from `artifacts/terminal-headroom-v1/summary.json`,
  SHA-256 `a0f420fd3796bb0b91192696ac9d19e8962f6b1ab2401587a11d783fabe2b432`.
- `plan_sizes()` must reproduce this table from the pinned files. The runner
  refuses to start if the hashes or the table differ.

## Design, seeds and integrity of the run

- **Seeds** are SHA-256 derived from
  `terminal-loss-stack-v1/{phase}/{world}/{replicate}/{role}`. The roles are
  `train`, `fit`, `folds`, `weights`, `inner` and `assessment`; the phases are
  `fixture` and `study`. The namespace is disjoint from every earlier one.
- **Archive and resume.** The runner archives the source identity, the
  configuration, this protocol's hash and the sizing inputs' hashes. It refuses
  to overwrite an output root, and resumes only with an identical source and
  configuration. No seed is replaced.
- **Environment.** The pinned `terminal-research` extra on Python 3.9 or 3.11,
  never 3.12+, with one BLAS/OMP thread per worker. The run is detached, from a
  worktree at the frozen commit.
- **Fixture run.** One dataset per world with fixture seeds, inspected for
  integrity and timing only.

## Required tests before the study

- **Reproduction:** with one available learner, LS-11 reproduces it. With
  λ0 = ∞, it reproduces the equal stack's actions.
- **Solver:** it matches brute-force active-set enumeration on small random
  problems, and β stays nonnegative.
- **Recovery:** on a fixture library that includes the oracle contrast as one
  column, the fitted weight concentrates on that column as N grows.
- **Honesty:** level-one rows are patient-disjoint from their fold models, and
  corrupting that raises. Inner folds keep each patient's rows together.
- **Ties:** tied λ0 values choose the larger one.
- **Frozen arithmetic:** `fit_stack`'s selected weights, CV scores and
  patient-score hash are bit-identical with and without the new module.
- **Sizing and gate logic:** `plan_sizes()` reproduces the sizing table. Both
  parts of the gate, the testing order and the integrity disposition, including
  the binomial flag rule, give the prespecified answers on synthetic inputs.
- **Launch control:** the study refuses without a manifest, with a mismatched
  one, and without `--launch`.
- **Preservation:** seed namespaces are disjoint. `terminal_stack`,
  `terminal_headroom`, `terminal_revision` and `terminal_ensemble`, and every
  stored artifact, are unchanged.

## Implementation notes (2026-12-02, fixture development)

The planned modules and tests now exist:
`estimation/terminal_loss_stack.py`, `feedback/terminal_loss_stack.py` and
`tests/test_terminal_loss_stack.py`. The gate, sizing and launch control were
revised on 2026-12-07; the LS-11 method was not.
Writing the code settled these details, which the text above left open. Each
is part of the protocol to be frozen.

- **Sizing grid.** π is the smallest per-test power on a 0.001 grid whose
  eight tests reach joint power 0.90. R_w is the smallest count giving power π,
  floored at 100. π = 0.971 gives the table above.
- **Penalty scale in inner folds.** λ = λ0 × the mean diagonal of the Gram
  matrix of the rows being fitted, so an inner fit uses its own training rows.
- **Infinite λ0.** It deploys exactly 1/K per learner, so its actions are
  bit-identical to the equal stack.
- **A zero fit inside a pass.** If Σβ = 0 in a pass, the next pass builds Ỹ
  from equal weights at the equal stack's scale, β = 1/K. That is the weight
  that would be deployed. Every such event is counted.
- **NNLS-11** runs the same three passes, continuing with its own β.
- **Loss-chosen single.** It is fitted on LS-11's final-pass level-one rows,
  with the same inner folds. Ties go to the earlier learner in library order.
- **Planned counts are the denominator.** A world's test counts every planned
  dataset. A missing record counts as a failure, as a failed one does.
- **Disclosed limitation.** In passes 2 and 3, Ỹ uses the previous pass's β,
  which was fitted on all patients. The inner folds that choose λ0 are
  therefore patient-disjoint in their fits but not in their pseudo-outcomes.
  The effect is a small optimism in the λ0 choice. It does not touch the
  assessment, which uses independent particles.

**Fixture run (2026-12-02).** One dataset per world, fixture seeds, N = 1,000,
eight workers on one machine. Output is in `artifacts/terminal-loss-stack-fixture`.
It was run to check integrity and timing. **Disclosure:** the per-world value
differences, chosen λ0 and predictions were also displayed during that check, so
the run was not inspected "for integrity and timing only", as the design
section says. One dataset per world cannot support a conclusion, no method or
sizing choice was changed after seeing them, and the study's seeds are
disjoint. They are not reported here.

- 8/8 datasets completed and no learner failed.
- Vectorized evaluation equalled direct evaluation for every learner, for LS-11
  and for learned Stack-11.
- Every oracle check was within 1.7 MCSE. Integrity passed.
- Each dataset took 326-330 s:
  - `fit_stack`: 173 s;
  - the LS-11 fit: 10-11 s;
  - learner predictions on the tree: 75 s;
  - direct-evaluation checks: 70 s.
- At this rate, the planned 1,295 datasets need about 15 hours on 8 workers.

**Second fixture run (2026-12-07), after the gate revision.** Same fixture seeds,
output in `artifacts/terminal-loss-stack-fixture-v2`. 8/8 datasets completed,
integrity passed, and every learner value, policy value and selected weight
equals the first run's. Each dataset took about 233 s, so the study should take
about 11 to 15 hours on 8 workers. With one dataset per world every gate test has
p = 1, so the printed verdict `failed` is expected and means nothing. The study
phase refused to start without a manifest, even with `--launch`.

## Decisions settled by the project owner, 2026-12-07

1. The eight worlds count equally in Part 1.
2. Part 1 needs a one-sided p < 0.05 against each of the eleven learners.
3. The GO worlds are the four fixed by the headroom screen.
4. The margin is 0.01 on each world's average.
5. Both parts must pass.
6. Stack-11 is tested first, then LS-11.

## What this study does not establish

- Anything under confounded treatment assignment. Treatment here is randomized
  with known probability 0.5, which the LS-11 loss relies on. If the gate passes,
  confounded worlds with estimated propensities come next, before real data.
- Anything beyond these eight fictional worlds at N = 1,000, or any claim about
  breast cancer, real data or clinical use.
- Calibrated uncertainty for individual recommendations.
- Anything about the patient-agent loop. Its S1 world lacks headroom, so
  carrying this weight rule into the loop's 35-vector grid would be a separate
  prespecified test.
- A change of default. A passing result does not by itself change a learner, selector or
  serving rule.

## Relation to other work

The score audit's ordered next steps were:

1. matched scoring roles;
2. a regularized fitted-Q comparison on fixed policies;
3. a structured candidate bank;
4. a whole-procedure evaluation.

This protocol departs from that order. Instead of restructuring the bank, it
removes the value search from weight choice. It is a whole-procedure evaluation
of that one change. Steps 1 and 2 sharpen value scoring; LS-11 does not use
value scores to choose its weights, so they are not prerequisites here. They
remain useful for the learned-Stack-11 comparator.

Methodological background:

- nonnegative stacked regression (Breiman, 1996);
- contrast losses under known randomization (Nie and Wager's R-learner);
- [Super-learning of an optimal dynamic treatment rule](https://pmc.ncbi.nlm.nih.gov/articles/PMC6056197/).
