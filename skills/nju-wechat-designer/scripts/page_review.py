"""按手机实测检查图文间距、正文栏、框内配图、静态组图与链接提示。非标纪实稿另查文内首图及框外露底。"""
from __future__ import annotations

import argparse
import math

if __package__:
    from . import typography
else:
    import typography


def review(width, height, cover, frames):
    """All dimensions must be measured at the same scale. Return errors and notes."""
    if not all(math.isfinite(v) and v > 0 for v in (width, height)):
        raise ValueError("正文栏宽、阅读视窗高须为有限正数")
    if not math.isfinite(cover) or cover < 0:
        raise ValueError("标题封面高度须为有限非负数，缺失填 0")
    if not frames:
        raise ValueError("需实测正文框外底色和框内留白")
    errors = []
    notes = [f"文内标题封面 {cover:g} / {height:g}，占 {cover / height:.1%}"]
    if cover < height / 2:
        errors.append(f"标题封面不足半屏，至少应有 {height / 2:g}。重排带字首页图，勿用空白补高")
    elif cover > height:
        notes.append("封面超过一屏，复看题目是否在首屏可读、进入正文是否太慢")
    for n, frame in enumerate(frames, 1):
        if len(frame) != 4 or not all(math.isfinite(v) and v >= 0 for v in frame):
            raise ValueError("每组依次填写外左、外右、内左、内右，均为有限非负数")
        left, right, pad_l, pad_r = frame
        if sum(frame) >= width:
            raise ValueError("框外底色和框内留白已占满正文栏，请核实单位")
        notes.append(f"第 {n} 组框外左右 {left:g} / {right:g}，框内左右 {pad_l:g} / {pad_r:g}")
        if not left or not right:
            errors.append(f"第 {n} 组缺少双侧可见的主题铺底。外层铺底后让内页向里收，描边不计")
        elif min(left, right) < width * .025:
            notes.append(f"第 {n} 组有一侧露底不足栏宽的 2.5%，复看手机上能否分辨")
        if not pad_l or not pad_r:
            errors.append(f"第 {n} 组文字贴边。给内页左右留出文字间距")
        elif min(pad_l, pad_r) < width * .03:
            notes.append(f"第 {n} 组框内留白较窄，复看正文长行与图注")
    return errors, notes


def content(columns=(), images=()):
    """Widths are measured inside the same frame, excluding its strokes. Allow pixel rounding."""
    errors, notes = [], []
    for n, row in enumerate(columns, 1):
        if (len(row) != 3 or not all(math.isfinite(v) and v >= 0 for v in row)
                or row[1] + row[2] >= row[0]):
            raise ValueError("正文栏须提供同一框的净宽、左留白和右留白，左右留白不能占满整框")
        width, left, right = row
        size = width - left - right
        notes.append(f"正文框 {n} 的文字栏 {size:g} / {width:g}，占 {size / width:.1%}")
        if any(abs(v - width * .05) > 1 for v in (left, right)) or abs(size - width * .9) > 1:
            errors.append(f"正文框 {n} 应居中占 90%，目标栏宽 {width * .9:g}，两侧各留 {width * .05:g}")
    for n, row in enumerate(images, 1):
        if len(row) != 2 or not all(math.isfinite(v) and v > 0 for v in row):
            raise ValueError("框内配图须提供同一框的净宽和图片实际显示宽度，均为正数")
        width, size = row
        notes.append(f"框内配图 {n} 的显示宽度 {size:g} / {width:g}，占 {size / width:.1%}")
        if size > width * .9 + 1:
            errors.append(f"框内配图 {n} 超过 90%，请收到文字栏内，最大宽度 {width * .9:g}")
        elif size < width * .9 - 1:
            notes.append(f"框内配图 {n} 较窄。普通单图与正文对齐，小图可保留。检查是否又缩了一次")
    return errors, notes


def photo_gaps(pairs):
    """Check the actual extra gap in CSS pixels, independently of line and paragraph spacing."""
    errors, notes = [], []
    names = {"body": "正文", "photo": "实拍图", "caption": "图注"}
    for i, (previous, following, value) in enumerate(pairs, 1):
        minimum = typography.PHOTO_GAPS.get((previous, following))
        if minimum is None:
            raise ValueError("仅核对 body photo、photo caption、caption body、caption photo 这四种相邻关系")
        actual = float(value)
        if not math.isfinite(actual) or actual < 0:
            raise ValueError("实测间距须为有限的非负数，单位为 CSS px")
        label = f"第 {i} 处 {names[previous]} → {names[following]}"
        notes.append(f"{label} 实测 {actual:g} px，至少 {minimum} px")
        if actual < minimum:
            errors.append(f"{label} 还需增加 {minimum - actual:g} px")
    return errors, notes


def specified_group_ids(numbers, count):
    """One-based indices apply only to the current list of measured or detected groups."""
    result = set()
    for number in numbers:
        if type(number) is not int or not 1 <= number <= count or number in result:
            raise ValueError(f"指定组号须为本次实际图组序号，从 1 起且不可重复，本次共 {count} 组")
        result.add(number)
    return result


def interactions(pairs=(), links=None, cues=(), *, specified_groups=()):
    """Check measurements and per-entry observations, never infer an arrow from a URL."""
    errors, notes = [], []
    pairs = list(pairs)
    specified = specified_group_ids(specified_groups, len(pairs))
    for i, dims in enumerate(pairs, 1):
        if len(dims) != 4 or not all(math.isfinite(v) and v > 0 for v in dims):
            raise ValueError("静态并排图须按顺序填写两张图的实际宽高，均为有限正数")
        w1, h1, w2, h2 = dims
        notes.append(f"静态并排第 {i} 组，左图 {w1:g}×{h1:g}，右图 {w2:g}×{h2:g}")
        if i in specified:
            notes.append(f"第 {i} 组按本期明确指定的排法保留，核对图片顺序与图注")
        elif w1 > h1 and w2 > h2:
            errors.append(f"第 {i} 组未指定排法，两张横图禁止静态并排，请上下排或改为实际可滑动的横滑图组")
    if links is not None or cues:
        if type(links) is not int or links < 0:
            raise ValueError("请用 --links 填实际链接入口总数，同一地址重复出现按多处计")
        if len(cues) != links:
            errors.append(f"共有 {links} 处链接入口，只能按出现顺序逐处核对，当前记录 {len(cues)} 处")
        for i, cue in enumerate(cues, 1):
            if cue not in ("arrow", "text", "missing"):
                raise ValueError("点击提示请填 arrow、text 或 missing")
            if cue == "missing":
                errors.append(f"第 {i} 处链接缺点击提示，请加指向入口的插画箭头或明确的点击文字")
        notes.append(f"点击提示按实图记录，插画箭头 {cues.count('arrow')} 处，点击文字 {cues.count('text')} 处")
    return errors, notes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", nargs=2, type=float, metavar=("栏宽", "视窗高"))
    parser.add_argument("--cover", type=float, help="带字首页图的实占高度，排除刊头、导语和空白")
    parser.add_argument("--frame", type=float, nargs=4, action="append",
                        metavar=("外左", "外右", "内左", "内右"), help="每种正文框可重复传一组。无框前言不传，正文框无可见铺底填 0")
    parser.add_argument("--column", type=float, nargs=3, action="append", default=[],
                        metavar=("框净宽", "框内左留白", "框内右留白"), help="量续行文字栏，扣除边线，不含首行缩进")
    parser.add_argument("--image", type=float, nargs=2, action="append", default=[],
                        metavar=("框净宽", "图宽"), help="仅同框配图。拼图量整组，横滑量一页")
    parser.add_argument("--gap", nargs=3, action="append", default=[], metavar=("前项", "后项", "像素"),
                        help="正文 body、实拍图 photo、图注 caption。例 --gap photo caption 8，可重复")
    parser.add_argument("--static-pair", nargs=4, type=float, action="append", default=[],
                        metavar=("左宽", "左高", "右宽", "右高"), help="只填同一静态行并排图的实际宽高，可重复")
    parser.add_argument("--specified-group", action="append", type=int, default=[], metavar="N",
                        help="用户或当期原稿明确指定排法的第 N 组 --static-pair，按实测输入顺序从 1 起，可重复传不同组")
    parser.add_argument("--links", type=int, help="实际可点击的链接入口数，按出现次数计")
    parser.add_argument("--cue", nargs="+", action="extend", default=[], choices=("arrow", "text", "missing"),
                        help="按链接出现顺序目视核实，依次填插画箭头、明确点击文字或缺提示")
    args = parser.parse_args(argv)
    cover_check = args.screen is not None or args.cover is not None or args.frame is not None
    if cover_check and (not args.screen or args.cover is None or not args.frame):
        parser.error("非标开场和露底检查需同时提供 --screen、--cover 和 --frame")
    if not (cover_check or args.column or args.image or args.gap or args.static_pair or args.specified_group
            or args.links is not None or args.cue):
        parser.error("请提供 --gap、--column、--image、--static-pair 或 --links，非标开场可另加 --screen、--cover 和 --frame")
    try:
        errors, notes = content(args.column, args.image)
        gap_errors, gap_notes = photo_gaps(args.gap)
        errors.extend(gap_errors)
        notes.extend(gap_notes)
        media_errors, media_notes = interactions(args.static_pair, args.links, args.cue,
                                                 specified_groups=args.specified_group)
        errors.extend(media_errors)
        notes.extend(media_notes)
        if cover_check:
            extra, detail = review(*args.screen, args.cover, args.frame)
            errors.extend(extra)
            notes.extend(detail)
    except ValueError as exc:
        parser.error(str(exc))
    for line in notes:
        print(line)
    if errors:
        print(typography.REVIEW_RULE)
    for line in errors:
        print("建议复核", line)
    if args.column or args.image:
        print("仅框内宽度核对允许 1 像素取整误差。再对照续行左右边界和配图，框外图不计。")
    if not cover_check:
        return 0
    print(typography.TITLE_RULE)
    print("请对照本期题字源稿，核实各版主标题的来源。尺寸检查不会识别图片里的字体。")
    if not errors:
        print("所填尺寸达标。仍须逐字校对图内标题，确认未另排标题、封面和首段无实拍。看完整首图，确认标题在画面中部、清晰醒目，再核对低饱和配色及图底与前言、正文两侧的衔接。")
    print("另看首图后的开头部分、主体正文和双黄线前的结尾部分。开头和结尾都要有本篇小插画或组件，逐段检查加粗用色、背景变化与文字留白。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
