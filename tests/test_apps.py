import tempfile
import unittest
from types import SimpleNamespace
from appfocus import aliases
from engine import IBus
from layout import Detector
from journal import Journal
from test_ibus import Client


class TestPrograms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        IBus.init()
        cls.detector = Detector()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.c = Client(self.detector)
        self.c.journal = Journal(tmp.name)
        self.addCleanup(self.c.journal.db.close)
        self.c.focus = SimpleNamespace(paused=True, pointer_reset=True)

    def test_search_not_recorded(self):
        self.c.focus.paused = False
        self.c.do_set_content_type(IBus.InputPurpose.URL, 0)
        self.c.type("ghbdtn ")
        self.assertEqual(self.c.field, "привет ")
        self.assertEqual(self.c.journal.rows(), [])

    def test_skip(self):
        self.c.type("ghbdtn hello ")
        self.assertEqual(self.c.field, "ghbdtn hello ")
        self.assertFalse(self.c.word.text)
        self.assertEqual(self.c.deletions, 0)
        self.assertFalse(self.c.journal.rows())

    def test_resume(self):
        self.c.type("ghbdtn ")
        self.c.focus.paused = False
        self.c.type("ghbdtn hello ")
        self.assertEqual(self.c.field, "ghbdtn привет hello ")
        self.assertEqual(len(self.c.journal.rows()), 2)

    def test_no_learning(self):
        for _ in range(5):
            self.c.type("ghbdtn")
            self.assertFalse(self.c.do_process_key_event(IBus.KEY_Escape, 0, 0))
            self.c.type(" ")
        self.assertEqual(self.c.journal.exceptions(), [])
        self.assertFalse(list(self.c.journal.db.execute("SELECT * FROM undo_counts")))

    def test_f8(self):
        self.assertTrue(self.c.do_process_key_event(IBus.KEY_F8, 0, 0))
        self.c.type("ghbdtn ")
        self.assertTrue(self.c.do_process_key_event(IBus.KEY_F8, 0, 0))
        self.c.type("hello ")
        self.assertEqual(self.c.field, "привет hello ")
        self.assertFalse(self.c.journal.rows())

    def test_terminal(self):
        self.c.do_set_content_type(IBus.InputPurpose.TERMINAL, 0)
        self.c.type("ghbdtn ")
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        self.c.type("ghbdtn ")
        self.assertEqual(self.c.field, "ghbdtn привет ")
        self.assertFalse(self.c.journal.rows())

    def test_password_always_passes(self):
        self.c.do_set_content_type(IBus.InputPurpose.PASSWORD, 0)
        self.assertFalse(self.c.do_process_key_event(IBus.KEY_F8, 0, 0))
        self.c.type("ghbdtn")
        self.assertEqual(self.c.field, "ghbdtn")
        self.assertFalse(self.c.journal.rows())

    def test_switch_during_word(self):
        self.c.focus.paused = False
        self.c.type("ghb")
        self.c.focus.paused = True
        self.c.type("dtn ")
        self.assertEqual(self.c.field, "ghbdtn ")
        self.assertFalse(self.c.journal.rows())

    def test_shortcuts(self):
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        self.assertFalse(self.c.do_process_key_event(ord("c"), 0, IBus.ModifierType.CONTROL_MASK))
        self.assertFalse(self.c.do_process_key_event(IBus.KEY_F8, 0, IBus.ModifierType.SHIFT_MASK))
        self.assertFalse(self.c.field)

    def test_snap_and_missing(self):
        ids = aliases(
            ["code_code.desktop", "org.gnome.Terminal.desktop", "example.invalid.desktop"]
        )
        self.assertTrue({"code", "code_code", "gnome-terminal-server", "example.invalid"} <= ids)
        self.assertNotIn("", ids)

    def test_editor_accessible_name(self):
        self.assertIn("visual studio code", aliases(["code_code.desktop"]))

    def test_f8_keeps_original_word(self):
        self.c.type("abc")
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        self.c.type("ghbdtn")
        self.assertEqual(self.c.field, "abcпривет")
        self.assertFalse(self.c.journal.rows())


class ResetSignalTests(unittest.TestCase):
    def test_only_reset_from_current_shell_owner(self):
        from appfocus import Focus
        proxy = SimpleNamespace(get_name_owner=lambda: ":1.5")
        calls = []
        for sender, name in ((":1.2", "ResetWord"), (":1.5", "Other"), (":1.5", "ResetWord")):
            Focus._signal(proxy, sender, name, None, lambda: calls.append(name))
        self.assertEqual(calls, ["ResetWord"])
