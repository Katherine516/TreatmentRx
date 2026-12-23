# Priority Implementation: Real-Model Bridge and Continuation Precision

Status: prespecified research screens, not clinical confirmation. Serving
defaults, clinical benefit margins, safety rules and release gates are unchanged.

## 1. Order and scientific targets

1. Exercise the actual `QLearningModel` and `DWOLSModel` against independently
   enumerated finite-world values. Q evaluates an explicitly fixed continuation;
   dWOLS is evaluated only on compatible terminal immediate outcomes.
2. Add a prespecified paired one-standard-error selection option and a
   boundary-aware missing-continuation bridge. Keep the original candidates.
3. Stress raw support near its threshold, beneficial rare treatments, later-stage
   support and informative observation loss. Preserve failures and fallback costs.
4. Prospectively calculate independent-confirmation Monte Carlo and illustrative
   action/history count requirements. Run development screens before deciding
   whether any candidate merits a large locked confirmation.
5. Obtain the human decisions in the existing real-data feasibility protocol.
   This work cannot supply professor, clinical or data-governance approval.

## 2. Actual estimator bridge

`estimation/reference_bridge.py` uses the real model classes, not a replacement
regression implementation. A saturated binary-history design and an explicitly
misspecified omitted-effect-modifier comparator share the same Q target:
immediate utility plus terminal utility under action equal to terminal state.
The callback and versioned identity survive Q refitting. Raw total values are
used; display clamping and division by remaining visits never enter evaluation.
Greedy Q remains the default for existing serving callers.

The terminal dWOLS test encodes synthetic history into its existing basis and
fits living terminal records only. It does not claim the ordinary cross-stage
shared fit is valid, nor invent a baseline sequential dWOLS value.

Death contributes an absorbing -1 terminal utility, with no future action blip.
Unobserved living continuation is explicitly refused: this bridge does not borrow
the RA censoring model under an unvalidated observation mechanism. Separate exact
tabular methods test MAR loss; missingness is never encoded as death or zero.

Four bridge worlds: stochastic/clamped, treatment-switching, absorbing death,
and unsupported observation loss. Planned run: 20 datasets/world, N=1,200,
base seed 408610071. These are point-estimation and target checks, not a bridge
bootstrap coverage study. Both stage indices 0 and 1 are covered. The literal
three-stage tests separately qualify the real benefit rollout's horizon,
absorption and observation control flow at indices 0, 1 and 2; they do not
independently certify the clinical simulation kernel or legacy RA reference.

## 3. Selection and continuation revisions

The minimum held-out augmented contrast-risk selector is retained. The one-SE
option switches away from its prespecified reference only if the mean paired
patient loss improvement exceeds its paired standard error. The reference is
g-computation in the finite laboratory and linear in the three-stage benefit
candidate set. This is a parsimony heuristic, not a hypothesis test, and is not
made valid merely by the label one-SE. All candidate training and selection are
repeated inside each finite-lab patient bootstrap.

The optional boundary-aware continuation bridge adds 12 columns to the existing
32: frozen next-stage policy score differences, their positive-part hinges,
top-two score gap and maximum score, evaluated on the CURRENT observed state.
It reads no unobserved next state. These are proxies for switching surfaces,
not true future margins. Feasibility is respected, including discontinuation of
the usual reference arm. Ridge remains 4; no audit-based hyperparameter tuning.
Original patient grouping remains intact in nuisance cross-fitting.

The real three-stage point screen compares the original and boundary bridges
using the same one-SE selection rule, both randomized and observational
assignment, loss 0.25, training N=2,000, selection N=500, and two datasets per
assignment. Policy development uses 1,500 separate randomized patients. The
assignment basis/ridge are prespecified lean/16, not tuned on this screen.
References use 2,048 common-random-number draws per profile/stage, with separate
Monte Carlo SE. Base seed 508610071. There are no bootstrap intervals or coverage
claims from these eight paired method records. All failures remain recorded.

## 4. Independent precision/support screen

Base seed 308610071; each world's datasets use base + world-index*100000 +
replicate*10. Training, selection and bootstrap use offsets 0, 1 and 2. These
seeds are disjoint from previous exact-target studies and bridge screens.

Planned: eight worlds, 30 independent datasets/world, training N=1,200,
selection N=400, 59 patient-bootstrap draws/dataset; alpha 0.05 and benefit
margin 0.02 in fictional utility units. Methods: fixed g-computation, fixed
sequential IPW, minimum-risk selection, one-SE selection. Four method records
from a dataset are paired, not four independent datasets.

Worlds: supported clamped; terminal treatment switching; death with MAR loss;
beneficial treatment with baseline probability 0.045, 0.055 or 0.02 in history
1; terminal treatment probability 0.02; and observation probability depending
on the unobserved terminal state. The last deliberately violates the fitted
observation assumption and is a sensitivity experiment, not a valid-MAR claim.

The six-contrast simultaneous family comprises two baseline and four terminal
histories. Patient bootstrap refits nuisance models and selection. Any failed
requested resample blocks intervals; point failures do not cancel requested
bootstrap attempts. Conditional and operational coverage, failures, errors among
recommendations, abstention and the value after fixed-A fallback are retained.
The fallback is synthetic and known, not clinician care. Baseline-only support
acceptance fields are explicitly labeled as such; later-stage failures are
reported through complete fit/interval availability and failure reasons.

## 5. Confirmation is a separate deliverable

The executable planner computes normal-approximation outer replication counts,
a one-sided exact zero-event bound requirement, and exact-binomial action/cell
count requirements with a union bound. Default planning assumptions are 95%
coverage, 95% confidence and a one-percentage-point half-width. The anticipated
coverage calculation gives 1,825 independent datasets per scenario; worst-case
binomial variance needs 9,604. Zero events in 299 independent datasets would put
the one-sided 95% upper bound below 1%, for a single prespecified endpoint.
These are planning calculations, not simultaneous certification across methods.

Count examples use fictional products of history frequency, survival,
retention, state frequency and treatment probability. More patients can improve
counts but cannot lift a true treatment probability above a support floor.
They are not clinical recruitment recommendations.

Large confirmation is NOT executed by these screens. Before it starts, freeze
the candidate/rule, target, loss/support assumptions, profile family, acceptable
bias/width, availability, false-claim risk and system-value criteria. Review
bootstrap Monte Carlo stability separately. Retire screen seeds from future
confirmation. The continuation-learning process needs a separate outer loop;
the present three-stage screen conditions on one frozen learned policy.

## 6. Reproduction and evidence protection

```bash
PYTHONPATH=src python3 -m treatmentrx.feedback.priority_study bridge --output artifacts/priority_bridge_20261007.ws6uCu/final_bridge.json --replications 20 --seed 408610071
PYTHONPATH=src python3 -m treatmentrx.feedback.priority_study continuation --output artifacts/priority_bridge_20261007.ws6uCu/final_continuation.json --training-n 2000 --selection-n 500 --replications 2 --seed 508610071
PYTHONPATH=src python3 -m treatmentrx.feedback.priority_study precision --output artifacts/priority_bridge_20261007.ws6uCu/final_precision.json --seed 308610071
PYTHONPATH=src python3 -m treatmentrx.feedback.priority_study plan --output artifacts/priority_bridge_20261007.ws6uCu/final_confirmation_plan.json --seed 608610071
```

Commands deliberately refuse to overwrite evidence. A rerun after tuning
requires a new path and fresh seed allocation. Protocol/source hashes are
written before generation; source changes prevent finalization. Interrupted
progress is preserved. Prior evidence describes its historical source snapshot;
it is not relabeled as validation of these modifications.

See [real-data review requirements](REAL_DATA_FEASIBILITY_PROTOCOL.md). No
clinical release, automatic retraining, persona-to-effect inference, external
message or clinical data acquisition is authorized by this protocol.
