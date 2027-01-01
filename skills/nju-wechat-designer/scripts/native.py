"""Build editable Xiumi v5 clipboard components, offline. Stdlib, Python 3.10+."""
from __future__ import annotations
import argparse, html, json, re, secrets, string
from math import isfinite as _finite
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl
from html.parser import HTMLParser

if __package__:
    from . import xiumi_check, typography
else:
    import xiumi_check, typography

MIME="application/xiumi-comps; category=paper.comp"
BOX={"marginTop":"0","marginBottom":"0","marginLeft":"0","marginRight":"0"}
GROUP={"display":"flex","flexDirection":"row","flexWrap":"nowrap","justifyContent":"flex-start","textAlign":"left"}
COL={"width":"100%","maxWidth":"100%","minWidth":"0%","flex":"0 0 auto","height":"auto","verticalAlign":"top","alignSelf":"flex-start"}

def valid_url(raw, *, image=False):
    if not isinstance(raw,str) or re.search(r"""[<>"'\\\x00-\x20]""",raw):
        raise ValueError("链接缺失或含有非法字符")
    u=urlsplit(raw)
    if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (443,None):
        raise ValueError("请提供公开 https 正文链接或已上传的图片地址")
    if image and not (u.hostname=="img.xiumi.us" or u.hostname.endswith(".xiumi.us")):
        raise ValueError("图片请先上传到秀米图库，填写界面显示的秀米图片地址")
    for k,v in parse_qsl(u.query,keep_blank_values=True):
        if re.search(r"token|ticket|session|auth|secret|password|signature|key$|^code$|^pass|^uin|^cookie",k,re.I):
            raise ValueError("请移除登录态或带签名参数的链接")
    return raw

def comp(tpl,menu,style=None,**constraint):
    uid='comp-'+''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(16))
    return {"constraint":{"opMenu":{menu:True},"pose":{"resize":"h"},**constraint},
            "pose":{"position":"static","width":None,"height":None},
            "style":{**BOX,**(style or {})},"tplId":"paper-cp:"+tpl,"_$uuid":uid}

def _rich(lines):
    return isinstance(lines, list) and any(isinstance(item, dict) for item in lines)


def _text_rows(lines, *, body=False):
    """Strings are separate paragraphs. A list of Word text runs shares one paragraph."""
    if isinstance(lines, str):
        lines = [lines]
    if not isinstance(lines, list) or not lines:
        raise ValueError("lines 须为文字、自然段数组或行内文字片段数组")
    rich = _rich(lines)
    rows = [[]]
    for index, item in enumerate(lines):
        if rich:
            if (not isinstance(item, dict) or set(item) - {"text", "bold"}
                    or not isinstance(item.get("text"), str)
                    or type(item.get("bold", False)) is not bool):
                raise ValueError("行内片段只接收 text 字符串和可选的 bold 布尔值，图片和待核项须另排")
            value, bold = item["text"], item.get("bold", False)
        else:
            if not isinstance(item, str):
                raise ValueError("lines 须为文字、自然段数组或行内文字片段数组")
            if index:
                rows.append([])
            value, bold = item, False
        for j, part in enumerate(value.split("\n")):
            if j:
                rows.append([])
            # Remove Word's manual indent only before the first visible character.
            if body and not rows[-1]:
                part = part.lstrip(" \t\u00a0\u3000")
            if part:
                rows[-1].append((part, bold))
    return rows


def _has_copy(lines):
    return any(value.strip() for row in _text_rows(lines) for value, _ in row)


_BOLD = '<strong style="font-weight:700;">'


def _inline(value, bold):
    escaped = html.escape(value, quote=False)
    return _BOLD + escaped + "</strong>" if bold else escaped


def text(lines,style=None,box=None,link=None,*,role=None,news=False):
    typography.validate(news,"documentary")
    if role not in (None,"label","heading","body","caption","credits") or (news and role is None):
        raise ValueError("新闻稿文字须明确用途，正文用 paragraph，图注用 caption，小标题用 heading，标签用 label")
    rows = _text_rows(lines, body=role == "body")
    if any(bold for row in rows for _, bold in row):
        # Do not let an all-bold template swallow the contrast between ordinary and bold text.
        style = {**(style or {}), "fontWeight": "normal"}
    # Role hints improve local checks. The visible style never depends on data attributes.
    mark_role = role in ("caption", "label", "heading") or news or (role == "body" and _rich(lines))
    tag = f'<p data-role="{role}"' if mark_role else '<p'
    if news and role not in ("label","heading"):
        tag+=' style="margin:0"'
        rows = [row for row in rows if any(value.strip() for value, _ in row)]
        if not rows:
            raise ValueError("新闻稿的正文、图注和署名不使用空段占位")
        style,box=typography.news_styles(role,style,box)
    def para(s):
        t=''.join(_inline(value, bold) for value, bold in s) or '<br>'
        if link: t='<a href="'+html.escape(valid_url(link),quote=True)+'" style="color:inherit;text-decoration:none;">'+t+'</a>'
        return tag+'>'+t+'</p>'
    item = {"_comp":comp("header/1-txt-normal","text-merged",box),
            "txt1":{"type":"text","text":''.join(map(para,rows)),
                    "style":dict(style or {}),"constraint":{}}}
    return _FlowBlock(item, role) if role in ("body", "caption") else item

def paragraph(lines,style=None,box=None,link=None,*,inherited_align="left",news=False,section=None,theme_color=None):
    """One native paragraph per line. The indent belongs to the text, never to the frame."""
    style=dict(style or {})
    align=style.get("textAlign",(box or {}).get("textAlign",inherited_align))
    style["textIndent"]="0" if str(align).strip().lower()=="center" else "2em"
    return in_section(text(lines,style,box,link,role="body",news=news), section, theme_color=theme_color)

def caption(lines,style=None,box=None,link=None,*,news=False):
    """图注不跟随正文缩进。普通稿继续使用本期设计。"""
    return text(lines,{**(style or {}),"textIndent":"0"},box,link,role="caption",news=news)

def picture(src,style=None,box=None,link=None,*,size=None):
    p={"_comp":comp("image/img-autowidth","crop-image-merged",{"textAlign":"center","lineHeight":"0",**(box or {})}),
       "img1":{"type":"image","src":valid_url(src,image=True),"style":{"width":"100%",**(style or {})},"constraint":{}}}
    if link: p["_comp"]["link"]=[{"href":valid_url(link)}]
    if size is not None:
        if (not isinstance(size, (list, tuple)) or len(size) != 2 or
                any(type(v) not in (int, float) or not 0 < v < float("inf") for v in size)):
            raise ValueError("图片 size 须为实际宽、高两个有限正数")
        p = _FlowBlock(p, None)
        p.image_size = tuple(size)
    return p

class _FlowBlock(dict):
    """Role is local to the builder. No custom keys are sent to Xiumi."""
    def __init__(self, data, role):
        super().__init__(data)
        self.role = role
        self.image_size = getattr(data, "image_size", None)
        self.layout_source = getattr(data, "layout_source", None)
        self.section = getattr(data, "section", None)
        self.theme_color = getattr(data, "theme_color", None)


def in_section(component, section, *, theme_color=None):
    """Mark the actual introduction, main body or closing without adding a visual wrapper."""
    if section not in (None, "opening", "body", "closing"):
        raise ValueError("section 请按排版分区填写 opening、body 或 closing")
    if theme_color is not None and (not isinstance(theme_color, str)
                                    or not re.fullmatch(r"#[0-9A-Fa-f]{6}", theme_color)):
        raise ValueError("请用 #RRGGBB 指定这一段的主题色")
    if section is None and theme_color is None:
        return component
    result = _FlowBlock(component, getattr(component, "role", None))
    if section is not None:
        result.section = section
    if theme_color is not None:
        result.theme_color = theme_color
    return result


def photo(src, style=None, box=None, link=None, *, size=None):
    """正文实拍，插画、装饰、首图和无缝拼接仍用 picture。"""
    return _FlowBlock(picture(src, style, box, link, size=size), "photo")


def _vertical_px(style, prop, side):
    """Read one vertical edge, respecting shorthand order. Leave relative units for preview."""
    value = "0"
    for key, raw in style.items():
        if key == prop:
            parts = re.findall(r"[\w-]+\([^()]*\)|\S+", str(raw))
            if not parts:
                return None
            value = parts[2] if side == "Bottom" and len(parts) >= 3 else parts[0]
        elif key == prop + side:
            value = str(raw)
    value = value.strip().lower()
    if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)px", value):
        return float(value[:-2])
    return 0.0 if re.fullmatch(r"0+(?:\.0+)?", value) else None


def _flow(items):
    """Apply each minimum once between vertical siblings, without changing paragraph margins."""
    # Keep the original list live for callers that edit an unchanged document after pack().
    result = items
    for i in range(1, len(items)):
        before, after = items[i-1], items[i]
        pair = getattr(before, "role", None), getattr(after, "role", None)
        minimum = typography.PHOTO_GAPS.get(pair)
        if minimum is None:
            continue
        upper, lower = before["_comp"]["style"], after["_comp"]["style"]
        pad_b, pad_t, mar_b, mar_t = (
            _vertical_px(s, prop, side) for prop in ("padding", "margin")
            for s, side in ((upper, "Bottom"), (lower, "Top")))
        if None in (pad_b, pad_t, mar_b, mar_t):
            continue
        # Adjacent positive margins can collapse. Only count the guaranteed space.
        margin = max(mar_b, mar_t) if min(mar_b, mar_t) >= 0 else mar_b + mar_t
        target = minimum - pad_b - margin
        if target > pad_t:
            if result is items:
                result = list(items)
            box = dict(lower)
            box.pop("paddingTop", None)
            box["paddingTop"] = f"{target:g}px"
            current = _FlowBlock(after, after.role)
            current["_comp"] = {**after["_comp"], "style": box}
            result[i] = current
    return result


def _items(items,field):
    if not isinstance(items,list) or not items:
        raise ValueError(f"{field} 须为非空列表")
    return items

def _components(items,field):
    for i,item in enumerate(_items(items,field)):
        if not isinstance(item,dict) or not isinstance(item.get("_comp"),dict) or not item["_comp"].get("tplId"):
            raise ValueError(f"{field}[{i}] 须为已生成的原生组件")

def _widths(styles):
    if not any("width" in s for s in styles): return
    total=0.0
    for i,s in enumerate(styles):
        width=s.get("width")
        if not isinstance(width,str) or not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)%",width.strip()):
            raise ValueError(f"columnStyles[{i}].width 须为百分比，指定列宽时请填写每一列")
        value=float(width.strip()[:-1])
        if not 0<value<=100: raise ValueError(f"columnStyles[{i}].width 须大于 0% 且不超过 100%")
        total+=value
    # pct() rounds thirds to six decimal places.
    if abs(total-100)>0.00001: raise ValueError(f"columnStyles 列宽须合计 100%，当前为 {total:.8g}%")

def row(columns,styles=None,box=None,*,layout_source=None):
    """Keep an explicit layout request local to this row and out of the Xiumi payload."""
    if layout_source not in (None, "manuscript", "user"):
        raise ValueError("仅本期明确指定的行可标注 layoutSource，填 manuscript 或 user")
    _items(columns,"row.columns")
    n=len(columns)
    if n>3: raise ValueError("row.columns 每行需要 1 至 3 个非空列")
    for i,col in enumerate(columns): _components(col,f"row.columns[{i}]")
    if styles is None: styles=[{} for _ in columns]
    if not isinstance(styles,list) or len(styles)!=n or not all(isinstance(s,dict) for s in styles):
        raise ValueError("columnStyles 须为与 columns 等长的样式对象列表")
    _widths(styles)
    result = _make_row(columns,styles,box)
    if layout_source:
        result = _FlowBlock(result, None)
        result.layout_source = layout_source
    return result

def _make_row(columns,styles,box):
    n=len(columns)
    p={"_comp":comp(f"layout/row1-r1c{n}","group-cell-merged",{**GROUP,**(box or {})})}
    for k,(items,style) in enumerate(zip(columns,styles),1):
        p["col"+str(k)]={"type":"group","constraint":{"childLayout":"static"},
                         "style":{**COL,"width":pct(100/n),**style},"items":_flow(items)}
    return p

def wrap(items,style=None,box=None):
    _components(items,"group.items")
    if style is not None and not isinstance(style,dict): raise ValueError("group.style 须为样式对象")
    return _make_row([items],[style or {}],box)

def content_column(items):
    """正文和框内图共用一次居中 90% 栏。栏目、边框、框外图片由上层决定。"""
    return wrap(items, {"width":"90%", "maxWidth":"90%", "boxSizing":"border-box",
                        "marginLeft":"auto", "marginRight":"auto"}, {"justifyContent":"center"})

def slides(pages,box=None,style=None):
    _components(pages,"slides.pages")
    if len(pages)<2: raise ValueError("slides.pages 横滑区至少需要两页")
    if any(n["_comp"]["tplId"].endswith("/horizontal") or n.get('col1',{}).get('style',{}).get('scrollSnapType')
           for n in walk(pages)):
        raise ValueError("slides.pages 横滑内不能再嵌套横滑")
    p={"_comp":comp("layout/horizontal","group-cell-merged",box,outCompEditType="horizontalLayoutTplSet"),
       "col1":{"type":"group","constraint":{"childLayout":"static","childAlign":"top","orientation":"horizontal"},
               "items":pages,"style":style or {}}}
    return p

def pct(v):
    return f"{v:.6f}".rstrip('0').rstrip('.')+'%'

def crop(src,size,rect,link=None):
    iw,ih=size
    x,y,w,h=rect
    if min(iw,ih,w,h)<=0 or min(x,y)<0 or x+w>iw+0.0001 or y+h>ih+0.0001:
        raise ValueError(f"裁切超出原图 {size} {rect}")
    bounds={"marginLeft":pct(-100*x/w),"marginRight":pct(-100*(iw-x-w)/w),
            "marginTop":pct(-100*y/w),"marginBottom":pct(-100*(ih-y-h)/w)}
    # The anchor wrapping a linked image can cap it at the frame width.
    # Enlarge the inner column first and clip only the outside frame.
    width=pct(100*iw/w)
    frame=wrap([picture(src,link=link,size=(w,h))],{**bounds,"lineHeight":0,"padding":"0",
        "width":width,"maxWidth":width,"minWidth":width,"backgroundColor":"transparent"})
    return wrap([frame],{"overflow":"hidden","lineHeight":"0"})

_BOLD_TAG = re.compile(r'<strong style="font-weight:700;(?:color:#[0-9a-fA-F]{6};)?">')


def _accent_sections(items, layout):
    """Apply local emphasis in every paragraph of the same sections used for visual design."""
    audit = _layout()
    if layout not in audit.LAYOUTS:
        raise ValueError("请指定稿型 standard、documentary 或 creative")
    if not any(getattr(n, "role", None) == "body" and _BOLD_TAG.search(n["txt1"]["text"]) for n in walk(items)):
        return items

    def over(component, parent):
        style = component.get("style") or {}
        fill = {re.sub(r"[A-Z]", lambda m: "-" + m[0].lower(), k): str(v)
                for k, v in style.items() if k.startswith("background")}
        return audit._paint(fill, parent) if fill else parent

    def apply(nodes, base, parent_section=None, parent_color=None):
        for node in nodes:
            section = getattr(node, "section", None) or parent_section
            color = getattr(node, "theme_color", None)
            if color is None and section == parent_section:
                color = parent_color
            outer = over(node["_comp"], base)
            if getattr(node, "role", None) == "body" and _BOLD_TAG.search(node["txt1"]["text"]):
                if section is None:
                    raise ValueError("有原稿加粗的正文请在段落或外组标明 section，沿用排版的开头、正文或结尾分区")
                tag = _BOLD
                if section in ("opening", "closing"):
                    theme = "#6A005F" if layout == "standard" else color
                    if not theme:
                        label = "开头" if section == "opening" else "结尾"
                        raise ValueError(f"{label}部分有加粗，请给该段或所在组指定 themeColor（Python 用 theme_color）")
                    ink = typography.accent_ink(theme, over(node["txt1"], outer))
                    tag = f'<strong style="font-weight:700;color:{ink};">'
                node["txt1"]["text"] = _BOLD_TAG.sub(tag, node["txt1"]["text"])
            for key, cell in node.items():
                if key.startswith("col"):
                    apply(cell["items"], over(cell, outer), section, color)

    # Users can reuse the source parts to try a different arrangement without carrying over colour.
    from copy import deepcopy
    result = deepcopy(items)
    apply(result, audit.WHITE)
    return result


def pack(items, *, layout=None):
    _components(items,"blocks")
    if layout is not None:
        items = _accent_sections(items, layout)
    return {"version":5,"deskVersion":5,"type":"paper","category":"comp","pageRuntimeKey":-1,
            "_comp":{"style":None},"slices":_flow(items)}

def walk(items):
    for node in items:
        yield node
        for k,cell in node.items():
            if k.startswith("col"):
                yield from walk(cell["items"])

class Clean(HTMLParser):
    """Keep one inventory line per paragraph even when inline emphasis splits its text."""
    def __init__(self):
        super().__init__()
        self.lines, self.links, self.current = [], [], []

    def flush(self):
        if self.current:
            self.lines.append("".join(self.current))
            self.current = []

    def handle_data(self, data):
        self.current.append(data)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(valid_url(dict(attrs).get("href")))
        if tag in ("p", "br", "div"):
            self.flush()

    def handle_endtag(self, tag):
        if tag in ("p", "div"):
            self.flush()

    def close(self):
        super().close()
        self.flush()


def inventory(data):
    texts=[]; images=[]; links=[]; slidesizes=[]; ids=set()
    for n in walk(data['slices']):
        uid=n['_comp']['_$uuid']
        if uid in ids: raise ValueError("发现重复组件，复用内容请重新创建该组件")
        ids.add(uid)
        if 'txt1' in n:
            z=Clean();z.feed(n['txt1']['text']);z.close()
            texts+=z.lines; links+=z.links
        if 'img1' in n:
            images.append(valid_url(n['img1']['src'],image=True))
        for item in n['_comp'].get('link',[]): links.append(valid_url(item['href']))
        if n['_comp']['tplId'].endswith("/horizontal") or n.get('col1',{}).get('style',{}).get('scrollSnapType'):
            slidesizes.append(len(n['col1']['items']))
    return {"parts":len(data['slices']),"components":len(ids),"text":texts,"images":images,"links":links,"pages":slidesizes}

def _brand():
    # Lazy import: brand.py also uses the low-level component builders in this module.
    if __package__:
        from . import brand
    else:
        import brand
    return brand

def _layout():
    if __package__:
        from . import body_layout
    else:
        import body_layout
    return body_layout


def cover_reminder(data, layout):
    """Read only the roster from the already verified footer. Do not search all article text."""
    if __package__:
        from . import share_cover
    else:
        import share_cover
    staff = data["slices"][-1]["col1"]["items"][1]
    lines = inventory(pack([staff]))["text"]
    roster = {}
    for line in lines:
        role, sep, value = line.partition("丨")
        if sep:
            roster.setdefault(role, []).append(value)
    return share_cover.reminder(share_cover.needs_seal(layout, roster))


def proof(data,title='图文',*,article=False,layout="documentary",news=False):
    meta=inventory(data)
    # A standalone chapter need not contain a masthead. A credits block does indicate a full draft.
    visual=""
    whole=article or _brand().has_credits(meta['text'])
    if whole and _accent_sections(data["slices"], layout) != data["slices"]:
        visual += "<p>请按分区检查加粗用色及文字与背景的对比度。" + html.escape(typography.REVIEW_RULE) + "</p>"
    if whole or news:
        report=_layout().check_native(data,layout=layout,title=title,article=whole,news=news)
        visual+="<p>"+html.escape(report.summary())+"。请再看中段实图和保存后的版面。</p>"
    else:
        media = _layout().check_media(data)
        if media.issues or media.manual:
            visual = "<p>" + html.escape(media.summary()) + "</p>"
    if whole:
        visual += "<p>" + html.escape(cover_reminder(data, layout)) + "</p>"
    encoded=html.escape(json.dumps(data,ensure_ascii=False,separators=(',',':')),quote=False)
    info='　'.join((f"{meta['parts']} 个顶层版块",f"{len(meta['images'])} 个图片组件",f"{sum('editableSVG' in n for n in walk(data['slices']))} 个 SVG 组件",f"{len(meta['pages'])} 组横滑",f"{len(meta['links'])} 处链接入口"))
    return f'''<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta name=referrer content=no-referrer><meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline'">
<title>{html.escape(title)} · 秀米原生组件</title><style>*{{box-sizing:border-box}}body{{font:16px/1.9 system-ui,sans-serif;background:#fcf7ee;color:#3a4943;margin:10vh auto;max-width:760px;padding:22px}}
small{{letter-spacing:3px;color:#ab5341}}h1{{font-family:serif;font-weight:600}}details{{background:#fffefa;border:1px solid #dbd4bd;padding:20px;margin:20px 0}}summary{{cursor:pointer;font-weight:600}}
pre{{max-height:55vh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.5 monospace}}code{{overflow-wrap:anywhere}}</style><small>南大研会　/　秀米校对页</small><h1>{html.escape(title)}</h1>
<p>{info}</p>{visual}<details><summary>查看原生组件数据</summary><pre>{encoded}</pre></details>
<p>这是为图文编辑器准备的本地校对页。请核对上方的版块和素材数量。组件需要通过秀米专用剪贴板格式传入，直接复制普通文本会显示代码。</p><code>{MIME}</code></html>'''

def write_proof(p,data,title,*,article=False,layout="documentary",preflight=None,news=False):
    p=Path(p)
    content=proof(data,title,article=article,layout=layout,news=news)
    if article or _brand().has_credits(inventory(data)["text"]):
        xiumi_check.require(preflight, title)
    with p.open("x",encoding="utf-8") as f: f.write(content)
    return p



# Public JSON input contains text and layout decisions, never arbitrary markup.
STYLE_KEYS=set("""
fontFamily fontSize fontWeight fontStyle lineHeight letterSpacing textAlign textIndent color
textDecoration backgroundColor marginTop marginBottom marginRight marginLeft margin padding
paddingTop paddingBottom paddingRight paddingLeft border borderRadius borderStyle borderWidth
borderColor borderTop borderBottom borderLeft borderRight borderTopColor borderRightColor
borderBottomColor borderLeftColor borderTopStyle borderRightStyle borderBottomStyle borderLeftStyle
borderTopWidth borderRightWidth borderBottomWidth borderLeftWidth borderTopLeftRadius borderTopRightRadius
borderBottomLeftRadius borderBottomRightRadius width minWidth maxWidth height minHeight maxHeight
justifyContent alignItems alignSelf flex verticalAlign overflow boxSizing wordBreak
""".split())
def styles(d):
    if not isinstance(d,dict) or not d.keys()<=STYLE_KEYS: raise ValueError("样式字段无效，请参阅 STYLE_KEYS")
    for k,v in d.items():
        if type(v) not in (str,int,float) or (isinstance(v,float) and not _finite(v)) or len(str(v))>190 or re.search(r"[;{}<>\\:\n\r]|url\s*\(|expression\s*\(|@|/\*|var\s*\(",str(v),re.I):
            raise ValueError("请使用单项字面样式值 "+k)
    return d

_FIELDS={"paragraph":{"lines"},"caption":{"lines"},"text":{"lines"},"photo":{"src"},"picture":{"src"},"crop":{"size","rect","src"},
         "group":{"items"},"row":{"columns"},"slides":{"pages"},"content":{"items"},
         "standard_lead":{"crest","items"},"standard_heading":{"lines"},"standard_panel":{"items"}}
_MAX_LEVEL=32

def _checked(path,fn,*args,**kwargs):
    try: return fn(*args,**kwargs)
    except ValueError as err: raise ValueError(f"{path} {err}") from err

def _blocks(items,path,level,in_slide,doc_align=None,news=False,standard=False):
    return [_convert(b,f"{path}[{i}]",level,in_slide,doc_align,news,standard) for i,b in enumerate(_items(items,path))]

def _convert(b,path,level,in_slide,doc_align=None,news=False,standard=False):
    section = color = None
    if isinstance(b, dict) and b.get("type") in ("paragraph", "group", "content", "row", "slides",
                                                "standard_panel", "standard_lead"):
        b = b.copy()
        section = b.pop("section", None)
        color = b.pop("themeColor", None)
    item = _component(b, path, level, in_slide, doc_align, news, standard)
    return in_section(item, section, theme_color=color)


def _component(b,path,level,in_slide,doc_align,news,standard):
    if level>_MAX_LEVEL: raise ValueError(f"{path} 版块嵌套不能超过 {_MAX_LEVEL} 层")
    if isinstance(b,str): b={"type":"paragraph" if doc_align is not None else "text","lines":b}
    if not isinstance(b,dict): raise ValueError(f"{path} 须为纯文字或包含 type 的对象")
    t=b.get("type")
    if not isinstance(t,str) or t not in _FIELDS:
        raise ValueError(f"{path}.type 请选择 {', '.join(_FIELDS)}")
    allowed={"type"} if t=="crop" else {"type","box","style"}
    if t=="row": allowed={"type","box","columnStyles","layoutSource"}
    if t=="content": allowed={"type"}
    if t=="text" and "role" in b:
        if b["role"] not in ("heading", "label"):
            raise ValueError(f"{path}.role 仅支持小标题 heading 或普通标签 label")
        allowed.add("role")
    if t.startswith("standard_"):
        if not standard:
            raise ValueError(f"{path} 只在本篇已选南大研会标准模版时使用 {t}")
        allowed={"type"} if t=="standard_lead" else {"type","variant"}
        if t=="standard_heading": allowed.update(("style","box","align"))
    if t in ("paragraph","caption","text","photo","picture","crop"): allowed.add("link")
    if t in ("photo", "picture"): allowed.add("size")
    missing=_FIELDS[t]-set(b)
    extra=set(b)-allowed-_FIELDS[t]
    if missing: raise ValueError(f"{path} 的 {t} 缺少字段 {', '.join(sorted(missing))}")
    if extra: raise ValueError(f"{path} 的 {t} 不支持字段 {', '.join(sorted(map(str,extra)))}")
    s=_checked(path+".style",styles,b.get("style",{}))
    a=_checked(path+".box",styles,b.get("box",{}))
    link=b.get("link")
    if "link" in b: _checked(path+".link",valid_url,link)
    if standard:
        if __package__:
            from . import standard_layout as std
        else:
            import standard_layout as std
        if t=="standard_heading":
            return std.heading(b["lines"],b.get("variant"),style=s,box=a,align=b.get("align"))
        if t=="paragraph":
            s={**std.BODY_STYLE,**s}
        if t=="caption":
            s={"fontSize":"12px","lineHeight":2,"textAlign":"center","color":"#888888",**s}
    if doc_align is not None:
        doc_align=s.get("textAlign",a.get("textAlign",doc_align))
    if t in ("text","paragraph","caption"):
        lines=b["lines"]
        # The Python builder may use a blank cell for spacing. A JSON text block needs copy.
        if not _checked(path+".lines", _has_copy, lines):
            raise ValueError(f"{path}.lines 至少包含一行非空文字")
        if t=="paragraph":
            if standard: s.setdefault("textAlign",doc_align or "justify")
            return paragraph(lines,s,a,link,inherited_align=doc_align or "left",news=news)
        if t=="caption":
            return caption(lines,s,a,link,news=news)
        return text(lines,s,a,link,role=b.get("role", "label" if news else None))
    if t in ("picture","photo"):
        return _checked(path, photo if t=="photo" else picture, b["src"], s, a, link, size=b.get("size"))
    if t=="crop":
        for name,count in (("size",2),("rect",4)):
            values=b[name]
            if not isinstance(values,list) or len(values)!=count or not all(
                type(x) in (int,float) and len(str(x))<=190 and _finite(x) for x in values
            ):
                raise ValueError(f"{path}.{name} 须为含 {count} 个有限数值的列表")
        return _checked(path,crop,b["src"],b["size"],b["rect"],link)
    if t in ("group","content","standard_lead","standard_panel"):
        children=_blocks(b["items"],path+".items",level+1,in_slide,doc_align,news,standard)
        if t=="content": return content_column(children)
        if t=="standard_lead": return _checked(path,std.lead,b["crest"],children)
        if t=="standard_panel": return _checked(path,std.panel,children,b.get("variant","line"))
        return wrap(children,s,a)
    if t=="row":
        cols=_items(b["columns"],path+".columns")
        if len(cols)>3: raise ValueError(f"{path}.columns 每行需要 1 至 3 个非空列")
        cs=None
        if "columnStyles" in b:
            values=_items(b["columnStyles"],path+".columnStyles")
            if len(values)!=len(cols): raise ValueError(f"{path}.columnStyles 须与 columns 等长")
            cs=[_checked(f"{path}.columnStyles[{i}]",styles,x) for i,x in enumerate(values)]
        columns=[_blocks(c,f"{path}.columns[{i}]",level+1,in_slide,
                         cs[i].get("textAlign",doc_align) if cs and doc_align is not None else doc_align,news,standard)
                 for i,c in enumerate(cols)]
        return _checked(path,row,columns,cs,a,layout_source=b.get("layoutSource"))
    if in_slide: raise ValueError(f"{path} 横滑内不能再嵌套横滑")
    pages=_items(b["pages"],path+".pages")
    if len(pages)<2: raise ValueError(f"{path}.pages 横滑区至少需要两页")
    return slides([wrap(_blocks(p,f"{path}.pages[{i}]",level+1,True,doc_align,news,standard)) for i,p in enumerate(pages)],a,s)

def convert(b):
    return _convert(b,"block",1,False)

def build(plan):
    if not isinstance(plan,dict) or set(plan)-{"title","blocks","brand","layout","news"}:
        raise ValueError("输入文件只含 title、blocks 和可选的 brand、layout、news。在编辑器设置摘要，文内开场放入 blocks。分享封面拼图单独导入秀米，在本篇封面栏选用，不放入 blocks")
    layout=plan.get("layout","documentary")
    if layout not in _layout().LAYOUTS:
        raise ValueError("layout 请选择 documentary、standard 或 creative")
    news=plan.get("news",False)
    typography.validate(news,layout)
    if "title" in plan and not isinstance(plan["title"],str): raise ValueError("title 须为字符串")
    is_doc=layout in ("documentary","standard") and ("layout" in plan or "brand" in plan or news)
    parts=_blocks(plan.get("blocks"),"blocks",1,False,("justify" if layout=="standard" else "left") if is_doc else None,news,layout=="standard")
    if "brand" in plan:
        b=plan["brand"]
        required={"opening","follow","credits"}
        flags={"allow_pending","source_credits","blank_roles","replace_roles"}
        if not isinstance(b,dict) or not required<=set(b) or set(b)-required-flags:
            raise ValueError("brand 须提供 opening、follow、credits，可另传 source_credits、blank_roles、replace_roles、allow_pending")
        parts=_brand().apply_brand(parts,b["opening"],b["follow"],b["credits"],news=news,
                                   **{k:b[k] for k in flags if k in b})
    result=pack(parts, layout=layout)
    if "brand" in plan or "layout" in plan or news:
        _layout().check_native(result,layout=layout,article="brand" in plan,title=plan.get("title"),news=news).advise()
    else:
        _layout().check_media(result).advise()
    return result

def main():
    parser=argparse.ArgumentParser(description="制作秀米可编辑组件本地校对页，无网络访问。")
    parser.add_argument("plan",type=Path,help="UTF-8 JSON，见 references/native.md")
    parser.add_argument("--article",action="store_true",help="本号整稿。要求 brand 参数并自动调用 apply_brand()，不接受手写首尾")
    parser.add_argument("--preflight",type=Path,help="秀米整稿必填。本篇在实际浏览器核实登录和编辑器后记下的 JSON")
    parser.add_argument("-o","--output",required=True,type=Path,help="尚不存在的本地 .html 校对页")
    args=parser.parse_args()
    try:
        if args.output.suffix.lower()!='.html': raise ValueError("请输出 .html 校对页")
        plan=json.loads(args.plan.read_text(encoding="utf-8-sig"))
        if args.article and (not isinstance(plan,dict) or "brand" not in plan):
            raise ValueError("整稿缺少 brand。提供本期刊头、尾图地址和分工，由 apply_brand() 统一组装")
        if isinstance(plan,dict) and "brand" in plan:
            xiumi_check.require(args.preflight, plan.get("title") or "图文校样")
        data=build(plan); meta=inventory(data)
        write_proof(args.output,data,plan.get('title') or '图文校样',article=args.article or "brand" in plan,
                    layout=plan.get("layout","documentary"),preflight=args.preflight,news=plan.get("news",False))
        print(f"{meta['parts']} 个顶层版块，{len(meta['text'])} 个文字片段，{len(meta['images'])} 张图，{len(meta['links'])} 处链接入口，横滑页数 {meta['pages']}")
        if "brand" in plan:
            print(cover_reminder(data, plan.get("layout", "documentary")))
        if "brand" in plan and plan.get("layout", "documentary") in ("documentary","standard"):
            print("保存后逐段核对导语和正文首行缩进两字符，居中段落为零，续行和非正文组件不受影响。")
        if any("<strong" in node.get("txt1", {}).get("text", "") for node in walk(data["slices"])):
            print("保存重开后对照原稿逐处看加粗范围，开头和结尾部分逐段看本段主题色与衬底，中间正文核对原字色。")
        if plan.get("layout") == "standard":
            print("逐章确认小标题有简约紫色题签，整组正文和配图有极简文本框。")
        if "layout" in plan or "brand" in plan:
            print(typography.HEADING_RULE)
            print("实测框内正文居中占 90%，框内配图与文字栏对齐，不重复缩宽。框外图保留原宽。")
        if plan.get("news"):
            print("纪实新闻稿保存重开后，复核正文 14 px、图注和署名 12 px，行高 2、字距 1 px、段前段后 0。")
        if "brand" in plan and plan.get("layout", "documentary") == "documentary":
            print("请核对标题随自制首页图上传且无重复题字，优先低饱和配色，图底与正文两侧衔接，封面和首段无实拍。在秀米窄屏预览和保存重开后用 scripts/page_review.py 实测标题封面、外层底色和框内留白。")
    except RecursionError:
        parser.error(f"输入嵌套过深，版块最多允许 {_MAX_LEVEL} 层")
    except (OSError,KeyError,TypeError,ValueError) as err:
        parser.error(str(err))

if __name__=="__main__":
    main()
