"""根据同稿、同一正文范围的实测结果防止重复粘贴。只给出核对建议，不操作桌面或剪贴板。"""
from __future__ import annotations

import argparse


OBSERVED = ("unknown", "complete", "partial", "unchanged", "misplaced")
GUIDANCE = {
    "complete": "本篇正文已经插入，勿重贴。检查各项并保存，重开同一稿复核。",
    "increased": "组件已增加，禁止再粘贴。核对首尾、中段、图片、链接、横滑和署名，确认完整且仅有一份。",
    "partial": "只出现部分内容，禁止重贴整稿。等渲染稳定后逐项核对缺失位置。",
    "hold": "结果不明或观察矛盾，禁止补粘和撤销。等待渲染，重新核对同一稿件、计数范围及原有内容。",
    "diagnose": "已确认正文未变。先排查插入点和本篇专用剪贴板，禁止自动补粘。仅桌面控制不可用、"
                "再核实仍未插入且本篇剪贴板有效时，才可请用户手动粘贴一次。",
    "misplaced": "禁止重贴。仅确认最后一次可撤销操作正是本次误插且没有后续编辑时，"
                 "才撤销这一笔并复核原内容。无法确认时保持原状。",
}


def assess(before=None, after=None, observed="unknown"):
    """An unchanged count alone is inconclusive. No outcome schedules a second paste."""
    if observed not in OBSERVED:
        raise ValueError("请选择实际观察到的正文状态")
    for count in (before, after):
        if count is not None and (type(count) is not int or count < 0):
            raise ValueError("正文组件数须为非负整数，无法计数时省略，不能猜成 0")
    comparable = before is not None and after is not None
    if comparable and after < before:
        return "hold"
    if observed == "misplaced":
        return "misplaced"
    if observed == "partial":
        return "partial"
    if observed == "complete":
        # A blank placeholder may have been replaced without increasing the count.
        return "complete" if after != 0 else "hold"
    if comparable and after > before:
        return "increased"
    if comparable and after == before and observed == "unchanged":
        return "diagnose"
    return "hold"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=int, help="操作前正文组件数，无法核实时省略")
    parser.add_argument("--after", type=int, help="等待渲染后同一范围的正文组件数，无法核实时省略")
    parser.add_argument("--observed", choices=OBSERVED, default="unknown",
                        help="依次为不明、全文已核实、部分出现、稳定且与原正文完全相同、已确认误插")
    args = parser.parse_args(argv)
    try:
        state = assess(args.before, args.after, args.observed)
    except ValueError as exc:
        parser.error(str(exc))
    print(state, GUIDANCE[state])
    # The script has finished normally even when further inspection is required.
    # No exit value indicates permission to paste or undo.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
