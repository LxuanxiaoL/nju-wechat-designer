"""WorkBuddy: simulated file picker only. Never type, submit or change focus on the desktop."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'nju-wechat-designer'
sys.path.insert(0, str(SKILL / 'scripts'))
import workbuddy_upload as uploader


class FakePicker:
    def __init__(self):
        self.top = 2**33 + 77
        self.name = 'workbuddy-app.exe'
        self.classes = {self.top:'#32770', 2:'ComboBoxEx32', 3:'Edit', 4:'Button', 5:'Edit'}
        self.values = {3:'', 4:'打开(&O)', 5:'search'}
        self.writes, self.clicks = [], []
        self.onwrite = lambda: None

    def front(self): return self.top
    def owner(self, h): return 1
    def exe(self, pid): return self.name
    def pid(self, h): return 41
    def kind(self, h): return self.classes.get(h)
    def title(self, h): return '打开'
    def children(self, h): return [n for n in self.classes if n != self.top]
    def usable(self, h): return True
    def ident(self, h): return {2:1148, 4:1}.get(h, 0)
    def child(self, box, child): return child in (3, 6)
    def read(self, h): return self.values[h]

    def write(self, h, value):
        self.writes.append(h)
        self.values[h] = value
        self.onwrite()

    def click(self, h):
        self.clicks.append(h)


class DialogTest(unittest.TestCase):
    def setUp(self):
        self.api = FakePicker()
        self.ids = (self.api.top, 41)
        self.value = '"a b.jpg" "中文.png"'

    def fill(self, submit=True):
        return uploader.fill(self.api, self.ids, self.value, submit=submit)

    def test_distinct_controls_no_duplicate_writes(self):
        self.fill(False)
        self.assertEqual(self.api.writes, [2, 3])
        self.assertEqual(self.api.clicks, [])
        self.assertEqual(self.api.values[5], 'search')
        self.fill()
        self.assertEqual(self.api.writes, [2, 3])
        self.assertEqual(self.api.clicks, [4])

    def test_combo_can_already_synchronize_correct_edit(self):
        self.api.onwrite = lambda: self.api.values.update({3:self.value})
        self.fill()
        self.assertEqual(self.api.writes, [2])

    def test_wrong_and_ambiguous_dialog(self):
        for change in ('other', 'ambiguous', 'selection', 'save', 'id', 'pid', 'owner', 'label'):
            self.setUp()
            if change == 'other': self.api.name = 'another-app.exe'
            if change == 'ambiguous': self.api.classes[6] = 'Edit'
            if change == 'selection': self.api.values[3] = 'original'
            if change == 'save': self.api.title = lambda h: '另存为'
            if change == 'id': self.api.ident = lambda h: 1
            if change == 'pid': self.ids = (self.api.top, 123)
            if change == 'owner': self.api.owner = lambda h: 0
            if change == 'label': self.api.values[4] = '取消'
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.fill()
            self.assertEqual(self.api.writes + self.api.clicks, [])

    def test_wrong_value_same_length_and_focus_loss(self):
        for lose in (False, True):
            self.setUp()
            def change():
                if lose:
                    self.api.top = 888
                else:
                    self.api.values[3] = 'x' * len(self.value)
            self.api.onwrite = change
            with self.assertRaises(ValueError):
                self.fill()
            self.assertFalse(self.api.clicks)

    def test_ambiguous_click_never_retried(self):
        def lost(h):
            self.api.clicks.append(h)
            raise ValueError('timeout')
        self.api.click = lost
        with self.assertRaises(ValueError):
            self.fill()
        self.assertEqual(self.api.clicks, [4])

    def test_file_list(self):
        with TemporaryDirectory() as d:
            base = Path(d)
            (base / 'sub').mkdir()
            pics = [base / '甲 1.png', base / '乙.png', base / 'sub' / 'different.png']
            for p in pics:
                p.write_bytes(b'\x89PNG\r\n\x1a\nsample')
            self.assertEqual(uploader.batch(pics[:2]), ' '.join(f'"{p.resolve()}"' for p in pics[:2]))
            for case in ([], [pics[0],pics[0]], pics, [base], [Path('1.png')]):
                with self.assertRaises(ValueError):
                    uploader.batch(case)
            pics[0].write_bytes(b'not an image')
            with self.assertRaises(ValueError):
                uploader.batch([pics[0]])

    def test_bindings_only(self):
        if sys.platform == 'win32':
            self.assertTrue(uploader.Windows()._send.argtypes)
        else:
            with self.assertRaises(ValueError):
                uploader.Windows()
