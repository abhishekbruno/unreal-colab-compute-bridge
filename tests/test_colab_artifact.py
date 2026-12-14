import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from uccb.colab_artifact import create_cell, accept_frames
from uccb.ledger import Ledger


class OfficialColabArtifactTests(unittest.TestCase):
    def test_real_worker_cell_and_transport_verify(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
            ledger = Ledger(Path(temp))
            row = ledger.prepare(dict(recipe="crate", size=1, seed=42, backend="cpu"))
            output = io.StringIO()
            with redirect_stdout(output):
                exec(compile(create_cell(ledger, row["job_id"]), "colab-worker", "exec"), {})
            framed = output.getvalue()
            with self.assertRaises(ValueError):
                accept_frames(ledger, row["job_id"], framed + "UCCB-CHUNK 0 AAAA\n")
            result = accept_frames(ledger, row["job_id"], framed)
            self.assertEqual(result["state"], "VERIFIED")
            self.assertEqual(result["result"]["backend"], "cpu")
            self.assertEqual(set(result["result"]["files"]), {"crate.obj"})
