import json
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path


class MCPTests(unittest.TestCase):
    def test_handshake_status_and_typed_prepare(self):
        with tempfile.TemporaryDirectory() as temp:
            kit = Path(__file__).resolve().parents[1]
            with subprocess.Popen(
                [sys.executable, "-B", "-u", str(kit / "uccb_stdio.py"), "--root", temp],
                cwd=kit, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                encoding="utf-8",
            ) as server:
                received = queue.Queue()

                def collect():
                    for line in server.stdout:
                        received.put(json.loads(line))

                reader = threading.Thread(target=collect, daemon=True)
                reader.start()

                def rpc(method, params=None, request_id=None):
                    message = dict(jsonrpc="2.0", method=method)
                    if params is not None:
                        message["params"] = params
                    if request_id is not None:
                        message["id"] = request_id
                    server.stdin.write(json.dumps(message) + "\n")
                    server.stdin.flush()
                    if request_id is not None:
                        response = received.get(timeout=8)
                        self.assertEqual(response["id"], request_id)
                        self.assertNotIn("error", response)
                        return response["result"]
                try:
                    rpc("initialize", dict(protocolVersion="2025-11-25", capabilities={},
                                            clientInfo=dict(name="test", version="1")), 1)
                    rpc("notifications/initialized")
                    tools = {tool["name"]: tool for tool in rpc("tools/list", {}, 2)["tools"]}
                    self.assertEqual(set(tools), {
                        "uccb_status", "uccb_job_status", "uccb_list_recipes",
                        "uccb_inspect_result", "uccb_vram_status", "uccb_prepare_job",
                        "uccb_stage_result", "uccb_cancel_job", "uccb_retry_job",
                        "uccb_export_report", "uccb_plan_import", "uccb_execute_import",
                        "uccb_reconcile_import", "uccb_apply_preview", "uccb_restore_preview",
                    })
                    self.assertTrue(tools["uccb_status"]["annotations"]["readOnlyHint"])
                    self.assertFalse(tools["uccb_prepare_job"]["annotations"]["readOnlyHint"])
                    status = rpc("tools/call", dict(name="uccb_status", arguments={}), 3)
                    details = status["structuredContent"]
                    self.assertTrue(details["ok"])
                    self.assertIsNone(details["data"]["remote_status"])
                    prepared = rpc("tools/call", dict(name="uccb_prepare_job", arguments=dict(
                        recipe="crate", parameters=dict(size=1, seed=1, backend="cpu"),
                        input_refs=[], authorization="local_queue_only")), 4)
                    self.assertEqual(prepared["structuredContent"]["state"], "QUEUED")
                    blocked = rpc("tools/call", dict(name="uccb_execute_import", arguments={
                        "plan_digest": "test", "approval_token": "test"}), 5)
                    self.assertEqual(blocked["structuredContent"]["state"], "BLOCKED")
                finally:
                    server.kill()
                    reader.join(timeout=2)

