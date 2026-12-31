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


HEAD = '<section style="background:#25605c"><img><h1>本期主标题</h1></section>'
INNER = '<section style="padding:14px;background:#fffcf2;border:1px solid teal"><p>第一段</p></section>'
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
        group = '<section style="padding:16px;background:white"><p>现场内容</p></section>'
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
        white = '<section style="width:92%;margin:0 auto;padding:15px;background:white"><p>内文</p></section>'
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
        full(intro + HEAD + PAPER.format(INNER)).require()
        self.assertIn("首段前缺可辨认的文内标题封面",
                      full(HEAD.replace("本期主标题", "01") + PAPER.format(INNER)).issues)
        self.assertIn("page_review.py", full(HEAD + PAPER.format(INNER)).require().summary())

    def test_check_flow_does_not_restyle_other_layouts_or_fragments(self):
        body_layout.check_html(INNER).require()
        for layout in ("standard", "creative"):
            result = full(INNER, layout).require()
            self.assertNotIn("page_review.py", result.summary())
        # The creative white-paper rule still applies.
        self.assertIn("白底缺彩色外框", full("<p>原有正文</p>", "creative").issues)
        full("<p>原有正文</p>", "standard").require()

    def test_native_editable_heading_paper_and_footer(self):
        url = "https://img.xiumi.us/local-test/"
        blocks = [native.picture(url + "scene.png"),
                  native.text("活动回顾", {"fontSize": "27px", "backgroundColor": "#edf4ff"}),
                  native.wrap([native.text("纪实段落")],
                              {"backgroundColor": "#fff", "border": "1px solid #579bef", "padding": "15px"},
                              {"backgroundColor": "#edf4ff", "padding": "12px 4%"})]
        branded = brand.apply_brand(blocks, url + "h.gif", url + "f.gif",
                                    {"美编": None, "责编": None, "审核": None}, allow_pending=True)
        data = native.pack(branded)
        native.proof(data, article=True)
        branded[-2]["_comp"]["style"]["padding"] = "12px 0"
        with self.assertRaisesRegex(ValueError, "正文框外缺"):
            native.proof(data, article=True)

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

    def test_cli_reproduces_shallow_title_and_edge_to_edge_card(self):
        with redirect_stdout(io.StringIO()) as stream:
            result = page_review.main("--screen 375 812 --cover 153 --frame 0 0 14 14".split())
        self.assertEqual(result, 1)
        for text in ("18.8%", "不足半屏", "406", "双侧可见"):
            self.assertIn(text, stream.getvalue())


if __name__ == "__main__":
    unittest.main()
