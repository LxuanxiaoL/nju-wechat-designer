"""Synthetic Chromium frames and in-memory Win32 calls. Never load native libraries."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, call, patch

SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'nju-wechat-designer'
sys.path.insert(0, str(SKILL / 'scripts'))
import xiumi_clipboard_win as clipboard


class ChromiumFrame(unittest.TestCase):
    def test_wire_layout(self):
        mime = 'application/xiumi-comps; category=paper.comp'.encode('utf-16-le')
        for value, units, padding in [('文😀', 3, b'\0\0'), ('😀', 2, b''), ('稿件', 2, b'')]:
            with self.subTest(value=value):
                body = struct.pack('<Ii', 1, 44) + mime + struct.pack('<i', units)
                body += value.encode('utf-16-le') + padding
                raw = struct.pack('<I', len(body)) + body
                self.assertEqual(clipboard.encode(value), raw)
                self.assertEqual(clipboard.decode(raw), value)

    def test_sample_size(self):
        value = '文' * 137703 + '😀'
        raw = clipboard.encode(value)
        self.assertEqual(len(raw), 275516)
        self.assertEqual(struct.unpack_from('<i', raw, 100), (137705,))
        self.assertEqual(clipboard.decode(raw), value)

    def test_utf8_limit(self):
        oversized = [clipboard.encode(value) for value in ('x' * 96, '中文', '😀a')]
        with patch.object(clipboard, 'MAX_PAYLOAD', 4):
            self.assertEqual(clipboard.decode(clipboard.encode('😀')), '😀')
            for frame in oversized:
                with self.subTest(frame=frame), self.assertRaises(ValueError):
                    clipboard.decode(frame)
            for invalid in (None, b'abc', '', '😀a', '中文'):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    clipboard.encode(invalid)

    def test_reject_malformed_before_windows_access(self):
        raw = clipboard.encode('文')
        bad = [b'', raw[:-1], raw + bytes(4)]
        # Header, entry count, MIME length/name, payload length, surrogate and padding.
        for offset, value in [(0, 0), (4, 2), (8, -1), (8, 48), (12, 0),
                              (100, 0), (100, -1), (100, 2**31 - 1),
                              (104, 0xd800), (104, 0x10041)]:
            frame = bytearray(raw)
            struct.pack_into('<i', frame, offset, value)
            bad.append(frame)
        bad.append(struct.pack('<I', len(raw)) + raw[4:] + bytes(4))
        with patch.object(clipboard, '_Win32') as windows:
            for index, frame in enumerate(bad):
                with self.subTest(index=index), self.assertRaises(ValueError):
                    clipboard.write_verified(frame)
            windows.assert_not_called()


def fake_windows(raw):
    def memmove(ptr, data, size):
        ptr[:size] = data[:size]

    win = object.__new__(clipboard._Win32)  # Skip __init__ even on Windows.
    win.u, win.k, win.c = Mock(), Mock(), Mock()
    win.u.RegisterClipboardFormatW.return_value = 0xc012
    win.u.CreateWindowExW.return_value = win.u.GetClipboardOwner.return_value = 11
    win.u.GetClipboardSequenceNumber.side_effect = [5, 5, 7, 7]
    win.k.GlobalAlloc.return_value = win.u.GetClipboardData.return_value = 22
    win.k.GlobalSize.return_value = len(raw)
    win.k.GlobalLock.return_value = bytearray(len(raw))
    win.k.GlobalUnlock.return_value = 0  # Last lock released, success if last error is zero.
    win.c.get_last_error.return_value = 0
    win.c.memmove.side_effect = memmove
    win.c.string_at.side_effect = lambda ptr, size: bytes(ptr[:size])
    return win


class WindowsCopy(unittest.TestCase):
    def setUp(self):
        self.raw = clipboard.encode('测试😀')
        clock = patch.object(clipboard, 'time')
        clock.start()
        self.addCleanup(clock.stop)

    def test_retry_and_verify(self):
        win = fake_windows(self.raw)
        win.u.OpenClipboard.side_effect = [False, True, True]
        win.copy(self.raw)
        win.u.RegisterClipboardFormatW.assert_called_once_with('Chromium Web Custom MIME Data Format')
        win.k.GlobalAlloc.assert_called_once_with(0x42, len(self.raw))
        self.assertEqual(win.k.GlobalLock.return_value, self.raw)
        self.assertEqual(win.u.OpenClipboard.call_args_list, [call(11)] * 3)
        win.u.EmptyClipboard.assert_called_once_with()
        win.u.SetClipboardData.assert_called_once_with(0xc012, 22)
        win.u.GetClipboardData.assert_called_once_with(0xc012)
        self.assertEqual(win.k.GlobalUnlock.call_args_list, [call(22)] * 2)
        self.assertEqual(win.u.CloseClipboard.call_count, 2)
        win.k.GlobalFree.assert_not_called()
        win.u.DestroyWindow.assert_called_once_with(11)

    def test_failures_before_transfer(self):
        for stage in ('RegisterClipboardFormatW', 'CreateWindowExW', 'GlobalAlloc',
                      'GlobalLock', 'GlobalUnlock', 'OpenClipboard', 'sequence',
                      'EmptyClipboard', 'SetClipboardData'):
            with self.subTest(stage=stage):
                win = fake_windows(self.raw)
                if stage == 'sequence':
                    win.u.GetClipboardSequenceNumber.side_effect = [5, 6]
                elif stage == 'GlobalUnlock':
                    win.c.get_last_error.return_value = 5
                else:
                    getattr(win.k if stage.startswith('Global') else win.u, stage).return_value = 0
                with self.assertRaises(OSError):
                    win.copy(self.raw)
                owner = stage not in ('RegisterClipboardFormatW', 'CreateWindowExW')
                self.assertEqual(win.u.DestroyWindow.call_args_list, [call(11)] if owner else [])
                allocated = owner and stage != 'GlobalAlloc'
                self.assertEqual(win.k.GlobalFree.call_args_list, [call(22)] if allocated else [])
                opened = stage in ('sequence', 'EmptyClipboard', 'SetClipboardData')
                self.assertEqual(win.u.CloseClipboard.call_count, int(opened))
                if stage not in ('EmptyClipboard', 'SetClipboardData'):
                    win.u.EmptyClipboard.assert_not_called()
                win.u.GetClipboardData.assert_not_called()

    def test_failures_after_transfer_never_free_system_memory(self):
        for stage in ('close', 'owner', 'sequence', 'missing', 'short', 'mismatch'):
            with self.subTest(stage=stage):
                win = fake_windows(self.raw)
                if stage == 'close':
                    win.u.CloseClipboard.return_value = False
                elif stage == 'owner':
                    win.u.GetClipboardOwner.return_value = 12
                elif stage == 'sequence':
                    win.u.GetClipboardSequenceNumber.side_effect = [5, 5, 7, 8]
                elif stage == 'missing':
                    win.u.GetClipboardData.return_value = 0
                elif stage == 'short':
                    win.k.GlobalSize.return_value = len(self.raw) - 1
                else:
                    win.c.string_at.side_effect = lambda ptr, size: bytes(size)
                with self.assertRaises(OSError):
                    win.copy(self.raw)
                win.u.SetClipboardData.assert_called_once_with(0xc012, 22)
                win.k.GlobalFree.assert_not_called()
                win.u.DestroyWindow.assert_called_once_with(11)
                self.assertEqual(win.u.CloseClipboard.call_count, 1 if stage == 'close' else 2)
                if stage in ('close', 'owner', 'sequence'):
                    win.u.GetClipboardData.assert_not_called()
                if stage != 'mismatch':
                    win.c.string_at.assert_not_called()
                self.assertEqual(win.k.GlobalUnlock.call_count, 2 if stage == 'mismatch' else 1)


if __name__ == '__main__':
    unittest.main()
