"""Resolve static assets at save time. Do not ask the viewing browser to fetch them."""
from __future__ import annotations

import base64
import hashlib
import os
import re
from collections import Counter
from urllib.parse import unquote_to_bytes
from xml.etree import ElementTree as ET

if __package__:
    from . import article_source as source
    from .inspect_layout import LocalImages, plain_path, gif_info, asset_name
else:
    import article_source as source
    from inspect_layout import LocalImages, plain_path, gif_info, asset_name


def raster(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    if data[4:12] in (b"ftypavif", b"ftypavis"):
        return "avif"
    return None


def svg_image(raw):
    """Return inert SVG image data, including shapes, gradients and local use elements."""
    header, _, value = raw.partition(",")
    if len(value) > 3 * 1024 * 1024:
        return None
    data = base64.b64decode(value, validate=True) if ";base64" in header.lower() else unquote_to_bytes(value)
    data = re.sub(br"^\s*<\?xml\s+[^<>]*?\?>", b"", data, count=1)
    if b"\0" in data or b"<!" in data.replace(b"<!--", b"") or b"<?" in data:
        return None
    try:
        root = ET.fromstring(data.decode("utf8"))
    except (UnicodeError, ET.ParseError):
        return None
    ns = "{http://www.w3.org/2000/svg}"
    if root.tag not in ("svg", ns + "svg"):
        return None
    if root.tag == "svg":
        root.set("xmlns", ns[1:-1])
    permitted = set(("svg g rect circle ellipse path line polygon polyline defs symbol use "
                     "text tspan desc title linearGradient radialGradient stop clipPath mask pattern "
                     "filter feOffset feColorMatrix feMerge feMergeNode feMorphology feGaussianBlur "
                     "feFlood feComposite feBlend animateTransform").split())
    for node in root.iter():
        for child in list(node):
            if (child.tag.removeprefix(ns) not in permitted or
                    (child.tag.endswith("animateTransform") and child.get("attributeName") != "transform")):
                node.remove(child)
        for name, val in list(node.attrib.items()):
            key = name.rsplit("}", 1)[-1].lower()
            if (key.startswith("on") or key in ("base", "src", "style") or
                    key == "href" and not re.fullmatch(r"#[\w.:-]+", val) or
                    re.search(r"[\\<>]|(?:https?|data|file|javascript):|//|url\s*\((?!#)", val, re.I)):
                del node.attrib[name]
    try:
        return ET.tostring(root, encoding="utf-8")
    except RecursionError:
        return None


class Resources:
    def __init__(self, local=None, fetch_assets=False):
        self.local = LocalImages(local)
        self.archive = {}
        if local is not None and local.suffix.lower() == ".webarchive":
            for item in source.archive(local).get("WebSubresources", []):
                if isinstance(item, dict) and isinstance(item.get("WebResourceData"), bytes):
                    key = source.resource_url(str(item.get("WebResourceURL", "")))
                    self.archive[key] = (item["WebResourceData"], item.get("WebResourceTextEncodingName"))
        self.out = None
        self.media = []
        self.fonts = {}
        self.in_body = True
        self.network = fetch_assets
        self.cache = {}
        self.counts = Counter()
        self.budget = 128 * 1024 * 1024
        self.request_count = 0

    def store(self, raw, data, suffix):
        if self.out is None or raw.startswith("data:"):
            return None
        folder = self.out / "source_files"
        folder.mkdir(exist_ok=True)
        path = folder / asset_name(raw, suffix)
        if not path.exists():
            with path.open("xb") as f:
                f.write(data)
        return "source_files/" + path.name

    def read(self, raw, *, sheet=False):
        if raw.lower().startswith("data:"):
            header, _, value = raw.partition(",")
            if not sheet and re.fullmatch(r"data:image/(?:png|gif|jpeg|jpg|webp|avif);base64", header, re.I):
                if len(value) <= 4 * (source.IMAGE_LIMIT // 3 + 1):
                    return base64.b64decode(value, validate=True), None
            return None, None
        url = source.resource_url(raw)
        if url in self.archive:
            return self.archive[url]
        path = self.local.candidate(raw)
        if self.local.folder:
            cached = self.local.folder / asset_name(raw, "css" if sheet else "bin")
            if cached.is_file():
                path = cached
        if path is not None:
            path = plain_path(path)
            info = path.lstat()
            if info.st_nlink != 1 or info.st_size > source.IMAGE_LIMIT:
                return None, None
            with path.open("rb") as f:
                if not os.path.samestat(info, os.fstat(f.fileno())):
                    return None, None
                return f.read(source.IMAGE_LIMIT+1), None
        if (self.network and self.request_count < 384 and
                source.allowed(url, image=not sheet, sheet=sheet)):
            self.request_count += 1
            return source.fetch(url, image=not sheet, sheet=sheet)
        return None, None

    def image(self, *candidates):
        for raw in dict.fromkeys(c.strip() for c in candidates if c):
            if raw not in self.cache:
                self.cache[raw] = None
                if self.budget > 0:
                    try:
                        if raw.lower().startswith(("data:image/svg+xml;", "data:image/svg+xml,")):
                            data = svg_image(raw)
                            kind = "svg+xml" if data else None
                        else:
                            data, _ = self.read(raw)
                            kind = raster(data) if data and len(data) <= source.IMAGE_LIMIT else None
                            if not kind and data and re.search(br"<svg\b", data[:512], re.I):
                                data = svg_image("data:image/svg+xml;base64," + base64.b64encode(data).decode())
                                kind = "svg+xml" if data else None
                        if kind:
                            path = self.store(raw, data, "bin")
                            if self.in_body:
                                item = dict(file=path, format=kind, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                                if kind == "gif":
                                    try:
                                        item.update(gif_info(data))
                                    except ValueError:
                                        item["animation_status"] = "unverified"
                                if kind == "webp" and data[12:16] == b"VP8X":
                                    item["animation_flag"] = bool(data[20:21] and data[20] & 2)
                                if kind == "png":
                                    item["animation_flag"] = b"acTL" in data[:data.find(b"IDAT")]
                                self.media.append(item)
                            self.cache[raw] = ("data:image/" + kind + ";base64," +
                                               base64.b64encode(data).decode("ascii"))
                            self.counts["unique_images"] += 1
                    except (OSError, ValueError, OverflowError):
                        pass
            result = self.cache[raw]
            if result and len(result) <= self.budget:
                self.counts["image_references"] += 1
                self.budget -= len(result)
                return result
        self.counts["missing_image_references"] += 1
        return None

    def font(self, raw):
        if raw not in self.fonts:
            self.fonts[raw] = None
            try:
                if raw.lower().startswith("data:"):
                    header, _, tail = raw.partition(",")
                    if not header.lower().endswith(";base64") or len(tail) > 16000000:
                        return None
                    data = base64.b64decode(tail, validate=True)
                else:
                    data, _ = self.read(raw)
                kind = {b"wOFF": "woff", b"wOF2": "woff2", b"OTTO": "otf",
                        b"\x00\x01\x00\x00": "ttf"}.get((data or b"")[:4])
                if kind and len(data) <= 12 * 1024 * 1024:
                    self.store(raw, data, "bin")
                    self.fonts[raw] = "data:font/" + kind + ";base64," + base64.b64encode(data).decode()
                    self.counts["unique_fonts"] += 1
            except (OSError, ValueError, OverflowError):
                pass
        result = self.fonts[raw]
        if result and len(result) <= self.budget:
            self.budget -= len(result)
            self.counts["font_references"] += 1
            return result
        self.counts["missing_fonts"] += 1
        return None

    def sheets(self, refs):
        """Archive explicit stylesheets in source order. Never follow an embedded import."""
        result, files = [], []
        for n, ref in enumerate(refs, start=1):
            try:
                data, charset = self.read(ref, sheet=True)
                if not data or len(data) > min(self.budget, source.IMAGE_LIMIT):
                    raise ValueError()
                css, _ = source.decode(data, charset)
            except (OSError, ValueError, OverflowError):
                self.counts["missing_stylesheets"] += 1
                continue
            self.budget -= len(data)
            result.append((n, ref, css))
            self.counts["archived_stylesheets"] += 1
            files.append({"number": n, "file": self.store(ref, data, "css"),
                          "sha256": hashlib.sha256(data).hexdigest()})
        return result, files
