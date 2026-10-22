# Stage sharing: confirmation protocol (frozen, not launched)

Date: 2026-10-22. Status: **frozen**. Launching is a separate act that needs an
explicit go-ahead. Research only; a confirmation of a synthetic methods result,
not a clinical, breast-cancer or serving claim. Module:
`feedback/terminal_sharing_confirmation.py`. Preceded by the
[development results](TERMINAL_SHARING_RESULTS_20261021.md) and the
[P6 probe](TERMINAL_SHARING_PROBE_RESULTS_20261021.md), which are its planning
evidence and are not reused as confirmation data.

## Decisions recorded here (user, 2026-10-21 and 2026-10-22)

1. **Primary selector: CV argmax**, five patient-level folds, ties toward more
   pooling. The one-SE rule is a reported secondary. No retuning.
2. **Loss tolerance .25 in every H3 cell**, the accepted 15-20% plus a .05
   margin, with no exemption.
3. **The breaching cell is a prespecified likely failure.** H3 in the cell with
   kappa .25, constant omitted modifier .6, N 300 (planning frequency .225; 30%
   on fresh probe seeds) is tested at the same tolerance and reported as
   expected to fail. Its result is reported either way and is not removed from
   any table.
4. **Per-cell allocation**, amending the probe protocol's equal-allocation
   rule: each cell gets its own sized requirement, rounded up to 10, minimum
   20. Every test has the same power as under equal allocation.

## Design

The development pipeline, unchanged: four decisions, B24, two actions, known
uniform randomization; the dial of nine stage-departure penalties plus the
shared model; exact finite-state values. Fresh seed namespace
`terminal-sharing-v1/confirmation/...`, disjoint from fixture, development and
probe.

24 cells: kappa {0, .25, .5, 1} x {no modifier; constant x*y .6; stage-varying
x*y .6} x N {300, 1000}.

| Cell (N = 300) | Replicates | Driven by |
| --- | ---: | --- |
| kappa .25, constant .6 | 1,820 | H3 (prespecified likely failure) |
| kappa 0, no modifier | 560 | H2 |
| kappa .25, no modifier | 450 | H3 |
| kappa 0, constant .6 | 450 | H3 |
| kappa 0, stage-varying .6 | 450 | H3 |
| kappa .25, stage-varying .6 | 450 | H3 |
| All other 18 cells | 20 each | H1 needs 10-17 |

Total **4,540 datasets**, about 5.6 CPU-hours (roughly 30 minutes on 12
workers).

## Hypotheses

The contrast is CV argmax's exact value minus the shared model's, per dataset.

- **H1 gain.** Each of the 12 cells with kappa >= .5: mean contrast > 0.
- **H2 non-inferiority.** The 2 cells with kappa 0 and no modifier: mean
  contrast > -.01.
- H1 and H2 form one family of 14 one-sided t tests (exact Student t), Holm
  step-down at familywise .05. A family is confirmed when every member is.
- **H3 loss tail.** Each of the 6 cells with kappa <= .25 and N = 300: the true
  frequency of losses beyond .02 is below .25. Exact one-sided binomial test at
  .05 per cell, with a Clopper-Pearson upper bound reported. H3 is reported both
  over all six cells and excluding the prespecified likely failure; the
  all-cells result is the headline.

## Failures and completeness

- A failed dataset stays in the denominator. For H3 it counts as a loss, so
  failures cannot help the tail claim. For H1/H2 it is excluded from the t test
  and counted.
- If any planned dataset is missing, or more than 1% fail, the status is
  **inconclusive**, not failed, and nothing is confirmed.
- Secondary quantities (one-SE rule, least pooling, backward stage Q,
  hindsight pooling, shifted population, post-selection score honesty) are
  reported per cell from the same records, without tests.

## Freezing and launch

Freezing is two commits: this protocol and the module, then
`docs/results/terminal_sharing_confirmation_manifest.json`, which names the
first commit and its source identity. The runner refuses to start if the
running source's identity differs from the manifest, and refuses without
`--launch` even when it matches. Run from a worktree at the frozen commit,
detached from the session:

```bash
git worktree add --detach ../treatmentrx-confirm <frozen commit>
cd ../treatmentrx-confirm
PYTHONPATH=src python3 -m treatmentrx.feedback.terminal_sharing_confirmation \
  --output-dir /Users/dongli/Documents/TreatmentRx/artifacts/terminal-sharing-confirmation-v1 \
  --manifest /Users/dongli/Documents/TreatmentRx/docs/results/terminal_sharing_confirmation_manifest.json \
  --jobs 12 --launch
```

The output root is immutable; `--resume` continues only with an identical
protocol and source.

## What a confirmation would and would not establish

Confirmed H1/H2/H3 would establish, for this simulator and these settings, that
CV-selected partial pooling gains over sharing under stage heterogeneity, is not
materially worse than sharing without it, and keeps its small-sample loss tail
within the accepted rate, cell by cell. It would not establish behaviour under
other departure shapes, more actions, observational assignment, dropout, real
data or clinical use.
