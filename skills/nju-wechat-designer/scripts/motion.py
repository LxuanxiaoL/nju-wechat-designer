"""Original, offline Xiumi v5 interactions. Only generate from trusted, validated inputs.

The public functions accept normal native.py components, text and image URLs.
They never load templates, issue network requests or accept arbitrary markup.
"""
from __future__ import annotations
from html import escape
import re
from copy import deepcopy
from xml.etree import ElementTree as ET
from math import isfinite
if __package__:
    from .native import comp, wrap, walk, valid_url, inventory, _components
else:
    from native import comp, wrap, walk, valid_url, inventory, _components

_NS='xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'

def _color(s):
    if not isinstance(s,str) or not re.fullmatch("#[a-fA-F0-9]{6}",s):
        raise ValueError("颜色须使用六位十六进制色值")
    return s

def _num(n, stop=8000):
    if type(n) not in (float,int) or not 0<=n<=stop or not isfinite(n):
        raise ValueError("尺寸无效或过大，请拆分版块并重新测量")
    return n

def _id(k):
    if not isinstance(k,str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{1,32}",k):
        raise ValueError("使用本稿内唯一的 2 至 33 位编号，以英文字母开头，只用字母、数字、下划线")
    return k

def _component(svg):
    # Internal use only. Do not feed user-provided code to this helper.
    ET.fromstring(svg)
    v=comp("editable-svg","group-cell-merged")
    v["constraint"]["opMenu"]={}
    v["pose"]={"display":"contents"}
    v["style"]={"display":"contents"}
    return {"_comp":v,"editableSVG":{"type":"editable-svg","style":{"display":"contents","width":"100%"},"htmlCode":svg}}

def _fill(paper):
    return {"backgroundColor": _color(paper)} if paper is not None else {}


def _sheet(h, contents, bg=None):
    layer = f'<rect width="1080" height="{h}" fill="{_color(bg)}"/>' if bg is not None else ""
    return (f'<svg {_NS} width="100%" viewBox="0 0 1080 {h}" style="display:block;overflow:hidden;vertical-align:top;max-width:100%;cursor:pointer;touch-action:manipulation">'
            f'{layer}{contents}</svg>')


def _art(url, w, h, x=0, y=0, *, crop=False):
    """Place one verified gallery image. The caller supplies all artwork."""
    source = escape(valid_url(url, image=True), quote=True)
    fit = "slice" if crop else "meet"
    return (f'<image x="{x}" y="{y}" width="{w}" height="{h}" xlink:href="{source}" '
            f'preserveAspectRatio="xMidYMid {fit}" overflow="hidden" style="overflow:hidden;pointer-events:none;"/>')


def _regions(boxes, height):
    """Validate distinct clickable areas on the same 1080-wide canvas."""
    if not _num(height) or not isinstance(boxes, (list, tuple)) or not boxes:
        raise ValueError("需给出画布高度和本期热区")
    seen = []
    for box in boxes:
        if not isinstance(box, (list, tuple)) or len(box) != 4:
            raise ValueError("每个热区按 x、y、宽、高填写")
        x, y, w, h = map(_num, box)
        if not w or not h or x + w > 1080 or y + h > height:
            raise ValueError("热区为空或超出画布")
        if any(x < r and x + w > l and y < b and y + h > t for l, t, r, b in seen):
            raise ValueError("同屏热区不能重叠")
        seen.append((x, y, x + w, y + h))


def _hit(k,w,h,x=0,y=0):
    return (f'<g id="{k}" style="cursor:pointer;pointer-events:all;">'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" opacity="0.003" style="pointer-events:all;"/></g>')

def _shift(begin,x):
    return (f'<animateTransform attributeName="transform" type="translate" values="{x} 0;{x} 0" '
            f'begin="{begin}" dur="0.01s" fill="freeze"/>')

def _grow(k,attr,x,y):
    def a(first,last,duration,source):
        return (f'<animate attributeName="{attr}" values="{first};{last}" dur="{duration}s" begin="{source}" '
                'calcMode="spline" keyTimes="0;1" keySplines="0.25 0.63 0.40 1" fill="freeze"/>')
    return a(x,y,.42,k+'o.click')+a(y,x,.27,k+'c.click;'+k+'b.click')

def reveal_area(items,key,relative=0,fixed=0,paper=None):
    """Clip a static group, allowing live text and snapping photo pages.

    The custom button IDs must be key + o (open), c (close), b (bottom close).
    Space = relative * inner_width / 1080 + fixed CSS px. Measure after rendering.
    """
    _components(items,"展开内容")
    key=_id(key)
    if not (_num(relative)+_num(fixed)):
        raise ValueError("请给出实际测量的展开高度")
    first=wrap(items,{"lineHeight":"normal", **_fill(paper)})
    first["_comp"]["pose"]={"position":"static","height":"0","overflow":"visible"}
    rows=[first]
    style="display:block;vertical-align:top;overflow:hidden;pointer-events:none;max-width:100%;"
    if relative:
        rows.append(_component(f'<svg {_NS} width="0.01%" viewBox="0 0 1080 {relative}" style="{style}">'+
                               _grow(key,"width","0.01%","100%")+'</svg>'))
    if fixed:
        rows.append(_component(f'<svg {_NS} width="100%" height="0" style="{style}">'+
                               _grow(key,"height","0",str(fixed))+'</svg>'))
    return wrap(rows,{**_fill(paper),"overflow":"hidden","lineHeight":0})

def fold(key, items, *, closed, opened, bottom, head_height, bottom_height,
         fixed_px=0, relative=0, paper=None):
    """Bind original control artwork to a reversible disclosure, in a 1080-wide view.

    closed and opened share their canvas. The independent bottom control closes
    the same section. Keep editable headings and instructions in native.text.
    """
    key = _id(key)
    if not _num(head_height) or not _num(bottom_height):
        raise ValueError("请按 1080 宽画布传入入口和底部收起图的实际高度")
    show, hide = key + "o.click", key + "c.click;" + key + "b.click"
    up = (_shift(show, -1200) + _shift(hide, 0) + _art(closed, 1080, head_height)
          + _hit(key + "o", 1080, head_height))
    down = (_shift(show, 0) + _shift(hide, 1200) + _art(opened, 1080, head_height)
            + _hit(key + "c", 1080, head_height))
    face = _component(_sheet(head_height, f'<g>{up}</g><g transform="translate(1200 0)">{down}</g>', paper))
    tail = _component(_sheet(bottom_height, _art(bottom, 1080, bottom_height)
                             + _hit(key + "b", 1080, bottom_height), paper))
    return wrap([face, reveal_area(items, key, relative, fixed_px, paper),
                 reveal_area([tail], key, bottom_height, 0, paper)], _fill(paper))

def snap_pages(pages,*,paper=None):
    """Editable full-width pages, like native.slides but with x-axis snapping."""
    _components(pages,"横滑")
    if len(pages)<2: raise ValueError("横滑至少需要两页")
    for item in walk(pages):
        if item["_comp"]["tplId"].endswith("/horizontal") or any(
           v.get("style",{}).get("scrollSnapType") for k,v in item.items() if k.startswith("col")):
            raise ValueError("不要在横滑内再嵌套横滑")
    result=deepcopy(pages)
    for item in result:
        # An explicit outer width adds a wrapper in the editor which breaks snapping.
        if item["_comp"]["tplId"]!="paper-cp:layout/row1-r1c1":
            raise ValueError("先调用 wrap([正文]) 把每一页装进独立的单列组")
        style=item["_comp"]["style"]
        for k in ("width","maxWidth"): style.pop(k,None)
        # The scroller has zero line height to avoid image seams. Reset it for live text.
        style.setdefault("lineHeight", "normal")
        style.update({"flex":"0 0 100%","minWidth":"100%","scrollSnapAlign":"none start",
                      "alignSelf":"flex-start","whiteSpace":"normal"})
    return wrap(result,{"display":"flex","flexDirection":"row","flexWrap":"nowrap",
            "padding":"0","lineHeight":"0","overflow":"auto hidden","scrollSnapType":"x mandatory",
            "overscrollBehaviorX":"contain","overflowAnchor":"none","alignItems":"flex-start",
            **_fill(paper)})

def audit(paper):
    """Check locally built components only, without executing markup or fetching media."""
    inventory(paper)
    keys=[]; triggers=[]; actions=0; animated=0; count=0; sections=[]
    for node in walk(paper["slices"]):
        for k,col in node.items():
            if k.startswith("col") and col.get("style",{}).get("scrollSnapType"):
                sections.append(len(col["items"]))
        if "editableSVG" not in node: continue
        root=ET.fromstring(node["editableSVG"]["htmlCode"])
        count+=1
        for el in root.iter():
            tag=el.tag.split("}")[-1]
            if tag=="g" and el.get("id"): keys.append(el.get("id"))
            if tag in ("animate","set","animateTransform"):
                animated+=1
                source=el.get("begin","")
                if ".click" in source: actions+=1
                triggers.extend(re.findall(r"(?:^|;)\s*([a-zA-Z][a-zA-Z0-9_]*)\.click",source))
    if len(set(keys))!=len(keys): raise ValueError("点击组编号重复，给每一组独立前缀")
    bad=set(triggers)-set(keys)
    if bad: raise ValueError("触发源缺失，请检查组件顺序和 ID "+", ".join(sorted(bad)))
    return {"svg_blocks":count,"ids":len(keys),"declarations":animated,"click_bound":actions,
            "referenced_ids":len(set(triggers)),"snap_pages":sections}
