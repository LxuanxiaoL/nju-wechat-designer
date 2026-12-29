"""Build an offline reading copy. Never edit the complete source or run its code."""
from __future__ import annotations

import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import urljoin

if __package__:
    from .article_assets import Resources
    from .article_motion import local_bindings, css_effects
    from .read_article import ANIM_TAGS, CSS_URL, VOID_TAGS, css_value
else:
    from article_assets import Resources
    from article_motion import local_bindings, css_effects
    from read_article import ANIM_TAGS, CSS_URL, VOID_TAGS, css_value

CSP = ("default-src 'none'; script-src 'none'; style-src 'unsafe-inline'; img-src data:; "
       "font-src data:; connect-src 'none'; object-src 'none'; frame-src 'none'; "
       "media-src 'none'; base-uri 'none'; form-action 'none'; worker-src 'none'; "
       "manifest-src 'none'")
TAGS = set("""
section article main header footer aside nav div p span a em strong code pre ul ol li dl dt dd
br hr b u i s del ins blockquote small big sub sup h1 h2 h3 h4 h5 h6 font img figure figcaption
table thead tbody th td tr tfoot caption col colgroup center label mark ruby rt rp wbr bdi bdo
abbr cite kbd q samp var details summary time address picture
svg g desc title switch defs symbol clippath mask lineargradient radialgradient pattern stop
path rect circle ellipse line polygon polyline text tspan textpath image use animate
animatetransform animatemotion animatecolor set marker mpath foreignobject filter
feblend fecolormatrix fecomponenttransfer fecomposite feconvolvematrix fediffuselighting
fedisplacementmap fedistantlight fedropshadow feflood fefunca fefuncb fefuncg fefuncr
fegaussianblur feimage femerge femergenode femorphology feoffset fepointlight fespecularlighting
fespotlight fetile feturbulence
""".split())
ATTRS = set("""
lang dir role class id title alt valign align color size face colspan rowspan aria-label aria-hidden
width height hidden open version x y x1 y1 x2 y2 d fill stroke stroke-width fill-opacity
stroke-opacity opacity transform transform-origin keypoints keytimes keysplines calcmode
attributename attributetype repeatcount repeatdur begin end dur min max values type from to by
additive accumulate restart viewbox preserveaspectratio rx ry cx cy r dx dy points clip-path
clip-rule fill-rule stroke-linecap stroke-linejoin stroke-dasharray stroke-dashoffset
vector-effect mask maskunits maskcontentunits clippathunits patternunits patterncontentunits
patterntransform gradientunits gradienttransform offset stop-color stop-opacity display
visibility pointer-events text-anchor font-family font-size font-weight textlength
lengthadjust path rotate startoffset dominant-baseline letter-spacing word-spacing
writing-mode filter filterunits primitiveunits in in2 result stddeviation flood-color
flood-opacity operator k1 k2 k3 k4 mode basefrequency numoctaves seed stitchtiles
data-ratio data-w data-type data-width data-height data-qa data-role data-index
""".split())
TARGETS = set("""
x y x1 x2 y1 y2 dx dy width height cx cy rx ry r d points transform opacity visibility
fill fill-opacity stroke stroke-opacity stroke-width stroke-dasharray stroke-dashoffset
viewbox display pointer-events font-size color offset stop-color stop-opacity clip-path
startoffset gradienttransform patterntransform stddeviation
""".split())
FRAG = re.compile(r"#[\w.:-]+\Z")
IMPORT = re.compile(r"""@(?:import|charset|namespace)\b[^;{}]*(?:;|$)""", re.I)
REMOTE = re.compile(r"""(?:[a-z]+:)?//[a-z0-9]|(?:javascript|vbscript|file|weixin|wxwork):|@import|expression\s*\(|(?:-webkit-)?image-set\s*\(""", re.I)
SAFE_RESET = """
html,body{margin:0;padding:0;background:#fff;color:#222}
body{font:17px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
#nju-local-article{box-sizing:border-box;margin:0 auto;max-width:709px;padding:20px 16px 36px;overflow-wrap:anywhere}
#nju-local-title{font-size:22px;font-weight:500;line-height:1.4;margin:0 0 10px}
#nju-local-meta{font-size:14px;line-height:1.5;color:#576b95;margin:0 0 22px}
#nju-local-article img{max-width:100%}
#nju-local-article p{margin-block:0}
"""
HEAD = ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta http-equiv="Content-Security-Policy" content="' + CSP + '">'
        '<meta name="referrer" content="no-referrer"><meta name="format-detection" '
        'content="telephone=no,email=no,address=no,url=no"><meta name="viewport" '
        'content="width=device-width, initial-scale=1">')


def clean_css(text, resources, *, images=True, base="", classes=None):
    # URLs become local fragments, verified raster images or rebuilt SVG images.
    # Use placeholders while scanning for residual navigation syntax so base64 is never mistaken for a URL.
    embedded = []
    def replace(match):
        val = css_value(match)
        if FRAG.fullmatch(val):
            return "url(" + val + ")"
        before = text.rfind("{", 0, match.start())
        selector = ""
        if before >= 0:
            start = max(text.rfind("}", 0, before), text.rfind("{", 0, before))
            selector = text[start+1:before].strip()
        if base and not val.lower().startswith("data:"):
            try:
                val = urljoin(base, val)
            except ValueError:
                return "none"
        relevant = (classes is None or any(all(c in classes for c in re.findall(r"\.([\w-]+)", part))
                                            for part in selector.split(",")))
        if selector.lower().startswith("@font-face"):
            embedded_value = resources.font(val)
        elif (images and relevant) or val.lower().startswith("data:image/"):
            embedded_value = resources.image(val)
        else:
            resources.counts["omitted_stylesheet_urls"] += 1
            embedded_value = None
        if embedded_value:
            embedded.append(embedded_value)
            return "url(#__nju_img_" + str(len(embedded)-1) + "__)"
        return "none"
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = IMPORT.sub("", text)
    text = CSS_URL.sub(replace, text)
    # Drop individual declarations with remaining network functions or schemes.
    text = "".join(part for part in re.split(r"([;{}])", text) if not REMOTE.search(part))
    text = text.replace("<", r"\3c ")
    return re.sub(r"url\(#__nju_img_(\d{1,8})__\)",
                  lambda m: 'url("' + embedded[int(m[1])] + '")' if int(m[1]) < len(embedded) else "none",
                  text)


class ReadingCopy(HTMLParser):
    """Rebuild only allowed markup. No navigable href, events or executable elements."""
    def __init__(self, resources, bindings):
        super().__init__(convert_charrefs=True)
        self.resources = resources
        self.bindings = bindings
        self.number = 0
        self.classes = set("rich_media rich_media_inner rich_media_area_primary rich_media_area_primary_inner rich_media_wrp".split())
        self.parts = []
        self.blocked = []
        self.root = True

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        self.number += 1
        a.update(self.bindings.get(self.number, {}))
        self.classes.update(a.get("class", "").split())
        if self.blocked or tag in ("script", "style", "iframe", "template", "object", "textarea"):
            if tag not in VOID_TAGS:
                self.blocked.append(tag)
            return
        if tag not in TAGS:
            return
        if tag in ANIM_TAGS:
            key = a.get("attributename", "").lower()
            if not (key in TARGETS or (tag == "animatemotion" and not key)):
                self.resources.counts["omitted_animation_targets"] += 1
                self.blocked.append(tag)
                return
            self.resources.counts["animations"] += 1
        out = {}
        for key, val in a.items():
            if key == "style":
                out[key] = clean_css(val, self.resources)
            elif (key in ("href", "xlink:href") and tag not in ("a", "image", "feimage", "img")
                  and FRAG.fullmatch(val)):
                out[key] = val
            elif (key in ATTRS and not REMOTE.search(val) and
                  not re.search(r"data:|url\s*\(\s*(?!#)|[\\<>]", val, re.I)):
                out[key] = val
        if self.root:
            out.pop("hidden", None)
            out["style"] = out.get("style", "") + ";visibility:visible!important;opacity:1!important;display:block!important;"
            self.root = False
        if tag in ("img", "image", "feimage"):
            primary, lazy = a.get("src"), a.get("data-src") or a.get("data-original")
            if lazy and (primary or "").startswith(("data:", "http:", "https:", "//")):
                primary, lazy = lazy, primary
            val = self.resources.image(primary, lazy, a.get("href"), a.get("xlink:href"))
            if val:
                out["src" if tag == "img" else "href"] = val
            elif re.fullmatch(r"\d+(?:\.\d+)?", a.get("data-ratio", "")):
                out["style"] = out.get("style", "") + ";aspect-ratio:1/" + a["data-ratio"] + ";"
        attribs = "".join(' ' + k + '="' + escape(v, quote=True) + '"' for k, v in out.items())
        self.parts.append("<" + tag + attribs + ">")

    def handle_endtag(self, tag):
        if self.blocked:
            if tag in self.blocked:
                while self.blocked.pop() != tag:
                    pass
            return
        if tag in TAGS and tag not in VOID_TAGS:
            self.parts.append("</" + tag + ">")

    def handle_data(self, data):
        if not self.blocked:
            self.parts.append(escape(data, quote=False))


def render(record, *, local=None, fetch_assets=False, out=None, resources=None, native_events=False):
    resources = resources or Resources(local, fetch_assets)
    resources.out = out
    body = record["body_html"]
    body = '<div id="nju-local-content">' + body + '</div>' if record["local_body"] else body
    edits, adapted = ({}, []) if native_events else local_bindings(body)
    reader = ReadingCopy(resources, edits)
    reader.feed(body)
    reader.close()
    body_counts = dict(resources.counts)
    resources.counts.clear()
    resources.in_body = False
    sheets, files = resources.sheets(record["stylesheet_links"])
    styles = [SAFE_RESET]
    ordered = list(record["stylesheets"])
    for n, ref, text in sheets:
        info = record["stylesheet_order"][n-1]
        if not info["alternate"]:
            ordered.append(dict(info, css=text, base=ref))
    for sheet in sorted(ordered, key=lambda item: item["offset"]):
        css = clean_css(sheet["css"], resources, base=sheet.get("base", ""),
                        classes=reader.classes if "base" in sheet else None)
        if sheet["media"]:
            css = "@media " + clean_css(sheet["media"], resources, images=False) + "{" + css + "}"
        styles.append(css)
    title = escape(record["title"] or "")
    date = record["published_at"] or ""
    if re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d", date):
        date = date[:16].replace("T", " ")
    meta = "　".join(escape(v) for v in (record["author"], date) if v)
    html = [HEAD, "<title>", title, "</title>"]
    html.extend("<style>" + text + "</style>" for text in styles)
    html.append('</head><body><main id="nju-local-article" class="rich_media_area_primary_inner">')
    if title:
        html.append('<h1 id="nju-local-title">' + title + '</h1>')
    if meta:
        html.append('<p id="nju-local-meta">' + meta + '</p>')
    html.extend(reader.parts)
    html.append("</main></body></html>")
    stats = body_counts
    stats.update(css=dict(resources.counts), inactive_links=len(record["links"]), network_requests=resources.request_count,
                 style_files=files, media_files=resources.media, local_event_adapters=adapted,
                 stylesheet_effects=[dict(css_effects(text), number=n) for n, _, text in sheets])
    return "".join(html), stats
