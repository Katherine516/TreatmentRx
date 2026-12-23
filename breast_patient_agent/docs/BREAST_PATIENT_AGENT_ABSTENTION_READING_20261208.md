# How Study D's result will be reported in the paper

Written 2026-12-08, while Study D was queued and before any of its cohorts had
run. It changes nothing in the frozen
[protocol](BREAST_PATIENT_AGENT_ABSTENTION_PROTOCOL_20261208.md): the code, tests,
their order and the seed stay as they are. It limits what the paper may say, and
replaces the sentence planned for "Tests 1 and 2 pass".

## Why

Tests 1 and 2 count cohorts whose average falls below usual care, however small
the loss. They do not measure how many patients are harmed. Random silence (R)
shrinks every loss but seldom changes its sign, so it can fail the count while
harming almost nobody.

A check on 40 cohorts already used in the paper's Study A (seed 20261114, 20 each
at N = 300 and 500), measured with Study D's frozen code, showed this:

| | A. Abstaining | F. Forced | R. Random silence |
| --- | ---: | ---: | ---: |
| Cohorts below usual care | 1 of 40 | 15 of 40 | 13 of 40 |
| Mean share of patients materially harmed | 0.31% | 25.12% | 0.48% |
| Worst cohort against usual care | -0.0004 | -0.0392 | -0.0029 |
| Mean gain over usual care | +0.0035 | +0.0067 | +0.0015 |

The harm under A and under R comes from one cohort each, so these data cannot
rank the two on harm. The mean gain of A over R is 0.0020 (SE 0.0003). This check
prompted the rules below; it is not evidence for Study D.

## Wording

If tests 1 and 2 pass, and rules 1 and 3 are met, the paper says:

> Staying silent prevents most of the harm; choosing when to stay silent keeps
> more of the benefit.

It does not say that "the agent's choice of moment does the work".

The rules pool N = 300 and 500 equally, as the tests do, and use completed
cohorts. "Clearly" means a paired mean difference more than two standard errors
from zero. They are limits on wording, not new tests.

1. **"Prevents most of the harm" or "protects patients"** needs test 1 to pass, and
   the mean share materially harmed to be clearly lower under A than under F and
   less than half of it. Otherwise the paper says only that fewer cohorts fall
   below usual care.
2. **"Choosing the moment reduces harm"** needs that share to be clearly lower under
   A than under R. If it is clearly higher, the paper says that random silence
   harmed fewer patients. Otherwise it says no difference was shown.
3. **"Choosing the moment keeps more of the benefit"** needs test 2 to pass and the
   mean gain to be clearly higher under A than under R.
4. **Always shown together, for A, F and R:** cohorts below usual care, share
   materially harmed, mean shortfall, worst cohort and mean gain. If F has the
   highest mean gain, the paper says so and presents silence as a trade-off.

The rest of the protocol's table stands. If test 1 fails, the main claim is
withdrawn.

**Approval.** The project owner asked for this note on 2026-12-08, after seeing the
table above and the proposed sentence. The numerical limits in rules 1 to 3 were
set while writing it.
