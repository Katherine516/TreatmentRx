"""Paired factorial comparisons under policy-specific reach and common histories."""
import json
import numpy as np
from scipy.optimize import brentq

from .policies import Policy, ACCEPTANCE
from .snapshots import Snapshot, digest, grid_id, inputs, sha
from .tree import check


def read_fit(folder, label):
    path = folder / "fits" / (label + ".json")
    data = json.loads(path.read_text())
    if data["identity"] != digest(inputs()) or data["label"] != label or data["grid"] != grid_id():
        raise ValueError("Training configuration, observation grid or fit changed")
    data["sha256"] = sha(path)
    rows = [Snapshot(**row) for row in data.pop("rows")]
    return data, rows


def contrasts(v):
    out = dict(selection=v["LG"]-v["SG"], timing=v["LG"]-v["LR"],
               random_selection=v["LR"]-v["SR"], simple_timing=v["SG"]-v["SR"],
               unrestricted=v["LA"]-v["SA"], withheld_L=v["LA"]-v["LG"],
               withheld_S=v["SA"]-v["SG"], vs_usual=v["LG"]-v["U"],
               vs_full=v["LG"]-v["S-full"], restriction=v["S-full"]-v["SA"])
    out["interaction"] = out["selection"]-out["random_selection"]
    return out


class Experiment:
    def __init__(self, tree, rows, acceptance=ACCEPTANCE):
        self.t = tree
        self.acceptance = acceptance
        self.eligible = np.array([r.eligible for r in rows])
        self.gate = np.array([r.gate for r in rows])
        self.leaders = {k: np.array([getattr(r, field) == "intensified" for r in rows], dtype=float)
                        for k, field in (("S", "simple"), ("L", "learned"))}
        self.diff = self.leaders["S"] != self.leaders["L"]
        self.stats, self.classes, self.policies = {}, {}, {}
        if len(rows) != len(tree.u) or any(not r.two for r in rows):
            raise ValueError("Expected complete two-option grid")

    def add(self, name, selector, offers):
        leader = self.leaders[selector]
        stats, values = self.t.measure(leader, np.asarray(offers, dtype=float), self.eligible,
                                       self.diff, self.acceptance)
        if name in ("S-full", "D-forced", "D-random"):
            stats["stage_rate"] = [n/d if d else 0. for n,d in
                                   zip(stats["stage_offers"], stats["two_option"])]
        self.stats[name] = stats
        self.classes[name] = values
        return stats

    def core(self):
        t = self.t
        self.add("U", "S", np.zeros_like(t.u))
        self.add("S-full", "S", np.ones_like(t.u))
        for s in ("L", "S"):
            self.add(s+"A", s, self.eligible)
            self.add(s+"G", s, self.gate)
        rates = tuple(self.stats["LG"]["stage_rate"])
        for s in ("L", "S"):
            self.add(s+"R", s, self.eligible*np.array(rates)[t.stage])
        self.policies = {a: Policy(a, rates) for a in self.stats}
        if round(t.value(self.leaders["S"]), 4) != .6366:
            raise ArithmeticError("Simple rule changed")
        for name, stat in self.stats.items():
            if stat["value"] > t.base.best + 1e-10:
                raise ArithmeticError("Exceeds optimal policy")
            if name in ("LR", "SR"):
                check(stat["stage_offers"], np.array(rates)*stat["eligible"], "Rate mismatch")
        v = {k: s["value"] for k,s in self.stats.items()}
        c = contrasts(v)
        for x, y in (("selection","simple_timing"), ("timing","random_selection")):
            check(c[x]+c[y], v["LG"]-v["SR"], "Path decomposition")
        return c

    def workload(self, selector, target):
        """Continuous match to gated offers per starting patient under its own reach."""
        t = self.t
        def residual(q):
            offers = self.eligible*q
            p = t.u+self.acceptance*offers*(self.leaders[selector]-t.u)
            return float((t.mass*t.reach(p)) @ offers[t.keys])-target
        previous = residual(0.)
        if abs(previous) < 1e-12:
            return 0.
        for i in range(1, 33):
            value = residual(i/32)
            if abs(value) < 1e-12:
                return i/32
            if value*previous < 0:
                return brentq(residual, (i-1)/32, i/32)
            previous = value
        return None

    def controls(self):
        t = self.t
        lg = self.stats["LG"]
        rate = lg["offers"]/sum(lg["two_option"])
        self.add("D-forced", "L", np.ones_like(t.u))
        self.add("D-random", "L", np.full_like(t.u, rate))
        self.add("SR-own", "S", self.eligible*np.array(self.stats["SG"]["stage_rate"])[t.stage])
        matches = {}
        for s in ("L", "S"):
            self.add(s+"-quarter", s, .25*self.eligible)
            target = self.stats[s+"G"]["offers"]
            q = self.workload(s, target)
            matches[s] = dict(rate=q, error=None)
            if q is not None:
                m = self.add(s+"-matched", s, q*self.eligible)
                matches[s]["error"] = m["offers"]-target
                if abs(matches[s]["error"]) > 1e-6:
                    raise ArithmeticError("Workload matching")
        return matches

    def verify(self, rows):
        """Recompute every primary policy via the scalar patient adapter and Study D evaluator."""
        t = self.t
        for name, pol in self.policies.items():
            offers = [pol.offer(r, v) for r, v in zip(rows, t.stage)]
            p = np.array([u + self.acceptance*q*((a == "intensified")-u)
                          for (a,q), u in zip(offers, t.u)])
            if name == "LG" and any((a if q else None) != (r.learned if r.status == "recommend" else None)
                                    for (a,q), r in zip(offers, rows)):
                raise ArithmeticError("Native action discrepancy")
            check(self.classes[name], [x[1] for x in t.base.values(p).values()], name+" class check")
        for name, rate in (("D-forced", 1.), ("D-random", self.stats["LG"]["offers"] /
                                                         sum(self.stats["LG"]["two_option"]))):
            p = self.acceptance*rate*self.leaders["L"]+(1-self.acceptance*rate)*t.u
            check(self.classes[name], [x[1] for x in t.base.values(p).values()], name+" regression")

    def results(self):
        t = self.t
        groups = {}
        for i, ((persona, traits, _), _) in enumerate(t.base.classes):
            info = dict(persona, susceptibility=traits.susceptibility, recovery=traits.recovery)
            for key in ("fitness", "age_band", "comorbidity", "susceptibility", "recovery"):
                groups.setdefault(key+"="+info[key], []).append(i)
        for name, stats in self.stats.items():
            for ref in ("U", "S-full"):
                delta = self.classes[name]-self.classes[ref]
                worst = int(delta.argmin())
                stats["vs_"+ref] = dict(gain=float(t.weights @ delta),
                    loss=float(t.weights @ (delta <= -.01)), worst=float(delta[worst]),
                    worst_weight=float(t.weights[worst]), worst_index=worst,
                    below=bool(t.weights @ delta < -1e-9))
            stats["gap"] = t.base.best-stats["value"]
            stats["groups"] = {}
            for group, idx in groups.items():
                w = t.weights[idx]
                effects = self.classes[name][idx]-self.classes["U"][idx]
                stats["groups"][group] = dict(weight=float(w.sum()), gain=float(w @ effects/w.sum()),
                                               loss=float(w @ (effects <= -.01)/w.sum()))
        return self.stats
