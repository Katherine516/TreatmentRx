import unittest
import numpy as np
from e5.patient import Population, simulate
from e5k.experiment import SCENARIOS
from e5p.policy import Protected, seeds, QUOTAS, ARMS
from e5p.experiment import outcomes
from e5p_analysis.audit import check_outcomes, check_windows
from e5p_analysis.report import (
    contrasts,
    paired,
    metric,
    activity,
    POLICIES,
)


class Capacity(unittest.TestCase):
    def test_conserved(self):
        for q in QUOTAS.values():
            self.assertEqual(sum(q), 5000)
            for k, b in zip(q, QUOTAS["equal"]):
                self.assertEqual(k % 10, b % 10)
                self.assertIn((k - b) // 10, (-10, 0, 10))
        for j in (1, 2):
            a, b = list(QUOTAS.values())[j], list(QUOTAS.values())[j + 2]
            np.testing.assert_array_equal(np.add(a, b), 2 * np.array(QUOTAS["equal"]))

    def test_refits(self):
        z = [seeds(s, i) for s in ("e5i", "e5j") for i in range(20)]
        self.assertEqual(len(set(x[-1] for x in z)), 40)
        self.assertEqual(len(set(x[:2] for x in z)), 1)
        self.assertEqual(len(set(i for row in z for i in row)), 42)

    def test_d_first_uses_only_oldest(self):
        from types import SimpleNamespace

        p = SimpleNamespace(scores=lambda *a: np.arange(10000))
        tie = np.zeros((4, 10000))
        v = SimpleNamespace(
            ages=[None, np.ones(10000)], reports=[None, np.zeros(10000)]
        )
        for counts in QUOTAS.values():
            q = Protected("DCW", (p,), tie, counts, 10, {}, ())
            y = q.scores("G", v, 1, None, None)
            self.assertEqual(sum(y), counts[0])
            self.assertTrue(np.all(np.diff(y.reshape(10, 1000), axis=1) >= 0))
            self.assertTrue(np.array_equal(q.prior, y))
            self.assertEqual(q.audit, [[]])

    def test_timing_identity(self):
        d = {
            v: {a: j + i * (1 + j) for j, a in enumerate(ARMS)}
            for i, v in enumerate(QUOTAS)
        }
        z = {(v, a, k): x for v, a, k, x in contrasts(d)}
        for i, v in enumerate(QUOTAS):
            self.assertEqual(z[v, "DCW", "priority"], 1 + i)
            if i:
                self.assertEqual(z[v, "DCW", "interaction"], i)
                for a in POLICIES:
                    self.assertEqual(
                        z[v, a, "incremental"],
                        z[v, a, "capacity"] - z[v, "DDD", "capacity"],
                    )
                    self.assertEqual(
                        z[v, a, "matched_DDD"],
                        z[v, a, "equal_DDD"] - z[v, "DDD", "capacity"],
                    )

    def test_units(self):
        x = np.arange(24).reshape(4, 3, 2)
        z = paired(x)
        self.assertEqual(z[0]["n"], 4)
        self.assertEqual(z[0]["estimate"], 11)
        with self.assertRaises(ValueError):
            paired(x[:, :2])
        self.assertAlmostEqual(
            metric({"slow_advanced": 0.1, "other_advanced": 0.12}, "advanced", "gap"),
            -0.02,
        )

    def test_activity_denominator(self):
        r = dict(
            source="e5i",
            block=2,
            service="base",
            vector="equal",
            policy="CW",
            month=6,
            moved=10,
            quota=100,
            net=2,
        )
        for score in ("local", "corrected", "rep1", "rep2", "matched"):
            r["cw_" + score] = 2
            r["h_" + score] = 10
        r["h_corrected"] = 0
        rows = activity(
            [dict(r, source=s, block=i) for s in ("e5i", "e5j") for i in range(20)]
        )
        for row in rows:
            self.assertEqual(row["passes"], row["score"] != "corrected")

    def test_eligibility_and_aggregation(self):
        class Fake:
            def scores(self, arm, view, t, wait, svc):
                from e5b.queue import allocate

                e = (view.ages[t] > 0) & (view.reports[t] < 2)
                y, _ = allocate("D", e, pop.tie[t], q[t - 1], 10, view.ages[t])
                return y.astype(float)

        pop = Population(291212000, 10000)
        q = QUOTAS["6to12"]
        svc = SCENARIOS["rolling"]
        path = simulate(pop, Fake(), "G", svc, q)
        data = outcomes(path, svc, np.arange(10000) < 6000, q, 10)
        check_outcomes(data, 6000, q)
        data["slow_request"] += 0.01
        with self.assertRaises(ValueError):
            check_outcomes(data, 6000, q)
        with self.assertRaises(ValueError):
            outcomes(path, svc, np.arange(10000) < 6000, QUOTAS["equal"], 10)

    def test_window_coverage(self):
        with self.assertRaises(ValueError):
            check_windows(dict(rep=0, windows=[]), 1, QUOTAS["equal"])
