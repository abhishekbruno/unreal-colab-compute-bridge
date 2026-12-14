"""Immutable attempt manifests and transactional local job state."""
import os
import re
import sqlite3
import uuid
from contextlib import closing, contextmanager
from pathlib import Path

from starter.protocol import canonical, sha, validate_spec
from uccb.validation import read_json, read_result


class Ledger:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "ledger.sqlite3"
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS attempts (
                job_id TEXT NOT NULL, attempt INTEGER NOT NULL,
                worker_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL,
                manifest BLOB NOT NULL, result BLOB,
                PRIMARY KEY(job_id, attempt))""")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                utc TEXT DEFAULT CURRENT_TIMESTAMP, job_id TEXT,
                attempt INTEGER, event TEXT)""")

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.db, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")
            yield db

    def status(self, job_id):
        if not isinstance(job_id, str) or not re.fullmatch("[a-f0-9]{32}", job_id):
            raise ValueError("Invalid job ID")
        with closing(sqlite3.connect(self.db, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT * FROM attempts WHERE job_id=? ORDER BY attempt", (job_id,))
            result = [self.describe(row) for row in rows]
        if not result:
            raise KeyError("Unknown job")
        return result

    @staticmethod
    def describe(row):
        manifest = read_json(row["manifest"])
        return dict(job_id=row["job_id"], attempt=row["attempt"], worker_id=row["worker_id"],
                    state=row["state"], spec=manifest["spec"], recipe_version=2,
                    input_sha256=sha(canonical(manifest["spec"])),
                    result=read_json(row["result"]) if row["result"] else None)

    def insert(self, db, job_id, attempt, spec):
        worker_id = uuid.uuid4().hex
        manifest = dict(version=1, job_id=worker_id, spec=validate_spec(spec))
        db.execute("INSERT INTO attempts VALUES (?, ?, ?, 'QUEUED', ?, NULL)",
                   (job_id, attempt, worker_id, canonical(manifest)))
        db.execute("INSERT INTO events(job_id, attempt, event) VALUES (?, ?, 'QUEUED')", (job_id, attempt))
        return self.describe(self.latest(db, job_id))

    def prepare(self, spec):
        with self.transaction() as db:
            return self.insert(db, uuid.uuid4().hex, 1, spec)

    @staticmethod
    def latest(db, job_id):
        row = db.execute("SELECT * FROM attempts WHERE job_id=? ORDER BY attempt DESC LIMIT 1",
                         (job_id,)).fetchone()
        if row is None:
            raise KeyError("Unknown job")
        return row

    def retry(self, job_id, cpu=False):
        with self.transaction() as db:
            row = self.latest(db, job_id)
            if row["state"] not in ("PAUSED", "CANCELLED"):
                raise ValueError("Pause or cancel the current attempt first")
            spec = read_json(row["manifest"])["spec"]
            if cpu:
                spec["backend"] = "cpu"
            return self.insert(db, job_id, row["attempt"] + 1, spec)

    def transition(self, db, row, state, result=None):
        key = row["job_id"], row["attempt"]
        db.execute("UPDATE attempts SET state=?, result=? WHERE job_id=? AND attempt=?",
                   (state, canonical(result) if result else None, *key))
        db.execute("INSERT INTO events(job_id, attempt, event) VALUES (?, ?, ?)", (*key, state))
        return self.describe(self.latest(db, row["job_id"]))

    def cancel(self, job_id, paused=False):
        with self.transaction() as db:
            row = self.latest(db, job_id)
            if row["state"] != "QUEUED":
                raise ValueError("Only a queued attempt can be paused or cancelled")
            return self.transition(db, row, "PAUSED" if paused else "CANCELLED")

    def materialize(self, attempt):
        with closing(sqlite3.connect(self.db, timeout=5)) as db:
            row = db.execute("SELECT manifest FROM attempts WHERE job_id=? AND attempt=?",
                             (attempt["job_id"], attempt["attempt"])).fetchone()
        job = read_json(row[0])
        folder = self.root / "queue" / job["job_id"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "job.json"
        data = canonical(job)
        self.publish(path, data)
        return path

    @staticmethod
    def publish(path, data):
        scratch = path.with_name(f".{uuid.uuid4().hex}.partial")
        try:
            with scratch.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                if os.name == "nt":
                    scratch.rename(path)
                else:
                    os.link(scratch, path)
            except FileExistsError:
                if path.is_symlink() or path.read_bytes() != data:
                    raise
        finally:
            scratch.unlink(missing_ok=True)

    def stage(self, job_id, result_path, *, recover=False):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,72}\.zip", result_path):
            raise ValueError("Use a ZIP filename in the dedicated inbox")
        inbox = self.root / "inbox"
        source = inbox / result_path
        if inbox.is_symlink() or source.is_symlink() or source.resolve().parent != inbox:
            raise ValueError("Invalid inbox path")
        with self.transaction() as db:
            row = self.latest(db, job_id)
            expected_state = "PAUSED" if recover else "QUEUED"
            if row["state"] != expected_state:
                raise ValueError("Attempt state does not permit staging")
            manifest, payload, digest = read_result(source, read_json(row["manifest"]))
            dest = self.root / "staging" / row["worker_id"] / digest
            dest.mkdir(parents=True, exist_ok=True)
            for name, data in payload.items():
                self.publish(dest / name, data)
            self.publish(dest / "manifest.json", canonical(manifest))
            evidence = {"archive_sha256": digest, "files": manifest["files"],
                        "backend": manifest["backend"], "gpu": manifest["gpu"],
                        "seconds": manifest["seconds"],
                        "peak_torch_allocated_bytes": manifest["peak_torch_allocated_bytes"]}
            return self.transition(db, row, "VERIFIED", evidence)


