"""WorkBuddy for Windows only. Bind to a confirmed, foreground Open dialog. No global keys."""
from __future__ import annotations

import argparse
import ctypes as c
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import time

if __package__:
    from . import manuscript, xiumi_check
else:
    import manuscript, xiumi_check


@dataclass(frozen=True)
class Dialog:
    window: int
    pid: int
    owner: int
    combo: int
    edit: int
    button: int


def batch(files):
    if not files or len(files) > 50:
        raise ValueError('一次明确指定 1 至 50 张本期图片')
    resolved = []
    for p in map(Path, files):
        if (not p.is_absolute() or str(p).startswith(('\\\\', '//')) or p.is_symlink()
                or re.search(r'["\x00-\x1f:]', str(p)[len(p.drive):])):
            raise ValueError('只接受本机图片的绝对路径')
        target = p.resolve(strict=True)
        if not target.is_file() or str(target).startswith(('\\\\', '//')):
            raise ValueError('只能选择本机图片文件，不能选目录或远程路径')
        if target in resolved or (resolved and resolved[0].parent != target.parent):
            raise ValueError('同批须同目录且不重复')
        resolved.append(target)
    value = ' '.join('"' + str(p) + '"' for p in resolved)
    if len(value.encode('utf-16-le')) > 30000:
        raise ValueError('路径合计过长，请分批')
    manuscript.manifest(resolved, allow_cover=True)
    return value


def open_label(value):
    return re.sub(r'\s|\(&?[Oo]\)|&', '', value).lower() in ('打开', 'open')


def discover(api):
    hwnd = api.front()
    if not hwnd or api.kind(hwnd) != '#32770' or not open_label(api.title(hwnd)):
        raise ValueError('前台没有可确认的系统“打开”窗口，保留现场检查上传状态')
    pid, owner = api.pid(hwnd), api.owner(hwnd)
    allowed = {'workbuddy.exe', 'workbuddy-app.exe'}
    if not owner or api.exe(api.pid(owner)) not in allowed or api.exe(pid) not in allowed:
        raise ValueError('未确认这是 WorkBuddy 及其所属窗口，未填写或点击')
    kids = [w for w in api.children(hwnd) if api.usable(w) and api.pid(w) == pid]
    combos = [w for w in kids if api.kind(w) == 'ComboBoxEx32']
    pairs = [(box, e) for box in combos for e in kids
             if api.kind(e) == 'Edit' and api.child(box, e)
             and (api.ident(box) == 0x47C or api.ident(e) in (0x47C, 0x480))]
    buttons = [w for w in kids if api.kind(w) == 'Button' and api.ident(w) == 1
               and open_label(api.read(w))]
    if len(pairs) != 1 or len(buttons) != 1:
        raise ValueError('文件名组件或打开按钮无法唯一定位，未写入。请使用原生文件选择器')
    return Dialog(hwnd, pid, owner, *pairs[0], buttons[0])


def fill(api, expected, value, *, submit=False):
    dialog = discover(api)
    if (dialog.window, dialog.pid) != expected:
        raise ValueError('窗口或进程已变，停止操作')

    def guard():
        if discover(api) != dialog:
            raise ValueError('焦点、窗口或控件已变化，停止操作')

    current = api.read(dialog.edit)
    if current and current != value:
        raise ValueError('文件名框已有其他选择，保留原内容')
    if not current:
        guard()
        api.write(dialog.combo, value)
        guard()
        if api.read(dialog.edit) != value:
            guard()
            api.write(dialog.edit, value)
    guard()
    if api.read(dialog.edit) != value:
        raise ValueError('完整回读与文件清单不同，未提交')
    if submit:
        guard()
        if api.read(dialog.edit) != value or api.front() != dialog.window:
            raise ValueError('提交前文件名或窗口已变化，未点击')
        api.click(dialog.button)  # Once only. A timeout is not proof of failure.
    return dialog


class Windows:
    """Declare all HWND, LPARAM and DWORD_PTR widths explicitly on 64-bit Python."""
    def __init__(self):
        if sys.platform != 'win32':
            raise ValueError('此助手仅用于 WorkBuddy Windows 桌面端')
        from ctypes import wintypes as w
        user, kernel = c.WinDLL('user32', use_last_error=True), c.WinDLL('kernel32', use_last_error=True)
        H, I, D, B, L, S = w.HWND, c.c_int, w.DWORD, w.BOOL, w.LPARAM, w.LPWSTR
        self.callback = c.WINFUNCTYPE(B, H, L)

        def bind(lib, name, result, *arguments):
            fn = getattr(lib, name)
            fn.restype, fn.argtypes = result, arguments
            return fn

        self.front = bind(user, 'GetForegroundWindow', H)
        self._get = bind(user, 'GetWindow', H, H, w.UINT)
        self._cls = bind(user, 'GetClassNameW', I, H, S, I)
        self._title = bind(user, 'GetWindowTextW', I, H, S, I)
        self._pid = bind(user, 'GetWindowThreadProcessId', D, H, c.POINTER(D))
        self._enum = bind(user, 'EnumChildWindows', B, H, self.callback, L)
        self._visible = bind(user, 'IsWindowVisible', B, H)
        self._enabled = bind(user, 'IsWindowEnabled', B, H)
        self.alive = bind(user, 'IsWindow', B, H)
        self.ident = bind(user, 'GetDlgCtrlID', I, H)
        self.child = bind(user, 'IsChild', B, H, H)
        self._send = bind(user, 'SendMessageTimeoutW', L, H, w.UINT, w.WPARAM, L,
                          w.UINT, w.UINT, c.POINTER(c.c_size_t))
        self._proc = bind(kernel, 'OpenProcess', w.HANDLE, D, B, D)
        self._query = bind(kernel, 'QueryFullProcessImageNameW', B, w.HANDLE, D, S, c.POINTER(D))
        self._close = bind(kernel, 'CloseHandle', B, w.HANDLE)

    def pid(self, hwnd):
        result = c.c_ulong()
        if not self._pid(hwnd, c.byref(result)) or not result.value:
            raise ValueError('无法确认窗口进程')
        return result.value

    def owner(self, hwnd):
        return self._get(hwnd, 4)  # GW_OWNER

    def exe(self, pid):
        handle = self._proc(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            raise ValueError('无法核对窗口归属')
        try:
            buf, size = c.create_unicode_buffer(32768), c.c_ulong(32768)
            if not self._query(handle, 0, buf, c.byref(size)):
                raise ValueError('无法核对应用名称')
            return Path(buf.value).name.lower()
        finally:
            self._close(handle)

    def kind(self, hwnd):
        buf = c.create_unicode_buffer(128)
        self._cls(hwnd, buf, len(buf))
        return buf.value

    def title(self, hwnd):
        buf = c.create_unicode_buffer(256)
        self._title(hwnd, buf, len(buf))
        return buf.value

    def usable(self, hwnd):
        return self._visible(hwnd) and self._enabled(hwnd)

    def children(self, hwnd):
        found = []
        self._enum(hwnd, self.callback(lambda h, _: found.append(h) is None), 0)
        return found

    def message(self, hwnd, code, count=0, buf=None):
        result = c.c_size_t()
        # SMTO_ABORTIFHUNG | SMTO_ERRORONEXIT. Do not retry writes or clicks.
        if not self._send(hwnd, code, count, c.addressof(buf) if buf is not None else 0,
                          0x22, 1800, c.byref(result)):
            raise ValueError('窗口响应超时或操作结果未知，先查原窗口与图库，不要重试提交')
        return result.value

    def read(self, hwnd):
        buf = c.create_unicode_buffer(32768)
        if self.message(hwnd, 0x000D, len(buf), buf) >= len(buf) - 1:
            raise ValueError('无法完整回读文件名')
        return buf.value

    def write(self, hwnd, text):
        self.message(hwnd, 0x000C, 0, c.create_unicode_buffer(text))

    def click(self, hwnd):
        self.message(hwnd, 0x00F5)


def main(argv=None):
    parser = argparse.ArgumentParser(description='只操作已确认的 WorkBuddy 前台系统打开窗口')
    act = parser.add_mutually_exclusive_group(required=True)
    act.add_argument('--inspect', action='store_true', help='只查前台对话框，不读文件名')
    act.add_argument('--fill', nargs=2, type=int, metavar=('HWND', 'PID'), help='本次检查返回的窗口和进程')
    parser.add_argument('--title')
    parser.add_argument('--preflight', type=Path)
    parser.add_argument('--images', nargs='+', type=Path, help='正文图片一批，或单独指定 1283×383 分享封面拼图')
    parser.add_argument('--submit', action='store_true', help='确认路径完全一致后点击一次打开')
    args = parser.parse_args(argv)
    try:
        api = Windows()
        if args.inspect:
            if args.images or args.submit or args.preflight or args.title:
                parser.error('--inspect 只读，请单独运行')
            d = discover(api)
            print('WorkBuddy 前台打开窗口', d.window, d.pid, '。请另核对当前秀米稿件与上传动作。')
            return
        if not args.title or not args.images:
            parser.error('填写前提供 --title、--preflight 和 --images')
        xiumi_check.require(args.preflight, args.title)
        d = fill(api, tuple(args.fill), batch(args.images), submit=args.submit)
        if not args.submit:
            print('文件名完整回读一致，尚未点击打开。')
            return
        for _ in range(20):
            if not api.alive(d.window):
                break
            time.sleep(0.1)
        print('窗口仍在，请检查提示。' if api.alive(d.window) else '窗口已关闭。',
              '仅发起一次选择，须在本篇图库核对上传结果，勿重复提交。上传拼图后还要在封面栏选用并保存重开核对。')
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
