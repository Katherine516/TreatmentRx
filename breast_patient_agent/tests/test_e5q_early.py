"""Independent early diagnostics with deterministic test data."""

import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from e5.patient import Population
from e5k.experiment import SCENARIOS
from e5q.analysis import strata
from e5q_early import report
from e5q_early.run import SEEDS, First, EndVisit, first
from e5q_early.recovery import group_rows


class Early(unittest.TestCase):
    def test_no_future_decisions(self):
        pop = Population(421, 200)
        no = np.zeros(200, bool)
        trace = first(pop, no, SCENARIOS["base"], 0)
        req = trace.events[1]["eligible"]
        self.assertTrue(req.any())
        other = first(pop, req, SCENARIOS["base"], int(req.sum()))
        np.testing.assert_array_equal(other.states[:2], trace.states[:2])
        with self.assertRaises(ValueError):
            first(pop, req, SCENARIOS["base"], int(req.sum() - 1))
        with self.assertRaises(EndVisit):
            First().scores("G", None, 1, None, None)
        with self.assertRaises(ValueError):
            First().scores("G", None, 2, None, None)

    def test_group_displacement(self):
        pop = Population(304, 1000)
        orig = first(pop, np.zeros(1000, bool), SCENARIOS["base"], 0)
        req = orig.events[1]["eligible"]
        alt = first(pop, req, SCENARIOS["base"], int(req.sum()))

        def record(p):
            x = {k: np.array([e[k] for e in p.events[1:]]) for k in p.events[1]}
            x["states"] = p.states
            x["final"] = x["offer"].astype(int)
            adv = p.states[1:] // 4 == 2
            x["onset"] = np.where(adv.any(0), adv.argmax(0), 4)
            return x

        slow = strata(pop.trait)["slow"]
        a, b = record(orig), record(alt)
        out = list(group_rows(a, b, slow))
        self.assertEqual(len(out), 12)
        self.assertEqual(sum(r["first_starters"] for r in out), req.sum())
        for g, mask in (("slow", slow), ("fast", ~slow)):
            d = [r for r in out if r["group"] == g]
            self.assertEqual(
                sum(r["visit_complete"] for r in d),
                int((mask & b["complete"][0]).sum()),
            )
            self.assertEqual(
                sum(r["first_delta_12"] for r in d),
                int((b["onset"][mask] <= 1).sum()) - int((a["onset"][mask] <= 1).sum()),
            )
        with self.assertRaises(ValueError):
            list(group_rows(a, b, np.zeros_like(slow)))

    def test_paired_group_weights(self):
        records = []
        for src in ("e5i", "e5j"):
            for i in range(20):
                for v in ("equal", "12to6"):
                    for seed in (0, *SEEDS):
                        for r in range(3):
                            for g, n in (("slow", 6000), ("fast", 4000)):
                                x = dict.fromkeys(report.METRICS, 0)
                                x["advanced"] = r * (
                                    g == "slow" and seed != 0 and v == "12to6"
                                )
                                records.append(
                                    dict(
                                        group=g,
                                        n=n,
                                        service="rolling",
                                        source=src,
                                        block=i,
                                        rep=r,
                                        vector=v,
                                        seed=seed,
                                        **x,
                                    )
                                )
        df = pd.DataFrame(records)
        a = report.effects(df)
        x = a[
            (a.subset == "remaining")
            & (a.metric == "advanced")
            & (a.seed == SEEDS[0])
            & (a.contrast == "capacity")
        ].set_index("group")
        self.assertAlmostEqual(x.loc["all", "estimate"], 1 / 10000)
        self.assertAlmostEqual(x.loc["gap", "estimate"], 1 / 6000)
        with self.assertRaises(ValueError):
            report.effects(df.iloc[1:])

    def test_same_score_activity(self):
        rows = []
        for i in (0, 1):
            r = dict(
                block=0,
                source=str(i),
                service="base",
                vector="equal",
                seed=SEEDS[0],
                moved=20,
                quota=1667,
                retained=1667,
                shared=20,
                loose=0,
                upper=1,
            )
            for j, s in enumerate(SEEDS):
                r[f"h_{s}"] = 0 if j == 2 else 1
                r[f"gains_{s}"] = 0.1 if j != 1 else 0.01
            rows.append(r)
        with patch.object(report, "SUBSETS", {"test": [0]}):
            x = report.activity(pd.DataFrame(rows))
        self.assertEqual(list(x.passes), [True, False, False])
        self.assertTrue(np.isnan(x.share.iloc[2]))


if __name__ == "__main__":
    unittest.main()
