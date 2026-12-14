from pathlib import Path
import sqlite3
import tempfile
import unittest

from uccb.accounts import Accounts
from uccb.ledger import Ledger

SPEC = dict(recipe="terrain", size=505, seed=1, backend="cuda")


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ledger = Ledger(Path(self.temp.name))
        self.accounts = Accounts(self.ledger)
        self.accounts.register("work", "profile_one")
        self.accounts.register("personal", "profile_two")
        self.job = self.ledger.prepare(SPEC)["job_id"]

    def test_requires_browser_attestation_and_isolates_profile_labels(self):
        with self.assertRaises(ValueError):
            self.accounts.select_for_job("work", self.job)
        with self.assertRaises(ValueError):
            self.accounts.register("user@example.com", "other")
        with self.assertRaises(sqlite3.IntegrityError):
            self.accounts.register("third", "profile_one")
        with self.assertRaises(ValueError):
            self.accounts.observe("work", signed_in=False, units=2)
        self.accounts.observe("work", signed_in=True, units=9)
        self.accounts.select_for_job("work", self.job)
        self.accounts.observe("personal", signed_in=True, units=7)
        with self.assertRaises(ValueError):
            self.accounts.pause("personal", self.job, "disconnected")
        self.accounts.observe("personal", signed_in=False)
        self.assertEqual(self.ledger.status(self.job)[-1]["state"], "QUEUED")

    def test_persist_pause_and_cpu_retry_without_account_rotation(self):
        self.accounts.observe("work", signed_in=True)
        self.accounts.select_for_job("work", self.job)
        self.accounts.pause("work", self.job, "allowance_exhausted")
        recovered = Accounts(Ledger(self.ledger.root))
        self.assertEqual(self.ledger.status(self.job)[-1]["state"], "PAUSED")
        retry = self.ledger.retry(self.job, cpu=True)
        self.assertEqual(retry["spec"]["backend"], "cpu")
        recovered.observe("personal", signed_in=True, units=10)
        with self.assertRaises(ValueError):
            recovered.select_for_job("personal", self.job)
        with self.assertRaises(ValueError):
            recovered.select_for_job("work", self.job)

    def test_sign_out_pauses_owner_job(self):
        self.accounts.observe("work", signed_in=True)
        self.accounts.select_for_job("work", self.job)
        self.accounts.observe("work", signed_in=False)
        self.assertEqual(self.ledger.status(self.job)[0]["state"], "PAUSED")
