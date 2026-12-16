"""Replay on common HHH queues and independently evolving policy histories."""

import numpy as np
from e5.patient import simulate
from e5k.experiment import COUNTS, SCENARIOS, TEST, redraw, fingerprint, endpoints
from e5l.experiment import Substitution, TERMINAL
from e5n.experiment import Hybrid
from .policy import ARMS, features, schedule


def pack(a):
    return np.packbits(a).tobytes().hex()


def unpack(s, n=TEST):
    return np.unpackbits(
        np.frombuffer(bytes.fromhex(s), dtype=np.uint8), count=n
    ).astype(bool)


class Common(Substitution):
    def __init__(self, params, ties, nwin, cache):
        super().__init__("HHH", {}, *params, ties, COUNTS, nwin)
        self.params = params
        self.shared = cache
        self.probes = []

    def scores(self, arm, view, t, wait, svc):
        args = features(self.params, self.prior, view, t, wait, svc)
        h = super().scores(arm, view, t, wait, svc)
        if t == 1 and self.shared:
            if self.shared["key"] != [fingerprint(a) for a in (*args, self.ties[t])]:
                raise ValueError("Month 6 inputs")
            d, choices, records = self.shared["data"]
        else:
            d, choices, records = schedule(
                args, self.ties[t], t, COUNTS[t - 1], self.windows, ARMS
            )
            if t == 1:
                self.shared.update(
                    key=[fingerprint(a) for a in (*args, self.ties[t])],
                    data=(d, choices, records),
                )
        if not np.array_equal(d, self.benchmark[-1]):
            raise ValueError("Oldest mismatch")
        self.probes.append((d, choices, records))
        return h


class Own:
    def __init__(self, a, params, ties, nwin, start):
        self.a, self.params, self.ties, self.windows, self.start = (
            a,
            params,
            ties,
            nwin,
            start,
        )
        self.prior = np.zeros(ties.shape[1], bool)
        self.records = []

    def scores(self, arm, view, t, wait, svc):
        if t == 1:
            y = self.start
        else:
            args = features(self.params, self.prior, view, t, wait, svc)
            _, choices, records = schedule(
                args, self.ties[t], t, COUNTS[t - 1], self.windows, (self.a,)
            )
            y = choices[self.a]
            self.records.extend(records)
        self.prior |= y
        return y.astype(float)


def replay(case, service, r, cache, old, archive):
    seed, pop, params, masks = case
    new = redraw(pop, seed, r)
    svc = SCENARIOS[service]
    nwin = 10 if service == "rolling" else 1
    stream = fingerprint(new.movement[1:])
    if stream != old["stream"] or stream != archive["stream"]:
        raise ValueError("Draw mismatch")

    def run(q):
        return simulate(new, q, "G", svc, COUNTS)

    ref = run(Substitution("DDD", {}, *params, new.tie, COUNTS, nwin))
    common = Common(params, new.tie, nwin, cache)
    h = run(common)

    def summary(path):
        a = endpoints(path, ref, new, svc, masks)
        return {
            **{k: a[k] for k in TERMINAL},
            **{
                g + "_" + k: a["groups"]["slow_recovery=" + v][k]
                for g, v in (("slow", "1"), ("other", "0"))
                for k in ("advanced", "persistent", "any_request", "request", "value")
            },
        }

    results = dict(DDD=summary(ref), HHH=summary(h))
    for key in ("DDD", "HHH"):
        if any(
            results[key][k] != v for k, v in archive["arms"][key]["summary"].items()
        ):
            raise ValueError("Reference drift")
    legacy = {(z["month"], z["window"]): z for z in old["records"] if z["rule"] == "NB"}
    local = []
    comparisons = []
    prefix = []
    for t, (d, choices, records) in enumerate(common.probes, 1):
        if t > 1 or not r:
            for row in records:
                saved = legacy[t * 6, row["window"]]
                if row["arm"] == "OR" and any(
                    abs(row[k] - saved[k]) > 1e-9
                    for k in ("net", "reduction", "moved", "upper")
                ):
                    raise ValueError("Restricted search drift")
                local.append(dict(**row, h=saved["h"]))

        def one(y):
            branch = run(Hybrid([*prefix, y], new, params[0], nwin))
            if not np.array_equal(
                h.states[: t + 1], branch.states[: t + 1]
            ) or not np.array_equal(branch.events[t]["request"], y):
                raise ValueError("Common prefix")
            return summary(branch)

        control = one(d)
        for a, y in choices.items():
            trial = one(y)
            net = trial["net"] - control["net"]
            if a == "OR":
                original = next(
                    z
                    for z in old["forecasts"]
                    if z["rule"] == "NB" and z["month"] == 6 * t
                )
                if abs(net - original["net"]) > 1e-12:
                    raise ValueError("Local benefit drift")
            comparisons.append(
                dict(
                    arm=a,
                    month=6 * t,
                    predicted=sum(z["net"] for z in records if z["arm"] == a) / TEST,
                    realized=net,
                    overlap=int((y & choices["OR"]).sum()),
                    different=int((y & ~choices[a[0] + "R"]).sum()),
                )
            )
        prefix.append(h.events[t]["request"])
    own = []
    for a in ARMS:
        q = Own(a, params, new.tie, nwin, common.probes[0][1][a])
        path = run(q)
        if not np.array_equal(path.states[:2], ref.states[:2]) or not np.array_equal(
            path.events[1]["request"], q.start
        ):
            raise ValueError("Month 6 mismatch")
        results[a] = summary(path)
        own.extend(q.records)
    delta = next(z for z in old["full"] if z["rule"] == "NB")
    if any(
        abs(results["OR"][k] - results["DDD"][k] - delta[k]) > 1e-12 for k in TERMINAL
    ):
        raise ValueError("OR drift")
    return dict(
        rep=r,
        stream=stream,
        local=local,
        own=own,
        comparisons=comparisons,
        results=results,
        final={a: pack(x) for a, x in common.probes[-1][1].items()},
    )
