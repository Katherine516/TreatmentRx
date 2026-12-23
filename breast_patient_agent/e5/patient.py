"""Scheduled observations, reassessment queues and paired treatment pathways."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from e4.simulation import DAYS, Draws, View, observe
from followup.cohort import draw, tables
from followup.worlds import B
from selection_timing.policies import ACCEPTANCE
from .policy import RANKINGS


class Population(Draws):
    def __init__(self, seed, n):
        super().__init__(seed, n)
        # Independent, patient-visit-indexed draws remain coupled across arms.
        rng = np.random.default_rng([seed, 5505])
        (
            self.tie,
            self.complete,
            self.correct,
            self.return_visit,
            self.hazard,
            self.shift,
        ) = rng.random((6, 4, n))


@dataclass
class Pathway:
    states: np.ndarray
    events: list

    def outcomes(self):
        state = self.states[-1]
        return dict(
            value=B[state],
            advanced=(state // 4 == 2).astype(float),
            function=state % 4,
            controlled=(state // 4 == 0).astype(float),
        )


def clinician(report, fell, assigned, acceptance):
    """Simple advice whenever feasible, with the E4 usual-care fallback."""
    can = report < 2
    usual = assigned < np.where(report == 1, np.where(fell, 0.35, 0.75), 0.15)
    follow = can & (acceptance < ACCEPTANCE)
    order = np.where(follow, report == 1, usual) & can
    return order.astype(int), follow


def simulate(pop, planner, arm, service, quota=None, positive=False):
    from .policy import select

    if arm not in ("A", "B", *RANKINGS) or (positive and arm != "G"):
        raise ValueError("Invalid strategy")
    if arm in RANKINGS and (quota is None or len(quota) != 3):
        raise ValueError("Require three visit quotas")
    view = View(pop.persona)
    states, events = [pop.initial], []
    kernel = tables()[-1]
    last_wait = np.zeros_like(pop.initial)
    for t in range(4):
        state = states[-1]
        true, f = state // 4, state % 4
        day = DAYS * t
        if t:
            # The prior visit is reconciled by this visit. A same-visit
            # reference is never supplied to the queue or fallback clinician.
            view.reconciled.append(states[t - 1] // 4)
        before = view.reconciled[-1] if t else true
        change = np.where(
            last_wait == 0,
            pop.change[t],
            last_wait + 1 + np.floor(pop.shift[t] * (DAYS - last_wait)).astype(int),
        )
        report, age, missing, assessed, _ = observe(
            t, true, before, pop.delay[t], pop.missing[t], change
        )
        view.reports.append(report)
        view.functions.append(f)
        view.ages.append(age)
        view.missing.append(missing)
        view.assessed.append(assessed)
        view.issued.append(np.full_like(f, day))
        eligible = (age > 0) & (report < 2)
        request = np.zeros_like(eligible)
        if t and arm == "B":
            request = eligible
        elif t and arm in RANKINGS:
            score = planner.scores(arm, view, t, last_wait, service)
            request = select(eligible, score, pop.tie[t], quota[t - 1], positive)

        # A service attempt costs a full turnaround even if unusable. A new
        # advanced event overrides any pending report and forces standard care.
        wait = request.astype(int) * service.days
        progression = request & (true == 1) & (pop.hazard[t] < service.risk)
        complete = request & ~progression & (pop.complete[t] < service.completion)
        incorrect = complete & (pop.correct[t] >= service.accuracy)
        update = np.where(incorrect, 1 - true, true)
        final = np.where(progression, 2, np.where(complete, update, report))
        extra = request & (pop.return_visit[t] < service.extra_visit)
        fell = view.variables(t)[-1]
        order, followed = clinician(final, fell, pop.assignment[t], pop.accept[t])
        original, _ = clinician(report, fell, pop.assignment[t], pop.accept[t])
        if (request & ~eligible).any() or (order[final == 2] != 0).any():
            raise ArithmeticError("Misallocated request or order")
        view.orders.append(order)
        view.received.append(order)
        events.append(
            dict(
                eligible=eligible,
                request=request,
                complete=complete,
                incorrect=incorrect,
                failed=request & ~complete & ~progression,
                wait=wait,
                extra=extra,
                during_wait=progression,
                updated=complete & (final != report),
                order_change=complete & (order != original),
                offer=final < 2,
                accepted=followed,
                intensified=order,
                missing=missing,
                age=age,
            )
        )
        start = np.where(progression, 8 + f, state)
        states.append(draw(kernel[pop.trait, start, order], pop.movement[t]))
        last_wait = wait
    return Pathway(np.asarray(states), events)
