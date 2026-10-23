# Learned Stack-11: completed results and reporting addendum

Date: 2026-10-23. Read-only reconstruction of the completed 2026-10-22 study.
Source: `artifacts/terminal-stack-learning-v1/summary.json` and 1,680 records.
Summary SHA-256:
`2d55ea1f08a0b9cc8bfe07e8014fd3296d68770d5864525582eb14b127c39634`.
No historical artifact or frozen protocol is overwritten by this addendum.

## Original statistical result

1,680/1,680 datasets completed, 210/world, N=1000; no recorded learner failures.
Four superiority hypotheses rejected after Holm adjustment; four non-inferiority
hypotheses not rejected. **The original prespecified statistical gate failed.**
One of five prospective predictions held. All differences below are synthetic
B24 benefit units, not clinical effect sizes.

| World | Stack minus hindsight-best fixed learner | Stack minus CV-selected single |
| --- | ---: | ---: |
| Complementary | 0.029362 | 0.053210 |
| Region specialists | 0.018073 | 0.039782 |
| Stage specialists | 0.004188 | 0.021165 |
| Nonlinear | 0.003710 | 0.010100 |
| Shared | -0.012992 | 0.002123 |
| Delayed | -0.010818 | -0.004510 |
| Near ties | -0.008597 | 0.001311 |
| Stage-varying | -0.015962 | -0.000122 |

Near ties did not establish non-inferiority despite its mean lying inside the
0.01 margin. Failure to establish non-inferiority is not proof of inferiority.
Likewise, small differences against selected-single do not establish equivalence.
The delayed world's negative Stack-minus-selected-single difference cannot be
attributed entirely to the difficulty of knowing the best learner in hindsight.
No claim that all data-driven methods necessarily fail that comparison is valid.

The primary comparator was selected as the largest observed learner mean within
each world. Its paired variance can differ from other comparators; calling all
such tests automatically conservative or a formal proof against every algorithm
is too strong. A future confirmatory claim needs a reviewed comparator/testing
strategy, without changing the original result or gate retrospectively.

## Numerical status and reliability

The stored `numerical_pass` is false. `near_ties/68` exceeds the three-MCSE
oracle check by +3.072 MCSE and `stage_varying/49` by -3.144 MCSE. All
direct-versus-vectorized policy checks pass. Such stochastic exceedances are
plausible across 1,680 checks, but no automatic override is applied: both flags
remain unresolved and require a documented reference-check disposition.

Loss beyond 0.02 against the hindsight-best fixed learner occurs in 11.9-27.6%
of datasets across worlds. One-SE regularization does not consistently reduce
that loss tail. The selected CV score exceeds the full-refit assessment value
on average in every world, but this mixes matched-policy score error and refit
shift. The new diagnostic separates them rather than naming both optimism.

## Reporting correction (new software only)

`feedback/terminal_stack.summarize` now emits:

- `statistical_gate`: the unchanged hypothesis tests and rejection counts;
- `integrity`: planned-record completeness, the original per-world failure
  tolerance, numerical checks and comparator-library review requirements;
- `overall_status`: passed, failed or inconclusive;
- `gate.passed`: true only for an overall pass.

The original `complete` field still means every planned dataset succeeded;
`integrity.all_records_present` distinguishes accounted-for failures from missing
records. Failed datasets remain in failure denominators. At or below the original
1% failure tolerance, an otherwise qualified study can be assessed; a silently
changed learner library cannot. No interface automatically clears numerical flags.

Applying this stricter reporting to the completed records gives **statistical
gate failed; overall integrity unresolved/inconclusive**, not a passing study.
The original on-disk summary retains its original schema and failed gate.

## Follow-up

See [sharing semantics](SHARING_TARGET_CLARIFICATION_20261023.md) and the
[matched-policy diagnostic protocol](TERMINAL_STACK_DIAGNOSTIC_PROTOCOL_20261023.md).
No new treatment rule, clinical recommendation, patient interval or breast
workflow follows from these results. The unsent professor message remains unsent.
