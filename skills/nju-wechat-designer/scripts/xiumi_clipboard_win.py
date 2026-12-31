"""Optional Windows copy for validated Xiumi papers. No global key events or arbitrary MIME types."""
from __future__ import annotations

from contextlib import contextmanager
import struct
import sys
import time

if __package__:
    from .native import MIME
else:
    from native import MIME

FORMAT = "Chromium Web Custom MIME Data Format"
MAX_PAYLOAD = 8 * 1024 * 1024


def _string16(text):
    raw = text.encode("utf-16-le")
    return struct.pack("<i", len(raw) // 2) + raw + bytes(-len(raw) % 4)


def encode(payload):
    """One entry in Chromium's custom-data format. This is not a Python pickle."""
    if not isinstance(payload, str) or not payload or len(payload.encode("utf-8")) > MAX_PAYLOAD:
        raise ValueError("仅处理不超过 8 MiB 的本篇整稿")
    body = struct.pack("<I", 1) + _string16(MIME) + _string16(payload)
    raw = struct.pack("<I", len(body)) + body
    if decode(raw) != payload:
        raise ValueError("秀米专用格式编码自检失败")
    return raw


def decode(raw):
    """Check our own single-entry frame, with bounded reads and no deserialization of objects."""
    if not 16 <= len(raw) <= MAX_PAYLOAD * 2 + 256 or len(raw) % 4:
        raise ValueError("专用格式长度无效")
    size, count = struct.unpack_from("<II", raw)
    if size != len(raw) - 4 or count != 1:
        raise ValueError("专用格式头部无效")
    pos = 8
    fields = []
    for _ in range(2):
        if pos + 4 > len(raw):
            raise ValueError("缺少字段长度")
        units, = struct.unpack_from("<i", raw, pos)
        pos += 4
        end = pos + units * 2
        aligned = (end + 3) & ~3
        if units <= 0 or aligned > len(raw) or any(raw[end:aligned]):
            raise ValueError("字段长度或填充无效")
        fields.append(raw[pos:end].decode("utf-16-le"))
        pos = aligned
    if pos != len(raw) or fields[0] != MIME:
        raise ValueError("只允许一条秀米原生图文数据")
    if len(fields[1].encode("utf-8")) > MAX_PAYLOAD:
        raise ValueError("组件超过 8 MiB")
    return fields[1]


class _Win32:
    """Load the platform libraries only after explicit selection. Use a message-only owner."""
    def __init__(self):
        if sys.platform != "win32":
            raise OSError("仅 Windows 支持此方式")
        import ctypes as c
        from ctypes import wintypes as w
        self.c = c
        self.u = c.WinDLL("user32", use_last_error=True)
        self.k = c.WinDLL("kernel32", use_last_error=True)

        def bind(library, name, result, *args):
            func = getattr(library, name)
            func.argtypes = args
            func.restype = result

        bind(self.u, "CreateWindowExW", w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
             c.c_int, c.c_int, c.c_int, c.c_int, w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p)
        bind(self.u, "DestroyWindow", w.BOOL, w.HWND)
        bind(self.u, "RegisterClipboardFormatW", w.UINT, w.LPCWSTR)
        bind(self.u, "OpenClipboard", w.BOOL, w.HWND)
        bind(self.u, "CloseClipboard", w.BOOL)
        bind(self.u, "EmptyClipboard", w.BOOL)
        bind(self.u, "SetClipboardData", w.HANDLE, w.UINT, w.HANDLE)
        bind(self.u, "GetClipboardData", w.HANDLE, w.UINT)
        bind(self.u, "GetClipboardOwner", w.HWND)
        bind(self.u, "GetClipboardSequenceNumber", w.DWORD)
        bind(self.k, "GlobalAlloc", w.HGLOBAL, w.UINT, c.c_size_t)
        bind(self.k, "GlobalFree", w.HGLOBAL, w.HGLOBAL)
        bind(self.k, "GlobalSize", c.c_size_t, w.HGLOBAL)
        bind(self.k, "GlobalLock", c.c_void_p, w.HGLOBAL)
        bind(self.k, "GlobalUnlock", w.BOOL, w.HGLOBAL)

    def error(self, stage):
        return OSError(f"{stage}失败（Windows {self.c.get_last_error()}）")

    @contextmanager
    def owner(self):
        # HWND_MESSAGE = -3. Passing NULL to OpenClipboard can break SetClipboardData.
        hwnd = self.u.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, -3, None, None, None)
        if not hwnd:
            raise self.error("创建剪贴板窗口")
        try:
            yield hwnd
        finally:
            self.u.DestroyWindow(hwnd)

    @contextmanager
    def opened(self, hwnd):
        for attempt in range(20):
            if self.u.OpenClipboard(hwnd):
                break
            if attempt == 19:
                raise self.error("打开系统剪贴板")
            time.sleep(.05)
        try:
            yield
        finally:
            if not self.u.CloseClipboard():
                raise self.error("关闭系统剪贴板")

    @contextmanager
    def locked(self, handle):
        ptr = self.k.GlobalLock(handle)
        if not ptr:
            raise self.error("锁定内存")
        try:
            yield ptr
        finally:
            self.c.set_last_error(0)
            if not self.k.GlobalUnlock(handle) and self.c.get_last_error():
                raise self.error("释放内存锁")

    def copy(self, raw):
        fmt = self.u.RegisterClipboardFormatW(FORMAT)
        if not fmt:
            raise self.error("注册浏览器自定义格式")
        with self.owner() as hwnd:
            # Prepare everything before replacing the current clipboard. Never snapshot other data.
            handle = self.k.GlobalAlloc(0x0042, len(raw))  # GMEM_MOVEABLE | GMEM_ZEROINIT
            if not handle:
                raise self.error("分配内存")
            try:
                with self.locked(handle) as ptr:
                    self.c.memmove(ptr, raw, len(raw))
                before = self.u.GetClipboardSequenceNumber()
                with self.opened(hwnd):
                    if before != self.u.GetClipboardSequenceNumber():
                        raise OSError("等待时剪贴板有变化，已取消写入")
                    if not self.u.EmptyClipboard():
                        raise self.error("准备剪贴板")
                    if not self.u.SetClipboardData(fmt, handle):
                        raise self.error("写入专用格式")
                    handle = None  # The OS now owns this allocation.
                    written = self.u.GetClipboardSequenceNumber()
            finally:
                if handle:
                    self.k.GlobalFree(handle)
            # A clipboard manager can replace our entry after CloseClipboard. Read only our own bytes.
            time.sleep(.05)
            with self.opened(hwnd):
                if (self.u.GetClipboardOwner() != hwnd or
                        self.u.GetClipboardSequenceNumber() != written):
                    raise OSError("写入后剪贴板有变化，未读取其他内容")
                saved = self.u.GetClipboardData(fmt)
                if not saved or self.k.GlobalSize(saved) < len(raw):
                    raise OSError("未读到本次完整的专用格式")
                with self.locked(saved) as ptr:
                    if self.c.string_at(ptr, len(raw)) != raw:
                        raise OSError("本次剪贴板回读不一致")


def write_verified(raw):
    """The bridge encodes exactly the same checked paper embedded in the verification page."""
    decode(raw)
    _Win32().copy(raw)
