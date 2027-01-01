"""Local checks for independent headings and shared text/image columns."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import body_layout as audit
import native
import page_review
import standard_layout as std

IMG = "https://img.xiumi.us/local-test/"
BRAND = dict(opening=IMG + "open.gif", follow=IMG + "follow.gif",
             credits={"美编": None, "责编": None, "审核": None}, allow_pending=True)
PARA = '<p style="text-indent:2em">正文</p>'
PHOTO = '<img src="local.png" style="width:100%">'
FRAME = '<section style="border:1px solid #6a005f;background:white">{}</section>'
COLUMN = '<section style="width:90%;margin:0 auto">{}</section>'


def inspect(html):
    return audit.check_html(html, layout="standard", article=True)


class ContentFrameTests(unittest.TestCase):
    def test_independent_title_and_multi_paragraph_body(self):
        title = '<h2 style="border-right:2px solid purple;border-bottom:1px solid purple">议程</h2>'
        text = COLUMN.format(PARA + PHOTO + PARA)
        self.assertEqual(inspect(title + FRAME.format(text)).require().frames, 1)
        for markup in (title + PARA * 3, FRAME.format(text).replace("white", "rgba(106,0,95,.05)"),
                       FRAME.format("<h2>章节标题</h2>" + text),
                       "<h2>第一节</h2>" + FRAME.format(text)):
            with self.subTest(markup=markup):
                self.assertTrue(inspect(markup).issues)

    def test_open_signs_use_manual_review_without_forcing_a_second_box(self):
        body = FRAME.format(COLUMN.format(PARA))
        text = '<h2 style="font-family:system-ui">议程</h2>'
        for sign in ('<section><hr>' + text + '<hr></section>',
                     '<section><img src="left.png">' + text + '<img src="right.png"></section>',
                     '<section style="background:linear-gradient(white,purple)">' + text + '</section>',
                     '<section style="border-bottom:4px solid purple">' + text + '</section>'):
            with self.subTest(sign=sign):
                report = inspect(sign + body).require()
                self.assertIn("核对第 1 段小标题", report.summary())
                self.assertEqual(report.frames, 1)
        for bare in (text + body, '<section>' + text + body + PHOTO + '</section>',
                     '<section style="background:purple">' + text + body + '</section>'):
            self.assertIn("标准模版小标题缺独立题签框", inspect(bare).issues)

    def test_heading_role_keeps_the_editable_system_font_and_reports_local_art(self):
        title = {"type": "text", "role": "heading", "lines": "议程",
                 "style": {"fontSize": "15px", "fontFamily": "system-ui"}}
        for layout in ("creative", "documentary"):
            with self.subTest(layout=layout):
                block = {"type": "group", "style": {"backgroundColor": "#d8e1dc", "border":"1px solid #445a55", "padding": "15px"},
                         "items": [title, {"type": "paragraph", "lines": "活动正文"}]}
                plan = {"layout": layout, "blocks": [block]}
                paper = native.build(plan)
                report = audit.check_native(paper, layout=layout, article=False).require()
                self.assertIn("核对第 1 段小标题", report.summary())
                self.assertIn("议程", native.inventory(paper)["text"])
                node = paper["slices"][0]["col1"]["items"][0]["txt1"]
                self.assertEqual(node["style"]["fontFamily"], "system-ui")
                self.assertIn('data-role="heading"', node["text"])
                block["items"][0] = dict(title, box={"backgroundColor": "#acbdaf", "padding": "3px 8px"})
                paper = native.build(plan)
                self.assertNotIn("核对第 1 段小标题", audit.check_native(
                    paper, layout=layout, article=False).require().summary())
        with self.assertRaisesRegex(ValueError, "role"):
            native.build({"blocks": [dict(title, role="body")]})

    def test_custom_editable_title_and_frame_variants(self):
        custom = {"type": "standard_heading", "lines": "03\n本篇题签",
                  "box": {"borderTop": "1px solid purple", "borderRight": "2px solid purple"},
                  "style": {"letterSpacing": "3px"}}
        for variant in ("paper", "offset", "line"):
            plan = {"layout": "standard", "brand": BRAND, "news": True, "blocks": [
                {"type": "standard_lead", "crest": IMG + "strip.png", "items": ["本篇导语"]},
                custom, {"type": "standard_panel", "variant": variant, "items": [
                    "正文一", {"type": "picture", "src": IMG + "sample.png"},
                    {"type": "caption", "lines": "现场图"}, "正文二"]}]}
            paper = native.build(plan)
            report = audit.check_native(paper, layout="standard", news=True).require()
            self.assertEqual(report.frames, 2)
            sign, panel = paper["slices"][2:4]
            self.assertEqual(sign["col1"]["items"][0]["txt1"]["style"]["letterSpacing"], "3px")
            self.assertEqual(panel["col1"]["style"]["backgroundColor"], "#FFFFFF")
            column = panel["col1"]["items"][0]["col1"]
            self.assertEqual(column["style"]["width"], "90%")
            self.assertEqual(column["items"][1]["img1"]["style"]["width"], "100%")
            self.assertEqual(native.inventory(paper)["text"][1:3], ["03", "本篇题签"])
        for other in ("documentary", "creative"):
            with self.assertRaisesRegex(ValueError, "标准模版"):
                native.build({"layout": other, "blocks": [custom]})
        with self.assertRaises(ValueError):
            std.panel([std.body("文字")], "tint")

    def test_title_alignment_moves_sign_with_type_and_allows_wide_card(self):
        for align in ("left", "center"):
            sign = {"type": "standard_heading", "lines": "原稿中的章节\n第二行标题", "align": align,
                    "box": {"width": "90%", "backgroundColor": "#6A005F", "padding": "14px 16px"},
                    "style": {"color":"#fff", "textAlign": "center" if align == "left" else "left"}}
            plan = {"layout": "standard", "news": True, "blocks": [
                sign, {"type": "standard_panel", "items": ["正文"]}]}
            paper = native.build(plan)
            audit.check_native(paper, layout="standard", news=True, article=False).require()
            frame = paper["slices"][0]
            self.assertEqual(frame["_comp"]["style"]["justifyContent"],
                             "flex-start" if align == "left" else "center")
            col = frame["col1"]
            self.assertEqual(col["style"]["width"], "90%")
            self.assertEqual(col["style"]["marginLeft"], "5%" if align == "left" else "auto")
            self.assertEqual(col["style"]["height"], "auto")
            self.assertEqual(col["items"][0]["txt1"]["style"]["textAlign"], align)
            self.assertEqual(col["items"][0]["txt1"]["style"]["textIndent"], "0")
            self.assertEqual(native.inventory(paper)["text"], ["原稿中的章节", "第二行标题", "正文"])
        self.assertEqual(std.heading("简讯")["_comp"]["style"]["justifyContent"], "center")
        self.assertEqual(std.heading("简讯", style={"textAlign":"left"})["col1"]["style"]["marginLeft"], "5%")
        inset = std.heading("简讯", align="left", box={"border":"1px solid purple","marginLeft":"0"})
        self.assertEqual(inset["col1"]["style"]["marginLeft"], "0")
        with self.assertRaisesRegex(ValueError, "align"):
            native.build({"layout":"standard","blocks":[{**sign, "align":"side"}]})

    def test_wide_sign_can_include_a_label_and_keep_editable_heading(self):
        card = {"type":"group", "style":{"backgroundColor":"#234542", "padding":"15px", "width":"90%"},
                "box":{"justifyContent":"center"}, "items":[
                    {"type":"text", "role":"label", "lines":"02 · 12.11—12.12",
                     "style":{"color":"#ffc373","textAlign":"left","fontSize":"12px"}},
                    {"type":"text", "role":"heading", "lines":"主题活动",
                     "style":{"color":"#ffffff","textAlign":"left","fontWeight":"bold"}}]}
        body = {"type":"group", "box":{"backgroundColor":"#c4dbce","padding":"14px 3%"},
                "style":{"border":"1px solid #234542","backgroundColor":"white","padding":"10px 0"},
                "items":[{"type":"content","items":[{"type":"paragraph","lines":"活动正文"}]}]}
        for layout in ("documentary", "creative"):
            paper = native.build({"layout":layout, "blocks":[card, body]})
            report = audit.check_native(paper, layout=layout, article=False).require()
            self.assertEqual(report.frames, 1)
            self.assertNotIn("核对第 2 段小标题", report.summary())
            self.assertEqual(native.inventory(paper)["text"], ["02 · 12.11—12.12", "主题活动", "活动正文"])
        # A wide title card is not a replacement for the documentary body.
        with redirect_stderr(StringIO()) as stream:
            native.build({"layout":"documentary", "blocks":[card]})
        self.assertIn("缺承载正文", stream.getvalue())

    def test_metadata_is_part_of_the_sign_only_when_grouped_with_a_heading(self):
        label = '<p data-role="label" style="font-size:14px;color:#fff">02 · 时间与地点</p>'
        heading = '<h2 style="text-align:left;color:white">本节标题</h2>'
        sign = '<section style="background:#6a005f;padding:12px">{}</section>'
        body = FRAME.format(COLUMN.format(PARA))
        report = inspect(sign.format(label + heading) + body).require()
        self.assertEqual(report.frames, 1)
        self.assertTrue(inspect(sign.format(label) + body).issues)
        self.assertTrue(inspect(sign.format(label + heading + PARA) + body).issues)
        self.assertTrue(inspect(sign.format(label.replace('role="label"', 'role="body"') + heading) + body).issues)

    def test_no_page_wide_image_cap(self):
        body = FRAME.format(COLUMN.format(PARA + PHOTO))
        inspect(PHOTO + body + PHOTO).require()
        self.assertIn("框内配图超过框内净宽 90%", inspect(FRAME.format(COLUMN.format(PARA) + PHOTO)).issues)
        inspect(body.replace("width:100%", "width:40%")).require()
        self.assertIn("81%", inspect(body.replace("width:100%", "width:90%")).summary())
        for old, new in (("width:90%", "width:100%"), ("width:90%", "width:81%"),
                         ("margin:0 auto", "margin:0")):
            self.assertTrue(inspect(body.replace(old, new)).issues)
        self.assertTrue(inspect(FRAME.format(COLUMN.format(COLUMN.format(PARA)))).issues)
        self.assertTrue(inspect(body.replace("white", "white;width:90%").replace(
            'style="width:90%;margin:0 auto"', 'style="width:100%"')).issues)

    def test_nonstandard_content_does_not_count_outer_mat(self):
        def make(items, layout):
            return native.build({"layout": layout, "brand": BRAND, "blocks": [
                {"type": "picture", "src": IMG + "wide-cover.png"},
                {"type": "group", "box": {"padding": "12px 4%", "backgroundColor": "#eadcdc"},
                 "style": {"padding": "12px 0", "backgroundColor": "#fff", "border": "1px solid teal"},
                 "items": items}]})
        image = {"type": "picture", "src": IMG + "body.png"}
        for kind in ("documentary", "creative"):
            sheet = make([{"type": "content", "items": ["文字", image]}], kind)
            self.assertEqual(sheet["slices"][1]["img1"]["style"]["width"], "100%")
            with redirect_stderr(StringIO()) as stream:
                larger = make([{"type": "content", "items": ["文字"]}, image], kind)
            self.assertIn("框内配图", stream.getvalue())
            self.assertIn(image["src"], native.inventory(larger)["images"])

    def test_measured_width_and_image_limit(self):
        self.assertFalse(page_review.content([(343, 17.15, 17.15)], [(343, 308.7), (343, 102)])[0])
        self.assertTrue(page_review.content([(360, 10, 26)])[0])
        self.assertTrue(page_review.content([(360, 23, 23)])[0])
        self.assertTrue(page_review.content(images=[(360, 347)])[0])
        with redirect_stdout(StringIO()):
            self.assertEqual(page_review.main("--column 360 18 18 --image 360 324".split()), 0)
        with self.assertRaises(ValueError):
            page_review.content([(100, 100, 10)])

    def test_documented_layout_builds(self):
        sample = (ROOT / "references/native.md").read_text("utf8").split("```json")[1].split("```")[0]
        self.assertGreater(len(native.build(json.loads(sample))["slices"]), 0)


if __name__ == "__main__":
    unittest.main()
