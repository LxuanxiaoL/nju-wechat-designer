"""Look up local examples by reading task, visual style, action, evidence or id."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata


def norm(s):
    return unicodedata.normalize("NFKC", s).strip().casefold()


def style_text(s):
    """Keep the reading task independent of the layout shared across columns."""
    family = s.get("layout_family", "")
    words = [s.get("style", ""), family, *s.get("components", [])]
    if family == "南大研会标准模版":
        words.extend(["南大研会标准模板", "紫框", "紫色细线框", "南大紫细线框", "紫色细框"])
    if h := s.get("hybrid"):
        words.extend(["非标参考", "非标模板", "非标模版", "混合制作参考", h["topic"],
                      "原" + s["approach"], "原" + s["approach"].replace("模板", "模版")])
        if h["tier"] in ("重点", "同类", "系列"):
            words.append("非标纪实稿")
        if h["tier"] == "重点":
            words.append("非标范例")
        if h["tier"] == "系列":
            words.append("专访双篇")
    return norm(" ".join(words))


def study(s):
    # Older campus comparisons carry a plain-text caveat and sometimes a list.
    for field in ("interaction", "sequence"):
        if isinstance(s.get(field), dict):
            return s[field]
    return {}


def actions(s):
    """Use observed actions, labels and tags. Suggestions are not observed effects."""
    a = s.get("interaction") if isinstance(s.get("interaction"), dict) else {}
    m = s.get("metrics", {})
    words = [*a.get("labels", []), *a.get("tags", [])]
    if s.get("role") != "primary":
        words.append(s.get("motion", "").replace("没有把首尾动图当作正文点按。", ""))
    if a:
        words.extend(["点按", "点击", a.get("gesture", "")])
    elif s.get("role") == "primary" and not m.get("horizontalItems"):
        words.extend(["纵向顺读", "静态图序"])
    if m.get("smil"):
        words.append("SVG 动画")
    if s.get("id") == "W19":
        words.append("自动 透明度")
    if s.get("id") == "X06":
        words.append("静态对话")
    for path in a.get("routes", []):
        words.extend([path["name"], *path["labels"]])
    if m.get("horizontalItems"):
        words.extend(["横滑", "左右滑动"])
    if "展开收起" in words:
        words.extend(["开合", "展开与收起", "收起展开"])
    return norm(" ".join(words))


def find(samples, a):
    ids = {norm(q) for q in a.terms if re.fullmatch(r'[awscetxi]\d{2,3}', norm(q))}
    keys = [norm(q) for q in a.terms if norm(q) not in ids]
    priorities = {'primary': 0, 'series': 1, 'history': 2}
    for s in sorted(samples, key=lambda x: priorities.get(x.get("role"), 2)):
        if a.verified and not s.get("verified"):
            continue
        if a.primary and s.get("role") != "primary":
            continue
        if not a.include_external and s.get("role") in ("external", "comparison"):
            continue
        if ids and norm(s["id"]) not in ids:
            continue
        if s["evidence"].startswith(("仅封面", "仅题图")) and not (a.cover or ids):
            continue
        if a.source and norm(s["source"]) != norm(a.source):
            continue
        if a.category and a.category != s["category"]:
            continue
        if a.style and norm(a.style) not in style_text(s):
            continue
        if a.motion and norm(a.motion) not in actions(s):
            continue
        seq = study(s)
        text = ' '.join(s.get(k, "") for k in
                        ("title", "category", "observation", "practice", "date", "evidence", "style", "approach", "motion"))
        text = norm(" ".join([text, style_text(s), actions(s), s.get("hybrid", {}).get("transfer", ""),
                              *seq.get("labels", []), seq.get("lesson", ""),
                              seq.get("timing", ""), *(rt['note'] for rt in seq.get('routes', []))]))
        if all(q in text for q in keys):
            yield s


def show(s):
    print(s['id'], s['category'], s['date'], s['title'], "〔" + s['evidence'] + "〕")
    if s.get("style"):
        origin = '原稿归类为' if s.get('hybrid') else ''
        print('  美编　' + s["style"] + ' · ' + origin + s["approach"])
    if s.get("layout_family"):
        print('  版式　' + s["layout_family"] + ' · references/standard-layout.md')
    if h := s.get("hybrid"):
        print('  非标参考　' + h['tier'] + ' · ' + h['topic'] + ' · references/hybrid-layout.md')
    if s.get("components"):
        print('  组件　' + ' · '.join(s["components"]))
    print('  观察　' + s['observation'])
    if s.get('motion'):
        print('  动作　' + s['motion'])
    seq = study(s)
    if seq:
        print('  画面　' + ' → '.join(seq['labels']))
        if seq.get("timing"):
            print('  时序　' + seq['timing'])
        print('  要点　' + seq['lesson'])
        for path in seq.get('routes', []):
            print('  续看　' + ' → '.join(path['labels']) + '。' + path['note'])
    elif isinstance(s.get('interaction'), str):
        print('  范围　' + s['interaction'])
    print('  案例笔记　' + s['practice'])
    if h := s.get("hybrid"):
        print('  细节观察　' + h['transfer'])
    short = s.get('short_url')
    print('  来源　' + (short or s['url']))
    if short and s.get('url') and s['url'] != short:
        print('  备用　' + s['url'])


def main():
    catalog = Path(__file__).resolve().parents[1] / 'references/samples.json'
    d = json.loads(catalog.read_text(encoding='utf-8-sig'))
    p = argparse.ArgumentParser(description="离线查询南大研会排版笔记，默认排除转载和仅有封面的记录。")
    p.add_argument("terms", nargs="*", help="关键词之间是且。多个条目编号是或。")
    p.add_argument("--cover", action="store_true", help="也允许仅有封面与标题的记录")
    p.add_argument("--category", help="整类筛选，例如 活动回顾")
    p.add_argument("--limit", type=int, help="最多显示几篇。默认 5 篇，同一标准模版的 6 篇可一次查全")
    p.add_argument("--source", help="W 主清单，X 补充创意，I 系列专访，T 节日，A 历史，C/S/E 跨平台对照")
    p.add_argument("--verified", action="store_true", help="只查已核对完整微信原文的案例，含历史参照")
    p.add_argument("--primary", action="store_true", help="只查本批 39 篇主样本")
    p.add_argument("--include-external", action="store_true", help="纳入已核查的转载与学院来源对照稿")
    p.add_argument("--style", help="风格或组件关键词，如 非标范例、非标纪实稿、非标参考、原模板为主、原混合制作、南大研会标准模版")
    p.add_argument("--motion", help="动作关键词，如 揭晓、横滑、逐句、换景")
    p.add_argument("--list", action="store_true", help="列出各来源与当前筛选计数")
    a = p.parse_args()
    found = list(find(d["samples"], a))
    if not a.terms and not a.category and a.style and norm(a.style).startswith(("非标", "混合制作")):
        tiers = {"重点": 0, "系列": 1, "同类": 2, "补充": 3, "历史": 4}
        found.sort(key=lambda s: tiers.get(s.get("hybrid", {}).get("tier"), 4))
    if a.list:
        print("资料总表（含对照）")
        for g in d["groups"]:
            print(g["id"], g["label"], g["count"], g["scope"])
        print("当前筛选", len(found), "篇")
        for name, count in Counter(s["approach"] for s in found if s.get("hybrid")).items():
            print("非标参考 · 原" + name, count)
        for attr in ("category", "style"):
            for name, count in Counter(s[attr] for s in found if s.get(attr)).items():
                print(name, count)
        return
    limit = a.limit
    if limit is None:
        limit = 6 if found and all(s.get("layout_family") for s in found) else 5
    selected = found[:max(1, limit)]
    if any(not s.get("layout_family") for s in selected):
        print("以下是往期案例。题材只用于检索。请从本篇独有的素材出发，"
              "尝试不同构图，自制图片和小组件，避免照套旧稿。")
    for s in selected:
        show(s)
    if not found:
        print("未找到相符样本。用 --list 看类别，用 --include-external 查看排除的对照稿。")


if __name__ == "__main__":
    main()
