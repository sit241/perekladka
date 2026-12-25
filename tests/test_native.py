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
        self.c.focus = SimpleNamespace(layout="us", paused=False, pointer_reset=True, switch=Mock())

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

    def test_one_stream_for_all_text_purposes(self):
        for purpose in (IBus.InputPurpose.FREE_FORM, IBus.InputPurpose.ALPHA,
                        IBus.InputPurpose.NAME, IBus.InputPurpose.URL, IBus.InputPurpose.EMAIL):
            with self.subTest(purpose=purpose):
                c = Client(self.detector)
                c.focus = SimpleNamespace(layout="us", paused=False, pointer_reset=True, switch=Mock())
                c.do_set_content_type(purpose, 0)
                c.type("ghbdtn")
                self.assertEqual(c.field, "привет")
                c.focus.switch.assert_not_called()
                c.type(" ")
                self.assertEqual(c.field, "привет ")
                c.focus.switch.assert_called_once_with(RU)

    def test_separators_never_exempt_words(self):
        for purpose in (IBus.InputPurpose.URL, IBus.InputPurpose.FREE_FORM):
            for text, expected in (
                ("ghbdtn.com ", "привет.com "),
                ("ghbdtn-1 ", "привет-1 "),
                ("1ghbdtn ", "1привет "),
                ("_ghbdtn ", "_привет "),
                ("abc@ghbdtn ", "abc@привет "),
                ("rjvgm.nth ", "компьютер "),
                (".hbcn ", "юрист "),
                (",f,f ", "баба "),
            ):
                with self.subTest(purpose=purpose, text=text):
                    c = Client(self.detector)
                    c.focus = self.c.focus
                    c.do_set_content_type(purpose, 0)
                    c.type(text)
                    self.assertEqual(c.field, expected)

    def test_address_bar_selection_resets_buffer(self):
        c = self.c
        c.do_set_content_type(IBus.InputPurpose.URL, 0)
        c.type("ghb")
        c.do_process_key_event(ord("a"), 0, IBus.ModifierType.CONTROL_MASK)
        c.type("d")
        self.assertFalse(c.deletions)
        c.focus.switch.assert_not_called()

    def test_private_address_bar_and_change_of_field(self):
        c = self.c
        c.do_set_content_type(IBus.InputPurpose.URL, IBus.InputHints.PRIVATE)
        c.type("ghbdtn ")
        self.assertFalse(c.word.text)
        c.do_set_content_type(IBus.InputPurpose.URL, 0)
        c.type("ghb")
        c.do_set_content_type(IBus.InputPurpose.FREE_FORM, 0)
        self.assertFalse(c.word.text)
        c.type(" ghbdtn")
        self.assertEqual(c.field, "ghbdtn ghb привет")

    def test_address_bar_f8_does_not_add_space(self):
        c = self.c
        c.do_set_content_type(IBus.InputPurpose.URL, 0)
        c.type("abc")
        self.assertTrue(c.do_process_key_event(IBus.KEY_F8, 0, 0))
        self.assertEqual(c.field, "фис")
        c.type(" ")
        c.focus.switch.assert_called_once_with(RU)
