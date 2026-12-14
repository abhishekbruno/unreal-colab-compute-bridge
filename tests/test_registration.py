import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from uccb.register import edit


class RegistrationTests(unittest.TestCase):
    def test_add_preserves_and_rollback_removes_only_uccb(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            config = Path(temporary) / "config.json"
            existing = {"mcpServers": {"unreal": {"command": "existing"}}, "other": True}
            config.write_text(json.dumps(existing))
            with patch("uccb.register.entry", return_value={"command": "local"}):
                self.assertTrue(edit(config)["changed"])
                saved = json.loads(config.read_bytes())
                self.assertEqual(saved["mcpServers"]["unreal"], existing["mcpServers"]["unreal"])
                self.assertFalse(edit(config)["changed"])
                saved["mcpServers"]["another"] = {"command": "separate"}
                config.write_text(json.dumps(saved))
                edit(config, remove=True)
                existing["mcpServers"]["another"] = saved["mcpServers"]["another"]
                self.assertEqual(json.loads(config.read_bytes()), existing)

    def test_does_not_replace_existing_uccb(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            config = Path(temporary) / "config.json"
            config.write_text('{"mcpServers":{"uccb":{"command":"existing"}}}')
            original = config.read_bytes()
            with patch("uccb.register.entry", return_value={"command": "local"}):
                with self.assertRaises(ValueError):
                    edit(config)
            self.assertEqual(config.read_bytes(), original)
