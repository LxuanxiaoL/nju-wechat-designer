"""用非标纪实稿手机预览的实测值核对标题封面、框外铺底和框内留白。不联网。"""
from __future__ import annotations

import argparse
import math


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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", nargs=2, type=float, required=True, metavar=("栏宽", "视窗高"))
    parser.add_argument("--cover", type=float, required=True, help="带字首页图的实占高度，排除刊头、导语和空白")
    parser.add_argument("--frame", type=float, nargs=4, action="append", required=True,
                        metavar=("外左", "外右", "内左", "内右"), help="每种正文框可重复传一组。无框前言不传，正文框无可见铺底填 0")
    args = parser.parse_args(argv)
    try:
        errors, notes = review(*args.screen, args.cover, args.frame)
    except ValueError as exc:
        parser.error(str(exc))
    for line in notes:
        print(line)
    for line in errors:
        print("需调整", line)
    if not errors:
        print("所填尺寸达标。仍须逐字校对图内标题，确认未另排标题、封面和首段无实拍。看完整首图，确认标题在画面中部、清晰醒目，再核对低饱和配色及图底与前言、正文两侧的衔接。")
    print("另看首图之后的开头段、正文中段和双黄线之前的结尾段。首末段都要有本篇小插画或组件，检查背景变化与文字留白。")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
