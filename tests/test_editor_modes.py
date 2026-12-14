from pathlib import Path
import tempfile
import unittest

from uccb.editor_modes import EditorModes, MODES


class EditorModeTests(unittest.TestCase):
    def test_all_modes_restore_and_only_construction_renders_on_demand(self):
        class Editor:
            def __init__(self):
                self.settings = {"realtime": True, "viewport_percent": 92, "effects_quality": 4}
                self.invalidations = 0
                self.fail_key = None

            def identity(self):
                return "editor-one"

            def read(self, key):
                return self.settings[key]

            def write(self, key, value):
                if key == self.fail_key:
                    raise RuntimeError("Injected mode write failure")
                self.settings[key] = value

            def invalidate_viewport(self):
                self.invalidations += 1

        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            editor = Editor()
            before = editor.settings.copy()
            journal = Path(temporary) / "mode.json"
            for name, target in MODES.items():
                controller = EditorModes(journal, editor)
                controller.enter(name, "editor-one")
                self.assertEqual(editor.settings, target)
                if name == "construction":
                    controller.render_once("editor-one")
                    self.assertEqual(editor.invalidations, 1)
                else:
                    with self.assertRaises(ValueError):
                        controller.render_once("editor-one")
                with self.assertRaises(ValueError):
                    controller.restore("editor-two")
                EditorModes(journal, editor).restore("editor-one")
                self.assertEqual(editor.settings, before)
            editor.fail_key = "effects_quality"
            with self.assertRaisesRegex(RuntimeError, "Injected mode write failure"):
                controller.enter("construction", "editor-one")
            self.assertEqual(editor.settings, before)
            self.assertFalse(journal.exists())
