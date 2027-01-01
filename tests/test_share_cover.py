"""Local test drawings only. No live account, browser or network is needed here."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import credits
import manuscript
import native
import workbuddy_upload
import share_cover as cover
import typography

try:
    from PIL import Image, ImageChops
except ImportError:
    Image = None


def drawing(size, ink):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    w, h = size
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w,h,8,2,0,0,0))
            + chunk(b"IDAT", zlib.compress((b"\0" + bytes(ink) * w) * h)) + chunk(b"IEND", b""))


class SharingCover(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.wide, self.square = self.root / "横 封.png", self.root / "方 封.png"
        self.wide.write_bytes(drawing((900,383), (246,244,240)))
        self.square.write_bytes(drawing((383,383), (227,245,250)))

    def test_roles_exact_entities_and_mixed_sources(self):
        for layout in ("standard","documentary"):
            for name in ("南大研会","南大研究生会","南京大学研会","南京大学研究生会"):
                for suffix in ("", "综合服务中心", "某部门"):
                    self.assertTrue(cover.needs_seal(layout, {"供稿": name+suffix}))
                    self.assertTrue(cover.needs_seal(layout, {"来源": ["友校", name+suffix]}))
            for name in ("南京大学商学院研会", "南大物理学院研究生会", "南京大学文学院研究生会",
                         "南大某学院研会", "南京大学某系研究生会", "研会", None):
                self.assertFalse(cover.needs_seal(layout, {"来源": name, "摄影": "南大研会",
                                 "主办": "南京大学研会", "图片来源": "南京大学研究生会"}))
            self.assertTrue(cover.needs_seal(layout, {"供稿":"南大法学院研会、南大研会某中心"}))
            self.assertFalse(cover.needs_seal(layout, {"来源":["南京大学","研究生会"]}))
            self.assertFalse(cover.needs_seal(layout, {}))
        self.assertTrue(cover.needs_seal("creative", {"来源": "南大历史学院研会"}))
        self.assertTrue(cover.needs_seal("creative", {}))
        for role in credits.SOURCE_ROLES:
            roster, _ = credits.scan(role + "丨南京大学 研究生会宣传中心")
            self.assertTrue(cover.needs_seal("standard", roster))
        with self.assertRaises(ValueError):
            cover.needs_seal("other", {})

    def test_final_credit_correction_matches_proof(self):
        base = "https://img.xiumi.us/local-test/"
        plan = {"title":"南大研会", "layout":"standard",
                "blocks":[{"type":"standard_panel","items":["文内提及南京大学研会"]}],
                "brand":{"opening":base+"opening.gif", "follow":base+"tail.gif",
                         "source_credits":{"来源":"南京大学研究生会某中心"},
                         "credits":{"美编":None, "责编":None, "审核":None}, "allow_pending":True}}
        self.assertTrue(cover.from_plan(plan))
        self.assertIn("同一个", native.proof(native.build(plan), layout="standard", article=True))
        plan["brand"]["credits"]["来源"] = "南京大学物理学院研究生会"
        with self.assertRaises(ValueError):
            cover.from_plan(plan)
        plan["brand"]["replace_roles"] = ["来源"]
        self.assertFalse(cover.from_plan(plan))
        self.assertIn("均不加印章", native.proof(native.build(plan), layout="standard", article=True))

    def test_one_explicit_size_with_independent_centres(self):
        self.assertEqual(cover.positions(False, None), [])
        for s in range(38, 51):
            top = (s - 5, s + 16)
            positions = cover.positions(True, s, top, (135, 147))
            for (x,y,side), width, offset in zip(positions, (900,383), top, strict=True):
                self.assertEqual((y,side), (offset,s))
                self.assertLessEqual(abs(x + side/2 - width/2), .5)
        for bad in (None, 37, 51, 40.5, "42", True, (39,42)):
            with self.assertRaises(ValueError):
                cover.positions(True, bad, 25)
        with self.assertRaises(ValueError):
            cover.positions(False, 40)

    def test_top_is_chosen_by_agent_and_clear_of_text(self):
        self.assertEqual(cover.positions(True, 42, 65, 120), [(429,65,42),(170,65,42)])
        self.assertEqual(cover.positions(True, 42, (25,34), (68,77)), [(429,25,42),(170,34,42)])
        for y in (None, False, 0, -1, 342, (), (1,2,3), (9,0), (0,9), (80, 2.0)):
            with self.assertRaises(ValueError):
                cover.positions(True, 42, y)
        for title in ((67,120), (120,76), (110,73), 40, (67,383), (90,383)):
            with self.assertRaises(ValueError):
                cover.positions(True, 42, (25,34), title)
        with self.assertRaises(ValueError):
            cover.positions(False, None, 23)

    def test_pair_can_only_be_uploaded_separately(self):
        data = drawing(cover.PAIR, (238, 227, 244))
        for name in (cover.FILES[2], "分享封面-1283x383 (1).PNG"):
            folder = self.root / name.replace(".","_")
            folder.mkdir()
            pair = folder / name
            pair.write_bytes(data)
            self.assertEqual(workbuddy_upload.batch([pair]), '"' + str(pair.resolve()) + '"')
            self.assertEqual(manuscript.manifest([pair], allow_cover=True),
                             [{"name": name, "key": manuscript.file_key(data)}])
            with self.assertRaisesRegex(ValueError, "分享封面"):
                manuscript.manifest([pair])
            with self.assertRaisesRegex(ValueError, "分享封面"):
                manuscript.manifest([folder], allow_cover=True)
            with self.assertRaisesRegex(ValueError, "分享封面"):
                manuscript.manifest([pair, self.wide], allow_cover=True)
            pair.write_bytes(self.square.read_bytes())
            with self.assertRaisesRegex(ValueError, "1283×383"):
                workbuddy_upload.batch([pair])
            pair.write_bytes(data[:-12])
            with self.assertRaisesRegex(ValueError, "1283×383"):
                workbuddy_upload.batch([pair])

    def test_main_title_rule_is_independent_of_layout_and_seal(self):
        for layout, source in (("standard", "校级组织"), ("documentary", "南大研会"), ("creative", "个人")):
            with self.subTest(layout=layout), redirect_stdout(StringIO()) as stream:
                self.assertEqual(cover.main(["--layout", layout, "--source", source]), 0)
                message = stream.getvalue()
                self.assertIn(typography.TITLE_RULE, message)
                for item in ("会议记录", "政治、法律", "主标题字形必须生成", "禁止直接套用系统自带字体",
                             "尽量加入艺术效果", "自行决定", "不预设字体风格"):
                    self.assertIn(item, message)
                self.assertNotIn("正式新闻稿可自行选", message)

    def test_generation_rule_leaves_the_title_style_open(self):
        for filename in ("SKILL.md", "agents/openai.yaml", "references/clients.md",
                         "references/direction.md", "references/hybrid-layout.md",
                         "references/review.md", "references/share-cover.md", "references/standard-layout.md"):
            with self.subTest(filename=filename):
                guide = (ROOT / filename).read_text("utf8")
                self.assertIn("字形必须生成", guide)
                self.assertIn("禁止直接套用系统自带字体", guide)
                self.assertIn("尽量加入艺术效果", guide)
                self.assertIn("清晰易读", guide)
                self.assertNotIn("是否添加艺术效果", guide)
                self.assertNotRegex(guide, r"书法字|生成艺术字")
        self.assertIn("小标题可以用系统字体", typography.HEADING_RULE)

    def test_share_files_stay_out_of_body_and_mixed_uploads(self):
        self.assertIn("直接交给用户", cover.reminder(True))
        for stamped in (True, False):
            self.assertIn("拼图导入秀米", cover.reminder(stamped))
            self.assertIn("保存后重开核对", cover.reminder(stamped))
        self.assertEqual(len(manuscript.manifest([self.wide])), 1)
        self.assertIn(self.wide.name, workbuddy_upload.batch([self.wide]))
        for name in (*cover.FILES, "分享方封-383x383 (1).png"):
            cover_path = self.root/name
            cover_path.write_bytes(self.square.read_bytes())
            if name != cover.FILES[2]:
                with self.assertRaisesRegex(ValueError, "分享封面"):
                    workbuddy_upload.batch([cover_path])
            with self.assertRaisesRegex(ValueError, "分享封面"):
                manuscript.manifest([self.root])
            with self.assertRaisesRegex(ValueError, "分享封面"):
                workbuddy_upload.batch([self.wide, cover_path])
            cover_path.unlink()

    def test_fallback_is_offline_and_private(self):
        for stamp in (True,False):
            with patch.dict(sys.modules, {"PIL":None}):
                page, = cover.export(self.wide, self.square, self.root/str(stamp),
                                     stamped=stamp, size=47 if stamp else None,
                                     top=(18, 55) if stamp else None)
            html = page.read_text("utf8")
            config = json.loads(re.search(r"const config = (.*);", html)[1])
            self.assertEqual(config["sizes"], [[900,383],[383,383],[1283,383]])
            self.assertEqual(bool(config["seal"]), stamp)
            self.assertEqual(config["positions"], [[426,18,47],[168,55,47]] if stamp else [])
            self.assertNotIn(str(self.root), html)
            self.assertNotIn("fetch(", html)
            self.assertIn("拼图导入秀米", html)
            self.assertIn(typography.TITLE_RULE, html)
            self.assertNotIn("@@TITLE_RULE@@", html)
            self.assertIn("default-src 'none'", html)
            with self.assertRaises(FileExistsError):
                cover.export(self.wide, self.square, self.root/str(stamp), stamped=False, browser=True)

    def test_reject_wrong_canvas_and_tampered_seal(self):
        dest = self.root/"bad"
        with self.assertRaisesRegex(ValueError, "900×383"):
            cover.export(self.square, self.wide, dest, stamped=False, browser=True)
        fake = self.root/"seal.jpg"
        fake.write_bytes(b"x" * len(cover.seal_bytes()))
        with patch.object(cover,"SEAL",fake), self.assertRaisesRegex(ValueError,"校验失败"):
            cover.export(self.wide, self.square, dest, stamped=True, size=40, top=60, browser=True)
        self.assertFalse(dest.exists())

    def test_command_requires_explicit_common_size(self):
        plan = self.root / "稿件.json"
        plan.write_text(json.dumps({"brand":{"source_credits":{"供稿":"南大研会"}}}), "utf8")
        args = ["--plan",str(plan),"--wide",str(self.wide),"--square",str(self.square),
                "-o",str(self.root/"输出"),"--browser"]
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(cover.main(args[:2]), 0)
            with self.assertRaises(SystemExit):
                cover.main(args)
            with self.assertRaises(SystemExit):
                cover.main(args+["--size","40","46"])
            with self.assertRaises(SystemExit):
                cover.main(args+["--size","40","--size","46"])
            with self.assertRaises(SystemExit):
                cover.main(args+["--size","45"])
            with self.assertRaises(SystemExit):
                cover.main(args+["--size","45","--top","21","48","--title-top","105","78"])
            self.assertEqual(cover.main(args+["--size","45","--top","21","48","--title-top","105","127"]), 0)

    @unittest.skipUnless(Image, "PNG pixel check uses the optional Pillow renderer")
    def test_join_lossless_no_seam_and_identical_stamps(self):
        for size in [None, *range(38,51)]:
            top = (size - 14, size + 18) if size else None
            paths = cover.export(self.wide, self.square, self.root/str(size),
                                 stamped=size is not None, size=size, top=top)
            pictures = []
            for p in paths:
                with Image.open(p) as im:
                    pictures.append(im.convert("RGB"))
            self.assertIn(cover.FILES[2], workbuddy_upload.batch([paths[2]]))
            wide, square, pair = pictures
            self.assertEqual([im.size for im in pictures], [(900,383),(383,383),(1283,383)])
            self.assertEqual(pair.crop((0,0,900,383)).tobytes(),wide.tobytes())
            self.assertEqual(pair.crop((900,0,1283,383)).tobytes(),square.tobytes())
            logos = []
            for im, path in ((wide,self.wide),(square,self.square)):
                with Image.open(path) as original:
                    box = ImageChops.difference(im,original).getbbox()
                if size is None:
                    self.assertIsNone(box)
                    continue
                left = (im.width-size)//2
                y = top[len(logos)]
                self.assertEqual(box,(left,y,left+size,y+size))
                logos.append(im.crop(box).tobytes())
            if size is not None:
                self.assertEqual(logos[0],logos[1])


if __name__ == "__main__":
    unittest.main()
