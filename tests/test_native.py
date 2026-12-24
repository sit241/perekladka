import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from engine import IBus
from test_ibus import Client
from layout import Detector, RU, EN


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        IBus.init()
        cls.detector = Detector()

    def setUp(self):
        self.c = Client(self.detector)
        self.c.focus = SimpleNamespace(layout="us", paused=False, switch=Mock())

    def test_auto_changes_system_at_boundary(self):
        self.c.type("ghbdtn")
        self.c.focus.switch.assert_not_called()
        self.c.type(" ")
        self.c.focus.switch.assert_called_once_with(RU)
        self.c.focus.layout = "ru"
        for ch in "руддщ ":
            self.c.do_process_key_event(IBus.unicode_to_keyval(ch), 0, 0)
        self.c.focus.switch.assert_called_with(EN)
        self.assertEqual(self.c.field, "привет hello ")

    def test_manual_focus_change(self):
        self.c.type("ghb")
        self.c.focus.layout = "ru"
        self.c.do_process_key_event(IBus.KEY_Cyrillic_em, 0, 0)
        self.assertEqual(self.c.field, "ghbм")
        self.assertEqual(self.c.deletions, 0)

    def test_excluded_window(self):
        self.c.focus.paused = True
        self.c.type("ghbdtn ")
        self.assertEqual(self.c.field, "ghbdtn ")
        self.c.focus.switch.assert_not_called()
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        self.c.focus.switch.assert_called_once_with(RU)
