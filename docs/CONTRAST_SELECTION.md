# Sequential dose-contrast selection and error diagnosis

See the [completed fresh-seed results](CONTRAST_SELECTION_RESULTS.md).

This opt-in research revision implements the next two development steps after
the switching-boundary study. It does not replace the clinical service or
enable clinical recommendations. All cohorts and doses remain fictional.

## 1. Match model selection to the treatment-effect target

The previous selector minimizes action-balanced squared error for total
sequential value. That includes prognostic level error that cancels from a
treatment contrast. The new `selected_contrast` selector keeps the same
8-, 14-, and 30-term regressions and learned-transition boundary candidate,
but scores all feasible dose contrasts directly.

For each outer development fold:

1. Keep policy-learning patients completely separate and freeze their policy.
2. Cross-fit corrected sequential targets on the outer training patients.
3. Fit terminal-outcome and assignment nuisances on outer training patients.
   Compute the common held-out sequential target
   `Z = R0 + m1(H1, pi(H1)) + I(A1=pi(H1))/e1 * (R1-m1(H1,A1))`.
4. Fit one prespecified 14-term first-stage working nuisance `m_a(X)` to the
   cross-fitted training targets. This is common to every candidate, not a
   nuisance chosen separately to favor that candidate.
5. For each held-out patient form
   `U_a = m_a(X) + I(A0=a)/e0(a|X) * (Z-m_a(X))`.
6. Score the mean of
   `[(U_a-U_b)/2 - (Qhat_a-Qhat_b)/2]^2`
   over unordered feasible pairs within each patient, then average patients.
   Do not inverse-weight again: augmentation already contains inverse
   assignment probabilities. Patients with three feasible doses do not get
   three times the weight of patients with two.
7. Retain the paired one-standard-error complexity heuristic. The transition
   candidate remains last because its transition models add parameters. Log
   both the new contrast loss and the old value loss for every valid candidate.

The score is invariant to a common additive value shift. With sufficiently
consistent sequential nuisances, expected score differences equal differences
in contrast risk; the score also contains candidate-independent noise. This is
not a finite-sample guarantee. Working-nuisance error and inverse-probability
variance may still distort selection. Cross-validation folds share training
data, so the one-SE rule is a heuristic, not a confidence statement.

No audit, inference, final-test outcome, simulator truth, or profile-specific
weight enters selection. All feasible comparator probabilities must remain at
least 0.05. A failed fold invalidates that candidate; if all fail, the recorded
fallback is unsupported and cannot authorize research recommendations.

## 2. Diagnose the fixed boundary candidate's remaining bias

The feedback layer performs an explicitly oracle-assisted synthetic diagnostic
**after** both procedures finish. It deterministically refits the fixed boundary
candidate on the same inference patients, with frozen assignment specifications.
This diagnosis concerns that candidate even when selection chooses an ordinary
regression. It is not an attribution for whichever model happened to win.

Let `C00` integrate true terminal rewards through the true transition law;
`C01` use the true transition and fitted terminal model; `C10` use the learned
transition and true terminal reward; `C11` use both fitted components. Every
integration follows the same frozen future policy, including its switches.

| Accounting component | Definition, before dividing by two |
|---|---|
| Residual | Fitted first-stage residual function minus true immediate reward |
| Terminal | `C01 - C00` |
| Transition | `C10 - C00` |
| Interaction | `C11 - C01 - C10 + C00` |
| Total | `Qhat - Qtruth`, exactly the sum of the four components |

Differences between actions give dose-contrast components on per-visit units.
The implementation checks the additive identity. It reports fixed probes,
independent final-test histories, their prespecified profile neighborhoods,
and strata where learned transition nodes do/don't cross a future-policy
switch. Neighborhood definitions use the existing training-fitted scaler;
the strata use only the fitted transition and policy, not oracle boundaries.

These are compensating **accounting terms**, not independent causal sources
of error. The residual regression can absorb transition/terminal errors.
Oracle substitution without refitting cannot establish the benefit of a new
estimator. Signed terms add; RMS terms do not. Descriptive complete-case
diagnostics expose all failures and denominators. They do not loosen
operational support checks, provide uncertainty bands, or replace the
independent observational-residual profile audit.

## Fresh, paired development protocol

Run:

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.contrast_revision --workers 3
```

The runner requires a completed sizing report and binds its JSON hash and
protocol hash. The default is 2,400 training-study patients per dataset:
600 policy/assignment, 600 model-selection, 720 inference, 480 final-test;
plus 61,440 additional independent audit patients under the completed sizing
result. The prior pilot's planning qualification is not a guarantee of
precision for every new policy.

Two paired procedures compare value selection versus contrast selection using
identical policies, libraries, partitions, assignment specifications, bootstrap
seeds, and audit cohorts. Baseline, nonlinear, delayed-harm, recorded-modifier,
and rare-dose scenarios each have three replications and 19 patient bootstraps.
Training seeds are `20750143 + i*100003`; audit seeds are
`21790149 + i*100003`. Scenarios share seeds and are not independent units to
pool. Failed fits and bootstraps remain in coverage denominators.

Protocol and source hashes plus a source archive are written before data
generation; existing output paths are refused. Clinical flags remain false.
The final-test histories become development diagnostic data after reporting
and must not be reused as a future untouched confirmation set. Three datasets
and 19 bootstraps cannot certify 95% coverage or safety.

## Tests and next decision

Tests cover augmented-target expectations, contrast-risk differences, common
shift invariance, invalid/unsupported menus, no oracle access during fitting,
fold provenance, retained failures, exact decomposition, diagnostic identity
separation, unchanged legacy objective, and pre-data protocol/source locking.

Use the completed results to decide whether to retain the contrast selector,
improve a particular nuisance/residual model, or run a larger prespecified
development experiment. Do not promote a method solely on three favorable
replications. Audit-grid refinement and a rare-dose recruitment/target-support
plan remain separate future steps; increasing audit N cannot repair the fixed
overlap-floor violation.
