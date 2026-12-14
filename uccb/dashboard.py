"""Read-only localhost Control Center for UCCB's existing ledger and telemetry."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from statistics import fmean
from threading import BoundedSemaphore, Lock
import time

from uccb.capture import cpu_times, cpu_utilization, ram
from uccb.ledger import Ledger
from uccb.residency_report import summarize as summarize_residency
from uccb.vram import telemetry

STATIC = Path(__file__).with_name("dashboard_static")
ROUTES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css")}


def benchmark_snapshot(path):
    """Expose only selected historical metrics from a local PerformanceLab receipt."""
    if path is None:
        return []
    with path.open("rb") as stream:
        payload = stream.read(2_000_001)
    if len(payload) > 2_000_000:
        raise ValueError("PerformanceLab receipt exceeds two megabytes")
    report = json.loads(payload)
    trials = []
    baseline_end = None
    for trial in report["trials"][:12]:
        profile = trial["profile"]
        if profile not in {"baseline", "eco", "balanced", "adaptive", "restored", "memory_saving",
                           "screen_percentage_only", "shadows_only", "effects_only"}:
            continue
        samples = [sample["local"] for sample in trial["memory"]
                   if sample["local"]["source"] == "DXGI local segment, calling process"]
        memory = [sample["used_bytes"] / 1024**2 for sample in samples]
        pressure = [100 * sample["used_bytes"] / sample["budget_bytes"]
                    for sample in samples if sample.get("budget_bytes", 0) > 0]
        final = memory[-1] if memory else None
        if profile == "baseline":
            baseline_end = final
        delta = final - baseline_end if None not in (final, baseline_end) else None
        stats = trial["slate_tick_statistics"] or {}
        trials.append(dict(profile=profile, cycle=trial.get("cycle", 1),
                           peak_mib=max(memory) if memory else None,
                           average_mib=fmean(memory) if memory else None, final_mib=final,
                           peak_budget_percent=max(pressure) if pressure else None,
                           final_delta_mib=delta,
                           slate_tick_hz=stats.get("fps_average"), presented_fps=None))
    return trials


class Dashboard:
    def __init__(self, root, interval=1, benchmark=None, resource_log=None):
        self.database = root.resolve() / "ledger.sqlite3"
        self.interval = interval
        self.lock = Lock()
        self.serial = 0
        self.next_sample = 0
        self.previous_cpu = None
        self.benchmark = benchmark_snapshot(benchmark)
        self.residency = {}
        if resource_log is not None:
            with resource_log.open(encoding="utf-8-sig", errors="replace") as stream:
                self.residency = {mode: report["resident_kib"] for mode, report in summarize_residency(stream).items()}

    def ledger_snapshot(self):
        if not self.database.is_file():
            return {"available": False, "jobs": [], "events": []}
        with closing(sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
            db.row_factory = sqlite3.Row
            jobs = []
            for row in db.execute("""
                SELECT a.* FROM attempts a WHERE a.attempt = (
                    SELECT MAX(b.attempt) FROM attempts b WHERE b.job_id = a.job_id
                ) ORDER BY a.rowid DESC LIMIT 50
            """):
                attempt = Ledger.describe(row)
                result = attempt["result"] or {}
                jobs.append(dict(id=attempt["job_id"], attempt=attempt["attempt"],
                                 recipe=attempt["spec"]["recipe"], backend=attempt["spec"]["backend"],
                                 state=attempt["state"], files=sorted(result.get("files", {})),
                                 percent=None))
            events = [dict(row) for row in db.execute(
                "SELECT utc, job_id, attempt, event FROM events ORDER BY rowid DESC LIMIT 50")]
        return {"available": True, "jobs": jobs, "events": events}

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            if now >= self.next_sample:
                gpu = telemetry()
                current_cpu = cpu_times()
                try:
                    memory = ram()
                except OSError:
                    memory = None
                try:
                    ledger = self.ledger_snapshot()
                except (sqlite3.Error, ValueError, KeyError):
                    ledger = {"available": False, "jobs": [], "events": []}
                payload = dict(
                    sampled_utc=datetime.now(timezone.utc).isoformat(),
                    interval_seconds=self.interval, gpu=gpu, ram=memory, ledger=ledger,
                    cpu_percent=cpu_utilization(self.previous_cpu, current_cpu),
                    unreal=None, colab=None, benchmark=self.benchmark, residency=self.residency,
                )
                self.previous_cpu = current_cpu
                self.serial += 1
                self.encoded = json.dumps(payload, allow_nan=False).encode()
                self.next_sample = max(now + self.interval, time.monotonic())
            return self.serial, self.encoded


class Handler(BaseHTTPRequestHandler):
    def address_allowed(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        return host in {f"127.0.0.1:{port}", f"localhost:{port}"} and self.headers.get(
            "Origin", f"http://{host}") == f"http://{host}"

    def security_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")

    def do_GET(self):
        if not self.address_allowed():
            self.send_error(403)
        elif self.path == "/events":
            self.stream()
        elif self.path in ROUTES:
            name, content_type = ROUTES[self.path]
            body = (STATIC / name).read_bytes()
            self.send_response(200)
            self.security_headers()
            self.send_header("Content-Type", f"{content_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def stream(self):
        if not self.server.streams.acquire(blocking=False):
            self.send_error(503)
            return
        try:
            self.connection.settimeout(5)
            self.send_response(200)
            self.security_headers()
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            while True:
                serial, data = self.server.dashboard.snapshot()
                self.wfile.write(f"id: {serial}\ndata: ".encode() + data + b"\n\n")
                self.wfile.flush()
                time.sleep(self.server.dashboard.interval)
        except OSError:
            pass
        finally:
            self.server.streams.release()

    def log_message(self, *_args):
        pass


def serve(root, port, interval, benchmark=None, resource_log=None):
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.dashboard = Dashboard(root, interval, benchmark, resource_log)
        server.streams = BoundedSemaphore(4)
        print(f"UCCB Control Center: http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--interval", type=float, default=1)
    parser.add_argument("--benchmark", type=Path, help="Optional historical PerformanceLab JSON receipt")
    parser.add_argument("--resource-log", type=Path, help="Optional PerformanceLab texture diagnostics log")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535 or not 1 <= args.interval <= 10:
        parser.error("Use a valid port and a 1–10 second sampling interval")
    serve(args.root, args.port, args.interval, args.benchmark, args.resource_log)


if __name__ == "__main__":
    main()
