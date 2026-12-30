"""Offline tests. The real installation and the GitHub repository are never modified."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

SOURCE = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(SOURCE / "scripts"))
import update_skill as u

REV = "a" * 40


def archive(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.comment = REV.encode()
        for name, content in files.items():
            z.writestr(f"{u.NAME}-{REV}/{u.PREFIX}{name}", content)
    return buf.getvalue()


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def baseline(files):
    return json.dumps({k: u.digest(v) for k, v in files.items() if k != u.BASELINE}).encode()


class TestUpdate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.new = {n: (SOURCE / n).read_bytes() for n in json.loads((SOURCE / u.BASELINE).read_bytes())}
        cls.new[u.BASELINE] = (SOURCE / u.BASELINE).read_bytes()
        cls.payload = archive(cls.new)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name) / "排版 测试"
        self.root = home / "skills" / u.NAME
        self.state = home / "cache" / u.NAME / "installed.json"
        old = dict(self.new)
        old["SKILL.md"] = b"old revision"
        old["references/native.md"] = b"old instructions"
        old["references/old.md"] = b"retired"
        del old["references/gallery.md"]
        old[u.BASELINE] = baseline(old)
        for name, data in old.items():
            file = self.root / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        self.custom = self.root / "references/my-notes.txt"
        self.custom.write_bytes(b"keep")
        self.start = snapshot(self.root)

    def simulate(self, *, payload=None, check=False):
        wire = self.payload if payload is None else payload
        with patch.object(u, "head", return_value=REV), patch.object(u, "fetch", return_value=wire):
            return u.update(self.root, self.state, check=check)

    def test_release_record(self):
        self.assertEqual(json.loads(self.new[u.BASELINE]), json.loads(baseline(self.new)))

    def test_dry_run_upgrade_and_unchanged_branch(self):
        self.assertEqual(self.simulate(check=True)[0], "有更新")
        self.assertEqual(self.start, snapshot(self.root))
        self.assertFalse(self.state.exists())
        self.assertEqual(self.simulate()[0], "已更新")
        self.assertEqual(snapshot(self.root), {**self.new, "references/my-notes.txt": b"keep"})
        with patch.object(u, "head", return_value=REV), patch.object(u, "fetch") as download:
            self.assertEqual(u.update(self.root, self.state)[0], "已是最新版")
            download.assert_not_called()

    def test_custom_edits(self):
        other = self.root / "references/brand.md"
        other.write_bytes(b"local unrelated edit")
        self.assertEqual(self.simulate()[0], "已更新")
        self.assertEqual(other.read_bytes(), b"local unrelated edit")

    def test_modified_file_blocks_whole_upgrade(self):
        (self.root / "SKILL.md").write_bytes(b"my edits")
        before = snapshot(self.root)
        with self.assertRaisesRegex(u.UpdateError, "SKILL.md"):
            self.simulate()
        self.assertEqual(before, snapshot(self.root))
        self.assertFalse(self.state.exists())

    def test_rollback(self):
        real = u.replace_file

        def interrupted(path, data):
            if path == self.state:
                raise PermissionError("simulated")
            real(path, data)

        with patch.object(u, "replace_file", side_effect=interrupted), self.assertRaises(PermissionError):
            self.simulate()
        self.assertEqual(self.start, snapshot(self.root))
        self.assertFalse(self.state.exists())

    def test_malformed_or_wrong_archive(self):
        with self.assertRaises(u.UpdateError):
            u.read_package(self.payload, "b" * 40)
        with self.assertRaises(u.UpdateError):
            self.simulate(payload=archive({"scripts/../../escape": b"bad"}))
        with self.assertRaises(u.UpdateError):
            self.simulate(payload=archive({"SKILL.md": b"empty"}))
        self.assertEqual(self.start, snapshot(self.root))

    def test_failed_selfcheck(self):
        bad = dict(self.new)
        bad["scripts/selfcheck.py"] = b"raise SystemExit(1)"
        bad[u.BASELINE] = baseline(bad)
        with self.assertRaisesRegex(u.UpdateError, "自检"):
            self.simulate(payload=archive(bad))
        self.assertEqual(self.start, snapshot(self.root))
        self.assertFalse(self.state.exists())

    def test_offline(self):
        with patch.object(u, "fetch", side_effect=TimeoutError()), self.assertRaises(TimeoutError):
            u.update(self.root, self.state)
        self.assertEqual(self.start, snapshot(self.root))
        self.assertFalse(self.state.exists())

    def test_only_main_branch(self):
        refs = b"0000" + b"b" * 40 + b" refs/heads/main-extra\n003f" + REV.encode() + b" refs/heads/main\n0000"
        with patch.object(u, "fetch", return_value=refs):
            self.assertEqual(u.head(), REV)


if __name__ == "__main__":
    unittest.main()
