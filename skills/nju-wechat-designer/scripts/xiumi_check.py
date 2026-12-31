"""Check the agent's minimal per-draft observations. Never connects to a browser or reads credentials."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

FIELDS = {"title", "tool", "host", "workspace", "editor", "save"}
STOP = "暂停秀米排版。先确认本篇风格与署名安排，已有答复不重复问。再核实秀米登录、画布与保存入口，按 references/native.md 记录。"


def validate(record, title=None):
    """Catch skipped, incomplete and mismatched checks, without claiming to authenticate a session."""
    if not isinstance(record, dict) or set(record) != FIELDS:
        raise ValueError("检查记录仅需 title、tool、host、workspace、editor、save 六项。" + STOP)
    if any(not isinstance(v, str) or not v.strip() for v in record.values()):
        raise ValueError("开工检查缺少实际观察。" + STOP)
    if title is not None and (not isinstance(title, str) or record["title"].strip() != title.strip()):
        raise ValueError("检查记录与本篇标题不符。" + STOP)
    if record["host"].strip().lower() not in {"xiumi.us", "www.xiumi.us"}:
        raise ValueError("须核对实际秀米编辑站点，预览页或本地页面不能作为登录依据。" + STOP)
    markers = " ".join(record[k] for k in ("tool", "workspace", "editor", "save"))
    if re.search(r"https?://|cookie|token|ticket|密码|验证码", markers, re.I):
        raise ValueError("只记控件名称，不记录登录材料、页面网址或整页内容。")
    blocked = (r"未登录|请登录|扫码登录|登录失效|登录后|无权|只读|游客|无浏览器|不可用|不可编辑|"
               r"未找到|禁用|无法|未核实|未确认|未连接|未启用|未发现|未检查|未验证|失败|未加载|"
               r"无保存|仅预览|read.only|sign in|not logged|disabled|unavailable|failed|not found")
    if re.search(blocked, markers, re.I):
        raise ValueError("观察到登录或操作受阻，先恢复后复查。" + STOP)
    if record["tool"].strip().lower() in {"true", "false", "ok", "yes", "no", "none", "unknown", "无", "有"}:
        raise ValueError("缺少实际调用的浏览器工具名称。" + STOP)
    work = record["workspace"]
    if not (re.search(r"我的图文|我的秀米|个人中心|退出登录|我的图库|my (articles|designs|papers)|log out", work, re.I)
            and re.search(r"新建|添加|创建|管理|编辑|上传|分组|退出登录|create|new|edit|upload|log out", work, re.I)):
        raise ValueError("须有进入账号工作区后可见的实际操作入口。" + STOP)
    if not re.search(r"画布|编辑|图库|图文模[板版]|排版|工具栏|正文|标题|canvas|editor|toolbar|gallery", record["editor"], re.I):
        raise ValueError("未记录本期编辑器控件。" + STOP)
    if not re.search(r"保存|储存|存稿|save", record["save"], re.I):
        raise ValueError("未记录保存入口或自动保存状态。" + STOP)


def require(path, title=None):
    if not path:
        raise ValueError("缺少本篇开工检查记录。" + STOP)
    source = Path(path)
    if not source.is_file() or source.stat().st_size > 4096:
        raise ValueError("请使用本篇的简短检查记录。" + STOP)
    record = json.loads(source.read_text(encoding="utf-8-sig"))
    validate(record, title)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("record", type=Path, help="本篇浏览器实查后摘录的简短 JSON")
    parser.add_argument("--title", required=True, help="本篇工作标题")
    args = parser.parse_args()
    try:
        require(args.record, args.title)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print("本篇开工记录检查通过。此命令只校验记录，不验证在线会话，也不表示稿件已保存。")


if __name__ == "__main__":
    main()
