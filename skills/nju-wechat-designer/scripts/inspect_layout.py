#!/usr/bin/env python3
"""离线读取微信 / 秀米 HTML 或秀米 JSON 的预览字段。Python 3.10+，仅标准库。"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


VOID = set("area base br col embed hr img input link meta param source track wbr".split())
NON_PROSE = set("head script style noscript template title desc metadata textarea iframe object "
           "xmp preloader wp-script mp-common-profile-footer".split())
UI_IDS = set("js_pc_qr_code js_article_comment js_comment js_share_appmsg js_profile_qrcode "
             "js_bottom_bar js_like_area js_reward_area js_read_area js_more_read_area "
             "js_article_bottom js_pc_qrcode js_article_toolbar".split())
UI_CLASSES = set("rich_media_title rich_media_meta_list rich_media_tool rich_media_extra "
                 "rich_media_area_extra reward_area qr_code_pc_outer weui-mask".split())
SMIL = set("animate animatetransform animatemotion animatecolor set".split())
GEOMETRY = set("rect circle ellipse image path line polygon polyline use".split())
TEXT_PROPS = "font-family font-size font-weight font-style line-height letter-spacing text-align text-indent color".split()
SPACE_PROPS = ("margin padding gap row-gap column-gap text-indent line-height letter-spacing".split()
               + [f"{p}-{q}" for p in ("margin", "padding") for q in ("top", "bottom", "left", "right")])
LAYOUT_PROPS = "display position width min-width max-width flex flex-flow justify-content align-items white-space".split()
COLORS = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "blue": "#0000ff",
          "green": "#008000", "gray": "#808080", "grey": "#808080", "yellow": "#ffff00"}
COLOR_RX = re.compile(r"#[0-9a-f]{3,8}\b|rgba?\([^()]{1,80}\)|hsla?\([^()]{1,80}\)", re.I)
URL_RX = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""", re.I)
NUM = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?"
CLOCK = rf"(?:{NUM}(?:ms|min|s|h)?|(?:\d+:)?\d{{1,2}}:\d{{2}}(?:\.\d+)?)"
EVENT = re.compile(rf"(?:(.+)\.)?(click|dblclick|mousedown|mouseup|mouseover|mouseout|touchstart|touchend|"
                   rf"focusin|focusout|activate|begin|end|repeat(?:\(\d+\))?)([+-]{CLOCK})?", re.I)


class InputError(ValueError):
    pass


def clean(value, maximum=96):
    """Allow short style or numeric values only. Never echo arbitrary attributes or URLs."""
    value = " ".join((value or "").split())
    if (len(value) > maximum or re.search(r"url\s*\(|[a-z][a-z0-9+.-]*:|//|(?:^|\s)(?:\.\.?/|/[\w.])|[A-Za-z0-9_-]{36,}", value, re.I)
            or not re.fullmatch(r"""[\w\u3000-\u9fff #.,%'"+()/;:*-]*""", value)):
        return ""
    return value


def numeric(value):
    return value if value and re.fullmatch(r"[\d.eE+%,\s-]{1,180}", value) else ""


def css(style):
    # CSS inside a quoted string or url(data:...;...) must stay in a single declaration.
    props, start, depth, quote, escaped = {}, 0, 0, "", False
    for i, ch in enumerate(style + ";"):
        if escaped:
            escaped = False
        elif ch == "\\":
            escaped = True
        elif quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(depth - 1, 0)
        elif ch == ";" and not depth:
            k, sep, v = style[start:i].partition(":")
            start = i + 1
            if sep:
                props[k.lower().strip()] = re.sub(r"\s*!important\s*$", "", v, flags=re.I).strip()
    return props


def color(value):
    c = value.lower().strip()
    if c in ("none", "transparent", "inherit", "currentcolor", "initial", "unset", "freeze", "remove"):
        return ""
    if re.fullmatch(r"#[a-f\d]{3,4}", c):
        c = "#" + "".join(k * 2 for k in c[1:])
    if re.fullmatch(r"#[a-f\d]{8}", c):
        return "" if c.endswith("00") else (c[:7] if c.endswith("ff") else c)
    if re.fullmatch(r"#[a-f\d]{6}", c):
        return c
    if re.fullmatch(r"rgba?\([\d\s.,%/]+\)", c):
        parts = re.split(r"[\s,/]+", c[c.index("(") + 1:-1].strip())
        if len(parts) in (3, 4):
            try:
                rgb = [round(float(v[:-1]) * 255 / 100 if v.endswith("%") else float(v)) for v in parts[:3]]
                if len(parts) == 4:
                    alpha = parts[3]
                    a = float(alpha[:-1]) / 100 if alpha.endswith("%") else float(alpha)
                    if a <= 0:
                        return ""
                    if a < 1:
                        rgb.append(round(255 * a))
                return "#" + "".join(f"{max(0, min(v, 255)):02x}" for v in rgb)
            except (ValueError, OverflowError):
                return ""
    if re.fullmatch(r"hsla?\([\d\s.,%/+-]+\)", c):
        return clean(c)
    return COLORS.get(c, c if re.fullmatch("[a-z]{3,20}", c) else "")


def backgrounds(style):
    if "background-color" in style:
        yield color(style["background-color"])
    elif "background" in style:
        value = URL_RX.sub("", style["background"]).strip()
        matches = COLOR_RX.findall(value)
        if matches:
            yield from map(color, matches)
        elif value.lower() in COLORS:
            yield color(value)


@dataclass(eq=False)
class Node:
    tag: str
    attr: dict
    parent: Node | None
    children: list = field(default_factory=list)
    count: int = 0
    style: dict = field(default_factory=dict)
    text: dict = field(default_factory=dict)
    svg: str = ""
    label: str = ""

    def classes(self):
        return set(self.attr.get("class", "").split())

    def prop(self, name):
        return self.style.get(name, self.attr.get(name, ""))


class HTML(HTMLParser):
    """Store a structural tree, with non-space character counts instead of prose."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#fragment", {}, None)
        self.stack = [self.root]
        self.sheets = 0

    def handle_starttag(self, tag, attrs):
        attr = {k: v or "" for k, v in attrs}
        if tag == "style" or (tag == "link" and "stylesheet" in attr.get("rel", "").lower().split()):
            self.sheets += 1
        # Keep every node. The visible-text statistics use their own projection below.
        node = Node(tag, attr, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        node = self.stack[-1]
        if node.tag not in NON_PROSE:
            node.count += len(re.sub(r"[\s\u200b-\u200d\ufeff]+", "", data))


def walk(root, *, body=False, inventory=False):
    stack = [root]
    while stack:
        n = stack.pop()
        if not inventory and n.tag in NON_PROSE:
            continue
        if body:
            n.style = css(n.attr.get("style", ""))
            if n is not root and (
                    "hidden" in n.attr or n.style.get("display", "").lower() == "none"
                    or n.attr.get("id") in UI_IDS or n.classes() & UI_CLASSES):
                continue
        yield n
        stack.extend(reversed(n.children))


def select(root, root_id):
    nodes = list(walk(root))
    if root_id:
        chosen = [n for n in nodes if n.attr.get("id") == root_id]
        if len(chosen) != 1:
            raise InputError("指定的正文 ID 未找到或不唯一。")
        return chosen[0], ("#" + root_id if root_id in ("js_content", "js_article_content") else "指定正文 ID")
    for key in ("js_content", "js_article_content"):
        matches = [n for n in nodes if n.attr.get("id") == key]
        if len(matches) > 1:
            raise InputError("检测到重复的微信正文 ID，请先截取单篇正文。")
        if matches:
            return matches[0], "#" + key
    for cls in ("rich_media_content", "rich_media_content_text"):
        matches = [n for n in nodes if cls in n.classes()]
        if len(matches) == 1:
            return matches[0], "." + cls
        if len(matches) > 1:
            raise InputError("检测到多篇候选正文，请截取单篇或用 --root-id 指定。")
    wx_shell = any(n.attr.get("id") in ("js_article", "img-content")
                   or n.classes() & {"rich_media_area_primary", "rich_media_wrp"} for n in nodes)
    if wx_shell:
        raise InputError("有公众号网页外壳但未找到明确正文区。请用 --root-id 指定或另存正文片段。")
    if any(n.tag in ("html", "body") for n in nodes):
        for desc, condition in ((".tn-comp-slot", lambda n: "tn-comp-slot" in n.classes()),
                                ("article", lambda n: n.tag == "article")):
            matched = [n for n in nodes if condition(n)]
            if len(matched) == 1:
                return matched[0], desc
        raise InputError("完整网页缺少明确正文区。请指定 --root-id 或另存正文片段，避免混入网页界面。")
    return root, "HTML 片段"


def record(counter):
    return dict(counter.most_common())


def add(counter, value, count=1):
    if value:
        counter[value] += count


def hyperlink(raw):
    """Output only a broad destination category. No path, query, fragments or credentials."""
    if raw.startswith("#"):
        return "页内引用"
    if raw.startswith(("/", "./", "../")) and not raw.startswith("//"):
        return "相对路径"
    try:
        url = urlsplit(raw)
        if url.scheme and url.scheme.lower() not in ("https", "http"):
            return "其他协议"
        if url.hostname == "mp.weixin.qq.com":
            return "微信图文" if url.path.startswith("/s/") or url.path == "/s" else "微信公众平台"
        if url.hostname and url.hostname.endswith((".xiumi.us", ".xiumi.cn")):
            return "秀米"
        return "其他网页" if url.hostname else "相对路径"
    except ValueError:
        return "未解析"


def image_type(raw, attr=None):
    attr = attr or {}
    fmt = attr.get("data-type", "").lower().removeprefix("image/")
    if fmt in {"gif", "png", "jpeg", "jpg", "webp", "avif", "svg"}:
        return fmt.replace("jpeg", "jpg")
    match = (re.search(r"(?i)(?:[?&](?:wx_fmt|format|fmt)=|^data:image/)(gif|png|jpe?g|webp|avif|svg)\b", raw)
             or re.search(r"(?i)\.(gif|png|jpe?g|webp|avif|svg)$", re.split(r"[?#]", raw, maxsplit=1)[0]))
    return match.group(1).lower().replace("jpeg", "jpg") if match else "未知"


def gif_info(data):
    """Count image descriptors and declared delays, skipping compressed sub-blocks."""
    def u16(pos):
        return data[pos] | data[pos + 1] << 8

    def palette(flags):
        return 3 * (2 << (flags & 7)) if flags & 128 else 0

    def after_blocks(pos):
        while pos < len(data):
            size = data[pos]
            pos += 1
            if not size:
                return pos
            pos += size
        raise ValueError("GIF 子块不完整")

    if len(data) < 13 or data[:6] not in (b"GIF87a", b"GIF89a") or not u16(6) or not u16(8):
        raise ValueError("GIF 文件头无效")
    pos = 13 + palette(data[10])
    frames = timed = duration = 0
    delay = loop = None
    while pos < len(data):
        marker = data[pos]
        pos += 1
        if marker == 0x3B and frames:
            return {"width": u16(6), "height": u16(8), "frames": frames,
                    "timed_frames": timed, "duration_ms": duration if timed == frames else None,
                    "loop_count": loop}
        if marker == 0x21 and pos < len(data):
            kind = data[pos]
            pos += 1
            if kind == 0xF9:
                if pos + 6 > len(data) or data[pos] != 4 or data[pos + 5]:
                    raise ValueError("GIF 控制块无效")
                delay = 10 * u16(pos + 2)
            elif kind == 0xFF and data[pos:pos + 14] in (
                    b"\x0bNETSCAPE2.0\x03\x01", b"\x0bANIMEXTS1.0\x03\x01") and pos + 16 <= len(data):
                loop = u16(pos + 14)
            elif kind == 0x01:  # Plain text also consumes a graphic control extension.
                delay = None
            pos = after_blocks(pos)
        elif marker == 0x2C and pos + 9 <= len(data) and u16(pos + 4) and u16(pos + 6):
            pos += 9 + palette(data[pos + 8])
            if pos + 2 > len(data) or not 2 <= data[pos] <= 8 or not data[pos + 1]:
                raise ValueError("GIF 图像数据无效")
            pos = after_blocks(pos + 1)
            frames += 1
            if delay is not None:
                timed += 1
                duration += delay
                delay = None
        else:
            break
    raise ValueError("GIF 文件结构不完整")


def redirected(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def plain_path(path, *, directory=False):
    """Check each ancestor before descending. Never resolve or follow a redirect."""
    path = local_path(path).absolute()
    for parent in reversed(path.parents):
        info = parent.lstat()
        if redirected(info) or not stat.S_ISDIR(info.st_mode):
            raise InputError("仅接受普通本地路径，不跟随链接或联接。")
    info = path.lstat()
    if redirected(info) or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode):
        raise InputError("所选本地路径不是常规文件或目录。")
    return path


def asset_name(raw, suffix):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest() + "." + suffix


class LocalImages:
    """Read only literal, in-body references to immediate children of the HTML's sibling folder."""
    def __init__(self, source):
        self.folder = None
        self.cache = {}
        self.remaining = 128 * 1024 * 1024
        self.limited = False
        if source is not None:
            try:
                source = plain_path(source)
                if source.suffix.lower() in (".htm", ".html"):
                    self.folder = plain_path(source.with_name(source.stem + "_files"), directory=True)
            except (OSError, ValueError):
                pass

    def candidate(self, raw):
        if not self.folder or not raw or len(raw) > 4096:
            return None
        if self.folder.name == "source_files":
            cached = self.folder / asset_name(raw, "bin")
            if cached.is_file():
                return cached
        path = unquote(re.split(r"[?#]", raw.strip(), maxsplit=1)[0], errors="strict")
        parts = path.removeprefix("./").split("/")
        if len(parts) != 2 or parts[0] != self.folder.name:
            return None
        name = parts[1]
        if (not name or name.startswith(".") or name.endswith((" ", "."))
                or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
                or re.fullmatch(r"(?i)(?:con(?:in\$|out\$)?|prn|aux|nul|(?:com|lpt)[1-9¹²³])(?:[. ].*)?", name)):
            return None
        return self.folder / name

    def _inspect(self, path):
        if self.folder is None or path.parent != self.folder or redirected(self.folder.lstat()):
            return None
        info = path.lstat()
        if redirected(info) or not stat.S_ISREG(info.st_mode) or info.st_nlink > 1:
            return None
        with path.open("rb") as f:
            if not os.path.samestat(info, os.fstat(f.fileno())):
                return None
            head = f.read(16)
            if head.startswith((b"GIF87a", b"GIF89a")):
                meta = {"format": "gif"}
                if info.st_size > min(32 * 1024 * 1024, self.remaining):
                    self.limited = True
                else:
                    self.remaining -= info.st_size
                    try:
                        meta.update(gif_info(head + f.read(max(0, info.st_size - len(head)))))
                    except ValueError:
                        pass  # A header or damaged file alone does not establish a frame count.
                return meta
            if head.startswith(b"\x89PNG\r\n\x1a\n"):
                return {"format": "png"}
            if head.startswith(b"\xff\xd8\xff"):
                return {"format": "jpg"}
            if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
                return {"format": "webp"}
            if head[4:12] in (b"ftypavif", b"ftypavis"):
                return {"format": "avif"}
        return None

    def find(self, candidates):
        for raw in candidates:
            try:
                path = self.candidate(raw)
                if path is None:
                    continue
                if path not in self.cache:
                    if len(self.cache) >= 4096:
                        self.limited = True
                        continue
                    self.cache[path] = None
                    info = self._inspect(path)
                    if info:
                        self.cache[path] = {**info, "file_id": f"I{len(self.cache)}"}
                if self.cache[path]:
                    return self.cache[path]
            except (OSError, ValueError, OverflowError):
                continue
        return None


def strip_panels(items, active):
    """Recognize Xiumi's wide strip of percentage-width cards, with optional hints."""
    def percent(width):
        match = re.fullmatch(r"(\d{1,6}(?:\.\d{1,12})?|\.\d{1,12})%", width or "")
        return float(match[1]) if match else 0

    candidates = []
    for strip in items:
        if strip.tag not in {"section", "div", "ul", "ol"}:
            continue
        if percent(strip.style.get("width")) <= 100:
            continue
        cards = [c for c in strip.children if c in active and c.tag not in SMIL | {"br"}]
        if len(cards) < 2:
            continue
        widths = [percent(c.style.get("width")) for c in cards]
        if min(widths) <= 0 or not 98 <= sum(widths) <= 101:
            continue
        if all(c.style.get("display") in ("inline-block", "inline-flex", "table-cell")
               or c.style.get("float") in ("left", "right") for c in cards):
            candidates.append(cards)
    return candidates[0] if len(candidates) == 1 else None


def horizontal(node, active):
    style = node.style
    ox = style.get("overflow-x", style.get("overflow", "")).lower().split()
    snap = style.get("scroll-snap-type", "").lower().split()
    is_snap = bool(snap and snap[0] in ("x", "inline", "both"))
    if not (ox and ox[0] in ("auto", "scroll", "overlay")):
        return None
    row = ("flex" in style.get("display", "")
           and "column" not in style.get("flex-flow", "") + style.get("flex-direction", ""))
    nowrap = style.get("white-space") == "nowrap"
    items = [c for c in node.children if c in active and c.tag not in SMIL | {"br"}]
    panels = strip_panels(items, active)
    # A single strip wrapper is common in hand-authored horizontal scrollers.
    if panels:
        items = panels
        row = True
    elif len(items) == 1 and items[0].tag in {"section", "div", "ul", "ol"}:
        inner = items[0].style
        if "flex" in inner.get("display", "") or "nowrap" in inner.get("white-space", ""):
            items = [c for c in items[0].children if c in active]
            row = True
    if not (is_snap or row or nowrap or any("scroll-snap-align" in c.style for c in items)):
        return None
    slides = []
    for child in items:
        slides.append({k: clean(child.prop(k)) for k in ("width", "min-width", "flex", "scroll-snap-align")
                       if clean(child.prop(k))} |
                      {"svg": [d.svg for d in walk(child) if d in active and d.tag == "svg"]})
    return {"node": node.label, "count": len(slides), "overflow-x": ox[0], "snap": clean(" ".join(snap)),
            "background": next(backgrounds(style), ""), "slides": slides}


def shape(n):
    out = {"tag": n.tag}
    for k in "x y width height rx ry cx cy r x1 y1 x2 y2 opacity fill-opacity".split():
        if value := numeric(n.prop(k)):
            out[k] = value
    if pointer := clean(n.prop("pointer-events")):
        out["pointer-events"] = pointer
    transforms = []
    while n and n.tag != "svg":
        t = n.prop("transform")
        if t and re.fullmatch(r"(?:\s*(?:matrix|rotate|translate|scale|skewX|skewY)\([\d\s.,+%-]+\)\s*)+", t):
            transforms.append(clean(t))
        n = n.parent
    if transforms:
        out["transforms"] = list(reversed(transforms))
    return out


def regions(node, active):
    return [shape(c) for c in walk(node) if c in active and c.tag in GEOMETRY]


def analyse(markup, root_id=None, *, source_path=None):
    parser = HTML()
    parser.feed(markup)
    parser.close()
    root, selection = select(parser.root, root_id)
    original = Counter(n.tag for n in walk(root, inventory=True))
    nodes = list(walk(root, body=True))
    active = set(nodes)
    counts, media, formats, links_by_type = (Counter() for _ in range(4))
    typography, decl, palettes = (defaultdict(Counter) for _ in range(3))
    scrolls, images_gif, svg, links, animations = [], [], [], [], []
    ids, aliases, sources, destinations = defaultdict(list), {}, {}, {}
    warnings = []
    chars = 0
    local = LocalImages(source_path)
    local_formats, direct_events = Counter(), Counter()
    direct_animations = 0

    def alias(raw):
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,19}", raw):
            return raw
        return aliases.setdefault(raw, f"@{len(aliases) + 1}")

    subscribers = defaultdict(set)

    def event_list(raw, svg_id):
        events = []
        for part in raw.split(";"):
            part = re.sub(r"\s+", "", part)
            if not part:
                continue
            if re.fullmatch(CLOCK, part) or part == "indefinite":
                events.append(part)
            elif m := EVENT.fullmatch(part):
                key, event, delta = m.groups()
                if key:
                    key = alias(key)
                    sources.setdefault(key, set()).add(event)
                    subscribers[key].add(svg_id)
                events.append((key + "." if key else "") + event + (delta or ""))
            else:
                events.append("未解析触发")
        return events

    def image_ref(n, role, raw):
        media[role] += 1
        # Browser saves often leave data-src pointing to the remote original while src is local.
        refs = (raw,) if role == "background" else (
            n.attr.get(k, "") for k in ("src", "xlink:href", "href", "data-src", "data-original"))
        found = local.find(refs)
        if found:
            fmt = found["format"]
            local_formats[fmt] += 1
        else:
            fmt = image_type(raw, n.attr if role != "background" else {})
        formats[fmt] += 1
        if fmt == "gif":
            images_gif.append({"node": n.label, "svg": n.svg, "kind": role, "index": media[role],
                               "evidence": ("本地文件结构" if "frames" in found else "本地文件头") if found else "源码线索",
                               **(found or {})})

    for i, n in enumerate(nodes, 1):
        n.label = f"N{i}"
        if n.tag != "#fragment":
            counts[n.tag] += 1
        p = n.parent if n.parent in active else None
        n.svg = p.svg if p else ""
        if n.tag == "svg":
            parent = n.svg
            n.svg = f"S{len(svg) + 1}"
            svg.append({"id": n.svg, "parent": parent, "node": n.label,
                        "viewBox": numeric(n.attr.get("viewbox", "")),
                        "width": clean(n.prop("width")), "height": clean(n.prop("height"))})
        if n.attr.get("id"):
            ids[alias(n.attr["id"])].append(n)
        n.text = (p.text.copy() if p else {})
        for k in TEXT_PROPS:
            v = n.style.get(k, n.attr.get(k, "") if n.svg else "")
            if k == "color":
                v = color(v)
            elif k == "font-weight" and not v and n.tag in ("strong", "b"):
                v = "bold"
            if v and v.lower() not in {"inherit", "unset"}:
                n.text[k] = clean(v)
        if n.count:
            chars += n.count
            for k, v in n.text.items():
                add(typography[k], v, n.count)
        for k in set(TEXT_PROPS + SPACE_PROPS + LAYOUT_PROPS):
            if v := n.style.get(k):
                add(decl[k], color(v) if k == "color" else clean(v))
        for c in backgrounds(n.style):
            add(palettes["background"], c)
        if n.svg and n.tag not in SMIL:
            # Invisible click rectangles must not make white the apparent theme.
            def visible(k):
                value = n.prop(k).strip()
                return not re.fullmatch(NUM + "%?", value) or float(value.rstrip("%")) > (5 if value.endswith("%") else .05)
            for k in ("fill", "stroke"):
                if visible("opacity") and visible(k + "-opacity"):
                    add(palettes[k], color(n.prop(k)))
        if n.tag in ("img", "image", "mp-img"):
            raw = next((n.attr[k] for k in ("data-src", "data-original", "xlink:href", "href", "src")
                        if n.attr.get(k)), "")
            image_ref(n, n.tag, raw)
        for k in ("background", "background-image"):
            for match in URL_RX.finditer(n.style.get(k, "")):
                image_ref(n, "background", next((v for v in match.groups() if v), "").strip())
        if n.tag in ("a", "area"):
            raw = (n.attr.get("href") or n.attr.get("xlink:href") or n.attr.get("data-href") or "").strip()
            if raw:
                kind = hyperlink(raw)
                links_by_type[kind] += 1
                ref = destinations.setdefault(raw, f"L{len(destinations) + 1}")
                links.append({"node": n.label, "svg": n.svg, "destination": ref, "kind": kind,
                              "areas": regions(n, active) if n.svg else []})
        if n.svg and n.tag in SMIL:
            a = n.attr
            item = {"svg": n.svg, "node": n.label, "tag": n.tag,
                    "target": p.label if p else "", "target_tag": p.tag if p else "",
                    "begin": event_list(a.get("begin", "0s"), n.svg)}
            direct = set()
            for trigger in item["begin"]:
                event = EVENT.fullmatch(trigger)
                if event and not event[1] and event[2].lower() in (
                        "click", "dblclick", "mousedown", "mouseup", "touchstart", "touchend"):
                    direct.add(event[2].lower())
            if direct:
                direct_animations += 1
                direct_events.update(sorted(direct))
            href = a.get("href") or a.get("xlink:href", "")
            if href:
                item["target"] = "#" + alias(href[1:]) if href.startswith("#") else "非本地引用"
                item["target_tag"] = ""
            if a.get("id"):
                item["id"] = alias(a["id"])
            if a.get("end"):
                item["end"] = event_list(a["end"], n.svg)
            for k in ("attributename", "type", "dur", "fill", "restart", "repeatcount",
                      "repeatdur", "calcmode", "keytimes", "keysplines", "from", "to", "by", "values"):
                if a.get(k):
                    value = clean(a[k], 160)
                    # Motion values may address hyperlinks or change text; report only numeric / color values.
                    if k in ("from", "to", "by", "values"):
                        if a.get("attributename", "").lower() in {"href", "xlink:href", "src", "text", "textcontent"}:
                            value = ""
                        elif not all(numeric(x.strip()) or COLOR_RX.fullmatch(x.strip()) or x.strip() in COLORS
                                     or x.strip() in ("hidden", "visible", "none", "block", "inline", "all")
                                     for x in value.split(";") if x.strip()):
                            value = ""
                    item[k] = value or "已省略"
            animations.append(item)

    for n in nodes:
        if group := horizontal(n, active):
            scrolls.append(group)
    triggers = {}
    for key, events in sources.items():
        triggers[key] = {"events": sorted(events), "subscribers": sorted(subscribers[key], key=lambda x: int(x[1:])),
                         "matches": [{"node": t.label, "svg": t.svg, "tag": t.tag,
                                      "areas": regions(t, active) if t.svg and t.tag not in SMIL else []}
                                     for t in ids[key]]}
    missing = [k for k in triggers if not ids[k]]
    ambiguous = [k for k in triggers if len(ids[k]) > 1]
    shared = [k for k in triggers if len(ids[k]) == 1 and ids[k][0].svg
              and subscribers[k] - {ids[k][0].svg}]
    if missing:
        warnings.append(f"{len(missing)} 个触发 ID 在选定正文中未找到。")
    if ambiguous:
        warnings.append(f"{len(ambiguous)} 个触发 ID 重复，需逐一核对绑定。")
    if shared:
        warnings.append(f"{len(shared)} 个具名触发源被其他 SVG 引用，需实测联动和作用域。")
    if not chars:
        warnings.append("未发现可统计的文本字符。容器字号和零行高不能推定图片内的字形、字号或行距。")
    if parser.sheets:
        warnings.append("存在样式表。只计行内声明与部分 SVG 属性，未计算样式表和浏览器默认值。")
    if local.limited:
        warnings.append("部分本地图片超出读取上限，未核验的 GIF 只保留格式线索。")
    verified = sum("frames" in item for item in images_gif)
    animated = sum(item.get("frames", 0) > 1 for item in images_gif)
    if verified < len(images_gif):
        warnings.append(f"{len(images_gif) - verified} 处 GIF 只有格式线索，无法确认帧数或是否为动图。")
    if not (chars or sum(media.values()) or svg):
        warnings.append("正文未见文字、图像或 SVG。请确认保存内容完整，脚本中的动态正文不在读取范围。")
    for group in scrolls:
        if group["count"] < 2:
            warnings.append("有横向容器缺少两个可辨识的直接子项，页数需复核。")
            break
    return {
        "version": 1, "scope": selection,
        "all_body_tags": dict(original),
        "document_stylesheets": parser.sheets,
        "evidence": ("依据本地源码及同名资源目录中的图片文件结构。" if local_formats else "依据本地源码声明。")
                    + "全程离线，未执行页面脚本、解码像素或计算实际布局。尚未在微信与秀米实机测试。",
        "summary": {"text_chars": chars, "paragraphs": counts["p"], "sections": counts["section"],
                    "svg": len(svg), "outer_svg": sum(not s["parent"] for s in svg),
                    "image_refs": sum(media.values()), "gif_hints": len(images_gif),
                    "local_images": sum(local_formats.values()), "verified_gifs": verified,
                    "animated_gifs": animated, "direct_event_animations": direct_animations,
                    "horizontal_groups": len(scrolls), "animations": len(animations),
                    "trigger_ids": len(triggers), "links": len(links), "svg_links": sum(bool(x["svg"]) for x in links),
                    "distinct_destinations": len(destinations)},
        "typography_by_chars": {k: record(v) for k, v in typography.items() if v},
        "inline_declarations": {k: record(v) for k, v in sorted(decl.items()) if v},
        "colors_by_declaration": {k: record(v) for k, v in palettes.items() if v},
        "media": {"references": record(media), "formats": record(formats), "gif_hints": images_gif,
                  "local_formats": record(local_formats),
                  "local_files": sum(bool(v) for v in local.cache.values())},
        "direct_begin_events": record(direct_events),
        "horizontal": scrolls, "svg": svg, "animations": animations, "triggers": triggers,
        "links_by_kind": record(links_by_type), "links": links,
        "missing_trigger_ids": missing, "duplicate_trigger_ids": ambiguous,
        "cross_svg_trigger_ids": shared, "warnings": warnings,
    }


def markdown(report):
    s, media = report["summary"], report["media"]
    lines = ["# 图文排版离线分析", "", "> " + report["evidence"], "",
             f"正文范围为 {report['scope']}。共 {s['text_chars']} 个非空白字符、{s['paragraphs']} 个 p、"
             f"{s['sections']} 个 section。图片引用 {s['image_refs']} 处，GIF 线索 {s['gif_hints']} 处。"
             f"SVG 共 {s['svg']} 个，其中外层 {s['outer_svg']} 个。", ""]

    def freq(stats, top=4):
        shown = "、".join(f"{key} × {v}" for key, v in list(stats.items())[:top])
        return shown + (f" 等 {len(stats)} 项" if len(stats) > top else "")

    def fields(keys, data, label):
        seen = [f"{k} {freq(data[k], 6 if k == 'background' else 3)}" for k in keys if data.get(k)]
        if seen:
            lines.append("- " + label + "　" + "，".join(seen))

    if media["formats"]:
        lines.append("- 图片格式线索　" + freq(media["formats"]))
    if s.get("local_images"):
        lines.append(f"- 本地文件头核对　{s['local_images']} 处引用，涉及 {media['local_files']} 个文件。"
                     + freq(media["local_formats"]) + "。")
    fields(("background", "fill", "stroke"), report["colors_by_declaration"], "背景和 SVG 色值（按声明次数）")
    if media.get("gif_hints"):
        lines.extend(["", f"## GIF 核对　{s.get('verified_gifs', 0)} 处已读帧数，"
                      f"{s.get('animated_gifs', 0)} 处为多帧", "",
                      "| 正文位置 | 节点 | 依据 | 画布尺寸 | 帧数 | 一轮延时合计 | 循环字段 |",
                      "|---|---|---|---|---:|---:|---|"])
        for g in media["gif_hints"]:
            dims = f"{g['width']} × {g['height']}" if "frames" in g else "—"
            duration = f"{g['duration_ms'] / 1000:.2f} 秒" if g.get("duration_ms") is not None else "—"
            loop = "—" if "frames" not in g else ("未声明" if g.get("loop_count") is None else
                                                   "0（无限）" if g["loop_count"] == 0 else str(g["loop_count"]))
            lines.append(f"| {g['kind']} 第 {g.get('index', '—')} 处 | {g['node']} | "
                         f"{g.get('evidence', '源码线索')} | {dims} | {g.get('frames', '—')} | {duration} | {loop} |")
        lines.extend(["", "位置按同类引用的正文顺序标记。帧数取自 GIF 图像描述块，延时仅在各帧均有声明时合计。"
                      "实际播放速度和循环效果需在微信预览中确认。"])
    lines.extend(["", "## 文字与版式", ""])
    typ, dec = report["typography_by_chars"], report["inline_declarations"]
    if typ:
        lines.append("文字样式按非空白字符加权，沿用正文内的行内属性。")
        lines.append("")
        fields(TEXT_PROPS[:4], typ, "字体")
        fields(TEXT_PROPS[4:], typ, "段落和文字颜色")
    elif not s["text_chars"]:
        lines.append("- 无可统计文字。")
    else:
        lines.append("- 未检测到可继承的行内文字样式。")
    fields(SPACE_PROPS, dec, "间距声明（含容器）")
    fields(("display", "flex-flow", "width", "max-width", "position", "white-space"), dec, "布局声明")
    lines.extend(["", f"## 横滑候选 {s['horizontal_groups']} 组", ""])
    if report["horizontal"]:
        lines.extend(["| 组 | 子项数 | 子项宽度 | overflow-x | 吸附 | 底色 | SVG 顺序 |",
                      "|---|---:|---|---|---|---|---|"])
        for i, g in enumerate(report["horizontal"], 1):
            width = "、".join(dict.fromkeys(c.get("width", c.get("min-width", "未知")) for c in g["slides"]))
            svgs = " / ".join(",".join(c["svg"]) or "—" for c in g["slides"])
            lines.append(f"| {i} | {g['count']} | {width or '—'} | {g['overflow-x']} | "
                         f"{g['snap'] or '未声明'} | {g['background'] or '—'} | {svgs or '—'} |")
        lines.append("")
    else:
        lines.extend(["未识别到同时具有横向滚动和行布局或吸附线索的容器。", ""])
    lines.extend([f"## SVG 动画 {s['animations']} 条，具名触发源 {s['trigger_ids']} 个", ""])
    if report.get("direct_begin_events"):
        lines.extend([f"其中 {s['direct_event_animations']} 条动画在 begin 中直接声明点击或触摸等事件。"
                      + freq(report["direct_begin_events"], 6)
                      + "。同一条动画可有多个条件，声明数不能换算为可点区域数。", ""])
    grouped = defaultdict(list)
    for anim in report["animations"]:
        key = (anim["tag"], anim.get("type") or anim.get("attributename", "—"),
               anim.get("dur", "未声明"), anim.get("fill", "未声明"), anim.get("repeatcount", "—"))
        grouped[key].append(anim)
    if grouped:
        lines.extend(["| 数量 | 元素与动作 | 时长 | fill | 重复 | 触发与变化示例 |",
                      "|---:|---|---|---|---|---|"])
        for (tag, action, dur, fill, repeat), entries in sorted(grouped.items(), key=lambda it: -len(it[1]))[:12]:
            example = entries[0]
            begin = " 或 ".join(example["begin"][:2]) + (" 等" if len(example["begin"]) > 2 else "")
            values = example.get("values") or " → ".join(example[k] for k in ("from", "to", "by") if example.get(k))
            values = values if len(values) < 55 else values[:51] + "…"
            lines.append(f"| {len(entries)} | {tag} {action} | {dur} | {fill} | {repeat} | "
                         f"{begin} → {example['svg']} {values.replace(';', ' → ')} |")
        lines.extend(["", "按元素、动作、时长、fill 和重复次数合并，最多展示 12 类。全部触发、延时和目标见 JSON。", ""])
    else:
        lines.extend(["未识别到 SVG 的 SMIL 动画声明。", ""])
    lines.extend([f"## 链接 {s['links']} 处", "",
                  f"SVG 内 {s['svg_links']} 处，共 {s['distinct_destinations']} 个不同的原始目标。"
                  + (freq(report["links_by_kind"]) + "。" if report["links_by_kind"] else "")])
    areas = [entry for entry in report["links"] if entry["areas"]]
    if areas:
        lines.extend(["", "以下坐标使用所属 SVG 的局部单位，未换算变换、裁剪或手机像素。", ""])
        for entry in areas[:3]:
            a = entry["areas"][0]
            geom = " ".join(f"{k}={v}" for k, v in a.items() if k not in {"tag", "transforms"})
            lines.append(f"- {entry['svg']} → {entry['destination']}（{entry['kind']}）　{a['tag']} {geom}")
    lines.extend(["", "## 需要复核", ""])
    lines.extend("- " + w for w in report["warnings"])
    lines.append("- 色值按代码出现次数统计。图片内实际配色、字体与播放效果仍需目视核对。")
    if s["links"] or s["animations"] or s["horizontal_groups"] or s["gif_hints"]:
        lines.append("- 用手机预览确认横滑与纵向滚动、点按后复位、热点可达性和跳转去向。")
    return "\n".join(lines) + "\n"


def local_path(name):
    # Reject URLs, UNC shares and Windows device paths before any filesystem operation.
    raw = str(name).strip()
    if (not raw or raw.replace("\\", "/").startswith("//") or "://" in raw
            or re.match(r"(?i)^(?:https?|ftp|file|data|javascript):", raw)):
        raise InputError("只接受本地文件路径。")
    return Path(raw)


def read_report(path, root_id=None, encoding="utf-8-sig", *, local_images=True):
    try:
        path = plain_path(path)
    except FileNotFoundError:
        raise InputError("找不到指定的本地文件。") from None
    source = path.read_text(encoding=encoding)
    fmt = "HTML"
    if path.suffix.lower() == ".json" or source.lstrip().startswith("{"):
        try:
            source = json.loads(source)["$appendix"]["htmlForPreview"]
        except (TypeError, KeyError, json.JSONDecodeError, RecursionError):
            raise InputError("秀米 JSON 必须包含 $appendix.htmlForPreview 字段。") from None
        if not isinstance(source, str) or not source.strip():
            raise InputError("秀米 HTML 预览字段为空或格式不正确。")
        fmt = "秀米 JSON 的 $appendix.htmlForPreview"
    if not source.strip():
        raise InputError("本地文件为空。")
    report = analyse(source, root_id, source_path=path if fmt == "HTML" and local_images else None)
    report["source"] = fmt
    if fmt != "HTML":
        report["scope"] = fmt + " / " + report["scope"]
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help="本地 HTML 正文、微信另存网页或包含预览字段的秀米 JSON")
    ap.add_argument("-o", "--output", help="输出到新文件，默认打印到标准输出")
    ap.add_argument("--format", choices=("md", "json"), help="默认 Markdown，输出文件名为 .json 时默认 JSON")
    ap.add_argument("--root-id", help="指定唯一的 HTML 正文容器 ID，不含井号")
    ap.add_argument("--no-local-images", action="store_true", help="只分析源码，不检查 HTML 同名 _files 内的图片")
    ap.add_argument("--encoding", choices=("utf-8-sig", "gb18030", "utf-16"), default="utf-8-sig")
    args = ap.parse_args(argv)
    try:
        dest = local_path(args.output) if args.output else None
        fmt = args.format or ("json" if dest and dest.suffix.lower() == ".json" else "md")
        result = read_report(args.input, args.root_id, args.encoding, local_images=not args.no_local_images)
        payload = json.dumps(result, ensure_ascii=False, indent=2) + "\n" if fmt == "json" else markdown(result)
        if dest:
            with dest.open("x", encoding="utf-8", newline="\n") as file:
                file.write(payload)
        else:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8")
            sys.stdout.write(payload)
    except InputError as err:
        ap.error(str(err))
    except FileExistsError:
        ap.error("输出路径已存在，请选择新的文件名。")
    except UnicodeError:
        ap.error("文件编码不匹配，请检查 --encoding。")
    except OSError:
        ap.error("读写本地文件失败，请检查文件路径与权限。")
    except (ValueError, AssertionError, RecursionError):
        ap.error("无法解析输入内容，请确认文件为有效的 HTML 或秀米预览 JSON。")


if __name__ == "__main__":
    main()
