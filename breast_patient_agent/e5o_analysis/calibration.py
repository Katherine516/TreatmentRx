"""Month-18 counterfactuals. This evaluator alone reads the latent state and kernel."""

import numpy as np
from scipy.stats import rankdata
from e4.simulation import simulate as training
from e5.patient import simulate, Population, clinician
from e5.policy import assisted
from e5b.forecast import scores, transitions
from e5k.experiment import redraw, SCENARIOS, COUNTS, TRAIN, TEST, fingerprint
from e5l.experiment import Substitution, prepare_case
from e5m.policy import bands
from e5o.experiment import unpack
from e5o.policy import corrected, ARMS
from followup.cohort import draw, tables
from followup.worlds import B

PARTS = ("disease", "function", "joint", "cost")


def components():
    i = np.arange(12)
    d = -(i // 4) / 2
    f = i % 4 / 3 - 1
    return np.column_stack((d, f, d * f, np.zeros(12)))


PART = components()


def marginal(svc, report, fell, d, q, hazard):
    """Reassessment minus no reassessment, integrating orders and service."""
    p0 = assisted(report, fell)
    revised = svc.accuracy * assisted(d, fell) + (1 - svc.accuracy) * assisted(
        1 - d, fell
    )
    p1 = p0 + svc.completion * (revised - p0)
    prob = (svc.risk * d)[:, None]
    change = q[:, 1] - q[:, 0]
    delta = (p1 - p0)[:, None] * change + prob * (
        hazard - q[:, 0] - p1[:, None] * change
    )
    delta[:, 3] -= svc.cost
    return delta


def model_effect(planner, kernel, view, wait, svc, idx, true):
    report, f, _, fell = (a[idx] for a in view.variables(3))
    fitted = kernel.reshape(2, 4, 2, 12) @ PART
    # B is zero after progression. For the component split alone, use
    # E5c's active-standard estimate for function after a waiting event.
    hazard = kernel[1, :, 0].sum(axis=1) @ PART[8:]
    pair = np.stack(
        [
            marginal(svc, report, fell, np.full_like(f, d), fitted[d, f], hazard[f])
            for d in (0, 1)
        ]
    )
    p = planner.active(view, 3, wait)[idx, None]
    return pair[0] + p * (pair[1] - pair[0]), pair[true, np.arange(len(true))]


def simulator(pop, view, svc, idx, state):
    """Evaluate both interventions even for agents displaced from a slot."""
    d = state // 4
    f = state % 4
    report, _, _, fell = (a[idx] for a in view.variables(3))
    kernel = tables()[-1]
    truth = np.diff(kernel, axis=-1, prepend=0) @ PART
    trait = pop.trait[idx]
    exact = marginal(svc, report, fell, d, truth[trait, state], truth[trait, 8 + f, 0])

    def apply(request):
        event = request & (d == 1) & (pop.hazard[3, idx] < svc.risk)
        complete = request & ~event & (pop.complete[3, idx] < svc.completion)
        updated = np.where(pop.correct[3, idx] < svc.accuracy, d, 1 - d)
        final = np.where(event, 2, np.where(complete, updated, report))
        order, _ = clinician(final, fell, pop.assignment[3, idx], pop.accept[3, idx])
        start = np.where(event, 8 + f, state)
        end = draw(kernel[trait, start, order], pop.movement[3, idx])
        result = PART[end].copy()
        if request:
            result[:, 3] = -(
                svc.fee
                + 0.0001 * svc.days
                + 0.001 * (pop.return_visit[3, idx] < svc.extra_visit)
            )
        return result, end

    yes, y = apply(True)
    no, n = apply(False)
    return exact, yes - no, y, n


class Capture(Substitution):
    def scores(self, arm, view, t, wait, svc):
        if t == 3:
            self.history = (view, wait)
        return super().scores(arm, view, t, wait, svc)


def rho(a, b):
    a, b = rankdata(a), rankdata(b)
    a -= a.mean()
    b -= b.mean()
    den = np.sqrt((a @ a) * (b @ b))
    return float(a @ b / den) if den else None


def diagnose(case, service, record, kernel):
    seed, pop, params, _ = case
    new = redraw(pop, seed, record["rep"])
    if fingerprint(new.movement[1:]) != record["stream"]:
        raise ValueError("Draw mismatch")
    svc = SCENARIOS[service]
    q = Capture("HHH", {}, *params, new.tie, COUNTS, 10 if service == "rolling" else 1)
    h = simulate(new, q, "G", svc, COUNTS)
    view, wait = q.history
    idx = np.flatnonzero(h.events[3]["eligible"])
    old = q.benchmark[-1][idx]
    picks = {a: unpack(record["final"][a])[idx] for a in ARMS}
    if any(y.sum() != COUNTS[-1] for y in picks.values()):
        raise ValueError("Invalid slot")
    state = h.states[3, idx]
    exact, observed, y, n = simulator(new, view, svc, idx, state)
    np.testing.assert_array_equal(
        np.where(h.events[3]["request"][idx], y, n), h.states[4, idx]
    )
    np.testing.assert_allclose(observed[:, :3].sum(1), B[y] - B[n], atol=1e-12)
    models = {"O": (*params[:2], kernel), "C": corrected()}
    effects = {}
    for a, (p, values, k) in models.items():
        pred, conditional = model_effect(p, k, view, wait, svc, idx, state // 4)
        raw = scores(p, values, view, 3, wait, svc)[0][idx]
        np.testing.assert_allclose(pred.sum(1), raw, atol=1e-12)
        effects[a] = (pred, conditional, raw)
    details = []
    for a, pick in picks.items():
        weights = pick.astype(float) - old
        for model, (pred, conditional, _) in effects.items():
            item = dict(assignment=a, model=model, moved=int((weights > 0).sum()))
            for key, val in (
                ("pred", pred),
                ("truth", conditional),
                ("exact", exact),
                ("actual", observed),
            ):
                delta = weights @ val / TEST
                item[key] = float(delta.sum())
                item.update({key + "_" + k: float(v) for k, v in zip(PARTS, delta)})
            if model == a[0]:
                local = next(
                    x
                    for x in record["comparisons"]
                    if x["arm"] == a and x["month"] == 18
                )
                np.testing.assert_allclose(
                    [item["pred"], item["actual"]],
                    [local["predicted"], local["realized"]],
                    atol=1e-12,
                )
            details.append(item)
    groups = {"all": np.ones(len(idx), bool)}
    for key, v in (
        ("band", bands(view.functions[0], view.functions[3])),
        ("history", view.reconciled[2]),
        ("order", view.received[2]),
        ("report", view.reports[3]),
    ):
        for level in np.unique(v[idx]):
            groups[key + str(level)] = v[idx] == level
    orig = picks["OR"]
    populations = {
        "eligible": groups["all"],
        "switch": orig ^ old,
        "added": orig & ~old,
        "removed": old & ~orig,
    }
    rows = []
    for name, pool in populations.items():
        for g, group in groups.items():
            mask = pool & group
            if not mask.any():
                continue
            target = observed[mask].sum(1)
            ideal = exact[mask].sum(1)
            for model, (pred, conditional, raw) in effects.items():
                score = raw[mask]
                rows.append(
                    dict(
                        pool=name,
                        group=g,
                        model=model,
                        n=len(score),
                        mean_pred=float(score.mean()),
                        mean_actual=float(target.mean()),
                        mean_exact=float(ideal.mean()),
                        mse=float(np.mean((score - target) ** 2)),
                        zero=float(np.mean(target**2)),
                        oracle_mse=float(np.mean((score - ideal) ** 2)),
                        rank=rho(score, ideal),
                    )
                )
    return details, rows


def analyze_block(data):
    case = prepare_case(data["source"], data["block"])
    logs = training(Population(case[0], TRAIN), "S3").view
    kernel = transitions(logs, case[2][0].model)
    result = []
    for record in data["draws"]:
        details, rows = diagnose(case, data["service"], record, kernel)
        result.append(dict(rep=record["rep"], details=details, rows=rows))
    return result
