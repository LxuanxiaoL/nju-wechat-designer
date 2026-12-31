"""Compare an independently observed GitHub commit or apply its archive. No network I/O."""
import argparse
from pathlib import Path
import re
import sys

if __package__:
    from . import update_skill as updater
else:
    import update_skill as updater


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", help="agent 从目标仓库 main 独立取得的完整提交号")
    parser.add_argument("--archive", type=Path, help="从该提交独立拉取的 ZIP，省略时只比对")
    args = parser.parse_args(argv)
    try:
        if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
            raise updater.UpdateError("请核实 main 完整提交号")
        root, state_path = updater.installation()
        if args.archive is None:
            if updater.matches(root, state_path, args.revision):
                print(f"本机发行文件与独立查到的 main {args.revision[:12]} 一致。")
                return 0
            print("本机文件或版本记录与目标提交不一致。请独立拉取该提交后加 --archive 校验并应用。")
            return 2
        with args.archive.open("rb") as archive:
            data = archive.read(updater.LIMIT + 1)
        status, revision, names = updater.apply_archive(root, state_path, args.revision, data)
        print(f"{status}（main {revision[:12]}，差异 {len(names)} 个文件）。请重新读取安装目录中的 SKILL.md。")
        return 0
    except updater.FAILURES as exc:
        print(f"独立{'安装' if args.archive else '比对'}失败（{updater.reason(exc)}）。"
              "请按 references/update.md 检查恢复步骤。", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
