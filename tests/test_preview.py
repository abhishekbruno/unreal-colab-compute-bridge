import tempfile
import unittest
from pathlib import Path

from uccb.preview import Preview


class PreviewTests(unittest.TestCase):
    def test_restores_after_controller_restart_and_blocks_session_mismatch(self):
        class Editor:
            value = 95
            session = "first-session"

            def identity(self):
                return self.session

            def preview_percent(self):
                return self.value

            def set_preview_percent(self, value):
                self.value = value

        with tempfile.TemporaryDirectory() as temp:
            editor = Editor()
            journal = Path(temp) / "preview.json"
            Preview(journal, editor).apply(identity="first-session", profile="balanced")
            self.assertEqual(editor.value, 80)
            editor.session = "second-session"
            with self.assertRaises(ValueError):
                Preview(journal, editor).restore(identity="second-session")
            self.assertEqual(editor.value, 80)
            editor.session = "first-session"
            self.assertEqual(Preview(journal, editor).restore(identity="first-session"), 95)
            self.assertEqual(editor.value, 95)
            self.assertFalse(journal.exists())
