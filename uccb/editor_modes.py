"""Reversible, session-bound settings for an editor mode adapter."""
from starter.protocol import canonical
from uccb.ledger import Ledger
from uccb.validation import read_json

MODES = {
    "construction": {"realtime": False, "viewport_percent": 65, "effects_quality": 1},
    "preview": {"realtime": True, "viewport_percent": 80, "effects_quality": 2},
    "playtest": {"realtime": True, "viewport_percent": 100, "effects_quality": 3},
}


class EditorModes:
    def __init__(self, journal, editor):
        self.journal = journal
        self.editor = editor

    def check_identity(self, expected):
        if not expected or self.editor.identity() != expected:
            raise ValueError("Editor session identity changed")

    def enter(self, mode, identity):
        self.check_identity(identity)
        if self.journal.exists():
            raise ValueError("Restore the prior mode before applying another")
        target = MODES[mode]
        before = {key: self.editor.read(key) for key in target}
        if (type(before["realtime"]) is not bool
                or type(before["viewport_percent"]) not in (int, float)
                or not 1 <= before["viewport_percent"] <= 200
                or type(before["effects_quality"]) is not int
                or not 0 <= before["effects_quality"] <= 4):
            raise ValueError("Editor reported invalid setting values")
        Ledger.publish(self.journal, canonical(dict(identity=identity, mode=mode,
                                                    original=before, target=target)))
        try:
            for key, value in target.items():
                self.check_identity(identity)
                if self.editor.read(key) != before[key]:
                    raise ValueError("Viewport settings changed before application")
                self.editor.write(key, value)
                if self.editor.read(key) != value:
                    raise RuntimeError("Could not verify editor setting")
        except Exception:
            try:
                self.restore(identity)
            except Exception as error:
                raise RuntimeError("Mode application failed and the recovery journal was retained") from error
            raise

    def render_once(self, identity):
        saved = read_json(self.journal.read_bytes())
        self.check_identity(identity)
        if saved["identity"] != identity or saved["mode"] != "construction":
            raise ValueError("Render on demand requires construction mode in this session")
        if self.editor.read("realtime") is not False:
            raise ValueError("Realtime state changed")
        self.editor.invalidate_viewport()

    def restore(self, identity):
        saved = read_json(self.journal.read_bytes())
        self.check_identity(identity)
        if saved["identity"] != identity:
            raise ValueError("Settings journal belongs to a different editor session")
        before, target = saved["original"], saved["target"]
        for key in before:
            if self.editor.read(key) not in (before[key], target[key]):
                raise ValueError("Viewport setting was changed outside UCCB")
        for key, value in before.items():
            self.check_identity(identity)
            if self.editor.read(key) not in (value, target[key]):
                raise ValueError("Viewport setting was changed outside UCCB")
            if self.editor.read(key) != value:
                self.editor.write(key, value)
            if self.editor.read(key) != value:
                raise RuntimeError("Could not verify restored editor setting")
        self.journal.unlink()
