from __future__ import annotations

from dataclasses import replace
import math
import random
import tempfile
import unittest

from real_data import agent as ag
from real_data import extract
from real_data import sensitivity as sn
from real_data import study
from real_data import survival as sv
from real_data import world as wd
from real_data import world_v3 as v3
from real_data import tempo_agent as ta
from real_data import gap
from real_data import world_v3c as v3c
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


class Sensitivity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = toy_rows(300, 4)
        cls.rows = rows
        cls.world, _ = wd.fit_world(rows, interaction=8.0)

    def test_equal_gammas_reproduce_the_one_parameter_world(self):
        u = wd.confounded(self.world, 1.25)
        v = sn.two_parameter(self.world, 1.25, 1.25)
        for r in self.rows[:15]:
            for a in (0, 1):
                self.assertAlmostEqual(v.truth(r, a), u.truth(r, a), places=10)

    def test_a_confounder_that_misses_treatment_or_death_changes_nothing(self):
        for ga, gy in ((0.0, 2.0), (2.0, 0.0)):
            v = sn.two_parameter(self.world, ga, gy)
            for r in self.rows[:15]:
                for a in (0, 1):
                    self.assertAlmostEqual(v.truth(r, a), self.world.truth(r, a), places=7)

    def test_separate_gammas_preserve_what_the_data_show(self):
        ga, gy = 0.5, 2.0
        v = sn.two_parameter(self.world, ga, gy)
        for r in self.rows[:15]:
            s, _ = v._solve(r)
            e = self.world.ps(r)
            self.assertAlmostEqual(0.5 * wd._logistic(s) + 0.5 * wd._logistic(s + ga), e, places=9)
            p1 = {1: 0.5 * wd._logistic(s + ga) / e, 0: 0.5 * (1 - wd._logistic(s + ga)) / (1 - e)}
            for a in (0, 1):
                seen = sum((p1[a] if u else 1 - p1[a]) * sv.piecewise_rmst(v.u_hazards(r, a, u), v.cuts, ag.TAU)
                           for u in (0, 1)) / ag.TAU
                self.assertAlmostEqual(seen, self.world.observed_rmst(r, a), places=7)

    def test_crossing_interpolates_and_reports_none(self):
        grid = (0.0, 1.0, 2.0)
        self.assertAlmostEqual(sn.crossing([-0.04, -0.01, 0.02], grid, 0.0), 1 + 1 / 3, places=3)
        self.assertAlmostEqual(sn.crossing([-0.04, -0.01, 0.02], grid, -0.02), 2 / 3, places=3)
        self.assertIsNone(sn.crossing([-0.04, -0.03, -0.025], grid, 0.0))

    def test_default_columns_leave_the_aipw_contrast_unchanged(self):
        rows, y = toy_rows(200, 6, effect=lambda r: -0.1)
        self.assertEqual(ag.aipw_contrast(rows, y), ag.aipw_contrast(rows, y, columns=lambda r: ag.features("full", r)))

    def test_augmented_columns_centre_the_labs_and_flag_missing(self):
        rows = self.rows[:4]
        values = [(1.0, None), (3.0, 0.5), (None, -0.5), (2.0, None)]
        table = {r["key"]: {sn.PROXIES[0]: c, sn.PROXIES[1]: d, sn.PROXIES[2]: 1.0, sn.PROXIES[3]: 0.0,
                            sn.PROXIES[4]: 1.0} for r, (c, d) in zip(rows, values)}
        columns = sn.augmented_columns(rows, table)
        width = len(ag.features("full", rows[0]))
        self.assertEqual([round(v, 9) for v in columns(rows[0])[width:]], [-1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0])
        self.assertEqual(columns(rows[2])[width:width + 4], [0.0, 1.0, -0.5, 0.0])

    def test_balanced_proxy_gives_no_signal(self):
        rows, _ = toy_rows(400, 8)
        rng = random.Random(2)
        table = {r["key"]: {name: float(rng.random() < .3) for name in sn.PROXIES} for r in rows}
        for entry in sn.negative_controls(rows, table):
            self.assertLess(abs(entry["adjusted_smd"]), 3 * entry["adjusted_smd_se"] + 1e-9)


class WorldV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = toy_rows(300, 9)
        rng = random.Random(4)
        # Synthetic proxies, tied to the arm so the v3 propensity has something to find.
        table = {r["key"]: {sn.PROXIES[0]: None if rng.random() < .1 else rng.gauss(1.0 + r["a"], 1.0),
                            sn.PROXIES[1]: None if rng.random() < .1 else rng.gauss(0.0, 0.5),
                            sn.PROXIES[2]: float(rng.random() < .2 + .2 * r["a"]),
                            sn.PROXIES[3]: float(rng.random() < .15), sn.PROXIES[4]: float(rng.random() < .05)}
                 for r in rows}
        cls.rows = v3.augment(rows, table)
        cls.world, _ = v3.fit(cls.rows, interaction=8.0)

    def test_full_columns_reproduce_the_default_world(self):
        a, _ = wd.fit_world(self.rows, interaction=8.0)
        b, _ = wd.fit_world(self.rows, interaction=8.0, columns=wd.full_columns)
        self.assertEqual(a.hazard_beta, b.hazard_beta)
        for r in self.rows[:10]:
            self.assertAlmostEqual(a.ps(r), b.ps(r), places=12)
            self.assertAlmostEqual(a.truth(r, 1), b.truth(r, 1), places=12)

    def test_the_proxies_enter_both_models(self):
        width = len(ag.features("full", self.rows[0]))
        self.assertEqual(len(v3.v3_columns(self.rows[0])), width + len(v3.KEYS))
        self.assertEqual(len(self.world.propensity_beta), width + len(v3.KEYS))
        # P1 was drawn higher under chemotherapy, so its propensity coefficient is positive.
        self.assertGreater(self.world.propensity_beta[width], 0.0)

    def test_draws_carry_the_proxies_and_the_confounded_world_keeps_them(self):
        cohort = self.world.draw(50, seed=1)
        self.assertTrue(all(k in cohort[0] for k in v3.KEYS))
        u = wd.confounded(self.world, 1.0)
        self.assertIs(u.columns, self.world.columns)
        self.assertTrue(u.label.startswith("msk1-v3-U("))
        for r in self.rows[:10]:
            s, _ = u._solve(r)
            self.assertAlmostEqual(0.5 * wd._logistic(s) + 0.5 * wd._logistic(s + 1.0), self.world.ps(r), places=9)


class TempoAgent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, cls.y = toy_rows(300, 11, effect=lambda r: -0.05)
        rng = random.Random(5)
        cls.table = {r["key"]: {sn.PROXIES[0]: None if rng.random() < .1 else rng.gauss(1.0 + r["a"], 1.0),
                                sn.PROXIES[1]: rng.gauss(0.0, 0.5), sn.PROXIES[2]: float(rng.random() < .3),
                                sn.PROXIES[3]: float(rng.random() < .2), sn.PROXIES[4]: float(rng.random() < .1)}
                     for r in rows}
        cls.plain = rows
        cls.rows = v3.augment(rows, cls.table)
        cls.world, _ = v3.fit(cls.rows, interaction=8.0)

    def test_features_show_tempo_only_when_asked_and_only_to_history_and_full(self):
        r = ta.with_tempo(self.rows[0])
        base = {k: ag.features(k, self.rows[0]) for k in ("core", "history", "full")}
        self.assertEqual(ag.features("core", r), base["core"])
        self.assertEqual(ag.features("history", r), base["history"] + [float(v) for v in r["tempo"]])
        self.assertEqual(ag.features("full", r), base["full"] + [float(v) for v in r["tempo"]])
        self.assertEqual(ag.features("full", r, tempo=False), base["full"])
        self.assertEqual(len(base["full"]), min(min(g) for g in ag.TEMPO_GROUPS.values()))

    def test_what_the_agent_sees_never_changes_the_world(self):
        sees = ta.seeing(self.world)
        for r, s in zip(self.world.rows[:10], sees.rows[:10]):
            self.assertIn("tempo", s)
            for a in (0, 1):
                self.assertEqual(self.world.truth(r, a), sees.truth(s, a))
            self.assertEqual(self.world.ps(r), sees.ps(s))
        a, b = self.world.draw(40, seed=3), sees.draw(40, seed=3)
        self.assertEqual([(r["a"], r["time"]) for r in a], [(r["a"], r["time"]) for r in b])

    def test_the_seeing_agent_adjusts_for_tempo_and_gains_allowance_groups(self):
        shown = [ta.with_tempo(r) for r in self.rows]
        same = ag.aipw_contrast(self.plain, self.y, columns=sn.augmented_columns(self.plain, self.table))
        self.assertEqual(ag.aipw_contrast(shown, self.y), same)
        ps = {r["key"]: 0.5 for r in shown}
        self.assertTrue(set(ag.TEMPO_GROUPS) <= set(ag.causal_diagnostics(shown, self.y, ps)["loo"]))
        self.assertFalse(set(ag.TEMPO_GROUPS) & set(ag.causal_diagnostics(self.rows, self.y, ps)["loo"]))

    def test_paired_differences_are_seeing_minus_blind(self):
        blind = [dict({k: 0.1 for k in ta.PAIRED}, oracle=1.0, **{n: 0.9 for n in
                 ["selector " + x for x in ag.SELECTORS] + list(ag.LEARNERS) + ["cv_single"]}) for _ in range(3)]
        sees = [dict(b, **{"system gate on": 0.1 + d, "selector rule": 0.9 + d}) for b, d in zip(blind, (.01, .02, .03))]
        out = ta.paired(blind, sees)
        self.assertAlmostEqual(out["system gate on"]["mean"], 0.02)
        self.assertAlmostEqual(out["regret selector rule"]["mean"], -0.02)
        self.assertEqual(out["allowance"]["mean"], 0.0)


class Gap(unittest.TestCase):
    def test_crossfit_reproduces_the_agents_aipw(self):
        rows, y = toy_rows(250, 12, effect=lambda r: -0.05)
        parts = gap.crossfit(rows, y, gap.primary_columns)
        mine = sum(gap.aipw_score(r["a"], yi, *p) for r, yi, p in zip(rows, y, parts)) / len(rows)
        self.assertAlmostEqual(mine, ag.aipw_contrast(rows, y)[0], places=12)

    def test_weighted_km_with_unit_weights_is_kaplan_meier(self):
        rows, _ = toy_rows(120, 13)
        times = [round(r["time"], 1) for r in rows]
        events = [int(i % 3 != 0) for i in range(len(rows))]
        self.assertEqual(gap.weighted_km(times, events, [1.0] * len(rows)), sv.kaplan_meier(times, events))

    def test_hajek_at_constant_propensity_is_the_difference_in_means(self):
        rows, y = toy_rows(100, 14)
        t = [v for r, v in zip(rows, y) if r["a"]]
        c = [v for r, v in zip(rows, y) if not r["a"]]
        self.assertAlmostEqual(gap.hajek(rows, y, [0.4] * len(rows)), sum(t) / len(t) - sum(c) / len(c), places=12)

    def test_where_the_world_is_true_the_estimators_find_its_truth(self):
        base, _ = toy_rows(400, 15)
        world, _ = wd.fit_world(base, interaction=1e6)
        truth = gap.g_formula(world, world.rows)
        est, _ = gap.estimates(world.draw(2000, seed=7), "primary")
        self.assertAlmostEqual(est["G-haz"], truth, delta=0.02)
        self.assertAlmostEqual(est["A-haz"], truth, delta=0.03)
        self.assertAlmostEqual(est["AIPW-pv"], truth, delta=0.03)


class WorldV3c(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = toy_rows(300, 16)
        cls.world, _ = wd.fit_world(rows, interaction=1e6)

    def test_zero_delta_is_the_base_world_and_endocrine_is_never_touched(self):
        zero = v3c.recalibrated(self.world, 0.0)
        moved = v3c.recalibrated(self.world, 1.5)
        for r in self.world.rows[:10]:
            self.assertEqual(zero.truth(r, 1), self.world.truth(r, 1))
            self.assertEqual(moved.truth(r, 0), self.world.truth(r, 0))
            self.assertEqual(moved.ps(r), self.world.ps(r))
        self.assertNotEqual(moved.truth(self.world.rows[0], 1), self.world.truth(self.world.rows[0], 1))

    def test_calibration_reaches_the_target_in_both_modes(self):
        target = v3c.contrast(self.world) + 0.02
        for mode in ("propensity", "baseline"):
            w = v3c.calibrate(self.world, target, mode)
            self.assertAlmostEqual(v3c.contrast(w), target, places=5)
        flat = v3c.calibrate(self.world, target, "baseline")
        self.assertEqual(len({round(flat.multiplier(r), 12) for r in self.world.rows}), 1)

    def test_renormalizing_keeps_the_treated_patients_chemotherapy_outcome(self):
        treated = [r for r in self.world.rows if r["a"] == 1]
        before = sum(self.world.truth(r, 1) for r in treated) / len(treated)
        for delta in (0.5, 1.5):
            w = v3c.recalibrated(self.world, delta)
            after = sum(w.truth(r, 1) for r in treated) / len(treated)
            self.assertAlmostEqual(after, before, places=7)
            self.assertNotAlmostEqual(v3c.contrast(w), v3c.contrast(self.world), places=3)

    def test_the_seeing_copy_keeps_the_recalibration(self):
        w = v3c.recalibrated(self.world, 0.7)
        rows = [dict(r, **{k: 0.0 for k in v3.KEYS}) for r in self.world.rows]
        w = replace(w, rows=rows)
        sees = ta.seeing(w)
        self.assertEqual((sees.delta, sees.center, sees.mode), (w.delta, w.center, w.mode))
        self.assertEqual(sees.truth(sees.rows[0], 1), w.truth(w.rows[0], 1))


class WorldV3p(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _ = toy_rows(300, 16)
        cls.world, _ = wd.fit_world(rows, interaction=1e6)
        cls.cal = v3c.Piecewise(cls.world)

    def test_the_treated_keep_their_survival_at_every_cut(self):
        w = self.cal.world_at(0.8)
        treated = [r for r in w.rows if r["a"] == 1]
        for j in range(1, len(w.cuts)):
            def at(world, r):
                h = world.hazards(r, 1)
                return math.exp(-sum(h[k] * (w.cuts[k + 1] - w.cuts[k]) for k in range(j)))
            before = sum(at(self.world, r) for r in treated) / len(treated)
            after = sum(at(w, r) for r in treated) / len(treated)
            self.assertAlmostEqual(after, before, places=7)

    def test_the_cached_contrast_is_the_worlds(self):
        w = self.cal.world_at(0.8)
        self.assertAlmostEqual(self.cal.contrast(0.8), v3c.contrast(w), places=10)
        for k in self.cal.scales(0.0):
            self.assertAlmostEqual(k, 0.0, places=9)
        for r in w.rows[:10]:
            self.assertEqual(w.truth(r, 0), self.world.truth(r, 0))

    def test_calibration_reaches_a_reachable_target(self):
        target = self.cal.contrast(0.6)
        w = self.cal.calibrate(target)
        self.assertAlmostEqual(v3c.contrast(w), target, places=5)

    def test_the_gain_detail_adds_up_to_the_systems_gain(self):
        w = self.cal.world_at(0.8)
        rows = w.draw(300, seed=5)
        fit = ag.fit_agent(rows, study.outcome(rows))
        truth = [(w.truth(r, 0), w.truth(r, 1)) for r in w.rows]
        usual = [w.usual_care(r) for r in w.rows]
        detail = {}
        value, _, _ = study._system(ag.RealDataAgent(fit, causal_gate=False), w, truth, usual, detail)
        self.assertAlmostEqual(detail["gain"], value - sum(usual) / len(usual), places=12)


if __name__ == "__main__":
    unittest.main()
