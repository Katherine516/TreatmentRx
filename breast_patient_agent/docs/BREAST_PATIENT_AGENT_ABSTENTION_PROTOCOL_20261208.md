# Does the agent know when to stay silent? Study D: protocol

Date: 2026-12-08. Status: **approved by the project owner and implemented
2026-12-08, then frozen the same day. No study data existed at freezing.** World S1 only; every parameter is
fictional. Nothing here is a clinical claim.

## Why

The stage paper's main claim is about the system: when a decision agent should
stay silent, and whom that protects. The present evidence is post hoc (2 of 40
small cohorts below usual care with abstention, 15 of 40 without). It mixes
abstention with the clinician's 90% acceptance, and it used the sandwich interval,
which is no longer the default.

> With the clinician's behavior held fixed, does letting the agent abstain
> protect patients, and does it do so by choosing *when* to be silent rather than
> by speaking less?

## Arms, all on the same fitted model

| Arm | Agent | Clinician |
| --- | --- | --- |
| U. Usual care | none | usual care |
| A. Abstaining | recommends or abstains, as designed | follows 90% of recommendations |
| F. Forced | names its leading treatment whenever two are permitted | the same 90% |
| R. Random silence | names its leading treatment at random moments | the same 90% |

R speaks as often as A. Its rate r is A's number of recommendations per patient
divided by the number of two-option decisions per patient, both computed exactly
under A. R is therefore F with acceptance 0.9 r. A quieter agent does less harm
whatever it knows, so A must beat R, not only F.

A uses the default interval (`bootstrap_ordinary`, 100 draws). A is also run with
the sandwich and the HC3 sandwich. The agent, learners, weights, 0.02 threshold
and usual-care rule are those in the code at commit f42a7ae.

## Cohorts

| Training size | Cohorts | Role |
| --- | ---: | --- |
| 300 | 400 | Tests 1 to 3 |
| 500 | 400 | Tests 1 to 3 |
| 1,000 | 100 | Descriptive |
| 4,000 | 100 | Test 4 |

Seed 20261208, cohort label `abstention-{n}-{index}`; not used before. Every policy
is valued exactly, so the only randomness is the training cohort and the
bootstrap draws.

## Tests, in fixed order

Each is one-sided at 0.05. Testing stops at the first that fails; later results are
then descriptive. Tests 1 to 3 pool N = 300 and 500 equally, and each size is
also reported.

1. **A protects.** Fewer cohorts fall below usual care under A than under F (exact
   McNemar test).
2. **A chooses its moments.** Fewer cohorts fall below usual care under A than
   under R (exact McNemar test).
3. **The default interval.** The mean share of patients materially harmed
   (expected benefit at least 0.01 below usual care) is lower under A with the
   bootstrap than with the sandwich (paired sign-flip test, 100,000 flips).
4. **The cost.** At N = 4,000, mean benefit is higher under F than under A (paired
   t-test).

"Below usual care" means by more than 1e-9. A cohort whose agent never speaks
equals usual care and does not count as below.

**Sizing.** Tests 1, 2 and 4 have ample power if earlier results hold. Test 3 sets
the size. Over both earlier interval studies, the sandwich harmed about 1.0
percentage point more patients at N = 300 and 500, with a paired SD of roughly 5
points. That SD is an approximation from the published tables, because the second
study's raw file is missing. Planning for half the difference, 800 cohorts give a
power of about 0.89. Harm is concentrated in few cohorts, so this is approximate.

## What each result would mean

| Result | What the paper says |
| --- | --- |
| Tests 1 and 2 pass | Abstention protects patients, and the agent's choice of moment does the work |
| Only test 1 passes | Abstention protects, but we cannot say it does more than reduce the agent's influence |
| Test 1 fails | The main claim is not supported and is withdrawn |
| Test 3 passes | The bootstrap default is confirmed in S1 |
| Test 3 fails, no clear difference | The bootstrap stays as a convention, and the paper says so |
| Test 3 clearly reversed (p < 0.05 the other way) | Switch to HC3, the recorded fallback, labeled as a new choice |
| Test 4 passes | With ample data, the fixed rule is too cautious on average |

## Also reported, no pass/fail

- **Size of loss:** the mean shortfall below usual care, the worst cohort, and the
  share materially harmed, for A, F and R.
- **Which question protects:** A without "can it judge?", and A with a threshold
  of 0. With the bootstrap, "is one better?" cannot change the outcome, because a
  lower bound above 0.02 is above zero.
- **Who:** effects by hidden trait and by visible persona.
- **Why the bootstrap harms less:** reflected against percentile intervals on the
  same draws, and the expected loss at each wrong recommendation.
- **Invented settings**, on the first 100 cohorts per size without refitting:
  thresholds 0, 0.01, 0.02 and 0.04, crossed with acceptance 0.5, 0.7, 0.9 and 1.
- **Usual care**, refitted, 40 cohorts each at N = 500 and 4,000:
  - good: intensify 90% of active and 10% of controlled disease;
  - poor: 50% whenever two treatments are permitted.
- **Benchmarks:** the paper's simple rule (0.6345), "intensify if and only if
  disease is active" (0.6366) and the best same-information policy (0.6394).

## Predictions, written before any run

- **D1.** Tests 1, 2 and 4 pass.
- **D2.** F and R fall below usual care in nearly the same cohorts, because lower
  influence shrinks an effect more often than it changes its sign.
- **D3.** Test 3 is uncertain; the direction favors the bootstrap.
- **D4.** Against good usual care, A's mean gain at N = 500 is less than half its
  gain against the present rule.

## Integrity

- One record per cohort, written as it completes, so that an interrupted run can
  resume and the raw results can be archived.
- A failed cohort stays in the denominator and counts against A in tests 1 and 2.
  If more than 1% fail, the study is inconclusive.
- Required tests: F equals A where A always speaks; R at r = 0 equals usual care;
  exact values match the message loop within 4 MCSE; the reference agent
  reproduces stored cohorts of the closed-loop replication (the paper's Study A).
- Python 3.9 or 3.11, detached, from a worktree at the frozen commit. Launch needs
  a manifest and an explicit go-ahead.

**Compute:** about 6 to 9 hours on 8 workers for all 1,160 cohorts, from the
timing fixture below. The run must not compete with the two-part study or the
confounding development run.

## Implementation notes (2026-12-08)

Code: `agent_loop/abstention.py`; tests: `tests/test_abstention.py`. Writing it
settled these details, which the text above left open:

- **Failed cohorts.** In tests 1 and 2 a failed cohort counts as A below usual care
  and the comparator not. In tests 3 and 4 it takes the worst difference seen in
  any completed cohort. A cohort with a failed bootstrap draw is a failed cohort.
- **Test 3 reversed** is judged by the same sign-flip test in the other direction.
- **The two alternative usual-care rules** use the default interval only.
- **Variants follow TreatmentRx's own decision rule.** The thresholds and removed
  questions are derived from what its decision layer reports. Every cohort checks
  that the derivation reproduces that layer's answers at the design settings.
- **Faster valuation.** Policies are valued in one pass over a stored list of
  histories. Branches with advanced disease are left out, because they score 0 and
  offer no choice.

Checks, all passed:

- Values equal the existing exact engine for every patient class, to 12 decimals,
  for usual care and the abstaining system.
- Eight cohorts of the paper's Study A (N = 300, 500 and 1,000) reproduce their
  stored model value, system value and share harmed to 6 decimals.
- The forced agent, run through real messages with 2,000 patients, matches its
  exact value within 4 MCSE.

**Timing fixture.** One cohort per size and one with good usual care, on separate
seeds, three workers on a busy machine. All five completed. Only timings were
displayed; no arm's result was looked at.

## What this would not establish

- Anything beyond one fictional world with four simple learners. Study E asks
  whether the result holds for the eleven-learner agent.
- How real clinicians respond to advice, or what benefit is clinically worthwhile.
- That the agent beats a simple rule. In S1 it does not.

## Decisions, approved by the project owner 2026-12-08

1. The four tests and their order.
2. 400 cohorts at each small size.
3. The two alternative usual-care rules.

The owner gave the go-ahead to launch on 2026-12-08, to start after the two-part
study and the confounding development run.
