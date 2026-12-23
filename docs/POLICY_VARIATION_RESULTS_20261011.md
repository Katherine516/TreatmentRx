# Stage-1 coverage across learned policies: results

Status: completed under `POLICY_VARIATION_PROTOCOL_20261010.md` (frozen
`654a3ed`, Python 3.11.15, 28 minutes). All 500 workers completed with no
failures: 300 reference workers and 200 datasets, each with B=40. Every
policy's references met the 3.5 x MC SE <= 0.002 budget. **All three
predictions are met.** Synthetic research evidence; nothing is promoted.

## Answer

Stage-1 inference does not depend on which learned policy is frozen. Across ten
independently learned Q policies, with step 1's panel held fixed, pooled family
coverage under B=40 + t(39) is 96% for both targets. Every policy is at or above
93.8%, and the method-of-moments between-policy SD is zero. That is, policy
means vary no more than their own Monte Carlo error.

| Target | Pooled coverage | Policy range | Between-policy SD |
| --- | ---: | ---: | ---: |
| Complete follow-up | 95.95% ± 0.49 | 95.3-97.0% | 0.0 |
| Retained benefit | 95.98% ± 0.63 | 93.8-99.2% | 0.0 |

## Per policy

| Policy | Complete coverage | Retained coverage | Distinct stage-2 arms | Median stage-2 Q gap | Share of gaps < 0.02 | Agreement with step-1 policy |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 96.2% | 98.3% | 4 | 0.046 | 23% | 97% |
| 1 | 95.8% | 94.5% | 3 | 0.049 | 20% | 80% |
| 2 | 95.5% | 95.2% | 3 | 0.033 | 37% | 90% |
| 3 | 95.3% | 96.5% | 4 | 0.044 | 33% | 70% |
| 4 | 95.3% | 97.0% | 4 | 0.046 | 33% | 90% |
| 5 | 96.5% | 93.8% | 4 | 0.050 | 23% | 80% |
| 6 | 97.0% | 95.7% | 4 | 0.047 | 17% | 83% |
| 7 | 95.5% | 99.2% | 3 | 0.043 | 23% | 90% |
| 8 | 96.0% | 94.8% | 4 | 0.041 | 30% | 97% |
| 9 | 96.3% | 94.8% | 4 | 0.047 | 23% | 90% |

Per-policy MCSE is 0.5-3.3 points (20 datasets). The policies genuinely differ.
They agree with step 1's policy on only 70-97% of the panel's stage-2 states,
and 17-37% of those states sit within 0.02 of a switch. Coverage does not track
these descriptors. The lowest retained figure (policy 5, 93.8% ± 3.3) has the
largest Q gap, and the policy with the most near-switch states (policy 2, 37%)
covers 95.5% / 95.2%. Contrast RMSE is 0.0087-0.0097 (complete) and
0.0175-0.0197 (retained) across policies.

## Prespecified predictions

| Prediction | Observed | Result |
| --- | --- | --- |
| V1: pooled coverage >= 94% for each target | 95.95%, 95.98% | Met |
| V2: every policy >= 88% for each target | min 95.3%, 93.8% | Met |
| V3: between-policy SD <= 2 points for each target | 0.0, 0.0 | Met |

**Applying the decision rule (all hold):** step 1's qualification extends across
learned policies in this world. The earlier screens' lower stage-1 figures
(81.5-87.5%) are therefore attributed to the B=40 normal rule, few datasets and
N=400 runs, not to policy dependence. That attribution is by elimination, not
a rescoring of those studies.

## Boundaries

- Policies were learned on the same baseline world. Policies from a different
  data-generating process, or deliberately adversarial switching boundaries, are
  not tested.
- One panel of 30 patients; stage 1 only. Stage-0 (three-stage) inference
  remains unqualified.
- Conditional on a frozen policy. Uncertainty from learning the policy itself is
  out of scope, as before.

## Provenance

- Frozen at `654a3ed`. Store manifest: source SHA-256 prefix `e2b9e46201f132a9`,
  protocol `470b0e3d9356869d`, Python 3.11.15. Raw store:
  `artifacts/policy_variation_20261010/`. Summary copy:
  `docs/results/policy_variation_v1_20261010.json`, SHA-256
  `d498a094b6fddc606d1a23d782fa13d5f2c788cee589462694e51016501344eb`.
- Seed block 204990091 is now consumed.
