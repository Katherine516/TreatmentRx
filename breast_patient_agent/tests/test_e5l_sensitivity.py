import unittest
from dataclasses import replace

import numpy as np
from e5k.experiment import SCENARIOS
from e5l_analysis.sensitivity import expected_increment, kernel
from followup.cohort import tables
from patient_agents.world import TRAIT_CELLS


class RecoverySensitivity(unittest.TestCase):
    def test_only_recovery_shifted(self):
        original = tables()[-1]
        common = kernel(0)
        np.testing.assert_array_equal(original, kernel(1))
        np.testing.assert_allclose(kernel(0.5), (original + common) / 2)
        np.testing.assert_allclose(original[..., 3::4], common[..., 3::4])
        for i, trait in enumerate(TRAIT_CELLS):
            j = TRAIT_CELLS.index(replace(trait, recovery="slow"))
            np.testing.assert_array_equal(common[i], common[j])
        with self.assertRaises(ValueError):
            kernel(1.01)

    def test_conditional_increment(self):
        state = np.arange(12)
        args = state, np.zeros_like(state), np.zeros_like(state), state < 0
        svc = SCENARIOS["base"]
        z = expected_increment(*args, svc)
        np.testing.assert_array_equal(z[state // 4 != 1], 0)
        self.assertTrue(np.any(z[4:8] != 0))
        no_service = replace(svc, days=0, completion=0)
        np.testing.assert_allclose(expected_increment(*args, no_service), 0)
        # If all active cases progress while waiting, the incremental
        # risk equals their probability of avoiding progression without delay.
        certain = replace(svc, daily_risk=1)
        from e5.policy import assisted

        w = assisted(0, False)
        cdf = tables()[-1][0, 4:8, :, 7]
        np.testing.assert_allclose(
            expected_increment(*args, certain)[4:8], cdf @ [1 - w, w]
        )
