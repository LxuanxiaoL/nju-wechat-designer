"""Portable manuscript and Xiumi transfer tests. Synthetic documents only."""
import contextlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'nju-wechat-designer'
sys.path.insert(0, str(SKILL / 'scripts'))
import body_layout
import manuscript as ms
import native
import xiumi_bridge as bridge
import xiumi_paste_check as paste_check

PNG = b'\x89PNG\r\n\x1a\nfixture'
CDN = 'https://img.xiumi.us/fixture/i/'
TITLE = '测试 </script><img src=x> & 栏目'


def configuration(page):
    text = page.decode()
    return json.loads(re.search(r'const config = (.*);', text)[1])


def fixture(directory):
    record = Path(directory) / 'record.json'
    record.write_text(json.dumps(dict(title=TITLE, tool='mock', host='xiumi.us',
                                      workspace='我的图文 编辑', editor='画布', save='保存')), encoding='utf8')
    link = 'https://example.org/fixture'
    plan = dict(title=TITLE, layout='documentary', blocks=[
        dict(type='picture', src=CDN+ms.file_key(PNG)+'.png?x-oss-process=style/xm', link=link),
        dict(type='group', box={'padding':'16px 4%', 'backgroundColor':'#dcece7'},
             style={'padding':'15px', 'backgroundColor':'#fff', 'border':'1px solid #728c84'},
             items=[dict(type='paragraph', lines='正文 <b>示例</b>', link=link)]),
    ], brand=dict(opening=CDN+'opening.gif', follow=CDN+'follow.gif',
                  credits=dict(美编=None, 责编=None, 审核=None), allow_pending=True))
    return record, plan


class Transfer(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.record, self.plan = fixture(temp.name)
        self.img = self.dir / '图 1.png'
        self.img.write_bytes(PNG)
        plan_path = self.dir / 'plan.json'
        plan_path.write_text(json.dumps(self.plan), encoding='utf8')
        self.plan_args = ['--plan', str(plan_path)]
        mocks = contextlib.ExitStack()
        self.addCleanup(mocks.close)
        # Keep the actual frame encoder and verifier, but never construct a native backend.
        self.windows = mocks.enter_context(patch.object(bridge.xiumi_clipboard_win, '_Win32'))
        self.serve = mocks.enter_context(patch('html_workflow.serve_once'))

    def cli(self, *args, title=TITLE, reject=False):
        argv = ['--title', title, '--preflight', str(self.record), *args]
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
            if reject:
                with self.assertRaises(SystemExit) as error:
                    bridge.main(argv)
                self.assertEqual(error.exception.code, 2)
            else:
                bridge.main(argv)
        return output.getvalue()

    def test_direct_dry_run_only_checks_encoding(self):
        clipboard = bridge.xiumi_clipboard_win
        with patch.object(clipboard, 'encode', wraps=clipboard.encode) as encode:
            self.cli(*self.plan_args, '--clipboard', 'direct', '--dry-run')
            encode.assert_called_once()
            self.assertEqual(json.loads(encode.call_args.args[0])['type'], 'paper')
        self.windows.assert_not_called()
        self.serve.assert_not_called()
        self.assertFalse(list(self.dir.glob('*.html')))

    def test_direct_requires_valid_draft_and_available_page(self):
        output = self.dir / 'existing.html'
        output.write_bytes(b'original')
        direct = ['--clipboard', 'direct']
        self.cli('--reader', *direct, '--serve', reject=True)
        self.cli(*self.plan_args, *direct, '--serve', title='上期', reject=True)
        self.cli(*self.plan_args, *direct, '-o', str(output), reject=True)
        self.assertEqual(output.read_bytes(), b'original')
        self.serve.assert_not_called()
        self.serve.side_effect = ValueError('本机预览未在时限内打开')
        self.cli(*self.plan_args, *direct, '--serve', reject=True)
        self.serve.assert_called_once()
        self.windows.assert_not_called()

    def test_direct_plan_and_paper_write_exact_page_data(self):
        output = self.dir / 'plan.html'
        self.cli(*self.plan_args, '--clipboard', 'direct', '-o', str(output))
        config = configuration(output.read_bytes())
        self.assertTrue(config['direct'])
        self.assertTrue(config['payload'])
        copy = self.windows.return_value.copy
        copy.assert_called_once_with(bridge.xiumi_clipboard_win.encode(config['payload']))
        copy.reset_mock()
        paper = self.dir / 'paper.json'
        paper.write_text(config['payload'], encoding='utf8')
        self.cli('--paper', str(paper), '--layout', 'documentary', '--clipboard', 'direct', '--serve')
        served = configuration(self.serve.call_args.args[0])
        self.assertTrue(served['direct'])
        self.assertEqual(served['payload'], config['payload'])
        copy.assert_called_once_with(bridge.xiumi_clipboard_win.encode(served['payload']))

    def test_direct_unavailable_keeps_web_fallback(self):
        for stage in ('platform', 'write'):
            with self.subTest(stage=stage):
                self.windows.side_effect = OSError('仅 Windows 支持此方式') if stage == 'platform' else None
                self.windows.return_value.copy.side_effect = OSError('写入失败')
                message = self.cli(*self.plan_args, '--clipboard', 'direct', '--serve')
                self.assertIn('复制按钮', message)
                self.assertTrue(configuration(self.serve.call_args.args[0])['payload'])
        self.assertEqual(self.serve.call_count, 2)
        self.windows.return_value.copy.assert_called_once()

    def test_client_selection_and_direct_exclusion(self):
        normal = bridge.prepare(TITLE, self.record, plan=self.plan)
        self.assertEqual(configuration(bridge.render(normal)), normal)
        self.assertNotIn('client', normal)
        self.cli(*self.plan_args, '--serve')
        web = configuration(self.serve.call_args.args[0])
        self.assertNotIn('client', web)
        self.assertFalse(web.get('direct'))
        for flags in (['--client', 'antigravity'], []):
            with self.subTest(flags=flags):
                if not flags:
                    record = json.loads(self.record.read_text(encoding='utf8'))
                    record['tool'] = 'Browser via AntiGravity (mock)'
                    self.record.write_text(json.dumps(record), encoding='utf8')
                self.serve.reset_mock()
                message = self.cli(*self.plan_args, *flags, '--serve')
                self.assertRegex(message, r'(?:代理|助手).*先.*粘贴.*失败.*确认未插入.*请用户')
                config = configuration(self.serve.call_args.args[0])
                self.assertEqual(config['client'], 'antigravity')
                self.assertFalse(config.get('direct'))
                self.cli(*self.plan_args, *flags, '--clipboard', 'direct', '--serve', reject=True)
                self.serve.assert_called_once()
        self.assertNotIn('client', bridge.prepare(TITLE, self.record, client='antigravity'))
        self.windows.assert_not_called()

    def test_doubaowork_route_is_specific_to_windows_and_whole_papers(self):
        with patch.object(bridge, "WINDOWS", True):
            for tool in ("豆包工作内置浏览器", "DoubaoWork desktop", "Doubao Work"):
                self.assertEqual(bridge.paste_client("auto", tool), "doubaowork")
            for tool in ("mcp__browser", "WorkBuddy", "Codex", "豆包", "NotDoubaoWork"):
                self.assertEqual(bridge.paste_client("auto", tool), "auto")
            for client, tool in (("antigravity", "豆包工作"), ("doubaowork", "Antigravity")):
                with self.assertRaisesRegex(ValueError, "冲突"):
                    bridge.paste_client(client, tool)
            record = json.loads(self.record.read_text("utf8"))
            self.record.write_text(json.dumps({**record, "tool": "豆包工作内置浏览器"}), encoding="utf8")
            self.assertNotIn("client", bridge.prepare(TITLE, self.record))
            message = self.cli(*self.plan_args, "--serve")
            config = configuration(self.serve.call_args.args[0])
            self.assertEqual(config["client"], "doubaowork")
            self.assertEqual(config["desktopStep"], bridge.DOUBAO_STEP)
            self.assertNotIn("desktopStep", json.loads(config["payload"]))
            self.assertIn("禁止用浏览器合成按键", message)
        with patch.object(bridge, "WINDOWS", False):
            self.assertEqual(bridge.paste_client("auto", "DoubaoWork"), "auto")
            self.cli(*self.plan_args, "--client", "doubaowork", "--serve", reject=True)
        self.windows.assert_not_called()
        self.serve.assert_called_once()

    def test_doubaowork_direct_only_skips_local_test_after_confirmed_write(self):
        flags = [*self.plan_args, "--client", "doubaowork", "--clipboard", "direct"]
        with patch.object(bridge, "WINDOWS", True):
            self.cli(*flags, "--dry-run")
            self.windows.assert_not_called()
            self.serve.assert_not_called()
            message = self.cli(*flags, "--serve")
            config = configuration(self.serve.call_args.args[0])
            self.assertTrue(config["direct"])
            copy = self.windows.return_value.copy
            copy.assert_called_once_with(bridge.xiumi_clipboard_win.encode(config["payload"]))
            self.assertIn("无需再复制或在本机页试粘", message)
            self.assertIn("尚未验证正文插入或保存", message)
            self.assertEqual(message.count("系统级 Ctrl+V"), 1)
            copy.side_effect = OSError("核对失败")
            failed = self.cli(*flags, "--serve")
            self.assertIn("暂勿粘进秀米", failed)
            self.assertNotIn("无需再复制", failed)
            self.assertNotIn("系统级 Ctrl+V", failed)

    def test_paste_check_does_not_infer_success_or_retry_from_count_alone(self):
        for before, after, observed, expected in (
                (1, 2, "unknown", "increased"), (0, 4, "unchanged", "increased"),
                (1, 1, "unknown", "hold"), (1, 1, "complete", "complete"),
                (0, 0, "complete", "hold"), (1, 1, "unchanged", "diagnose"),
                (2, 1, "unchanged", "hold"), (None, 3, "unchanged", "hold"),
                (0, 2, "partial", "partial"), (0, 1, "misplaced", "misplaced")):
            with self.subTest(before=before, after=after, observed=observed):
                self.assertEqual(paste_check.assess(before, after, observed), expected)
        for args in ((-1, 0), (0, True), (1, 2, "retry")):
            with self.assertRaises(ValueError):
                paste_check.assess(*args)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            paste_check.main(["--before", "0", "--after", "10", "--observed", "unchanged"])
        self.assertIn("禁止再粘贴", out.getvalue())
        self.assertNotIn("请用户", out.getvalue())
        self.windows.assert_not_called()
        self.serve.assert_not_called()

    def test_checked_plan_and_paper(self):
        page = bridge.page(TITLE, self.record, plan=self.plan, images=[self.img])
        config = configuration(page)
        self.assertEqual(config['title'], TITLE)
        self.assertEqual(config['mime'], native.MIME)
        self.assertNotIn(b'<img src=x>', page)
        self.assertEqual(page.count(b'</script>'), 1)
        self.assertNotIn(b'innerHTML', page)
        self.assertNotIn(b'fetch(', page)
        self.assertNotIn(b'navigator.clipboard', page)
        self.assertNotIn(str(self.dir).encode(), page)
        self.assertEqual(config['files'], [{'name':self.img.name, 'key':ms.file_key(PNG)}])
        paper = json.loads(config['payload'])
        rebuilt = bridge.page(TITLE, self.record, paper=paper, layout='documentary')
        self.assertEqual(json.loads(configuration(rebuilt)['payload']), paper)
        self.assertEqual(len(native.inventory(paper)['links']), 2)
        self.assertTrue(any('结语' in note for note in body_layout.check_native(paper).manual))
        self.assertFalse(configuration(bridge.page(TITLE, self.record))['payload'])

    def test_requested_grid_through_transfer_keeps_request_out_of_payload(self):
        def grid_row(offset):
            return dict(type="row", layoutSource="manuscript", columns=[
                [dict(type="photo", size=[16, 9], src=CDN+str(offset+i)+".jpg",
                      style={"width": "160px", "height": "90px"})] for i in (0, 1)])
        plan = dict(self.plan, layout="creative", blocks=[grid_row(1), grid_row(3)])
        config = bridge.prepare(TITLE, self.record, plan=plan)
        self.assertNotIn("layoutSource", config["payload"])
        self.assertNotIn("manuscript", config["payload"])
        paper = json.loads(config["payload"])
        with contextlib.redirect_stderr(io.StringIO()) as out:
            review = bridge.prepare(TITLE, self.record, paper=paper, layout="creative")
        self.assertIn("静态并排", out.getvalue())
        self.assertIn("静态并排", review["layoutAdvice"])
        self.assertEqual(json.loads(review["payload"]), paper)
        copied = bridge.prepare(TITLE, self.record, paper=paper, layout="creative", specified_groups=[1, 2])
        self.assertNotIn("layoutAdvice", copied)
        self.assertEqual(json.loads(copied["payload"]), paper)
        with self.assertRaisesRegex(ValueError, "layoutSource"):
            bridge.prepare(TITLE, self.record, plan=plan, specified_groups=[1])
        self.windows.assert_not_called()

    def test_no_bypass(self):
        with self.assertRaises(ValueError):
            bridge.page(TITLE, None, plan=self.plan)
        with self.assertRaises(ValueError):
            bridge.page('上期', self.record)
        with self.assertRaises(ValueError):
            bridge.page(TITLE, self.record, plan={**self.plan,'title':'上期'})
        for paper in [{}, native.pack([native.text('只放纯文字')]), {'version':5}]:
            with self.assertRaises(ValueError):
                bridge.page(TITLE, self.record, paper=paper, layout='documentary')
        with contextlib.redirect_stderr(io.StringIO()) as out:
            page = bridge.page(TITLE, self.record, plan={**self.plan, 'blocks':['整篇没有封面']})
        config = configuration(page)
        self.assertIn("首段前缺", config["layoutAdvice"])
        self.assertIn("无须清零", out.getvalue())
        self.assertNotIn("无须清零", config["payload"])
        self.assertIn("整篇没有封面", config["payload"])
        with self.assertRaises(ValueError):
            bridge.page(TITLE, self.record, plan={'title':TITLE,'blocks':['没有首尾']})
        with self.assertRaises(ValueError):
            bridge.page(TITLE, self.record, paper=native.build(self.plan))

    def test_local_service_or_new_file(self):
        out = self.dir / '稿件.html'
        args = ['--reader', '--title', TITLE, '--preflight', str(self.record)]
        bridge.main(args + ['--serve'])
        self.assertEqual(configuration(self.serve.call_args.args[0])['payload'], '')
        with contextlib.redirect_stdout(io.StringIO()):
            bridge.main(args + ['-o', str(out)])
        before = out.read_bytes()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            bridge.main(args + ['-o', str(out)])
        self.assertEqual(before, out.read_bytes())

    @unittest.skipUnless(shutil.which('node'), 'Node is optional')
    def test_page_events(self):
        duplicate = self.dir / '图 2.png'
        duplicate.write_bytes(PNG)
        config = bridge.prepare(TITLE, self.record, plan=self.plan, images=[self.img, duplicate])
        desktop = {"client": "doubaowork", "desktopStep": bridge.DOUBAO_STEP, "layoutAdvice": "版式建议仅限本机"}
        for flags in ({}, {"direct": True}, {"client": "antigravity"}, desktop, {**desktop, "direct": True}):
            with self.subTest(flags=flags):
                page = bridge.render({**config, **flags})
                result = subprocess.run(['node', str(Path(__file__).with_name('xiumi_events.cjs'))],
                                        input=page, capture_output=True, timeout=12)
                self.assertEqual(result.returncode, 0, result.stderr[:1000])


class Manuscript(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.out = self.folder / '排序'
        self.doc = self.folder / '文章.docx'
        self.zip = self.folder / '图片.zip'

    def test_read_order_images_table_duplicates_and_external(self):
        picture = '<w:drawing><a:blip r:embed="p"/></w:drawing>'
        body = f'''<w:document xmlns:w="{ms.W[1:-1]}" xmlns:r="{ms.R[1:-1]}" xmlns:a="drawing"
              xmlns:mc="{ms.MC[1:-1]}"><w:body>
        <w:p><w:r><w:t>前</w:t>{picture}<w:t>后</w:t></w:r></w:p>
        <w:tbl><w:tr><w:tc><w:p><w:r><w:t>图注</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><mc:AlternateContent><mc:Choice>{picture}</mc:Choice>
        <mc:Fallback>{picture}</mc:Fallback></mc:AlternateContent></w:p></w:tc></w:tr></w:tbl>
        <w:p><w:r><w:t>末段</w:t><a:blip r:embed="remote"/></w:r></w:p>
        </w:body></w:document>'''
        with zipfile.ZipFile(self.doc, 'w') as z:
            z.writestr('word/document.xml', body)
            z.writestr('word/media/i.png', PNG)
            z.writestr('word/_rels/document.xml.rels', '''<Relationships>
            <Relationship Id="p" Type="office/image" Target="media/i.png"/>
            <Relationship Id="remote" Type="office/image" TargetMode="External" Target="https://example.org/image"/>
            </Relationships>''')
        with zipfile.ZipFile(self.zip, 'w') as z:
            z.writestr('../unsafe.png', PNG)
            z.writestr('原图/二.png', PNG+b'new')
            z.writestr('__MACOSX/三.png', PNG)
            z.writestr('其他.txt', 'ignored')
        result = ms.intake([self.doc, self.zip], self.out)
        a,b,c = result['sources'][0]['order']
        self.assertEqual(a['paragraph'], [{'text':'前'}, {'image':'001.png'}, {'text':'后'}])
        self.assertEqual(b['table'][0][1], [{'paragraph':[{'image':'001.png'}]}])
        self.assertEqual(c['paragraph'][0]['text'], '末段')
        self.assertIn('review', c['paragraph'][1])
        self.assertEqual(result['sources'][1]['photos'], [{'image':'001.png'}, {'image':'002.png'}])
        self.assertFalse((self.folder / 'unsafe.png').exists())
        self.assertNotIn('example.org', (self.out / 'order.json').read_text('utf-8'))
        self.assertEqual(len(ms.manifest([self.out])), 2)
        with self.assertRaises(FileExistsError):
            ms.intake([self.zip], self.out)

    def test_word_comments_are_anchored_but_never_inserted_as_copy(self):
        doc = f"""<w:document xmlns:w="{ms.W[1:-1]}"><w:body>
            <w:p><w:r><w:t>现场</w:t></w:r><w:commentRangeStart w:id="7"/>
            <w:r><w:t>照片</w:t></w:r></w:p>
            <w:tbl><w:tr><w:tc><w:p><w:r><w:t>图四</w:t></w:r>
            <w:commentRangeEnd w:id="7"/><w:r><w:commentReference w:id="7"/></w:r>
            </w:p></w:tc></w:tr></w:tbl></w:body></w:document>"""
        comments = f"""<w:comments xmlns:w="{ms.W[1:-1]}">
            <w:comment w:id="7" w:author="unused"><w:p>
            <w:del><w:r><w:t>删去的要求</w:t></w:r></w:del>
            <w:r><w:t>这里排</w:t></w:r><w:r><w:t>四宫格</w:t></w:r>
            </w:p></w:comment>
            <w:comment w:id="8"><w:p><w:r><w:t>未引用</w:t></w:r></w:p></w:comment></w:comments>"""
        with zipfile.ZipFile(self.doc, 'w') as z:
            z.writestr('word/document.xml', doc)
            z.writestr('word/comments.xml', comments)
        source = ms.intake([self.doc], self.out)["sources"][0]
        self.assertEqual(source["comments"], {"7": "这里排四宫格"})
        first, table = source["order"]
        self.assertEqual(first["paragraph"], [{"text":"现场照片"}])
        self.assertEqual(first["commentMarks"], [{"id":"7", "edge":"start", "offset":2}])
        cell = table["table"][0][0][0]
        self.assertEqual([m["edge"] for m in cell["commentMarks"]], ["end","ref"])
        self.assertNotIn("四宫格", json.dumps(source["order"], ensure_ascii=False))
        with zipfile.ZipFile(self.doc) as z:
            self.assertEqual(ms.word_order(z, lambda _: {})[0], {"paragraph":first["paragraph"]})

    def test_chinese_names_and_reject_document_type(self):
        info = zipfile.ZipInfo('相片.png'.encode('gbk').decode('cp437'))
        self.assertEqual(ms.display_name(info), '相片.png')
        info.flag_bits |= 0x800
        self.assertEqual(ms.display_name(info), info.filename)
        with zipfile.ZipFile(self.doc, 'w') as z:
            z.writestr('word/document.xml', '<!DOCTYPE foo><foo/>')
        with self.assertRaisesRegex(ValueError, 'DTD'):
            ms.intake([self.doc], self.out)
        self.assertFalse((self.out / 'order.json').exists())
