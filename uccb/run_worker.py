"""Isolated process entry point for a finite worker job."""
import sys
from pathlib import Path

from starter.worker import run_job
from uccb.validation import read_json

if __name__ == "__main__":
    run_job(read_json(Path(sys.argv[1]).read_bytes()), Path(sys.argv[2]))
