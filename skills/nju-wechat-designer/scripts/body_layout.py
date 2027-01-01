"""离线核对文字框、90% 图文栏、纪实稿段首与非标首页图。不执行网页，不回显原文。"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
from html import escape
import json
from pathlib import Path
import re
import sys

if __package__:
    from . import inspect_layout as il, page_review, typography
else:
    import inspect_layout as il, page_review, typography


LAYOUTS = ("documentary", "standard", "creative")
WHITE = (255, 255, 255)
_BLOCK = {"p", "section", "div", "li", "blockquote", "td", "th", "figcaption", "h1",
          "h2", "h3", "h4", "h5", "h6", "main", "article", "figure", "aside", "body"}
_ROLE = re.compile(r"^.{1,12}?[丨｜|:：]\s*\S")
_BLANK_ROLE = re.compile(r"^(?:责编|审核|校审|美编|文编|文案|供稿|来源|摄影|统稿)\s*[丨｜|:：]\s*$")
_ROLES = {"供稿", "来源", "文编", "文案", "摄影", "美编", "审核", "校审", "统稿"}


@dataclass
class Report:
    layout: str
    count: int = 0
    frames: int = 0
    captions: int = 0
    footer: int = 0
    issues: dict = field(default_factory=dict)
    manual: list = field(default_factory=list)

    def summary(self):
        stats = (f"文字段 {self.count}，含图注或小字 {self.captions}，"
                 f"正文框 {self.frames}，另计固定落款与署名 {self.footer} 段")
        lines = [stats]
        if self.issues:
            lines.append(typography.REVIEW_RULE.rstrip("。"))
        for name, rows in self.issues.items():
            unit = "图片" if name.startswith("框内配图") else "文字段"
            if name.startswith("两张横图"):
                unit = "图组"
            lines.append(f"{name} {len(rows)} 处（{unit} {', '.join(map(str, rows))}）")
        if self.manual:
            notes = [v for v in self.manual if not v.startswith("文字段 ")]
            pending = [v.split(" ")[1] for v in self.manual if v.startswith("文字段 ")]
            if pending:
                notes.append("图片、渐变或复杂底色所在文字段 " + ", ".join(pending))
            lines.append("须对照画面核查" + "、".join(notes))
        return "。".join(lines)

    def advise(self):
        """Surface findings without rewriting the article or stopping production."""
        if self.issues:
            print(self.summary(), file=sys.stderr)
        return self

    def require(self):
        """Explicit strict assertion for tests. Do not call in the production workflow."""
        if self.issues:
            guide = "standard-layout" if self.layout == "standard" else "hybrid-layout"
            if any(k.startswith("两张横图") for k in self.issues):
                guide = "review"
            raise ValueError("正文排版需调整。" + self.summary() + f"。请看 references/{guide}.md")
        return self


class _Text(il.HTML):
    def __init__(self):
        super().__init__()
        self.pieces = []

    def handle_starttag(self, tag, attrs):
        parent = self.stack[-1]
        super().handle_starttag(tag, attrs)
        if tag == "img":
            # Keep image/text order even when both are in a single paragraph.
            self.pieces.append((parent.children[-1], None))

    def handle_data(self, text):
        if text.strip("\u200b\ufeff \t\r\n\xa0\u3000"):
            self.pieces.append((self.stack[-1], text))


def _chain(n, root):
    while n:
        yield n
        if n is root:
            break
        n = n.parent


def _number(v):
    match = re.match(r"[+-]?(?:\d+\.?\d*|\.\d+)", v)
    return float(match[0]) if match else 0


def _expand(value):
    """Expand CSS top/right/bottom/left shorthands, keeping rgb() intact."""
    parts = re.findall(r"[\w-]+\([^()]*\)|\S+", value)
    if not parts or len(parts) > 4:
        return [""] * 4
    return (parts * 4)[:4] if len(parts) != 3 else [*parts, parts[1]]


def _edges(style):
    """Return visible sides and sides with an explicitly coloured stroke."""
    sides = ("top", "right", "bottom", "left")
    edges = [dict() for _ in sides]
    for key, raw in style.items():
        m = re.fullmatch(r"border(?:-(top|right|bottom|left))?(?:-(width|style|color))?", key)
        if not m:
            continue
        side, prop = m.groups()
        for i, edge in enumerate(edges):
            if side and side != sides[i]:
                continue
            if prop:
                edge[prop] = raw if side else _expand(raw)[i]
            else:
                edge.clear()
                for word in re.findall(r"[\w-]+\([^()]*\)|\S+", raw.lower()):
                    if word in ("solid", "dashed", "dotted", "double", "ridge", "groove", "none", "hidden"):
                        edge["style"] = word
                    elif re.fullmatch(r"[\d.]+(?:[a-z%]+)?|thin|medium|thick", word):
                        edge["width"] = word
                    else:
                        edge["color"] = word
    visible, coloured = 0, 0
    for edge in edges:
        width = edge.get("width", "medium")
        if edge.get("style", "none") in ("none", "hidden"):
            continue
        if width not in ("thin", "medium", "thick") and _number(width) <= 0:
            continue
        ink = _paint({"background-color": edge.get("color", "currentcolor")}, WHITE)
        if _white(ink):
            continue
        visible += 1
        if ink and max(ink) - min(ink) > 3:
            coloured += 1
    return visible, coloured


def _paint(style, base):
    """Composite simple inline fills in painting order. None requires visual review."""
    fill, picture = "", False
    for k, raw in style.items():
        value = raw.lower().split("!important")[0].strip()
        if k in ("background", "background-image"):
            picture = value not in ("", "none", "initial", "unset", "transparent") and (
                k == "background-image" or "(" in value and not value.startswith(("rgb", "hsl")))
        if k in ("background", "background-color"):
            fill = value
    if picture:
        return None
    if fill in ("", "none", "transparent", "initial", "unset"):
        return base
    c = {"purple": "#800080", "orange": "#ffa500", "indigo": "#4b0082", "royalblue": "#4169e1",
         "teal": "#008080", "navy": "#000080", "maroon": "#800000", "crimson": "#dc143c",
         "violet": "#ee82ee", "lavender": "#e6e6fa", "skyblue": "#87ceeb", "gold": "#ffd700",
         "pink": "#ffc0cb", "coral": "#ff7f50", "brown": "#a52a2a"}.get(fill, il.color(fill))
    if not c:
        if re.fullmatch(r"#[0-9a-f]{3}0|#[0-9a-f]{6}00|rgba?\([^)]*[,/]\s*0(?:\.0+)?%?\)", fill):
            return base
        return None
    if not re.fullmatch(r"#[a-f0-9]{6}(?:[a-f0-9]{2})?", c):
        return None
    rgb = tuple(bytes.fromhex(c[1:7]))
    if len(c) == 7:
        return rgb
    alpha = int(c[7:], 16) / 255
    if base is None:
        return None
    return tuple(round(x * alpha + y * (1 - alpha)) for x, y in zip(rgb, base))


def _white(rgb):
    # Near-white substitutions such as #feffff are indistinguishable from a blank page.
    return rgb is not None and min(rgb) >= 250 and max(rgb) - min(rgb) <= 3


def _layered_rule(style):
    """W25 uses a matched pair of crisp inner and outer edges. Require visual confirmation."""
    shadow = style.get("box-shadow", "").lower()
    if "inset" not in shadow:
        return False
    pairs = {}
    for part in re.split(r",(?![^()]*\))", shadow):
        match = il.COLOR_RX.search(part)
        if not match:
            continue
        colour = _paint({"background-color": match[0]}, WHITE)
        if not colour or _white(colour) or max(colour) - min(colour) <= 3:
            continue
        terms = (part[:match.start()] + part[match.end():]).replace("inset", "").split()
        if len(terms) not in (2, 3, 4) or any(_number(t) for t in terms[2:]):
            continue
        dx, dy = (_number(t) for t in terms[:2])
        if dx and dy:
            pairs.setdefault((colour, dx > 0, dy > 0), set()).add("inset" in part)
    return any(len(sides) == 2 for sides in pairs.values())


def _footer(rows):
    """Only a terminal masthead followed exclusively by role credits is exempt."""
    for i in range(len(rows) - 1, -1, -1):
        if rows[i] != "南大研会":
            continue
        credits = rows[i + 1:]
        names, previous = set(), ""
        for line in credits:
            if _ROLE.match(line) or _BLANK_ROLE.fullmatch(line):
                previous = re.split("[丨｜|:：]", line)[0].strip()
                names.update(previous.split("、"))
            elif previous in ("供稿", "来源") and line.startswith("南京大学") and len(line) <= 40:
                previous = ""
            else:
                break
        else:
            if "责编" not in names or not names.intersection(_ROLES):
                continue
            return len(rows) - i
    return 0


def _style_dict(style):
    css = {re.sub("[A-Z]", lambda m: "-" + m[0].lower(), k): str(v)
           for k, v in (style or {}).items() if v is not None}
    return escape(";".join(f"{k}:{v}" for k, v in css.items()), quote=True)


def _skeleton(nodes):
    """Project native components onto a private analysis tree. Never export this as article HTML."""
    for node in nodes:
        marker = ' data-native-text="1"' if "txt1" in node else ''
        source = getattr(node, "layout_source", None)
        if source in ("manuscript", "user"):
            marker += f' data-native-layout-source="{source}"'
        if node["_comp"].get("link"):
            marker += f' data-native-links="{len(node["_comp"]["link"])}"'
        yield '<section' + marker + ' style="' + _style_dict(node["_comp"].get("style")) + '">'
        for key, cell in node.items():
            if key == "_comp" or not isinstance(cell, dict):
                continue
            typ = cell.get("type")
            if typ == "group" or key.startswith("col"):
                slide = ' data-native-slides="1"' if node["_comp"].get("tplId", "").endswith("/horizontal") else ''
                yield '<section' + slide + ' style="' + _style_dict(cell.get("style")) + '">'
                yield from _skeleton(cell["items"])
                yield "</section>"
            elif typ == "text":
                yield '<div data-native-text="1" style="' + _style_dict(cell.get("style")) + '">'
                yield cell["text"]
                yield "</div>"
            elif typ in ("image", "editable-svg"):
                if typ == "image":
                    src = escape(str(cell.get("src") or ""), quote=True)
                    size = getattr(node, "image_size", None)
                    dimensions = f' data-w="{size[0]}" data-h="{size[1]}"' if size else ''
                    yield f'<img src="{src}"{dimensions} style="{_style_dict(cell.get("style"))}">'
                else:
                    yield "<svg></svg>"
        yield "</section>"

def _landscape(img):
    """Use identifiable dimensions only. WeChat data-ratio is height / width."""
    for w, h in (("width", "height"), ("data-w", "data-h")):
        width, height = img.attr.get(w, ""), img.attr.get(h, "")
        if w == "width":
            a, b = img.style.get(w, ""), img.style.get(h, "")
            if a.endswith("px") and b.endswith("px"):
                width, height = a, b
        if all(re.fullmatch(r"\d{1,10}(?:\.\d+)?(?:px)?", v) and _number(v) > 0 for v in (width, height)):
            return _number(width) > _number(height)
    ratio = img.attr.get("data-ratio", "")
    if re.fullmatch(r"\d*(?:\.\d+)?", ratio) and _number(ratio) > 0:
        return _number(ratio) < 1
    return None


def _scrolls(node, native):
    overflow = node.style.get("overflow-x", node.style.get("overflow", "")).lower().split()
    return (native and node.attr.get("data-native-slides")) or (overflow and overflow[0] in ("auto", "scroll", "overlay"))


def _media(report, nodes, sheets, *, native=False, specified_groups=()):
    """Detect definite static rows. Embedded cues and actual scrolling need visual review."""
    links = sum(1 for n in nodes if n.tag in ("a", "area") and
                (n.attr.get("href") or n.attr.get("xlink:href")))
    links += sum(int(n.attr["data-native-links"]) for n in nodes
                 if re.fullmatch(r"[0-9]{1,6}", n.attr.get("data-native-links", "")))
    if links:
        report.manual.append(f"按出现顺序核对 {links} 处链接入口，每处须有指向它的插画箭头或明确点击文字，滑动提示不能代替")
    # Track only the images in each immediate column, never count two stacked
    # photos within a single column as a side-by-side pair.
    pictures = {}
    groups = []
    uncertain, scrollers = [], False
    for node in reversed(nodes):
        if node.tag == "img":
            pictures[node] = _landscape(node)
            continue
        shapes = [pictures[c] for c in node.children if c in pictures]
        if shapes:
            pictures[node] = shapes[0] if len(shapes) == 1 else None
    for node in nodes:
        columns = [c for c in node.children if c in pictures]
        if len(columns) < 2:
            continue
        style = node.style
        display = style.get("display", "").lower()
        flow = style.get("flex-direction", style.get("flex-flow", "row")).lower()
        if _scrolls(node, native) or (node.parent and len(node.parent.children) == 1 and _scrolls(node.parent, native)):
            scrollers = True
            continue
        # A flex/grid container lays out its children even when the img
        # elements themselves are inline and their text inherits nowrap.
        flex = display in ("flex", "inline-flex")
        if flex and "column" in flow:
            continue
        table = node.tag == "tr" or display == "table-row"
        grid = display in ("grid", "inline-grid") and re.fullmatch(
            r"(?:repeat\(\s*(?:[2-9]|\d{2,})\s*,.+\)|(?:[\d.]+(?:fr|%|px)\s+)+[\d.]+(?:fr|%|px))",
            style.get("grid-template-columns", ""))
        inline = display not in ("grid", "inline-grid") and all(
            c.style.get("display", "") in ("inline-block", "inline-flex") or
            (c.tag in ("img", "a") and c.style.get("display", "inline") == "inline")
            for c in columns)
        if not (flex or table or grid or inline):
            continue
        wraps = flex and "wrap" in style.get("flex-wrap", flow).replace("nowrap", "")
        may_wrap = inline and not (flex or table or grid or style.get("white-space") == "nowrap")
        groups.append((node, [pictures[c] for c in columns], sheets or wraps or may_wrap))
    specified = page_review.specified_group_ids(specified_groups, len(groups))
    for index, (node, known, uncertain_row) in enumerate(groups, 1):
        # A saved page cannot declare its own editorial exception.
        source = node.attr.get("data-native-layout-source") if native else None
        if index in specified or source in ("manuscript", "user"):
            report.manual.append(f"图组 {index} 按本期明确指定的排法保留，核对分组、图序和图注")
            continue
        if sum(v is not False for v in known) < 2:
            continue
        if not uncertain_row and known.count(True) >= 2:
            report.issues.setdefault("两张横图禁止静态并排（本期明确指定的图组除外），请上下排或改为真实横滑", []).append(index)
        else:
            uncertain.append(index)
    if uncertain:
        report.manual.append(f"候选并排图组 {', '.join(map(str, uncertain))} 需看实图量宽高，未指定排法时禁止两张横图静态并排")
    if scrollers:
        report.manual.append("滑到下一张与末张再滑回，确认图组确实能横滑，逐页核对点击提示")


def check_media(data):
    """A partial native proof can be audited without requiring a whole article."""
    parser = _Text()
    parser.feed("".join(_skeleton(data["slices"])))
    parser.close()
    report = Report("creative")
    _media(report, list(il.walk(parser.root, body=True)), parser.sheets, native=True)
    return report


def _space(style):
    values = _expand(style.get("padding", "0"))
    return [_number(style.get("padding-" + side, fallback)) > 0
            for side, fallback in zip(("top", "right", "bottom", "left"), values)]


def _centred(node):
    sides = _expand(node.style.get("margin", "0"))
    return (all(node.style.get("margin-" + k, sides[i]) == "auto"
                for k, i in (("left", 3), ("right", 1)))
            or (node.parent and node.parent.style.get("justify-content") == "center"))


def _text_box(path, fills, strokes, owners, heading_rows, title=False):
    """The title must have a boundary of its own. A rule below a section is not a box."""
    for n in path:
        key = id(n)
        if (n.tag not in _BLOCK and not (title and n.tag in ("strong", "span"))) or (
                title and owners[key] > 1 and owners[key] != heading_rows[key]):
            continue
        fill = fills[key]
        if title and fill and not _white(fill) and fill != fills.get(id(n.parent), WHITE):
            return key
        if strokes[key][0] >= (2 if title else 3):
            return key
        shadow = n.style.get("box-shadow", "").lower()
        if shadow and "transparent" not in shadow and re.search(r"[1-9][.\d]*px", shadow):
            color = il.COLOR_RX.search(shadow)
            if color and not _white(_paint({"background-color": color[0]}, WHITE)):
                return key
    return None


def _percent(value):
    if re.fullmatch(r"0+(?:\.0+)?(?:px|em|rem|%)?", value):
        return 0.
    if re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)%", value):
        return float(value[:-1]) / 100
    return None


def _inner_width(path, frame, image=False):
    """Resolve simple percentage layouts from a text frame's inside edge, not the page.
    Pixel padding, cropped assets and external layout logic need measurement at reading size.
    """
    pos = next(i for i, n in enumerate(path) if id(n) == frame)
    width, left = 1., 0.
    for n in reversed(path[:pos + 1]):
        if n.tag not in _BLOCK and n.tag != "img":
            continue
        s = n.style
        if any(k in s for k in ("padding-inline", "margin-inline", "grid-template-columns", "transform")):
            return None
        if n.tag == "img" and any(p.style.get("overflow") == "hidden" for p in path[1:pos]):
            return None
        if id(n) != frame:
            unit = s.get("width", n.attr.get("width", "auto") if n.tag == "img" else "auto")
            cap = s.get("max-width", "none")
            if n.tag == "img" and unit == "auto" and cap == "none":
                return None
            sides = _expand(s.get("margin", "0"))
            lm, rm = [s.get("margin-" + k, sides[i]) for k, i in (("left", 3), ("right", 1))]
            l, r = [_percent("0" if m == "auto" else m) for m in (lm, rm)]
            if l is None or r is None:
                return None
            part = 1 - l - r if unit == "auto" else _percent(unit)
            maximum = 1. if cap == "none" else _percent(cap)
            if part is None or maximum is None:
                return None
            if cap != "none":
                part = min(part, maximum)
            if n.tag == "img" and unit == "auto" and width * part > .90001:
                return None
            left += width * ((1 - part) / 2 if _centred(n) else l)
            width *= part
        pad = _expand(s.get("padding", "0"))
        l, r = [_percent(s.get("padding-" + k, pad[i])) for k, i in (("left", 3), ("right", 1))]
        if l is None or r is None:
            return None
        left += width * l
        width *= 1 - l - r
    return width, left


def _check_columns(report, columns, pictures, sheets):
    """Only descendants of actual body frames count. Full-bleed images elsewhere stay untouched."""
    measured, checked = set(), set()
    for index, path, frame in columns:
        checked.add(frame)
        geometry = None if sheets else _inner_width(path, frame)
        if geometry is None:
            measured.add(index)
        elif abs(geometry[0] - .9) > .00001:
            report.issues.setdefault("正文文字栏应占框内净宽 90%，只收窄一次", []).append(index)
        elif abs(geometry[1] - .05) > .00001:
            report.issues.setdefault("正文文字栏须居中，两侧各留 5%", []).append(index)
    if measured:
        report.manual.append("实测框内左右各 5% 和正文栏 90%（文字段 " +
                             ", ".join(map(str, sorted(measured))) + "）")
    for index, path in enumerate(pictures, 1):
        frame = next((id(n) for n in path if id(n) in checked), None)
        if frame is None:
            continue
        geometry = None if sheets else _inner_width(path, frame, image=True)
        if geometry is None:
            report.manual.append(f"实测第 {index} 张图是否收在框内 90% 文字栏中")
        elif geometry[0] > .90001:
            report.issues.setdefault("框内配图超过框内净宽 90%", []).append(index)
        elif abs(geometry[0] - .81) < .00001:
            report.manual.append(f"框内第 {index} 张图约为 81%，确认普通单图未重复缩到 90%")
    if columns:
        report.manual.append("保存后看正文续行和框内配图的左右边界，图文共用一次 90% 栏")


def _inset_panel(path, fills, strokes, spaces, layered):
    """Find an inset sheet on a painted surround. A stroke is never a gutter.

    Work outward from the text. Padding inside the sheet and space outside it
    must come from different sides of the sheet boundary. Xiumi commonly puts
    the width on a transparent wrapper and the paper on its parent.
    """
    inside = [False, False]
    found = False
    ambiguous = False
    for i, panel in enumerate(path):
        if panel.tag not in _BLOCK:
            continue
        key = id(panel)
        for j, side in enumerate((3, 1)):
            inside[j] |= spaces[key][side]
        base = fills.get(id(panel.parent), WHITE)
        if _centred(panel) and 0 < (_percent(panel.style.get("width", "")) or 0) < 1 and fills[key] == base:
            inside = [True, True]
        if base is None:
            ambiguous = True
            continue
        if _white(base):
            continue
        if fills[key] == base and not strokes[key][0] and key not in layered:
            continue
        # Margins or a narrower column belong to the inner element. Padding
        # belongs to the element outside it. Stop as soon as the paper changes.
        for child, parent in zip(path[i:], path[i+1:]):
            if fills[id(parent)] != base:
                break
            margin = _expand(child.style.get("margin", "0"))
            gaps = [_number(child.style.get("margin-" + name, margin[j])) > 0
                    or spaces[id(parent)][j] for j, name in ((3, "left"), (1, "right"))]
            widths = [child.style.get(prop, "") for prop in ("width", "max-width")]
            narrow = any(v.endswith("%") and 0 < _number(v) < 100 for v in widths)
            if any("(" in v for v in widths) or any(
                prop in parent.style or prop in child.style
                for prop in ("padding-inline", "margin-inline", "grid-template-columns")
            ):
                ambiguous = True
            if narrow or all(gaps):
                found = True
                if all(inside):
                    return key, ""
                break
    if ambiguous:
        return None, "复看"
    return None, "内页缺左右内边距" if found else "正文框外缺可见的主题底色"


def _cover_image(node, path):
    """Screen out empty/hidden images and the known masthead. Only a human can check the artwork."""
    src = next((node.attr[key].strip() for key in ("data-src", "src", "data-original")
                if node.attr.get(key, "").strip()), "")
    if not src or src.lower().split("?")[0].endswith("nju-opening.gif"):
        return False
    width = node.attr.get("data-w", node.attr.get("width", ""))
    height = node.attr.get("data-h", node.attr.get("height", ""))
    if width == "896" and (height == "320" or abs(_number(node.attr.get("data-ratio", "")) - 320 / 896) < .0001):
        return False
    for parent in path:
        if parent.style.get("visibility") in ("collapse", "hidden") or parent.style.get("opacity") == "0":
            return False
    return not any(re.fullmatch(r"(?:0+(?:\.0+)?(?:px|%|em)?|1(?:px)?)", node.prop(k))
                   for k in ("width", "height"))


def _inherited(path, key, default=""):
    for n in path:
        value = n.style.get(key, n.attr.get("align", "") if key == "text-align" else "")
        value = value.lower().strip()
        if value not in ("", "inherit", "unset"):
            return value
    return default


def _caption(path):
    return any(n.tag == "figcaption" or n.attr.get("data-role") == "caption" or
               "caption" in n.attr.get("class", "").split() for n in path)


def _indent_check(report, index, row, sheets, heading, small):
    # Indentation belongs to the paragraph, never to a nested highlighted span.
    path = row[0][1]
    blocks = [n for n in path if n.tag in _BLOCK]
    if not blocks or _caption(path) or any(n.tag in ("th", "td", "li", "h1", "h2", "h3", "h4", "h5", "h6")
                                           or n.attr.get("data-role") in ("heading", "label") for n in blocks):
        return
    align = _inherited(blocks, "text-align", "left")
    indent = _inherited(blocks, "text-indent")
    centered = align in ("center", "-webkit-center")
    # Captions, labels and headings do not need a paragraph indent.
    if (small or heading) and not centered:
        return
    # A short bold tag can be a badge, an award or a caption. Inline emphasis
    # on a single word is not sufficient to exempt an ordinary body paragraph.
    strong = _inherited(blocks, "font-weight")
    label = (not centered and not indent and (strong in ("bold", "bolder") or _number(strong) >= 600)
             and sum(len(t.strip()) for t, _ in row) <= 24)
    if label:
        report.manual.append(f"区分第 {index} 段的短题签与正文，正文首行要缩进两字符")
        return
    if sheets or "(" in indent or "(" in align or blocks[0].tag != "p":
        report.manual.append(f"第 {index} 段按实图核对正文首行缩进")
        return
    if centered:
        if indent and indent != "initial" and not re.fullmatch(r"0+(?:\.0+)?(?:[a-z]+|%)?", indent):
            report.issues.setdefault("居中段落应取消首行缩进", []).append(index)
    elif not re.fullmatch(r"2(?:\.0+)?em", indent):
        report.issues.setdefault("纪实正文首行应缩进两字符（2em）", []).append(index)
    if re.match(r"^[ \t\r\n]*(?:\u3000|\xa0{2})", row[0][0]):
        report.issues.setdefault("去掉段首手工空格，避免重复缩进或居中偏移", []).append(index)


def _gaps(style):
    """Paragraph block margins only. Surrounding frame and picture spacing are separate."""
    top = bottom = "0"
    for key, value in style.items():
        if key == "margin":
            top, _, bottom, _ = _expand(value)
        elif key == "margin-block":
            values = value.split() or [""]
            top, bottom = values[0], values[-1]
        elif key in ("margin-top", "margin-block-start"):
            top = value
        elif key in ("margin-bottom", "margin-block-end"):
            bottom = value
    return top, bottom


def _news_check(report, index, row, sheets, *, heading=False, small=False, credits=False):
    path = row[0][1]
    blocks = [n for n in path if n.tag in _BLOCK]
    if not blocks:
        return
    block = blocks[0]
    indent = _inherited(blocks, "text-indent")
    if credits:
        role = "credits"
    elif _caption(path):
        role = "caption"
    elif any(n.tag in {"li", "th", "td", "h1", "h2", "h3", "h4", "h5", "h6"}
             or n.attr.get("data-role") in ("heading", "label") for n in blocks):
        return
    elif block.attr.get("data-role") == "body" or indent.endswith("em") and _number(indent) == 2:
        role = "body"
    elif heading:
        return
    elif small and (indent or _inherited(blocks, "text-align") == "center"):
        role = "caption"
    elif small or block.tag != "p":
        report.manual.append(f"第 {index} 段须区分题签、正文和图注，按文字用途核对新闻稿字号与间距")
        return
    else:
        role = "body"
    size = typography.SIZES[role]
    label = {"body": "正文", "caption": "图注", "credits": "署名"}[role]
    # Inspect each run so a coloured span cannot silently change the text size.
    expected = {
        "font-size": (rf"{size}(?:\.0+)?px", f"字号应为 {size} px"),
        "line-height": (rf"(?:{typography.LINE_HEIGHT}(?:\.0+)?(?:em)?|200(?:\.0+)?%|"
                        rf"{size * typography.LINE_HEIGHT}(?:\.0+)?px)", "行高应为 2 倍"),
        "letter-spacing": (r"1(?:\.0+)?px", "字距应为 1 px"),
    }
    uncertain = False
    for key, (pattern, note) in expected.items():
        for _, chain in row:
            value = _inherited(chain, key)
            if "(" in value or (sheets and not value):
                uncertain = True
            elif not re.fullmatch(pattern, value):
                report.issues.setdefault(f"纪实新闻稿{label}{note}", []).append(index)
                break
    leaves = [block] + [n for n in blocks[1:] if "data-native-text" in n.attr]
    for gap in (gap for leaf in leaves for gap in _gaps(leaf.style)):
        if "(" in gap or gap == "inherit":
            uncertain = True
        elif not re.fullmatch(r"[+-]?0+(?:\.0+)?(?:[a-z]+|%)?", gap.lower()):
            report.issues.setdefault(f"纪实新闻稿{label}段前段后应为 0", []).append(index)
            break
    if uncertain:
        report.manual.append(f"第 {index} 段须看最终计算样式核对新闻稿{label}字号与间距")


def _audit(parser, layout, *, html_footer=False, article=False, title=None, news=False, native_footer=0,
           native=False, specified_groups=()):
    typography.validate(news, layout)
    if layout not in LAYOUTS:
        raise ValueError("layout 请选择 documentary、standard 或 creative")
    report = Report(layout)
    root, _ = il.select(parser.root, None)
    nodes = list(il.walk(root, body=True))
    fills, strokes, spaces, visible = {}, {}, {}, set()
    for node in nodes:
        key = id(node)
        visible.add(key)
        fills[key] = _paint(node.style, fills.get(id(node.parent), WHITE))
        strokes[key] = _edges(node.style)
        spaces[key] = _space(node.style)
    rows = {}
    pictures, columns = [], {}
    cover = False
    for node, text in parser.pieces:
        if id(node) not in visible:
            continue
        path = list(_chain(node, root))
        if any(n.tag == "svg" for n in path):
            continue
        if text is None:
            pictures.append(path)
            if not rows and _cover_image(node, path):
                cover = True
            continue
        owner = next((n for n in path if n.tag in _BLOCK), node)
        rows.setdefault(id(owner), []).append((text, path))
    lines = ["".join(t.strip() for t, _ in row) for row in rows.values()]
    report.footer = _footer(lines) if html_footer else native_footer
    if report.footer and any(_BLANK_ROLE.fullmatch(line) for line in lines[-report.footer:]):
        report.manual.append("末尾有空缺的署名，请向制作人核对")
    report.count = len(lines) - report.footer
    lines = lines[:report.count]
    groups = list(rows.values())[:report.count]
    if any(n.tag in ("img", "svg", "image", "canvas") for n in nodes):
        report.manual.append("图片、SVG 内字与图注")
    _media(report, nodes, parser.sheets, native=native, specified_groups=specified_groups)
    if parser.sheets:
        report.manual.append("样式表与最终显示")
    if news and report.footer > 1:
        # The first row is the 16 px nameplate. Apply 12 px only to the staff lines.
        for i, row in enumerate(list(rows.values())[report.count + 1:], report.count + 2):
            _news_check(report, i, row, parser.sheets, credits=True)
    if not groups and layout in ("standard", "documentary"):
        report.issues["纪实稿缺可编辑正文"] = [0]
    if not groups and not report.manual and not report.issues:
        report.issues["没有可核对的图文"] = [0]
    if article:
        report.manual.append("原稿有结语时，连看末章、结语和固定落款，确认结语另作设计且未照搬正文框")
        if layout in ("documentary", "creative"):
            report.manual.append("遮住首图和固定落款，核对开头和结尾部分的小插画或主题组件，覆盖各自整组内容，勿只看首末段。连续滚动检查中段背景是否单调、重复或压字")
    # Count actual paragraphs sharing each wrapper, not span runs, blank rows or footer credits.
    owners = Counter(k for row in groups for k in {id(n) for _, p in row for n in p})
    heading_rows = Counter()
    section_groups = set()
    for line, row in zip(lines, groups):
        is_section = any(n.attr.get("data-role") == "heading"
                         or n.tag in ("h2", "h3", "h4", "h5", "h6") for n in row[0][1])
        if (is_section or re.fullmatch(r"(?:0\d|[1-9]\d)", line)
                or any(n.attr.get("data-role") == "label" or n.tag == "h1" for n in row[0][1])):
            ancestors = {id(n) for _, path in row for n in path}
            heading_rows.update(ancestors)
            if is_section:
                section_groups.update(ancestors)
    # An explicit date/location next to a heading belongs to that sign regardless
    # of point size. Never allow this exemption in a wrapper shared with body copy.
    section_groups = {key for key in section_groups if owners[key] == heading_rows[key]}
    # Side illustrations, open rules and background art can form a dedicated heading
    # without a CSS box. A photo or tint shared with the body cannot establish one.
    graphic_groups = set()
    if layout == "standard" and heading_rows:
        for n in nodes:
            key = id(n)
            art = (n.tag in ("img", "svg", "hr", "canvas") or strokes[key][1]
                   or any(re.search(r"gradient\(|url\(", n.style.get(prop, ""), re.I)
                          for prop in ("background-image", "background"))
                   or (not owners[key] and fills[key] and not _white(fills[key])
                       and fills[key] != fills.get(id(n.parent), WHITE)))
            if art:
                graphic_groups.update(id(a) for a in _chain(n, root) if id(a) in heading_rows)
    review_headings = []
    used, layered, inset = set(), set(), set()
    for node in nodes:
        if _layered_rule(node.style):
            layered.add(id(node))
    full = article and layout == "documentary"
    heading_ids, anchors, margins, short_lines = set(), [], set(), set()
    review_layers = set()
    lead_candidates, body_start = set(), None
    for index, (line, row) in enumerate(zip(lines, groups), 1):
        path = row[0][1]
        size = next((n.style["font-size"] for n in path if "font-size" in n.style), "")
        small = (size.endswith("px") and 0 < _number(size) <= 13) or _caption(path)
        align = next((n.style["text-align"] for n in path if "text-align" in n.style), "")
        if align in ("center", "right") and len(line) <= 24:
            short_lines.add(index)
        if index in short_lines or any(
            owners[id(n)] == 1 and spaces[id(n)][1] and spaces[id(n)][3] for n in path
        ):
            margins.add(index)
        # Size alone cannot tell a short paragraph from a chapter label. A
        # standalone visual heading also needs deliberate emphasis or centring.
        weight = next((n.style["font-weight"] for n in path if "font-weight" in n.style), "")
        emphasis = weight in ("bold", "bolder") or _number(weight) >= 600
        ordinal = bool(re.fullmatch(r"(?:第[一二三四五六七八九十\d]+[章节部]|0\d|[1-9]\d)", line))
        section_heading = any(n.tag in ("h2", "h3", "h4", "h5", "h6")
                              or n.attr.get("data-role") == "heading" for n in path)
        heading_label = (any(n.attr.get("data-role") == "label" for n in path)
                         and any(id(n) in section_groups for n in path))
        heading = (section_heading or heading_label or any(n.tag == "h1" for n in path)
                   or ordinal
                   or (full and size.endswith("px") and _number(size) >= 20)
                   or (size.endswith("px") and _number(size) >= 16 and len(line) <= 36
                       and (emphasis or align == "center")))
        if layout == "standard":
            heading = heading or (emphasis and len(line) <= 36 and not small and
                                  _inherited(path, "text-indent") not in ("2em", "2.0em"))
        # A short centred lead can start with a bold word and still be a body paragraph.
        if any(n.tag == "p" and n.attr.get("data-role") == "body" for n in path):
            heading = False
        if news:
            _news_check(report, index, row, parser.sheets, heading=heading, small=small)
        if heading:
            heading_ids.add(index)
            if section_heading and layout != "standard" and not _text_box(
                    path, fills, strokes, owners, heading_rows, title=True):
                review_headings.append(index)
        if article and layout in ("standard", "documentary"):
            _indent_check(report, index, row, parser.sheets, heading, small)
        report.captions += int(small)
        if layout == "standard":
            if _caption(path) or (small and not heading and not _inherited(path, "text-indent").startswith("2")):
                continue
            boundary = _text_box(path, fills, strokes, owners, heading_rows, title=heading)
            if heading:
                if not boundary and not any(n.tag == "h1" for n in path):
                    if any(id(n) in graphic_groups and owners[id(n)] == heading_rows[id(n)] for n in path):
                        review_headings.append(index)
                    else:
                        report.issues.setdefault("标准模版小标题缺独立题签框", []).append(index)
                continue
            if not boundary:
                if article:
                    report.issues.setdefault("标准模版正文缺文本框", []).append(index)
                elif "未组装的标准模版片段须放进正文框后复查" not in report.manual:
                    report.manual.append("未组装的标准模版片段须放进正文框后复查")
                continue
            if fills[boundary] is None or fills[id(path[0])] is None:
                report.manual.append(f"实图复核第 {index} 段的标准正文框是否白底")
            elif not _white(fills[boundary]) or not _white(fills[id(path[0])]):
                report.issues.setdefault("标准模版正文框应为白底，去掉淡紫铺底", []).append(index)
            used.add(boundary)
            columns[index] = (index, path, boundary)
            continue
        uncovered, unframed, uncertain = False, False, False
        panel, problem = _inset_panel(path, fills, strokes, spaces, layered) if full else (None, "")
        if panel and not heading and not small and body_start is None:
            body_start = index
        if full and cover and body_start is None and not heading_ids and not small:
            # A coloured introduction may continue the artwork without an inset
            # sheet. Only recognise it when a real body panel follows below.
            if (all(fills[id(p[0])] is not None and not _white(fills[id(p[0])]) for _, p in row)
                    and not any(strokes[id(n)][0] or id(n) in layered for n in path)):
                lead_candidates.add(index)
        for _, path in row:
            paper = fills[id(path[0])]
            if paper is None:
                uncertain = True
                continue
            frame = None
            for n in path:
                if n.tag not in _BLOCK:
                    continue
                key = id(n)
                if strokes[key][1] == 4:
                    frame = key
                    break
                if key in layered:
                    frame = key
                    inset.add(index)
                    break
                base = fills.get(id(n.parent), WHITE)
                fill = fills[key]
                if fill is None or _white(fill):
                    continue
                # A coloured page-wide wash has no local boundary. A coloured mat must
                # surround a white inset on every side, not just sit behind the page.
                local = owners[key] < len(lines) or len(lines) == 1
                if _white(paper):
                    # A centred, narrower sheet can expose both sides without
                    # horizontal padding. Its top and bottom still need colour.
                    enclosed = all(spaces[key]) or (panel and spaces[key][0] and spaces[key][2])
                    if (local or panel) and enclosed and fill != base and max(fill) - min(fill) > 3:
                        frame = panel or key
                        break
                elif any(spaces[key]) and (strokes[key][0] or (local and fill != base)):
                    frame = key
                    break
            if not frame:
                uncovered |= _white(paper)
                unframed = True
            elif not small and not heading:
                used.add(frame)
                anchors.append((index, frame))
                if article:
                    columns[index] = (index, path, panel or frame)
        if problem and not (heading or small or uncertain or unframed):
            if problem == "复看" or parser.sheets or index in short_lines:
                review_layers.add(index)
            else:
                report.issues.setdefault(problem, []).append(index)
        if uncertain:
            report.manual.append(f"文字段 {index} 的图片、渐变或未识别底色")
        if uncovered:
            report.issues.setdefault("白底缺彩色外框", []).append(index)
        elif unframed and not small and not heading and layout == "documentary":
            report.issues.setdefault("正文缺局部文字框", []).append(index)
    if review_headings:
        report.manual.append("核对第 " + "、".join(map(str, review_headings)) +
                             " 段小标题。可用系统字体，确认笔触、插画、留白等构成独立题签。若仅有一行字须补设计")
    if layout == "standard":
        report.frames = len(used)
        if heading_ids:
            report.manual.append("题签保持紫色简约，同级统一。自制的编号、开口边线和反白字逐一复看")
        if article and groups and not used and not report.issues:
            report.issues["标准模版缺承载正文的文本框"] = [1]
        _check_columns(report, columns.values(), pictures, parser.sheets)
        return report
    if lead_candidates and body_start is not None:
        for name in ("正文缺局部文字框", "正文框外缺可见的主题底色"):
            if name in report.issues:
                remaining = [n for n in report.issues[name] if n not in lead_candidates]
                if remaining:
                    report.issues[name] = remaining
                else:
                    del report.issues[name]
        anchors = [(i, frame) for i, frame in anchors if i not in lead_candidates]
        used = {frame for _, frame in anchors}
        review_layers.difference_update(lead_candidates)
        report.manual.append("核对无框前言与封面的衔接、左右留白和第一节的区别（文字段 " +
                             ", ".join(map(str, sorted(lead_candidates))) + "）")
    report.frames = len(used)
    _check_columns(report, [v for v in columns.values() if v[0] not in lead_candidates or body_start is None],
                   pictures, parser.sheets)
    # A centred opening verse, inset preface or short closing line on a coloured
    # spread can sit outside the main panels. Never exempt white or mid-story gaps.
    code = "正文缺局部文字框"
    if anchors and code in report.issues:
        first, last = anchors[0][0], anchors[-1][0]
        ends = {i for i in report.issues[code] if i in margins and
                (i > last or (i < first and not any(k < i for k in heading_ids)))}
        # A separately inset bridge from the opening to a titled chapter, e.g. an
        # event introduction preceding framed time and venue sections.
        if len(used) >= 2:
            ends.update(i for i in report.issues[code] if i in margins and i + 1 in heading_ids
                        and i - 1 in short_lines and i not in short_lines)
        if ends:
            report.manual.append("有色纸面上的开篇、过渡与收尾是否设计完整（文字段 " +
                                 ", ".join(map(str, sorted(ends))) + "）")
            report.issues[code] = [i for i in report.issues[code] if i not in ends]
            if not report.issues[code]:
                del report.issues[code]
    if (code in report.issues and not used and set(report.issues[code]) <= short_lines
            and any(n.tag == "foreignobject" for n in nodes)
            and any(n.tag in ("animate", "set", "animatetransform") for n in nodes)):
        report.manual.append("交互页内的主题文字框与短句，须展开逐屏核对")
        del report.issues[code]
    if inset:
        report.manual.append("内外实色阴影是否围合四边（文字段 " +
                             ", ".join(map(str, sorted(inset))) + "）")
    if groups and layout == "documentary" and not used and not report.issues:
        # E.g. a poster plus tiny captions, or a list of headings with no body.
        if not any(x.startswith(("文字段 ", "交互页内")) for x in report.manual):
            report.issues["缺承载正文的可编辑文字框"] = [1]
    if layout == "documentary" and len(used) == 1 and anchors and not report.issues:
        # Several distinct chapters cannot all use the page surround as their sole frame.
        first, last = anchors[0][0], anchors[-1][0]
        splits = [i for i in sorted(heading_ids) if first < i < last]
        if splits:
            report.issues["多章只共用一个外框，请分章设计"] = splits
    if full and groups:
        if not cover:
            report.issues["首段前缺可辨认的文内标题封面"] = [1]
        elif (any(n.tag == "h1" for n in groups[0][0][1])
              or (title and re.sub(r"\s+", "", title) == re.sub(r"\s+", "", lines[0]))):
            report.issues["首页标题应合入图片，移除重复的独立标题"] = [1]
        if review_layers:
            report.manual.append("实图核对外层铺底与框内留白（文字段 " +
                                 ", ".join(map(str, sorted(review_layers))) + "）")
        report.manual.append("逐字核对带字首页图、无重复标题、封面和首段无实拍、图底与前言及正文两侧自然相接。用 scripts/page_review.py 实测文内标题封面至少半屏、框外底色和框内留白")
    return report


def check_html(fragment, *, layout="documentary", article=False, news=False, specified_groups=()):
    parser = _Text()
    parser.feed(fragment)
    parser.close()
    return _audit(parser, layout, html_footer=True, article=article, news=news, specified_groups=specified_groups)


def check_native(data, *, layout="documentary", article=True, title=None, news=False, specified_groups=()):
    parts = data["slices"]
    footer = 0
    if article:
        if __package__:
            from . import brand
        else:
            import brand
        brand.verify_brand(data)
        footer = 1 + len(re.findall(r"<p\b", parts[-1]["col1"]["items"][1]["txt1"]["text"]))
        parts = parts[1:] if news else parts[1:-1]
    parser = _Text()
    parser.feed("".join(_skeleton(parts)))
    parser.close()
    result = _audit(parser, layout, article=article, title=title, news=news,
                    native_footer=footer if news else 0, native=True, specified_groups=specified_groups)
    result.footer = footer
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path, help="原生组件 JSON、正文 HTML、微信预览或复制页")
    p.add_argument("--layout", choices=LAYOUTS, default="documentary")
    p.add_argument("--news", action="store_true", help="仅纪实新闻稿，另查正文、图注及署名字号与间距")
    p.add_argument("--specified-group", action="append", type=int, default=[], metavar="N",
                   help="仅对用户或当期原稿指定的图组按报告序号保留排法，不同图组分别传入")
    p.add_argument("--fragment", action="store_true", help="仅检查原生组件或 HTML 片段，不推断整稿开场与外层铺底")
    args = p.parse_args()
    try:
        if args.source.suffix.lower() == ".json":
            data = json.loads(args.source.read_text("utf-8-sig"))
            result = check_native(data, layout=args.layout, article=not args.fragment, news=args.news,
                                  specified_groups=args.specified_group)
        else:
            if __package__:
                from . import html_workflow
            else:
                import html_workflow
            result = check_html(html_workflow.read_article(args.source)[0], layout=args.layout,
                                article=not args.fragment, news=args.news, specified_groups=args.specified_group)
    except (ValueError, OSError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        p.error(str(exc))
    print(result.summary())
    print("以上仅核对可判断的结构。还须看实图确认主题、正文框和图注的关系。")
    return 0  # The inspection ran. See the report for visual recommendations.


if __name__ == "__main__":
    raise SystemExit(main())
