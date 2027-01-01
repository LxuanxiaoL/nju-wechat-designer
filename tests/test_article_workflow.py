"""Local workflow regressions. No browser, account or network required."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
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
import xiumi_check
import html_workflow
import body_layout


class ArticleTests(unittest.TestCase):
    def setUp(self):
        self.plan = {"title": "活动标题", "blocks": [
            {"type": "picture", "src": "https://img.xiumi.us/local-test/cover-with-title.png"},
            {"type": "paragraph", "lines": "前言", "box": {
                "padding": "0 20px 16px", "backgroundColor": "#dbe7ef"}},
            {"type": "group", "items": ["正文"],
             "box": {"padding": "16px 4%", "backgroundColor": "#dbe7ef"}, "style": {
            "padding": "16px", "backgroundColor": "#ecf7fb", "border": "1px solid #4d62b1"
        }}], "brand": {
            "opening": "https://img.xiumi.us/local-test/head.gif",
            "follow": "https://img.xiumi.us/local-test/tail.gif",
            "credits": {"美编": None, "责编": None, "审核": None},
            "allow_pending": True,
        }}

    def test_xiumi_check_prevents_silent_local_fallback(self):
        data = native.build(self.plan)
        with TemporaryDirectory() as temp:
            dest, record = Path(temp) / "proof.html", Path(temp) / "check.json"
            with self.assertRaisesRegex(ValueError, "开工检查"):
                native.write_proof(dest, data, "本期", article=True)
            with self.assertRaisesRegex(ValueError, "开工检查"):
                native.write_proof(dest, data, "本期")
            self.assertFalse(dest.exists())
            observed = {"title": "本期", "tool": "mock browser", "host": "xiumi.us",
                        "workspace": "我的图文 添加新的图文", "editor": "画布", "save": "保存"}
            for change in [{"workspace": "我的图文"}, {"workspace": "扫码登录"}, {"editor": "只读画布"},
                           {"host": "v.xiumius.cn"}, {"tool": "未发现浏览器"}, {"save": "保存失败"},
                           {"title": "上期"}, {"save": "登录后保存"}, {"token": "unwanted"}]:
                record.write_text(json.dumps({**observed, **change}), encoding="utf8")
                with self.subTest(change=change), self.assertRaises(ValueError):
                    xiumi_check.require(record, "本期")
            record.write_text(json.dumps(observed), encoding="utf8")
            native.write_proof(dest, data, "本期", article=True, preflight=record)
            rendered = dest.read_text(encoding="utf8")
            self.assertIn("南大研会", rendered)
            self.assertNotIn("mock browser", rendered)

    def test_article_cli_checks_before_building(self):
        with TemporaryDirectory() as temp, redirect_stderr(io.StringIO()):
            plan, dest = Path(temp) / "plan.json", Path(temp) / "proof.html"
            plan.write_text(json.dumps(self.plan), encoding="utf8")
            with patch.object(sys, "argv", ["native.py", str(plan), "--article", "-o", str(dest)]), \
                    patch.object(native, "build", side_effect=AssertionError("not ready")), self.assertRaises(SystemExit):
                native.main()
            self.assertFalse(dest.exists())

    def test_json_reuses_brand_once(self):
        with patch.object(brand, "apply_brand", wraps=brand.apply_brand) as assemble:
            data = native.build(self.plan)
            native.proof(data, article=True)
            assemble.assert_called_once()
        self.assertEqual(native.inventory(data)["text"],
                         ["前言", "正文", "南大研会", "美编丨待确认", "责编丨待确认", "审核丨待确认"])
        with self.assertRaises(ValueError):
            brand.apply_brand(data["slices"], **self.plan["brand"])

    def test_aesthetic_findings_remain_visible_but_do_not_block_articles(self):
        self.plan["blocks"] = ["裸白底正文"]
        for layout, note in (("documentary", "白底缺彩色外框"), ("standard", "标准模版正文缺文本框")):
            self.plan["layout"] = layout
            with redirect_stderr(io.StringIO()) as stream:
                data = native.build(self.plan)
            self.assertIn(note, stream.getvalue())
            self.assertIn("无须清零", stream.getvalue())
            self.assertIn(note, native.proof(data, layout=layout))
            self.assertNotIn("无须清零", json.dumps(data, ensure_ascii=False))
            self.assertIn("裸白底正文", native.inventory(data)["text"])
        self.plan["blocks"] = [{"type": "standard_panel", "items": ["标准模版正文"]}]
        data = native.build(self.plan)
        native.proof(data, article=True, layout="standard")
        self.assertIn("首段前缺可辨认的文内标题封面", native.proof(data))
        self.plan["layout"] = "other"
        with self.assertRaisesRegex(ValueError, "layout"):
            native.build(self.plan)

    def test_different_compositions_keep_the_same_material_editable(self):
        src = "https://img.xiumi.us/local-test/a.jpg"
        stack = native.wrap([native.text("一段原话"), native.picture(src),
                             native.text("图注", {"fontSize": "12px"})],
                            {"backgroundColor": "#fff", "border": "2px solid #624589"})
        columns = native.row([[native.text("一段原话")],
                              [native.picture(src), native.text("图注", {"fontSize": "12px"})]],
                             [{"width": "55%", "backgroundColor": "#dbecef", "padding": "12px"},
                              {"width": "45%", "backgroundColor": "#fdebd6"}])
        for part in (stack, columns):
            with self.subTest(structure=part["_comp"]["tplId"]):
                pack = native.pack([part])
                report = body_layout.check_native(pack, article=False).require()
                self.assertEqual((report.frames, report.captions), (1, 1))
                meta = native.inventory(pack)
                self.assertEqual(meta["images"], [src])
                self.assertEqual(meta["text"], ["一段原话", "图注"])

    def test_layout_findings_do_not_block_copy_or_change_the_source(self):
        with TemporaryDirectory() as temp, redirect_stdout(io.StringIO()) as out:
            old, target = Path(temp) / "正文.html", Path(temp) / "复制.html"
            old.write_text("<p>一条现场说明</p>", encoding="utf8")
            args = [str(old), "--layout", "documentary"]
            self.assertEqual(html_workflow.main([str(old)]), 0)
            self.assertEqual(html_workflow.main(args), 0)
            copy, report = Path(temp) / "白底.html", Path(temp) / "report.json"
            self.assertEqual(html_workflow.main(args + ["--copy", str(copy), "--report", str(report)]), 0)
            findings = json.loads(report.read_text("utf8"))
            self.assertIn("白底缺彩色外框", findings["bodyLayout"]["issues"])
            self.assertIn("无须清零", findings["layoutGuidance"])
            self.assertEqual(html_workflow.read_article(copy)[0], old.read_text("utf8"))
            self.assertIn("白底缺彩色外框", out.getvalue())
            with patch.object(sys, "argv", ["body_layout.py", str(old)]):
                self.assertEqual(body_layout.main(), 0)
            old.write_text('<section style="border:1px solid #4d62b1"><p>一条现场说明</p></section>',
                           encoding="utf8")
            candidate = Path(temp) / "candidate.html"
            self.assertEqual(html_workflow.main(args + ["--optimize", str(candidate)]), 0)
            self.assertIn("框外缺", out.getvalue())
            self.assertIn("一条现场说明", candidate.read_text("utf8"))
            old.write_text('<img src="https://mmbiz.qpic.cn/example.png" alt="活动主题">'
                           '<section style="padding:12px 4%;background:#dbe7ef">'
                           '<section style="padding:15px;border:1px solid #4d62b1;background:#fff">'
                           '<p style="text-indent:2em">一条现场说明</p></section></section>', encoding="utf8")
            self.assertEqual(html_workflow.main(args + ["--copy", str(target)]), 0)
            self.assertEqual(html_workflow.read_article(target)[0], old.read_text(encoding="utf8"))

    def test_advisory_layout_does_not_disable_safe_html_export_checks(self):
        with TemporaryDirectory() as temp, redirect_stdout(io.StringIO()):
            src, out = Path(temp) / "source.html", Path(temp) / "copy.html"
            for fragment in ('<p>正文</p><script>void 0</script>',
                             '<p><a href="https://example.org/?pass_ticket=example">正文</a></p>'):
                src.write_text(fragment, "utf8")
                with self.assertRaisesRegex(ValueError, "会话参数|脚本"):
                    html_workflow.main([str(src), "--layout", "documentary", "--copy", str(out)])
                self.assertFalse(out.exists())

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
