import json
import tempfile
import unittest
from pathlib import Path
from uccb.ledger import Ledger
from uccb.vram import Pressure

SPEC = dict(recipe="terrain", size=505, seed=42, backend="cpu")


class LedgerTests(unittest.TestCase):
    def test_interrupt_and_retry(self):
        with tempfile.TemporaryDirectory() as root:
            queued = Ledger(Path(root)).prepare(SPEC)
            ledger = Ledger(Path(root))
            self.assertEqual(ledger.status(queued["job_id"])[0]["state"], "QUEUED")
            ledger.cancel(queued["job_id"])
            retry = ledger.retry(queued["job_id"])
            self.assertEqual(retry["attempt"], 2)
            self.assertEqual(retry["job_id"], queued["job_id"])
            self.assertNotEqual(retry["worker_id"], queued["worker_id"])

    def test_worker_roundtrip(self):
        from starter.worker import run_job
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            ledger = Ledger(root)
            attempt = ledger.prepare(SPEC)
            path = ledger.materialize(attempt)
            (root / "inbox").mkdir()
            run_job(json.loads(path.read_text()), root / "inbox" / "result.zip")
            self.assertEqual(ledger.stage(attempt["job_id"], "result.zip")["state"], "VERIFIED")
            with self.assertRaises(ValueError):
                ledger.stage(attempt["job_id"], "result.zip")

    def test_pressure_requires_sustained_budget_evidence(self):
        pressure = Pressure()
        self.assertIsNone(pressure.observe("editor", 0, 91, 100))
        self.assertIsNone(pressure.observe("editor", 2, 92, 100))
        self.assertEqual(pressure.observe("editor", 4, 93, 100), "reduce")
        self.assertIsNone(pressure.observe("other editor", 6, 95, 100))

class PipelineTests(unittest.TestCase):
    def test_all_new_outputs_and_cpu_recovery(self):
        from starter.worker import run_job
        from uccb.cli import run_cpu
        from uccb.import_plan import plan_import
        from uccb.validation import validate_obj
        with tempfile.TemporaryDirectory() as temp:
            ledger = Ledger(Path(temp))
            (ledger.root / "inbox").mkdir()
            for recipe, size in (("crate", 1), ("pbr_texture", 512), ("heightfield_lods", 33)):
                attempt = ledger.prepare(dict(SPEC, recipe=recipe, size=size))
                path = ledger.materialize(attempt)
                filename = f"{recipe}.zip"
                manifest = run_job(json.loads(path.read_text()), ledger.root / "inbox" / filename)
                result = ledger.stage(attempt["job_id"], filename)["result"]
                self.assertEqual(result["files"], manifest["files"])
                folder = ledger.root / "staging" / attempt["worker_id"] / result["archive_sha256"]
                if recipe == "heightfield_lods":
                    self.assertEqual([validate_obj((folder / file).read_bytes()) for file in
                                      ("source.obj", "lod1.obj", "lod2.obj")], [2048, 512, 128])
                if recipe == "crate":
                    identity = dict(project=str(ledger.root / "Sample.uproject"),
                                    engine="5.8.4", world="/Game/Test", session="test")
                    plan = plan_import(ledger, attempt["job_id"], identity)
                    self.assertFalse(plan["save"])
                    self.assertFalse(plan["place_actors"])
                    self.assertEqual(len(plan["assets"]), 1)
                    (folder / "crate.obj").write_bytes(b"changed")
                    with self.assertRaises(ValueError):
                        plan_import(ledger, attempt["job_id"], identity)
            queued = ledger.prepare(dict(SPEC, backend="cuda"))
            ledger.cancel(queued["job_id"], paused=True)
            result = run_cpu(ledger, ledger.retry(queued["job_id"], cpu=True))
            self.assertEqual(result["result"]["backend"], "cpu")

    def test_rejects_rehashed_invalid_png_and_wrong_attempt(self):
        import zipfile
        from starter.protocol import canonical, sha
        from starter.worker import run_job
        with tempfile.TemporaryDirectory() as temp:
            ledger = Ledger(Path(temp))
            inbox = ledger.root / "inbox"
            inbox.mkdir()
            attempt = ledger.prepare(SPEC)
            path = ledger.materialize(attempt)
            source = inbox / "result.zip"
            manifest = run_job(json.loads(path.read_text()), source)
            bad = b"\x89PNG\r\n\x1a\nnot a complete image"
            manifest["files"]["heightmap.png"] = sha(bad)
            with zipfile.ZipFile(inbox / "invalid.zip", "w") as archive:
                archive.writestr("heightmap.png", bad)
                archive.writestr("manifest.json", canonical(manifest))
            with self.assertRaises(ValueError):
                ledger.stage(attempt["job_id"], "invalid.zip")
            ledger.cancel(attempt["job_id"], paused=True)
            ledger.retry(attempt["job_id"])
            with self.assertRaises(ValueError):
                ledger.stage(attempt["job_id"], "result.zip")

    def test_embedded_worker_matches_and_executes(self):
        from uccb.validation import read_result
        kit = Path(__file__).resolve().parents[1]
        notebook = json.loads((kit / "notebooks/UCCB_Smoke_Test.ipynb").read_text())
        setup = "".join(notebook["cells"][1]["source"]).replace("from google.colab import files\n", "")
        scope = {}
        exec(compile(setup, "notebook-setup", "exec"), scope)
        job = dict(version=1, job_id="1" * 32, spec=SPEC)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "result.zip"
            scope["run_job"](job, output)
            result, _, _ = read_result(output, job)
            self.assertEqual(result["backend"], "cpu")
