from unittest import TestCase
from unittest.mock import patch

from . import deep_start_profile as profile


class DeepStartProfileTests(TestCase):
    def test_opt_in_nested_times_do_not_double_count_exclusive_time(self):
        @profile.timed("outer")
        def run():
            profile.count("hits", 2)
            with profile.stage("inner"):
                profile.count("hits")
            return 42

        with patch.object(profile, "perf_counter_ns", side_effect=[10, 15, 20, 30]) as clock:
            self.assertEqual(run(), 42)
            clock.assert_not_called()
            with profile.capture() as sample:
                self.assertEqual(run(), 42)
        self.assertEqual(sample.report(), {
            "counts": {"hits": 3},
            "stages": {
                "inner": {"calls": 1, "inclusive_ns": 5, "exclusive_ns": 5, "errors": 0},
                "outer": {"calls": 1, "inclusive_ns": 20, "exclusive_ns": 15, "errors": 0},
            },
        })

    def test_nested_capture_and_failure_restore_outer_context(self):
        with profile.capture() as outer:
            profile.count("before")
            with self.assertRaises(ValueError):
                with profile.capture() as inner:
                    with profile.stage("failed"):
                        raise ValueError("fixture-only payload")
            profile.count("after")
        self.assertEqual(outer.report()["counts"], {"before": 1, "after": 1})
        self.assertEqual(outer.report()["stages"], {})
        self.assertEqual(inner.report()["stages"]["failed"]["errors"], 1)
        self.assertNotIn("fixture-only payload", str(inner.report()))
        self.assertIsNone(profile._active.get())

    def test_report_is_a_snapshot_and_counts_repeated_calls(self):
        with profile.capture() as sample:
            for _ in range(3):
                with profile.stage("work"):
                    profile.count("rows", 2)
            snapshot = sample.report()
            with profile.stage("work"):
                pass
        self.assertEqual(snapshot["stages"]["work"]["calls"], 3)
        self.assertEqual(sample.report()["stages"]["work"]["calls"], 4)
        self.assertEqual(snapshot["counts"], {"rows": 6})
