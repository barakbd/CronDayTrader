import os
import unittest
from unittest.mock import patch

from shared import sync_alpaca_to_supabase as sync


class SyncAllTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "service-role-test",
            "ALPACA_KEY_ORB": "orb-key",
            "ALPACA_SECRET_ORB": "orb-secret",
            "ALPACA_KEY_VWAP": "vwap-key",
            "ALPACA_SECRET_VWAP": "vwap-secret",
        }, clear=True)
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_syncs_both_strategies_and_both_record_types(self):
        calls = []
        with patch.object(sync, "reconcile", side_effect=lambda s: calls.append(("trades", s))), \
             patch.object(sync, "snapshot", side_effect=lambda s: calls.append(("account", s))):
            self.assertEqual(sync.sync_all(), 0)
        self.assertEqual(calls, [
            ("trades", "ORB"), ("account", "ORB"),
            ("trades", "VWAP"), ("account", "VWAP"),
        ])

    def test_continues_after_one_operation_fails(self):
        calls = []
        def reconcile(strategy):
            calls.append(("trades", strategy))
            if strategy == "ORB":
                raise RuntimeError("test failure")
        with patch.object(sync, "reconcile", side_effect=reconcile), \
             patch.object(sync, "snapshot", side_effect=lambda s: calls.append(("account", s))):
            self.assertEqual(sync.sync_all(), 1)
        self.assertEqual(calls, [
            ("trades", "ORB"), ("account", "ORB"),
            ("trades", "VWAP"), ("account", "VWAP"),
        ])

    def test_missing_credentials_fail_before_sync(self):
        del os.environ["ALPACA_SECRET_VWAP"]
        with patch.object(sync, "reconcile") as reconcile:
            with self.assertRaisesRegex(RuntimeError, "ALPACA_SECRET_VWAP"):
                sync.sync_all()
            reconcile.assert_not_called()


if __name__ == "__main__":
    unittest.main()
