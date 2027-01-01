"""Synthetic manuscript → editable native runs → local Xiumi clipboard data."""
import io
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1] / "skills" / "nju-wechat-designer"
sys.path.insert(0, str(ROOT / "scripts"))
import body_layout
import manuscript
import native
import standard_layout
import typography
import xiumi_bridge


RUNS = [{"text": "报名，"}, {"text": "报名方式", "bold": True}, {"text": "。"}]
PLAIN = "报名，报名方式。"
BASE = "https://img.xiumi.us/test/"


def text_nodes(paper):
    return [n["txt1"] for n in native.walk(paper["slices"]) if "txt1" in n]


class Emphasis(unittest.TestCase):
    def test_word_direct_styles_cell_and_repeat(self):
        xml = f'''<w:document xmlns:w="{manuscript.W[1:-1]}"><w:body>
        <w:p><w:r><w:t>报名，</w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>报名</w:t></w:r>
        <w:hyperlink><w:r><w:rPr><w:rStyle w:val="Strong"/></w:rPr><w:t>方式</w:t></w:r></w:hyperlink>
        <w:del><w:r><w:t>已删除</w:t></w:r></w:del><w:r><w:t>。</w:t></w:r></w:p>
        <w:tbl><w:tr><w:tc><w:p><w:pPr><w:pStyle w:val="Lead"/></w:pPr>
        <w:r><w:t>时间</w:t></w:r><w:r><w:rPr><w:b w:val="0"/></w:rPr><w:t>待定</w:t></w:r>
        </w:p></w:tc></w:tr></w:tbl></w:body></w:document>'''
        styles = f'''<w:styles xmlns:w="{manuscript.W[1:-1]}">
        <w:style w:styleId="Strong" w:type="character"><w:rPr><w:b/></w:rPr></w:style>
        <w:style w:styleId="Base" w:type="paragraph"><w:rPr><w:b/></w:rPr></w:style>
        <w:style w:styleId="Lead" w:type="paragraph"><w:basedOn w:val="Base"/></w:style></w:styles>'''
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as doc:
            doc.writestr("word/document.xml", xml)
            doc.writestr("word/styles.xml", styles)
        with zipfile.ZipFile(data) as doc:
            first, table = manuscript.word_order(doc, lambda _: {})
        self.assertEqual(first["paragraph"], RUNS)
        self.assertEqual(table["table"][0][0][0]["paragraph"],
                         [{"text": "时间", "bold": True}, {"text": "待定"}])
        self.assertEqual(native.paragraph(first["paragraph"])["txt1"]["text"],
                         '<p data-role="body">报名，<strong style="font-weight:700;">报名方式</strong>。</p>')

    def test_standard_centred_lead_and_closing_inside_real_footer(self):
        runs = [{"text": "第一句", "bold": True}, {"text": "。"}]
        plan = dict(layout="standard", news=True, blocks=[
            dict(type="standard_lead", crest=BASE+"crest.png", items=[
                dict(type="paragraph", lines=runs, style={"textAlign": "center"})]),
            dict(type="standard_heading", lines=RUNS),
            dict(type="standard_panel", section="body", items=[dict(type="paragraph", lines=RUNS, themeColor="#990000"),
                 dict(type="caption", lines=RUNS), dict(type="paragraph", lines=RUNS, section="closing"),
                 dict(type="caption", lines=RUNS)])],
            brand=dict(opening=BASE+"open.gif", follow=BASE+"tail.gif",
                       credits={"美编": None, "责编": None, "审核": None}, allow_pending=True))
        data = native.build(plan)
        body_layout.check_native(data, layout="standard", news=True).require()
        leaves = text_nodes(data)[:6]
        self.assertEqual(["color:#6A005F;" in t["text"] for t in leaves],
                         [True, False, False, False, True, False])
        self.assertTrue(all(t["text"].count("<strong") == 1 for t in leaves))
        self.assertNotIn("color:", leaves[2]["text"])
        self.assertEqual(leaves[2]["style"]["fontSize"], "14px")
        self.assertEqual(leaves[3]["style"]["fontSize"], "12px")
        self.assertEqual(native.inventory(data)["text"][:6], ["第一句。"] + [PLAIN]*5)

    def test_distinct_local_inks_after_composition_and_roundtrip(self):
        with TemporaryDirectory() as tmp:
            record = Path(tmp)/"check.json"
            record.write_text(json.dumps(dict(title="合成测试", tool="mock", host="xiumi.us",
                                               workspace="我的图文 编辑", editor="画布", save="保存")), "utf8")
            parts = [dict(type="paragraph", lines=RUNS, section=s, themeColor=c, style={"color": "#34393C"})
                     for s, c in (("opening", "#21516B"), ("body", "#993344"), ("closing", "#406239"))]
            plan = dict(title="合成测试", layout="documentary", news=True,
                        blocks=[dict(type="picture", src=BASE+"cover.png"),
                                dict(type="group", box={"padding":"16px 4%", "backgroundColor":"#e5efe7"},
                                     style={"padding":"16px 0", "backgroundColor":"#fff",
                                            "border":"1px solid #406239"},
                                     items=[dict(type="content", items=parts)])],
                        brand=dict(opening=BASE+"open.gif", follow=BASE+"tail.gif",
                                   credits={"美编":None, "责编":None, "审核":None}, allow_pending=True))
            page = xiumi_bridge.page("合成测试", record, plan=plan).decode()
            data = json.loads(json.loads(re.search(r"const config = (.*);", page)[1])["payload"])
            a, b, c = text_nodes(data)[:3]
            self.assertIn("color:#21516B;", a["text"])
            self.assertIn("color:#406239;", c["text"])
            self.assertNotIn("color:", b["text"])
            self.assertEqual(b["style"]["color"], "#34393C")
            self.assertNotIn("themeColor", json.dumps(data))
            self.assertEqual(native.inventory(data)["text"][:3], [PLAIN]*3)

    def test_outer_background_same_hue_darken_and_longer_gap(self):
        tail = native.paragraph(RUNS, section="closing", theme_color="#E6F5E9")
        part = native.wrap([native.paragraph("导语"), native.caption("图片说明"), tail],
                           {"backgroundColor": "#E6F5E9"}, {"backgroundColor": "#191919"})
        data = native.pack([part], layout="documentary")
        new = data["slices"][0]["col1"]["items"][-1]
        color = re.search(r"color:#([a-fA-F0-9]{6})", new["txt1"]["text"])[1]
        r, g, b = bytes.fromhex(color)
        self.assertTrue(r < b < g < 245)
        self.assertGreaterEqual((typography._luminance((230, 245, 233))+.05) /
                                (typography._luminance((r, g, b))+.05), 4.5)
        self.assertEqual(new["_comp"]["style"]["paddingTop"], "5px")
        self.assertNotIn("color:", tail["txt1"]["text"])

    def test_multiline_opening_and_closing_are_design_sections(self):
        opening = native.in_section(native.wrap([
            native.paragraph(RUNS), native.paragraph(RUNS, theme_color="#751F6E"),
            native.paragraph(RUNS)]), "opening", theme_color="#245561")
        content = native.in_section(native.wrap([native.paragraph(RUNS), native.paragraph(RUNS)]),
                                    "body", theme_color="#A52525")
        closing = native.in_section(native.wrap([
            native.paragraph([{"text":"甲\n乙", "bold": True}]), native.paragraph(RUNS)]),
            "closing", theme_color="#23532A")
        paper = native.pack([opening, content, closing], layout="documentary")
        leaves = text_nodes(paper)
        self.assertEqual([re.findall(r"color:(#[0-9A-F]+);", t["text"]) for t in leaves],
                         [["#245561"], ["#751F6E"], ["#245561"], [], [],
                          ["#23532A", "#23532A"], ["#23532A"]])
        self.assertEqual(native.inventory(paper)["text"], [PLAIN]*5 + ["甲", "乙", PLAIN])
        # First and last position in an excerpt must not cause reclassification.
        solo = native.pack([content], layout="documentary")
        self.assertTrue(all("color:" not in t["text"] for t in text_nodes(solo)))
        std = native.pack([standard_layout.panel([standard_layout.body(RUNS),
                          standard_layout.body(RUNS)], section="closing")], layout="standard")
        self.assertTrue(all("color:#6A005F;" in t["text"] for t in text_nodes(std)))

    def test_group_inheritance_and_new_section_cannot_borrow_opening_ink(self):
        group = {"type":"group", "section":"opening", "themeColor":"#175948",
                 "items":[{"type":"content", "items":[{"type":"paragraph", "lines":RUNS},
                     {"type":"paragraph", "section":"closing", "lines":RUNS}]}]}
        with self.assertRaisesRegex(ValueError, "结尾"):
            native.build({"blocks":[group]})
        group["items"][0]["items"][1]["themeColor"] = "#504576"
        paper = native.build({"blocks":[group]})
        first, second = text_nodes(paper)
        self.assertIn("#175948", first["text"])
        self.assertIn("#504576", second["text"])

    def test_local_contrast_and_boundaries(self):
        self.assertEqual(typography.accent_ink("#123456", (254,253,252)), "#123456")
        with self.assertRaisesRegex(ValueError, "调浅"):
            typography.accent_ink("#102533", (16,37,51))
        with self.assertWarnsRegex(UserWarning, "复杂背景"):
            typography.accent_ink("#245769", None)
        with self.assertRaisesRegex(ValueError, "section"):
            native.pack([native.paragraph(RUNS)], layout="documentary")
        with self.assertRaisesRegex(ValueError, "开头"):
            native.pack([native.paragraph(RUNS, section="opening")], layout="documentary")
        with self.assertRaisesRegex(ValueError, "section"):
            native.paragraph(RUNS, section="wrong")

    def test_proof_catches_missing_section_styling_in_python_workflow(self):
        import brand
        lead = standard_layout.lead(BASE+"crest.png", [standard_layout.body(RUNS)])
        parts = brand.apply_brand([lead], BASE+"opening.gif", BASE+"tail.gif",
                                  {"美编": None, "责编": None, "审核": None}, allow_pending=True)
        original = native.pack(parts)
        preview = native.proof(original, layout="standard", article=True)
        self.assertIn("检查加粗用色", preview)
        self.assertEqual(original, native.pack(parts))
        ready = native.pack(parts, layout="standard")
        self.assertIn("#6A005F", native.proof(ready, layout="standard", article=True))
        self.assertNotIn("#6A005F", text_nodes(native.pack(parts))[0]["text"])

    def test_safe_run_input_link_and_inherited_weight(self):
        for values in [[{"bold":True}], [{"text":"文", "bold":"false"}], [{"text":"文", "html":"a"}],
                       [{"text":"文"}, {"image":"x"}], [{"text":"文"}, "纯文字"]]:
            with self.assertRaises(ValueError):
                native.convert({"type":"paragraph", "lines":values})
        with self.assertRaises(ValueError):
            native.paragraph(RUNS, theme_color="#abcdef;display:none")
        raw = [{"text":"　　"}, {"text":"关<&>键", "bold":True}, {"text":"词"}]
        link = "https://example.org/event?day=3&part=2"
        item = native.paragraph(raw, {"fontWeight":"bold"}, link=link, news=True, section="closing")
        paper = native.pack([item], layout="standard")
        t = text_nodes(paper)[0]
        self.assertIn("关&lt;&amp;&gt;键</strong>词", t["text"])
        self.assertEqual(t["style"]["fontWeight"], "normal")
        self.assertEqual(native.inventory(paper)["links"], [link])
        self.assertEqual(native.inventory(paper)["text"], ["关<&>键词"])


if __name__ == "__main__":
    unittest.main()
