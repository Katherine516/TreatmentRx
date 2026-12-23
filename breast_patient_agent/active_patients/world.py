"""MSK1-B(theta): the MSK1 world with active patients, calibrated so observed behaviour changes nothing.

A patient agent is an MSK1 patient (a real covariate row, the fitted usual-care
propensity, the fitted piecewise-exponential death hazards h_a) who, once an arm
is ordered, moves through `multistate`'s behaviour states with the fitted rates
of `behaviour`. While off therapy before progression (paused, lost, stopped) the
death hazard is multiplied by exp(theta); elsewhere it is c_a(x) h_a(t).

Calibration. c_a(x) is solved per patient and arm so that the RMST24 under the
behaviour MSK-CHORD shows (every patient starts, persistence scale 1, no
advice-discordance penalty) equals MSK1's RMST24 for that patient and arm. So the
observational data the TreatmentRx agent is trained on are MSK1's in RMST24, and
the only new thing in this world is what a change in behaviour does. With theta
= 0 behaviour cannot move survival and c = 1 exactly.

Targets this makes exact, per patient and ordered arm:

    itt(a, scale, kappa, pi)  RMST24 fraction when arm a is ordered and the patient behaves
                              with that persistence scale, discordance multiplier and
                              never-start probability
    pp(a)                     the per-protocol RMST24: nobody deviates (scale 0, pi 0)

The behaviour model is a fitted model of one tertiary centre's records and theta
is assumed; the targets are this world's, not nature's.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import random

from active_patients import multistate as ms
from real_data import agent as ag
from real_data import survival as sv

TAU = ag.TAU
CUTS = (0.0, 3.0, 6.0, 12.0, 18.0)  # union of MSK1's and the behaviour model's cuts, last piece unbounded


def _piece(cuts, t):
    j = 0
    while j + 1 < len(cuts) and cuts[j + 1] <= t:
        j += 1
    return j


def _secant(f, x0, x1, tol=1e-10, iterations=60):
    f0, f1 = f(x0), f(x1)
    for _ in range(iterations):
        if f1 == f0:
            break
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
        x0, f0, x1 = x1, f1, x2
        f1 = f(x1)
        if abs(f1) < tol:
            break
    return x1


@dataclass(frozen=True)
class ActiveWorld:
    base: object  # real_data.world.World (msk1-v2)
    behaviour: object  # behaviour.BehaviourModel
    theta: float = 0.0
    cache: dict = field(hash=False, compare=False, default_factory=dict)

    @property
    def rows(self):
        return self.base.rows

    @property
    def label(self):
        return "MSK1-B(HR off {:.2f})".format(math.exp(self.theta))

    def calibrated(self):
        """Whether c can be 1: only when neither theta nor phi makes behaviour move survival."""
        return self.theta == 0.0 and self.behaviour.phi == 0.0

    def ps(self, r):
        return self.base.ps(r)

    def process(self, r, a, scale=1.0, kappa=1.0):
        h = self.base.hazards(r, a)
        on = self.behaviour.leave_on(r, a, scale * kappa)
        bcuts = self.behaviour.cuts
        death = tuple(h[_piece(self.base.cuts, t)] for t in CUTS)
        leave = tuple(on[_piece(bcuts, t)] for t in CUTS)
        returns = dict(self.behaviour.returns)
        return ms.Process(CUTS, death, leave, returns, self.theta, self.behaviour.phi)

    def c(self, r, a):
        key = ("c", r.get("base_key", r["key"]), a)
        if key not in self.cache:
            if self.calibrated():
                self.cache[key] = 1.0
            else:
                target = self.base.truth(r, a) * TAU
                proc = self.process(r, a)
                log_c = _secant(lambda v: ms.rmst(proc, math.exp(v), TAU) - target, 0.0, -0.1)
                self.cache[key] = math.exp(log_c)
        return self.cache[key]

    def _rmst(self, r, a, scale, kappa, start):
        key = ("r", r.get("base_key", r["key"]), a, scale, kappa, start)
        if key not in self.cache:
            proc = self.process(r, a, scale, kappa)
            self.cache[key] = ms.rmst(proc, self.c(r, a), TAU, {start: 1.0}) / TAU
        return self.cache[key]

    def itt(self, r, a, scale=1.0, kappa=1.0, pi=0.0):
        """RMST24 fraction when arm a is ordered and the patient behaves as described."""
        value = (1.0 - pi) * self._rmst(r, a, scale, kappa, "on")
        if pi:
            value += pi * self._rmst(r, a, scale, kappa, "stopped")
        return value

    def pp(self, r, a):
        return self.itt(r, a, 0.0)

    # Data generation -------------------------------------------------------------

    def patient(self, base, rng, a, scale=1.0, kappa=1.0, pi=0.0):
        """One trajectory after arm a is ordered: dict(started, death, censor, events)."""
        started = not (pi and rng.random() < pi)
        proc = self.process(base, a, scale, kappa)
        death, events = ms.sample(proc, self.c(base, a), rng, TAU, "on" if started else "stopped")
        censor = self.base._censor(a, rng)
        return dict(started=started, death=death, censor=censor, events=events)

    def draw(self, n, seed, scale=1.0, pi=0.0):
        """An observational cohort under usual care with active patients: real_data rows plus what a
        per-protocol analysis needs. `a` is the ordered arm (intention to treat)."""
        rng = random.Random(seed)
        out = []
        for i in range(n):
            base = self.rows[rng.randrange(len(self.rows))]
            a = int(rng.random() < self.ps(base))
            traj = self.patient(base, rng, a, scale, 1.0, pi)
            death = traj["death"]
            end = min(death if death is not None else math.inf, traj["censor"], TAU)
            event = int(death is not None and death <= min(traj["censor"], TAU))
            deviation = 0.0 if not traj["started"] else next(
                (t for t, name, _ in traj["events"] if name in ms.DEVIATIONS), math.inf)
            left_on = next((t for t, name, _ in traj["events"] if name == "progression_end"), math.inf)
            out.append(dict(base, key="msk1b-{}-{:05d}".format(seed, i), base_key=base["key"], a=a, time=max(end, 1e-3), event=event,
                            deviation=deviation, left_on=left_on, scale=scale, pi=pi))
        return out

    # Per-protocol outcomes ----------------------------------------------------------

    def ipcw_outcome(self, rows, scale=1.0, pi=0.0):
        """Inverse-probability-of-censoring-weighted RMST24 fraction, censoring at the first deviation.

        Y = D min(T, tau) / tau / K, where D = 1 when min(T, tau) was seen before administrative
        censoring and before any deviation, and K is the probability of that given the patient's own
        observed history: the arm's reverse Kaplan-Meier at min(T, tau), times the chance of starting,
        times exp(-integral of the deviation hazard while `on`). Its mean given (x, a) is pp(a) when
        the behaviour model and censoring curve are right, which in this world they are."""
        y = []
        for r in rows:
            t = min(r["time"], TAU)
            seen = r["event"] or r["time"] >= TAU
            if not seen or r["deviation"] <= t:
                y.append(0.0)
                continue
            k = sv.survival_at(self.base.censoring[r["a"]], t - 1e-9) * (1.0 - pi)
            k *= math.exp(-self.deviation_cumulative(r, r["a"], min(t, r["left_on"]), scale))
            y.append(t / TAU / k)
        return y

    def deviation_cumulative(self, r, a, until, scale=1.0):
        on = self.behaviour.leave_on(r, a, scale)
        cuts = list(self.behaviour.cuts) + [math.inf]
        total = 0.0
        for j in range(len(on)):
            x = min(until, cuts[j + 1]) - cuts[j]
            if x <= 0:
                break
            total += x * sum(v for k, v in on[j].items() if k in ms.DEVIATIONS)
        return total


def naive_pp(rows):
    """Per-protocol by artificial censoring at the first deviation, with ordinary KM pseudo-values: it
    assumes deviation is independent of everything, which this world says it is not."""
    times = [min(r["time"], r["deviation"]) if r["deviation"] < r["time"] else r["time"] for r in rows]
    events = [int(r["event"] and r["deviation"] >= r["time"]) for r in rows]
    return [v / TAU for v in sv.pseudo_rmst([max(t, 1e-3) for t in times], events, TAU)]
