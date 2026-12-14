from uccb.benchmark import MATCH, summarize
import unittest


class BenchmarkTests(unittest.TestCase):
    def test_requires_matched_trials_and_preserves_missing_measurements(self):
        rows = [dict({field: "same" for field in MATCH}, scenario=scenario, run=str(run),
                     quality_profile="same", cloud_seconds=None, frame_p95_ms=str(run + 1))
                for scenario in "ABCD" for run in range(3)]
        result = summarize(rows)
        self.assertEqual(result["C"]["metrics"]["cloud_seconds"], {"median": None, "measured": 0})
        self.assertEqual(result["B"]["metrics"]["frame_p95_ms"]["median"], 2)
        rows[-1]["scene_hash"] = "different"
        with self.assertRaises(ValueError):
            summarize(rows)

    def test_frame_statistics_reports_slowest_one_percent(self):
        from uccb.benchmark import frame_statistics
        sample = frame_statistics([10] * 99 + [50])
        self.assertEqual(sample["fps_median"], 100)
        self.assertEqual(sample["fps_1pct_low"], 20)
        self.assertAlmostEqual(sample["fps_average"], 100_000 / 1040)
        with self.assertRaises(ValueError):
            frame_statistics([10] * 99)

    def test_rendering_trials_allow_distinct_quality_profiles(self):
        rows = [dict({field: "same" for field in MATCH}, scenario=scenario, run=str(run),
                     quality_profile=profile)
                for scenario, profile in zip("ABCD", ("Baseline", "Eco", "Balanced", "Adaptive"))
                for run in range(3)]
        self.assertEqual(summarize(rows, rendering=True)["B"]["quality_profile"], "Eco")
        with self.assertRaises(ValueError):
            summarize(rows)
