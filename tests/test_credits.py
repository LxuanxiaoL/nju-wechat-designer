"""Only synthetic manuscript credits. No browser or manuscript is opened outside a temp directory."""
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1] / 'skills' / 'nju-wechat-designer'
sys.path.insert(0, str(ROOT / 'scripts'))
import brand
import credits
import manuscript
import native


class SourceTest(unittest.TestCase):
    def test_only_missing(self):
        result = credits.review('供稿｜校研会\n文编丨甲一 乙二\n美编：丙三\n责编|丁四\n审核丨')
        self.assertEqual(result['missing'], ['审核'])
        self.assertNotIn('文编', result['question'])
        self.assertNotIn('美编', result['question'])
        self.assertIn('审核', result['question'])
        self.assertEqual(result['source_credits']['文编'], '甲一 乙二')

    def test_complete_or_supplied_in_chat(self):
        given = '美编丨丙三 责编丨丁四 审核丨戊五'
        self.assertEqual(credits.review(given)['question'], '')
        self.assertEqual(credits.review('美编丨丙三 责编丨丁四', {'审核':'戊五'})['missing'], [])
        self.assertEqual(credits.review('美编丨丙三\n责编丨丁四\n审核丨戊五\n摄影丨')['missing'], ['摄影'])

    def test_ambiguity_not_silent_overwrite(self):
        result = credits.review('美编丨甲一\n美编丨乙二\n文编丨丙三')
        self.assertEqual(result['conflicts'], {'美编':['甲一','乙二']})
        self.assertNotIn('美编', result['source_credits'])
        self.assertEqual(result['question'], '')

    def test_separate_names_single_line_markdown_and_blank_neighbor(self):
        for s in ['| 美编 | 丙三 | 责编 | | 审核 | 戊五 |',
                  '美 编：丙三 责编： 审核：戊五',
                  '美编\t丙三\t责编\t\t审核\t戊五',
                  '美编丨丙三\n责编丨待确认\n审核｜戊五']:
            with self.subTest(line=s):
                self.assertEqual(credits.review(s)['missing'], ['责编'])

    def test_word_tail_and_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / '原稿.docx'
            def paragraph(text):
                return f'<w:p><w:r><w:t>{text}</w:t></w:r></w:p>'
            def row(cells):
                return '<w:tr>' + ''.join(f'<w:tc>{paragraph(c)}</w:tc>' for c in cells) + '</w:tr>'
            block = (paragraph('前言') + paragraph('本期内容') + paragraph('供稿丨校研会') +
                     '<w:tbl>' + row(['文编','甲一、乙二']) + row(['美编','','责编','丁四']) +
                     row(['审核','']) + '</w:tbl>')
            with zipfile.ZipFile(p, 'w') as z:
                z.writestr('word/document.xml', f'<w:document xmlns:w="{manuscript.W[1:-1]}">'
                           f'<w:body>{block}</w:body></w:document>')
            result = credits.review(credits.read_text(p))
            self.assertEqual(result['missing'], ['美编','审核'])
            self.assertEqual(result['source_credits']['文编'], '甲一、乙二')
            self.assertEqual(result['source_credits']['责编'], '丁四')
            self.assertEqual(result['source_credits']['供稿'], '校研会')
            self.assertEqual(list(Path(tmp).iterdir()), [p])


class AnswerTest(unittest.TestCase):
    def setUp(self):
        self.source = {'供稿':'本期单位','文编':['甲一','乙二'], '美编':None, '责编':None, '审核':None}
        self.expected = ['供稿丨本期单位','文编丨甲一、乙二','美编丨丙三','责编丨','审核丨']

    def test_only_remaining_blank_native_article(self):
        base = 'https://img.xiumi.us/local-test/'
        data = native.build({'layout':'standard', 'blocks':[{'type':'standard_panel','items':['本篇正文']}], 'brand':{
            'opening':base+'open.gif', 'follow':base+'tail.gif',
            'source_credits':self.source, 'credits':{'美编':'丙三'}, 'blank_roles':['责编', '审核']}})
        self.assertEqual(native.inventory(data)['text'][-5:], self.expected)
        brand.verify_brand(data, expected_lines=self.expected)
        data['slices'][-1]['col1']['items'][1] = native.text(self.expected[1:])
        with self.assertRaisesRegex(brand.BrandError,'名单不符'):
            brand.verify_brand(data, expected_lines=self.expected)

    def test_filled_original_retained_if_answer_empty(self):
        answers = {'美编':'丙三','文编':None,'供稿':''}
        self.assertEqual(brand.credit_lines(answers, source_credits=self.source,
                                           blank_roles=['责编','审核']), self.expected)
        self.assertEqual(self.source['文编'], ['甲一','乙二'])
        self.assertIsNone(self.source['美编'])

    def test_blank_not_equal_pending(self):
        with self.assertRaises(ValueError):
            brand.credit_lines({'美编':'丙三'}, source_credits=self.source)
        pending = brand.credit_lines({'美编':'丙三'}, source_credits=self.source, allow_pending=True)
        self.assertEqual(pending[-2:], ['责编丨待确认','审核丨待确认'])
        for bad in (['供稿','审核'], ['文编'], ['美编'], ['其余'], '全部'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                brand.credit_lines({'美编':'丙三'}, source_credits=self.source, blank_roles=bad,
                                   allow_pending=True)

    def test_deliberate_change_must_name_the_role(self):
        with self.assertRaises(ValueError):
            brand.credit_lines({'供稿':'更正单位'}, source_credits=self.source, allow_pending=True)
        result = brand.credit_lines({'供稿':'更正单位'}, source_credits=self.source,
                                    replace_roles=['供稿'], allow_pending=True)
        self.assertEqual(result[:2], ['供稿丨更正单位','文编丨甲一、乙二'])

    def test_legacy_build_without_original_still_requires_three_roles(self):
        with self.assertRaises(ValueError):
            brand.credit_lines({'美编':'丙三'}, allow_pending=True)
        self.assertEqual(brand.credit_lines({'美编':'丙三','责编':'丁四','审核':'戊五'}),
                         ['美编丨丙三','责编丨丁四','审核丨戊五'])
