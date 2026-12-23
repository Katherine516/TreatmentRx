"""Patient behaviour on the index line, from the local MSK-CHORD treatment timeline, and its fitted hazards.

Identified from the data (all dated, all on or after time zero, the start of the
next line after the first CDK4/6 course; definitions are draft rules nobody
clinical has reviewed):

- The line: records of the agents that defined it (`real_data.extract.next_line`)
  starting at time zero or later, joined while the gap is at most COURSE_GAP
  days. It ends at the end of that joined course, or when a new systemic agent
  outside the line starts, whichever is first.
- How it ended. `progression_end` when an NLP progression report dated at least
  PROGRESSION_LAG days after time zero exists by the end + PROGRESSION_GRACE
  days. Otherwise it ended before any recorded progression: `switch` when a new
  systemic line starts within SWITCH_DAYS of the end, else `stop_early`. Still on
  the line within CENSOR_DAYS of death or last follow-up: no transition.
- `pause`: a gap of PAUSE_MIN to COURSE_GAP days inside the joined course.
- `miss_follow_up`: no recorded contact (performance status, CA15-3 or CEA,
  imaging progression report, tumour-site or cancer-presence report, a treatment
  start) for more than LOST_DAYS while on the line. The patient is `lost` from
  the last contact + LOST_DAYS to the next contact.
- After `stop_early`: the time to the next systemic line (`next_line`).
- Death: a Poisson regression on split time with indicators for being past a
  progression end (`done`; its log hazard ratio is the world's phi) and for the
  off-therapy states (reported, confounded, unused). Progression after a switch
  or a later line is not followed, so `switched` time includes some
  post-progression time and phi is, if anything, too small.

Hazards out of `on` are Poisson regressions on split time-on-line (pieces at
CUTS) with ridge-penalized covariates: the ordered arm, ECOG (1, 2+, missing),
visceral disease, prior chemotherapy. Rare transitions get one baseline piece.
Return rates (resume, return, next_line) are constant: events over exposure.

What these data do not show, and why it matters here. NLP progression reports
are dense: in a placebo window at a fixed time on the line, 63% of patients had
one, so "before any recorded progression" is strict and some early stops will be
read as progression ends. Pauses and missed follow-up are rare in a tertiary
centre's records and in a regimen-level timeline: dose holds and short gaps are
invisible. A record never shows the order that was not started, or the
recommendation behind the order. Those are in `assumptions`.
"""
from __future__ import annotations

import collections
from dataclasses import dataclass, field
import json
import math

from active_patients import multistate as ms
from real_data import extract as ex
from real_data import survival as sv

COURSE_GAP = 90
PAUSE_MIN = 14
PROGRESSION_LAG = 30
PROGRESSION_GRACE = 30
SWITCH_DAYS = 60
CENSOR_DAYS = 30
LOST_DAYS = 90
HORIZON = 24.0
CUTS = (0.0, 3.0, 6.0, 12.0)
COMMON = ("progression_end", "stop_early", "switch")  # piecewise baselines
RARE = ("pause", "miss_follow_up")  # one baseline piece
# Transitions whose arm effect differs by piece (ridge-penalized deviations from the common arm effect):
# without them the simulated chemotherapy line ends at progression too late (phase A check).
ARM_PIECES = ("progression_end",)
TRANSITIONS = COMMON + RARE
PENALTY = 2.0
RARE_PENALTY = 20.0
CONTACT_FILES = ("data_timeline_performance_status", "data_timeline_ca_15-3_labs", "data_timeline_cea_labs",
                 "data_timeline_progression", "data_timeline_tumor_sites", "data_timeline_cancer_presence")


def covariates(r, a):
    return [float(a), float(r["ecog"] == "1"), float(r["ecog"] == "2+"), float(r["ecog"] == "missing"),
            float(r["visceral"]), float(r["prior_chemo"])]


COVARIATE_NAMES = ("chemotherapy", "ECOG 1", "ECOG 2+", "ECOG missing", "visceral", "prior chemotherapy")


# Extraction -------------------------------------------------------------------------

def _union(spans):
    spans = sorted(spans)
    out = [list(spans[0])]
    for a, b in spans[1:]:
        if a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def episode(r, treatments, progression, contacts):
    """The index line of one cohort row as a list of (state, start, end, exit) in months, plus the exit.

    `treatments` are the patient's dated records, `progression` the days of NLP progression reports,
    `contacts` the days of any recorded contact. Months run from time zero."""
    start, end = ex.cdk_course(treatments)
    day, _, agents, _ = ex.next_line(treatments, start, end)
    month = ex.MONTH
    follow_end = day + r["time"] * month
    horizon = day + HORIZON * month
    line = [(ex.num(t["START_DATE"]), ex._stop(t, ex.num(t["START_DATE"]))) for t in treatments
            if t["AGENT"] in agents and ex.num(t["START_DATE"]) >= day - 1]
    blocks = _union(line)
    course = [blocks[0]]
    for b in blocks[1:]:
        if b[0] - course[-1][1] > COURSE_GAP:
            break
        course.append(b)
    line_end = course[-1][1]
    later = [ex.num(t["START_DATE"]) for t in treatments
             if t["SUBTYPE"] in ex.SYSTEMIC and t["AGENT"] not in ex.CDK | ex.OVARIAN | set(agents)
             and ex.num(t["START_DATE"]) > day + 30]
    nxt = min(later) if later else None
    if nxt is not None and nxt < line_end:
        line_end = nxt
    pauses = [(a[1], b[0]) for a, b in zip(course, course[1:]) if PAUSE_MIN <= b[0] - a[1] and a[1] < line_end]
    first_prog = min((d for d in progression if d >= day + PROGRESSION_LAG), default=None)
    stop = min(line_end, follow_end, horizon)
    if line_end >= min(follow_end, horizon) - CENSOR_DAYS:
        exit_ = None
        stop = min(follow_end, horizon)
    elif first_prog is not None and first_prog <= line_end + PROGRESSION_GRACE:
        exit_ = "progression_end"
    elif nxt is not None and nxt - line_end <= SWITCH_DAYS:
        exit_ = "switch"
    else:
        exit_ = "stop_early"
    seen = sorted({d for d in contacts if day <= d <= stop} | {day})
    lost = []
    for a, b in zip(seen, seen[1:] + [stop]):
        if b - a > LOST_DAYS and a + LOST_DAYS < stop:
            lost.append((a + LOST_DAYS, min(b, stop)))
    # Pauses take precedence over a contact gap that overlaps them.
    lost = [(a, b) for a, b in lost if not any(pa < b and a < pb for pa, pb in pauses)]
    off = sorted((a, b, kind) for kind, spans in (("paused", pauses), ("lost", lost)) for a, b in spans if a < stop)
    states = []
    t = day
    for a, b, kind in off:
        b = min(b, stop)
        if a <= t:
            # An off interval that abuts or overlaps the previous one extends it: there is no off-to-off move.
            if states and states[-1][0] != "on":
                s, a0, b0, _ = states[-1]
                t = max(b0, b)
                states[-1] = (s, a0, t, "on" if t < stop else None)
            continue
        states.append(("on", t, a, kind))
        states.append((kind, a, b, "on" if b < stop else None))
        t = b
    if stop > t:
        states.append(("on", t, stop, ms.FROM_ON.get(exit_) if exit_ else None))
    elif exit_ is not None:
        # The line ended while off therapy: the state machine has no such move, so the episode is censored there.
        exit_ = None
    after = None
    if exit_ == "stop_early":
        until = min(follow_end, horizon)
        if nxt is not None and nxt <= until:
            after = ("stopped", line_end, nxt, "switched")
        else:
            after = ("stopped", line_end, until, None)
    to_month = [(s, (a - day) / month, (b - day) / month, e) for s, a, b, e in states if b > a]
    if after and after[2] > after[1]:
        s, a, b, e = after
        to_month.append((s, (a - day) / month, (b - day) / month, e))
    return to_month, exit_


def build(raw, cohort):
    """Episodes for every cohort row (patient-level: keep under artifacts/), and aggregate counts."""
    keys = {r["key"] for r in cohort}
    treatments = collections.defaultdict(list)
    for t in ex.read(raw, "data_timeline_treatment"):
        if t["PATIENT_ID"] in keys and ex.num(t["START_DATE"]) is not None:
            treatments[t["PATIENT_ID"]].append(t)
    for v in treatments.values():
        v.sort(key=lambda t: ex.num(t["START_DATE"]))
    progression = collections.defaultdict(list)
    contacts = collections.defaultdict(set)
    for name in CONTACT_FILES:
        for g in ex.read(raw, name):
            pid, d = g["PATIENT_ID"], ex.num(g["START_DATE"])
            if pid in keys and d is not None:
                contacts[pid].add(d)
                if name == "data_timeline_progression" and g["PROGRESSION"] == "Y":
                    progression[pid].append(d)
    for pid, tx in treatments.items():
        contacts[pid].update(ex.num(t["START_DATE"]) for t in tx)
    out = []
    for r in cohort:
        states, exit_ = episode(r, treatments[r["key"]], progression[r["key"]], contacts[r["key"]])
        out.append(dict(key=r["key"], states=states, exit=exit_))
    return out


def placebo_progression_share(raw, cohort, offset_days=45):
    """Share of patients still on the line at time zero + offset + 60 days who have an NLP progression
    report within [-60, +30] days of time zero + offset: how dense the reports are where nothing stopped."""
    keys = {r["key"] for r in cohort}
    treatments = collections.defaultdict(list)
    for t in ex.read(raw, "data_timeline_treatment"):
        if t["PATIENT_ID"] in keys and ex.num(t["START_DATE"]) is not None:
            treatments[t["PATIENT_ID"]].append(t)
    progression = collections.defaultdict(list)
    for g in ex.read(raw, "data_timeline_progression"):
        if g["PATIENT_ID"] in keys and g["PROGRESSION"] == "Y" and ex.num(g["START_DATE"]) is not None:
            progression[g["PATIENT_ID"]].append(ex.num(g["START_DATE"]))
    hit = total = 0
    for r in cohort:
        tx = sorted(treatments[r["key"]], key=lambda t: ex.num(t["START_DATE"]))
        s, e = ex.cdk_course(tx)
        day, _, agents, _ = ex.next_line(tx, s, e)
        ends = [ex._stop(t, ex.num(t["START_DATE"])) for t in tx if t["AGENT"] in agents
                and ex.num(t["START_DATE"]) >= day - 1]
        probe = day + offset_days
        if max(ends) > probe + 60:
            total += 1
            hit += any(probe - 60 <= d <= probe + 30 for d in progression[r["key"]])
    return hit, total


# Fitting ------------------------------------------------------------------------------

def _pieces(cuts):
    return list(cuts) + [math.inf]


def _split(a, b, cuts):
    """[(piece index, exposure)] of the interval [a, b) over `cuts` (last piece unbounded)."""
    bounds = _pieces(cuts)
    out = []
    for j in range(len(cuts)):
        lo, hi = bounds[j], bounds[j + 1]
        x = min(b, hi) - max(a, lo)
        if x > 0:
            out.append((j, x))
    return out


@dataclass(frozen=True)
class BehaviourModel:
    """Fitted transition hazards; `scale` multiplies every DEVIATIONS hazard (population persistence)."""
    cuts: tuple
    coefficients: dict = field(hash=False)  # transition -> (baselines..., covariate effects...)
    returns: dict = field(hash=False)  # state -> rate per month
    counts: dict = field(hash=False, default=None)
    arm_pieces: tuple = ()
    phi: float = 0.0  # log death hazard ratio after a progression end (fit_death)
    death_fit: dict = field(hash=False, default=None)  # the whole death regression, for the report

    def leave_on(self, r, a, scale=1.0):
        """Per piece of self.cuts, {transition: rate} out of `on`."""
        x = covariates(r, a)
        out = []
        for j in range(len(self.cuts)):
            rates = {}
            for name, beta in self.coefficients.items():
                split = name in self.arm_pieces
                bases = (len(beta) - len(x)) // (2 if split else 1)
                base = beta[min(j, bases - 1)]
                if split:
                    base += a * beta[bases + min(j, bases - 1)]
                rate = math.exp(base + sum(b * v for b, v in zip(beta[len(beta) - len(x):], x)))
                rates[name] = rate * (scale if name in ms.DEVIATIONS else 1.0)
            out.append(rates)
        return out

    def deviation_rate(self, r, a, piece, scale=1.0):
        return sum(v for k, v in self.leave_on(r, a, scale)[piece].items() if k in ms.DEVIATIONS)

    def to_json(self):
        return dict(cuts=list(self.cuts), coefficients={k: list(v) for k, v in self.coefficients.items()},
                    returns=self.returns, counts=self.counts, arm_pieces=list(self.arm_pieces), phi=self.phi,
                    death_fit=self.death_fit)

    @staticmethod
    def from_json(d):
        return BehaviourModel(tuple(d["cuts"]), {k: tuple(v) for k, v in d["coefficients"].items()},
                              dict(d["returns"]), d.get("counts"), tuple(d.get("arm_pieces", ())),
                              d.get("phi", 0.0), d.get("death_fit"))


def fit(cohort, episodes):
    """Fit every transition out of `on` and the three return rates. Returns a BehaviourModel."""
    by_key = {r["key"]: r for r in cohort}
    rows, exposure, events = {n: [] for n in TRANSITIONS}, {n: [] for n in TRANSITIONS}, {n: [] for n in TRANSITIONS}
    back = {s: [0, 0.0] for s in ms.RETURNS}
    counts = collections.Counter()
    for ep in episodes:
        r = by_key[ep["key"]]
        for state, a, b, exit_ in ep["states"]:
            if state == "on":
                last = None if exit_ is None else next(k for k, v in ms.FROM_ON.items() if v == exit_)
                if last:
                    counts[(last, r["a"])] += 1
                for name in TRANSITIONS:
                    cuts = CUTS if name in COMMON else CUTS[:1]
                    for j, x in _split(a, b, cuts):
                        base = [float(k == j) for k in range(len(cuts))]
                        if name in ARM_PIECES:
                            base += [float(k == j) * r["a"] for k in range(len(cuts))]
                        rows[name].append(base + covariates(r, r["a"]))
                        exposure[name].append(x)
                        events[name].append(int(name == last and b <= _pieces(cuts)[j + 1] and b > _pieces(cuts)[j]))
            elif state in back:
                back[state][0] += exit_ is not None
                back[state][1] += b - a
    coefficients = {}
    for name in TRANSITIONS:
        pieces = len(CUTS) if name in COMMON else 1
        penalty = PENALTY if name in COMMON else RARE_PENALTY
        flags = [False] * pieces + [PENALTY] * (pieces if name in ARM_PIECES else 0) + [penalty] * len(COVARIATE_NAMES)
        coefficients[name] = tuple(sv.fit_poisson(rows[name], exposure[name], events[name], flags, 0.0))
    returns = {s: (n / x if x > 0 else 0.0) for s, (n, x) in back.items()}
    counts.update({("return events", s): n for s, (n, _) in back.items()})
    death = fit_death(cohort, episodes)
    return BehaviourModel(CUTS, coefficients, returns,
                          {"{} {}".format(k[0], k[1]): v for k, v in sorted(counts.items(), key=str)}, ARM_PIECES,
                          death["done"], death)


DEATH_CUTS = (0.0, 3.0, 6.0, 12.0, 18.0)


def death_segments(r, ep):
    """(state, start, end) covering time zero to min(follow-up, 24 months), with whether death ends it."""
    segments = [(s, a, b) for s, a, b, _ in ep["states"]]
    end = min(r["time"], HORIZON)
    last = segments[-1][2] if segments else 0.0
    if last < end - 1e-9:
        tail = {"progression_end": "done", "switch": "switched"}.get(ep["exit"])
        if ep["exit"] == "stop_early" and ep["states"][-1][3] == "switched":
            tail = "switched"
        if tail:
            segments.append((tail, last, end))
    died = bool(r["event"]) and r["time"] <= HORIZON
    return segments, died


def fit_death(cohort, episodes):
    """Death on split time with indicators for `done` and the off-therapy states, adjusted for the arm and
    the behaviour covariates. Only `done` is used by the world. The off-therapy coefficient is reported
    and not used: patients stop because they are getting worse, so it is confounded, not theta."""
    by_key = {r["key"]: r for r in cohort}
    rows, exposure, events = [], [], []
    deaths = collections.Counter()
    for ep in episodes:
        r = by_key[ep["key"]]
        segments, died = death_segments(r, ep)
        for i, (state, a, b) in enumerate(segments):
            final = died and i == len(segments) - 1
            if final:
                deaths[state] += 1
            for j, x in _split(a, b, DEATH_CUTS):
                base = [float(k == j) for k in range(len(DEATH_CUTS))]
                bounds = _pieces(DEATH_CUTS)
                rows.append(base + covariates(r, r["a"]) + [float(state == "done"), float(state in ms.OFF_THERAPY)])
                exposure.append(x)
                events.append(int(final and bounds[j] < b <= bounds[j + 1]))
    flags = [False] * len(DEATH_CUTS) + [PENALTY] * len(COVARIATE_NAMES) + [False, False]
    beta = sv.fit_poisson(rows, exposure, events, flags, 0.0)
    return dict(done=beta[-2], off_therapy_descriptive=beta[-1], deaths_by_state=dict(deaths))


def save(model, path):
    with open(path, "w") as handle:
        json.dump(model.to_json(), handle, indent=1)


def load(path):
    with open(path) as handle:
        return BehaviourModel.from_json(json.load(handle))
