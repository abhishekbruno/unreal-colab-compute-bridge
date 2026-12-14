"""Validate operator-attested browser sessions without storing Google credentials."""
import argparse
import getpass
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from uccb.ledger import Ledger

SIGN_IN = "https://colab.research.google.com/"
SIGN_OUT = "https://accounts.google.com/Logout"
PAUSE_REASONS = ("disconnected", "allowance_exhausted", "signed_out")


class Accounts:
    def __init__(self, ledger):
        self.ledger = ledger
        with ledger.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS profiles (
                alias TEXT PRIMARY KEY, browser_profile TEXT UNIQUE NOT NULL,
                observed_utc TEXT, units REAL, blocked INTEGER NOT NULL DEFAULT 0)""")
            db.execute("""CREATE TABLE IF NOT EXISTS sessions (
                job_id TEXT NOT NULL, attempt INTEGER NOT NULL,
                alias TEXT NOT NULL, reason TEXT,
                PRIMARY KEY(job_id, attempt))""")

    def register(self, alias, browser_profile):
        for value in (alias, browser_profile):
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", value):
                raise ValueError("Use opaque profile labels containing only letters, digits, dashes and underscores")
        with self.ledger.transaction() as db:
            db.execute("INSERT INTO profiles(alias, browser_profile) VALUES (?, ?)", (alias, browser_profile))

    def observe(self, alias, *, signed_in, units=None):
        if type(signed_in) is not bool:
            raise ValueError("Explicit sign-in observation required")
        if units is not None and (not signed_in or type(units) not in (float, int)
                                  or not math.isfinite(units) or units < 0):
            raise ValueError("Invalid compute-unit observation")
        with self.ledger.transaction() as db:
            stamp = datetime.now(timezone.utc).isoformat() if signed_in else None
            changed = db.execute(
                "UPDATE profiles SET observed_utc=?, units=?, blocked=COALESCE(?, blocked) WHERE alias=?",
                (stamp, units, None if units is None else int(units == 0), alias),
            ).rowcount
            if not changed:
                raise KeyError("Unknown profile")
            if not signed_in or units == 0:
                reason = "signed_out" if not signed_in else "allowance_exhausted"
                pending = db.execute("SELECT job_id, attempt FROM sessions WHERE alias=? AND reason IS NULL",
                                     (alias,)).fetchall()
                for session in pending:
                    row = self.ledger.latest(db, session["job_id"])
                    if row["attempt"] == session["attempt"] and row["state"] == "QUEUED":
                        self.pause_row(db, row, alias, reason)

    def list_profiles(self):
        with self.ledger.transaction() as db:
            return [dict(row) for row in db.execute("SELECT * FROM profiles ORDER BY alias")]

    def select_for_job(self, alias, job_id):
        with self.ledger.transaction() as db:
            profile = db.execute("SELECT * FROM profiles WHERE alias=?", (alias,)).fetchone()
            if not profile or not profile["observed_utc"] or profile["blocked"]:
                raise ValueError("Require an observed signed-in profile with available allocation")
            observed = datetime.fromisoformat(profile["observed_utc"])
            if (datetime.now(timezone.utc) - observed).total_seconds() > 900:
                raise ValueError("Browser observation expired")
            row = self.ledger.latest(db, job_id)
            if row["state"] != "QUEUED":
                raise ValueError("Attempt is not queued")
            owner = db.execute("SELECT alias FROM sessions WHERE job_id=? LIMIT 1", (job_id,)).fetchone()
            if owner and owner["alias"] != alias:
                raise ValueError("Job is bound to its original profile. Local CPU recovery is available.")
            active = db.execute("""SELECT 1 FROM sessions s JOIN attempts a USING(job_id, attempt)
                                   WHERE a.state='QUEUED' LIMIT 1""").fetchone()
            if active:
                raise ValueError("Finish or pause the active cloud attempt")
            db.execute("INSERT INTO sessions VALUES (?, ?, ?, NULL)", (job_id, row["attempt"], alias))
            return self.ledger.describe(row)

    def pause_row(self, db, row, alias, reason):
        db.execute("UPDATE sessions SET reason=? WHERE job_id=? AND attempt=? AND alias=?",
                   (reason, row["job_id"], row["attempt"], alias))
        if reason == "allowance_exhausted":
            db.execute("UPDATE profiles SET blocked=1, units=0 WHERE alias=?", (alias,))
        return self.ledger.transition(db, row, "PAUSED")

    def pause(self, alias, job_id, reason):
        if reason not in PAUSE_REASONS:
            raise ValueError("Unsupported pause reason")
        with self.ledger.transaction() as db:
            row = self.ledger.latest(db, job_id)
            session = db.execute("SELECT alias FROM sessions WHERE job_id=? AND attempt=?",
                                 (job_id, row["attempt"])).fetchone()
            if not session or session["alias"] != alias or row["state"] != "QUEUED":
                raise ValueError("No active attempt for this profile")
            return self.pause_row(db, row, alias, reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    register = sub.add_parser("register")
    register.add_argument("alias")
    register.add_argument("browser_profile")
    for action in ("login", "logout", "select", "pause"):
        command = sub.add_parser(action)
        command.add_argument("alias")
        if action in ("select", "pause"):
            command.add_argument("job_id")
        if action == "pause":
            command.add_argument("reason", choices=PAUSE_REASONS)
        if action == "login":
            command.add_argument("--units", type=float)
    args = parser.parse_args()
    if args.action != "list":
        import sys
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            parser.error("Account actions require an operator terminal")
    ledger = Ledger(args.root)
    accounts = Accounts(ledger)
    if args.action == "list":
        print(json.dumps(accounts.list_profiles(), indent=2))
        return
    if args.action in ("login", "logout"):
        profile = next((p for p in accounts.list_profiles() if p["alias"] == args.alias), None)
        if profile is None:
            parser.error("Unknown account profile")
        url = SIGN_IN if args.action == "login" else SIGN_OUT
        print(f"Open {url} in dedicated browser profile {profile['browser_profile']}.")
        print("Complete the Google flow yourself. Enter no credentials here.")
    if getpass.getpass("Type CONFIRM to record this operator action: ") != "CONFIRM":
        parser.exit(1, "No action recorded.\n")
    if args.action == "register":
        accounts.register(args.alias, args.browser_profile)
    elif args.action in ("login", "logout"):
        accounts.observe(args.alias, signed_in=args.action == "login", units=getattr(args, "units", None))
    elif args.action == "select":
        print(ledger.materialize(accounts.select_for_job(args.alias, args.job_id)))
    else:
        accounts.pause(args.alias, args.job_id, args.reason)


if __name__ == "__main__":
    main()

