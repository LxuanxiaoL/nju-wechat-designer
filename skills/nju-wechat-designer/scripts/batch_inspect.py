#!/usr/bin/env python3
"""离线批量分析本地微信及秀米 HTML 和秀米 JSON。与 inspect_layout.py 放在同一目录。"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys

if __package__:
    from . import inspect_layout as reader
else:
    import inspect_layout as reader


EXTENSIONS = {".htm", ".html", ".json"}
COLUMNS = (
    ("text_chars", "正文字符"), ("horizontal_groups", "横滑组"),
    ("image_refs", "图片引用"), ("svg", "SVG"), ("animations", "SVG 动画"),
    ("direct_event_animations", "直接触发动画"), ("gif_hints", "GIF 线索"),
    ("animated_gifs", "本地多帧 GIF"), ("link_areas", "链接热区"), ("click_areas", "具名点按热区"),
)
REVIEW = "GIF 帧数取自本地文件结构，SVG 动效取自源码声明。播放、横滑、热区命中及跳转都需在手机上实测。"


def redirected(info):
    return reader.redirected(info)


def directory(name):
    """Reject symlinks and junctions before descending into a supplied path."""
    path = reader.local_path(name).absolute()
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if redirected(info) or not stat.S_ISDIR(info.st_mode):
            raise reader.InputError("只接受普通本地目录。请检查目录或上级路径是否为链接。")
    return path


def sources(folder):
    root = directory(folder)
    paths = sorted((p for p in root.iterdir() if p.suffix.lower() in EXTENSIONS),
                   key=lambda p: (p.name.casefold(), p.name))
    if not paths:
        raise reader.InputError("所选目录当前层没有 .html、.htm 或 .json 候选文件。")
    return [(f"F{i:04d}", p) for i, p in enumerate(paths, 1)]


class ContentParser(reader.HTML):
    """Normalize visible text temporarily for grouping without emitting any source text."""
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        node = self.stack[-1]
        if node.tag not in reader.SKIP and data.strip():
            self.parts.append((node, data))


def fingerprint(markup, root_id):
    """Keep content identity separate from typography, wrappers and aggregate counts."""
    parser = ContentParser()
    parser.feed(markup)
    parser.close()
    root, _ = reader.select(parser.root, root_id)
    nodes = list(reader.walk(root, body=True))
    active = set(nodes)
    text = "".join(piece for node, piece in parser.parts if node in active)
    norm = " ".join(re.sub(r"[\u200b-\u200d\ufeff]", "", text).split())
    digest = hashlib.sha256()

    def feed(*record):
        digest.update(json.dumps(record, ensure_ascii=True, separators=(",", ":")).encode("ascii"))
        digest.update(b"\n")

    feed("text", norm)
    has_content = bool(norm)
    for node in nodes:
        a = node.attr
        if node.tag in ("img", "image", "mp-img", "a", "area", "use"):
            keys = (("href", "xlink:href", "data-href") if node.tag in ("a", "area") else
                    ("data-src", "data-original", "xlink:href", "href", "src"))
            value = next((a[k].strip() for k in keys if a.get(k)), "")
            if value:
                role = "link" if node.tag in ("a", "area") else "image"
                feed(role, value)
                has_content |= role == "image"
        for k in ("background", "background-image"):
            for match in reader.URL_RX.finditer(node.style.get(k, "")):
                value = next((v.strip() for v in match.groups() if v), "")
                if value:
                    feed("background", value)
                    has_content = True
        if node.tag in reader.GEOMETRY - {"image", "use"}:
            # Distinguish vector illustrations that share text and image counts.
            feed(node.tag, [a.get(k, "") for k in
                            "x y x1 y1 x2 y2 cx cy r rx ry width height d points transform fill stroke".split()])
            has_content = True
    if not has_content:
        raise reader.InputError("缺少可统计的正文、图像引用或矢量图形，请检查是否仅保存了脚本或空外壳。")
    return digest.digest()


def inspect(path, encoding, root_id, *, local_images=True):
    info = path.lstat()
    if redirected(info) or not stat.S_ISREG(info.st_mode):
        raise reader.InputError("该项为链接、目录或非常规文件，已跳过。")
    markup = path.read_text(encoding=encoding)
    fmt = "HTML"
    if path.suffix.lower() == ".json" or markup.lstrip().startswith("{"):
        try:
            markup = json.loads(markup)["$appendix"]["htmlForPreview"]
        except (json.JSONDecodeError, TypeError, KeyError, RecursionError):
            raise reader.InputError("无法读取秀米 JSON 的 $appendix.htmlForPreview 字段。") from None
        fmt = "秀米 JSON"
    if not isinstance(markup, str) or not re.search(r"<[a-zA-Z][^>]*>", markup):
        raise reader.InputError("内容为空或缺少 HTML 元素。")
    report = reader.analyse(markup, root_id, source_path=path if fmt == "HTML" and local_images else None)
    group_key = fingerprint(markup, root_id)
    exact_key = hashlib.sha256(markup.encode("utf-8")).digest()
    counts = dict(report["summary"])
    counts["link_areas"] = sum(bool(entry["areas"]) for entry in report["links"])
    counts["click_areas"] = sum(
        any(e.lower() in ("click", "dblclick", "touchstart", "touchend") for e in source["events"])
        and any(match["areas"] for match in source["matches"])
        for source in report["triggers"].values())
    return fmt, exact_key, group_key, counts, reader.markdown(report)


def link(number):
    return f"[{number}]({number}.md)"


def index_markdown(rows):
    good = [r for r in rows if r["counts"]]
    groups = [r for r in good if r["status"] == "组内首份"]
    exact = sum(r["status"] == "源码重复" for r in good)
    probable = len(good) - len(groups) - exact
    lines = [
        "# 图文排版批量索引", "", "> " + REVIEW, "",
        f"共 {len(rows)} 份来源，读取成功 {len(good)} 份，失败 {len(rows) - len(good)} 份。"
        f"成功来源中有 {exact} 份预览源码重复、{probable} 份疑似同篇。"
        f"按正文特征归为 {len(groups)} 组，独立文章数有待核对。", "",
        "| 编号 | 来源 | 结果 | 组内首份 | " + " | ".join(c[1] for c in COLUMNS) + " |",
        "|---|---|---|---|" + "---:|" * len(COLUMNS),
    ]
    for row in rows:
        first = row["first"]
        cells = [link(row["id"]), row["format"], row["status"],
                 link(first) if first and first != row["id"] else ("本条" if first else "—")]
        cells += [str(row["counts"][k]) if row["counts"] else "—" for k, _ in COLUMNS]
        lines.append("| " + " | ".join(cells) + " |")
    totals = [str(sum(r["counts"][k] for r in groups)) if groups else "—" for k, _ in COLUMNS]
    lines.extend(["| **每组取首份** | — | — | — | " + " | ".join(totals) + " |", ""])
    if len(good) < len(rows):
        lines.extend(["## 未能读取的来源", ""])
        lines.extend(f"- {link(r['id'])}　{r['error']}" for r in rows if r["error"])
        lines.append("")
    lines.extend([
        "## 统计口径", "",
        "- 正文按非空白字符统计，图片按引用位置计数。零个字符不能推断图片内是否含文字。",
        "- 多帧 GIF 是 GIF 线索的一部分，只计同名资源目录中读到完整结构且至少两帧的引用。"
        "逐条报告列出帧数、尺寸及延时。重复引用同一文件会分别计数。",
        "- 直接触发动画按 begin 中未指明来源 ID 的点击、触摸或鼠标按下与松开事件统计。"
        "同一动画计一次。多个动画可能由同一手势触发。",
        "- 链接热区按包含几何元素的 SVG 链接计。点按热区按关联几何元素的具名点击或触摸触发源计。"
        "两项可能重叠，无名事件和普通文字链接不计入。",
        "- 源码重复按解码后的 HTML 或 JSON 预览字段比较。疑似同篇按正文文本、图片和链接引用、"
        "矢量图形特征归组。仅以组内首份计入合计，其他版本的细节保留在各自报告中。",
        "- 归组不比较图片文件内容。相同正文可能拥有不同的本地图片或排版。发布篇数和版本关系需人工核实。",
        "- 报告编号对应输入目录当前层的候选文件名排序。原始名称、路径、摘要指纹及链接地址均不写入报告。"
        "保持输入目录内容不变时，可用 --identify 查询单个文件的编号。",
    ])
    return "\n".join(lines) + "\n"


def save(path, text):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(text)


def run(files, output, encoding="utf-8-sig", root_id=None, *, local_images=True):
    dest = directory(output)
    if dest.exists():
        if any(dest.iterdir()):
            raise reader.InputError("输出目录已有内容，请使用新的或空的本地目录。")
    else:
        dest.mkdir(parents=True, exist_ok=False)
    rows, exact, groups = [], {}, {}
    for number, path in files:
        fmt = path.suffix[1:].upper()
        error = ""
        try:
            fmt, exact_key, group_key, counts, body = inspect(path, encoding, root_id, local_images=local_images)
        except reader.InputError as exc:
            error = str(exc)
        except UnicodeError:
            error = "文件编码不匹配，请核对 --encoding。"
        except OSError:
            error = "读取本地文件失败，请核实文件状态和读取权限。"
        except (ValueError, AssertionError, RecursionError, OverflowError, TypeError, IndexError, KeyError):
            error = "文件内容或结构无法解析，请检查原始文件。"
        if error:
            status, first, counts = "读取失败", "", None
            detail = f"[返回批量索引](index.md)\n\n# {number} · 读取失败\n\n{error}\n\n未计入汇总。\n"
        else:
            status = ("源码重复" if exact_key in exact else
                      "疑似同篇" if group_key in groups else "组内首份")
            first = groups.setdefault(group_key, number)
            duplicate = exact.setdefault(exact_key, number)
            note = f"来源 {number}（{fmt}）　{status}"
            if number != first:
                note += f"，组内首份为 {link(first)}，本条仅供对照。"
            if duplicate not in (first, number):
                note += f"与 {link(duplicate)} 的预览源码相同。"
            detail = f"[返回批量索引](index.md)　{note}\n\n> {REVIEW}\n\n{body}"
        save(dest / f"{number}.md", detail)
        rows.append({"id": number, "format": fmt, "status": status, "first": first,
                     "counts": counts, "error": error})
    save(dest / "index.md", index_markdown(rows))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", help="仅扫描此本地目录的当前层")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("-o", "--output", help="新建或空的本地输出目录")
    mode.add_argument("--identify", help="用输入目录内的完整文件名查询编号，仅输出编号")
    ap.add_argument("--root-id", help="为本批所有文件指定同一正文 ID，不含井号")
    ap.add_argument("--no-local-images", action="store_true", help="只分析源码，不检查各 HTML 同名 _files 内的图片")
    ap.add_argument("--encoding", choices=("utf-8-sig", "gb18030", "utf-16"), default="utf-8-sig")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        files = sources(args.folder)
        if args.identify is not None:
            match = next((number for number, p in files if p.name == args.identify), None)
            if not match:
                raise reader.InputError("没有找到完全匹配的候选文件名。仅填写文件名和扩展名，不含目录。")
            print(match)
            return 0
        rows = run(files, args.output, args.encoding, args.root_id, local_images=not args.no_local_images)
    except reader.InputError as exc:
        ap.error(str(exc))
    except (OSError, ValueError, RuntimeError):
        ap.error("目录访问或报告写入失败。已写出的文件不会被覆盖，请检查路径、权限和剩余空间。")
    errors = sum(bool(r["error"]) for r in rows)
    print(f"已写入 index.md 和 {len(rows)} 份逐条报告，其中 {errors} 份未能读取。")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
