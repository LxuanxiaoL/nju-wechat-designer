"""News typography is opt-in. Creative artwork uses independent, advisory sizes."""
import contextlib
from copy import deepcopy
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / 'skills' / 'nju-wechat-designer'
sys.path.insert(0, str(ROOT / 'scripts'))
import body_layout
import brand
import html_workflow
import native
import standard_layout
import typography
import xiumi_bridge


IMG = "https://img.xiumi.us/local-test/"
BRAND = dict(opening=IMG + "head.gif", follow=IMG + "tail.gif",
             credits={"美编": None, "责编": None, "审核": None}, allow_pending=True)
STYLE = dict(fontSize="15px", lineHeight=1.8, letterSpacing="2px", marginTop="8px")
PARA = '<p style="font-size:14px;line-height:2;letter-spacing:1px;margin:0;text-indent:2em">纪实报道</p>'
CAPTION = '<figcaption style="font-size:12px;line-height:24px;letter-spacing:1px;margin:0">现场合影</figcaption>'


def framed(content):
    return '<section style="border:1px solid purple;padding:0 5%">' + content + '</section>'


def plan(layout):
    return dict(title="活动通讯", layout=layout, blocks=[
        dict(type="picture", src=IMG + "cover.png"),
        dict(type="group", style=dict(border="1px solid #df7868", padding="16px", backgroundColor="#fff"),
             box=dict(backgroundColor="#ffe8db", padding="14px", marginTop="18px"),
             items=[dict(type="text", lines="第一节", box={"border": "1px solid purple"}, style={"fontSize": "19px", "fontWeight": "bold"}),
                    dict(type="paragraph", lines="现场记录", style=STYLE),
                    dict(type="caption", lines="现场合影", style=STYLE)])], brand=BRAND)


class TypographyTests(unittest.TestCase):
    def assert_news(self, component, size, indent):
        style = component["txt1"]["style"]
        self.assertEqual((style['fontSize'], style['lineHeight'], style['letterSpacing'],
                          style['marginTop'], style['marginBottom'], style['textIndent']),
                         (f"{size}px", 2, "1px", "0", "0", indent))
        self.assertIn('style="margin:0"', component['txt1']['text'])

    def test_news_and_template_are_independent(self):
        for kind in ("documentary", "standard", "creative"):
            original = plan(kind)
            saved = deepcopy(original)
            normal = native.build(original)
            self.assertEqual(original, saved)
            for child in normal["slices"][2]["col1"]["items"][1:]:
                for key, value in STYLE.items():
                    self.assertEqual(child["txt1"]["style"][key], value)
            if kind == "creative":
                with self.assertRaisesRegex(ValueError, "仅纪实新闻稿"):
                    native.build(dict(original, news=True))
                continue
            paper = native.build(dict(original, news=True))
            self.assertEqual(original, saved)
            group = paper["slices"][2]
            self.assertEqual(group["_comp"]["style"]["marginTop"], "18px")
            self.assertEqual(group["col1"]["style"]["padding"], "16px")
            title, text, caption = group["col1"]["items"]
            self.assertEqual(title["txt1"]["style"], {"fontSize": "19px", "fontWeight": "bold"})
            self.assert_news(text, 14, "2em")
            self.assert_news(caption, 12, "0")
            plate, names, _ = paper["slices"][-1]["col1"]["items"]
            self.assertEqual(plate["col2"]["items"][0]["txt1"]["style"]["fontSize"], "16px")
            self.assert_news(names, 12, "0")
            brand.verify_brand(paper)
            audit = body_layout.check_native(paper, layout=kind, news=True).require()
            self.assertEqual((audit.count, audit.footer, audit.captions), (3, 4, 1))
            names["txt1"]["style"]["fontSize"] = "14px"
            suggestions = xiumi_bridge.validate(paper, "活动通讯", kind, news=True)
            self.assertIn("署名字号", suggestions.summary())
            self.assertEqual(names["txt1"]["style"]["fontSize"], "14px")

    def test_group_row_and_slide_inheritance(self):
        group = dict(type="group", style=dict(textAlign="center"), items=[
            "前言", dict(type="row", columns=[["左栏"], ["右栏"]],
                        columnStyles=[dict(textAlign="justify"), {}]),
            dict(type="slides", pages=[["照片一"], [dict(type="caption", lines="图一")]])])
        paper = native.build(dict(layout="standard", news=True, blocks=[group, "结语"]))
        items = [n for n in native.walk(paper["slices"]) if "txt1" in n]
        self.assertEqual(len(items), 6)
        for part, indent in zip(items, ("0", "2em", "0", "0", "0", "2em")):
            self.assert_news(part, 12 if "图一" in part["txt1"]["text"] else 14, indent)
        self.assert_news(standard_layout.body("摘要", center=True, news=True), 14, "0")

    def test_small_labels_are_not_captions_and_local_margins_are_checked(self):
        for size in ("11px", "15px"):
            label = dict(type="text", lines="场次", style=dict(fontSize=size, textAlign="center", lineHeight=1.5))
            paper = native.build(dict(layout="standard", news=True, blocks=[label, "正文"]))
            self.assertEqual(paper["slices"][0]["txt1"]["style"], label["style"])
            for owner in ("_comp", "txt1"):
                copy = deepcopy(paper)
                copy["slices"][1][owner]["style"]["marginTop"] = "10px"
                with self.assertRaisesRegex(ValueError, "正文段前段后"):
                    body_layout.check_native(copy, layout="standard", article=False, news=True).require()
        mark = '<p data-role="label" style="font-size:15px">题签</p>'
        body_layout.check_html(framed(mark + PARA), layout="standard", article=True, news=True).require()

    def test_preserves_copy_and_frame_insets(self):
        part = native.paragraph("　首段\n\n \n次段 & 图", {"margin": "10px 6px"},
                                {"margin": "4px 5px 9px 8px", "padding": "14px"},
                                link="https://example.com/article", news=True)
        self.assert_news(part, 14, "2em")
        self.assertEqual(native.inventory(native.pack([part]))["text"], ["首段", "次段 & 图"])
        self.assertEqual(part["txt1"]["text"].count("<p "), 2)
        box = part["_comp"]["style"]
        self.assertEqual([box[k] for k in ("marginTop", "marginRight", "marginBottom", "marginLeft", "padding")],
                         ["0", "5px", "0", "8px", "14px"])
        self.assertEqual(part["txt1"]["style"]["marginLeft"], "6px")
        self.assertEqual(native.paragraph("甲\n乙")["txt1"]["text"], "<p>甲</p><p>乙</p>")
        for value in ("false", 1, None):
            with self.assertRaises(ValueError):
                native.build(dict(layout="standard", blocks=["文"], news=value))

    def test_html_inherited_spans_caption_and_credits(self):
        staff = '<section style="font-size:12px;line-height:200%;letter-spacing:1px">' + "".join(
            '<p style="margin:0">{}丨待确认</p>'.format(k) for k in BRAND["credits"]) + "</section>"
        body = ('<h2 style="font-size:22px;border:1px solid purple">小标题</h2>'
                + framed(PARA + CAPTION) + brand.nameplate_html() + staff)
        def inspect(html):
            return body_layout.check_html(html, layout="standard", article=True, news=True)
        self.assertEqual(inspect(body).require().footer, 4)
        for old, new, reason in (
            ("14px", "15px", "正文字号"), ("2;letter", "1.8;letter", "正文行高"),
            ("纪实报道", '<span style="letter-spacing:3px">纪实</span>报道', "正文字距"),
            ('margin:0;text-indent', 'margin:0 5px 9px;text-indent', "正文段前段后"),
            ("12px;line-height:24px", "14px;line-height:24px", "图注字号"),
            ("12px;line-height:200%", "13px;line-height:200%", "署名字号")):
            with self.subTest(property=reason):
                altered = body.replace(old, new, 1)
                with self.assertRaisesRegex(ValueError, reason):
                    inspect(altered).require()
                body_layout.check_html(altered, layout="standard", article=True).require()

    def test_cli_checks_saved_copy_without_a_browser(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            src, saved = (Path(d) / k for k in ("article.html", "saved.html"))
            src.write_text(framed(PARA), "utf8")
            saved.write_text(framed(PARA.replace("14px", "15px")), "utf8")
            args = [str(src), "--layout", "standard", "--news"]
            self.assertEqual(html_workflow.main(args), 0)
            with patch.object(html_workflow, "serve_once") as serve, contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(html_workflow.main(args + ["--saved", str(saved), "--serve"]), 0)
            serve.assert_called_once()
            self.assertIn("无须清零", out.getvalue())
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                html_workflow.main([str(src), "--layout", "creative", "--news"])

    def test_creative_targets_follow_actual_column(self):
        for width, pair in [(360, (42, 36)), (300, (50, 43)), (375, (40, 35)), (320, (47, 41))]:
            targets = typography.image_sizes(1080, width)
            self.assertEqual((targets["body"], targets["caption"]), pair)
            self.assertEqual(targets["credits"], targets["caption"])
            for key, px in targets.items():
                self.assertLessEqual(abs(px * width / 1080 - typography.SIZES[key]), .18)
        for invalid in (0, -1, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                typography.image_sizes(1080, invalid)


if __name__ == "__main__":
    unittest.main()
