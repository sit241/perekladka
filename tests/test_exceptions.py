import tempfile
import unittest
from pathlib import Path
from engine import IBus
from layout import Detector, RU
from journal import Journal, exception_word
from test_ibus import Client


class TestExceptions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        IBus.init()
        cls.detector = Detector()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ui = Journal(self.root)
        self.addCleanup(self.ui.db.close)
        self.c = Client(self.detector)
        self.c.journal = Journal(self.root)
        self.addCleanup(self.c.journal.db.close)

    def escape(self):
        self.c.do_process_key_event(IBus.KEY_Escape, 0, 0)

    def reject(self, word="ghbdtn"):
        self.c.type(word)
        self.assertNotEqual(self.c.word.shown, self.c.word.language)
        self.escape()
        self.c.type(" ")

    def test_from_history_no_early_flip(self):
        self.ui.save("ghbdtn", "привет", 0, 1, "auto")
        self.ui.exclude(self.ui.rows()[0]["original"], "history")
        self.ui.remove()
        self.assertEqual(self.ui.exceptions()[0]["reason"], "history")
        self.c.type("Ghbd")
        self.assertEqual(self.c.field, "Ghbd")
        self.c.type("tn, GHBDTN ghbdtn ")
        self.assertEqual(self.c.field, "Ghbdtn, GHBDTN ghbdtn ")
        self.assertEqual(self.ui.rows(), [])
        self.ui.allow("GHBDTN")
        self.c.type("ghbdtn ")
        self.assertTrue(self.c.field.endswith("привет "))

    def test_original_not_destination(self):
        self.ui.exclude("привет")
        self.c.type("ghbdtn ")
        self.assertEqual(self.c.field, "привет ")

    def test_shorter_and_longer_words(self):
        self.ui.exclude("ghbdtn")
        self.c.type("ghbdtnbr ")
        self.assertEqual(self.c.field, "приветик ")

    def test_partial_match_at_boundary(self):
        self.ui.exclude("ghbdtnbr")
        self.c.type("ghbdtn ")
        self.assertEqual(self.c.field, "привет ")

    def test_four_distinct_undos(self):
        for word in ["ghbdtn", "Ghbdtn", "ghbdtn,"]:
            self.reject(word)
            self.assertFalse(self.ui.exceptions())
        self.reject()
        self.assertEqual(len(self.ui.exceptions()), 1)
        self.assertEqual(self.ui.exceptions()[0]["reason"], "esc")
        self.c.type("ghbdtn ")
        self.assertTrue(self.c.field.endswith("ghbdtn "))
        self.assertFalse(self.ui.rows())
        self.ui.allow("ghbdtn")
        self.reject()
        self.assertFalse(self.ui.exceptions())

    def test_repeated_escape_and_manual_ignored(self):
        self.c.type("ghbdtn")
        for _ in range(8):
            self.escape()
        self.c.type(" ")
        for _ in range(5):
            self.c.type("abc")
            self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
            self.escape()
            self.c.type(" ")
            self.c.type("hello")
            self.escape()
            self.c.type(" ")
        self.assertFalse(self.ui.exceptions())
        self.assertEqual(self.ui.db.execute("SELECT total FROM undo_counts").fetchall()[0][0], 1)

    def test_f8_explicit(self):
        self.ui.exclude("ghbdtn")
        self.c.type("ghbdtn")
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        self.c.type(" ")
        self.assertEqual(self.c.field, "привет ")

    def test_private_and_failed_restore_not_counted(self):
        self.c.type("ghbdtn")
        self.c.do_reset()
        self.c.field = "unrelated"
        self.escape()
        self.c.do_set_content_type(IBus.InputPurpose.PASSWORD, 0)
        self.c.type("ghbdtn")
        self.escape()
        self.assertEqual(list(self.ui.db.execute("SELECT * FROM undo_counts")), [])

    def test_learning_off(self):
        self.reject()
        self.ui.change("learn", False)
        for _ in range(5):
            self.reject()
        self.ui.change("learn", True)
        for _ in range(3):
            self.reject()
        self.assertEqual(self.ui.exceptions(), [])

    def test_learning_when_history_off(self):
        self.ui.change("record", False)
        self.c.word.language = RU
        for _ in range(4):
            self.reject("hello")
        self.c.type("hello ")
        self.assertEqual(self.c.field, "руддщ " * 5)
        self.assertEqual(self.ui.exceptions()[0]["original"], "руддщ")
        self.assertEqual(self.ui.rows(), [])

    def test_punctuation_and_duplicates(self):
        self.assertEqual(exception_word("ltkf.", "делаю"), "ltkf.")
        self.assertEqual(exception_word("ghbdtn?", "привет,"), "ghbdtn")
        self.assertTrue(self.ui.exclude("ltkf."))
        self.assertFalse(self.ui.exclude("LTKF."))
        self.c.type("ltkf. ltkf ")
        self.assertEqual(self.c.field, "ltkf. дела ")

    def test_migration(self):
        self.ui.save("rfr", "как", 0, 1, "auto")
        self.ui.change("record", False)
        self.ui.db.executescript("DROP TABLE exceptions; DROP TABLE undo_counts;")
        after = Journal(self.root)
        self.addCleanup(after.db.close)
        self.assertFalse(after.options()["record"])
        self.assertEqual(after.rows()[0]["original"], "rfr")
        self.assertTrue(after.exclude("rfr", "history"))

    def test_explicit_exception_in_dotted_text(self):
        self.c.do_set_content_type(IBus.InputPurpose.URL, 0)
        for word in ("ghbdtn", "ghbdtn.com"):
            with self.subTest(word=word):
                self.ui.exclude(word)
                self.c.field = ""
                self.c.type("ghbdtn.com ")
                self.assertEqual(self.c.field, "ghbdtn.com ")
                self.ui.allow(word)
        self.c.field = ""
        self.c.type("ghbdtn.com ")
        self.assertEqual(self.c.field, "привет.com ")
