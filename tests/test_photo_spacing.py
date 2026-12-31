"""Real photo spacing is a floor, independent of typography, color and image width."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import native
import page_review
import typography

IMAGE = "https://img.xiumi.us/local-test/scene.png"


def tops(items):
    return [part["_comp"]["style"].get("paddingTop") for part in items]


class PhotoSpacingTests(unittest.TestCase):
    def test_news_plan_has_all_four_gaps_and_no_paragraph_margins(self):
        photo = {"type": "photo", "src": IMAGE}
        caption = {"type": "caption", "lines": "现场"}
        items = ["正文", photo, caption, photo, caption, "下一段", "连续正文"]
        for news in (True, False):
            paper = native.build(dict(layout="standard", news=news,
                                      blocks=[dict(type="standard_panel", items=items)]))
            column = paper["slices"][0]["col1"]["items"][0]["col1"]
            self.assertEqual(column["style"]["width"], "90%")
            self.assertEqual(tops(column["items"]), [None, "10px", "5px", "10px", "5px", "5px", None])
            for part in column["items"]:
                box = part["_comp"]["style"]
                self.assertEqual((box["marginTop"], box["marginBottom"]), ("0", "0"))
            self.assertEqual(json.loads(json.dumps(paper)), paper)
            self.assertEqual(native.inventory(paper)["images"], [IMAGE, IMAGE])

    def test_spend_only_missing_gap_and_do_not_mutate_the_inputs(self):
        original = [native.paragraph("正文", box={"paddingBottom": "3px"}),
                    native.photo(IMAGE, box={"padding": "4px 0 2px"}),
                    native.caption("图注", box={"paddingTop": "14px"}),
                    native.paragraph("下文", box={"paddingTop": "9px"})]
        first = native.pack(original)["slices"]
        self.assertEqual(tops(first), [None, "7px", "14px", "9px"])
        self.assertEqual(tops(original), [None, None, "14px", "9px"])
        self.assertEqual(native.pack(first)["slices"], first)

    def test_only_direct_vertical_neighbors(self):
        image = native.picture(IMAGE)
        text = native.paragraph("正文")
        photograph = native.photo(IMAGE)
        self.assertEqual(tops(native.pack([text, image, native.caption("插画")])["slices"]), [None]*3)
        unchanged = [text, image]
        self.assertIs(native.pack(unchanged)["slices"], unchanged)
        columns = native.row([[text], [photograph, native.caption("图注")]])
        self.assertEqual(tops(columns["col2"]["items"]), [None, "5px"])
        self.assertEqual(tops(native.pack([native.photo(IMAGE), native.photo(IMAGE)])["slices"]), [None, None])
        reserved = native.photo(IMAGE, box={"marginTop":"16px"})
        self.assertIsNone(tops(native.pack([text, reserved])["slices"])[1])

    def test_measurement_thresholds_and_unlisted_pairs(self):
        expected = {("body", "photo"): 10, ("photo", "caption"): 5,
                    ("caption", "body"): 5, ("caption", "photo"): 10}
        self.assertEqual(typography.PHOTO_GAPS, expected)
        for pair, minimum in expected.items():
            for gap in (minimum, minimum + 7.5):
                self.assertFalse(page_review.photo_gaps([(*pair, gap)])[0])
            self.assertTrue(page_review.photo_gaps([(*pair, minimum - .1)])[0])
        for values in [("body", "body", 0), ("photo", "caption", "nan")]:
            with self.assertRaises(ValueError):
                page_review.photo_gaps([values])


if __name__ == "__main__":
    unittest.main()
