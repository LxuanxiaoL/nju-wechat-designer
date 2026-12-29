#!/usr/bin/env python3
"""完整读取公众号文章或本地 HTML。可保存逐字节原件、正文、结构索引和离线预览。

Adapted from XUMUMI/read-wechat-articles, Copyright (c) 2026 XUMUMI.
MIT license in vendor/read_wechat_articles/LICENSE. Full source is authoritative.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

if __package__:
    from . import article_source as source
else:
    import article_source as source

BLOCK_TAGS = set("p div section article h1 h2 h3 h4 h5 h6 blockquote pre li tr br".split())
VOID_TAGS = set("area base br col embed hr img input link meta param source track wbr".split())
ANIM_TAGS = set("animate animatetransform animatemotion animatecolor set discard".split())
CSS_URL = re.compile(r"""url\s*\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*?))\s*\)""", re.I)
ROOTS = ("js_content", "js_article_content", "rich_media_content", "rich_media_content_text")


def css_value(match):
    return next(v.strip() for v in match.groups() if v is not None)


def root_rank(attrs):
    if attrs.get("id") in ROOTS[:2]:
        return ROOTS.index(attrs["id"])
    classes = attrs.get("class", "").split()
    for n in (2, 3):
        if ROOTS[n] in classes:
            return n
    return None


class Document(HTMLParser):
    """Index source offsets. Never serialize a parsed DOM to recover the original."""
    def __init__(self, text, local_body=False):
        super().__init__(convert_charrefs=True)
        self.text = text
        self.local_body = local_body
        self.lines = [0] + [m.end() for m in re.finditer("\n", text)]
        self.roots = []
        self.open_roots = []
        self.meta = {}
        self.title = []
        self.mode = None
        self.sheets = []
        self.sheet_refs = []
        self.sheet_order = []
        self.tags = Counter()
        self.feed(text)
        self.close()

    def position(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        self.tags[tag] += 1
        if tag == "meta":
            key = (a.get("property") or a.get("name", "")).lower()
            if a.get("content"):
                self.meta.setdefault(key, a["content"].strip())
        if tag == "link" and "stylesheet" in a.get("rel", "").lower().split():
            self.sheet_refs.append(a.get("href", ""))
            self.sheet_order.append({"offset": self.position(), "media": a.get("media", ""),
                                     "alternate": "alternate" in a.get("rel", "").lower().split() or "disabled" in a})
        if tag == "style":
            self.sheets.append({"offset": self.position(), "css": "", "media": a.get("media", "")})
            self.mode = "style"
        elif tag == "title" and not self.open_roots:
            self.mode = "title"
        for root in self.open_roots:
            if tag == root["tag"]:
                root["depth"] += 1
        rank = root_rank(a)
        if self.local_body and tag == "body":
            rank = len(ROOTS)
        if rank is not None:
            start = self.position()
            root = dict(rank=rank, tag=tag, depth=1, start=start,
                        inner=start + len(self.get_starttag_text()))
            self.open_roots.append(root)
            self.roots.append(root)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        end = self.position() + len(self.get_starttag_text())
        self.finish(tag, end, end)

    def finish(self, tag, start, end):
        if self.mode == tag:
            self.mode = None
        for r in self.open_roots[:]:
            if r["tag"] == tag:
                r["depth"] -= 1
                if not r["depth"]:
                    r.update(end=end, close=start)
                    self.open_roots.remove(r)

    def handle_endtag(self, tag):
        if self.mode == tag or any(r["tag"] == tag for r in self.open_roots):
            pos = self.position()
            self.finish(tag, pos, self.text.index(">", pos) + 1)

    def handle_data(self, data):
        if self.mode == "style":
            self.sheets[-1]["css"] += data
        if self.mode == "title":
            self.title.append(data)

    def find_root(self):
        if not self.roots and self.local_body:
            return dict(rank=len(ROOTS), start=0, inner=0, close=len(self.text), end=len(self.text))
        if not self.roots:
            raise ValueError("页面缺少微信正文容器，可能是验证页、失效链接或动态空壳。已停止。")
        rank = min(r["rank"] for r in self.roots)
        roots = [r for r in self.roots if r["rank"] == rank]
        if len(roots) != 1 or "end" not in roots[0]:
            raise ValueError("正文容器重复或不完整，无法确认正文范围。")
        return roots[0]


class ArticleParser(HTMLParser):
    """Index every body tag, hidden subtree, style and SVG. Text is just one view."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = Counter()
        self.parts = []
        self.images = {}
        self.links = []
        self.animations = []
        self.styles = []
        self.mode = None

    def index_css(self, css):
        for match in CSS_URL.finditer(css):
            self.add_image(css_value(match))

    def add_image(self, value):
        if value and not value.startswith("#"):
            self.images.setdefault(value, None)

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        self.tags[tag] += 1
        if tag in BLOCK_TAGS:
            self.parts.append("\n")
        if tag in ("script", "style"):
            self.mode = tag
        if "style" in a:
            self.styles.append(a["style"])
            self.index_css(a["style"])
        if tag in ("img", "image", "feimage"):
            self.add_image(a.get("data-src") or a.get("src") or a.get("href") or a.get("xlink:href"))
        if tag in ANIM_TAGS:
            self.animations.append({"tag": tag, "attrs": a})
        for k in ("href", "xlink:href", "data-href", "data-url", "data-link",
                  "data-miniprogram-path", "data-link-url", "data-itemshowtype-url"):
            value = a.get(k, "").strip()
            if value and not value.startswith("#") and tag not in ("image", "feimage", "use"):
                self.links.append({"number": len(self.links)+1, "tag": tag, "attr": k, "target": value})

    def handle_endtag(self, tag):
        if self.mode == tag:
            self.mode = None
        if tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.mode == "style":
            self.index_css(data)
        if not self.mode:
            self.parts.append(data)


def parse(html, url=None, *, local_body=False):
    doc = Document(html, local_body and url is None)
    root = doc.find_root()
    body = html[root["start"]:root["end"]]
    if not html[root["inner"]:root["close"]].strip():
        raise ValueError("未收到正文，可能依赖动态脚本或需要验证。未启动浏览器。")
    article = ArticleParser()
    article.feed(body)
    article.close()
    meta = doc.meta
    short_url, long_url = source.article_links(html, meta)
    title = meta.get("og:title") or meta.get("twitter:title") or "".join(doc.title).strip()
    author = meta.get("author") or meta.get("og:article:author")
    if not author:
        nick = re.search(r"""\bvar\s+nickname\s*=\s*(?:htmlDecode\(\s*)?["']([^"'\r\n<>]{1,96})["']""", html)
        author = unescape(nick[1]) if nick else None
    stamp = re.search(r"""\bvar\s+(?:ct|create_time)\s*=\s*["']?(\d{10})\b""", html)
    if not stamp:
        stamp = re.search(r'(?:publish_time%22%3A|publish_time["\']?\s*[:=]\s*["\']?)(\d{10})', html)
    published = meta.get("article:published_time")
    if stamp:
        try:
            published = datetime.fromtimestamp(int(stamp[1])).astimezone().isoformat(timespec="minutes")
        except (OSError, OverflowError, ValueError):
            pass
    lines = (" ".join(line.split()) for line in "".join(article.parts).replace("\u200b", "").splitlines())
    content = "\n\n".join(line for line in lines if line)
    return {
        "title": title, "author": author, "published_at": published, "url": url,
        "short_url": short_url, "long_url": long_url,
        "source_signals": source.source_signals(html[:root["start"]]+html[root["end"]:], long_url, content),
        "content": content, "images": list(article.images),
        "html": html, "body_html": body, "body_range": [root["start"], root["end"]],
        "local_body": root["rank"] == len(ROOTS),
        "document_tags": dict(doc.tags), "body_tags": dict(article.tags),
        "stylesheets": doc.sheets, "stylesheet_links": doc.sheet_refs,
        "stylesheet_order": doc.sheet_order, "inline_styles": article.styles,
        "animations": article.animations, "links": article.links,
    }


def linked_target(record, number):
    if not 1 <= number <= len(record["links"]):
        raise ValueError("正文链接序号不存在。")
    value = record["links"][number - 1]["target"]
    if not value.startswith(("/s/", "/s?", "//", "http://", "https://")):
        raise ValueError("无法确认是公开图文，未打开。")
    url = source.resource_url(urljoin(source.ORIGIN, value))
    if not source.allowed(url):
        raise ValueError("该目标不属于支持的公众号图文地址，未打开。请使用已保存的本地文件。")
    return url


def download(url):
    data, charset = source.fetch(url)
    return source.decode(data, charset)[0]


def candidates(*links):
    """Use only supplied pairs. Never guess a short code or another article."""
    urls = list(dict.fromkeys(source.share_url(u) for u in links if u))
    if not urls or any(not source.allowed(u) for u in urls):
        raise ValueError("仅支持微信公开图文地址。")
    if len(urls) == 1:
        return urls
    keys = [source.public_key(u) for u in urls]
    if (len(keys) != 2 or not all(keys) or
            sum(key.startswith("/s/") for key in keys) != 1):
        raise ValueError("请为同一篇文章提供一个公开短链接和一个标准长链接。")
    return sorted(urls, key=lambda u: not source.public_key(u).startswith("/s/"))


def public_article(urls, session=None, *, encoding=None):
    """A failed or mismatched short link falls back to the supplied long one."""
    ordered = candidates(*urls)
    wanted = source.public_key(ordered[-1])
    for number, url in enumerate(ordered):
        last = number == len(ordered)-1
        try:
            # Never open a verification window when a long fallback is available.
            fetch = session.fetch if last and session else source.fetch
            data, charset = fetch(url)
            raw, enc = source.decode(data, encoding or charset)
            obj = parse(raw, url)
            if not obj["title"] or not (obj["content"] or obj["images"] or obj["animations"]
                                        or any(obj["body_tags"].get(t) for t in ("video","iframe","mpvideo","svg","mp-common-videosnap"))):
                raise ValueError("返回页缺少标题或有效正文，未计入阅读。")
            actual = source.public_key(obj.get("long_url"))
            if wanted and not wanted.startswith("/s/") and actual != wanted:
                raise ValueError("返回的文章标识与指定的长链接不一致。")
            if source.public_key(url) and source.public_key(url).startswith("/s/") and obj["short_url"] and (
                    source.public_key(url) != source.public_key(obj["short_url"])):
                raise ValueError("返回的文章短地址不一致。")
            return obj, data, enc
        except ValueError:
            if last:
                raise
            print("短链接未取到可核对正文，改读同篇长链接。", file=sys.stderr, flush=True)


def write_new(path, data):
    with path.open("xb") as f:
        f.write(data)


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def save(record, data, encoding, out, *, preview=False, fetch_assets=False, local=None, native_events=False):
    if __package__:
        from .article_motion import describe
    else:
        from article_motion import describe
    out.mkdir(parents=True, exist_ok=False)
    raw = out / "source.html"
    write_new(raw, data)
    write_new(out / "body.html", record["body_html"].encode("utf-8"))
    index = {k: v for k, v in record.items() if k not in ("html", "body_html")}
    if index["url"]:
        index["url"] = index["url"].partition("?")[0]
    index.update(source_file=raw.name, body_file="body.html", encoding=encoding, bytes=len(data),
                 sha256=hashlib.sha256(data).hexdigest())
    write_new(out / "article.json", dump(index).encode("utf-8"))
    write_new(out / "effects.json", dump(describe(record["body_html"], record["stylesheets"])).encode("utf-8"))
    result = {"directory": str(out.resolve()), "bytes": len(data), "sha256": index["sha256"],
              "svg": record["body_tags"].get("svg", 0), "animations": len(record["animations"]),
              "inline_styles": len(record["inline_styles"]), "images": len(record["images"]),
              "links": len(record["links"])}
    if preview:
        if __package__:
            from .article_preview import render
            from .inspect_layout import read_report, InputError
        else:
            from article_preview import render
            from inspect_layout import read_report, InputError
        # Render only from the bytes already on disk. Nothing in this file is ever executed.
        saved = raw.read_bytes()
        if saved != data:
            raise ValueError("原件写入校验失败，已停止预览。")
        snapshot = parse(saved.decode(encoding), local_body=record["local_body"])
        view, stats = render(snapshot, local=local, fetch_assets=fetch_assets, out=out, native_events=native_events)
        write_new(out / "preview.html", view.encode("utf-8"))
        try:
            layout = read_report(raw, encoding=encoding)
        except InputError:
            stats["layout_report"] = "正文结构不满足独立统计条件，请核对原件及 effects.json。"
        else:
            write_new(out / "layout.json", dump(layout).encode("utf-8"))
            stats["layout_report"] = "layout.json"
        write_new(out / "preview.json", dump(stats).encode("utf-8"))
        result["preview"] = {k: v for k, v in stats.items() if k not in ("style_files", "stylesheet_effects", "local_event_adapters", "media_files")}
        result["preview"]["local_event_adapters"] = len(stats["local_event_adapters"])
    return result


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="公开微信图文链接或已保存的文章 HTML 路径")
    parser.add_argument("--out-dir", type=Path, help="使用新目录保存源码与索引，省略则输出包含全文的 JSON")
    parser.add_argument("--preview", action="store_true", help="从已保存的 HTML 生成单文件离线预览")
    parser.add_argument("--serve", action="store_true", help="生成预览，仅通过一次性本机地址提供该预览")
    parser.add_argument("--native-events", action="store_true", help="保留原始触摸事件，不启用可逆开合的本地点击适配")
    parser.add_argument("--local-body", action="store_true", help="本地无微信正文容器时读取 body 或 HTML 片段")
    parser.add_argument("--fetch-assets", action="store_true", help="由 Python 保存正文的微信 CDN 图片及静态样式表")
    parser.add_argument("--link", type=int, help="仅从本地存档中选取指定序号的子文章，另存到新目录")
    parser.add_argument("--encoding", help="输入 HTML 的字符集，默认自动识别")
    parser.add_argument("--alternate", help="同一篇的另一种公开地址。无论顺序如何，总是先短后长")
    parser.add_argument("--manual-verify", action="store_true", help="遇到微信验证时允许通过独立窗口交给本人操作")
    args = parser.parse_args()
    if args.serve:
        args.preview = True
    if args.local_body and ("://" in args.input or args.input.startswith("//")):
        parser.error("--local-body 只接受本地文件")
    if (args.preview or args.link is not None) and not args.out_dir:
        parser.error("--preview 或 --link 要同时指定 --out-dir")
    if args.fetch_assets and not args.preview:
        parser.error("--fetch-assets 需要 --preview")
    if args.link is not None and ("://" in args.input or args.input.startswith("//")):
        parser.error("--link 只接受已保存的本地父文章")
    if args.out_dir and args.out_dir.exists():
        parser.error("输出目录已存在，请指定新目录")
    url = source.resource_url(args.input) if args.input.lower().startswith(("https://","http://","//")) else None
    if not url:
        data, charset, _ = source.read_input(args.input)
        text, encoding = source.decode(data, args.encoding or charset)
        record = parse(text, local_body=args.local_body)
        if args.link is not None:
            url = linked_target(record, args.link)
        elif args.alternate or args.manual_verify:
            parser.error("本地复看不需要链接候选或在线验证")
    if url:
        if __package__:
            from .manual_verify import ManualSession
        else:
            from manual_verify import ManualSession
        with ManualSession(enabled=args.manual_verify) as session:
            record, data, encoding = public_article([url, args.alternate], session, encoding=args.encoding)
    if args.out_dir:
        record = save(record, data, encoding, args.out_dir, preview=args.preview,
                      fetch_assets=args.fetch_assets, local=None if url else Path(args.input), native_events=args.native_events)
    sys.stdout.write(dump(record))
    if args.serve:
        if __package__:
            from .html_workflow import serve_once
        else:
            from html_workflow import serve_once
        serve_once((args.out_dir / "preview.html").read_bytes(),
                   delivered_message="本地预览已送达。一次性服务已关闭。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError) as exc:
        print("读取失败，" + str(exc), file=sys.stderr)
        raise SystemExit(1)
