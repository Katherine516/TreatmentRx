# Draft email: the four parameters only a clinician can set

`docs/OPEN_CLINICAL_DECISIONS.md` is the internal register of these four. This
file is the **sendable draft** — the same questions written for someone who has
not read the codebase.

Every number is from the current synthetic six-arm serving path
(`cli subgroups`, 240 patients, seed 4242; `cli audit`, 120 patients;
`feedback/decision_surface`). They are software diagnostics on a simulated
cohort — not a clinical study, and not a proposed RA minimum clinically
important difference.

Three things the draft is built to do:

* **One heading per question**, so the reply can be four lines rather than an
  essay.
* **A default and a named alternative for each**, so the reader reacts rather
  than generates. "What should the threshold be?" has no answer; "we require
  0.46 SD — too strict or too lax?" does.
* **Detail in the attachment, not the body.** The body is ~300 words; anything
  that is evidence rather than question belongs below the line.

Replace the bracketed placeholders before sending.

---

## The email

**Subject:** Four placeholder values I need your judgment on — RA prototype

Dear [Professor],

I have a research prototype that recommends RA treatment sequences from
simulated data. Four parameters in it are placeholders I picked to make the code
run, and none of them can be settled from data — they are clinical and value
judgments. Reacting to my defaults would be far more useful than starting from
scratch, and a line each is plenty. Supporting numbers attached.

**Question 1 fixes the units for 2 and 3**, so it is the one worth your time if
only one gets answered.

**1. Endpoint.** A stage's outcome is currently a keyword match on a free-text
response field — a placeholder. EULAR response from the DAS28 change is
implemented as an alternative. Which endpoint should this be, and over what
horizon after the decision?

**2. Minimum benefit.** The agent recommends an arm only when the *lower*
confidence bound on its advantage clears a threshold. Because the threshold
applies to a bound rather than to the estimate, my stated 0.02 outcome units
(0.13 SD) becomes an effective requirement of **0.46 SD** — close to the
half-a-standard-deviation MCID convention. Is "a moderate benefit, demonstrated
with confidence" the right bar for choosing between RA treatments? And a related
worry: an MCID elicited for comparison against an *estimate* may be
double-counting caution when compared against a *bound*.

**3. Evidence standard.** Correcting across all 15 arm pairs, the agent declines
for 88% of patients — and for 100% of three overlapping subgroups (seronegative,
TNF-naive, high activity; 207 of 240 together). But loosening it does not buy
accuracy: at every setting I tried, including no correction and no threshold at
all, it still picks the truly best arm 100% of the time, while recommending for
up to 47%. So the conservatism is buying restraint, not correctness. What
standard should a tool meet before naming one treatment — and is a single
recommendation even the right output, against the 2-of-6 option set it already
returns when it declines?

**4. Lab freshness.** ALT and eGFR gate contraindications, and until recently a
years-old value was used without comment. I now warn at 90 days, which is a
guess. How recent must they be, and should a stale value block or flag?

This is simulated data with no real outcomes and no independent validation, and
I am not proposing to deploy anything — I would just rather the placeholders
were replaced by considered values than by whatever I happened to type.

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

**The thresholds in context**, since 0.02 on a synthetic 0–1 scale means little
on its own. Care goals use 0.02 / 0.05 / 0.08 / 0.10 for induction /
maintenance / toxicity control / quality of life, all illustrative.

| | outcome units | in SD |
| --- | ---: | ---: |
| stated threshold (induction) | 0.020 | 0.13 |
| typical gap between the best two arms | 0.044 | 0.29 |
| **effective requirement** | **0.071** | **0.46** |

**Where the 0.0707 bar comes from.** Ordinary sampling uncertainty contributes
0.0338, the threshold 0.0200, and the multiplicity correction only 0.0168 — the
smallest of the three. That is why removing the correction does not rescue the
abstention rate: measured, dropping it entirely moves recommendations only from
14/120 to 21/120.

**The sensitivity surface** (`feedback/decision_surface`, 120 patients).
Recommendation rate per cell; the agent picks the truly best arm 100% of the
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

That last point is expected rather than alarming: in the simulation the main
thing separating the arms is seropositivity, so for seronegative patients there
is genuinely less to distinguish — mean true gap 0.034 against 0.051.

**On freshness.** This is the one of the four that is partly measurable, once
real longitudinal data exists: how fast a lab drifts can be estimated from
within-patient change against the gap since the last draw. It cannot be
estimated now because every lab in the simulation is drawn fresh at every visit,
so the bound currently fires on 0 of 40 patients.

**What is not being asked.** Whether to replace the Bonferroni correction with a
joint max-statistic procedure is a statistical question I can study myself, and
it would change the error guarantee and need prospective validation. The four
above are the ones no amount of data answers.
