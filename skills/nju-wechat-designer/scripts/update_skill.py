"""Refresh the installed skill from the public GitHub main branch. Standard library only."""
from __future__ import annotations

import argparse
import hashlib
from http.client import HTTPException
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

NAME = "nju-wechat-designer"
REPO = "LxuanxiaoL/" + NAME
ROOT = Path(__file__).resolve().parents[1]
PREFIX = "skills/" + NAME + "/"
BASELINE = "scripts/release.json"
LIMIT = 32 * 1024 * 1024
ATTEMPTS = 2
RETRY_SECONDS = 2
REQUIRED = {BASELINE, "SKILL.md", "agents/openai.yaml", "scripts/update_skill.py",
            "scripts/selfcheck.py", "scripts/install.py", "scripts/recover_update.py", "scripts/xiumi_check.py",
            "references/clients.md", "references/native.md", "references/style-selection.md",
            "references/doubaowork.md", "scripts/xiumi_paste_check.py",
            "references/workbuddy.md", "references/antigravity.md", "references/xiumi-transfer.md", "assets/xiumi-bridge.template",
            "scripts/manuscript.py", "scripts/credits.py", "scripts/workbuddy_upload.py", "scripts/xiumi_bridge.py",
            "scripts/xiumi_clipboard_win.py",
            "scripts/share_cover.py", "references/share-cover.md", "assets/nju-seal.jpg", "assets/share-cover.template",
            "scripts/body_layout.py", "scripts/typography.py", "scripts/page_review.py", "references/hybrid-layout.md"}


class UpdateError(Exception):
    pass


FAILURES = (OSError, ValueError, TypeError, UpdateError, zipfile.BadZipFile, HTTPException,
            RuntimeError, subprocess.SubprocessError, EOFError)


def reason(exc):
    # Do not echo URLs, raw server responses, credentials or subprocess arguments.
    if isinstance(exc, UpdateError):
        return str(exc)
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    return type(exc).__name__


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, limit, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": NAME, "Cache-Control": "no-cache"})
    with urllib.request.build_opener(NoRedirect).open(request, timeout=timeout) as response:
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise UpdateError("下载内容超出大小限制")
    return payload


def head():
    # Public Git reference advertisement. No API token, git installation or credential helper.
    data = fetch(f"https://github.com/{REPO}.git/info/refs?service=git-upload-pack", 1024 * 1024, 7)
    match = re.search(rb"[0-9a-fA-F]{4}([0-9a-f]{40}) refs/heads/main(?:\x00|\n)", data)
    if not match:
        raise UpdateError("无法确认 GitHub main 分支")
    return match[1].decode("ascii")


def safe_name(name):
    parts = name.split("/")
    if name != "SKILL.md" and (len(parts) < 2 or parts[0] not in {"agents", "scripts", "assets", "references"}):
        raise UpdateError("更新包含范围外的路径")
    if any(not re.fullmatch(r"[A-Za-z0-9_][-A-Za-z0-9_.]*", p) or p.endswith(".")
           or re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", p) for p in parts):
        raise UpdateError("更新文件名无效")
    return name


def read_package(data, revision):
    # Read only the pinned skill subtree. Never extract archive paths directly.
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or len(data) > LIMIT:
        raise UpdateError("更新包过大或提交号无效")
    prefix = f"{NAME}-{revision}/{PREFIX}"
    result, used = {}, set()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.comment != revision.encode("ascii"):
            raise UpdateError("下载包的提交号与 main 不一致")
        total = 0
        for item in archive.infolist():
            if not item.filename.startswith(prefix) or item.is_dir():
                continue
            name = safe_name(item.filename[len(prefix):])
            total += item.file_size
            if (total > LIMIT or len(result) >= 500 or name.casefold() in used
                    or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise UpdateError("下载包包含重复文件、特殊文件或超限内容")
            used.add(name.casefold())
            result[name] = archive.read(item)
    if not REQUIRED <= result.keys() or f"\nname: {NAME}\n".encode() not in result["SKILL.md"]:
        raise UpdateError("新版 Skill 内容不完整")
    if manifest(result[BASELINE]) != {name: digest(data) for name, data in result.items()}:
        raise UpdateError("下载包与发行清单不一致")
    return result


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(data):
    recorded = json.loads(data)
    if not isinstance(recorded, dict) or BASELINE in recorded:
        raise UpdateError("发行清单格式无效")
    for name, value in recorded.items():
        safe_name(name)
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            raise UpdateError("发行文件校验值无效")
    recorded[BASELINE] = digest(data)
    return recorded


def local_bytes(root, name):
    path = root
    for part in safe_name(name).split("/"):
        path /= part
        if path.is_symlink() or (path.exists() and
                getattr(path.lstat(), "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
            raise UpdateError("安装目录包含链接，请先核对 " + name)
    if path.exists() and (not path.is_file() or path.stat().st_size > LIMIT):
        raise UpdateError("本地文件异常 " + name)
    return path.read_bytes() if path.exists() else None


def plan(root, old, new):
    changes = {}
    conflicts = []
    for name in sorted(old.keys() | new.keys()):
        current = local_bytes(root, name)
        target = new.get(name)
        # Leave custom changes alone when the publisher has not touched that file.
        if current == target or (current is not None and target is not None and digest(target) == old.get(name)):
            continue
        if current is not None and digest(current) != old.get(name):
            conflicts.append(name)
        else:
            changes[name] = (current, target)
    if conflicts:
        raise UpdateError("以下文件存在本地修改或缺少版本记录，已保留本地版：" + "、".join(conflicts[:5]))
    return changes


def replace_file(file, content):
    if content is None:
        file.unlink()
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    f = tempfile.NamedTemporaryFile(dir=file.parent, delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(content)
        os.replace(tmp, file)
    finally:
        tmp.unlink(missing_ok=True)


def verify_package(package):
    with tempfile.TemporaryDirectory(prefix="nju-skill-check-") as folder:
        stage = Path(folder) / NAME
        for name, content in package.items():
            file = stage / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(content)
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", "scripts/selfcheck.py"],
                              cwd=stage, capture_output=True, timeout=45)
        if proc.returncode:
            raise UpdateError("下载包未通过离线自检")


def install(root, changes, state_path, record):
    applied = []
    try:
        for name, (before, after) in changes.items():
            if local_bytes(root, name) != before:
                raise UpdateError("安装期间文件发生变化 " + name)
            replace_file(root / name, after)
            applied.append(name)
        for name in applied:
            if local_bytes(root, name) != changes[name][1]:
                raise UpdateError("写入校验未通过 " + name)
        replace_file(state_path, json.dumps(record, sort_keys=True).encode())
    except BaseException:
        for name in reversed(applied):
            before, after = changes[name]
            if local_bytes(root, name) == after:
                replace_file(root / name, before)
        raise


def local_record(root, state_path):
    # The cache is only an optimisation. A malformed/stale record cannot certify a release.
    try:
        state = json.loads(state_path.read_bytes()) if state_path.is_file() else {}
    except ValueError:
        state = {}
    baseline = local_bytes(root, BASELINE)
    old = manifest(baseline) if baseline is not None else {}
    commit = state.get("commit") if isinstance(state, dict) and old == state.get("files") else None
    return commit, old


def matches(root, state_path, revision):
    commit, old = local_record(root, state_path)
    if commit != revision or not REQUIRED <= old.keys():
        return False
    for name, expected in old.items():
        current = local_bytes(root, name)
        if current is None or digest(current) != expected:
            return False
    return True


def apply_archive(root, state_path, revision, data, *, check=False):
    """Apply the same validation and rollback to the downloader and an agent-supplied archive."""
    package = read_package(data, revision)
    _, old = local_record(root, state_path)
    changes = plan(root, old, package)
    custom = [name for name, content in package.items()
              if name not in changes and local_bytes(root, name) != content]
    if custom:
        print("保留未与上游变动冲突的本地改动，文件与发行版有差异：" + "、".join(custom[:5]), file=sys.stderr)
    unchanged = "上游已同步，含本地改动" if custom else "已是最新版"
    if check:
        return ("有更新" if changes else unchanged), revision, list(changes)
    verify_package(package)
    record = {"commit": revision, "files": {n: digest(b) for n, b in package.items()}}
    install(root, changes, state_path, record)
    return ("已更新" if changes else unchanged), revision, list(changes)


def update(root, state_path, *, check=False):
    revision = head()
    if matches(root, state_path, revision):
        return "已是最新版", revision, []
    data = fetch(f"https://codeload.github.com/{REPO}/zip/{revision}", LIMIT, 18)
    return apply_archive(root, state_path, revision, data, check=check)


def user_roots():
    """Personal locations. A parent's environment does not select the active client."""
    home = Path.home().resolve()
    dirs = {
        "codex": os.environ.get("CODEX_HOME") or home / ".codex",
        "antigravity": home / ".gemini" / "config",
        "claude-code": os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude",
        "workbuddy": home / ".workbuddy",
        "shared": home / ".agents",
    }
    return {key: Path(value).expanduser().resolve() for key, value in dirs.items()}


def location(root):
    """Classify the physical directory, not a guessed host or the current working directory."""
    base = root.parents[1] if len(root.parents) >= 2 else root
    if root != base / "skills" / NAME or (root / ".git").exists():
        return None
    for kind, folder in user_roots().items():
        if base == folder:
            return kind
    if base == Path.home().resolve() / ".gemini" / "antigravity":
        return "antigravity-legacy"
    return {".agents": "project-shared", ".agent": "project-antigravity",
            ".claude": "project-claude-code", ".workbuddy": "project-workbuddy",
            ".codebuddy": "project-codebuddy"}.get(base.name)


def installation(*, check=False):
    kind = location(ROOT)
    if not check and kind is None:
        raise UpdateError("请在已安装的 Codex、Antigravity、Claude Code 或 WorkBuddy 技能目录运行。源码工作区不会被改写")
    if kind == "codex":
        # Keep the existing installations' version history.
        state = ROOT.parents[1] / "cache" / NAME / "installed.json"
    else:
        # Keep caches out of project folders. Different copies may be at different revisions.
        key = digest(os.fsencode(os.path.normcase(str(ROOT))))[:24]
        state = Path.home() / ".cache" / NAME / "installs" / key / "installed.json"
    return ROOT, state


def update_with_retry(*, check=False):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return update(*installation(check=check), check=check)
        except FAILURES as exc:
            if attempt == ATTEMPTS:
                raise
            print(f"第 {attempt}/{ATTEMPTS} 次未成功（{reason(exc)}），"
                  f"{RETRY_SECONDS} 秒后重新核对远端并重试。", file=sys.stderr, flush=True)
            time.sleep(RETRY_SECONDS)


def main():
    parser = argparse.ArgumentParser(description="使用前核对 GitHub，自动更新安装副本，失败后重试。")
    parser.add_argument("--check", action="store_true", help="只查询，不修改安装文件和缓存")
    args = parser.parse_args()
    try:
        status, revision, names = update_with_retry(check=args.check)
        print(f"{NAME} {status}（main {revision[:12]}，差异 {len(names)} 个文件）")
        if args.check:
            print("本次只检查，未应用更新。")
            return 2 if names else 0
        if names:
            print("请从安装目录重新读取 SKILL.md 和本次所需指南，同一任务无需循环更新。")
        print("本期用户明确要求和当期原稿优先于默认排版规则、模板与样例，后续更正优先。先读文案和排版批注。")
        print("排版检查只给建议，无须清零。为满足用户或本期文案的明确要求可直接破例，无需确认。其他情况默认遵守规则。AI 仅为美观考虑时，先尝试规则内的方案，确有必要破例须先询问用户，获明确同意后再实施。")
        print("新排、整篇重排或另起一版时，先读本期文案末尾和表格里的署名。用询问框同轮只问未定风格和缺失岗位，署名齐全就不问名单。纪实稿逐篇选模版。")
        print("收到答复后，秀米交付再检查浏览器、登录、本篇编辑器和保存入口。受阻先告知，禁止改交本地 HTML。")
        print("文内首图、横封和方封的主标题按稿件用途选字。仅会议记录、正式会议纪要及政治、法律等敏感题材的高度正式文稿用黑体或宋体。其余文稿的主标题字形必须生成，禁止直接套用系统自带字体。优先让生图模型直接生成字形。在标题清晰易读、符合稿件气质的前提下，尽量加入艺术效果，让字形与画面相互呼应。具体手法由排版者自行决定，不预设字体风格。同篇统一字形，成图逐字核对。")
        print("非标纪实稿首页优先用扁平插画或手绘，也可简洁拟物。自主构图，标题合入首图中部，避开图顶和图底。秀米稿上传后插在刊头之后，展示半屏到一屏，不另排标题。优先低饱和主色，让图底衔接正文两侧底色。封面和首段不用实拍。前言可去框承接封面，正文分章设框。见 references/hybrid-layout.md。")
        print("所有纪实稿的前言与正文每段首行缩进两字符（2em），居中段落为零。")
        print("研会标准模版每节用白底极简正文框，不铺淡紫底。小标题另做简约紫色题签，可自主设计。同级统一。")
        print("标准与非标正文居中占框内净宽 90%，两侧各留 5%。仅框内图限宽，与文字共用一次 90% 栏。框外图片和固定首尾保持原宽。")
        print("沿用排版的开头、正文、结尾分区，逐处保留文案加粗。开头和结尾部分可各含多段，粗体用所在段落的主题色，标准模版用研会紫。与底色接近时用同色系深色。中间正文只加粗，原字色不变。")
        print("正文到实拍图、实拍图到图注、图注到下段正文、图注到下张实拍图，额外留白依次至少为 10、5、5、10 px。可按版面加大，只补不足。")
        print("本期明确指定四宫格、并排对照等时照排，即使全是横图也可静态并排。其他图组未指定时，两张横图禁止静态左右并排，改为上下排或真实横滑。每处可点击的图片、卡片和文字链接必须配明确指向入口的插画箭头或直说可点击的文字。滑动提示不能代替点击提示。")
        print("所有客户端粘贴前先单击秀米画布正文输入区。Antigravity 每次由代理先主动粘贴，直接验收画布，只有失败且确认未插入时才请用户粘贴，不要求在本机页试粘。")
        if sys.platform == "win32":
            print("仅 Windows 豆包工作整稿正文用 --client doubaowork。已贴就跳过。核对专用格式，绑定当前窗口，桌面点击正文后仅发一次系统级 Ctrl+V。回读正文并释放控制，结果不明禁止重贴。")
        print("每篇收尾另做 900×383 横封、383×383 方封，左横右方无缝拼成 1283×383。标准模版按首图要求另创，其他两类延续首图风格。创意稿必加印章，纪实稿按供稿和来源判断。两版印章水平居中，共用一个 38–50 px 的尺寸。由 agent 在顶边和标题文字之间按各版构图自主选高度。秀米稿只把拼图导入秀米并选作本篇封面，保存后重开核对。分享图不插入正文，三张成图仍直接交给用户。详见 references/share-cover.md。")
        print("小标题可以用系统字体。每个小标题都要有独立题签，可用笔触、折角、镂空、插画围合或分隔线承托等手法，自由设计。小框或宽幅标题卡都可以。按构图自主选择左对齐或居中。同级尽量统一对齐、样式和复杂度，可换局部插画。纪实稿保留可编辑文字。不同层级可区分繁简。保存后按层级复查。")
        return 0
    except FAILURES as exc:
        print(f"第 {ATTEMPTS}/{ATTEMPTS} 次仍失败（{reason(exc)}）。"
              "请由 agent 按 references/update.md 独立比对 GitHub 并拉取，不能直接使用旧版。", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
