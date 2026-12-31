"""Exercise the visual boundary of the native components without loading any URLs."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import gallery
import motion
import native
import selector


class ArtworkTests(unittest.TestCase):
    def setUp(self):
        self.photos = [f"https://img.xiumi.us/local-test/{i}.png" for i in range(12)]
        self.plan = dict(
            height=960, index=self.photos[4], controls=self.photos[5],
            entries=[(0, 0, 1080, 400), (0, 420, 1080, 540)],
            groups=[(180, 0, 440, 180), (640, 0, 440, 180)], back=(0, 0, 180, 180),
            pages=[(0, 180, 180, 390), (0, 570, 180, 390)], panel=(180, 180, 900, 780),
        )

    def test_copy_and_controls_have_no_default_theme(self):
        self.assertEqual(native.text("正文")["txt1"]["style"], {})
        style = {"color": "#713822", "fontSize": "17px", "lineHeight": 2.2}
        para = native.text("正文", style)
        self.assertEqual(para["txt1"]["style"], style)
        fold = motion.fold("unit", [para], fixed_px=148, closed=self.photos[0],
                           opened=self.photos[1], bottom=self.photos[2], head_height=236, bottom_height=172)
        data = native.pack([fold])
        self.assertEqual(native.inventory(data)["text"], ["正文"])
        self.assertEqual(motion.audit(data)["referenced_ids"], 3)
        self.assertNotIn("backgroundColor", fold["col1"]["style"])
        code = "".join(node["editableSVG"]["htmlCode"] for node in native.walk([fold]) if "editableSVG" in node)
        self.assertNotIn("<text", code)
        self.assertNotIn("font-family", code)
        for url in self.photos[:3]:
            self.assertIn(url, code)

    def test_custom_hotspots_keep_their_actual_coordinates(self):
        boxes = [(25, 210, 350, 540), (415, 65, 650, 370)]
        block = gallery.zoom("free", self.photos[:2], height=800, regions=boxes, index=self.photos[4])
        root = ET.fromstring(block["editableSVG"]["htmlCode"])
        self.assertEqual(len(root.findall(".//{*}image")), 3)
        for i, box in enumerate(boxes, 1):
            hit = root.find(f".//{{*}}g[@id='free_o{i}']/{{*}}rect")
            self.assertEqual(tuple(int(hit.get(k)) for k in ("x", "y", "width", "height")), box)
        self.assertEqual(motion.audit(native.pack([block]))["referenced_ids"], 4)

    def test_selector_uses_original_controls_and_indicators(self):
        block = selector.selector("nav", [self.photos[:2], self.photos[2:4]], **self.plan,
                                  group_mark=self.photos[6], page_mark=self.photos[7])
        code = block["editableSVG"]["htmlCode"]
        self.assertNotIn("<text", code)
        self.assertNotIn("font-family", code)
        for url in self.photos[:8]:
            self.assertEqual(code.count(url), 1)
        self.assertEqual(motion.audit(native.pack([block]))["referenced_ids"], 9)
        self.assertIn('values="0 390;0 390"', code)
        self.assertIn('values="460 0;460 0"', code)

    def test_overlapping_offscreen_or_empty_targets_are_reported(self):
        for region in ((10, 10, 24, 24), (960, 170, 121, 70), (100, 100, 0, 35)):
            with self.subTest(region=region), self.assertRaises(ValueError):
                gallery.zoom("free", self.photos[:2], height=800, regions=[(0, 0, 90, 90), region])
        for field, value in (("back", (0, 0, 400, 180)), ("groups", self.plan["groups"][:1])):
            with self.subTest(field=field), self.assertRaises(ValueError):
                selector.selector("nav", [self.photos[:2], self.photos[2:4]], **{**self.plan, field: value})

    def test_artist_assets_use_the_existing_gallery_url_checks(self):
        for url in ("file:///cover.png", "https://example.org/art.jpg", self.photos[1] + "?token=test"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                gallery.zoom("free", [self.photos[0]], height=450, regions=[(0, 0, 1080, 450)], index=url)


if __name__ == "__main__":
    unittest.main()
