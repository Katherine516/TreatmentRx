"""Observable E5p schedule and diagnostic scores. No evaluator labels."""

from functools import lru_cache
import numpy as np
from e4.simulation import simulate as train
from e5.patient import Population
from e5.policy import Planner
from e5b.forecast import transitions, backward, continuation, scores
from e5b.queue import allocate
from e5k.experiment import COUNTS, SCENARIOS, fingerprint
from e5l.experiment import Substitution
from e5o.policy import features, schedule

QUOTAS = {
    "equal": COUNTS,
    "6to12": (1567, 1767, 1666),
    "6to18": (1567, 1667, 1766),
    "12to6": (1767, 1567, 1666),
    "18to6": (1767, 1667, 1566),
}
ARMS = ("DDD", "HHH", "CW", "DCW")
SHARED = (201212000, 211212000)


def seeds(source, i):
    return (*SHARED, 221212000 + 1000 * (i + (20 if source == "e5j" else 0)))


@lru_cache(maxsize=4)
def fit(seed):
    logs = train(Population(seed, 40000), "S3").view
    model = Planner(logs)
    return model, backward(
        transitions(logs, model.model), continuation(logs, 0.5), SCENARIOS["base"]
    )


class Protected:
    def __init__(self, code, params, ties, counts, nwin, cache, refits):
        if code not in ("CW", "DCW") or counts not in QUOTAS.values():
            raise ValueError("Unexpected schedule")
        self.code, self.params, self.ties, self.counts, self.nwin = (
            code,
            params,
            ties,
            counts,
            nwin,
        )
        self.cache, self.refits = cache, refits
        self.prior = np.zeros(ties.shape[1], bool)
        self.audit = []

    def scores(self, arm, view, t, wait, svc):
        if arm != "G" or len(self.audit) + 1 != t:
            raise ValueError("Visit")
        args = view, t, wait, svc
        tie = self.ties[t]
        count = self.counts[t - 1]
        if t == 1 and self.code == "DCW":
            e = (view.ages[t] > 0) & (view.reports[t] < 2)
            age = self.params[0].scores("D", *args)
            y, _ = allocate("D", e, tie, count, self.nwin, age)
            records = []
        else:
            data = features(self.params, self.prior, *args)
            if t == 1:
                key = (count, tuple(fingerprint(x) for x in (*data, tie)))
            if t == 1 and key in self.cache:
                y, records = self.cache[key]
            else:
                d, options, records = schedule(data, tie, t, count, self.nwin, ("CW",))
                y = options["CW"]
                # H sees this policy's prior requests and queue, then discards its decision.
                q = Substitution(
                    "HHH", {}, *self.params, self.ties, self.counts, self.nwin
                )
                q.prior[:] = self.prior
                q.audit.extend(["prefix"] * (t - 1))
                h = q.scores(arm, *args).astype(bool)
                if not np.array_equal(q.benchmark[-1], d):
                    raise ValueError("Different local D")
                estimators = {"local": data[-2][:, 0], "corrected": data[-1]}
                for name, seed in zip(("rep1", "rep2", "matched"), self.refits):
                    estimators[name] = scores(*fit(seed), *args)[0]
                for row, i in zip(records, np.split(np.arange(len(y)), self.nwin)):
                    for tag, score in estimators.items():
                        for policy, choice in (("cw", y), ("h", h)):
                            row[policy + "_" + tag] = float(
                                score[i[choice[i]]].sum() - score[i[d[i]]].sum()
                            )
                    if abs(row["cw_corrected"] - row["net"]) > 1e-9:
                        raise ValueError("Score")
                if t == 1:
                    self.cache[key] = (y, records)
        self.prior |= y
        self.audit.append(records)
        return y.astype(float)
