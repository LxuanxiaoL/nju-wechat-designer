"""Offline client routing and packaging checks. No real client settings are used."""
from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import install as setup
import update_skill as u


class Clients(unittest.TestCase):
    def test_destinations_and_isolated_state(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"CODEX_HOME": "", "CLAUDE_CONFIG_DIR": ""}):
            home = Path(d).resolve() / "测试 home"
            home.mkdir()
            states = set()
            with patch.object(Path, "home", return_value=home):
                for client, personal, project in [
                    ("codex", ".agents", ".agents"), ("antigravity", ".gemini/config", ".agents"),
                    ("claude-code", ".claude", ".claude"), ("workbuddy", ".workbuddy", ".workbuddy")]:
                    folder = home / client
                    folder.mkdir()
                    for scope, base in [(None, home / personal), (folder, folder / project)]:
                        dest = setup.destination(client, scope)
                        self.assertEqual(dest, base / "skills" / u.NAME)
                        with patch.object(u, "ROOT", dest):
                            states.add(u.installation()[1])
                self.assertEqual(len(states), 8)
                self.assertFalse(any(home.rglob("SKILL.md")))
                with patch.object(u, "ROOT", home / "source" / "skills" / u.NAME):
                    with self.assertRaises(u.UpdateError):
                        u.installation()

    def test_upload_bundle_and_preserve_local_edits(self):
        package = setup.distribution(ROOT)
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "skill.zip"
            setup.make_zip(target, package)
            with zipfile.ZipFile(target) as z:
                self.assertEqual({u.NAME + "/" + f for f in package}, set(z.namelist()))
                self.assertEqual(z.read(u.NAME + "/SKILL.md"), package["SKILL.md"])
            with self.assertRaises(u.UpdateError):
                setup.make_zip(target, package)
            dest = Path(d) / u.NAME
            dest.mkdir()
            (dest / "SKILL.md").write_bytes(b"custom")
            with self.assertRaises(u.UpdateError):
                setup.install(dest, package)
            self.assertEqual((dest / "SKILL.md").read_bytes(), b"custom")
