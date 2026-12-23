from __future__ import annotations

from dataclasses import replace
import math
import random
import tempfile
import unittest

from real_data import agent as ag
from real_data import extract
from real_data import study
from real_data import survival as sv
from real_data import world as wd
from treatmentrx.decision import DecisionLayer


def toy_rows(n, seed, effect=lambda r: 0.0):
    """Synthetic records with the extract's fields; no real data."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        r = dict(key="toy{:04d}".format(i), ecog=rng.choice(["0", "1", "2+", "missing"]),
                 visceral=int(rng.random() < .5), liver=int(rng.random() < .3), cns=int(rng.random() < .1),
                 log_ca153=None if rng.random() < .2 else math.log(rng.uniform(10, 200)),
                 cdk_months=rng.uniform(1, 30), progression=int(rng.random() < .8), de_novo=int(rng.random() < .3),
                 prior_chemo=int(rng.random() < .4), prior_endocrine=int(rng.random() < .5),
                 outside=rng.choice(["yes", "no", "unknown"]), age=rng.uniform(35, 80))
        r["a"] = int(rng.random() < (.7 if r["visceral"] else .3))
        r["time"] = rng.expovariate(1 / 20.0)
        r["event"] = 1
        rows.append(r)
    y = [min(1.0, max(0.0, .6 + .1 * (r["ecog"] == "0") + r["a"] * effect(r) + rng.gauss(0, .2))) for r in rows]
    return rows, y


class Survival(unittest.TestCase):
    def test_kaplan_meier_hand_case(self):
        # times 1,2,2,3+,4 ; deaths at 1, two at 2, censored at 3, death at 4
        steps = sv.kaplan_meier([1, 2, 2, 3, 4], [1, 1, 1, 0, 1])
        self.assertAlmostEqual(steps[0][1], 4 / 5)
        self.assertAlmostEqual(steps[1][1], 4 / 5 * 2 / 4)
        self.assertAlmostEqual(steps[2][1], 0.0)
        self.assertAlmostEqual(sv.rmst(steps, 4), 1 + 0.8 + 0.4 + 0.4)

    def test_pseudo_values_are_exact_without_censoring(self):
        times = [3.0, 7.5, 12.0, 30.0, 1.2]
        pseudo = sv.pseudo_rmst(times, [1] * 5, 24.0)
        for t, p in zip(times, pseudo):
            self.assertAlmostEqual(p, min(t, 24.0), places=9)

    def test_piecewise_rmst_integrates_its_survival_curve(self):
        hazards, cuts = [.1, .05, .2], (0.0, 3.0, 6.0, 12.0)
        grid = 20000
        numeric = sum(sv.piecewise_survival(hazards, cuts, (i + .5) * 10 / grid) for i in range(grid)) * 10 / grid
        self.assertAlmostEqual(sv.piecewise_rmst(hazards, cuts, 10.0), numeric, places=6)

    def test_piecewise_draw_inverts_survival(self):
        hazards, cuts = [.1, .05, .2], (0.0, 3.0, 6.0, 12.0)
        for u in (.9, .5, .2, .01):
            self.assertAlmostEqual(sv.piecewise_survival(hazards, cuts, sv.piecewise_draw(hazards, cuts, u)), u, places=9)

    def test_reverse_km_removes_deaths_before_censoring_at_ties(self):
        # times 1 (death), 1 (censored), 2 (censored), 3 (death): at t=1 one censoring among the 3 left
        # after the death leaves, so G(1) = 2/3, then at t=2 one of 2, so G(2) = 1/3.
        steps = sv.reverse_km([1, 1, 2, 3], [1, 0, 0, 1])
        self.assertAlmostEqual(steps[0][1], 2 / 3)
        self.assertAlmostEqual(steps[1][1], 1 / 3)

    def test_per_column_penalty(self):
        rows = [[1.0, 1.0], [1.0, 0.0]] * 3
        heavy = sv.fit_poisson(rows, [1.0] * 6, [1, 0] * 3, [False, 1e8], 0.0)
        self.assertAlmostEqual(heavy[1], 0.0, places=5)

    def test_poisson_recovers_a_constant_hazard(self):
        rows = [[1.0]] * 4
        beta = sv.fit_poisson(rows, [10.0, 5.0, 3.0, 2.0], [1, 2, 0, 1], [False], 0.0)
        self.assertAlmostEqual(math.exp(beta[0]), 4 / 20.0, places=8)


class Extract(unittest.TestCase):
    def tx(self, agent, subtype, start, stop):
        return dict(AGENT=agent, SUBTYPE=subtype, START_DATE=str(start), STOP_DATE=str(stop))

    def test_course_joins_close_records_and_next_line_skips_ovarian_suppression(self):
        tx = [self.tx("LETROZOLE", "Hormone", 0, 400), self.tx("PALBOCICLIB", "Targeted", 0, 100),
              self.tx("PALBOCICLIB", "Targeted", 150, 300), self.tx("GOSERELIN", "Hormone", 310, 600),
              self.tx("CAPECITABINE", "Chemo", 320, 500), self.tx("FULVESTRANT", "Hormone", 340, 500)]
        self.assertEqual(extract.cdk_course(tx), (0.0, 300.0))
        day, kind, agents, late = extract.next_line(tx, 0.0, 300.0)
        self.assertEqual((day, kind, late), (320.0, "chemotherapy", 0))
        self.assertEqual(agents, ["CAPECITABINE", "FULVESTRANT"])

    def test_late_classification_and_a_stop_on_day_zero(self):
        tx = [self.tx("PALBOCICLIB", "Targeted", -200, 0), self.tx("FULVESTRANT", "Hormone", 40, 300),
              self.tx("PACLITAXEL", "Chemo", 55, 200)]
        self.assertEqual(extract.cdk_course(tx), (-200.0, 0.0))
        self.assertEqual(extract.next_line(tx, -200.0, 0.0)[1:], ("chemotherapy", ["FULVESTRANT", "PACLITAXEL"], 1))

    def test_endocrine_line(self):
        tx = [self.tx("PALBOCICLIB", "Targeted", -50, 200), self.tx("EVEROLIMUS", "Targeted", 210, 400),
              self.tx("EXEMESTANE", "Hormone", 212, 400)]
        self.assertEqual(extract.next_line(tx, *extract.cdk_course(tx))[1], "endocrine-based")

    def test_refuses_to_write_outside_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                extract.main(["--raw", tmp, "--out", tmp])


class Agent(unittest.TestCase):
    def test_layer_three_is_treatmentrx(self):
        rows, y = toy_rows(300, 1)
        agent = ag.RealDataAgent(ag.fit_agent(rows, y), rows=rows)
        self.assertIsInstance(agent.decision_layer, DecisionLayer)
        self.assertIn(agent.decide(rows[0])["status"], {"recommend", "review", "equipoise", "blocked"})

    def test_a_failed_cohort_check_blocks_everyone(self):
        rows, y = toy_rows(300, 4, effect=lambda r: .3)
        fit = ag.fit_agent(rows, y)
        failed = replace(fit, diagnostics=dict(fit.diagnostics, passed=False))
        self.assertEqual({ag.RealDataAgent(failed, rows=rows).decide(r)["status"] for r in rows}, {"blocked"})

    def test_the_allowance_moves_the_interval_and_is_off_without_the_gate(self):
        rows, y = toy_rows(300, 5, effect=lambda r: .3)
        fit = ag.fit_agent(rows, y)
        on = ag.RealDataAgent(fit, rows=rows, gamma=2.0)
        off = ag.RealDataAgent(fit, causal_gate=False)
        d_on, d_off = on.decide(rows[0]), off.decide(rows[0])
        self.assertGreater(on.bias, 0.0)
        self.assertAlmostEqual(d_on["robust_lower"], d_on["lower"] - on.bias)
        self.assertEqual(d_off["bias_allowance"], 0.0)
        self.assertAlmostEqual(on.bias, 2.0 * fit.allowance(fit.combination, rows))

    def test_rule_keeps_uniform_unless_argmax_wins_by_a_paired_se(self):
        grid = ag.weight_grid()
        rng = random.Random(1)
        base = [rng.gauss(0, 1) for _ in range(400)]
        close = {w: list(base) for w in grid}
        # grid[0] leads by a mean of .001, with a paired SE near .05: not a clear win.
        close[grid[0]] = [b + .001 + (1.0 if i % 2 else -1.0) for i, b in enumerate(base)]
        self.assertEqual(ag.select(close)["rule"], ag.UNIFORM)
        far = dict(close)
        far[grid[0]] = [b + 1.0 for b in base]
        self.assertEqual(ag.select(far)["rule"], grid[0])
        self.assertEqual(ag.select(far)["argmax"], grid[0])

    def test_recovers_the_sign_of_a_large_effect(self):
        rows, y = toy_rows(800, 2, effect=lambda r: .25 if r["visceral"] else -.25)
        fit = ag.fit_agent(rows, y)
        right = sum(ag.greedy(fit.combination, r) == r["visceral"] for r in rows) / len(rows)
        self.assertGreater(right, .9)

    def test_weight_grid_has_the_single_learners_as_vertices(self):
        grid = ag.weight_grid()
        self.assertEqual(len(grid), 35)
        for n in ag.LEARNERS:
            self.assertIn(tuple((m, float(m == n)) for m in ag.LEARNERS), grid)


class World(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = toy_rows(400, 3)
        cls.rows = rows
        cls.world, _ = wd.fit_world(rows, interaction=8.0)

    def test_exact_value_matches_simulated_rmst(self):
        exact = self.world.value(lambda r: 0)
        sim = self.world.draw(20000, seed=5, policy=lambda r: 0)
        # Censoring is independent of the covariates within an arm, so the KM RMST estimates the exact value.
        km = sv.kaplan_meier([r["time"] for r in sim], [r["event"] for r in sim])
        self.assertAlmostEqual(sv.rmst(km, ag.TAU) / ag.TAU, exact, delta=.01)

    def test_gamma_zero_is_the_unconfounded_world(self):
        u0 = wd.confounded(self.world, 0.0)
        for r in self.rows[:20]:
            for a in (0, 1):
                self.assertAlmostEqual(u0.truth(r, a), self.world.truth(r, a), places=9)
            self.assertAlmostEqual(u0.usual_care(r), self.world.usual_care(r), places=9)

    def test_hidden_confounder_preserves_what_the_data_show(self):
        u = wd.confounded(self.world, 1.5)
        g = u.gamma
        for r in self.rows[:20]:
            s, _ = u._solve(r)
            e = self.world.ps(r)
            self.assertAlmostEqual(0.5 * wd._logistic(s) + 0.5 * wd._logistic(s + g), e, places=9)
            p1 = {1: 0.5 * wd._logistic(s + g) / e, 0: 0.5 * (1 - wd._logistic(s + g)) / (1 - e)}
            for a in (0, 1):
                seen = sum((p1[a] if v else 1 - p1[a]) * sv.piecewise_rmst(u.u_hazards(r, a, v), u.cuts, ag.TAU)
                           for v in (0, 1)) / ag.TAU
                self.assertAlmostEqual(seen, self.world.observed_rmst(r, a), places=7)
        # ...while the truth under an intervention is no longer what the data show.
        self.assertGreater(max(abs(u.truth(r, 1) - self.world.truth(r, 1)) for r in self.rows[:20]), 1e-3)


class Reporting(unittest.TestCase):
    def test_collapse_leaves_no_small_cell(self):
        for counts in ({"a": 50, "b": 3, "c": 2}, {"a": 50, "b": 12, "c": 4}, {"a": 5, "b": 4}):
            merged = study.collapse(counts)
            self.assertEqual(sum(merged.values()), sum(counts.values()))
            self.assertTrue(all(v >= study.SMALL_CELL for v in merged.values()) or len(merged) == 1)

    def test_a_lone_small_status_cell_takes_a_second_one_with_it(self):
        row = study.suppressed_row({"recommend": 4, "equipoise": 300, "review": 20})
        self.assertEqual(row["recommend"], "suppressed")
        self.assertEqual(row["review"], "suppressed")
        self.assertEqual(row["equipoise"], 300)


if __name__ == "__main__":
    unittest.main()
