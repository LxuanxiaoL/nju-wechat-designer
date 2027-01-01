"""Local geometry and link-cue checks. Never visit a linked target."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import body_layout as audit
import motion
import native
import page_review

SRC = "https://img.xiumi.us/test.jpg"
DEST = "https://example.org/article"


def html(source):
    return audit.check_html(source, layout="creative")


def proof(*items):
    return audit.check_media(native.pack(list(items)))


class MediaLayout(unittest.TestCase):
    def test_requested_four_grid_is_local_and_keeps_order(self):
        def row(n):
            return {"type": "row", "layoutSource": "manuscript",
                    "columns": [[{"type": "photo", "src": SRC + str(i), "size": [16, 9]}]
                                for i in (n, n + 1)]}
        rows = [row(1), row(3)]
        draft = native.build({"blocks": rows})
        self.assertEqual(native.inventory(draft)["images"], [SRC + str(i) for i in range(1, 5)])
        self.assertIn("图组 2 按本期明确指定", native.proof(draft))
        self.assertNotIn("layoutSource", json.dumps(draft))
        self.assertNotIn("manuscript", json.dumps(draft))
        extra = row(5)
        del extra["layoutSource"]
        with redirect_stderr(StringIO()) as out:
            mixed = native.build({"blocks": rows + [extra]})
        self.assertIn("图组 3）", out.getvalue())
        self.assertIn("图组 3）", native.proof(mixed))
        for value in ("auto", "template", True):
            with self.assertRaisesRegex(ValueError, "layoutSource"):
                native.build({"blocks": [{**extra, "layoutSource": value}]})

    def test_specified_row_survives_wrapping_without_covering_siblings(self):
        def row(source):
            return native.row([[native.photo(SRC, size=(16, 9))],
                               [native.photo(SRC, size=(4, 3))]], layout_source=source)
        chosen = native.in_section(row("user"), "body")
        report = proof(native.wrap([chosen, row(None)]))
        self.assertIn("图组 1 按本期明确指定", report.summary())
        self.assertEqual(list(report.issues.values()), [[2]])

    def test_html_only_exempts_the_selected_groups(self):
        row = ('<section style="display:flex" data-native-layout-source="user">'
               '<img width="160" height="90"><img width="160" height="90"></section>')
        html_grid = '<div style="display:grid;grid-template-columns:1fr 1fr">' + (
            '<img width="160" height="90">' * 4) + '</div>'
        self.assertTrue(html(row).issues)
        self.assertFalse(audit.check_html(html_grid, layout="creative", specified_groups=[1]).issues)
        report = audit.check_html(row * 3, layout="creative", specified_groups=[1, 2])
        self.assertEqual(list(report.issues.values()), [[3]])
        self.assertTrue(html(row * 2).issues)
        for ids in ([0], [1, 1], [2], [True]):
            with self.assertRaises(ValueError):
                audit.check_html(row, layout="creative", specified_groups=ids)

    def test_measured_grid_does_not_mask_other_rows_or_missing_cues(self):
        pairs = [(160, 90, 160, 90)] * 3
        errors, notes = page_review.interactions(pairs, 1, ["missing"], specified_groups=[1, 2])
        self.assertEqual(len(errors), 2)
        self.assertIn("第 3 组", errors[0])
        self.assertIn("缺点击提示", errors[1])
        self.assertIn("第 2 组按本期", "".join(notes))
        with redirect_stdout(StringIO()):
            self.assertEqual(page_review.main(["--static-pair", "16", "9", "4", "3",
                                               "--specified-group", "1"]), 0)

    def test_static_rows_and_mixed_shapes(self):
        a = native.photo(SRC, size=(1600, 900))
        b = native.picture(SRC, size=(400, 300))
        c = native.picture(SRC, size=(512, 512))
        d = native.photo(SRC, size=(300, 400))
        for cols in ([[a], [b]], [[a], [c], [b]],
                     [[native.paragraph("现场"), a], [native.wrap([b, native.caption("现场图")])]]):
            row = native.row(cols)
            with self.assertRaisesRegex(ValueError, "两张横图禁止静态并排"):
                proof(row).require()
            for layout in audit.LAYOUTS:
                report = audit.check_native(native.pack([row]), layout=layout, article=False)
                self.assertIn("两张横图禁止静态并排", report.summary())
        self.assertFalse(proof(a, b).issues)
        self.assertFalse(proof(native.row([[a], [d], [c]])).issues)
        self.assertFalse(proof(native.row([[a, b], [native.text("文字")]])).issues)

    def test_crop_uses_visible_size_and_dimensions_are_local(self):
        wide = native.crop(SRC, (800, 800), (0, 0, 800, 450))
        tall = native.crop(SRC, (1600, 900), (0, 0, 600, 900))
        photo = native.photo(SRC, size=(1600, 900))
        self.assertTrue(proof(native.row([[wide], [photo]])).issues)
        self.assertFalse(proof(native.row([[tall], [photo]])).issues)
        blob = json.dumps(native.pack([photo]))
        self.assertNotIn("image_size", blob)
        self.assertNotIn("1600", blob)
        self.assertNotIn("data-w", blob)
        self.assertEqual(photo["img1"]["style"], {"width": "100%"})
        for bad in [(0, 80), (True, 1), (float("inf"), 1), (4,), "16:9"]:
            with self.assertRaises(ValueError):
                native.picture(SRC, size=bad)

    def test_plan_and_partial_proof(self):
        photos = [dict(type=t, size=[w, h], src=SRC)
                  for t, w, h in (("picture", 16, 9), ("photo", 4, 3))]
        with redirect_stderr(StringIO()) as out:
            wide = native.build({"blocks": [dict(type="row", columns=[[p] for p in photos])]})
        self.assertIn("静态并排", out.getvalue())
        self.assertEqual(len(native.inventory(wide)["images"]), 2)
        for p in photos:
            p.pop("size")
        sample = native.build({"blocks": [dict(type="row", columns=[[p] for p in photos])]})
        self.assertIn("需看实图", native.proof(sample))

    def test_stacked_and_real_swipers_are_not_static_rows(self):
        a = native.wrap([native.photo(SRC, size=(16, 9))])
        b = native.wrap([native.picture(SRC, size=(4, 3))])
        for group in (native.slides([a, b]), motion.snap_pages([a, b])):
            report = proof(group).require()
            self.assertIn("滑到下一张", report.summary())
        imgs = '<img width="160" height="90"><img data-ratio="0.75">'
        for css in ("display:flex", "display:grid;grid-template-columns:1fr 1fr", "white-space:nowrap"):
            self.assertTrue(html(f'<section style="{css}">{imgs}</section>').issues)
        for css in ("display:flex;flex-direction:column", "display:flex;flex-flow:column nowrap",
                    "display:grid;grid-template-columns:1fr"):
            stacked = html(f'<section style="{css};white-space:nowrap">{imgs}</section>').require()
            self.assertNotIn("候选并排图组", stacked.summary())
        scroll = f'<section style="overflow-x:auto"><section style="display:flex">{imgs}</section></section>'
        self.assertIn("滑到下一张", html(scroll).require().summary())
        self.assertIn("需看实图", html('<div style="display:flex"><img><img></div>').require().summary())

    def test_count_occurrences_not_unique_destinations(self):
        image = native.picture(SRC, link=DEST)
        cta = native.text("点击查看原文", link=DEST)
        card = native.wrap([native.text("报名")])
        card["_comp"]["link"] = [{"href": DEST}]
        draft = native.pack([image, cta, card])
        self.assertEqual(native.inventory(draft)["links"], [DEST] * 3)
        self.assertIn("核对 3 处链接入口", native.proof(draft))
        source = ('<a href="one"><img></a><a href="one">文字</a>'
                  '<svg><a xlink:href="one"><rect/></a><image href="photo"/></svg>'
                  '<section style="display:none"><a href="hidden">隐藏</a></section>')
        self.assertIn("核对 3 处链接入口", html(source).summary())

    def test_measured_pairs_and_every_link_needs_a_visible_cue(self):
        self.assertTrue(page_review.interactions([(160, 90, 160, 120)])[0])
        self.assertFalse(page_review.interactions([(160, 160, 160, 120)])[0])
        self.assertTrue(page_review.interactions(links=2, cues=["text"])[0])
        self.assertTrue(page_review.interactions(links=1, cues=["arrow", "text"])[0])
        with self.assertRaises(ValueError):
            page_review.interactions([(16, 9, 4, 0)])
        with self.assertRaises(ValueError):
            page_review.interactions(links=1, cues=["swipe"])
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(page_review.main("--links 2 --cue arrow missing".split()), 0)
            self.assertEqual(page_review.main("--links 2 --cue arrow text".split()), 0)
            self.assertEqual(page_review.main("--static-pair 4 3 16 9".split()), 0)
        self.assertIn("第 2 处链接缺点击提示", out.getvalue())
        self.assertIn("两张横图禁止静态并排", out.getvalue())


if __name__ == "__main__":
    unittest.main()
