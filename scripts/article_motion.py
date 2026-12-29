"""Index declarative layout and interactions, with narrowly scoped local input adapters."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser

if __package__:
    from .read_article import VOID_TAGS, ANIM_TAGS
else:
    from read_article import VOID_TAGS, ANIM_TAGS

EVENT = re.compile(r"^(click|touchstart)(\s*(?:[+-]\s*\d*\.?\d+(?:ms|s)?)?)$", re.I)
MOTION = re.compile(r"(?:^|[;{])\s*((?:-webkit-)?(?:animation|transition|scroll-snap|overflow|transform|perspective|filter|"
                    r"backdrop-filter|mask|clip-path)(?:-[\w-]+)?)\s*:\s*([^;}]{1,640})", re.I)
KEYFRAMES = re.compile(r"@(?:-webkit-)?keyframes\s+([^\s{]+)", re.I)


@dataclass(eq=False)
class Element:
    tag: str
    a: dict
    number: int
    parent: object
    children: list = field(default_factory=list)

    def below(self, *tags):
        stack = list(reversed(self.children))
        while stack:
            node = stack.pop()
            if node.tag in tags:
                yield node
            stack.extend(reversed(node.children))


class Index(HTMLParser):
    """Stable numbers count opening tags, including hidden nodes and inline SVG."""
    def __init__(self, body):
        super().__init__(convert_charrefs=True)
        self.nodes = []
        self.root = Element("body", {}, 0, None)
        self.stack = [self.root]
        self.feed(body)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        el = Element(tag, a, len(self.nodes) + 1, self.stack[-1])
        self.nodes.append(el)
        self.stack[-1].children.append(el)
        if tag not in VOID_TAGS:
            self.stack.append(el)

    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break


def css_effects(text):
    return {"keyframes": list(dict.fromkeys(KEYFRAMES.findall(text))),
            "features": dict(Counter(m[1].lower() for m in MOTION.finditer(text)))}


def describe(body, sheets):
    tree = Index(body)
    report = {"animated_elements": [], "layout_styles": [], "svg_viewboxes": [],
              "embedded_styles": [css_effects(sheet["css"]) for sheet in sheets],
              "hidden_nodes": [], "client_components": {}, "anchors": []}
    custom = Counter()
    for el in tree.nodes:
        a = el.a
        if el.tag == "svg":
            report["svg_viewboxes"].append({"node": el.number, "viewBox": a.get("viewbox")})
        if el.tag in ANIM_TAGS:
            report["animated_elements"].append({"node": el.number, "parent": el.parent.number,
                "tag": el.tag, "target": a.get("href") or a.get("xlink:href"),
                "attribute": a.get("attributename"), "begin": a.get("begin", "0s"),
                "end": a.get("end"), "duration": a.get("dur"), "repeat": a.get("repeatcount")})
        if el.tag.startswith(("mp-", "wx-")) or el.tag in ("iframe", "video", "audio", "canvas", "script"):
            custom[el.tag] += 1
        if el.tag == "a":
            report["anchors"].append(el.number)
        style = a.get("style", "")
        if ("hidden" in a or re.search(r"(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:[;\s]|$))", style, re.I)):
            report["hidden_nodes"].append(el.number)
        declarations = MOTION.findall(style)
        if declarations:
            report["layout_styles"].append({"node": el.number, "properties": declarations})
    report["client_components"] = dict(custom)
    return report


def triggered_pair(node, tag, property_names):
    candidates = [a for a in node.children if a.tag == tag and
                  a.a.get("attributename", "").lower() in property_names]
    actions = {}
    for item in candidates:
        match = EVENT.fullmatch(item.a.get("begin", "").strip())
        if not match:
            return False
        actions.setdefault(item.a["attributename"], set()).add(match[1].lower())
    return bool(actions) and all(events == {"click", "touchstart"} for events in actions.values())


def local_bindings(body):
    """Adapt only a two-hotspot fold with a separate transparent, temporary touch guard.

    A synthetic tap can send touchstart and click in one frame. The guard then receives
    both. Bind the existing animations to the opening and closing shapes directly.
    The downloaded bytes, SMIL geometry, easing, timings and click destinations stay intact.
    """
    tree = Index(body)
    ids = Counter(n.a["id"] for n in tree.nodes if n.a.get("id"))
    edits, notes = {}, []
    for canvas in tree.nodes:
        if canvas.tag != "svg" or not triggered_pair(canvas, "animate", {"width", "height"}):
            continue
        siblings = canvas.parent.children
        pos = siblings.index(canvas)
        if pos == 0:
            continue
        guard = siblings[pos-1]
        if not re.search(r"(?:^|;)\s*height\s*:\s*0(?:px|%)?(?:;|\s|$)", guard.a.get("style",""), re.I):
            continue
        overlays = [s for s in guard.below("svg") if s.a.get("opacity") == "0"]
        if len(overlays) != 1:
            continue
        shields = list(overlays[0].below("rect"))
        hide = [a for a in overlays[0].below("set") if a.a.get("begin") == "touchstart"
                and a.a.get("attributename") == "visibility" and a.a.get("to") == "hidden"]
        if len(shields) != 1 or len(hide) != 1:
            continue
        groups = [g for g in canvas.below("g") if g.a.get("opacity") == "0" and
                  triggered_pair(g, "animatetransform", {"transform"})]
        if len(groups) != 1:
            continue
        group = groups[0]
        rects = list(group.below("rect"))
        if len(rects) != 2 or any(rects[0].a.get(k) != "100%" for k in ("width", "height")):
            continue
        if not any(re.fullmatch(r"(?:1\d\d|[2-9]\d\d)(?:\.\d+)?%", rects[1].a.get(k, "")) for k in ("x", "y")):
            continue
        triggers = [child for owner in (group, canvas) for child in owner.children
                    if child.tag in ANIM_TAGS]
        if any(not EVENT.fullmatch(a.a.get("begin", "").strip()) or
               "href" in a.a or "xlink:href" in a.a for a in triggers):
            continue
        names = [rect.a.get("id") or "njuLocalHotspot" + str(rect.number) for rect in rects]
        if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", name) or
               ids[name] > int(bool(rect.a.get("id"))) for name, rect in zip(names, rects)):
            continue
        for rect, name in zip(rects, names):
            edits[rect.number] = {"id": name}
        shield = shields[0]
        edits[shield.number] = {"style": shield.a.get("style", "") + ";pointer-events:none!important;"}
        for trigger in triggers:
            event, suffix = EVENT.fullmatch(trigger.a["begin"].strip()).groups()
            name = names[0 if event.lower() == "click" else 1]
            edits[trigger.number] = {"begin": name + ".click" + suffix}
        notes.append({"svg": canvas.number, "open": rects[0].number, "close": rects[1].number,
                      "open_id": names[0], "close_id": names[1],
                      "bindings": len(triggers), "overlay": shield.number})
    return edits, notes
