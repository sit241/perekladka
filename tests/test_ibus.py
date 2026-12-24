import unittest
from types import SimpleNamespace
from unittest.mock import patch
from engine import Perekladka, IBus
from layout import Composer, Detector


class Client:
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
    live = True

    def __init__(self, detector):
        self.word = Composer(detector)
        self.do_reset()
        self.field = ""
        self.selection = False
        self.deletions = 0

    def get_surrounding_text(self):
        pos = len(self.field)
        return IBus.Text.new_from_string(self.field), pos, pos - int(self.selection)

    def commit_text(self, text):
        self.field += text.get_text()

    def delete_surrounding_text(self, offset, size):
        assert offset == -size
        self.deletions += 1
        self.field = self.field[:offset]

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

    def empty_context_editor(self):
        c = self.c
        c.focus = SimpleNamespace(paused=False, pointer_reset=True)

        c.get_surrounding_text = lambda: (IBus.Text.new_from_string(""), 0, 0)

        def forward(key, code, state):
            self.assertEqual(key, IBus.KEY_BackSpace)
            if not state:
                c.field = c.field[:-1]
        c.forward_key_event = forward
        Perekladka.do_set_capabilities(
            c, IBus.Capabilite.SURROUNDING_TEXT | IBus.Capabilite.PREEDIT_TEXT
        )
        return c

    def test_visible_typing_without_context(self):
        c = self.empty_context_editor()
        for letter in "ghb":
            before = c.field
            c.type(letter)
            self.assertEqual(c.field, before + letter)
        c.type("dtn")
        self.assertEqual(c.field, "привет")
        c.type(" hello ")
        self.assertEqual(c.field, "привет hello ")

    def test_pause_without_context(self):
        c = self.empty_context_editor()
        c.type("ghb")
        c._last_letter -= 600_000
        c.type("d")
        self.assertEqual(c.field, "ghbd")

    def test_reset_without_context(self):
        c = self.empty_context_editor()
        c.type("ghb")
        c.do_reset()
        c.type("d")
        self.assertEqual(c.field, "ghbd")

    def test_click_before_next_key(self):
        c = self.empty_context_editor()
        c.type("ghb")
        c.field = "Keep this"
        with patch.object(Perekladka, "instances", [c]):
            Perekladka.reset_on_click()
        self.assertFalse(c.written)
        self.assertFalse(c.word.text)
        self.assertFalse(c._recent)
        c.type("d")
        self.assertEqual(c.field, "Keep thisd")

    def test_click_clears_undo_and_literal(self):
        c = self.c
        with patch.object(Perekladka, "instances", [c]):
            c.type("ghbdtn")
            Perekladka.reset_on_click()
            self.assertFalse(c.do_process_key_event(IBus.KEY_Escape, 0, 0))
            self.assertEqual(c.field, "привет")
            c.type("_")
            self.assertTrue(c.literal)
            Perekladka.reset_on_click()
            self.assertFalse(c.literal)
            c.type("ghbdtn ")
            self.assertEqual(c.field, "привет_привет ")

    def test_no_blind_deletion_without_click_support(self):
        c = self.empty_context_editor()
        c.focus.pointer_reset = False
        c.type("ghbd")
        self.assertEqual(c.field, "ghbd")

    def test_insertion(self):
        self.c.field = "🧡 Начало. "
        self.c.type("ghbdtn hello ")
        self.assertEqual(self.c.field, "🧡 Начало. привет hello ")

    def test_cursor(self):
        self.c.type("ghb")
        self.c.field = "Текст"
        self.c.type("d")
        self.assertEqual(self.c.field, "Текстd")
        self.assertFalse(self.c.deletions)

    def test_selection(self):
        self.c.type("ghb")
        self.c.selection = True
        self.c.type("d")
        self.assertFalse(self.c.deletions)

    def test_private(self):
        for purpose in (8, 9, 10, 5, 6):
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
