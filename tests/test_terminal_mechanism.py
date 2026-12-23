"""References, matched controls and full-procedure validation exclusion."""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from treatmentrx.simulation import terminal_revision as sim
from treatmentrx.simulation.terminal_benefit import History, state_probability
from treatmentrx.feedback import terminal_mechanism as study

OPTIONAL = all(importlib.util.find_spec(n) for n in ("numpy", "sklearn"))


class MechanismContractTests(unittest.TestCase):
    def test_new_seed_namespaces_are_disjoint(self):
        new = {study.seed(p, w, 1000, i, r) for p in ("fixture", "mechanism", "development", "independent")
               for w in sim.WORLDS for i in range(2) for r in ("train", "fit", "profiles", "reference", "evaluation")}
        self.assertEqual(len(new), 4*8*2*5)
        old = {sim.seed(p, w, 1000, i, r) for p in ("fixture", "development", "sensitivity", "independent")
               for w in sim.WORLDS for i in range(2) for r in ("train", "fit", "profiles", "evaluation")}
        self.assertFalse(new & old)
        with self.assertRaises(ValueError):
            study.seed("bad", "shared", 1000, 0, "train")

    def test_estimation_cannot_import_simulator_truth(self):
        root = Path(__file__).resolve().parents[1]
        tree = ast.parse((root/"src/treatmentrx/estimation/terminal_mechanism.py").read_text())
        imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}
        self.assertFalse(imported & {"generate", "transition", "increment", "Oracle", "values", "conditional_reference"})

    def test_independent_run_requires_approved_configuration(self):
        with tempfile.TemporaryDirectory() as root, self.assertRaises(ValueError):
            study.run(root, dict(phase="independent"), 1)

    def test_failures_stay_in_denominator(self):
        config = dict(phase="mechanism", kind="mechanism", worlds=["shared"], replicates=2)
        row = dict(world="shared", replicate=0, config_sha256=study.digest(config), status="failed", error="injected")
        s = study.summarize([row], config)
        self.assertEqual((s["expected"], s["attempted"], s["failed"]), (2, 1, 1))
        self.assertFalse(s["numerical_pass"])
        with self.assertRaises(ValueError):
            study.summarize([row, row], config)

    def test_zero_variance_does_not_supply_a_power_claim(self):
        s = dict(numerical_pass=True, config=dict(kind="nested"), groups={"shared": dict(
            differences={"nested_selector": dict(sd=0.)})})
        p = study.planning(s)
        self.assertIsNone(p["required"]["shared"]["required"])
        self.assertTrue(p["required"]["shared"]["variance_unresolved"])


@unittest.skipUnless(OPTIONAL, "Optional research dependencies required")
class MechanismReferenceTests(unittest.TestCase):
    def test_final_stage_reference_is_exact_for_both_actions(self):
        from treatmentrx.estimation.terminal_ensemble import FixedPolicy
        t = sim.target_for("nonlinear")
        h = History(1., .5, -.5, 1, 0)
        r = study.conditional_reference(FixedPolicy(0, t), t, h, 3, 10, 91)
        self.assertTrue(r["exact"])
        self.assertEqual(r["values"], [h.biomarker+sim.increment(t,h,3,a) for a in (0,1)])
        self.assertEqual(r["mcse"], [0.,0.])

    def test_noise_dependent_future_decision_is_integrated(self):
        t = sim.target_for("shared")
        h = History(0., .5, .5, 1, 0)
        threshold = h.biomarker+sim.increment(t,h,2,0)
        class ThresholdPolicy:
            target = t
            def choose(self, histories, stage):
                return [int(row.biomarker > threshold) for row in histories]
        r = study.conditional_reference(ThresholdPolicy(), t, h, 2, 30000, 92)
        for a in (0,1):
            z = 2*state_probability(t,h,a)-1
            shift = h.biomarker+sim.increment(t,h,2,a)-threshold
            chance = .5*(1+math.erf(shift/(.5*math.sqrt(2))))
            truth = h.biomarker+sim.increment(t,h,2,a)+.12*h.x+.08*h.y+.15*z+chance*(.55*h.x+.25*z)
            self.assertAlmostEqual(r["values"][a], truth, delta=6*r["mcse"][a]+1e-10)
        # Removing noise from histories would choose action zero at the tie.
        mean_state_result = h.biomarker+sim.increment(t,h,2,0)+.12*h.x+.08*h.y+.15*(2*state_probability(t,h,0)-1)
        self.assertGreater(r["values"][0]-mean_state_result, .1)

    def test_constant_policy_reference_agrees_with_enumeration(self):
        from treatmentrx.estimation.terminal_ensemble import FixedPolicy
        t = sim.target_for("stage_specialists")
        h = History(.2, .5, -.5, -1, 0)
        def exact(h,t0,a):
            value = h.biomarker+sim.increment(t,h,t0,a)
            if t0 == 3:
                return value
            p=state_probability(t,h,a)
            return p*exact(History(value,h.x,h.y,1,a),t0+1,1)+(1-p)*exact(History(value,h.x,h.y,-1,a),t0+1,1)
        r=study.conditional_reference(FixedPolicy(1,t),t,h,0,12000,93)
        for a in (0,1):
            self.assertAlmostEqual(r["values"][a],exact(h,0,a),delta=6*r["mcse"][a]+1e-10)


@unittest.skipUnless(OPTIONAL, "Optional research dependencies required")
class MechanismLearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from treatmentrx.estimation.terminal_mechanism import fit_backward_variant, fit_nested
        cls.target=sim.target_for("shared")
        cls.cohort=sim.generate(400,871,cls.target)
        cls.legacy=fit_backward_variant(cls.cohort,cls.target,872,random_draws=0)
        cls.rich=fit_backward_variant(cls.cohort,cls.target,872,nuisance="rich",random_draws=0)
        cls.single=fit_backward_variant(cls.cohort,cls.target,872,fixed_index=5,random_draws=0)
        cls.nested=fit_nested(cls.cohort,cls.target,873,outer_folds=2,inner_folds=2,random_draws=0)

    def test_legacy_variant_reproduces_previous_algorithm(self):
        from treatmentrx.estimation.terminal_revision import fit_backward
        old,audit=fit_backward(self.cohort,self.target,872,"contrast",random_draws=0)
        for t in range(4):
            hs=[p.histories[t] for p in self.cohort]
            self.assertEqual(old.choose(hs,t).tolist(),self.legacy.policy.choose(hs,t).tolist())
            self.assertEqual(old.rules[t].weights,self.legacy.policy.rules[t].weights)

    def test_fixed_single_reproduces_same_core_q_learning(self):
        from treatmentrx.estimation.terminal_mechanism import split_roles, NONLINEAR
        from treatmentrx.estimation.terminal_ensemble import fit_learner,LIBRARY,backend
        core,_=split_roles(self.cohort,872)
        single=fit_learner(core,LIBRARY[NONLINEAR],self.target,872)
        for t in range(4):
            hs=[p.histories[t] for p in self.cohort]
            self.assertTrue(backend().array_equal(single.values(hs,t),self.single.nuisances[t].values(hs,t)))
            self.assertEqual(single.choose(hs,t).tolist(),self.single.policy.choose(hs,t).tolist())

    def test_only_nuisance_changes_at_final_stage(self):
        from treatmentrx.estimation.terminal_ensemble import backend
        hs=[p.histories[3] for p in self.cohort]
        for old,new in zip(self.legacy.policy.rules[3].models,self.rich.policy.rules[3].models):
            self.assertTrue(backend().array_equal(old.values(hs,3),new.values(hs,3)))
        self.assertFalse(backend().allclose(self.legacy.nuisances[3].values(hs,3),self.rich.nuisances[3].values(hs,3)))

    def test_every_rotation_is_honest_and_all_patients_reach_a_core(self):
        audits=self.nested.full_fit.audit["rotations"]
        covered=set()
        for a in audits:
            for stage in a["stages"]:
                core=set(stage["outcome_fit_ids"])
                covered |= core
                forbidden=core|set(stage["anchor_ids"])|set(stage["continuation_tuning_ids"])
                self.assertFalse(forbidden & set(stage["validation_ids"]))
        self.assertEqual(covered,{p.patient_id for p in self.cohort})

    def test_outer_validation_never_enters_any_inner_fit_or_tuning(self):
        def all_ids(value):
            found=set()
            if isinstance(value,dict):
                for k,v in value.items():
                    if k.endswith("_ids"):
                        found.update(v)
                    else:
                        found |= all_ids(v)
            elif isinstance(value,list):
                for v in value:
                    found |= all_ids(v)
            return found
        seen=[]
        for fold in self.nested.audit["folds"]:
            used=all_ids(fold["inner_audit"])
            self.assertTrue(used <= set(fold["training_ids"]))
            self.assertFalse(used & set(fold["validation_ids"]))
            seen += fold["validation_ids"]
        self.assertEqual(sorted(seen),sorted(p.patient_id for p in self.cohort))

    def test_exact_refitted_selected_policy_is_returned(self):
        self.assertIs(self.nested.policy,self.nested.full_fit.policies[self.nested.audit["selected"]])
        self.assertTrue(self.nested.audit["scores_are_training_data"])
        self.assertTrue(self.nested.audit["whole_procedure_refit"])

    def test_rotation_aggregate_returns_the_majority_action(self):
        p=self.nested.full_fit.policies["backward_rotated"]
        for t in range(4):
            hs=[row.histories[t] for row in self.cohort[:20]]
            expected=[int(sum(v)>1) for v in zip(*(q.choose(hs,t) for q in p.policies))]
            self.assertEqual(p.choose(hs,t).tolist(),expected)

    def test_frozen_suffix_models_do_not_change_the_supplied_policy(self):
        from treatmentrx.estimation.terminal_mechanism import fit_frozen_suffix,split_roles
        core,_=split_roles(self.cohort,872)
        hs=[p.histories[0] for p in self.cohort]
        before=self.legacy.policy.choose(hs,0).tolist()
        models=fit_frozen_suffix(core,self.target,self.legacy.policy,"rich")
        self.assertEqual(before,self.legacy.policy.choose(hs,0).tolist())
        self.assertEqual(models[0].training_ids,frozenset(p.patient_id for p in core))

    def test_invalid_variants_are_rejected(self):
        from treatmentrx.estimation.terminal_mechanism import fit_backward_variant,MajorityPolicy
        for kwargs in (dict(nuisance="truth"),dict(penalty=-1),dict(fixed_index=7),dict(rotation=10)):
            with self.assertRaises(ValueError):
                fit_backward_variant(self.cohort,self.target,872,**kwargs)
        with self.assertRaises(ValueError):
            MajorityPolicy((self.legacy.policy,self.rich.policy),self.target)

    def test_training_is_possible_without_simulator_truth(self):
        from treatmentrx.estimation.terminal_mechanism import fit_frozen_suffix,split_roles
        core,_=split_roles(self.cohort,872)
        with patch.object(sim,"increment",side_effect=AssertionError("truth leak")),patch.object(sim,"transition",side_effect=AssertionError("truth leak")):
            models=fit_frozen_suffix(core,self.target,self.legacy.policy,"rich")
            self.assertEqual(models[0].values([self.cohort[0].histories[0]],0).shape,(1,2))


if __name__ == "__main__":
    unittest.main()
