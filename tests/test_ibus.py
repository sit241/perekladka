import unittest
from types import SimpleNamespace
from unittest.mock import patch
from engine import Perekladka, IBus
from layout import Composer, Detector


class Client:
    purpose = None
    can_log = True
    _paused = Perekladka._paused
    _manual_key = Perekladka._manual_key
    _sync_pause = Perekladka._sync_pause
    focus = None
    terminal = False
    bypass = False
    bypass_ru = False
    _options = Perekladka._options
    _record = Perekladka._record
    _toggle = Perekladka._toggle
    journal = None
    eligible = False
    method = "auto"
    _write = Perekladka._write
    do_set_content_type = Perekladka.do_set_content_type
    do_process_key_event = Perekladka.do_process_key_event
    do_reset = Perekladka.do_reset
    _render = Perekladka._render
    _commit = Perekladka._commit
    _indicator = Perekladka._indicator
    prop = None
    blocked = False

    def __init__(self, detector):
        self.word = Composer(detector)
        self.do_reset()
        self.field = ""
        self.focus = SimpleNamespace(paused=False, pointer_reset=True)
        self.deletions = 0

    def commit_text(self, text):
        self.field += text.get_text()

    def forward_key_event(self, keyval, code, state):
        assert keyval == IBus.KEY_BackSpace and code == 14
        if not state:
            self.deletions += 1
            self.field = self.field[:-1]

    def type(self, keys):
        for ch in keys:
            if not self.do_process_key_event(ord(ch), 0, 0):
                self.field += ch


class TestEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        IBus.init()
        cls.detector = Detector()

    def setUp(self):
        self.c = Client(self.detector)

    def test_visible_typing_without_context(self):
        c = self.c
        for letter in "ghb":
            before = c.field
            c.type(letter)
            self.assertEqual(c.field, before + letter)
        c.type("dtn")
        self.assertEqual(c.field, "привет")
        c.type(" hello ")
        self.assertEqual(c.field, "привет hello ")

    def test_pause_without_context(self):
        c = self.c
        c.type("ghb")
        c._last_letter -= 600_000
        c.type("d")
        self.assertEqual(c.field, "ghbd")

    def test_reset_without_context(self):
        c = self.c
        c.type("ghb")
        c.do_reset()
        c.type("d")
        self.assertEqual(c.field, "ghbd")

    def test_click_before_next_key(self):
        c = self.c
        c.type("ghb")
        c.field = "Keep this"
        with patch.object(Perekladka, "instances", [c]):
            Perekladka.reset_on_click()
        self.assertFalse(c.written)
        self.assertFalse(c.word.text)
        self.assertFalse(c._last_letter)
        c.type("d")
        self.assertEqual(c.field, "Keep thisd")

    def test_click_clears_undo(self):
        c = self.c
        with patch.object(Perekladka, "instances", [c]):
            c.type("ghbdtn")
            Perekladka.reset_on_click()
            self.assertFalse(c.do_process_key_event(IBus.KEY_Escape, 0, 0))
            self.assertEqual(c.field, "привет")
            c.type("_")
            c.type("ghbdtn ")
            self.assertEqual(c.field, "привет_привет ")

    def test_no_blind_deletion_without_click_support(self):
        c = self.c
        c.focus.pointer_reset = False
        c.type("ghbd")
        self.assertEqual(c.field, "ghbd")

    def test_insertion(self):
        self.c.field = "🧡 Начало. "
        self.c.type("ghbdtn hello ")
        self.assertEqual(self.c.field, "🧡 Начало. привет hello ")

    def test_cursor(self):
        self.c.type("ghb")
        self.c.do_process_key_event(IBus.KEY_Left, 0, 0)
        self.c.field = "Текст"
        self.c.type("d")
        self.assertEqual(self.c.field, "Текстd")
        self.assertFalse(self.c.deletions)

    def test_selection(self):
        self.c.type("ghb")
        self.c.do_process_key_event(IBus.KEY_Right, 0, IBus.ModifierType.SHIFT_MASK)
        self.c.type("d")
        self.assertFalse(self.c.deletions)

    def test_private(self):
        for purpose in (8, 9, 10):
            self.c.do_set_content_type(purpose, 0)
            self.assertFalse(self.c.do_process_key_event(ord("g"), 0, 0))
        self.c.do_set_content_type(0, IBus.InputHints.PRIVATE)
        self.assertFalse(self.c.do_process_key_event(ord("g"), 0, 0))
        self.assertFalse(self.c.word.text)

    def test_shortcut(self):
        self.assertFalse(self.c.do_process_key_event(ord("c"), 0, IBus.ModifierType.CONTROL_MASK))
        self.assertFalse(self.c.word.text)

    def test_f8(self):
        self.c.type("abc")
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        self.assertEqual(self.c.field, "фис")
        self.c.do_process_key_event(IBus.KEY_Escape, 0, 0)
        self.assertEqual(self.c.field, "abc")

    def test_keyboard_boundaries_discard_prefix(self):
        for key, state in (
            (IBus.KEY_BackSpace, 0), (IBus.KEY_Home, 0), (IBus.KEY_Delete, 0),
            (ord("a"), IBus.ModifierType.CONTROL_MASK),
            (ord("v"), IBus.ModifierType.CONTROL_MASK),
        ):
            with self.subTest(key=key):
                c = Client(self.detector)
                c.type("ghb")
                self.assertFalse(c.do_process_key_event(key, 0, state))
                self.assertFalse(c.written)
                c.type("d")
                self.assertEqual(c.deletions, 0)

    def test_replacement_does_not_read_text_or_require_preedit(self):
        self.c.type("ghb")
        self.assertEqual(self.c.field, "ghb")
        self.c.type("d")
        self.assertEqual(self.c.field, "прив")
        self.assertEqual(self.c.deletions, 3)
        self.c.type("tn ")
        self.assertEqual(self.c.field, "привет ")
        self.assertEqual(self.c.deletions, 3)

    def test_interrupted_prefix_stays_ineligible(self):
        c = self.c
        c.type("gh")
        c._last_letter -= 600_000
        c.type("bd")
        self.assertEqual(c.field, "ghbd")
        self.assertEqual(c.deletions, 0)
