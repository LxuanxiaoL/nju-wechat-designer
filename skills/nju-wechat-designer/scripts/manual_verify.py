"""Opt-in temporary session for human verification of public WeChat article URLs."""
from __future__ import annotations
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from contextlib import suppress

if __package__:
    from . import article_source as source
    from .browser_check import cache_path
else:
    import article_source as source
    from browser_check import cache_path


class ManualPaused(ValueError):
    """Do not open another window after a cancelled or incomplete verification."""


class ManualSession:
    """Keep transient state in the new browser context. Never read user profiles."""
    def __init__(self, enabled=False, *, seconds=900, channel="chrome"):
        self.enabled, self.seconds, self.channel = enabled, seconds, channel
        self.process = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        if self.process is not None:
            proc = self.process
            try:
                if proc.poll() is None:
                    try:
                        proc.stdin.write(b'{"stop":true}\n')
                        proc.stdin.flush()
                    except OSError:
                        pass
                proc.wait(timeout=12)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait()
            finally:
                with suppress(OSError):
                    proc.stdin.close()
                proc.stdout.close()
                self.process = None

    def start(self):
        home = cache_path()
        node = shutil.which("node")
        module = home / "node_modules/playwright"
        if not node or not (module / "package.json").is_file():
            raise ManualPaused("人工验证需要 Node.js 和本技能的 Playwright 环境，见 references/reader-guide.md。")
        args = [node, str(Path(__file__).with_suffix(".cjs")), str(module), self.channel]
        env = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(home / "browsers"))
        for k in ("NODE_OPTIONS", "PWDEBUG", "DEBUG", "NODE_DEBUG", "NODE_PATH"):
            env.pop(k, None)
        self.process = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, env=env)

    def fetch(self, url):
        if self.process is None:
            try:
                return source.fetch(url)
            except source.VerificationRequired:
                if not self.enabled:
                    raise
        if not self.enabled or not source.public_key(url):
            raise ManualPaused("人工验证仅支持公开分享短链接或不含票据的标准文章长链接。")
        if self.process is None:
            self.start()
        proc = self.process
        proc.stdin.write((json.dumps({"url": url, "seconds": self.seconds})+"\n").encode())
        proc.stdin.flush()
        while True:
            header = proc.stdout.readline(1024)
            if not header:
                raise ManualPaused("验证窗口已关闭或未能启动。可检查浏览器环境后续读。")
            msg = json.loads(header)
            if msg.get("event") == "verify":
                print("等待你在独立浏览器窗口完成微信验证。无需发送验证码或登录信息。", file=sys.stderr, flush=True)
                continue
            n = msg.get("bytes", 0)
            if msg.get("event") != "html" or not 0 < n <= 32*1024*1024:
                why = msg.get("reason", "unavailable")
                raise ManualPaused(f"人工验证未完成或未收到原文章（{why}）。已暂停，可从原目录续读。")
            data = proc.stdout.read(n)
            if len(data) != n:
                raise ManualPaused("未收到完整文章，已暂停。")
            return data, msg.get("charset")
