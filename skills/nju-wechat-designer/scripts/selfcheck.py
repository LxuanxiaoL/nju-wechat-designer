"""离线检查这个技能包是否完整。无登录、网络或文件写入。"""
from collections import Counter
import json
import base64
import hashlib
from pathlib import Path
import re

if __package__:
    from . import brand, gallery, motion, native, selector, html_workflow, browser_check, standard_layout
else:
    import brand, gallery, motion, native, selector, html_workflow, browser_check, standard_layout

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


def check_read_paths():
    """Offline request order, metadata pairing and verification boundaries."""
    from unittest.mock import patch
    from contextlib import redirect_stderr
    import io
    if __package__:
        from . import article_source as source, read_article as reader, read_batch as batch
    else:
        import article_source as source, read_article as reader, read_batch as batch
    short = source.ORIGIN + "s/" + "a"*22
    long = source.ORIGIN + "s?__biz=TW9jaw==&mid=123&idx=1&sn=" + "b"*32
    html = (f'<title>演示</title><meta property="og:url" content="{short}?scene=1">'
            '<div id="js_content"><section>已读取</section></div>'
            '<script>var biz="TW9jaw==";var mid="123";var idx="1";var sn="'
            + "b"*32 + '";var nickname=htmlDecode("测试");</script>').encode()
    verify(batch.matched_links([long], {source.public_key(long):short}) == [short,long],
           "同篇短链接未被优先使用")
    verify(source.verification_target(source.ORIGIN+"mp/wappoc_appmsgcaptcha?x=1") and
           not source.verification_target("https://example.org/mp/wappoc_appmsgcaptcha") and
           not source.public_key(long+"&tempkey=test"), "验证窗口网址范围有误")
    with patch.object(source, "fetch", return_value=(html, "utf-8")) as fake:
        record, raw, enc = reader.public_article([long,short+"?scene=1"])
        verify(raw == html and enc == "utf-8" and record["author"] == "测试" and
               record["short_url"] == short and record["long_url"] == long, "公开地址提取有误")
        fake.assert_called_once_with(short)
    for failed in (source.VerificationRequired("test"), (b"<div>check</div>",None),
                   (html.replace(b'var mid="123"', b'var mid="124"'),"utf8")):
        with patch.object(source, "fetch", side_effect=[failed,(html,"utf8")]) as fake, \
                redirect_stderr(io.StringIO()):
            rec, _, _ = reader.public_article([short,long], batch.ManualSession())
            verify([c.args[0] for c in fake.call_args_list] == [short,long] and rec["long_url"]==long,
                   "短链接失败或错配时未正确回到长链接")
    with patch.object(source, "fetch", side_effect=source.VerificationRequired("test")), \
            patch.object(batch.ManualSession, "start") as window:
        try:
            reader.public_article([long], batch.ManualSession())
        except source.VerificationRequired:
            pass
        else:
            raise ValueError("验证页被计作正文")
        window.assert_not_called()

    flags = ("var copyright_stat = '2';\nvar reprint_type = '3';\n"
             "var source_encode_biz = 'b3RoZXI=';\nvar source_mid = '456';")
    verify(source.source_signals(flags, long, "")["hint"] == "reprint" and
           source.source_signals("", long, "来源丨示例公众号")["hint"] == "review" and
           source.source_signals("", long, "供稿丨联合制作团队")["hint"] == "unspecified",
           "未区分平台转载、来源提示与联合供稿")


def check_edition(notes):
    """Check the frozen W/X study and keep the comparison set out of normal searches."""
    from argparse import Namespace
    if __package__:
        from . import article_source as source, read_batch, inspect_layout, examples
    else:
        import article_source as source, read_batch, inspect_layout, examples

    def strip(n):
        body = ('<div id="js_content"><section style="overflow-x:auto"><section style="width:400%">'
                + n * '<section style="display:inline-block;width:25%"><img src="a"></section>'
                + '</section><p>提示</p></section></div>')
        return [row['count'] for row in inspect_layout.analyse(body)['horizontal']]

    verify(strip(4) == [4] and not strip(3), "未正确识别带说明的横滑或误计了不完整的宽度组")
    verified = [r for r in notes if r.get('verified')]
    keys = {source.public_key(r['url']) for r in verified}
    verify(None not in keys and len(keys) == len(verified), "微信文章标识缺失或重复")
    cohort = [r for r in notes if r["source"] in ("W", "X")]
    verify(all(r.get("verified") for r in cohort) and
           Counter(r["role"] for r in cohort) == {"primary": 39, "external": 14, "comparison": 4},
           "W 和 X 的取样表与依据说明不符")
    main = [r for r in cohort if r["role"] == "primary"]
    actions = [r for r in main if r.get("interaction")]
    verify(len(actions) == 13 and len({r['style'] for r in main}) == 10 and
           all(len((r.get('interaction') or r.get('sequence') or {}).get('labels', [])) == 3 for r in main),
           "主样本的动效、风格或画面记录有缺失")
    verify(all(r["interaction"].get("timing") and r["interaction"].get("tags") for r in actions),
           "缺少动作时序或检索标签")
    groups = [r['metrics']['horizontalItems'] for r in main if r['metrics']['horizontalItems']]
    verify((len(groups), sum(map(len, groups))) == (11, 28), "横滑文章数与分组数不符")
    opts = dict(verified=True, primary=False, terms=[], include_external=False, cover=False,
                source=None, category=None, motion=None, style=None)

    def ids(**kwargs):
        return {r["id"] for r in examples.find(notes, Namespace(**{**opts, **kwargs}))}

    verify(len(ids(verified=False, include_external=True, cover=True)) == len(notes),
           "跨平台文字笔记或封面条目不能检索")
    verify(sum(len(r["interaction"].get("routes", [])) for r in actions) == 4
           and all(len(path["labels"]) == 3 and path["note"]
                   for r in actions for path in r["interaction"].get("routes", [])),
           "缺少后续场景或步骤依据")
    verify(not ids(terms=["W01", "W11"]) and ids(terms=["W01", "W11"], include_external=True)
           == {"W01", "W11"} and len(ids(primary=True)) == 39, "对照稿混入默认参考或主样本漏检")
    verify(ids(primary=True, motion="逐句") == {"W08"} and ids(primary=True, motion="换景") == {"X03", "X07"}
           and len(ids(primary=True, motion="点按")) == 13 and len(ids(primary=True, motion="横滑")) == 11
           and ids(primary=True, motion="开合") == {"W14", "X02"}, "未能按实际动作检索")
    standard = {"W02", "W50", "W30", "W17", "W24", "W09"}
    verify(all(ids(primary=True, style=keyword) == standard for keyword in
               ("南大研会标准模版", "南大研会标准模板", "紫框", "紫色细线框", "双辟邪"))
           and ids(primary=True, style="紫框", motion="横滑") == {"W09", "W17", "W30"}
           and ids(primary=True, terms=["获奖作品导览", "双辟邪"]) == {"W09"}
           and ids(primary=True, style="双徽渐变") == {"W40"}, "跨栏目标准模版检索或扩展稿隔离有误")
    studied = {r["id"] for r in notes if r.get("role") in ("primary", "history", "series")
               and r.get("approach") in ("模板为主", "混合制作")} - standard
    verify(len(studied) == 45 and ids(style="非标参考") == studied
           and len(ids(style="原模板为主")) == 16 and len(ids(style="原混合制作")) == 29
           and len(ids(style="非标纪实稿")) == 22
           and ids(terms=["I01", "I02"]) == ids(style="专访双篇") == {"I01", "I02"}
           and ids(style="非标范例") == {"W10", "W13", "W14", "W25", "W43"}
           and all(r["hybrid"]["transfer"] and len(r["components"]) >= 3 for r in notes if r["id"] in studied),
           "非标正文样本、重点范例或组件说明不齐")
    todo = dict(read_batch.queue(ROOT / "references/samples.json"))
    verify(len(todo) == 50 and todo["W14"][0] == next(s['short_url'] for s in main if s["id"] == "W14"),
           "样本清单读取范围或短链接优先顺序有误")


def check_standard_layout():
    verify(len(standard_layout.verify_assets()) == 6, "标准模版通用原件不齐")
    # Local data only. No address in this fixture is requested.
    img = "https://img.xiumi.us/local-test/"
    lead = standard_layout.lead(img + "strip.webp", [standard_layout.body("同学的意见与建议")])
    line = standard_layout.divider(img + "rule.png")
    duo = standard_layout.divider(img + "duo.png", dual=True)
    col = lead["col1"]
    inner = col["items"][0]["col1"]
    mark, body = inner["items"]
    verify(col["style"]["borderWidth"] == "1px 6px 6px 1px" and
           col["style"]["padding"] == "16px 0" and inner["style"]["width"] == "90%" and mark["img1"]["style"]["width"] == "40%"
           and body["txt1"]["style"]["fontSize"] == "14px" and
           body["txt1"]["style"]["lineHeight"] == 2 and body["txt1"]["style"]["textIndent"] == "2em" and
           standard_layout.body("居中", center=True)["txt1"]["style"]["textIndent"] == "0" and
           line["img1"]["style"]["width"] == "70%" and duo["img1"]["style"]["width"] == "30%",
           "标准模版导语或徽记参数有误")
    news = native.build({"layout": "standard", "news": True, "blocks": [
        {"type": "standard_heading", "lines": "章节小标题"},
        {"type": "standard_panel", "items": ["纪实新闻稿", {"type": "caption", "lines": "图片说明"}]}]})
    sign, paper = news["slices"]
    verify(sign["col1"]["style"]["borderWidth"] == "1px 1px 4px"
           and paper["col1"]["style"]["backgroundColor"] == "#FFFFFF", "标准题签或正文框异常")
    body_text, caption_text = (n["txt1"]["style"] for n in native.walk([paper]) if "txt1" in n)
    verify(body_text["fontSize"] == "14px" and caption_text["fontSize"] == "12px"
           and all(t["lineHeight"] == 2 and t["letterSpacing"] == "1px"
                   and t["marginTop"] == t["marginBottom"] == "0" for t in (body_text, caption_text))
           and native.typography.image_sizes(1080, 360) == {"body": 42, "caption": 36, "credits": 36},
           "新闻稿字号间距或创意稿入图字号换算有误")
    inventory = native.inventory(native.pack([lead, line, duo]))
    verify(inventory["text"] == ["同学的意见与建议"] and len(inventory["images"]) == 3,
           "标准模版组装丢失原文或图片")


def check_hybrid():
    if __package__:
        from . import body_layout as audit, page_review
    else:
        import body_layout as audit, page_review
    bad, _ = page_review.review(375, 812, 153, [(0, 0, 14, 14)])
    good, _ = page_review.review(375, 812, 406, [(15, 15, 15, 15)])
    verify(len(bad) == 2 and not good, "标题封面或框外铺底的实测检查失效")
    src = "https://img.xiumi.us/local-test/media.png"
    group = [native.photo(src, size=(16, 9)), native.picture(src, size=(4, 3))]
    verify(audit.check_media(native.pack([native.row([[p] for p in group])])).issues
           and not audit.check_media(native.pack([native.slides(group)])).issues,
           "静态双横图与横滑图组区分失效")
    chosen = native.row([[p] for p in group], layout_source="manuscript")
    verify(not audit.check_media(native.pack([chosen])).issues
           and page_review.interactions([(16, 9, 4, 3)] * 2, specified_groups=[1])[0],
           "指定图组与默认排法未能分开核对")
    verify(page_review.interactions(links=2, cues=["arrow", "missing"])[0]
           and not page_review.interactions(links=2, cues=["arrow", "text"])[0],
           "逐个链接入口的可见提示检查失效")
    runs = [{"text": "报名，"}, {"text": "报名", "bold": True}, {"text": "。"}]
    opening = native.in_section(native.wrap([native.paragraph(runs),
                                            native.paragraph(runs, theme_color="#752144")]),
                                "opening", theme_color="#244754")
    closing = native.in_section(native.wrap([native.paragraph(runs), native.paragraph(runs)],
                                            {"backgroundColor": "#E6F5E9"}),
                                "closing", theme_color="#E6F5E9")
    paper = native.pack([opening, native.paragraph(runs, section="body"), closing], layout="documentary")
    first, second, middle, tail, last = (n["txt1"]["text"] for n in native.walk(paper["slices"]) if "txt1" in n)
    verify(native.inventory(paper)["text"] == ["报名，报名。"] * 5 and "color:#244754;" in first
           and "color:#752144;" in second and "color:" not in middle
           and 'font-weight:700;">报名</strong>。' in middle and tail == last
           and "color:#" in last and "#E6F5E9" not in last, "原稿加粗、分区主题色或同底色加深异常")
    photo = "https://img.xiumi.us/local-test/example.jpg"
    group = native.content_column([native.paragraph("导语", news=True), native.photo(photo),
                                   native.caption("现场", news=True), native.photo(photo),
                                   native.caption("合影"), native.paragraph("下文", box={"paddingTop": "8px"})])
    gaps = [part["_comp"]["style"].get("paddingTop") for part in group["col1"]["items"]]
    verify(gaps == [None, "10px", "5px", "10px", "5px", "8px"]
           and page_review.photo_gaps([("photo", "caption", 4)])[0]
           and not page_review.photo_gaps([("body", "photo", 12)])[0], "实拍图文最小间距有误")
    parts = [native.wrap([native.text("第一段"), native.picture(photo),
                          native.text("图注", {"fontSize": "12px"})],
                         {"backgroundColor": "#fff", "border": "1px solid #426888"}),
             native.wrap([native.text("第二段")], {"backgroundColor": "#ebf3f9", "padding": "12px"})]
    data = native.pack(parts)
    check = audit.check_native(data, article=False).require()
    contents = native.inventory(data)
    verify(check.frames == 2 and check.captions == 1 and contents["images"] == [photo]
           and contents["text"] == ["第一段", "图注", "第二段"], "自制正文框或可编辑图文不齐")
    broken = audit.check_native(native.pack(parts + [native.text("漏在框外的图注", {"fontSize": "12px"})]),
                                article=False)
    verify(broken.issues.get("白底缺彩色外框") == [check.count + 1], "未拦下落单图注")


def check_brand():
    """Check real assembly and the regression where the closing label was handwritten."""
    base = "https://img.xiumi.us/local-test/"
    cfg = dict(opening=base+"opening.gif", follow=base+"follow.gif",
               credits={"美编": None, "责编": None, "审核": None}, allow_pending=True)
    data = native.build({"blocks": [
                        {"type": "picture", "src": base+"cover-with-title.png"},
                        {"type": "paragraph", "lines": "本期导语",
                         "box": {"padding": "16px", "backgroundColor": "#edf7fa"}},
                        {"type": "group", "items": ["本期正文"],
                        "box": {"padding": "12px 4%", "backgroundColor": "#edf7fa"},
                        "style": {"padding": "16px", "border": "1px solid #4d62b1",
                                  "backgroundColor": "#fff"}}], "brand": cfg})
    brand.verify_brand(data, opening=cfg["opening"], follow=cfg["follow"])
    verify("南大研会" in native.proof(data, article=True), "整稿校对页缺少落款")
    from_source = {"供稿": "本期单位", "文编": ["甲一", "乙二"]}
    answers = {"美编": "丙三"}
    blank = ["责编", "审核"]
    expected = ["供稿丨本期单位", "文编丨甲一、乙二", "美编丨丙三", "责编丨", "审核丨"]
    combined = brand.apply_brand([native.paragraph("本篇正文")], cfg["opening"], cfg["follow"],
                                 answers, source_credits=from_source, blank_roles=blank)
    brand.verify_brand(native.pack(combined), expected_lines=expected)
    verify(brand.roster.review("美编丨甲一\n责编丨乙二")["missing"] == ["审核"], "未能只补问原稿缺项")
    markup = brand.nameplate_html()
    verify(markup.count("#ebd089") == 2 and markup.count("border-width:2px 0 0") == 2 and
           "#6a005f" in markup and markup.count("南大研会") == 1, "HTML 双黄线落款不完整")
    for column in ("col1", "col3", "manual"):
        broken = json.loads(json.dumps(data))
        footer = broken["slices"][-1]["col1"]["items"]
        if column == "manual":
            footer[0] = native.text("南大研会", {"textAlign": "center", "color": "#6a005f"})
        else:
            del footer[0][column]["style"]["borderColor"]
        try:
            native.proof(broken)
        except ValueError as err:
            verify("apply_brand()" in str(err), "缺线时应提示复用内置落款")
        else:
            raise ValueError("未识别缺少黄线的手写落款或丢失的单侧黄线")


def check_transfer():
    if __package__:
        from . import manuscript, xiumi_bridge, xiumi_clipboard_win as clipboard, xiumi_paste_check
    else:
        import manuscript, xiumi_bridge, xiumi_clipboard_win as clipboard, xiumi_paste_check
    template = xiumi_bridge.TEMPLATE.read_text('utf-8')
    verify(template.count('@@DATA@@') == 1 and 'clipboardData.setData(config.mime, payload)' in template
           and 'dt.getData(mime)' in template and 'innerHTML' not in template,
           '秀米本机回读页面缺少专用格式写入或验证')
    sample = '南大\\n图文🌿'
    verify(clipboard.decode(clipboard.encode(sample)) == sample and '画布正文输入区' in template
           and 'config.direct' in template, '秀米专用格式、直写路径或正文焦点提示缺失')
    assess = xiumi_paste_check.assess
    verify("doubaowork" in xiumi_bridge.CLIENTS and "config.desktopStep" in template
           and "系统级 Ctrl+V" in xiumi_bridge.DOUBAO_STEP and assess(0, 4, "unchanged") == "increased"
           and assess(1, 1) == "hold" and assess(1, 1, "complete") == "complete",
           "豆包工作桌面粘贴指引或防重复判断缺失")
    names = ('nju-opening.gif', 'nju-follow.gif')
    files = manuscript.manifest([ROOT / 'assets' / name for name in names])
    verify(len(files) == 2 and len({x['key'] for x in files}) == 2 and
           all(re.fullmatch(r'[0-9a-f]{32}-sz_[0-9]+', x['key']) for x in files),
           '上传素材标记未能区分两份原件')


def check_share_cover():
    if __package__:
        from . import share_cover as cover
    else:
        import share_cover as cover
    verify(cover.seal_bytes().startswith(b"\xff\xd8\xff"), "分享封面印章原件不符")
    verify(cover.WIDE == (900, 383) and cover.SQUARE == (383, 383) and cover.PAIR == (1283, 383),
           "分享封面三种尺寸有误")
    for layout in ("standard", "documentary"):
        for alias in ("南大研会", "南大研究生会", "南京大学研会", "南京大学研究生会"):
            verify(cover.needs_seal(layout, {"供稿": alias + "某中心"}), "漏掉校级研会供稿")
        verify(not cover.needs_seal(layout, {"来源": ["南大文学院研会", "南京大学物理学院研究生会"],
                                            "图片来源": "南大研会"}), "不应对院级稿件或无关岗位用印")
    verify(cover.needs_seal("creative", {}) and cover.positions(False, None) == [], "创意稿或无章判断异常")
    for size in range(38, 51):
        tops = (size - 15, size + 7)
        positions = cover.positions(True, size, tops, (134, 158))
        verify(len(positions) == 2 and all(s == size and y == top and abs(2*x + s - width) <= 1
               for (x, y, s), width, top in zip(positions, (900, 383), tops)),
               "两版印章须同尺寸、水平居中，分别按构图选择距顶位置")
    template = (ROOT / "assets/share-cover.template").read_text("utf8")
    verify(all(template.count(key) == 1 for key in ("@@CONFIG@@", "@@TITLE_RULE@@")),
           "分享封面离线合成页缺少合成数据或主标题提示")


def check():
    check_share_cover()
    check_transfer()
    check_html()
    check_reader()
    check_read_paths()
    check_standard_layout()
    check_hybrid()
    check_brand()
    for platform, backend, targets in (
            ('win32', 'edge', ['webkit']),
            ('darwin', 'safari', ['--only-shell', 'chromium']),
            ('linux', 'bundled', ['--only-shell', 'webkit', 'chromium'])):
        single=('edge', []) if platform=='win32' else ('bundled', ['--only-shell','chromium'])
        verify(browser_check.browser_recipe(platform)==('iab', []), f'{platform} 日常排版不应选择独立浏览器')
        verify(browser_check.browser_recipe(platform, automation=True)==single, f'{platform} 独立测试配置错误')
        verify(browser_check.browser_recipe(platform, dual=True) == (backend, targets),
               f'{platform} 双内核诊断安装项不符合预期')
    assets = brand.verify_assets()
    for doc in [ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
        for rel in re.findall(r"\[[^\]]+\]\(([^ )]+)\)", doc.read_text("utf-8-sig")):
            if rel.startswith(("https://", "#")):
                continue
            local = (doc.parent / rel).resolve()
            verify(ROOT in local.parents and local.is_file(), f"{doc.name} 的引用有误，请检查 {rel}")
    for name in ["agents/openai.yaml", "scripts/update_skill.py", "scripts/release.json",
                 "scripts/recover_update.py", "scripts/install.py", "scripts/xiumi_check.py",
                 "references/clients.md", "references/update.md", "references/workbuddy.md",
                 "references/doubaowork.md", "scripts/xiumi_paste_check.py",
                 "references/xiumi-transfer.md", "scripts/xiumi_bridge.py", "scripts/manuscript.py", "scripts/credits.py",
                 "scripts/workbuddy_upload.py", "assets/xiumi-bridge.template",
                 "scripts/examples.py", "scripts/inspect_layout.py", "scripts/body_layout.py", "scripts/typography.py",
                 "references/hybrid-layout.md", "scripts/page_review.py",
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
    check_edition(notes)
    tabs = motion.snap_pages([native.wrap([native.text(v)]) for v in ("第一页", "第二页")])
    base = "https://img.xiumi.us/local-test/"
    chapter = motion.fold("testA", [tabs], fixed_px=132, closed=base+"a.png", opened=base+"b.png",
                          bottom=base+"c.png", head_height=180, bottom_height=150)
    stats = motion.audit(native.pack([chapter]))
    verify(stats["ids"] == stats["referenced_ids"] == 3 and stats["snap_pages"] == [2],
           "展开、收起、页尾或两页横滑组件有误")
    photos = [base + str(i) + ".jpg" for i in range(9)]
    grid = gallery.nine_grid("testB", photos, ratios=(4, 3))
    free = gallery.zoom("testC", photos[:2], height=800, regions=[(0, 0, 600, 800), (600, 0, 480, 480)])
    switch = selector.selector(
        "testD", [photos[:2], photos[2:4]], height=1200, index=base+"i.png", controls=base+"j.png",
        entries=[(0, 0, 540, 1200), (540, 0, 540, 1200)], back=(0, 0, 240, 180),
        groups=[(240, 0, 420, 180), (660, 0, 420, 180)], pages=[(0, 960, 540, 240), (540, 960, 540, 240)],
        panel=(0, 180, 1080, 780))
    combined = native.pack([chapter, grid, free, switch])
    stats = motion.audit(combined)
    verify(stats["ids"] == stats["referenced_ids"] == 3 + 18 + 4 + 9, "交互触发或复位编号有误")
    verify(all("<text" not in n["editableSVG"]["htmlCode"] for n in native.walk(combined["slices"])
               if "editableSVG" in n), "通用交互不应写入固定字样")
    verify(not native.text("原文")["txt1"]["style"], "原生文字应使用本篇样式")
    print(f'离线检查通过。已核对 {len(assets)} 份原版动图、{len(notes)} 条笔记、文档引用和基础交互结构。')
    print("已核对秀米专用格式编码和正文焦点提示，自检不访问剪贴板。")
    print("已核对分享封面尺寸、校院供稿、创意稿用印、印章原件、两版同尺寸水平居中和独立顶距。")
    print("已核对 W/X 主样本与对照稿、版式与动作检索、三幅画面记录、触发时序与横滑分组。")
    print("已核对正文局部加粗、开头和结尾部分多段着色、同底色加深和中间段落原字色。")
    print("已核对原稿指定图组、静态双横图、横滑区分和逐处点击提示检查。")
    print("已核对南大研会标准模版的六篇同款、六个装饰原件、独立题签、白底正文框和 90% 图文栏。")
    print("已核对 45 篇非标参考、自制图文的可编辑性、白色内页彩框、漏框图注与纪实稿段首及非标带字封面、无框前言和正文框检查。")
    print("已核对秀米本机页的复制与回读代码、两份品牌原件的文件标记。没有操作系统剪贴板或上传图片。")
    print("已核对署名只问缺项、原稿与补充名单的合并、指定留空、内置首尾组装及双黄线检查。")
    print("已核对微信检测页脚本和许可、wechat-layout 全部 25 条规则编号、提取、候选稿及单按钮复制往返。")
    print("已核对全量读取、SVG、样式、隐藏层、动画、子链接选择、预览隔离、短链优先、长链回退与验证页排除。")
    print("已核对 Windows、macOS 和 Linux 的浏览器测试配置。本次未访问账号或启动浏览器，实机结果请另跑交互测试。")


if __name__ == "__main__":
    check()
