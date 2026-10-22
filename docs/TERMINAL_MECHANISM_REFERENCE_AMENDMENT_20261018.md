# Reference precision amendment, orchestration v2

Written after the initial mechanism phase identified conditional-reference MCSEs
above the prespecified 0.03 limit. The original 4,096-draw store is retained and
must finish and fail its phase gate before this amendment runs. No development
or independent dataset may have been launched from that blocked study.

This is a computational reference repair, not a change to the learning algorithm,
comparison target, assessment sample, number of training datasets or acceptance
threshold. The estimator/source version remains `terminal-mechanism-v1`.

1. Use a new output namespace, `study_reference_precision_v2`.
2. Increase only the mechanism conditional-reference draws from 4,096 to 16,384.
   Keep the 0.03 MCSE requirement and all other scientific settings unchanged.
3. Reuse the exact mechanism training, fitting, profile and rollout seeds as
   matched computational controls. These are not new independent replications.
   Verify that all learned-policy rollout values and all fitted-policy audit
   hashes are identical between the two mechanism stores.
4. Keep the development and independent configurations and reserved seed blocks
   unchanged. They were not exposed by the blocked mechanism phase. Do not tune
   any method or candidate using either mechanism result.
5. Freeze this amendment's hash in the new execution plan and every phase's
   approved-plan manifest. Preserve the blocked store's checksums and record its
   reference failures explicitly in the final report.
6. Proceed only if the repaired reference meets the original numerical gate and
   all matched values/audits are unchanged. If it fails, do not relax the gate or
   launch the later phases.

The larger Monte Carlo calculation retains biomarker noise in the decision
histories. With changed array sizes it need not produce nested reference draws;
reference estimates can differ, but the evaluated learned policies cannot.
The independent screen remains ten training datasets per world, not a powered
confirmatory superiority trial. Later interpretation must disclose this amendment.
