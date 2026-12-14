"""Build a finite worker cell and accept small archives from notebook output."""
import base64
import binascii
import re
from pathlib import Path

from starter.protocol import sha
from uccb.validation import read_json

MAX_INLINE_BYTES = 64 * 1024
CHUNK_SIZE = 1024
HEADER = re.compile(r"UCCB-ZIP ([1-9][0-9]{0,5}) ([a-f0-9]{64})")
CHUNK = re.compile(r"UCCB-CHUNK (0|[1-9][0-9]{0,2}) ([A-Za-z0-9+/=]{1,1024})")


def create_cell(ledger, job_id, *, allow_cuda=False):
    attempt = ledger.status(job_id)[-1]
    if attempt["state"] != "QUEUED":
        raise ValueError("Only a queued attempt can produce a worker cell")
    if attempt["spec"]["backend"] == "cuda" and allow_cuda is not True:
        raise ValueError("Confirm the approved CUDA runtime before preparing this cell")
    job = read_json(ledger.materialize(attempt).read_bytes())
    root = Path(__file__).resolve().parents[1]
    protocol = (root / "starter/protocol.py").read_text(encoding="utf-8")
    worker = (root / "starter/worker.py").read_text(encoding="utf-8")
    start = worker.index("try:")
    worker = worker[:start] + worker[worker.index("\n\ndef png", start):]
    return protocol + "\n" + worker + f"""
import base64
import tempfile

with tempfile.TemporaryDirectory() as scratch:
    target = Path(scratch) / "result.zip"
    run_job({job!r}, target)
    if target.stat().st_size <= {MAX_INLINE_BYTES}:
        archive = target.read_bytes()
        encoded = base64.b64encode(archive).decode("ascii")
        print(f"UCCB-ZIP {{len(archive)}} {{sha(archive)}}")
        for index, offset in enumerate(range(0, len(encoded), {CHUNK_SIZE})):
            print(f"UCCB-CHUNK {{index}} {{encoded[offset:offset + {CHUNK_SIZE}]}}")
    else:
        from google.colab import files
        # Keep the archive available while the browser retrieves the download.
        download = Path(tempfile.mkdtemp(prefix="uccb-download-")) / target.name
        target.rename(download)
        files.download(str(download))
"""


def accept_frames(ledger, job_id, output):
    if len(output) > MAX_INLINE_BYTES * 2:
        raise ValueError("Inline output exceeds the transfer limit")
    lines = output.strip().splitlines()
    header = HEADER.fullmatch(lines[0]) if lines else None
    if header is None:
        raise ValueError("Missing UCCB archive header")
    size, digest = int(header[1]), header[2]
    if size > MAX_INLINE_BYTES:
        raise ValueError("Inline archive exceeds the transfer limit")
    chunks = []
    remaining = 4 * ((size + 2) // 3)
    for index, line in enumerate(lines[1:]):
        chunk = CHUNK.fullmatch(line)
        length = min(remaining, CHUNK_SIZE)
        if not chunk or int(chunk[1]) != index or len(chunk[2]) != length:
            raise ValueError("Unexpected UCCB archive chunk")
        chunks.append(chunk[2])
        remaining -= length
    if remaining:
        raise ValueError("Inline archive is incomplete")
    try:
        archive = base64.b64decode("".join(chunks), validate=True)
    except binascii.Error as error:
        raise ValueError("Invalid inline archive encoding") from error
    if len(archive) != size or sha(archive) != digest:
        raise ValueError("Inline archive integrity check failed")
    if ledger.status(job_id)[-1]["state"] != "QUEUED":
        raise ValueError("Only a queued attempt can accept an archive")
    inbox = ledger.root / "inbox"
    inbox.mkdir(exist_ok=True)
    if inbox.is_symlink() or inbox.resolve().parent != ledger.root:
        raise ValueError("Invalid inbox path")
    filename = f"{digest}.zip"
    ledger.publish(inbox / filename, archive)
    return ledger.stage(job_id, filename)
