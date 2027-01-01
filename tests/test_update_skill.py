"""Offline tests. The real installation and the GitHub repository are never modified."""
from contextlib import redirect_stderr, redirect_stdout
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
import recover_update as recovery
import typography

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

    def test_startup_and_agent_prompt_match_offline_title_rule(self):
        with patch.object(u, "update_with_retry", return_value=("已是最新", REV, [])), \
                patch.object(sys, "argv", ["update_skill.py"]), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(u.main(), 0)
        for rule in (typography.TITLE_RULE, typography.HEADING_RULE, typography.REVIEW_RULE):
            self.assertIn(rule, out.getvalue())
            self.assertIn(rule, self.new["agents/openai.yaml"].decode("utf8"))

    def test_visual_exceptions_need_prior_consent_only_for_agent_discretion(self):
        # Completion of a layout audit does not confer consent to depart from a rule.
        for filename in ("SKILL.md", "references/clients.md", "references/native.md",
                         "references/html-workflow.md", "references/review.md",
                         "references/xiumi-transfer.md", "agents/openai.yaml"):
            with self.subTest(filename=filename):
                guide = self.new[filename].decode("utf8")
                self.assertRegex(guide, r"为满足用户或本期文案的明确要求.{0,32}无需(?:再次)?确认")
                self.assertIn("确有必要", guide)
                self.assertIn("询问", guide)
                self.assertRegex(guide, r"明确同意后(?:再)?实施")
        self.assertIn("获明确同意后再实施", typography.REVIEW_RULE)
        self.assertIn("无需确认", typography.REVIEW_RULE)
        self.assertIn("规则内的设计选择", self.new["SKILL.md"].decode("utf8"))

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
        with redirect_stderr(io.StringIO()) as notice:
            self.assertEqual(self.simulate()[0], "已更新")
            self.assertIn("references/brand.md", notice.getvalue())
            self.assertNotEqual(self.simulate()[0], "已是最新版")
        self.assertEqual(other.read_bytes(), b"local unrelated edit")
        self.assertFalse(u.matches(self.root, self.state, REV))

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

    def test_successful_first_run_does_not_repeat(self):
        with patch.object(u, "installation", return_value=(self.root, self.state)), \
                patch.object(u, "head", return_value=REV) as remote, \
                patch.object(u, "fetch", return_value=self.payload), patch.object(u.time, "sleep") as sleep:
            self.assertEqual(u.update_with_retry()[0], "已更新")
            remote.assert_called_once()
            sleep.assert_not_called()
        self.assertTrue(u.matches(self.root, self.state, REV))

    def test_retry_gets_a_fresh_branch_tip_after_a_failed_download(self):
        with patch.object(u, "installation", return_value=(self.root, self.state)), \
                patch.object(u, "head", side_effect=["b" * 40, REV]) as remote, \
                patch.object(u, "fetch", side_effect=[TimeoutError(), self.payload]) as download, \
                patch.object(u.time, "sleep") as sleep, redirect_stderr(io.StringIO()) as notice:
            status, revision, names = u.update_with_retry()
        self.assertEqual((status, revision), ("已更新", REV))
        self.assertIn("SKILL.md", names)
        self.assertEqual(remote.call_count, 2)
        self.assertEqual([c.args[0].split("/")[-1] for c in download.call_args_list], ["b" * 40, REV])
        sleep.assert_called_once_with(2)
        self.assertIn("1/2", notice.getvalue())
        self.assertTrue(u.matches(self.root, self.state, REV))

    def test_retry_after_rollback(self):
        original = u.replace_file
        failed = False

        def write(path, data):
            nonlocal failed
            if path == self.state and not failed:
                failed = True
                raise PermissionError("transient")
            original(path, data)

        def confirm_rollback(_seconds):
            self.assertEqual(snapshot(self.root), self.start)
            self.assertFalse(self.state.exists())

        with patch.object(u, "installation", return_value=(self.root, self.state)), \
                patch.object(u, "head", return_value=REV), patch.object(u, "fetch", return_value=self.payload), \
                patch.object(u, "replace_file", side_effect=write), \
                patch.object(u.time, "sleep", side_effect=confirm_rollback), redirect_stderr(io.StringIO()):
            self.assertEqual(u.update_with_retry()[0], "已更新")
        self.assertTrue(failed)
        self.assertTrue(u.matches(self.root, self.state, REV))

    def test_cli_twice_offline_then_independent_compare_and_install(self):
        bundle = self.root.parent / "独立下载.zip"
        bundle.write_bytes(self.payload)
        with patch.object(u, "ROOT", self.root), patch.dict(u.os.environ, {"CODEX_HOME": str(self.root.parents[1])}), \
                patch.object(sys, "argv", ["update_skill.py"]), patch.object(u.time, "sleep") as sleep, \
                patch.object(u, "fetch", side_effect=TimeoutError("private detail")) as wire, \
                redirect_stderr(io.StringIO()) as notice, redirect_stdout(io.StringIO()):
            self.assertEqual(u.main(), 1)
            self.assertEqual(wire.call_count, 2)
            sleep.assert_called_once_with(2)
            self.assertIn("独立比对", notice.getvalue())
            self.assertNotIn("private detail", notice.getvalue())
            self.assertNotIn("请使用可用的本地版本继续", notice.getvalue())
            self.assertEqual(recovery.main([REV]), 2)
            self.assertEqual(self.start, snapshot(self.root))
            self.assertFalse(self.state.exists())
            self.assertEqual(recovery.main([REV, "--archive", str(bundle)]), 0)
            self.assertEqual(recovery.main([REV]), 0)
            self.assertEqual(wire.call_count, 2)
            self.assertEqual(snapshot(self.root), {**self.new, "references/my-notes.txt": b"keep"})

    def test_compare_must_detect_missing_file_despite_cached_commit(self):
        self.simulate()
        removed = "references/native.md"
        (self.root / removed).unlink()
        self.assertFalse(u.matches(self.root, self.state, REV))
        self.assertEqual(self.simulate(check=True), ("有更新", REV, [removed]))
        self.assertFalse((self.root / removed).exists())
        self.assertEqual(self.simulate(), ("已更新", REV, [removed]))
        self.assertTrue(u.matches(self.root, self.state, REV))

    def test_read_only_cli_is_not_an_upgrade(self):
        with patch.object(u, "installation", return_value=(self.root, self.state)), \
                patch.object(u, "head", return_value=REV), patch.object(u, "fetch", return_value=self.payload), \
                patch.object(sys, "argv", ["update_skill.py", "--check"]), redirect_stdout(io.StringIO()):
            self.assertEqual(u.main(), 2)
            self.assertEqual(self.start, snapshot(self.root))
            self.assertFalse(self.state.exists())

    def test_recovery_rejects_inconsistent_or_mispinned_archives_and_local_conflict(self):
        bundle = self.root.parent / "recover.zip"
        altered = {**self.new, "references/native.md": b"not in the manifest"}
        with patch.object(u, "installation", return_value=(self.root, self.state)), \
                patch.object(u, "fetch", side_effect=AssertionError("offline only")), \
                redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            bundle.write_bytes(archive(altered))
            self.assertEqual(recovery.main([REV, "--archive", str(bundle)]), 1)
            bundle.write_bytes(self.payload)
            self.assertEqual(recovery.main(["b" * 40, "--archive", str(bundle)]), 1)
            self.assertEqual(recovery.main(["main", "--archive", str(bundle)]), 1)
            self.assertEqual(snapshot(self.root), self.start)
            (self.root / "SKILL.md").write_bytes(b"custom edit")
            before = snapshot(self.root)
            self.assertEqual(recovery.main([REV, "--archive", str(bundle)]), 1)
            self.assertEqual(snapshot(self.root), before)
            self.assertFalse(self.state.exists())

    def test_only_main_branch(self):
        refs = b"0000" + b"b" * 40 + b" refs/heads/main-extra\n003f" + REV.encode() + b" refs/heads/main\n0000"
        with patch.object(u, "fetch", return_value=refs):
            self.assertEqual(u.head(), REV)


if __name__ == "__main__":
    unittest.main()
