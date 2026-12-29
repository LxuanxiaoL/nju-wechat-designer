"""Network boundary for public article HTML and explicitly requested static images.

Adapted from XUMUMI/read-wechat-articles (MIT, 2026). See vendor/read_wechat_articles/LICENSE.
The browser never receives a network URL from this module.
"""
from __future__ import annotations

import codecs
import gzip
import plistlib
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ORIGIN = "https://mp.weixin.qq.com/"
CDNS = frozenset(("mmbiz.qpic.cn", "mmecoa.qpic.cn", "mmbiz.qlogo.cn", "res.wx.qq.com"))
IMAGE_LIMIT = 32 * 1024 * 1024
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140.0 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Accept-Encoding": "identity",
}


def allowed(url, *, image=False, sheet=False):
    """Exact authority, never accept userinfo, scheme changes or arbitrary ports."""
    if not url or re.search(r"[\x00-\x20\x7f\\]", url):
        return False
    try:
        p = urlsplit(url)
    except ValueError:
        return False
    if p.scheme != "https":
        return False
    host = p.netloc.lower()
    if sheet:
        return (host == "res.wx.qq.com" and p.path.startswith("/mmbizappmsg/")
                and p.path.endswith(".css") and ".." not in p.path)
    if image:
        return host in CDNS
    if host != "mp.weixin.qq.com":
        return False
    return (p.path in ("/s", "/mp/appmsg/show", "/mp/appmsg/show/") or
            re.fullmatch(r"/s/[\w~-]+/?", p.path, re.ASCII) is not None)


def resource_url(value):
    value = value.strip()
    if value.startswith("//"):
        value = "https:" + value
    if value.startswith("http://"):
        value = "https:" + value[5:]
    return value.split("#", 1)[0]


class LimitedRedirect(HTTPRedirectHandler):
    def __init__(self, image, sheet=False):
        super().__init__()
        self.image = image
        self.sheet = sheet

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(urljoin(req.full_url, newurl), image=self.image, sheet=self.sheet):
            raise ValueError("重定向超出当前读取范围，已停止。")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, *, image=False, sheet=False):
    """One unauthenticated read. Never send cookies or follow an article from an image."""
    if not allowed(url, image=image, sheet=sheet):
        raise ValueError("仅支持公开的 HTTPS 微信图文地址或本地 HTML。")
    try:
        request = Request(url, headers=HEADERS)
        with build_opener(LimitedRedirect(image, sheet)).open(request, timeout=20) as response:
            if response.status != 200 or not allowed(response.geturl(), image=image, sheet=sheet):
                raise ValueError("响应无效或不完整。")
            mime = response.headers.get_content_type()
            if sheet and mime != "text/css":
                raise ValueError("样式表响应类型不符。")
            if not image and not sheet and mime not in ("text/html", "application/xhtml+xml"):
                raise ValueError("未收到 HTML，已停止。")
            size = response.headers.get("Content-Length")
            if (image or sheet) and size and int(size) > IMAGE_LIMIT:
                raise ValueError("资源过大。")
            data = response.read(IMAGE_LIMIT + 1) if image or sheet else response.read()
            if size and int(size) != len(data):
                raise ValueError("响应长度不符，未作为完整文件保存。")
            enc = response.headers.get("Content-Encoding", "identity").lower()
            if enc in ("gzip", "x-gzip") and not image:
                data = gzip.decompress(data)
            elif enc not in ("identity", ""):
                raise ValueError("不支持此传输编码，已停止。")
            if (image or sheet) and len(data) > IMAGE_LIMIT:
                raise ValueError("资源过大。")
            return data, response.headers.get_content_charset()
    except HTTPError as exc:
        exc.close()
        raise ValueError(f"服务器返回 HTTP {exc.code}，未改用浏览器。") from None
    except (OSError, URLError, UnicodeError):
        raise ValueError("读取失败，未改用浏览器。可改用已保存的本地 HTML。") from None


def read_input(value):
    if value.lower().startswith(("https://", "http://", "//")):
        url = resource_url(value)
        data, charset = fetch(url)
        return data, charset, url
    if "://" in value or value.startswith("\\\\"):
        raise ValueError("请提供公开图文链接或本地 HTML 文件。")
    path = Path(value)
    if path.suffix.lower() == ".webarchive" and path.is_file():
        record = archive(path).get("WebMainResource", {})
        html = record.get("WebResourceData")
        if not isinstance(html, bytes) or "html" not in str(record.get("WebResourceMIMEType", "text/html")).lower():
            raise ValueError("存档主文档不是 HTML。")
        return html, record.get("WebResourceTextEncodingName"), None
    if path.suffix.lower() not in (".html", ".htm") or not path.is_file():
        raise ValueError("未找到本地 HTML 文件。")
    return path.read_bytes(), None, None


def archive(path):
    try:
        with path.open("rb") as f:
            value = plistlib.load(f)
    except (ValueError, plistlib.InvalidFileException):
        raise ValueError("无法解析 Safari 网页存档。") from None
    if not isinstance(value, dict) or not isinstance(value.get("WebMainResource"), dict):
        raise ValueError("Safari 网页存档缺少主文档。")
    return value


def decode(data, charset=None):
    if data.startswith(codecs.BOM_UTF8):
        charset = "utf-8-sig"
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        charset = "utf-16"
    if not charset:
        meta = re.search(br"""<meta\b[^>]*?\bcharset\s*=\s*["']?\s*([\w.-]+)""",
                         data[:8192], re.I)
        charset = meta[1].decode("ascii") if meta else "utf-8"
    try:
        encoding = codecs.lookup(charset).name
        if encoding in ("gb2312", "gbk"):
            encoding = "gb18030"
        if encoding not in ("utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be",
                            "gb18030", "big5", "cp1252", "iso8859-1"):
            raise ValueError("编码不受支持，请提供 UTF-8 文件。")
        return data.decode(encoding, errors="strict"), encoding
    except (LookupError, UnicodeError):
        raise ValueError("无法无损解码，请指定正确的 --encoding。") from None
