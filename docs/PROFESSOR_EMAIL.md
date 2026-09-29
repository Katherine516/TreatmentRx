# Draft email: the four parameters only a clinician can set

`docs/OPEN_CLINICAL_DECISIONS.md` is the internal register of these four. This
file is the **sendable draft** — the same questions written to be answered by
someone who has not read the codebase.

Every number below is from the current synthetic six-arm serving path
(`cli subgroups`, 240 patients, seed 4242; `cli audit`, 120 patients;
`feedback/decision_surface`). They are software diagnostics on a simulated
cohort. None is a clinical study, and none is a proposed RA minimum clinically
important difference.

Three things this draft is built to do, because the previous version did none
of them and was correspondingly hard to reply to:

* **Put each question under its own heading**, so the reply can be four short
  answers rather than one essay.
* **Give each a current default and a named alternative**, so the professor is
  reacting rather than generating. A blank "what should the threshold be?" has
  no answer; "we currently require 0.46 SD — too strict, about right, or too
  lax?" does.
* **Say which question blocks which**, because the endpoint has to be settled
  before the other three can even be stated in units.

Replace the bracketed placeholders before sending.

---

## The email

**Subject:** Four parameters I can't set from the data — RA treatment-sequencing prototype

Dear [Professor],

I have a research prototype that recommends treatment sequences for rheumatoid
arthritis from simulated data. The statistics are in reasonable shape, but four
parameters in it are placeholders I chose to make the code run, and none of
them is the kind of thing data can settle — they are clinical and value
judgments. I would rather have them wrong on purpose and labelled than wrong by
accident.

Each one below has what I currently use and a specific question. **Reacting to
the defaults is much more useful to me than starting from scratch**, and a
one-line answer to each is plenty. I have attached a two-page note with the
supporting numbers if any of them warrant more.

One ordering note: **question 1 determines the units for questions 2 and 3**, so
if only one gets answered, that is the one worth your time.

### 1. What is the outcome?

Right now a stage's outcome is a keyword match on a free-text response field,
mapped to a number between 0 and 1. That is a placeholder and it is labelled as
one in the code. The alternative already implemented is **EULAR response**
computed from the DAS28 change across the stage and the level attained.

*Question:* should this be EULAR response, or something else — ACR20/50/70,
CDAI, SDAI, a HAQ-DI change? And **over what horizon** after the decision:
3 months, 6 months, at the next visit whenever it falls?

*Why it blocks the rest:* every other number here is denominated on this scale.
Change the endpoint and the thresholds below have to be re-elicited, not
converted.

### 2. How much benefit is worth acting on?

The agent recommends an arm only when the **lower** bound of its confidence
interval against every alternative exceeds a minimum-benefit threshold. I use
0.02 outcome units for induction, and 0.05 / 0.08 / 0.10 for maintenance,
toxicity control and quality of life. All four are illustrative.

Stated in standard deviations of the outcome, which is probably the more
answerable form — the outcome SD on my held-out data is 0.153:

| | outcome units | in SD |
| --- | ---: | ---: |
| my stated threshold (induction) | 0.020 | **0.13** |
| the typical gap between the best two arms | 0.044 | 0.29 |
| **what a patient actually has to show before I recommend** | **0.071** | **0.46** |

The third row is the one that matters, and it surprised me. Because the
threshold is applied to a *lower confidence bound* rather than to the estimate,
the effective requirement is the threshold plus the width of the interval. So
although my stated threshold reads as negligible (0.13 SD, below Cohen's 0.2
for a "small" effect), the bar the agent actually enforces sits at **0.46 SD** —
almost exactly the half-a-standard-deviation rule often used as a distribution-
based MCID.

*Question:* is "a moderate (≈0.5 SD) benefit, demonstrated with confidence" the
right standard for recommending one RA treatment over another — too strict,
about right, or too lax? And should the threshold differ by care goal the way I
have it, or is that a distinction without a difference?

*A subtlety I would value your view on:* an MCID elicited as "how much benefit
matters" is normally compared against an **estimate**. I am comparing it against
a **lower bound**, which already builds in caution. Using the same number in
both roles may be double-counting conservatism, and I suspect the threshold
should be smaller in the role I am using it in.

### 3. How much evidence before the tool is allowed to speak?

With six arms, the leading arm is chosen by looking at all of them, so I apply a
Bonferroni correction across all 15 arm pairs. The consequence is that the agent
declines to recommend for **88%** of patients, and for three overlapping
subgroups — seronegative, TNF-naive, and high disease activity, together 207 of
240 patients — it declines for **100%** of them.

I want to be careful not to present that as a failure, because on this simulated
data it is not: when the agent does recommend, it picks the truly best arm
**100%** of the time. But I checked what happens if I loosen the rule, and the
result is worth your attention — **at every setting I tried, down to no
correction and no threshold at all, it still picks the best arm 100% of the
time**, while recommending for up to 47% of patients.

So on this cohort the conservatism is not buying accuracy. It is buying control
over how often the tool makes a claim it cannot support. That is a legitimate
thing to buy, but it is a different argument, and it is a governance question
rather than a statistical one.

*Question:* what standard of evidence should a decision-support tool meet before
naming a single treatment? And relatedly — **is a single recommendation even the
right output?** The alternative the tool already produces when it declines is a
short list of arms it cannot separate (typically 2 of 6), which cuts the cost of
a bad choice by about 80% compared with the full menu. It may be that the option
set is the more useful clinical artifact and the single recommendation is the
wrong goal.

### 4. How old may a safety lab be?

The agent blocks any treatment option if ALT or eGFR is missing. It does not
currently care how *old* they are — until recently a value from years ago would
have been used without comment. I have added a warning at 90 days, which is a
guess based on ordinary monitoring practice.

*Question:* how recent must ALT and eGFR be to gate a contraindication —
separately, if they differ? And should an out-of-date value **block** the
recommendation or merely **flag** it? It currently flags, on the grounds that I
should not turn a number I invented into a refusal.

*Note:* this is the one of the four I can partly answer from real data once I
have some — how fast a lab drifts is measurable. I cannot measure it now because
every lab in my simulation is drawn fresh at every visit.

---

I should be clear about the status: this runs on simulated patients, has no real
cohort outcomes and no independent validation, and I am not proposing to deploy
anything. I am trying to make sure that when the placeholders get replaced, they
get replaced by considered values rather than by whatever I happened to type.

Thank you — and if it is easier to talk through than to write, I am happy to
come to you with the numbers on a screen.

Best,
[Your name]

---

## Attachment: supporting numbers

All from the synthetic serving path. Subgroup counts overlap and must not be
summed. True treatment gaps are simulator-only and unavailable for real
patients.

| Quantity | Value |
| --- | ---: |
| Scored patients (`cli subgroups`) | 240 |
| Abstentions | 211 (87.92%) |
| Held-out outcome standard deviation | 0.1528 |
| Mean contrast standard error | 0.01726 |
| Pointwise 95% critical value | 1.9600 |
| Bonferroni critical value, 15 pairs | 2.9352 |
| Mean pointwise half width | 0.0338 |
| Mean simultaneous half width | 0.0507 |
| Illustrative induction threshold | 0.0200 |
| **Effective requirement on the point estimate** | **0.0707 (0.46 SD)** |
| Three 100%-abstaining strata, union | 207/240 |

**Where the 0.0707 bar comes from.** Ordinary sampling uncertainty contributes
0.0338, the threshold 0.0200, and the multiplicity correction only 0.0168. The
multiplicity correction is the smallest of the three, which is why removing it
does not rescue the abstention rate — measured, dropping it entirely moves
recommendations from 14/120 to 21/120.

**The full sensitivity surface** (`feedback/decision_surface`, 120 patients).
Recommendation rate in each cell; the agent picks the truly best arm 100% of the
time at zero regret in **every** cell:

| | threshold 0.00 | 0.01 | 0.02 | 0.04 | 0.06 |
| --- | --- | --- | --- | --- | --- |
| pointwise (1 comparison) | 47% | 35% | 21% | 10% | 8% |
| leader vs each (5) | 34% | 23% | 14% | 8% | 5% |
| **all pairs (15, deployed)** | 29% | 16% | **11%** | 8% | 2% |

Subgroup abstention responds to the **threshold** far more than to the
multiplicity correction, and no setting in this range makes the tool useful for
seronegative patients:

| | threshold 0.00 | 0.02 | 0.04 |
| --- | --- | --- | --- |
| anti-CCP negative (n=90) | 83–98% | 98–100% | 100% |
| TNF naive (n=158) | 63–78% | 91–100% | 100% |
| das28 ≥ 5.89 (n=80) | 77–93% | 93–100% | 100% |

That last row is expected rather than alarming: in the simulation, the main
thing separating the arms is seropositivity, so for seronegative patients there
is genuinely less to distinguish. The mean true gap in that stratum is 0.034
against 0.051 for seropositive patients.

**What I am not asking.** Whether the multiplicity correction should be replaced
by a joint max-statistic procedure is a statistical question I can study myself,
and I am not proposing it here — it would change the error guarantee and would
need prospective validation. The four questions above are the ones I cannot
answer from data at all.
