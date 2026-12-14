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
