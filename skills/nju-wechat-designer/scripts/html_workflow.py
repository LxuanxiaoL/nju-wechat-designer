"""微信 HTML 联合检查。只用标准库，正文作为数据读取。用 --serve 启动本地浏览器检测页。"""
import argparse
import collections
from decimal import Decimal, localcontext
import hashlib
import html
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import plistlib
from pathlib import Path
import re
import secrets
import sys
import time

sys.dont_write_bytecode = True
if __package__:
    from .vendor.wechat_layout import validate
else:
    from vendor.wechat_layout import validate

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 42_000_000
PRIVATE = re.compile(r'(?i)(?:pass_ticket|tempkey|exportkey|stage_ticket|sessionid|openid|appmsg_token|access_token|token|authkey)\s*(?:=|%3d)')
SHELL = re.compile(r'(?i)(?:id\s*=\s*["\']js_article["\']|mp\.weixin\.qq\.com/cgi-bin/)')
HELPER = re.compile(r'\bconst\s+article\s*=\s*(?=")')
VOID = validate.VOID


class Positions(HTMLParser):
    """保留原标签大小写、SVG 属性和空白。禁止将解析树重序列化为正文。"""
    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.starts = [0] + [i.end() for i in re.finditer('\n', source)]

    def source_offset(self):
        row, col = self.getpos()
        return self.starts[row - 1] + col


class Boundaries(Positions):
    def __init__(self, source):
        super().__init__(source)
        self.selected = {}
        self.active = {}

    def handle_starttag(self, tag, attrs):
        for target in self.active.values():
            if tag == target[0]:
                target[1] += 1
        ident = dict(attrs).get('id')
        key = ident if ident in ('js_content', 'wenyan') else 'body' if tag == 'body' else ''
        if key and key not in self.active and key not in self.selected and tag not in VOID:
            self.active[key] = [tag, 1, self.source_offset() + len(self.get_starttag_text())]

    def handle_endtag(self, tag):
        for key, target in list(self.active.items()):
            if tag == target[0]:
                target[1] -= 1
                if not target[1]:
                    self.selected[key] = self.source[target[2]:self.source_offset()]
                    del self.active[key]


def extract(raw):
    raw = raw.lstrip('\ufeff')
    if not raw.strip():
        raise ValueError('文件为空。')
    if '<template id="prepared">' in raw[:25000] and '微信图文联合检测' in raw[:1000]:
        raise ValueError('这是检测器，请改选待粘贴正文。')
    probe = raw[:30000]
    m = HELPER.search(probe)
    if m and re.search(r'<script\b', probe[:m.start()], re.I) and not SHELL.search(probe):
        try:
            value, _ = json.JSONDecoder().raw_decode(raw, m.end())
            if isinstance(value, str) and re.search('<[a-z]', value, re.I):
                return value, '复制页内的正文'
        except ValueError:
            pass
    # 只有识别到页面或已知正文包装器才解析页面外壳。
    if re.search(r'(?i)<(?:!doctype|html\b|head\b|body\b)|\bid\s*=\s*["\x27]?(?:js_content|wenyan)\b', raw):
        finder = Boundaries(raw)
        finder.feed(raw)
        finder.close()
        for key, desc in [('js_content', '微信预览正文'), ('wenyan', '文颜正文'), ('body', '网页正文')]:
            if key in finder.active:
                raise ValueError('正文容器未闭合，请使用完整预览页或正文片段。')
            if key in finder.selected:
                if key == 'body' and SHELL.search(raw[:180000]):
                    raise ValueError('未识别到微信文章正文，请选择加载完成的文章预览，勿传后台页面。')
                content = finder.selected[key]
                if not content.strip():
                    raise ValueError('未找到正文，请用加载完成的文章预览。')
                return content, desc
        if re.search(r'(?i)<(?:!doctype|html\b|head\b)', raw):
            raise ValueError('无法定位 body，请单独导出正文。')
    if SHELL.search(raw[:180000]):
        raise ValueError('未识别到文章容器，请勿传后台页面。')
    return raw, '正文片段'


def read_article(path):
    if path.suffix.lower() == '.webarchive':
        if path.stat().st_size > 256 * 1024 * 1024:
            raise ValueError('存档超过 256 MB，请单独导出正文。')
        try:
            with path.open('rb') as stream:
                main = plistlib.load(stream)['WebMainResource']
            data = main['WebResourceData']
            enc = str(main.get('WebResourceTextEncodingName') or 'utf-8').lower()
            if enc not in ('utf-8','utf8','utf-16','utf-16le','utf-16be','gbk','gb18030','gb2312'):
                raise ValueError('暂不支持该存档的字符编码，请导出 UTF-8 正文。')
            if not isinstance(data,bytes) or len(data)>MAX_BYTES or 'html' not in str(main.get('WebResourceMIMEType','text/html')).lower():
                raise ValueError('主文档不是有效 HTML 或大于 40 MB。')
            return extract(data.decode(enc))
        except (KeyError,TypeError,plistlib.InvalidFileException,UnicodeError) as error:
            raise ValueError('无法提取存档主文档，请核对网页文件。') from error
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('文件超过 40 MB，请分章检查。')
    return extract(path.read_bytes().decode('utf-8-sig'))


class LocatedChecker(validate.Checker):
    """调用未修改的上游规则，只补充行号和同标签序号，避免把网页参数写进摘要。"""
    def __init__(self):
        super().__init__()
        self.in_body = True
        self.ordinals = collections.Counter()
        self.locations = []
        self.at = ''

    def handle_starttag(self, tag, attrs):
        self.ordinals[tag] += 1
        self.at = '%s #%d' % (tag, self.ordinals[tag])
        super().handle_starttag(tag, attrs)
        if tag not in VOID:
            self.stack[-1]['where'] = self.at

    def handle_endtag(self, tag):
        self.at = ''
        super().handle_endtag(tag)

    def evaluate(self, frame):
        self.at = frame.get('where', '')
        super().evaluate(frame)

    def add(self, level, code, line, detail=''):
        super().add(level, code, line, detail)
        self.locations.append('' if code == 'W09' else self.at)


def check(fragment):
    checker = LocatedChecker()
    checker.feed(fragment)
    checker.close()
    counts = collections.Counter()
    groups = {}
    for item, location in zip(checker.issues, checker.locations):
        code, level = item['code'], item['level']
        counts[level] += 1
        group = groups.setdefault(code, dict(code=code, level=level, count=0, places=[]))
        group['count'] += 1
        if len(group['places']) < 10:
            group['places'].append(dict(line=item['line'], at=location))
    return dict(engine='python', fail=counts['FAIL'], warn=counts['WARN'],
                groups=[groups[k] for k in sorted(groups)])


# 只化简可以精确求值的常量。混合单位、嵌套表达式、动态变量和负整数百分比留给人工。
NUMBER = r'([+-]?(?:\d{1,12}(?:\.\d{1,12})?|\.\d{1,12}))'
UNIT = r'(px|em|rem|vw|vh|%|deg|s|ms)?'
CALC = re.compile(r'(?<![\w-])calc\(\s*' + NUMBER + UNIT + r'(\s+[+-]\s+|\s*\*\s*)' + NUMBER + UNIT + r'\s*\)', re.I)
ATTR = re.compile(r"""\s+([^\s"'<>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>\x60]+)))?""")
BLOCKED = re.compile(r'(?i)(?:url\s*\(|var\s*\(|["\x27\\&]|/\*|!important|(?:^|;)\s*--|expression\s*\()')


def simplify(match):
    a, u, op, b, v = match.groups()
    op = op.strip()
    u, v = u or '', v or ''
    if (op == '*' and u and v) or (op != '*' and u != v):
        return match.group()
    with localcontext() as ctx:
        ctx.prec = 64
        x, y = Decimal(a), Decimal(b)
        number = x * y if op == '*' else x + y if op == '+' else x - y
    unit = u or v
    if unit == '%' and number < 0 and number == int(number):
        return match.group()
    result = format(number, 'f') if number else '0'
    if '.' in result:
        result = result.rstrip('0').rstrip('.')
    return result + unit
class Candidate(Positions):
    def __init__(self, source):
        super().__init__(source)
        self.edits = []
        self.changes = []
        self.counters = collections.Counter()
        self.stack = []

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_starttag(self, tag, attrs):
        self.counters[tag] += 1
        pos, start = self.source_offset(), self.get_starttag_text()
        has = dict(attrs)
        style = has.get('style') or ''
        protected = bool(self.stack and self.stack[-1][1])
        protected = protected or tag in ('svg','math','table','template','script','style','code','canvas') or bool(
            re.search(r'(?i)(?:overflow[^:;]*:\s*(?:auto|scroll|hidden)|white-space\s*:\s*nowrap|position\s*:|animation\s*:|transition\s*:|(?:inline-)?(?:grid|flex)\b|transform\s*:)', style)
            or 'data-ignore-width' in has)
        if tag not in VOID:
            self.stack.append((tag, protected))
        if not start or tag in ('script','style','template') or len(style)>18000 or BLOCKED.search(style):
            return
        i = re.match(r'<[^\s/>]+',start)
        if not i:
            return
        j = i.end()
        spans = []
        while j < len(start):
            attr = ATTR.match(start,j)
            if not attr:
                break
            if attr[1].lower()=='style':
                if attr[2] is None and attr[3] is None:
                    return
                spans.append(attr.span(2 if attr[2] is not None else 3))
            j = attr.end()
        if start[j:].strip() not in ('>','/>') or len(spans)>1 or ('style' in has and not spans):
            return
        if spans and start[spans[0][0]:spans[0][1]] != style:
            return
        result = CALC.sub(simplify, style)
        ops = ['常量算式求值'] if result != style else []
        # 不改变滑动、定位、图片或图层容器的宽度。仅处理没有子标签的普通文本块。
        if not protected and tag in ('section','div','p','pre'):
            content = re.compile(r'([^<]*)</'+tag+r'\s*>',re.I).match(self.source,pos+len(start))
            plain = content and validate.NOT_TEXT.sub('',html.unescape(content[1]))
            props = [k for k,v in validate.parse_style(result)]
            if plain and props.count('width') == 1 and not set(props).intersection(
                    ('min-width','max-width','height','min-height','max-height','display','float','box-sizing',
                     'margin','margin-left','margin-right','margin-inline','background-image','aspect-ratio')):
                def fix_width(m):
                    if Decimal(m[2]) <= 677:
                        return m[0]
                    ops.append('纯文本块适配窄屏')
                    return m[1]+'100%;box-sizing:border-box'
                result = re.sub(r'((?:^|;)\s*width\s*:\s*)(\d{1,12}(?:\.\d+)?)px(?=\s*(?:;|$))',fix_width,result,flags=re.I)
            if plain and tag=='pre' and 'white-space' not in props:
                ops.append('预格式文字换行')
                result = result.rstrip('; ') + (';' if result.strip('; ') else '') + 'white-space:pre-wrap'
        if not ops:
            return
        if spans:
            b,e = spans[0]
            self.edits.append((pos+b,pos+e,result))
        else:
            self.edits.append((pos+j,pos+j,' style="'+result+'"'))
        for op in ops:
            self.changes.append({'line':self.getpos()[0],'at':tag+' #'+str(self.counters[tag]),'operation':op})


def optimize(source):
    candidate = Candidate(source)
    candidate.feed(source)
    candidate.close()
    pieces = []
    prev = 0
    for start, end, value in candidate.edits:
        pieces.extend([source[prev:start], value])
        prev = end
    pieces.append(source[prev:])
    return ''.join(pieces),candidate.changes


def copy_page(source):
    template = (ROOT/'assets/copy-page.template').read_text('utf-8')
    data = json.dumps(source,ensure_ascii=True).replace('<',r'\u003c').replace('>',r'\u003e')
    page = template.replace('__ARTICLE_JSON__',data)
    if extract(page)[0] != source:
        raise ValueError('复制页与正文不一致。')
    return page


def prepared_page(job):
    page = (ROOT/'assets/wechat-preflight.html').read_text('utf-8')
    key = '<template id="prepared"></template>'
    if page.count(key)!=1:
        raise ValueError('联合检测页缺少数据入口。')
    text = html.escape(json.dumps(job,ensure_ascii=False,separators=(',',':')),quote=False)
    return page.replace(key,'<template id="prepared">'+text+'</template>').encode('utf-8')


def serve_once(page, timeout=150, *, delivered_message=None):
    """只响应一条本机随机路径，不公开目录、不留文件、不接受上传。"""
    route = '/'+secrets.token_urlsafe(24)
    class Report(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            if self.path != route or self.headers.get('Host')!=host:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            self.server.delivered = True

        def setup(self):
            super().setup()
            self.connection.settimeout(5)

    with HTTPServer(('127.0.0.1',0),Report) as server:
        host = '127.0.0.1:%d' % server.server_port
        server.delivered = False
        server.timeout = 1
        print('http://'+host+route,flush=True)
        until = time.monotonic()+timeout
        while not server.delivered and time.monotonic()<until:
            server.handle_request()
        if not server.delivered:
            raise ValueError('本机预览未在时限内打开。重新运行 --serve 可取新地址。')
        print(delivered_message or '检测页已交给浏览器。本机服务已结束，请在页面核对结构检测完成状态。')


def digest(article):
    return hashlib.sha256(article.encode('utf8')).hexdigest()


def write_new(path,data):
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open('xb') as f:
        f.write(data.encode('utf8'))


def print_result(label, report):
    print('%s · wechat-layout 原版  FAIL %d  WARN %d' % (label,report['fail'],report['warn']))
    for g in report['groups']:
        place = g['places'][0]
        print('  %s × %d  第 %d 行 %s' % (g['code'],g['count'],place['line'],place['at']))
def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path,help='UTF-8 正文、复制助手、存稿 HTML 或 Safari WebArchive')
    p.add_argument('--layout',choices=('documentary','standard','creative'),
                   help='本号整稿核对主题框、白色内页与图注。非标纪实稿另查文内开场和框外铺底。仅排查旧网页技术问题时省略')
    p.add_argument('--news',action='store_true',help='仅纪实新闻稿，配合 --layout documentary 或 standard 核对字号与间距')
    p.add_argument('--specified-group',action='append',type=int,default=[],metavar='N',
                   help='本期明确指定排法的图组，按当前结构报告中的图组序号指定，可重复')
    p.add_argument('--saved-specified-group',action='append',type=int,default=[],metavar='N',
                   help='另按保存稿报告标明本期明确指定排法的图组，不沿用原序号')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--saved',type=Path,help='同一稿的微信保存后预览，配合 --serve 运行对照')
    mode.add_argument('--optimize',type=Path,metavar='NEW_HTML',help='另存保守优化候选，不覆盖任何已有文件')
    p.add_argument('--copy',type=Path,metavar='NEW_HTML',help='另存单按钮复制网页，使用本次检测的正文或候选')
    p.add_argument('--report',type=Path,metavar='NEW_JSON',help='另存 Python 规则摘要。完整联合报告用检测页导出')
    p.add_argument('--serve',action='store_true',help='打开打印的本机地址，自动运行微信官方、社区及本号校验')
    args = p.parse_args(argv)
    if (args.specified_group or args.saved_specified_group) and not args.layout:
        p.error('指定图组须同时提供 --layout')
    if args.saved_specified_group and not args.saved:
        p.error('保存稿图组须同时提供 --saved')
    if args.news and args.layout not in ('standard','documentary'):
        p.error('--news 仅限纪实新闻稿，须配合 --layout documentary 或 standard')
    if args.saved and not args.serve:
        p.error('保存对照需同时使用 --serve，或直接打开 assets/wechat-preflight.html 选两份文件。')
    dest = [x.resolve() for x in (args.optimize,args.copy,args.report) if x]
    if len(set(dest))!=len(dest) or any(x.exists() for x in dest):
        p.error('输出路径必须互不相同且尚不存在，请另选文件名。')
    if any(x.suffix.lower() not in ('.html','.htm') for x in (args.optimize,args.copy) if x):
        p.error('候选正文与复制页的输出文件请使用 .html 后缀。')
    if args.report and args.report.suffix.lower()!='.json':
        p.error('摘要请使用 .json 后缀。')
    source, kind = read_article(args.source)
    native = check(source)
    print_result(kind,native)
    fragment = source
    job = {'name':kind,'native':native,'source':source}
    report = {'scope':'仅 wechat-layout 原版。微信官方结构、本号风险与保存对照见联合检测页。',
              'sha256':digest(source),'layout':native}
    if args.saved:
        saved, skind = read_article(args.saved)
        job.update(saved=('<div id="js_content">'+saved+'</div>') if skind=='微信预览正文' else saved,
                   savedName='保存后 · '+skind)
        report['savedSha256'] = digest(saved)
    if args.optimize:
        fragment, edits = optimize(source)
        after = check(fragment)
        job = {'source':fragment,'name':'优化候选稿' if edits else '候选稿 · 未自动改动',
               'native':after,'before':job,'changes':edits}
        report.update(candidateSha256=digest(fragment),candidate=after,changes=edits)
        print_result('候选',after)
        print('自动改动 %d 项。请检查剩余问题与原稿交互。' % len(edits))
    if args.layout:
        if __package__:
            from . import body_layout
        else:
            import body_layout
        visual = body_layout.check_html(fragment, layout=args.layout, article=True, news=args.news,
                                        specified_groups=args.specified_group)
        print('正文结构', visual.summary())
        report['bodyLayout'] = vars(visual)
        if args.saved:
            saved_visual = body_layout.check_html(saved, layout=args.layout, article=True, news=args.news,
                                                  specified_groups=args.saved_specified_group)
            print('保存后正文结构', saved_visual.summary())
            report['savedBodyLayout'] = vars(saved_visual)
        if args.optimize or args.copy:
            visual.require()
    if args.optimize or args.copy:
        if PRIVATE.search(html.unescape(fragment)):
            raise ValueError('检测到会话参数。请先把临时链接换成可交付的公开地址，原始预览仅用于对照。')
        if any(i['code'] in ('F01','F02','F03') for i in job['native']['groups']) or re.search(
                r'(?i)<(?:foreignObject|embed|iframe|object|script|template)\b|(?:javascript|vbscript)\s*:',html.unescape(fragment)):
            raise ValueError('正文含脚本、事件或外部控件。先使用只读检测并核对内容，不生成可打开的副本。')
        if kind=='微信预览正文':
            raise ValueError('微信存稿仅用于检查。请在粘贴前的正文或复制页上另存修改稿。')
    helper = copy_page(fragment) if args.copy else None
    if args.optimize:
        write_new(args.optimize,fragment)
    if args.copy:
        write_new(args.copy,helper)
    if args.report:
        write_new(args.report,json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    if args.serve:
        serve_once(prepared_page(job))
    else:
        print('当前只运行了 Python 校验。用 --serve 并打开本机地址运行官方检测和本号复核。')
    if args.layout and (visual.issues or (args.saved and saved_visual.issues)):
        return 1
    return 0


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, RecursionError) as error:
        print('无法完成检查。'+str(error), file=sys.stderr)
        sys.exit(2)
