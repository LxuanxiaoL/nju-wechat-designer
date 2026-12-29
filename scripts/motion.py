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
_CJK="KaiTi,STKaiti,Kaiti SC,Songti SC,SimSun,serif"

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

def _sheet(h,contents,bg):
    return (f'<svg {_NS} width="100%" viewBox="0 0 1080 {h}" style="display:block;overflow:hidden;vertical-align:top;max-width:100%;cursor:pointer;touch-action:manipulation">'
            f'<rect width="1080" height="{h}" fill="{bg}"/>{contents}</svg>')

def _words(x,y,s,c,k,weight=700):
    return (f'<text x="{x}" y="{y}" fill="{c}" font-size="{k}" style="text-anchor:middle;font-size:{k}px;font-family:{_CJK};font-weight:{weight};">'
            f'{escape(s)}</text>')

def _hit(k,w,h,x=0):
    return (f'<g id="{k}" style="cursor:pointer;pointer-events:all;">'
            f'<rect x="{x}" y="0" width="{w}" height="{h}" fill="#fff" opacity="0.003" style="pointer-events:all;"/></g>')

def _shift(begin,x):
    return (f'<animateTransform attributeName="transform" type="translate" values="{x} 0;{x} 0" '
            f'begin="{begin}" dur="0.01s" fill="freeze"/>')

def _grow(k,attr,x,y):
    def a(first,last,duration,source):
        return (f'<animate attributeName="{attr}" values="{first};{last}" dur="{duration}s" begin="{source}" '
                'calcMode="spline" keyTimes="0;1" keySplines="0.25 0.63 0.40 1" fill="freeze"/>')
    return a(x,y,.42,k+'o.click')+a(y,x,.27,k+'c.click;'+k+'b.click')

def reveal_area(items,key,relative=0,fixed=0,paper='#fffaf2'):
    """Clip a static group, allowing live text and snapping photo pages.

    The custom button IDs must be key + o (open), c (close), b (bottom close).
    Space = relative * inner_width / 1080 + fixed CSS px. Measure after rendering.
    """
    _components(items,"展开内容")
    key=_id(key)
    paper=_color(paper)
    if not (_num(relative)+_num(fixed)):
        raise ValueError("请给出实际测量的展开高度")
    first=wrap(items,{"backgroundColor":paper})
    first["_comp"]["pose"]={"position":"static","height":"0","overflow":"visible"}
    rows=[first]
    style="display:block;vertical-align:top;overflow:hidden;pointer-events:none;max-width:100%;"
    if relative:
        rows.append(_component(f'<svg {_NS} width="0.01%" viewBox="0 0 1080 {relative}" style="{style}">'+
                               _grow(key,"width","0.01%","100%")+'</svg>'))
    if fixed:
        rows.append(_component(f'<svg {_NS} width="100%" height="0" style="{style}">'+
                               _grow(key,"height","0",str(fixed))+'</svg>'))
    return wrap(rows,{"backgroundColor":paper,"overflow":"hidden","lineHeight":0})

def fold(key,title,items,*,fixed_px,relative=0,cover=None,ratio=None,accent="#784932",paper="#fffaf2"):
    """An independent open/close header with a second close control after the body.

    Pass cover and ratio=(real_width,real_height) together, or omit both.
    """
    key=_id(key)
    accent,paper=_color(accent),_color(paper)
    if not isinstance(title,str) or not 0<len(title.strip())<=13 or any(ord(c)<32 for c in title):
        raise ValueError("使用一至十三字的单行短题")
    art=""; hdr=0
    if cover is not None:
        if not (isinstance(ratio,(tuple,list)) and len(ratio)==2 and all(_num(v,16000)>0 for v in ratio)):
            raise ValueError("封面请同时给出实际图像宽、高")
        hdr=round(1080*ratio[1]/ratio[0])
        if not 1<=hdr<=2160: raise ValueError("封面请选用横图或短竖图")
        src=escape(valid_url(cover,image=True),quote=True)
        art=f'<image x="0" y="0" width="1080" height="{hdr}" xlink:href="{src}" preserveAspectRatio="xMidYMid meet"/>'
    elif ratio is not None:
        raise ValueError("缺少封面图片")
    h=hdr+169; opened=key+'o.click'; closed=key+'c.click;'+key+'b.click'
    heading=art+_words(419,h-63,title,accent,50)
    opening=('<g>'+_shift(opened,-1200)+_shift(closed,0)+
             _words(913,h-63,"展开 ﹀",accent,43)+_hit(key+'o',1080,h)+'</g>')
    closing=('<g transform="translate(1200 0)">'+_shift(opened,0)+_shift(closed,1200)+
             _words(913,h-63,"收起 ︿",accent,43)+_hit(key+'c',1080,h)+'</g>')
    face=_component(_sheet(h,heading+opening+closing,paper))
    tail=_component(_sheet(155,_words(540,97,'收起本节 ︿',accent,44)+_hit(key+'b',620,155,230),paper))
    return wrap([face,reveal_area(items,key,relative,fixed_px,paper),
                reveal_area([tail],key,155,0,paper)],{"backgroundColor":paper})

def snap_pages(pages,*,paper="#fffaf2"):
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
        style.update({"flex":"0 0 100%","minWidth":"100%","scrollSnapAlign":"none start",
                      "alignSelf":"flex-start","whiteSpace":"normal"})
    return wrap(result,{"display":"flex","flexDirection":"row","flexWrap":"nowrap",
            "padding":"0","lineHeight":"0","overflow":"auto hidden","scrollSnapType":"x mandatory",
            "overscrollBehaviorX":"contain","overflowAnchor":"none","alignItems":"flex-start",
            "backgroundColor":_color(paper)})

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
