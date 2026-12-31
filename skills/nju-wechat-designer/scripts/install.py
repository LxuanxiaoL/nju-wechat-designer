"""Install the checked distribution locally. No network, login, package manager or browser."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile

if __package__:
    from . import update_skill as updater
else:
    import update_skill as updater

NAME = updater.NAME
CLIENTS = ("codex", "antigravity", "claude-code", "workbuddy")


def is_link(path):
    return path.is_symlink() or (path.exists() and
        bool(getattr(path.lstat(), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)))


def destination(client, project=None):
    """Prefer an existing discoverable copy and never use CWD as an implicit project."""
    if client not in CLIENTS:
        raise updater.UpdateError("请指定目标客户端")
    if project is not None:
        base = Path(project).expanduser().resolve(strict=True)
        if not base.is_dir():
            raise updater.UpdateError("请提供已有的项目根目录")
        project_dirs = {"codex": (".agents",), "antigravity": (".agents", ".agent"),
                        "claude-code": (".claude",), "workbuddy": (".workbuddy", ".codebuddy")}
        roots = [base / part for part in project_dirs[client]]
    else:
        known = updater.user_roots()
        if client == "codex" and not os.environ.get("CODEX_HOME"):
            roots = [known["shared"], known["codex"]]
        elif client == "antigravity":
            roots = [known["antigravity"], known["shared"]]
        else:
            roots = [known[client]]
    choices = [root / "skills" / NAME for root in roots]
    existing = [p for p in choices if p.exists() or p.is_symlink()]
    if len(existing) > 1:
        raise updater.UpdateError("发现多份同名技能，未写入。请确认本次加载的位置：" +
                                  "、".join(map(str, existing)))
    dest = existing[0] if existing else choices[0]
    if any(is_link(p) for p in (dest.parents[1], dest.parent, dest)):
        raise updater.UpdateError("安装路径包含链接或联接，未写入。请核实实际安装目录")
    if updater.location(dest) is None or dest.resolve() != dest:
        raise updater.UpdateError("目标不是可维护的技能目录，未写入")
    return dest


def distribution(source):
    data = updater.local_bytes(source, updater.BASELINE)
    if data is None:
        raise updater.UpdateError("缺少 scripts/release.json，请下载完整的技能目录")
    files = updater.manifest(data)
    if not updater.REQUIRED <= files.keys() or len(files) > 500:
        raise updater.UpdateError("发行清单不完整或超限")
    package = {}
    total = 0
    seen = set()
    for name, expected in files.items():
        body = updater.local_bytes(source, name)
        if body is None or updater.digest(body) != expected:
            raise updater.UpdateError("发行文件缺失或校验失败：" + name)
        total += len(body)
        if total > updater.LIMIT or name.casefold() in seen:
            raise updater.UpdateError("发行清单超限或包含重名文件")
        seen.add(name.casefold())
        package[name] = body
    return package


def install(dest, package):
    if dest.exists():
        if not dest.is_dir() or any(updater.local_bytes(dest, n) != data for n, data in package.items()):
            raise updater.UpdateError(f"已有同名目录且内容不同，未覆盖。请在 {dest} 核对本地改动并按更新流程处理")
        return "已安装，发行文件一致"
    dest.parent.mkdir(exist_ok=True, parents=True)
    # Stage next to the destination so the final rename stays on the same filesystem.
    with tempfile.TemporaryDirectory(prefix=".nju-stage-", dir=dest.parent) as tmp:
        staged = Path(tmp) / NAME
        for name, data in package.items():
            file = staged / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        if distribution(staged) != package:
            raise updater.UpdateError("写入校验失败，未安装")
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", "scripts/selfcheck.py"],
                              cwd=staged, capture_output=True, timeout=45)
        if proc.returncode:
            raise updater.UpdateError("离线自检失败，未安装。请在下载的技能目录运行 scripts/selfcheck.py 检查")
        if os.path.lexists(dest):
            raise updater.UpdateError("安装期间目标已出现，未覆盖")
        staged.rename(dest)
    return "已安装并通过离线自检"


def make_zip(target, package):
    """One skill folder per ZIP. Exclude the checkout, cache and all local extras."""
    target = target.expanduser().absolute()
    if target.suffix.lower() != ".zip" or os.path.lexists(target):
        raise updater.UpdateError("请为技能包指定尚不存在的 .zip 文件名，未覆盖已有文件")
    if not target.parent.is_dir():
        raise updater.UpdateError("请先选择已有的输出目录")
    with tempfile.TemporaryDirectory(prefix="nju-bundle-", dir=target.parent) as tmp:
        packed = Path(tmp) / (NAME + ".zip")
        with zipfile.ZipFile(packed, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as z:
            for name, content in sorted(package.items()):
                z.writestr(NAME + "/" + name, content)
        with zipfile.ZipFile(packed) as z:
            if z.testzip() or any(z.read(NAME + "/" + n) != b for n, b in package.items()):
                raise updater.UpdateError("技能包校验失败")
        if os.path.lexists(target):
            raise updater.UpdateError("打包期间目标已出现，未覆盖")
        packed.rename(target)
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description="从本地发行包安装南大研会图文技能，不联网，不覆盖已有改动。")
    parser.add_argument("client", choices=CLIENTS, help="要使用技能的客户端")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--project", type=Path, help="只安装到指定的现有项目根目录，默认安装到个人目录")
    scope.add_argument("--zip", type=Path, help="仅生成可上传的单技能 ZIP，不修改客户端")
    parser.add_argument("--dry-run", action="store_true", help="只校验源文件并显示目标，不写入")
    args = parser.parse_args(argv)
    try:
        package = distribution(updater.ROOT)
        if args.zip is not None:
            if args.dry_run:
                print(f"已校验 {len(package)} 个发行文件，未写入 {args.zip}")
            else:
                updater.verify_package(package)
                print(f"单技能包已校验并生成，未安装。{make_zip(args.zip, package)}")
            return 0
        dest = destination(args.client, args.project)
        print(f"{args.client} · {dest}")
        if args.dry_run:
            print(f"已校验 {len(package)} 个发行文件，未写入。")
            return 0
        print(install(dest, package))
        if args.client == "workbuddy":
            print(f"请在「已安装」确认已启用，在新任务中输入「请使用 {NAME} 技能」。")
        else:
            prefix = "$" if args.client == "codex" else "/"
            print(f"调用方式 {prefix}{NAME}")
        return 0
    except updater.FAILURES as exc:
        print(f"安装未完成。{updater.reason(exc)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
