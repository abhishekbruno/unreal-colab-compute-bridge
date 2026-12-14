"""Durable recovery for one approved editor-only preview adjustment."""
from pathlib import Path

from starter.protocol import canonical
from uccb.ledger import Ledger
from uccb.validation import read_json

# Only a verified editor adapter can map this setting to an editor viewport.
PROFILES = {"balanced": 80, "low": 65}


class Preview:
    def __init__(self, journal: Path, editor):
        self.journal = journal
        self.editor = editor

    def apply(self, *, identity, profile):
        if self.editor.identity() != identity or not identity:
            raise ValueError("Editor identity changed")
        if self.journal.exists():
            raise ValueError("Restore the previous adjustment first")
        target = PROFILES[profile]
        original = self.editor.preview_percent()
        if type(original) not in (float, int) or not 1 <= original <= 200:
            raise ValueError("Editor value could not be read")
        before = {"identity": identity, "original": original, "target": target}
        Ledger.publish(self.journal, canonical(before))
        if self.editor.identity() != identity or self.editor.preview_percent() != original:
            raise ValueError("Editor changed before apply")
        self.editor.set_preview_percent(target)
        if self.editor.preview_percent() != target:
            raise RuntimeError("Could not verify preview adjustment")
        return before

    def restore(self, *, identity):
        saved = read_json(self.journal.read_bytes())
        if not identity or saved["identity"] != identity or self.editor.identity() != identity:
            raise ValueError("Journal belongs to another editor")
        current = self.editor.preview_percent()
        if current not in (saved["target"], saved["original"]):
            raise ValueError("The operator changed preview quality after the adjustment")
        if current != saved["original"]:
            self.editor.set_preview_percent(saved["original"])
        if self.editor.preview_percent() != saved["original"]:
            raise RuntimeError("Could not verify the restored value")
        self.journal.unlink()
        return saved["original"]
