#!/usr/bin/env python3
"""Read an explicit list of public WeChat articles, resume locally, and count distinct bodies."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import time

if __package__:
    from . import read_article as reader, article_source as source
    from .manual_verify import ManualSession, ManualPaused
else:
    import read_article as reader
    import article_source as source
    from manual_verify import ManualSession, ManualPaused


def queue(path):
    """JSON list, the W sample list, or one line of short/long public URLs per article."""
    raw = path.read_text("utf-8-sig")
    if path.suffix.lower() == ".json":
        rows = json.loads(raw)
        if isinstance(rows, dict) and "samples" in rows:
            rows = [r for r in rows["samples"] if r.get("source") == "W"]
    else:
        rows = [{"links": line.split()} for line in raw.splitlines()
                if line.strip() and not line.lstrip().startswith("#")]
    if not isinstance(rows, list) or not rows:
        raise ValueError("请输入非空文章清单。")
    result, ids = [], set()
    for i, row in enumerate(rows, 1):
        if isinstance(row, str):
            row = {"url": row}
        if not isinstance(row, dict):
            raise ValueError(f"第 {i} 条不是有效的文章记录。")
        ref = row.get("id", f"P{i:03}")
        if (not isinstance(ref, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,45}", ref)
                or ref.upper() in ids or re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)\d", ref.upper())):
            raise ValueError(f"第 {i} 条的编号重复或不符合要求。")
        ids.add(ref.upper())
        links = row.get("links", [row.get(k) for k in ("short_url", "shortUrl", "url", "long_url")])
        if not isinstance(links, list) or not all(v is None or isinstance(v, str) for v in links):
            raise ValueError(f"第 {i} 条的链接列表无效。")
        ordered = reader.candidates(*links)
        if any(not source.public_key(u) for u in ordered):
            raise ValueError(f"{ref} 请只使用公开短地址或含四个文章标识的长地址。")
        result.append((ref, ordered))
    return result


def local_pairs(paths):
    """Only use explicitly supplied archives with a match on all four identifiers."""
    pairs = {}
    for path in paths:
        data, charset, _ = source.read_input(str(path))
        text, _ = source.decode(data, charset)
        article = reader.parse(text)
        key, short = source.public_key(article["long_url"]), article["short_url"]
        if key and short:
            if key in pairs and pairs[key] != short:
                raise ValueError("存档中的同篇短地址冲突，请核对原件。")
            pairs[key] = short
    return pairs


def matched_links(links, pairs):
    long = source.public_key(links[-1])
    if len(links) == 1 and long in pairs:
        return reader.candidates(pairs[long], links[-1])
    return links


def fingerprint(record):
    return hashlib.sha256(record["body_html"].encode("utf-8")).hexdigest()


def saved_record(folder, links, preview=False, fetch_assets=False):
    """Verify the local copy against both its recorded hash and the current row."""
    names = ["source.html", "body.html", "article.json", "effects.json", "read-receipt.json"]
    if preview:
        names += ["preview.html", "preview.json"]
    if folder.is_symlink() or not folder.is_dir() or any(
            (folder/n).is_symlink() or not (folder/n).is_file() for n in names):
        raise ValueError("已有目录不完整或不是此工具的归档，保留原目录。")
    receipt = json.loads((folder/"read-receipt.json").read_text("utf-8"))
    index = json.loads((folder/"article.json").read_text("utf-8"))
    if fetch_assets and not receipt.get("fetch_assets"):
        raise ValueError("旧归档只有源码。请用新的预览目录另存资源。")
    data = (folder/"source.html").read_bytes()
    if hashlib.sha256(data).hexdigest() != index["sha256"]:
        raise ValueError("已有原件摘要不同，未覆盖。")
    record = reader.parse(source.decode(data, index["encoding"])[0])
    if (folder/"body.html").read_bytes() != record["body_html"].encode("utf-8"):
        raise ValueError("正文与原件不一致，未覆盖。")
    actual = {source.public_key(record.get(field)) for field in ("short_url", "long_url")}
    stored = set(receipt["keys"])
    for url in links:
        key = source.public_key(url)
        if key not in stored and key not in actual:
            raise ValueError("编号与原归档不符，请核对清单。")
    if fingerprint(record) != receipt["body_sha256"]:
        raise ValueError("已有正文摘要不一致。")
    return record


def commit(directory, ref, links, article, data, enc, preview, fetch_assets):
    # A stopped import never leaves a partially completed article under its final ID.
    with TemporaryDirectory(dir=directory, prefix=".reading-") as tmp:
        out = Path(tmp) / ref
        reader.save(article, data, enc, out, preview=preview, fetch_assets=fetch_assets)
        receipt = {"keys": [source.public_key(u) for u in links], "body_sha256": fingerprint(article),
                   "fetch_assets": fetch_assets}
        reader.write_new(out/"read-receipt.json", reader.dump(receipt).encode())
        if (out/"source.html").read_bytes() != data:
            raise ValueError("保存的字节与输入不一致。")
        dest = directory/ref
        if dest.exists() or dest.is_symlink():
            raise ValueError("目标已存在，未覆盖。")
        out.rename(dest)


def execute(rows, out, *, resume=False, manual=False, preview=False, fetch_assets=False,
            delay=2.0, seconds=900):
    out = Path(out)
    if out.is_symlink():
        raise ValueError("请选择普通目录。")
    out.mkdir(parents=True, exist_ok=resume)
    log = out/"read-log.jsonl"
    if log.is_symlink() or (log.exists() and (not log.is_file() or log.stat().st_nlink != 1)):
        raise ValueError("请选择新的日志目录。")
    keys, bodies, counts = {}, {}, Counter()
    last = None
    with ManualSession(enabled=manual, seconds=seconds) as session:
        for ref, urls in rows:
            info = {"id": ref}
            try:
                dest = out/ref
                verified = resume and dest.exists()
                known = keys.get(source.public_key(urls[-1]))
                if known and not verified:
                    info.update(state="duplicate", same_as=known)
                else:
                    if verified:
                        obj = saved_record(dest, urls, preview, fetch_assets)
                    else:
                        if last is not None:
                            time.sleep(max(0, delay-(time.monotonic()-last)))
                        last = time.monotonic()
                        print(ref, "先试短链接" if "/s/" in urls[0] else "读取长链接", flush=True)
                        obj, data, enc = reader.public_article(urls, session)
                    digest = fingerprint(obj)
                    key = source.public_key(obj["long_url"]) or source.public_key(urls[-1])
                    same = keys.get(key) or bodies.get(digest)
                    if same:
                        info.update(state="duplicate", same_as=same)
                    else:
                        if not verified:
                            commit(out, ref, urls, obj, data, enc, preview, fetch_assets)
                        keys[key] = ref
                        bodies[digest] = ref
                        if obj.get("short_url"):
                            keys[source.public_key(obj["short_url"])] = ref
                        info.update(state="verified" if verified else "saved",
                                    body_sha256=digest, short_url=obj["short_url"], long_url=obj["long_url"],
                                    images=len(obj["images"]), animations=len(obj["animations"]))
            except ManualPaused:
                info.update(state="paused", reason="未收到人工验证后的正文，保留进度。")
            except source.VerificationRequired:
                info.update(state="pending", reason="待人工验证")
            except (KeyError, ValueError, OSError, UnicodeError, TypeError, LookupError) as exc:
                info.update(state="failed", reason=type(exc).__name__)
            counts[info["state"]] += 1
            with log.open("a", encoding="utf8") as stream:
                stream.write(json.dumps(info, ensure_ascii=False)+"\n")
            print(ref, info["state"], info.get("reason", ""), flush=True)
            if info["state"] == "paused":
                break
    total = counts["saved"] + counts["verified"]
    return {"requested": len(rows), "distinct_bodies": total,
            "states": dict(counts), "not_attempted": len(rows)-sum(counts.values())}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path, help="JSON 清单、研究册或一行一篇的地址文本")
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--saved", nargs="+", type=Path, default=[], help="从指定本地文章提取同篇短链接")
    ap.add_argument("--resume", action="store_true", help="核对已有原件并继续读取未完成文章")
    ap.add_argument("--manual-verify", action="store_true", help="本人在临时浏览器中完成微信验证")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--fetch-assets", action="store_true")
    ap.add_argument("--seconds", type=int, default=900, help="人工验证等待时间，30 至 3600 秒")
    ap.add_argument("--interval", type=float, default=2, help="相邻请求起始间隔，单位秒")
    args = ap.parse_args()
    if args.fetch_assets and not args.preview:
        ap.error("--fetch-assets 需要 --preview")
    if not 30 <= args.seconds <= 3600 or not 1 <= args.interval <= 3600:
        ap.error("请核对等待时长和读取间隔")
    pairs = local_pairs(args.saved)
    rows = [(ref, matched_links(links, pairs)) for ref, links in queue(args.manifest)]
    report = execute(rows, args.out_dir, resume=args.resume, manual=args.manual_verify,
                     preview=args.preview, fetch_assets=args.fetch_assets, delay=args.interval,
                     seconds=args.seconds)
    print(reader.dump(report))
    # An explicitly identified duplicate is accounted for. Only unfinished
    # rows should ask the caller to resume.
    return 0 if report["distinct_bodies"] + report["states"].get("duplicate", 0) == len(rows) else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, LookupError) as exc:
        print("未完成读取。"+str(exc), file=sys.stderr)
        raise SystemExit(1)
