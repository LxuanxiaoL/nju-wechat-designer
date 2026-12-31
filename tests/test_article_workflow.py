"""Local workflow regressions. No browser, account or network required."""
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import brand
import browser_check as bc
import native
import html_workflow
import hybrid_layout as design
import body_layout


class ArticleTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"blocks": [{"type": "group", "items": ["正文"], "style": {
            "padding": "16px", "backgroundColor": "#ecf7fb", "border": "1px solid #4d62b1"
        }}], "brand": {
            "opening": "https://img.xiumi.us/local-test/head.gif",
            "follow": "https://img.xiumi.us/local-test/tail.gif",
            "credits": {"美编": None, "责编": None, "审核": None},
            "allow_pending": True,
        }}

    def test_json_reuses_brand_once(self):
        with patch.object(brand, "apply_brand", wraps=brand.apply_brand) as assemble:
            data = native.build(self.plan)
            native.proof(data, article=True)
            assemble.assert_called_once()
        self.assertEqual(native.inventory(data)["text"],
                         ["正文", "南大研会", "美编丨待确认", "责编丨待确认", "审核丨待确认"])
        with self.assertRaises(ValueError):
            brand.apply_brand(data["slices"], **self.plan["brand"])

    def test_full_article_cannot_bypass_missing_body_by_adding_brand(self):
        self.plan["blocks"] = ["裸白底正文"]
        with self.assertRaisesRegex(ValueError, "白底缺彩色外框"):
            native.build(self.plan)
        self.plan["layout"] = "standard"
        data = native.build(self.plan)
        native.proof(data, article=True, layout="standard")
        with self.assertRaisesRegex(ValueError, "白底缺彩色外框"):
            native.proof(data)
        self.plan["layout"] = "other"
        with self.assertRaisesRegex(ValueError, "layout"):
            native.build(self.plan)

    def test_concrete_story_modules_keep_text_and_images_editable(self):
        src = "https://img.xiumi.us/local-test/a.jpg"
        parts = [design.profile("01", "姓名", src, ["院系", "年级"], "主题词", "人物自述")]
        for i, key in enumerate(("route", "run", "court")):
            parts.extend([design.sport_heading("0" + str(i + 1), "项目", key),
                          design.frame([design.body("一段原话"), native.picture(src),
                                        design.sport_caption("图注", key)], paper="#fff", rule="#624589"),
                          design.answer("身份", src, ["回答", "补充"], index=i, photo=src, legend="说明")])
        pack = native.pack(parts)
        body_layout.check_native(pack, article=False).require()
        meta = native.inventory(pack)
        self.assertEqual(meta["images"], [src] * 10)
        self.assertEqual(meta["text"].count("回答"), 3)
        self.assertEqual(meta["text"].count("图注"), 3)
        self.assertEqual(meta["text"][:6], ["01", "姓名", "院系", "年级", "主题词", "人物自述"])
        with self.assertRaises(ValueError):
            design.answer("身份", src, "回答", index=1, legend="只有图注")

    def test_html_layout_gate_only_applies_to_requested_design_work(self):
        with TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            old, target = Path(temp) / "正文.html", Path(temp) / "复制.html"
            old.write_text("<p>一条现场说明</p>", encoding="utf8")
            args = [str(old), "--layout", "documentary"]
            self.assertEqual(html_workflow.main([str(old)]), 0)
            self.assertEqual(html_workflow.main(args), 1)
            with self.assertRaisesRegex(ValueError, "白底缺彩色外框"):
                html_workflow.main(args + ["--copy", str(target)])
            self.assertFalse(target.exists())
            old.write_text('<section style="border:1px solid #4d62b1"><p>一条现场说明</p></section>',
                           encoding="utf8")
            self.assertEqual(html_workflow.main(args + ["--copy", str(target)]), 0)
            self.assertEqual(html_workflow.read_article(target)[0], old.read_text(encoding="utf8"))

    def test_omitted_rule_or_manual_label_rejected_before_file_creation(self):
        with TemporaryDirectory() as temp:
            dest = Path(temp) / "proof.html"
            for error in ("left", "right", "handwritten", "wrong-purple"):
                with self.subTest(error=error):
                    data = native.build(self.plan)
                    foot = data["slices"][-1]["col1"]["items"]
                    if error == "handwritten":
                        foot[0] = native.text("南大研会", {"textAlign": "center"})
                    elif error == "wrong-purple":
                        foot[0]["col2"]["items"][0]["txt1"]["style"]["color"] = "#aaaaaa"
                    else:
                        del foot[0]["col1" if error == "left" else "col3"]
                    with self.assertRaisesRegex(ValueError, "apply_brand"):
                        native.write_proof(dest, data, "试排")
                    self.assertFalse(dest.exists())

    def test_fragment_allowed_but_article_needs_brand(self):
        fragment = native.build({"blocks": ["南大研会", "正文"]})
        self.assertIn("正文", native.proof(fragment))
        with self.assertRaisesRegex(ValueError, "apply_brand"):
            native.proof(fragment, article=True)
        with self.assertRaisesRegex(ValueError, "apply_brand"):
            native.proof(native.build({"blocks": ["南大研会", "美编 ｜ 待确认", "审核丨待确认"]}))
        self.plan["brand"].pop("allow_pending")
        with self.assertRaises(ValueError):
            native.build(self.plan)

    def test_html_and_native_use_same_component(self):
        with patch.object(brand, "nameplate", wraps=brand.nameplate) as row:
            markup = brand.nameplate_html()
            native.build(self.plan)
            self.assertEqual(row.call_count, 2)
        self.assertEqual(markup.count("border-color:#ebd089"), 2)
        self.assertEqual(markup.count("南大研会"), 1)
        self.assertNotIn("<script", markup)


class BrowserTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name).resolve() / "source.html"
        self.source.write_text('<html><head><title>测试</title></head><body>'
                               '<div id="js_content"><p>看本地正文</p><script>bad()</script></div>'
                               '</body></html>', encoding="utf8")

    def run_local(self, *options):
        args = ["browser_check.py", str(self.source), "--local-preview", *options]
        with patch.object(sys, "argv", args), patch.object(bc.shutil, "which",
                side_effect=AssertionError("日常排版无需寻找 Node 或浏览器")), \
                patch.object(bc.subprocess, "run", side_effect=AssertionError("不应启动外部程序")), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return bc.main()

    def test_in_app_never_selects_or_installs_external_browser(self):
        for platform in ("darwin", "win32", "linux"):
            self.assertEqual(bc.browser_recipe(platform), ("iab", []))
            # Only simulate the target of our launcher. Keep the host stdlib on its real OS.
            with patch.object(bc, "sys", SimpleNamespace(platform=platform, argv=[])):
                self.assertEqual(self.run_local(), 0)
        saved = self.source.with_name("preview.html").read_text(encoding="utf8")
        self.assertIn("看本地正文", saved)
        self.assertIn("script-src 'none'", saved)
        self.assertNotIn("bad()", saved)
        self.assertEqual(len(list(self.source.parent.glob("preview*.html"))), 1)

    def test_in_app_serve_reuses_isolated_one_shot_helper(self):
        with patch.object(bc.html_input, "serve_once") as serve:
            self.assertEqual(self.run_local("--serve"), 0)
            serve.assert_called_once()
            page = serve.call_args.args[0]
            self.assertIn(b"script-src 'none'", page)
            self.assertNotIn(b"bad()", page)
        self.assertFalse(self.source.with_name("preview.html").exists())

    def test_no_overwrite_or_silent_automation(self):
        old = self.source.with_name("preview.html")
        old.write_text("先前的文件", encoding="utf8")
        dest = bc.prepare_in_app(self.source)
        self.assertNotEqual(old, dest)
        self.assertEqual(old.read_text(encoding="utf8"), "先前的文件")
        with self.assertRaises(SystemExit):
            self.run_local("--rounds", "2")
        self.assertNotEqual(bc.browser_recipe("darwin", automation=True)[0], "edge")
        self.assertEqual(bc.browser_recipe("darwin", dual=True)[0], "safari")


if __name__ == "__main__":
    unittest.main()
