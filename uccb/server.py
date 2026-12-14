"""Separate MCP stdio server. Account credentials and account actions stay outside MCP."""
import argparse
import functools
import inspect
import sqlite3
import zipfile
from pathlib import Path
from typing import Any, Literal
from typing_extensions import TypedDict

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, StrictInt

from starter.protocol import RECIPES
from uccb.ledger import Ledger
from uccb.import_plan import plan_import
from uccb.vram import telemetry


class Parameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    size: StrictInt
    seed: StrictInt
    backend: Literal["cpu", "cuda"]


class Response(TypedDict):
    ok: bool
    state: str
    data: Any
    warnings: list[str]
    error: str | None


class EditorUnavailable(Exception):
    pass


def envelope(ok, state, data=None, error=None):
    return dict(ok=ok, state=state, data=data, warnings=[], error=error)


def build_server(ledger):
    server = MCPServer("uccb")

    def tool(function=None, *, mutable=False):
        if function is None:
            return functools.partial(tool, mutable=mutable)

        @functools.wraps(function)
        def guarded(*args, **kwargs):
            try:
                data = function(*args, **kwargs)
                return envelope(True, data.get("state", "OK") if isinstance(data, dict) else "OK", data)
            except EditorUnavailable:
                return envelope(False, "BLOCKED", error="EDITOR_CAPABILITY_UNVERIFIED")
            except KeyError:
                return envelope(False, "REJECTED", error="NOT_FOUND")
            except (ValueError, zipfile.BadZipFile, RuntimeError, OverflowError):
                return envelope(False, "REJECTED", error="INVALID_INPUT_OR_STATE")
            except (OSError, sqlite3.Error):
                return envelope(False, "FAILED", error="LOCAL_STORAGE_ERROR")

        guarded.__signature__ = inspect.signature(function).replace(return_annotation=Response)
        return server.tool(structured_output=True,
                           annotations=ToolAnnotations(readOnlyHint=not mutable, openWorldHint=False,
                                                       destructiveHint=False))(guarded)

    @tool
    def uccb_status():
        return dict(transport="manual_colab", editor="unverified", remote_status=None)

    @tool
    def uccb_job_status(job_id: str):
        return ledger.status(job_id)

    @tool
    def uccb_list_recipes():
        return {name: dict(sizes=sizes, version=2, backends=["cpu"] if name in ("crate", "heightfield_lods") else ["cpu", "cuda"],
                           model=None, external_inputs=False) for name, sizes in RECIPES.items()}

    @tool
    def uccb_inspect_result(job_id: str, attempt_id: str):
        return next((row["result"] for row in ledger.status(job_id)
                     if row["worker_id"] == attempt_id and row["result"]), None)

    @tool
    def uccb_vram_status():
        return telemetry()

    @tool(mutable=True)
    def uccb_prepare_job(recipe: str, parameters: Parameters, input_refs: list[str],
                         authorization: Literal["local_queue_only"]):
        if input_refs:
            raise ValueError("External inputs are unsupported")
        attempt = ledger.prepare(dict(recipe=recipe, **parameters.model_dump()))
        return dict(attempt, queue_file=str(ledger.materialize(attempt).relative_to(ledger.root)))

    @tool(mutable=True)
    def uccb_stage_result(job_id: str, result_path: str):
        return ledger.stage(job_id, result_path)

    @tool(mutable=True)
    def uccb_cancel_job(job_id: str, authorization: Literal["local_cancel_only"]):
        return ledger.cancel(job_id)

    @tool(mutable=True)
    def uccb_retry_job(job_id: str, authorization: Literal["local_queue_only"]):
        attempt = ledger.retry(job_id)
        return dict(attempt, queue_file=str(ledger.materialize(attempt).relative_to(ledger.root)))

    @tool
    def uccb_export_report(job_id: str):
        return {"attempts": ledger.status(job_id)}

    @tool
    def uccb_plan_import(job_id: str, project_identity: dict[str, str]):
        return plan_import(ledger, job_id, project_identity)

    @tool(mutable=True)
    def uccb_execute_import(plan_digest: str, approval_token: str):
        raise EditorUnavailable

    @tool(mutable=True)
    def uccb_reconcile_import(job_id: str):
        raise EditorUnavailable

    @tool(mutable=True)
    def uccb_apply_preview(profile: str, approval_token: str):
        raise EditorUnavailable

    @tool(mutable=True)
    def uccb_restore_preview(approval_token: str):
        raise EditorUnavailable

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    build_server(Ledger(parser.parse_args().root)).run(transport="stdio")





