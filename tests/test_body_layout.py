"""Offline regression cases for editable body frames and caption backgrounds."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import body_layout as layout
import brand
import native


PHOTO = "https://img.xiumi.us/local-test/"
FRAME = '<section style="background:#fff;border:1px solid #4d62b1"><p>活动安排</p></section>'


class BodyLayoutTests(unittest.TestCase):
    def test_short_editable_copy_can_use_larger_text(self):
        frame = {"border": "1px solid #652684", "backgroundColor": "#fff"}
        for size in ("16px", "18px"):
            with self.subTest(size=size):
                part = native.wrap([native.text("本期正文", {"fontSize": size})], frame)
                report = layout.check_native(native.pack([part]), article=False).require()
                self.assertEqual(report.frames, 1)
                self.assert_rejected(layout.check_html(f'<p style="font-size:{size}">本期正文</p>'), 1)

    def test_a_single_emphasized_heading_still_needs_body_copy(self):
        for style in ("font-weight:700", "font-weight:bold", "text-align:center"):
            with self.subTest(style=style):
                fragment = f'<p style="border:1px solid #654686;font-size:18px;{style}">标题</p>'
                self.assert_rejected(layout.check_html(fragment), 1)

    def test_coloured_preface_and_closing_review_never_hide_mid_story_gap(self):
        preface = '<section style="padding:0 20px"><p>前言</p></section>'
        ending = '<p style="text-align:right">期待与你相遇</p>'
        wrapper = '<section style="background:#f3f7ff">{}</section>'
        report = layout.check_html(wrapper.format(preface + FRAME + ending)).require()
        self.assertTrue(any("开篇" in m for m in report.manual))
        self.assert_rejected(layout.check_html(wrapper.format(FRAME + preface + FRAME)), 2)
        self.assert_rejected(layout.check_html(preface + FRAME + ending), 1, 3)

    def test_match_and_flag_crisp_coloured_inset_and_outer_edges_only(self):
        article = '<section style="background:white;box-shadow:{}"><p>开幕预告</p></section>'
        pair = 'rgb(253,208,73) 2px 2px 0px 0px inset, rgb(253,208,73) 3px 3px 0px 0px'
        r = layout.check_html(article.format(pair)).require()
        self.assertTrue(any("围合" in m for m in r.manual))
        self.assert_rejected(layout.check_html(article.format("2px 2px 4px #ec9900")), 1)
        self.assert_rejected(layout.check_html(article.format(pair.replace("inset", ""))), 1)

    def test_wrapped_department_in_historical_html_credits(self):
        credits = ("<p>南大研会</p><p>供稿丨主办单位</p><p>南京大学研究生会</p>"
                   "<p>美编丨待确认</p><p>责编丨待确认</p>")
        self.assertEqual(layout.check_html(FRAME + credits).require().footer, 5)

    def test_neutral_mat_or_one_coloured_edge_is_not_a_coloured_frame(self):
        for surround in ("padding:10px;background:#dedede", "padding:4px 0;background:#653785",
                         "border:2px solid #777", "border:1px solid #707070;border-top:4px solid #634599"):
            with self.subTest(surround=surround):
                part = '<section style="' + surround + '"><p style="background:#fff">现场</p></section>'
                self.assert_rejected(layout.check_html(FRAME + part), 2)

    def test_multiple_layers_and_coloured_mat(self):
        part = '<div style="background:#773388;padding:6px"><p style="background:white">现场</p></div>'
        layout.check_html(FRAME + part).require()

    def assert_rejected(self, report, *expected):
        self.assertTrue(report.issues)
        if expected:
            self.assertEqual({i for rows in report.issues.values() for i in rows}, set(expected))
        with self.assertRaises(ValueError):
            report.require()

    def test_white_inserts_with_actual_coloured_surrounds(self):
        # W19 and W37 use different widths. I01 uses a semi-transparent violet rule.
        for outer, border in [
            ("#fdf8ec", "border-width:5px 1px 1px;border-color:rgb(185, 23, 24);border-style:solid"),
            ("#f3f7ff", "border:1px solid #4d62b1"),
            ("#faf5ff", "border:1px solid rgba(171, 157, 255, 0.37)"),
        ]:
            with self.subTest(border=border):
                fragment = (f'<section style="background-color:{outer}">'
                            f'<section style="background-color:white;{border}">'
                            '<p><span>文脉</span><strong>相传</strong></p>'
                            '<figure><img><figcaption>师生协作</figcaption></figure>'
                            '</section></section>')
                result = layout.check_html(fragment).require()
                self.assertEqual((result.count, result.captions, result.frames), (2, 1, 1))

    def test_decorations_that_do_not_enclose_the_white_body(self):
        for decoration in ("color:purple", "border-top:5px solid #b91718",
                           "border:1px solid #4d62b1;border-left-width:0",
                           "border:1px solid rgba(77,98,177,0)", "border:1px solid #eee"):
            with self.subTest(decoration=decoration):
                fragment = (f'<section style="background:#feffff;{decoration}">'
                            '<p>赛况简介</p></section>')
                self.assert_rejected(layout.check_html(fragment), 1)

    def test_title_page_wash_and_lead_do_not_substitute_for_body_frames(self):
        self.assert_rejected(layout.check_html(
            '<h2 style="background:#8560af">赛场</h2><p>第一站</p>'), 2)
        self.assert_rejected(layout.check_html(
            '<section style="background:#eaf8ff;padding:16px"><p>第一站</p><p>第二站</p></section>'))
        self.assert_rejected(layout.check_html(FRAME + '<p>赛场纪实</p>'), 2)
        self.assert_rejected(layout.check_html(FRAME + '<p>赛场纪实</p>' + FRAME), 2)

    def test_inner_background_wins_and_multiple_spans_count_once(self):
        fragment = ('<section style="background:#eaf8ff">'
                    '<p style="background:#fff"><strong>本轮</strong><span>积分</span></p>'
                    '<p><span style="background:#ffffff">赛况</span>总结</p></section>')
        result = layout.check_html(fragment)
        self.assertEqual(result.count, 2)
        self.assert_rejected(result, 1, 2)
        self.assertNotIn("赛况", result.summary())

    def test_one_border_around_the_entire_article_cannot_replace_chapter_frames(self):
        shared = ('<section style="border:1px solid #891937">'
                  '<h2>第一站</h2><p>接力</p><h2>第二站</h2><p>飞盘</p></section>')
        self.assert_rejected(layout.check_html(shared))
        separate = ('<section style="background:#eaf8ff;padding:14px">'
                    '<h2>第一站</h2><p>接力</p></section>'
                    '<section style="background:#fff7ed;padding:14px">'
                    '<h2>第二站</h2><p>飞盘</p></section>')
        self.assertEqual(layout.check_html(separate).require().frames, 2)

    def test_missed_caption_in_one_column_is_located(self):
        def photo_column(name):
            return [native.picture(PHOTO + name + ".jpg"),
                    native.text(name, {"fontSize": "12px"})]

        blue = {"backgroundColor": "#fff", "border": "1px solid #4d62b1"}
        intro = native.wrap([native.text("赛事现场")], blue)
        columns = native.row([photo_column("A"), photo_column("B")], [blue, {}])
        paper = native.pack([intro, columns])
        result = layout.check_native(paper, layout="documentary", article=False)
        self.assertEqual((result.count, result.captions), (3, 2))
        self.assert_rejected(result, 3)
        columns["col2"]["style"].update(blue)
        layout.check_native(paper, article=False).require()

    def test_only_terminal_signature_and_credits_are_exempt(self):
        footer = (brand.nameplate_html() + '<p>供稿丨待确认</p><p>美编丨待确认</p>'
                  '<p>责编｜待确认</p><p>审核丨待确认</p>')
        result = layout.check_html(FRAME + footer).require()
        self.assertEqual((result.count, result.footer), (1, 5))
        self.assert_rejected(layout.check_html(FRAME + '<figcaption>赛后合影</figcaption>' + footer), 2)
        self.assert_rejected(layout.check_html('<p>南大研会</p>' + FRAME + footer), 1)

    def test_native_brand_is_verified_before_excluding_it(self):
        heading = native.picture(PHOTO + "cover-with-title.png")
        framed = native.wrap([native.paragraph("赛程")],
                             {"border": "1px solid #df7868", "padding": "16px", "backgroundColor": "#fff"},
                             {"backgroundColor": "#ffe8db", "padding": "14px"})
        parts = brand.apply_brand([heading, framed], PHOTO + "head.gif", PHOTO + "tail.gif",
                                  {"美编": None, "责编": None, "审核": None}, allow_pending=True)
        paper = native.pack(parts)
        result = layout.check_native(paper).require()
        self.assertEqual((result.count, result.footer), (1, 4))
        del parts[-1]["col1"]["items"][0]["col3"]
        with self.assertRaises(ValueError):
            layout.check_native(paper)

    def test_opening_and_closing_art_review_only_for_custom_articles(self):
        image = '<img src="https://img.xiumi.us/local-test/intro.png">'
        for kind in ("creative", "documentary", "standard"):
            for whole in (False, True):
                summary = layout.check_html(image, layout=kind, article=whole).summary()
                with self.subTest(layout=kind, article=whole):
                    expected = whole and kind != "standard"
                    self.assertEqual("首末段" in summary, expected)
                    self.assertEqual("中段背景" in summary, expected)

    def test_standard_exception_and_creative_image_review(self):
        plain = '<p>会议纪要</p>'
        layout.check_html(plain, layout="standard").require()
        for kind in ("documentary", "creative"):
            self.assert_rejected(layout.check_html(plain, layout=kind), 1)
        photo = native.pack([native.picture(PHOTO + "title.png")])
        self.assert_rejected(layout.check_native(photo, article=False))
        self.assertTrue(layout.check_native(photo, article=False, layout="creative").require().manual)
        self.assertTrue(layout.check_html('<svg></svg>', layout="creative").require().manual)


if __name__ == "__main__":
    unittest.main()
