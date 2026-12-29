"""离线检查这个技能包是否完整。无登录、网络或文件写入。"""
from collections import Counter
import json
import base64
import hashlib
from pathlib import Path
import re

if __package__:
    from . import brand, gallery, motion, native, selector, html_workflow, browser_check
else:
    import brand, gallery, motion, native, selector, html_workflow, browser_check

ROOT = Path(__file__).resolve().parents[1]


def verify(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_html():
    """只做离线完整性、输入隔离和规则冒烟检查。官方布局仍须由真实浏览器执行。"""
    hw = html_workflow
    slug = 'nju-wechat-designer'
    verify(('name: ' + slug + '\n') in (ROOT/'SKILL.md').read_text('utf-8'), '检查技能名称')
    verify(('$'+slug) in (ROOT/'agents/openai.yaml').read_text('utf-8'), '检查默认调用名')
    vendor = ROOT / 'scripts/vendor/wechat_layout'
    for name, expected in (
        ('validate.py','6845a1a214b795ed7daa0b0ed322e37a9766b61948df6ba06c1543a78cdaa95b'),
        ('LICENSE','802ecbbf24b2d4fb19c4fea4bfd08551fd21911b8a3632a069ae95f5b4ef2fd7')
    ):
        actual = hashlib.sha256((vendor / name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        verify(actual == expected, 'wechat-layout 版本或许可被改动，请复核 '+name)
    webpage = (ROOT / 'assets/wechat-preflight.html').read_text('utf-8')
    verify(webpage.count('<script>') == webpage.count('</script>') == 1, '检测页脚本数量不符')
    script = webpage.split('<script>',1)[1].split('</script>',1)[0]
    csp = base64.b64encode(hashlib.sha256(script.encode('utf8')).digest()).decode('ascii')
    verify("script-src 'sha256-"+csp+"'" in webpage, '检测页 CSP 与代码不一致')
    verify('VerifyArticleStructure.verifyArticleStructure(root)' in script and '0.2.41' in script,
           '微信结构检测器缺失')
    verify((vendor/'layout-browser.js').read_text('utf-8').strip() in script, '浏览器移植版与离线页不一致')
    rules = hw.validate.RULES
    config = json.JSONDecoder().raw_decode(script.split('const layoutRules=',1)[1])[0]
    verify(len(rules)==25 and config['RULES']==rules, 'wechat-layout 规则未对齐')
    snippet = '<p style="width:880px;padding:calc(3px + 2px)">示例 &amp; 文字</p><pre>换行</pre>'
    expected = '<p style="width:100%;box-sizing:border-box;padding:5px">示例 &amp; 文字</p><pre style="white-space:pre-wrap">换行</pre>'
    old = hw.check(snippet)
    verify([g['code'] for g in old['groups']]==['F08','F09','W07'], '原稿未正确报告宽度、算式或换行')
    candidate, edits = hw.optimize(snippet)
    verify(candidate==expected and len(edits)==3 and not hw.check(candidate)['groups'], '候选稿复测失败')
    verify(hw.optimize(candidate)==(candidate,[]), '重复运行改变了输出')
    svg = '<svg viewBox="0 0 10 10"><g style="transform:translateY(calc(100% - 2px))"><animateTransform begin="click" /></g></svg>'
    verify(hw.optimize(svg)==(svg,[]) and hw.check(svg)['fail']==1, '混合单位或动画被误改')
    wrapped = '<html><body><div id="js_content">'+svg+'</div><script>ignored()</script></body></html>'
    verify(hw.extract(wrapped)[0]==svg, '未能单独提取微信正文')
    helper = hw.copy_page(candidate)
    verify(hw.extract(helper)[0]==candidate and helper.count('<button ')==1, '复制页与正文不一致')
    test = hw.prepared_page({'source':'</template><script>sample</script>'})
    verify(test.count(b'<script>')==1 and test.count(b'</template>')==1, '正文转义失效')


def check_reader():
    if __package__:
        from . import read_article as reader, article_source as source, article_preview as preview
        from .article_motion import describe
    else:
        import read_article as reader, article_source as source, article_preview as preview
        from article_motion import describe
    license_file = ROOT / "scripts/vendor/read_wechat_articles/LICENSE"
    verify("Copyright (c) 2026 XUMUMI" in license_file.read_text("utf8"), "缺少原读取器许可")
    body = ('<div id="js_content" style="visibility:hidden;opacity:0">'
            '<section hidden><noscript>原样保留</noscript><svg viewBox="0 0 9 9">'
            '<defs><path id="localshape" d="M0 0 h1 v1Z"/></defs>'
            '<a xlink:href="https://mp.weixin.qq.com/s/example"><use href="#localshape"/>'
            '<set attributeName="href" to="https://weixin.qq.com/" begin="click"/></a>'
            '<foreignObject><p style="color:red">隐藏正文</p></foreignObject>'
            '<animateTransform attributeName="transform" begin="click" dur=".7s" type="rotate"/>'
            '</svg></section><p>实体 &amp; 原样</p><style>.x{animation:roll 1s}</style>'
            '<a onclick="go()" href="/s/next">下一篇</a>'
            '<a href="https://weixin.qq.com/a"><img src="https://mmbiz.qpic.cn/x"/></a>'
            '<script>go()</script><iframe src="https://weixin.qq.com/"></iframe></div>')
    page = ('<!doctype html><html><head><meta property="og:title" content="测试">'
            '<style>@keyframes roll{from{opacity:0}to{opacity:1}}</style>'
            '<base href="https://mp.weixin.qq.com/"><meta http-equiv="refresh" content="1">'
            '</head><body>\r\n' + body + '\r\n</body></html>')
    article = reader.parse(page)
    verify(article["html"] == page and article["body_html"] == body, "文章或正文源码被改写")
    verify(len(article["stylesheets"]) == 2 and len(article["animations"]) == 2 and
           article["body_tags"]["noscript"] == article["body_tags"]["script"] == 1,
           "样式、代码、隐藏层或动效不完整")
    effects = describe(body, article["stylesheets"])
    verify(effects["embedded_styles"][0]["keyframes"] == ["roll"] and
           effects["hidden_nodes"] and len(effects["animated_elements"]) == 2, "动效索引不完整")
    view, stats = preview.render(article)
    verify(all(s in view for s in ("<svg ", "<foreignobject>", "<animatetransform ", "@keyframes roll",
                                   'href="#localshape"', "default-src 'none'", "script-src 'none'")),
           "离线预览未保留必要图层和隔离设置")
    verify(not any(s in view for s in ("weixin.qq.com", "qpic.cn", "onclick=", "<iframe", "<script",
                                      "<base ", "refresh", "go()", 'attributename="href"')),
           "离线预览仍可能跳转或运行原始脚本")
    verify(stats["network_requests"] == 0 and reader.linked_target(article,2) == source.ORIGIN+"s/next",
           "默认离线读取或子链接选择有误")
    for bad in ("https://mp.weixin.qq.com.example.org/s/1", "https://mp.weixin.qq.com@other.example/s/1",
                "https://mp.weixin.qq.com/cgi-bin/home", "file:///bad", "https://weixin.qq.com/a"):
        verify(not source.allowed(bad), "误将非文章地址识别为可读取的图文")
    try:
        reader.linked_target(article,3)
    except ValueError:
        pass
    else:
        raise ValueError("未阻止不支持的目标")


def check():
    check_html()
    check_reader()
    for platform, backend, targets in (
            ('win32', 'edge', ['webkit']),
            ('darwin', 'safari', ['--only-shell', 'chromium']),
            ('linux', 'bundled', ['--only-shell', 'webkit', 'chromium'])):
        verify(browser_check.browser_recipe(platform) == (backend, targets),
               f'{platform} 系统浏览器或安装项不符合预期')
    assets = brand.verify_assets()
    for doc in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
        for rel in re.findall(r"\[[^\]]+\]\(([^ )]+)\)", doc.read_text("utf-8-sig")):
            if rel.startswith(("https://", "#")):
                continue
            local = (doc.parent / rel).resolve()
            verify(ROOT in local.parents and local.is_file(), f"{doc.name} 的引用有误，请检查 {rel}")
    for name in ["agents/openai.yaml", "scripts/examples.py", "scripts/inspect_layout.py",
                 "scripts/batch_inspect.py", "references/samples.json", "scripts/browser_check.py",
                 "scripts/browser_check.cjs", "scripts/system_safari.cjs", "references/browser-check.md"]:
        verify((ROOT / name).is_file(), f"缺少 {name}")
    book = json.loads((ROOT / "references/samples.json").read_text("utf-8-sig"))
    notes = book["samples"]
    counts = {row["id"]: row["count"] for row in book["groups"]}
    verify(Counter(s["source"] for s in notes) == counts, "样本组数与总表不一致")
    verify(len({s["id"] for s in notes}) == len(notes), "样本编号有重复")
    verify(all(s["observation"] and s["practice"] and s["evidence"] for s in notes),
           "样本缺观察、排法或依据")
    tabs = motion.snap_pages([native.wrap([native.text(v)]) for v in ("花开了", "叶子落了")])
    chapter = motion.fold("book01", "校园小记", [tabs], fixed_px=132)
    stats = motion.audit(native.pack([chapter]))
    verify(stats["ids"] == stats["referenced_ids"] == 3 and stats["snap_pages"] == [2],
           "展开、收起、页尾或两页横滑组件有误")
    verify(callable(gallery.nine_grid) and callable(selector.selector), "交互组件未能载入")
    print(f'离线检查通过。已核对 {len(assets)} 份原版动图、{len(notes)} 条笔记、文档引用和基础交互结构。')
    print("已核对微信检测页脚本和许可、wechat-layout 全部 25 条规则编号、提取、候选稿及单按钮复制往返。")
    print("已核对全量读取、SVG、样式、隐藏层、动画、子链接选择和预览隔离。")
    print("已核对三种平台的安装选择。本次未访问账号或启动浏览器，实机结果请另跑交互测试。")


if __name__ == "__main__":
    check()
