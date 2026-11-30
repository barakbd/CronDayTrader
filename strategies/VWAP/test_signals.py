import unittest
from signals import classify_signal, valid_bracket


class VwapSignalTests(unittest.TestCase):
    def test_long_reversion_stays_below_vwap(self):
        self.assertEqual(classify_signal(99.60, 99.70, 100.0, 100.0, 0.003), "buy")

    def test_short_reversion_stays_above_vwap(self):
        self.assertEqual(classify_signal(100.40, 100.30, 100.0, 100.0, 0.003), "sell")

    def test_crossing_vwap_is_not_entry(self):
        self.assertIsNone(classify_signal(99.60, 100.05, 100.0, 100.0, 0.003))
        self.assertIsNone(classify_signal(100.40, 99.95, 100.0, 100.0, 0.003))

    def test_bracket_direction_and_reward_risk(self):
        self.assertTrue(valid_bracket("buy", 99.7, 99.4, 100.0, 1.0))
        self.assertTrue(valid_bracket("sell", 100.3, 100.6, 100.0, 1.0))
        self.assertFalse(valid_bracket("buy", 99.7, 99.4, 99.6, 1.0))
        self.assertFalse(valid_bracket("sell", 100.3, 100.6, 100.4, 1.0))
        self.assertFalse(valid_bracket("buy", 99.7, 99.5, 99.8, 1.0))


if __name__ == "__main__":
    unittest.main()
