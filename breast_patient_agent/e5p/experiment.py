"""E5p paired schedules. Hidden recovery is used only after allocation."""

import numpy as np
from e5.patient import simulate
from e5k.experiment import redraw, SCENARIOS, fingerprint
from e5l.experiment import Substitution
from .policy import ARMS, QUOTAS, Protected


def outcomes(path, svc, slow, quota, nwin):
    f = path.states % 4
    advanced = path.states // 4 == 2
    if advanced[0].any() or (advanced[:-1] & ~advanced[1:]).any():
        raise ValueError("Disease history")
    below = f[1:] < f[0]
    requested = np.array([a["request"] for a in path.events[1:]])
    if path.events[0]["request"].any():
        raise ValueError("Unexpected initial request")
    measures = path.outcomes()
    measures.pop("controlled")
    measures.update(
        persistent=(below[1:] & below[:-1]).any(0),
        any_request=requested.any(0),
        request=requested.sum(0),
    )
    extra = sum(e["extra"].astype(int) for e in path.events)
    measures["net"] = (
        measures["value"]
        - (svc.fee + 0.0001 * svc.days) * requested.sum(0)
        - 0.001 * extra
    )
    measures["onset_6"] = advanced[1]
    prior = np.zeros(len(slow), bool)
    for t, (k, y) in enumerate(zip(quota, requested), 1):
        m = str(t * 6)
        windows = y.reshape(nwin, -1).sum(1)
        if (y & ~path.events[t]["eligible"]).any() or not np.array_equal(
            windows, k // nwin + (np.arange(nwin) < k % nwin)
        ):
            raise ValueError("Invalid window quota")
        measures["first_" + m] = y & ~prior
        measures["repeat_" + m] = y & prior
        measures["request_" + m] = y
        measures["wait_event_" + m] = path.events[t]["during_wait"]
        prior |= y
    measures["advanced_12"] = advanced[2]
    measures["advanced_18"] = advanced[3]
    measures["repeated"] = requested.sum(0) > 1
    output = {}
    for prefix, mask in (("", np.ones_like(slow)), ("slow_", slow), ("other_", ~slow)):
        output.update({prefix + k: float(v[mask].mean()) for k, v in measures.items()})
    return output


def evaluate(case, service, rep, vector, cache, refits, old):
    seed, pop, params, masks = case
    new = redraw(pop, seed, rep)
    svc = SCENARIOS[service]
    quota = QUOTAS[vector]
    nwin = 10 if service == "rolling" else 1
    stream = fingerprint(new.movement[1:])
    if old["stream"] != stream or old["rep"] != rep:
        raise ValueError("Wrong draw")
    result = {}
    logs = []
    for code in ARMS:
        if code in ("DDD", "HHH"):
            queue = Substitution(code, {}, *params, new.tie, quota, nwin)
        else:
            queue = Protected(code, params, new.tie, quota, nwin, cache, refits)
        path = simulate(new, queue, "G", svc, quota)
        if code == "DDD":
            ref = path
        if not np.array_equal(path.states[:2], ref.states[:2]):
            raise ValueError("Start")
        if code == "DCW" and (
            not np.array_equal(path.states[:3], ref.states[:3])
            or not np.array_equal(path.events[1]["request"], ref.events[1]["request"])
        ):
            raise ValueError("Oldest first prefix")
        values = outcomes(path, svc, masks["slow_recovery=1"], quota, nwin)
        if vector == "equal" and code != "DCW":
            for k, v in old["results"][code].items():
                if k in values and abs(values[k] - v) > 1e-12:
                    raise ValueError(("E5o drift", code, k))
        if code in ("CW", "DCW"):
            for t, rows in enumerate(queue.audit, 1):
                if t != 1 or rep == 0:
                    logs.extend(dict(**z, policy=code) for z in rows)
        result[code] = dict(values=values, first=fingerprint(path.events[1]["request"]))
    return dict(rep=rep, vector=vector, stream=stream, outcomes=result, windows=logs)
