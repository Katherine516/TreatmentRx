"""Step 1: where the real-data answer flips, and whether confounding is left over (protocol Section 10).

Three analyses on the MSK-CHORD cohort, written down before any was computed:

- a tipping point for a hidden confounder whose effects on treatment (gamma_A) and
  on death (gamma_Y) are separated, in worlds that keep everything observed fixed,
  with measured covariates as benchmarks;
- negative-control outcomes: proxies for disease tempo dated on or before time
  zero, which the next line cannot affect, so adjustment that were sufficient
  would leave no "effect" of chemotherapy on them;
- the RMST24 contrast with those proxies added to the adjustment set.

What it cannot do. A tipping point says how strong an unmeasured cause would have
to be, not whether one exists. The proxies are imperfect, so passing them does not
rule confounding out; failing them shows residual confounding, not its size.

    PYTHONPATH=src:breast_patient_agent python3 -m real_data.sensitivity \\
        --cohort artifacts/msk-chord-20261222/derived-v2/cohort.json \\
        --raw artifacts/msk-chord-20261222/raw --out artifacts/msk-chord-20261222/sensitivity-v1
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
import json
import math
import pathlib
import shutil
import time

from real_data import agent as ag
from real_data import extract as ex
from real_data import study as st
from real_data import survival as sv
from real_data import world as wd

BAR = 0.02
GRID = tuple(0.25 * k for k in range(13))  # 0, 0.25, ..., 3
TOLERANCE = 0.001
FULL = ("intercept", "ECOG 1", "ECOG 2+", "ECOG missing", "visceral", "log CA15-3", "CA15-3 missing",
        "CDK4/6 years", "progression at switch", "prior chemotherapy", "prior endocrine", "de novo",
        "liver", "CNS", "outside treatment", "outside unknown", "age per 10 years")
BENCHMARKS = (("ECOG 2+", 2, 1.0), ("ECOG missing", 3, 1.0), ("visceral", 4, 1.0),
              ("CDK4/6 course 12 months shorter", 7, -1.0), ("progression at switch", 8, 1.0),
              ("prior chemotherapy", 9, 1.0), ("de novo", 11, 1.0), ("liver", 12, 1.0), ("CNS", 13, 1.0))
PROXIES = ("P1 log CEA", "P2 CA15-3 rise", "P3 new distant site", "P4 new visceral site", "P5 recent radiation")
CEA_LOOKBACK, RISE_LOOKBACK, RISE_GAP, SITE_LOOKBACK, RADIATION_LOOKBACK = 90, 180, 30, 90, 60
SMALL = 11


# 10.1 The two-parameter world ----------------------------------------------------------

@dataclass(frozen=True)
class TwoParameterWorld(wd.World):
    """MSK1-U(gamma_A, gamma_Y): U ~ Bernoulli(0.5), independent of the covariates, multiplies the odds of
    chemotherapy by exp(gamma_A) and every hazard by exp(gamma_Y). The assignment intercept and the
    hazard scale are solved per patient so the observed propensity and each arm's observed RMST24 are
    unchanged. gamma_A = gamma_Y reproduces `world.ConfoundedWorld`."""
    gamma_a: float = 0.0
    gamma_y: float = 0.0
    cache: dict = field(hash=False, default=None, compare=False)

    def _solve(self, r):
        key = r["key"]
        if key in self.cache:
            return self.cache[key]
        ga, gy = self.gamma_a, self.gamma_y
        e = self.ps(r)
        s = wd._bisect(lambda v: 0.5 * wd._logistic(v) + 0.5 * wd._logistic(v + ga) - e, -40.0, 40.0)
        p1 = {1: 0.5 * wd._logistic(s + ga) / e, 0: 0.5 * (1 - wd._logistic(s + ga)) / (1 - e)}
        scale = {}
        for a in (0, 1):
            h = wd.World.hazards(self, r, a)
            target = wd.World.observed_rmst(self, r, a)

            def gap(log_c, h=h, a=a, target=target):
                c = math.exp(log_c)
                mix = ((1 - p1[a]) * sv.piecewise_rmst([c * v for v in h], self.cuts, ag.TAU)
                       + p1[a] * sv.piecewise_rmst([c * math.exp(gy) * v for v in h], self.cuts, ag.TAU)) / ag.TAU
                return target - mix
            scale[a] = math.exp(wd._bisect(gap, -20.0, 20.0))
        self.cache[key] = (s, scale)
        return s, scale

    def u_hazards(self, r, a, u):
        _, scale = self._solve(r)
        factor = scale[a] * (math.exp(self.gamma_y) if u else 1.0)
        return [factor * v for v in wd.World.hazards(self, r, a)]

    def truth(self, r, a):
        return 0.5 * sum(sv.piecewise_rmst(self.u_hazards(r, a, u), self.cuts, ag.TAU) for u in (0, 1)) / ag.TAU


def two_parameter(world, gamma_a, gamma_y):
    return TwoParameterWorld(world.rows, world.propensity_beta, world.hazard_beta, world.censoring,
                             world.interaction_penalty, "MSK1-U({:g}, {:g})".format(gamma_a, gamma_y),
                             world.cuts, columns=world.columns, gamma_a=gamma_a, gamma_y=gamma_y, cache={})


def summary(world):
    """Mean true contrast (chemotherapy minus endocrine) and the share below -BAR."""
    contrasts = [world.truth(r, 1) - world.truth(r, 0) for r in world.rows]
    return sum(contrasts) / len(contrasts), sum(1 for c in contrasts if c < -BAR) / len(contrasts)


_WORLD = None


def _init(world):
    global _WORLD
    _WORLD = world


def _point(pair):
    return pair, summary(two_parameter(_WORLD, *pair))


def diagonal_root(world, target, lo=0.0, hi=3.0, tol=TOLERANCE):
    """gamma with mean contrast = target on gamma_A = gamma_Y, by bisection; None if not bracketed."""
    f = lambda g: summary(two_parameter(world, g, g))[0] - target  # noqa: E731
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        return None
    while hi - lo > tol:
        mid = (lo + hi) / 2.0
        if (f(mid) < 0) == (flo < 0):
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2.0, 4)


def crossing(values, grid, target):
    """First grid point (linearly interpolated) where the sequence crosses `target` upwards; None if never."""
    for (g0, v0), (g1, v1) in zip(zip(grid, values), zip(grid[1:], values[1:])):
        if v0 < target <= v1:
            return round(g0 + (target - v0) * (g1 - g0) / (v1 - v0), 3)
    return None


def benchmarks(world, rows):
    """Each measured covariate's log OR on chemotherapy (propensity) and log HR on death (hazard model)."""
    pieces = world.pieces
    out = []
    for name, j, sign in BENCHMARKS:
        log_or = sign * world.propensity_beta[j]
        log_hr = sign * world.hazard_beta[pieces + j - 1]
        out.append(dict(covariate=name, log_or=round(log_or, 4), log_hr=round(log_hr, 4),
                        odds_ratio=round(math.exp(log_or), 3), hazard_ratio=round(math.exp(log_hr), 3),
                        both_positive=log_or > 0 and log_hr > 0))
    return out


# 10.2 Proxies dated on or before time zero -----------------------------------------------

def time_zeros(raw, keys):
    """Time zero (the next line's start day) for each cohort key, re-derived with the extract's own rules."""
    keys = set(keys)
    treatments = {}
    for t in ex.read(raw, "data_timeline_treatment"):
        if t["PATIENT_ID"] in keys and ex.num(t["START_DATE"]) is not None:
            treatments.setdefault(t["PATIENT_ID"], []).append(t)
    out = {}
    for pid, tx in treatments.items():
        tx.sort(key=lambda t: ex.num(t["START_DATE"]))
        start, end = ex.cdk_course(tx)
        day, kind, _, _ = ex.next_line(tx, start, end)
        out[pid] = (day, kind)
    return out


def _dated(raw, name, keys, value):
    out = {}
    for row in ex.read(raw, name):
        if row["PATIENT_ID"] in keys:
            v = value(row)
            if v is not None:
                out.setdefault(row["PATIENT_ID"], []).append(v)
    return out


def proxies(raw, rows):
    """P1-P5 per cohort key; None where undefined. Checks the re-derived time zero matches each row's arm."""
    keys = {r["key"] for r in rows}
    zero = time_zeros(raw, keys)
    for r in rows:
        day, kind = zero[r["key"]]
        if int(kind == "chemotherapy") != r["a"]:
            raise ValueError("re-derived next line disagrees with the extract")
    lab = lambda row: ((ex.num(row["START_DATE"]), ex.num(row["RESULT"]))  # noqa: E731
                       if ex.num(row["START_DATE"]) is not None and ex.num(row["RESULT"]) is not None else None)
    cea = _dated(raw, "data_timeline_cea_labs", keys, lab)
    ca = _dated(raw, "data_timeline_ca_15-3_labs", keys, lab)
    sites = _dated(raw, "data_timeline_tumor_sites", keys,
                   lambda s: (ex.num(s["START_DATE"]), s["TUMOR_SITE"])
                   if s["TUMOR_SITE"] in ex.DISTANT and ex.num(s["START_DATE"]) is not None else None)
    radiation = _dated(raw, "data_timeline_radiation", keys,
                       lambda t: ex.num(t["START_DATE"]) if t["SUBTYPE"] == "Radiation Therapy" else None)
    out = {}
    for key in keys:
        day = zero[key][0]
        c = ex.last_within(cea.get(key, []), day, CEA_LOOKBACK)
        window = sorted((d, v) for d, v in ca.get(key, []) if day - RISE_LOOKBACK <= d <= day)
        rise = None
        if len(window) >= 2 and window[-1][0] - window[0][0] >= RISE_GAP:
            rise = math.log(max(window[-1][1], 1.0) / max(window[0][1], 1.0))
        first = {}
        for d, s in sites.get(key, []):
            first[s] = min(d, first.get(s, d))
        recent = {s for s, d in first.items() if day - SITE_LOOKBACK <= d <= day}
        out[key] = {
            PROXIES[0]: None if c is None else math.log(max(c, 0.5)),
            PROXIES[1]: rise,
            PROXIES[2]: float(bool(recent)),
            PROXIES[3]: float(bool(recent & ex.VISCERAL)),
            PROXIES[4]: float(any(day - RADIATION_LOOKBACK <= d <= day for d in radiation.get(key, []))),
        }
    return out


def _pooled_sd(values, arms):
    var = []
    for a in (0, 1):
        v = [x for x, b in zip(values, arms) if b == a]
        m = sum(v) / len(v)
        var.append(sum((x - m) ** 2 for x in v) / max(len(v) - 1, 1))
    return math.sqrt((var[0] + var[1]) / 2.0)


def negative_controls(rows, table):
    """Raw and AIPW-adjusted standardized differences of each proxy, chemotherapy minus endocrine."""
    out = []
    for name in PROXIES:
        sub = [r for r in rows if table[r["key"]][name] is not None]
        y = [table[r["key"]][name] for r in sub]
        arms = [r["a"] for r in sub]
        n = {a: sum(1 for b in arms if b == a) for a in (0, 1)}
        sd = _pooled_sd(y, arms)
        means = {a: sum(v for v, b in zip(y, arms) if b == a) / n[a] for a in (0, 1)}
        est, se = ag.aipw_contrast(sub, y)
        entry = dict(proxy=name, n=len(sub), n_chemotherapy=n[1], n_endocrine=n[0],
                     raw_smd=round((means[1] - means[0]) / sd, 4),
                     adjusted_smd=round(est / sd, 4), adjusted_smd_se=round(se / sd, 4),
                     signal=abs(est / sd) > ag.SMD_MAX)
        if name in PROXIES[2:]:
            counts = {a: sum(v for v, b in zip(y, arms) if b == a) for a in (0, 1)}
            entry["share"] = {ag.ARMS[a]: (round(counts[a] / n[a], 3) if counts[a] >= SMALL else "<11 suppressed")
                              for a in (0, 1)}
        out.append(entry)
    return out


# 10.3 Proxy-augmented adjustment -----------------------------------------------------------

def augmented_columns(rows, table):
    """Full features plus P1-P5; P1 and P2 centred with a missing indicator and 0 where missing."""
    centres = {}
    for name in PROXIES[:2]:
        v = [table[r["key"]][name] for r in rows if table[r["key"]][name] is not None]
        centres[name] = sum(v) / len(v)

    def columns(r):
        p = table[r["key"]]
        x = ag.features("full", r, tempo=False)
        for name in PROXIES[:2]:
            x += [0.0, 1.0] if p[name] is None else [p[name] - centres[name], 0.0]
        return x + [p[name] for name in PROXIES[2:]]
    return columns


def augmented_gate(rows, columns):
    """The cohort gate with a cross-fitted propensity on the augmented features (same folds and clip)."""
    held = {}
    for f in range(ag.FOLDS):
        train = [r for r in rows if ag.fold_of(r["key"]) != f]
        beta = ag.fit_logistic([columns(r) for r in train], [r["a"] for r in train], ag.NUISANCE_PENALTY)
        for r in rows:
            if ag.fold_of(r["key"]) == f:
                eta = sum(b * v for b, v in zip(beta, columns(r)))
                held[r["key"]] = min(max(1.0 / (1.0 + math.exp(-eta)), ag.CLIP), 1 - ag.CLIP)
    ess = {}
    for a in (0, 1):
        w = [1.0 / held[r["key"]] if a else 1.0 / (1.0 - held[r["key"]]) for r in rows if r["a"] == a]
        ess[ag.ARMS[a]] = round(sum(w) ** 2 / sum(v * v for v in w) / len(w), 4)
    x = [columns(r) for r in rows]
    arms = [r["a"] for r in rows]
    worst = 0.0
    for j in range(1, len(x[0])):
        col = [xi[j] for xi in x]
        sd = _pooled_sd(col, arms)
        if sd <= 0:
            continue
        means = []
        for a in (0, 1):
            pairs = [(c, r) for c, r in zip(col, rows) if r["a"] == a]
            w = [1.0 / held[r["key"]] if a else 1.0 / (1.0 - held[r["key"]]) for _, r in pairs]
            means.append(sum(wi * c for wi, (c, _) in zip(w, pairs)) / sum(w))
        worst = max(worst, abs(means[1] - means[0]) / sd)
    clipped = sum(1 for e in held.values() if e <= ag.CLIP or e >= 1 - ag.CLIP) / len(held)
    passed = min(ess.values()) >= ag.ESS_MIN and worst <= ag.SMD_MAX and clipped <= ag.CLIPPED_MAX
    return dict(passed=passed, ess_ratio=ess, max_weighted_smd=round(worst, 4), clipped_share=round(clipped, 4))


# Run ----------------------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cohort", required=True)
    parser.add_argument("--raw", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--jobs", type=int, default=8)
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
    raw = pathlib.Path(args.raw)
    t0 = time.time()
    report = dict(protocol="docs/BREAST_MSK_CHORD_TRAINING_PROTOCOL_20261222.md Section 10", cohort=len(rows))

    def save():
        report["seconds"] = round(time.time() - t0, 1)
        (out / "report.json").write_text(json.dumps(report, indent=2))

    y = st.outcome(rows)
    primary, est_se = ag.aipw_contrast(rows, y)
    report["primary_aipw"] = dict(estimate=round(primary, 4), se=round(est_se, 4))

    # 10.2 and 10.3 first: they are fast.
    table = proxies(raw, rows)
    report["negative_controls"] = negative_controls(rows, table)
    columns = augmented_columns(rows, table)
    est, se = ag.aipw_contrast(rows, y, columns=columns)
    report["augmented"] = dict(estimate=round(est, 4), se=round(se, 4), shift=round(est - primary, 4),
                               exceeds_allowance=abs(est - primary) > 0.033,
                               gate=augmented_gate(rows, columns))
    report["laboratory_files"] = sorted(p.name for p in raw.glob("data_timeline_*labs*"))
    save()

    # 10.1 Tipping point.
    world, _ = wd.fit_world(rows)
    report["world"] = dict(label=world.label, interaction_penalty=world.interaction_penalty)
    report["benchmarks"] = benchmarks(world, rows)
    report["diagonal"] = dict(gamma_zero=diagonal_root(world, 0.0), gamma_bar=diagonal_root(world, -BAR))
    save()
    pairs = [(ga, gy) for ga in GRID for gy in GRID]
    marked = [(b["log_or"] * k, b["log_hr"] * k) for b in report["benchmarks"] if b["both_positive"] for k in (1, 2)]
    with ProcessPoolExecutor(args.jobs, initializer=_init, initargs=(world,)) as pool:
        results = dict(pool.map(_point, pairs + marked, chunksize=4))
    report["grid"] = [dict(gamma_a=ga, gamma_y=gy, mean_contrast=round(results[(ga, gy)][0], 5),
                           share_below_bar=round(results[(ga, gy)][1], 4)) for ga, gy in pairs]
    report["contours"] = []
    for ga in GRID:
        values = [results[(ga, gy)][0] for gy in GRID]
        report["contours"].append(dict(gamma_a=ga, gamma_y_at_bar=crossing(values, GRID, -BAR),
                                       gamma_y_at_zero=crossing(values, GRID, 0.0)))
    for b in report["benchmarks"]:
        if b["both_positive"]:
            for k, label in ((1, "at"), (2, "at_twice")):
                d, share = results[(b["log_or"] * k, b["log_hr"] * k)]
                b[label] = dict(mean_contrast=round(d, 5), share_below_bar=round(share, 4), flips=d >= 0)
    save()
    print(json.dumps({k: report[k] for k in ("primary_aipw", "augmented", "diagonal")}, indent=2))


if __name__ == "__main__":
    main()
