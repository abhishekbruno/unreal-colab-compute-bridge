import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from uccb.dashboard import Dashboard
from uccb.ledger import Ledger
from uccb.presented_frames import summarize_capture


class ControlCenterTests(unittest.TestCase):
    def test_shared_snapshot_from_existing_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dashboard = Dashboard(root, interval=10)
            self.assertFalse(dashboard.ledger_snapshot()["available"])
            row = Ledger(root).prepare(dict(recipe="crate", size=1, seed=0, backend="cpu"))
            with patch("uccb.dashboard.telemetry", return_value={"adapters": []}) as gpu:
                serial, encoded = dashboard.snapshot()
                self.assertEqual(dashboard.snapshot(), (serial, encoded))
                gpu.assert_called_once()
            snapshot = json.load(io.BytesIO(encoded))
            self.assertEqual(snapshot["ledger"]["jobs"][0]["id"], row["job_id"])
            self.assertEqual(snapshot["ledger"]["events"][0]["event"], "QUEUED")
            self.assertIsNone(snapshot["ledger"]["jobs"][0]["percent"])
            self.assertIsNone(snapshot["unreal"])

    def test_presented_frames_keep_processes_and_swap_chains_separate(self):
        row = dict(ProcessID="42", SwapChainAddress="0xAB", MsBetweenPresents="20",
                   MsBetweenDisplayChange="20", Dropped="0")
        rows = [row] * 102 + [dict(row, ProcessID="43", MsBetweenPresents="2"),
                              dict(row, SwapChainAddress="0xAA", MsBetweenPresents="2"),
                              dict(row, Dropped="1")]
        result = summarize_capture(rows, 42, 0xAB)
        self.assertEqual(result["matched_presents"], 103)
        self.assertEqual(result["dropped_presents"], 1)
        self.assertEqual(result["presented"]["fps_average"], 50)
        self.assertEqual(result["displayed"]["fps_average"], 50)
