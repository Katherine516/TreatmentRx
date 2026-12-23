# MSK-CHORD step 1: where the answer flips, and leftover confounding

Date: 2026-12-23. Plan:
[protocol Section 10](BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md#10-step-1-2026-12-23-where-does-the-answer-flip-and-is-confounding-left-over),
written before any of these numbers was computed. Code:
`breast_patient_agent/real_data/sensitivity.py`. Output:
`artifacts/msk-chord-20261222/sensitivity-v1/report.json` (git-ignored, with its
source copied in). Run time 98 seconds.

**Exploratory. Not a treatment-effect claim and not clinical advice.** Aggregates
only.

## Summary

1. **Confounding is left over, in a measurable way.**
   - Five proxies for how fast the disease was moving were dated before treatment
     started and are not in the adjustment set. All five remain imbalanced after
     adjustment, by 0.12 to 0.19 SD.
   - Every one points the same way: patients who got chemotherapy were sicker in
     ways the covariates do not capture.
   - By the rule fixed in advance (above 0.10), each is a residual-confounding
     signal.
2. **Adjusting for those proxies removes most of the apparent advantage of
   endocrine-based therapy.**
   - The contrast moves from −0.048 (SE 0.025) to **−0.018 (SE 0.025)**, a shift of
     +0.030.
   - The cohort gate still passes.
   - The shift is just under the bias allowance B = 0.033 that the agent already
     used, so the gated agent's abstention was the right call.
3. **The tipping point is moderate, not extreme.**
   - Take a hidden confounder with equal effects on treatment choice and on death.
   - The average answer flips at an odds ratio and hazard ratio of **3.3 each**
     (γ = 1.18).
   - It enters the ±0.02 equipoise band at **2.6 each** (γ = 0.94).
   - No single measured covariate is that strong. Even twice the strongest one does
     not flip it.
4. **Liver-function tests are not in the release.** The only laboratory files are
   CA15-3 and CEA, so the natural proxy for visceral crisis cannot be built.

The reading that follows: the 1.4-month advantage for endocrine-based therapy in
the msk1-v2 patient-agent world is largely confounding by how fast the disease was
moving. The world inherits it, because it was fitted on the same unaugmented
covariates.

## 10.2 Negative-control outcomes

Each proxy is dated on or before time zero, so the next line cannot cause it. The
standardized difference is chemotherapy minus endocrine. The adjusted value is the
cross-fitted AIPW "effect" under the primary adjustment set, divided by the pooled
SD.

| Proxy | n (chemo / endocrine) | Raw SMD | Adjusted SMD (SE) | Share chemo / endocrine |
| --- | --- | ---: | ---: | --- |
| P1 log CEA, latest within 90 days | 340 / 288 | 0.49 | **0.19** (0.07) | – |
| P2 CA15-3 rise within 180 days | 343 / 280 | 0.36 | **0.12** (0.07) | – |
| P3 new distant site within 90 days | 369 / 329 | 0.29 | **0.14** (0.08) | .352 / .222 |
| P4 new visceral site within 90 days | 369 / 329 | 0.29 | **0.16** (0.08) | .279 / .161 |
| P5 radiation within 60 days | 369 / 329 | 0.13 | **0.12** (0.08) | .089 / .055 |

**How to read this table:**
- Adjustment removes between about 40% and two thirds of the raw imbalance for
  P1–P4, and little of it for P5.
- Individually, P1 and P4 are about 2.6 and 2.1 SE from zero. The others are within
  2 SE.
- All five share a sign. The proxies are correlated, so they are not five
  independent tests. Per the plan, no formal combined test is made.

## 10.3 Contrast with the proxies added

| Adjustment set | AIPW RMST24 contrast, chemo − endocrine (SE) | Cohort gate |
| --- | --- | --- |
| Primary (17 features) | −0.048 (0.025) | passed |
| Primary + P1–P5 (24 columns) | **−0.018 (0.025)** | passed: ESS/n 0.79 and 0.81, max weighted SMD 0.075, clipped 0.1% |

- The shift is +0.030. It does not exceed B = 0.033, so by the rule fixed in
  advance, the allowance did not understate the confounding these proxies can
  measure. It came close.
- After augmentation, the estimate is within the ±0.02 equipoise band and
  0.7 SE from zero.

## 10.1 Tipping point

MSK1-U(γ_A, γ_Y) keeps the observed propensity and each arm's observed RMST24
fixed, and adds a hidden U (prevalence 0.5). U raises the odds of chemotherapy by
exp(γ_A) and every hazard by exp(γ_Y). Values are exact over the 698 rows. In
msk1-v2 (γ = 0), the average contrast is −0.059.

**On the diagonal** (equal effects on treatment and death):

| Threshold | γ | Odds ratio = hazard ratio |
| --- | ---: | ---: |
| Average contrast reaches −0.02 (enters equipoise) | 0.94 | 2.6 |
| Average contrast reaches 0 (the answer flips) | 1.18 | 3.3 |

**Separated effects.** For each effect on treatment choice, this is the effect on
death needed to reach each threshold:

| U's odds ratio on chemotherapy | Hazard ratio to reach −0.02 | Hazard ratio to flip |
| ---: | ---: | ---: |
| 1.3 or less | not reached by 20 | not reached by 20 |
| 1.6 | 7.1 | not reached by 20 |
| 2.1 | 3.3 | 7.4 |
| 2.7 | 2.4 | 4.1 |
| 4.5 | 1.8 | 2.6 |
| 7.4 | 1.6 | 2.1 |
| 20 | 1.4 | 1.7 |

A confounder that barely changes the treatment choice cannot flip the answer,
however lethal it is. One that strongly drives the choice needs only a modest
effect on death.

**Benchmarks from measured covariates.** Each covariate's conditional coefficient
is plugged in as U's strength. This is approximate: U is a 50/50 binary
independent of everything else.

| Covariate | OR on chemotherapy | HR on death | Contrast at 1× | at 2× |
| --- | ---: | ---: | ---: | ---: |
| ECOG 2+ | 1.25 | 4.12 | −0.046 | −0.016 |
| prior chemotherapy | 1.69 | 1.63 | −0.047 | −0.014 |
| visceral | 1.35 | 1.57 | −0.053 | −0.035 |
| CDK4/6 course 12 months shorter | 1.47 | 1.41 | −0.053 | −0.035 |
| progression at switch | 2.21 | 1.19 | −0.053 | −0.035 |
| liver | 1.28 | 1.03 | −0.059 | −0.057 |
| CNS | 1.01 | 1.29 | −0.059 | −0.058 |

ECOG missing and de novo are not shown, because they have no positive association
with both.

**By the rules fixed in advance:**
- The answer is robust to a hidden confounder as strong as any single measured
  covariate.
- It is also robust to twice any one of them.
- At twice ECOG 2+ or twice prior chemotherapy, it falls inside the equipoise band.
  The share of patients for whom endocrine is better by the bar then drops from 97%
  to 11–17%.

## How the two halves fit

- **The tipping point says** a hidden confounder would need to be stronger than any
  single measured covariate to flip the average answer.
- **The negative controls say** a combination of tempo variables, none of them a
  strong confounder alone, already moves the estimate by 0.030. That is enough to
  carry it from −0.048 into the equipoise band, and about half of msk1-v2's −0.059.
- What the data cannot see is still the same kind of thing: a sicker patient
  steered to chemotherapy. More of it, beyond these proxies, is plausible. Visceral
  crisis, symptoms and liver function are not recorded.

So the defensible statement is not "endocrine-based therapy is better". It is
narrower: in these data, chemotherapy is given to patients with faster-moving
disease, and after adjusting for what we can measure of that, no difference of at
least 0.02 (about half a month of 24) can be distinguished.

## What this changes

- **The agent:** nothing. Its abstention on real data stands. The augmented
  contrast is inside the band the agent already treated as equipoise.
- **The patient-agent world:** msk1-v2 carries the unadjusted confounding into its
  "truth", where endocrine is better for 97% of patients by the bar. That is too
  strong a premise for the joint studies. A world refitted with P1–P5 as covariates
  (msk1-v3) would be the honest successor.
- **The bias allowance:** it worked here by a narrow margin (0.033 against 0.030).
  It only reaches proxies that someone thought to extract, so it is not a guarantee.

## What this does not establish

- That a hidden confounder of the tipping strength exists or does not exist.
- That the proxies capture disease tempo well. CEA, CA15-3 rise and new sites are
  noisy, and missing for about 10% (P1, P2).
- Anything about the true effect of chemotherapy versus endocrine-based therapy in
  this setting.

## Reproduce

```bash
PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.sensitivity --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/sensitivity-v1 --jobs 8
```
