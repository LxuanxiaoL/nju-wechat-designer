"""Documentary opening spreads and visible paper margins. Uses no live articles."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import body_layout
import brand
import native
import page_review
import standard_layout


HEAD = '<section style="background:#ede4cd"><img src="cover.png" alt="本期主标题"></section>'
INNER = '<section style="padding:14px;background:#fff;border:1px solid teal"><p style="text-indent:2em">第一段</p></section>'
PAPER = '<section style="background:#ede4cd;padding:16px 4%">{}</section>'


def full(source, layout="documentary"):
    return body_layout.check_html(source, layout=layout, article=True)


class PageReviewTests(unittest.TestCase):
    def test_visible_area_not_line_weight(self):
        for border in ("1px", "6px", "20px"):
            card = INNER.replace("1px", border)
            with self.subTest(border=border):
                with self.assertRaisesRegex(ValueError, "正文框外缺"):
                    full(HEAD + card).require()
                full(HEAD + PAPER.format(card)).require()

    def test_stroke_optional_when_the_surround_is_coloured(self):
        for fill in ("#fff", "#ecf7fb"):
            section = INNER.replace(";border:1px solid teal", "").replace("#fffcf2", fill)
            with self.subTest(fill=fill):
                full(HEAD + PAPER.format(section)).require()
        # A single painted sheet can support a number of separate insets.
        group = '<section style="padding:16px;background:white"><p style="text-indent:2em">现场内容</p></section>'
        report = full(HEAD + PAPER.format(group + '<h2>下一节</h2>' + group)).require()
        self.assertEqual(report.frames, 2)

    def test_inner_and_outer_distances_are_independent(self):
        for spacing in ["15px 0", "10px 0 10px 15px", "0"]:
            with self.subTest(spacing=spacing):
                with self.assertRaisesRegex(ValueError, "框外缺"):
                    full(HEAD + PAPER.replace("16px 4%", spacing).format(INNER)).require()
        with self.assertRaisesRegex(ValueError, "内页缺左右内边距"):
            full(HEAD + PAPER.format(INNER.replace("padding:14px", "padding:16px 0"))).require()
        with self.assertRaisesRegex(ValueError, "框外缺"):
            full(HEAD + PAPER.replace("#ede4cd", "#fff").format(INNER)).require()

    def test_centered_narrow_column_and_decoration_alternatives(self):
        for width in ("90%", "92%", "95%"):
            card = INNER.replace("padding", f"width:{width};margin:0 auto;padding")
            full(HEAD + PAPER.replace("16px 4%", "0").format(card)).require()
        nested = '<section style="width:92%;margin:0 auto">' + INNER + '</section>'
        full(HEAD + PAPER.replace("16px 4%", "0").format(nested)).require()
        white = '<section style="width:92%;margin:0 auto;padding:15px;background:white"><p style="text-indent:2em">内文</p></section>'
        full(HEAD + PAPER.replace("16px 4%", "12px 0").format(white)).require()
        with self.assertRaisesRegex(ValueError, "白底缺彩色外框"):
            full(HEAD + PAPER.replace("16px 4%", "0").format(white)).require()
        gradient = PAPER.replace("#ede4cd", "linear-gradient(red,blue)").format(INNER)
        reviewed = full(HEAD + gradient).require()
        self.assertTrue(any("实图核对" in line for line in reviewed.manual))

    def test_article_title_precedes_prose(self):
        self.assertIn("首段前缺可辨认的文内标题封面", full(PAPER.format(INNER)).issues)
        self.assertIn("首段前缺可辨认的文内标题封面", full(PAPER.format(INNER) + HEAD).issues)
        self.assertIn("首段前缺可辨认的文内标题封面", full(PAPER.format(INNER) + HEAD + PAPER.format(INNER)).issues)
        intro = '<p style="font-size:12px;background:#dbe6fc">栏目名称</p>'
        for bad in (intro + HEAD, "<h1>本期主标题</h1>", '<img src="nju-opening.gif">',
                    '<img data-w="896" data-ratio="0.357143" data-src="logo.gif">',
                    '<img hidden src="cover.png">', '<img src="">', '<img src="a" width="1">'):
            with self.subTest(bad=bad):
                self.assertIn("首段前缺可辨认的文内标题封面", full(bad + PAPER.format(INNER)).issues)
        full(HEAD.replace("img src=", "img data-src=") + PAPER.format(INNER)).require()
        with self.assertRaisesRegex(ValueError, "重复的独立标题"):
            full(HEAD + "<h1>本期主标题</h1>" + PAPER.format(INNER)).require()
        self.assertIn("page_review.py", full(HEAD + PAPER.format(INNER)).require().summary())

    def test_check_flow_does_not_restyle_other_layouts_or_fragments(self):
        body_layout.check_html(INNER).require()
        for layout in ("standard", "creative"):
            result = full(INNER, layout).require()
            self.assertNotIn("page_review.py", result.summary())
        # The creative white-paper rule still applies.
        self.assertIn("白底缺彩色外框", full("<p>原有正文</p>", "creative").issues)
        self.assertIn("标准模版正文缺文本框",
                      full('<p style="text-indent:2em">原有正文</p>', "standard").issues)

    def test_native_image_heading_paper_and_footer(self):
        url = "https://img.xiumi.us/local-test/"
        blocks = [native.picture(url + "cover.png"),
                  native.wrap([native.paragraph("纪实段落")],
                              {"backgroundColor": "#fff", "border": "1px solid #579bef", "padding": "15px"},
                              {"backgroundColor": "#edf4ff", "padding": "12px 4%"})]
        branded = brand.apply_brand(blocks, url + "h.gif", url + "f.gif",
                                    {"美编": None, "责编": None, "审核": None}, allow_pending=True)
        data = native.pack(branded)
        native.proof(data, article=True)
        branded.insert(2, native.text("活动回顾", {"fontSize": "27px", "backgroundColor": "#edf4ff"}))
        self.assertIn("重复的独立标题", native.proof(data, "活动回顾", article=True))
        branded.pop(2)
        branded[-2]["_comp"]["style"]["padding"] = "12px 0"
        self.assertIn("正文框外缺", native.proof(data, article=True))

    def test_preface_may_continue_cover_but_cannot_replace_a_body_panel(self):
        lead = ('<section style="padding:0 20px 15px;background:#ede4cd">'
                '<p style="text-indent:2em">第一段前言</p><p style="text-align:center">第二段前言</p></section>')
        chapter = '<h2 style="background:#ede4cd">第一节</h2>' + PAPER.format(INNER)
        report = full(HEAD + lead + chapter).require()
        self.assertEqual(report.frames, 1)
        self.assertIn("无框前言", report.summary())
        full(HEAD + '<p style="background:#ede4cd;text-indent:2em">没有框的前言。</p>' + chapter).require()
        for bad in (lead, lead.replace("#ede4cd", "#fff") + chapter,
                    chapter + lead + chapter, lead + '<p>没有正文框</p>'):
            with self.subTest(bad=bad):
                self.assertTrue(full(HEAD + bad).issues)

    def test_all_documentary_paragraphs_use_two_em_except_centered(self):
        for layout in ("standard", "documentary"):
            def check(p):
                return full(HEAD + PAPER.format(INNER.replace('<p style="text-indent:2em">第一段</p>', p)), layout)
            with self.subTest(layout=layout):
                check('<p style="text-indent:2em">甲</p><p style="text-align:center">乙</p>').require()
                check('<p style="text-align:center;text-indent:0">乙</p>').require()
                check('<div style="text-indent:2em"><p>甲</p><p>乙</p></div>').require()
                check('<h2 style="border:1px solid purple">小标题</h2>'
                      '<p style="text-indent:2em">甲</p><figcaption>图注</figcaption>').require()
                for bad in ('<p style="text-indent:2em">甲</p><p>乙</p>',
                            '<p style="text-align:center;text-indent:2em">甲</p>',
                            '<p style="text-indent:2.1429em">甲</p>',
                            '<p style="text-indent:2em">　　甲</p>',
                            '<p><span style="text-indent:2em">甲</span></p>'):
                    self.assertTrue(check(bad).issues)
        full(PAPER.format(INNER.replace("text-indent:2em", "")), "creative").require()
        self.assertTrue(full(HEAD, "standard").issues)
        bare = full('<p style="font-weight:700">获奖作品</p><p style="text-indent:2em">介绍。</p>',
                    "standard")
        self.assertIn("标准模版小标题缺独立题签框", bare.issues)
        self.assertIn("标准模版正文缺文本框", bare.issues)

    def test_native_paragraphs_and_inherited_alignment(self):
        for flag in (True, False):
            self.assertEqual(standard_layout.body("甲", report=flag)["txt1"]["style"]["textIndent"], "2em")
            self.assertEqual(standard_layout.body("甲", center=True, report=flag)["txt1"]["style"]["textIndent"], "0")
        p = native.paragraph("　　甲\n乙", {"textAlign": "justify"})["txt1"]
        self.assertEqual((p["text"], p["style"]["textIndent"]), ("<p>甲</p><p>乙</p>", "2em"))
        data = native.build({"layout": "standard", "blocks": [
            "正文", {"type": "group", "style": {"textAlign": "center"}, "items": [
                "居中", {"type": "paragraph", "lines": "左对齐", "style": {"textAlign": "left"}}]},
            {"type": "row", "columns": [["左栏"], ["右栏"]], "columnStyles": [{}, {"textAlign": "center"}]},
            {"type": "slides", "pages": [["甲"], ["乙"]]}]})
        values = [n["txt1"]["style"]["textIndent"] for n in native.walk(data["slices"]) if "txt1" in n]
        self.assertEqual(values, ["2em", "0", "2em", "2em", "0", "2em", "2em"])
        self.assertNotIn("textIndent", native.text("图注")["txt1"]["style"])

    def test_empty_footer_credit_is_not_body_paper(self):
        credits = "<p>南大研会</p><p>美编丨姓名</p><p>责编丨</p><p>审核丨</p>"
        checked = full(HEAD + PAPER.format(INNER) + credits).require()
        self.assertEqual(checked.footer, 4)
        self.assertIn("空缺的署名", checked.summary())

    def test_measured_half_screen_and_both_edges(self):
        f = [(15, 15, 15, 15)]
        for cover in (406, 510, 812):
            self.assertFalse(page_review.review(375, 812, cover, f)[0])
        for cover in (0, 153, 405.99):
            self.assertTrue(page_review.review(375, 812, cover, f)[0])
        self.assertFalse(page_review.review(750, 1624, 812, [(30, 30, 30, 30)])[0])
        self.assertIn("超过一屏", "".join(page_review.review(375, 812, 830, f)[1]))
        for each in [(0, 15, 15, 15), (15, 0, 15, 15), (15, 15, 0, 15), (15, 15, 15, 0)]:
            self.assertTrue(page_review.review(375, 812, 410, f + [each])[0])

    def test_invalid_values_and_unmeasured_body(self):
        for wrong in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                page_review.review(375, wrong, 500, [(11, 11, 15, 15)])
        for wrong in ([], [(15, 15, 20)], [(100, 100, 100, 100)], [(1, 1, float("nan"), 15)]):
            with self.assertRaises(ValueError):
                page_review.review(375, 812, 500, wrong)

    def test_cover_measurements_do_not_certify_the_generated_letters(self):
        with redirect_stdout(io.StringIO()) as stream:
            result = page_review.main("--screen 375 812 --cover 470 --frame 12 12 16 16".split())
        self.assertEqual(result, 0)
        self.assertIn("主标题字形必须生成", stream.getvalue())
        self.assertIn("尽量加入艺术效果", stream.getvalue())
        self.assertIn("清晰易读", stream.getvalue())
        self.assertNotIn("书法", stream.getvalue())
        self.assertIn("尺寸检查不会识别图片里的字体", stream.getvalue())
        with redirect_stdout(io.StringIO()) as stream:
            self.assertEqual(page_review.main(["--column", "300", "15", "15"]), 0)
        self.assertNotIn("主标题字形必须生成", stream.getvalue())

    def test_cli_reproduces_shallow_title_and_edge_to_edge_card(self):
        with redirect_stdout(io.StringIO()) as stream:
            result = page_review.main("--screen 375 812 --cover 153 --frame 0 0 14 14".split())
        self.assertEqual(result, 0)
        for text in ("18.8%", "不足半屏", "406", "双侧可见", "无须清零"):
            self.assertIn(text, stream.getvalue())


if __name__ == "__main__":
    unittest.main()
