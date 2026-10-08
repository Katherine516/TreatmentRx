# Matched continuation study: results and agent evaluation

Development results, 2026-10-08. **Not confirmation, clinical validation or
permission to promote an estimator into serving.** The clinical gates remain
closed. No professor email was sent.

## What was implemented, in priority order

1. **Match the scientific target before judging inference.** The permanent
   reference now evaluates an independently trained, frozen continuation policy,
   in addition to stochastic-optimal continuation. A Q snapshot copies its
   coefficients, feature basis, action menu and tie rule; it does not retain a
   mutable fitted model. Independent finite two-stage enumeration tests check
   action values under both dropout interpretations. Fixed-policy stage-0
   integration avoids an inner noisy maximisation.
2. **Make failure accounting and recovery durable.** Worker records retain raw
   bootstrap contrast vectors, failure indices, policy identity and fit
   metadata. A source/runtime/protocol manifest prevents incompatible resumes;
   completed failures are preserved, not silently retried. Requested, attempted,
   completed, failed and unattempted counts are explicit. Zero or one successful
   bootstrap draw cannot manufacture a zero-width interval. Legacy diagnostic
   harnesses now retain operational denominators as well.
3. **Test a bounded terminal outcome model and propagate it backward.** A
   two-sided censored-normal EM model learns its coefficients and noise SD from
   observed data and predicts the mean after bounding at 0/1. It is compared
   with terminal linear regression using the same richer earlier-stage design.
   Both are fitted backward under the same external policy and separately for
   complete-follow-up and retained-benefit targets. Q-Pooled is a third
   complete-follow-up comparator. No generator parameters enter model fitting.
4. **Choose a focused methods question and gate confirmation.** The paper track
   is conditional treatment-contrast inference under an independently learned,
   frozen future policy. The protocol reserves a separate confirmation seed
   block and requires a prospective precision/power calculation. Confirmation
   was not launched because the development coverage gate is unresolved.

These are opt-in research components, not changes to the served recommendation
model. Original cohort/serving pins and stage-specific ensemble exclusions remain.

## Protocol and provenance

The [protocol](MATCHED_CONTINUATION_PROTOCOL_20261008.md) and implementation were
committed at **d812adf** before inspecting results. Development base seed:
**202910081**. There were 20 independent triples of cohorts: 400 policy-training
trajectories, a separate 400 estimation trajectories and 10 independent complete
assessment trajectories. Each assessment patient was evaluated at stages 1 and
2. Therefore each method has 200 patient-stage assessments per stage and 400
overall; the 20 dataset triples, not 400 assessments or 6,000 contrasts, are the
independent units for coverage Monte Carlo SE.

Each estimation cohort received 80 whole-patient bootstrap resamples. The
continuation policy was held fixed; censoring, terminal and earlier regressions
were refitted. All 20 workers and all **8,000 candidate bootstrap fits** completed
successfully. Every method has 1,600 successful requested draws, zero failures
and zero unattempted draws. Injected-failure tests separately verify the refusal
and denominator behavior; absence of failures in this world does not establish
robustness under weak support.

Raw study directory:
`artifacts/matched_continuation_20261008.wb6xZl/`. It contains the immutable
manifest, 20 worker records, raw bootstrap vectors, summary and regression log.
The source manifest SHA-256 is
`e4f231d976aad0b987e6979b3f4df11f45ea6f8937b21bc4f91565c80c6f7a61`.
The byte-identical tracked [summary](results/matched_continuation_20261008.json)
has SHA-256
`e85f4aa85c001c85dbdb034d7404a88327d29e50e455313c6d3f835b3d42fc00`.

The complete raw directory is also preserved outside Git at
`/Users/dongli/Documents/TreatmentRx-archives/matched-continuation-20261008-d812adf.tar.gz`,
with a SHA-256 sidecar. Archive checksum:
`bd0a8e5d5ab614c349da818ee67f22e23c78883efb18bd3f0129e62e8469f9d5`.
No original artifact or prior archive was removed.

[Additional analysis](results/matched_continuation_analysis_20261008.json) reads
saved workers only, using `scripts/analyse_matched_continuation.py`; it never
refits or reruns an experiment. Its paired uncertainty summaries are explicitly
**post hoc development diagnostics**, not prespecified confirmatory tests.

## Primary results

Family coverage is the fraction of requested patient-stage assessments whose
**all 15 action-pair intervals** contain the matched reference. Intervals are
normal intervals from full-patient bootstrap SD with a Bonferroni correction.
RMSE is on the mean-response-per-remaining-visit contrast scale. The numbers in
parentheses are fit-level coverage Monte Carlo SE in percentage points.

| Candidate | Stage-1 family coverage | Terminal family coverage | Stage-1 RMSE | Terminal RMSE | Recommendations / 400 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fixed Q-Pooled, complete follow-up | 41.5% (4.18) | 89.0% (2.61) | 0.02904 | 0.02462 | 85 |
| Linear backward, complete follow-up | 81.0% (2.89) | 87.0% (4.24) | 0.03294 | 0.02645 | 62 |
| Bounded backward, complete follow-up | 81.5% (3.72) | 91.0% (4.10) | 0.03329 | 0.02449 | 57 |
| Linear backward, retained benefit | 94.5% (1.14) | 87.0% (4.24) | 0.08208 | 0.02645 | 49 |
| Bounded backward, retained benefit | 95.0% (1.15) | 91.0% (4.10) | 0.08237 | 0.02449 | 44 |

These results do not validate 95% nominal simultaneous coverage. Complete-
follow-up stage-1 coverage remains materially low. Terminal coverage estimates
also remain uncertain with only 20 independent fits. The retained target cannot
be selected because its intervals happen to cover more often.

### Target matching: necessary, but not the main numerical explanation here

The mean absolute stage-1 contrast gap between frozen-policy and optimal
continuation was **0.000540** for complete follow-up and **0.000484** for retained
benefit. Fixed Q-Pooled's mean absolute stage-1 estimation error against the
matched target was **0.02296**. Thus the policy contrast gap is small relative
to the remaining discrepancy in this screen, consistent with prediction 1.
At the terminal stage it is exactly zero.

For every pair, the raw record preserves the signed decomposition:

`estimate - optimal = (estimate - matched policy) + (matched policy - optimal)`.

The components can cancel; they are not causal contributions or additive RMSEs.
This experiment differs from the preceding legacy diagnosis in sample splitting,
assessment design, continuation and seed block. Do not interpret changes from
that old study as a paired intervention effect. Comparisons within this study
are paired on cohorts, profiles, bootstrap samples and reference streams.

### Bounded terminal outcomes: a useful local improvement

Among 287 terminal action pairs with current-state endpoint probability at least
10%, linear RMSE was **0.03612**, versus **0.02226** for the bounded model:
**38.4% lower RMSE**, exceeding the prespecified 20% prediction. A post hoc
delete-one-dataset jackknife gives an approximate 95% interval of **24.0% to
52.7%** for the reduction. These pairs are not independent replicates.

Overall terminal RMSE fell by **7.4%**. Terminal family coverage increased by
4 percentage points; the post hoc paired Monte Carlo SE of that increase was
1.69 percentage points. Complete-follow-up and retained results coincide at the
terminal stage, as the target definitions require. The learned terminal noise
SD averaged 0.04748; it was estimated from outcomes, not supplied by the reference.

This validates neither the latent-normal assumption in other worlds nor the
intervals at a clinical release threshold. The clamp strata classify the
current action's endpoint probability; they are not future switching strata.

### Backward propagation: terminal improvement does not solve stage 1

The bounded candidate's stage-1 complete-follow-up coverage was 81.5%, versus
81.0% for linear backward regression. The paired gain was only 0.5 percentage
points (Monte Carlo SE 1.98 percentage points). Overall stage-1 RMSE was slightly
worse. Although its high-clamp subset improved, a terminal correction alone
does not repair the earlier conditional expectation of future benefit.

This supports prediction 3 and puts continuation-regression structure and
history-specific bias ahead of further terminal tuning. Larger intervals alone
are not a satisfactory remedy.

### Retained benefit: coverage is not precision or usefulness

At stage 1, median interval half-widths were approximately **0.0776** for bounded
complete follow-up and **0.2038** for bounded retained benefit, compared with the
illustrative minimum-benefit threshold of 0.02. The retained model's 95.0%
coverage accompanies RMSE 0.08237 and much less precise contrasts. This is a
different scientific target, not a calibration shortcut.

Bounded complete-follow-up and retained candidates abstained on **85.75%** and
**89.0%** of requested assessments respectively. Every method had zero observed
below-margin recommendations against its matched reference, among only 44–85
recommendations. That is not evidence of zero error risk, clinician fallback
safety or whole-system benefit. The threshold remains illustrative, not an
approved disease-specific MCID.

### Reference precision is separately qualified

All complete-follow-up references met the 0.002 diagnostic half-width budget.
Retained stage-1 references met it for **198/200 assessments (99%)**; the maximum
pair half-width was 0.002367. The reference-band family coverage for bounded
complete follow-up was 81.0% at stage 1, and for bounded retained benefit 94.5%.
Both had 91.0% terminal coverage, where the reference is exact.

The 3.5-MC-SE band is a diagnostic rule, not a simultaneous reference guarantee.
The results and failed precision checks are preserved unchanged. Future protocols
should prospectively increase the reference draws (for example to 3,200) and
recheck precision, rather than retroactively replacing this experiment's values.

## Evaluation by agent layer

| Layer | Current evidence | Remaining limitation / release boundary |
| --- | --- | --- |
| Input and patient history | Existing ingestion, timestamp and diagnosis-routing regressions remain passing. Independent study cohorts have recorded roles and seeds. | Synthetic Markov states do not validate real clinical records, missingness mechanisms or comorbidity routing. |
| Scientific target and action definitions | Estimator-owned target fingerprints; final-only legacy Q/dWOLS ensemble; frozen policy identity; separate dropout targets. | Clinical endpoint, dropout meaning, dose/history support and feasible oncology action sets still need domain review. |
| Nuisance estimation and support | Censoring refitted in each draw; per-stage/action counts retained; strict fit failures and five-observation engineering floor. | No new observational assignment-tail calibration or local positivity proof. Five observations is not a data sufficiency claim. |
| Outcome and continuation learning | Observed-data bounded terminal EM plus paired linear comparator; backward fits under a common policy. | Stage-1 complete-follow-up undercoverage; no demonstrated global improvement in earlier-stage accuracy. |
| Uncertainty and decision gate | Raw draws and operational denominators; no fake zero-width failed inference; all-pairs/margin rule evaluated. | 80 draws and 20 datasets are development only. Conditional-policy intervals do not cover policy-learning or model-selection uncertainty. |
| Reference and feedback | Exact terminal expectation; independently enumerable fixed-policy tests; full-path earlier reference; saved decomposition and MC SE. | Two retained references missed the budget; stage-0 reference/model has software tests but was not included in this empirical coverage screen. |
| Policy ensemble and fallback | No incompatible intermediate score combination; served behavior unchanged. | New candidates are not registered in serving. No clinician-action data means no human-agent fallback value evaluation. |
| Population simulation and oncology | Previously pinned demographics scaffolding and data manifests preserved. | No claim of representative decision-time oncology patients or calibrated oncology effects. Population realism cannot fix inference bias. |
| Reproducibility and release | Source-locked manifests, resume safeguards, failure records, raw results and independent seed roles. | Confirmation seed remains untouched; real-data feasibility and clinical approvals remain required. |

Full regression: **1,162 tests passed in 571.385 seconds**, Python 3.9. Default
cohort and serving projection pins did not change. The test log's mocked
`saved ...: failed` line exercises failure-resume handling and is not a failed
scientific worker. Software regression success is distinct from statistical
coverage calibration.

## Next priorities, based on this evidence

1. **Redesign stage-1 conditional continuation estimation.** Under the same
   frozen-policy target, compare a learned transition/outcome integration
   candidate with the current backward regressions. Focus on nonlinear future
   means, treatment-switching boundaries and outcome ceilings. Learn nuisance
   transitions from observed data, not the simulator. Include cross-fitting
   where needed, and refit the full procedure in each bootstrap. Record predicted
   effects before running a new seed block. Analyse conditional bias and SE
   separately by action/history support, not only aggregate coverage.
2. **Improve numerical/inference precision without changing the estimand.**
   Prospectively increase reference draws and audit bootstrap Monte Carlo
   stability. Use the paired bounded/linear controls, retain failures, and
   measure precision and abstention as well as coverage. Keep conditional-policy
   and policy-learning inference separate; this study does not settle the latter.
3. **Finalize the gated confirmation SAP after development succeeds.** Resolve
   confidence bounds, multiplicity across primary endpoints, power and compute
   budget. The proposed 0.93 lower technical coverage tolerance needs explicit
   methodological acceptance; it is not a clinical gate. Keep reserved seed
   203010081 uninspected. Do not run 1,825 dataset triples while the primary
   stage-1 problem remains unexplained.
4. **Resolve scientific/clinical decisions before scope expansion.** Keep both
   dropout targets until an endpoint is chosen; review the outcome/MCID,
   permissible recommendation error, abstention and fallback, and disease/dose
   eligibility. The professor email remains a draft. Real-data feasibility,
   oncology treatment fixtures and demographic-confounding experiments follow
   a sound RA inference/reference foundation, not precede it.

The current result supports a focused methods-paper development narrative, not
a claim of clinically validated personalised treatment or oncology transport.
