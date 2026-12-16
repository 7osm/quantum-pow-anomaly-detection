"""Small regression checks for the deterministic simulation and NumPy kernel."""
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import detectors
import game_sim
import game_config


class ReproducibilityTests(unittest.TestCase):
    def test_simulation_is_repeatable_for_same_seed(self):
        first, meta_first = game_sim.build(7, 15, seed=700)
        second, meta_second = game_sim.build(7, 15, seed=700)
        pd.testing.assert_frame_equal(first, second)
        self.assertEqual(meta_first["first_attack"], meta_second["first_attack"])
        self.assertEqual(meta_first["first_ds"], meta_second["first_ds"])

    def test_simulated_world_has_complete_rows_and_finite_features(self):
        data, meta = game_sim.build(7, 15, seed=700)
        self.assertEqual(len(data), 7 * 24 * 16)  # 15 miners and one NEW entity
        self.assertFalse(data.duplicated(["entity", "hour"]).any())
        self.assertEqual(set(data["period"]), {"calibration", "before", "during", "after"})
        self.assertTrue(set(data["label"]).issubset({0, 1}))
        self.assertTrue(data["label"].any())
        self.assertTrue(np.isfinite(data[detectors.FEATURES].to_numpy()).all())
        self.assertLessEqual(meta["first_attack"], meta["first_ds"])

    def test_pre_tests_config_is_read_at_call_time(self):
        with patch.object(game_config, "PRE_TESTS", False):
            data, meta = game_sim.build(14, 30, seed=950)
        self.assertEqual(meta["tests"], [])
        self.assertGreaterEqual(meta["first_attack"], meta["layout"]["during"][0])
        self.assertFalse(data.loc[data.period == "before", "label"].any())

    def test_explicit_pre_tests_override_preserves_config(self):
        with patch.object(game_config, "PRE_TESTS", True):
            _, normal = game_sim.build(14, 30, seed=950)
            _, alternative = game_sim.build(14, 30, seed=950, pre_tests=False)
            self.assertTrue(game_config.PRE_TESTS)
        self.assertTrue(normal["tests"])
        self.assertEqual(alternative["tests"], [])

    def test_explicit_pre_tests_can_enable_disabled_config(self):
        with patch.object(game_config, "PRE_TESTS", False):
            for days, miners in [(7, 15), (14, 30), (21, 60)]:
                with self.subTest(days=days, miners=miners):
                    _, meta = game_sim.build(days, miners, seed=100 * days, pre_tests=True)
                    before_start, before_end = meta["layout"]["before"]
                    test_hours = meta["tests"]
                    self.assertTrue(test_hours)
                    self.assertEqual(test_hours, sorted(set(test_hours)))
                    self.assertTrue(all(max(before_start, before_end - 48) <= h < before_end
                                        for h in test_hours))
                    self.assertEqual(meta["first_attack"], test_hours[0])
                    self.assertFalse(game_config.PRE_TESTS)

    def test_numpy_quantum_kernel_is_symmetric_and_normalized(self):
        samples = np.array([[0.1, 0.2], [0.3, -0.4], [0.5, 0.6]])
        states = detectors.feature_map_states(samples)
        kernel = detectors.q_kernel(states, states)
        np.testing.assert_allclose(kernel, kernel.T, atol=1e-10)
        np.testing.assert_allclose(np.diag(kernel), np.ones(len(samples)), atol=1e-10)
        self.assertTrue((kernel >= -1e-10).all())
        self.assertTrue((kernel <= 1 + 1e-10).all())


if __name__ == "__main__":
    unittest.main()
