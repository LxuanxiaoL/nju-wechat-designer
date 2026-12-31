"""Local geometry and link-cue checks. Never visit a linked target."""
from contextlib import redirect_stdout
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
        with self.assertRaisesRegex(ValueError, "静态并排"):
            native.build({"blocks": [dict(type="row", columns=[[p] for p in photos])]})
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
            self.assertEqual(page_review.main("--links 2 --cue arrow missing".split()), 1)
            self.assertEqual(page_review.main("--links 2 --cue arrow text".split()), 0)
            self.assertEqual(page_review.main("--static-pair 4 3 16 9".split()), 1)
        self.assertIn("第 2 处链接缺点击提示", out.getvalue())
        self.assertIn("两张横图禁止静态并排", out.getvalue())


if __name__ == "__main__":
    unittest.main()
