"""msk1-v3c: msk1-v3 recalibrated to the doubly robust contrast (protocol Section 14).

Section 13 found that msk1-v3's hazard model misfits the real data where the
propensity weights look: its g-formula contrast is about 0.02 more negative than the
doubly robust estimates, which recover the truth wherever the model holds. A
world that keeps both observed survival curves cannot get there by multiplying
every chemotherapy hazard by a constant, because the observed chemotherapy curve
depends on exactly those hazards. msk1-v3c instead adds one term along the
propensity direction,

    log h_chemo(x) = log h_chemo,v3(x) + delta * (logit e(x) - c),

plus a scalar k(delta) solved so the patients who received chemotherapy keep
msk1-v3's mean exact chemotherapy RMST24 (protocol 14.1: centring the term at their
mean logit, the first design, saturates and cannot reach the target). The
counterfactual chemotherapy hazard therefore moves most for patients unlikely to
receive it. delta is solved so the world's exact contrast equals the cross-fitted
AIPW estimate on the real cohort. The constant multiplier ("baseline" mode) is
built only for comparison.

What it is not. A one-parameter repair chosen to match one estimate; it makes the
world agree with the doubly robust estimators, not with nature.

    PYTHONPATH=src:breast_patient_agent python3.11 -m real_data.world_v3c \\
        --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json \\
        --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/msk1-v3c
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, fields, replace
import json
import math
import pathlib
import shutil
import statistics
import time

from real_data import agent as ag
from real_data import gap
from real_data import sensitivity as sn
from real_data import study as st
from real_data import survival as sv
from real_data import tempo_agent as ta
from real_data import world as wd
from real_data import world_v3 as v3

VERSION = "msk1-v3c"
VERSION_P = "msk1-v3p"
SEED = 20261225
SCAN = tuple(-4.0 + 0.25 * k for k in range(33))
SCALE_STEPS = 60


def _logit(p):
    return math.log(p / (1.0 - p))


@dataclass(frozen=True)
class CalibratedWorld(wd.World):
    """A world whose chemotherapy hazards carry one extra multiplier; see the module docstring."""
    delta: float = 0.0
    center: float = 0.0
    mode: str = "propensity"
    scale: float = 0.0
    scales: tuple = ()  # "piecewise" mode: one scale per hazard piece (protocol 14.2)

    def multiplier(self, r):
        if self.mode == "baseline":
            return math.exp(self.delta)
        return math.exp(self.scale + self.delta * (_logit(self.ps(r)) - self.center))

    def hazards(self, r, a):
        h = wd.World.hazards(self, r, a)
        if not a:
            return h
        if self.mode == "piecewise":
            z = self.delta * (_logit(self.ps(r)) - self.center)
            return [math.exp(k + z) * v for k, v in zip(self.scales, h)]
        f = self.multiplier(r)
        return [f * v for v in h]


def _treated_rmst(world):
    treated = [r for r in world.rows if r["a"] == 1]
    return sum(world.truth(r, 1) for r in treated) / len(treated)


def recalibrated(world, delta, mode="propensity", center=None, renormalize=True):
    """`world` with the extra chemotherapy term at `delta`; in propensity mode the scale k(delta) keeps
    the treated patients' mean chemotherapy RMST24 at the base world's (protocol 14.1)."""
    if center is None:
        treated = [_logit(world.ps(r)) for r in world.rows if r["a"] == 1]
        center = sum(treated) / len(treated)
    base = {f.name: getattr(world, f.name) for f in fields(wd.World)}
    base["label"] = VERSION if mode == "propensity" else VERSION + " baseline"
    out = CalibratedWorld(**base, delta=delta, center=center, mode=mode)
    if mode != "propensity" or not renormalize or delta == 0:
        return out
    goal = _treated_rmst(world)
    lo, hi = -8.0, 8.0
    for _ in range(SCALE_STEPS):  # RMST falls as the scale rises
        mid = (lo + hi) / 2.0
        if _treated_rmst(replace(out, scale=mid)) > goal:
            lo = mid
        else:
            hi = mid
    return replace(out, scale=(lo + hi) / 2.0)


def contrast(world):
    return sum(world.truth(r, 1) - world.truth(r, 0) for r in world.rows) / len(world.rows)


def calibrate(world, target, mode="propensity", tol=1e-6):
    """delta with the world's exact contrast equal to `target`: a scan for a sign change, then bisection."""
    f = lambda d: contrast(recalibrated(world, d, mode)) - target  # noqa: E731
    values = [(d, f(d)) for d in SCAN]
    for (lo, flo), (hi, fhi) in zip(values, values[1:]):
        if flo == 0:
            return recalibrated(world, lo, mode)
        if flo * fhi < 0:
            while hi - lo > tol:
                mid = (lo + hi) / 2.0
                fm = f(mid)
                if (fm < 0) == (flo < 0):
                    lo, flo = mid, fm
                else:
                    hi = mid
            return recalibrated(world, (lo + hi) / 2.0, mode)
    raise ValueError("no delta in the scan reaches the target")


class Piecewise:
    """msk1-v3p's calibration on cached hazards (protocol 14.2): for each delta, scales k_j solved in
    order so the treated patients' mean exact chemotherapy survival at the end of piece j equals the
    base world's; then delta so the cohort contrast hits the target. Pure arithmetic after one pass
    over the base world, so the nested bisections stay cheap."""

    def __init__(self, world):
        treated = [_logit(world.ps(r)) for r in world.rows if r["a"] == 1]
        self.world, self.center = world, sum(treated) / len(treated)
        self.cuts = world.cuts
        self.h0 = [world.hazards(r, 0) for r in world.rows]
        self.h1 = [world.hazards(r, 1) for r in world.rows]
        self.z = [_logit(world.ps(r)) - self.center for r in world.rows]
        self.treated = [i for i, r in enumerate(world.rows) if r["a"] == 1]
        self.lengths = [self.cuts[j + 1] - self.cuts[j] for j in range(len(self.cuts) - 1)]
        self.goals = [sum(self._survival(i, [0.0] * len(self.lengths), 0.0, j + 1) for i in self.treated)
                      / len(self.treated) for j in range(len(self.lengths))]

    def _survival(self, i, scales, delta, pieces):
        """Exact chemotherapy survival of patient i at the end of the first `pieces` pieces."""
        f = math.exp(delta * self.z[i])
        return math.exp(-sum(math.exp(k) * f * h * w for k, h, w in
                             zip(scales[:pieces], self.h1[i][:pieces], self.lengths[:pieces])))

    def scales(self, delta):
        scales = [0.0] * len(self.lengths)
        for j in range(len(self.lengths)):
            lo, hi = -8.0, 8.0
            for _ in range(SCALE_STEPS):  # survival falls as the scale rises
                scales[j] = (lo + hi) / 2.0
                mean = sum(self._survival(i, scales, delta, j + 1) for i in self.treated) / len(self.treated)
                if mean > self.goals[j]:
                    lo = scales[j]
                else:
                    hi = scales[j]
            scales[j] = (lo + hi) / 2.0
        return tuple(scales)

    def contrast(self, delta, scales=None):
        scales = self.scales(delta) if scales is None else scales
        total = 0.0
        for i in range(len(self.h0)):
            f = math.exp(delta * self.z[i])
            h1 = [math.exp(k) * f * h for k, h in zip(scales, self.h1[i])]
            total += sv.piecewise_rmst(h1, self.cuts, ag.TAU) - sv.piecewise_rmst(self.h0[i], self.cuts, ag.TAU)
        return total / len(self.h0) / ag.TAU

    def world_at(self, delta):
        base = {f.name: getattr(self.world, f.name) for f in fields(wd.World)}
        base["label"] = VERSION_P
        return CalibratedWorld(**base, delta=delta, center=self.center, mode="piecewise",
                               scales=self.scales(delta))

    def calibrate(self, target, tol=1e-6):
        values = [(d, self.contrast(d) - target) for d in SCAN]
        for (lo, flo), (hi, fhi) in zip(values, values[1:]):
            if flo == 0:
                return self.world_at(lo)
            if flo * fhi < 0:
                while hi - lo > tol:
                    mid = (lo + hi) / 2.0
                    fm = self.contrast(mid) - target
                    if (fm < 0) == (flo < 0):
                        lo, flo = mid, fm
                    else:
                        hi = mid
                return self.world_at((lo + hi) / 2.0)
        raise ValueError("no delta in the scan reaches the target")


def describe_term(world):
    logits = sorted(_logit(world.ps(r)) for r in world.rows)
    p10, p90 = logits[len(logits) // 10], logits[(9 * len(logits)) // 10]
    out = dict(delta=round(world.delta, 5), mode=world.mode, center_logit=round(world.center, 4),
               scale=round(world.scale, 5), scales=[round(k, 5) for k in world.scales])
    if world.mode == "piecewise":
        z = world.delta * (p10 - world.center), world.delta * (p90 - world.center)
        out["hazard_multiplier_range_at_p10_logit"] = [round(math.exp(k + z[0]), 4) for k in world.scales]
        out["hazard_multiplier_range_at_p90_logit"] = [round(math.exp(k + z[1]), 4) for k in world.scales]
    elif world.mode == "baseline":
        out["hazard_multiplier"] = round(math.exp(world.delta), 4)
    else:
        out["hazard_multiplier_at_p10_logit"] = round(math.exp(world.delta * (p10 - world.center)), 4)
        out["hazard_multiplier_at_p90_logit"] = round(math.exp(world.delta * (p90 - world.center)), 4)
        treated = [world.multiplier(r) for r in world.rows if r["a"] == 1]
        out["mean_multiplier_among_treated"] = round(sum(treated) / len(treated), 4)
    return out


_WORLD = None


def _init(world):
    global _WORLD
    _WORLD = world


def _where_true(index):
    rows = _WORLD.draw(len(_WORLD.rows), SEED + 1000 * index)
    return gap.estimates(rows, "tempo")[0]


def gain_detail(results, label="gate on"):
    """Mean over cohorts of each recommendation summary (study._system); cohorts with none are skipped."""
    out = {}
    for key in ("recommended_endocrine", "recommended_chemo", "benefit", "switch_chance", "gain"):
        values = [r["detail " + label][key] for r in results if r["detail " + label][key] is not None]
        out[key] = dict(mean=round(statistics.mean(values), 5), cohorts=len(values)) if values else None
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", required=True)
    parser.add_argument("--raw", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--replicates", type=int, default=40)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--large", type=int, default=2800)
    parser.add_argument("--form", choices=("renormalized", "piecewise"), default="renormalized",
                        help="renormalized: msk1-v3c and its constant comparison (14.1); piecewise: msk1-v3p (14.2)")
    args = parser.parse_args(argv)
    out = pathlib.Path(args.out)
    if "artifacts" not in out.resolve().parts:
        raise SystemExit("refusing to write outside the git-ignored artifacts/ folder")
    if out.exists():
        raise SystemExit("output folder exists; completed result roots are immutable")
    out.mkdir(parents=True)
    shutil.copytree(pathlib.Path(__file__).resolve().parent, out / "source",
                    ignore=shutil.ignore_patterns("__pycache__"))
    rows = json.loads(pathlib.Path(args.cohort).read_text())
    t0 = time.time()
    report = dict(protocol="docs/BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md Section 14"
                  + (" and 14.2" if args.form == "piecewise" else " and 14.1"), form=args.form, cohort=len(rows))

    def save():
        report["seconds"] = round(time.time() - t0, 1)
        (out / "report.json").write_text(json.dumps(report, indent=2))

    augmented = v3.augment(rows, sn.proxies(pathlib.Path(args.raw), rows))
    shown = [ta.with_tempo(r) for r in augmented]
    target, target_se = ag.aipw_contrast(shown, st.outcome(shown))
    report["target"] = dict(aipw=round(target, 5), se=round(target_se, 5))
    base, _ = v3.fit(augmented)
    report["msk1_v3_contrast"] = round(contrast(base), 5)
    worlds = {}
    report["worlds"] = {}
    if args.form == "piecewise":
        try:
            worlds["piecewise"] = Piecewise(base).calibrate(target)
        except ValueError as error:
            report["unreachable"] = str(error)
            save()
            return
    else:
        for mode in ("propensity", "baseline"):
            worlds[mode] = calibrate(base, target, mode)
    for w in worlds.values():
        report["worlds"][w.label] = dict(term=describe_term(w), check=st.calibration_check(w, augmented))
        save()
    v3c = worlds["piecewise" if args.form == "piecewise" else "propensity"]

    with ProcessPoolExecutor(args.jobs, initializer=_init, initargs=(v3c,)) as pool:
        runs = list(pool.map(_where_true, range(args.replicates)))
    truth = contrast(v3c)
    table = {}
    for name in gap.ESTIMATORS:
        values = [r[name] for r in runs]
        bias = statistics.mean(values) - truth
        mc = statistics.stdev(values) / math.sqrt(len(values))
        table[name] = dict(mean=round(statistics.mean(values), 5), bias=round(bias, 5), mc_se=round(mc, 5),
                           biased_here=abs(bias) > 2 * mc and abs(bias) > 0.005)
    report["where_true"] = dict(truth=round(truth, 5), replicates=len(runs), estimators=table)
    save()

    sees_world = ta.seeing(v3c)
    report["gate"] = []
    for n in (len(rows), args.large):
        blind = st.run_replicates(v3c, n, args.replicates, args.jobs)
        sees = st.run_replicates(sees_world, n, args.replicates, args.jobs)
        report["gate"].append(dict(n=n, blind=st.summarize(v3c, n, blind), seeing=st.summarize(sees_world, n, sees),
                                   seeing_minus_blind=ta.paired(blind, sees),
                                   where_the_gain_comes_from=dict(blind=gain_detail(blind), seeing=gain_detail(sees))))
        save()
    print(json.dumps({k: report[k] for k in ("target", "msk1_v3_contrast")}, indent=2))


if __name__ == "__main__":
    main()
