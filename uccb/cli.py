"""Local control and explicit CPU recovery."""
import uuid
import argparse
import json
from pathlib import Path
import subprocess
import sys

from uccb.ledger import Ledger
from uccb.validation import read_json


def run_cpu(ledger, attempt):
    if attempt["state"] != "QUEUED" or attempt["spec"]["backend"] != "cpu":
        raise ValueError("An explicit queued CPU attempt is required")
    if (ledger.root / "ledger.sqlite3").is_symlink():
        raise ValueError("Use a dedicated data root")
    path = ledger.materialize(attempt)
    inbox = ledger.root / "inbox"
    inbox.mkdir(exist_ok=True)
    if inbox.resolve() != inbox:
        raise ValueError("Invalid inbox")
    name = f"cpu_{attempt['worker_id']}.zip"
    result = inbox / name
    if not result.exists():
        scratch = inbox / f".{uuid.uuid4().hex}.partial"
        try:
            subprocess.run([sys.executable, "-B", "-m", "uccb.run_worker", str(path), str(scratch)],
                           cwd=Path(__file__).resolve().parents[1], timeout=120, check=True)
            with scratch.open("rb") as stream:
                Ledger.publish(result, stream.read())
        finally:
            scratch.unlink(missing_ok=True)
    return ledger.stage(attempt["job_id"], name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("prepare").add_argument("spec", type=Path)
    for name in ("status", "pause", "cancel", "retry", "retry-cpu", "run-cpu", "stage", "recover-result"):
        cmd = sub.add_parser(name)
        cmd.add_argument("job_id")
        if name in ("stage", "recover-result"):
            cmd.add_argument("zip_name")
    args = parser.parse_args()
    ledger = Ledger(args.root)
    if args.action == "prepare":
        spec = read_json(args.spec.read_bytes())
        result = ledger.prepare(spec)
        result["job_path"] = str(ledger.materialize(result))
    elif args.action == "status":
        result = ledger.status(args.job_id)
    elif args.action in ("pause", "cancel"):
        result = ledger.cancel(args.job_id, paused=args.action == "pause")
    elif args.action in ("retry", "retry-cpu"):
        result = ledger.retry(args.job_id, cpu=args.action == "retry-cpu")
        result["job_path"] = str(ledger.materialize(result))
    elif args.action == "run-cpu":
        result = run_cpu(ledger, ledger.status(args.job_id)[-1])
    else:
        result = ledger.stage(args.job_id, args.zip_name, recover=args.action == "recover-result")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

