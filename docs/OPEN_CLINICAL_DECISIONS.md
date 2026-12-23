# Open clinical decisions

October review update: the numerical tables below describe historical runs,
not the corrected-horizon assessment. The previous subgroup pooled-SE
counterfactual did not reproduce the full decision rule and must not be used
to attribute abstention to precision versus signal. The corrected routine now
reuses the actual decision rule. See `docs/P0_REMEDIATION_RESULTS.md` for current
evidence; the clinical questions remain unresolved. The current consolidated
professor draft is `PROFESSOR_DECISION_EMAIL_20261008.md`; sending is on hold at
the user's request. Earlier drafts and their review checklist are retained.

Six questions this codebase cannot answer from data, each blocking something
specific. They are written with the measurement that makes them concrete,
because the abstract form of each ("what is the right threshold?") has no
answer and the concrete form usually does.

Nothing here is a request for approval to deploy. Every item below is a
parameter that is currently set to an *illustrative placeholder*, and the
placeholders are all in the conservative direction.

---

## 1. Is the minimum-benefit rule intended at this multiplicity level?

**The decision.** `RECOMMEND` now requires the *smallest simultaneous lower
confidence bound* across every feasible comparator to exceed the care-goal
threshold (`GOAL_ACTION_THRESHOLD`, 0.02 for induction). That is a stronger and
more defensible rule than the point-gap comparison it replaced. What has not
been decided is whether it is intended *in combination with* the all-pairs
Bonferroni level.

**Why it is not a threshold question.** The two multiply. Measured on 120
simulated patients:

| quantity | value |
| --- | --- |
| mean contrast standard error | 0.0173 |
| simultaneous critical value (15 pairs, 6 arms) | 2.935 |
| mean interval half-width | **0.0507** |
| care-goal threshold | 0.02 |
| **effective point-gap bar** (threshold + half-width) | **≈0.0707** |
| mean *true* top-two gap in this population | 0.0443 |

The split is exact: the smallest point gap among recommendations is 0.0714 and
the largest among declined is 0.0686.

**Decomposing that bar is what makes the question answerable, and it refutes
the obvious reading.** At the mean contrast SE of 0.01726:

| term | contribution to the 0.0707 bar |
| --- | --- |
| ordinary pointwise 95% half-width (z = 1.960) | **0.0338** |
| care-goal minimum benefit | 0.0200 |
| what the all-pairs Bonferroni adds (z 1.960 -> 2.935) | **0.0168** |

The multiplicity correction is the *smallest* of the three. Measured: dropping
the family entirely — and waiving the singleton requirement too, which makes
this an upper bound on what it could buy — moves recommendations from **14/120
to 21/120**. It does not rescue the 100% strata, which also overlap heavily:
their union is 207 of 240 patients. **Ordinary sampling uncertainty at n=280 is
the binding term**, so the levers are cohort size and the threshold, not the
family.

**What it costs.** Pooled abstention 87.9%, and three strata at *exactly* 100%:

| stratum | n | share of cohort | abstains |
| --- | --- | --- | --- |
| TNF naive | 158 | 66% | **100.0%** |
| anti-CCP negative | 90 | 37% | **100.0%** |
| das28 >= 5.89 | 80 | 33% | **100.0%** |

The previously quoted TNF-naive pooled-SE counterfactual (0.981) came from the
superseded routine. It does not support an attribution of this abstention rate
or a claim about how quickly more data would change it.

**The question.** Three separable sub-questions, in the order they bind:

1. Should the benefit bar be applied to the **lower confidence bound** (today)
   or to the **point estimate** with a separate significance condition (the
   previous rule)? The former is more rigorous and much more conservative.
2. If the lower bound, at what **family-wise level**? The family is currently
   all 15 unordered arm pairs, defended in invariant 32 on the grounds that the
   leader is *selected* by looking at every arm. A leader-vs-each family (5
   comparisons) is the obvious alternative and is measured in invariant 32's
   table. **Expect little from this lever**: it is worth 0.0168 of a 0.0707
   bar, and invariant 32's own table shows the /5 level buying nothing over
   pointwise while costing eight points of abstention.
3. What is the **minimum clinically important difference** on this outcome
   scale at all? 0.02 / 0.05 / 0.08 by care goal are placeholders and were
   originally calibrated against a *point gap*, so they have not been
   re-derived for their current role. This is invariant 24's rule — a measured
   constant whose meaning changed needs re-measuring.

`docs/PROFESSOR_EMAIL.md` is the sendable draft of this
question; the consolidated draft is `PROFESSOR_DECISION_EMAIL_20261008.md`.
This file is the internal register of all six decisions.

**The surface, so the choice is made on evidence rather than argument.**
`feedback/decision_surface.py` runs the real `DecisionLayer` in every cell
(invariant 84). Recommendation rate, and in every single cell the agent picks
the oracle arm 100% of the time at zero regret:

| | threshold 0.00 | 0.01 | 0.02 | 0.04 | 0.06 |
| --- | --- | --- | --- | --- | --- |
| pointwise (1) | **47%** | 35% | 21% | 10% | 8% |
| leader-vs-each (5) | 34% | 23% | 14% | 8% | 5% |
| **all pairs (15, deployed)** | 29% | 16% | **11%** | 8% | 2% |

**No cell costs any accuracy.** Even at 47% the agent is never wrong, because
the singleton candidate-set requirement excludes the small-gap patients before
the threshold is consulted. So the argument for the current bar cannot be "we
would otherwise recommend the wrong arm" — on this cohort that is measurably
untrue. It has to be an argument about type-I error on the effect estimate,
which is legitimate but different.

The three 100% strata respond to the **threshold**, not the family, and no
setting rescues seronegative patients:

| | threshold 0.00 | 0.02 | 0.04 |
| --- | --- | --- | --- |
| anti-CCP negative | 83-98% | 98-100% | **100%** |
| TNF naive | 63-78% | 91-100% | **100%** |
| das28 >= 5.89 | 77-93% | 93-100% | **100%** |

**What we recommend not doing:** tuning the threshold down to raise the
recommendation rate. That is the direction invariant 32 exists to refuse. If
87.9% is too silent, the honest levers are the family size (question 2) and
cohort size (`cli power`: ~9,945 trajectories for 30% abstention under this
rule, against 400 today — a six-fold jump from the 1,641 the point-gap rule
needed, which is itself a measure of what question 1 is worth), not the bar.

---

## 2. How old may a safety lab be?

**The decision.** `SAFETY_LAB_MAX_AGE_DAYS = 90`, warn-only
(`BLOCK_ON_STALE_SAFETY_LAB = False`).

**Why it needs an answer.** `StageRecord.features` is last-value-wins with no
recency bound. Until `feature_days` was added, an ALT drawn 9,000 days before
the decision produced a clean recommendation with no flag — the feasible set
rests on ALT and eGFR, so an arbitrarily stale value could gate a
contraindication. The date is carried now and the rule reads it.

**What the measurement cannot tell you.** Every ALT and eGFR in the simulated
cohort is **0 days old** at the decision (min = median = max over 60 patients),
because the simulator writes a fresh observation at every visit. So no bound in
any plausible range fires here, and this number cannot be measured from this
cohort — it is a monitoring-practice question. 90 days is ordinary for these
two labs and is a placeholder.

**The question.** (a) What is the bound, separately for ALT and eGFR if they
differ? (b) Should a stale lab **block** or **warn**? It warns today because an
unapproved number should not become a refusal, but the fail-safe direction for
a contraindication gate is arguably to block.

---

## 3. What is the endpoint?

**The decision.** `data/endpoints.py` offers two: `ResponseTextEndpoint`
(keyword match on free text, a labelled placeholder, and what reproduces the
synthetic cohort) and `EULARResponseEndpoint` (DAS28 change plus attained
level, a published auditable definition).

The serving estimators are fit on the first and now **refuse** histories scored
by the second — `EstimationLayer.estimate` raises rather than silently treating
a differently-scaled outcome as the training scale. So the endpoint choice is
currently a hard fork, not a configuration flag, and that is deliberate.

**The question.** Which endpoint does the study use? If EULAR, the cohort has
to be regenerated and every measured constant in `CLAUDE.md` re-derived against
it — that is a re-baselining exercise, not a switch. And what is the declared
missing-outcome policy when the pre/post DAS28 pair is absent: refuse the
record, or a named, traceable fallback (`outcome_source` records which)?

---

## 4. What is the error target, and what is an option set for?

**The decision.** Interval coverage is measured at 95.0% against nominal 95%
(SE/spread 1.04). The candidate set is emitted on every declined patient and
contains the truly optimal arm in 240/240 replicated draws.

**The question.** Two halves.

*The error target.* Coverage is currently calibrated to nominal, which is the
statistically neutral choice. A clinical deployment may want asymmetric
targets — being wrong about which arm is better is not symmetric with failing
to recommend — and nothing here encodes that preference.

*The option set.* When the agent declines, it returns the candidate set: every
arm whose interval fails to exclude the leader's. Measured over declined
patients, choosing the worst arm *in the set* costs 0.0382 mean regret against
0.2055 for the worst arm on the whole menu — an 81% reduction. But the set is
explicitly **not a recommendation**, and the card says so. Is that the intended
clinical artifact for an undecided case, or should an abstention return nothing
at all? The current design is defended in invariant 32; it is a design choice
and not a measurement.

---

## 5. When a patient leaves care, has their benefit ended or is it unobserved?

**The decision.** The simulator lets a patient leave after any non-terminal
visit, more often when the current treatment is not working and more often
still on a burdensome infusion arm that is not working. There are two
defensible targets for "the value of choosing this arm now":

* **complete follow-up**: the value had the patient stayed in care. Dropout
  is missing information. This is what the serving Q-learning model estimates,
  because it is fitted with inverse-probability-of-censoring weights.
* **retained**: the value the patient actually accrues, with benefit ending at
  dropout. This is what the legacy reference `oracle_action_value`, and
  `rollout_value`, describe.

**What it changes, measured.** `feedback/qualified_reference.py` computes both
targets with the outcome and transition noise integrated (exact at the final
visit, paired Monte Carlo one visit back, Monte Carlo error at most 0.0009).
Scored against the same served intervals (`feedback.pipeline_validation`, 20
fresh fits, 800 patients, base seed 202710071, 2026-10-08):

| patients where every arm-pair interval holds the reference | legacy (retained, mean path) | retained, integrated | complete follow-up, integrated |
| --- | --- | --- | --- |
| stage 1 (169 patients) | 27.8% | 29.6% | 46.2% |
| final stage (631) | 86.4% | 85.9% | 85.9% |
| all patients | 74.0% | 74.0% | 77.5% |

Integrating the noise barely moves either target, so the legacy mean-path
shortcut was not the problem. The dropout target matters only before the
final visit, and only partly. Even against the target the model estimates,
the intervals hold for under half of stage-1 patients against a nominal 95%
for the family. The two targets disagree most on contrasts involving
rituximab, whose response, and therefore retention, varies most across
patients.

**The question.** Which target is the estimand? The answer is a clinical and
statistical judgement, not a measurement. It cannot be chosen by which one
makes coverage look better. Until it is answered, `pipeline_validation`
keeps the legacy reference as its headline and reports both integrated
targets beside it.

---

## 6. What should happen to an RA patient whose problem list carries another serious diagnosis?

**The decision.** The resolver matches the problem list against an allowlist
and routes to RA when RA is the only registered match. Nothing downstream reads
the rest of the list. Measured on the demo bundle (2026-10-06, and pinned by
`tests/test_multi_disease_routing.py`):

| problem list | result today |
| --- | --- |
| Rheumatoid Arthritis | served |
| Rheumatoid Arthritis + Malignant neoplasm of breast | served, **same recommendation and same safety flags as RA alone** |
| Rheumatoid Arthritis + Systemic lupus erythematosus | served, same recommendation |
| Malignant neoplasm of breast, or lupus, alone | refused (`UnsupportedDiseaseError`) |
| RA marked unconfirmed, refuted or entered-in-error | refused |

No safety rule, contract field or formulary hazard reads a malignancy history,
although the knowledge base mentions the JAK inhibitors' malignancy warning.

**The question.** For each case, should the agent serve, serve with a warning,
route to review, or refuse?

* An active or prior malignancy, which bears on JAK inhibitors and possibly
  other arms. If it becomes a rule, it needs a structured, verified field,
  not a string match on the problem list.
* An overlapping autoimmune disease such as lupus, where the RA arm menu and
  effect model may not describe the patient.
* Family history and negated assertions, which the allowlist already refuses
  by not matching. That is an accident of exact matching, not a designed
  behaviour.

This is a clinical and safety decision. The routing tests pin today's behaviour
so that a change is deliberate and cited, not so that it is endorsed.

---

## Where these bind

| question | blocks |
| --- | --- |
| 1 minimum benefit | the recommendation rate, and therefore whether the tool is usable |
| 2 lab freshness | enforcing a safety gate rather than reporting it |
| 3 endpoint | any use of measured outcomes; forces a full re-baseline |
| 4 error target / option set | the deployment contract in `docs/INPUT_DATA.md` §4 |
| 5 dropout target | which reference coverage is judged against; the stage-1 interval repair it implies |
| 6 comorbid problem lists | whether a malignancy or overlap diagnosis must change what is served |

None of them blocks the validation ladder, which is held shut by three
statistical blockers and `live_data` regardless of how they are answered.
