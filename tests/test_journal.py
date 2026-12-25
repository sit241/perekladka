from pathlib import Path
import tempfile
import unittest
from test_ibus import Client
from engine import IBus
from layout import Detector
from journal import Journal, LIMIT


class TestHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        IBus.init()
        cls.detector = Detector()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ui = Journal(tmp.name)
        self.c = Client(self.detector)
        self.c.journal = Journal(tmp.name)
        self.addCleanup(self.ui.db.close)
        self.addCleanup(self.c.journal.db.close)

    def test_completed_words_only(self):
        self.c.type("ghbdtn")
        self.assertEqual(self.ui.rows(), [])
        self.c.type(" rfr hello world ")
        self.assertEqual(
            [
                (r["original"], r["result"], r["source"], r["target"], r["method"])
                for r in self.ui.rows()
            ],
            [("руддщ", "hello", 1, 0, "auto"), ("ghbdtn", "привет", 0, 1, "auto")],
        )

    def test_no_record_after_cancel_or_bad_cursor(self):
        self.c.type("ghbdtn")
        self.c.do_process_key_event(IBus.KEY_Escape, 0, 0)
        self.c.type(" ghb")
        self.c.do_reset()
        self.c.field = "unrelated"
        self.c.type("d ")
        self.assertFalse(self.ui.rows())

    def test_auto_off_and_manual(self):
        self.ui.change("auto", False)
        self.c.type("ghbdtn ")
        self.assertEqual(self.c.field, "ghbdtn ")
        self.c.type("abc")
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        self.c.type(" ")
        self.assertEqual(self.ui.rows()[0]["method"], "key")
        self.assertEqual(self.ui.rows()[0]["result"], "фис")

    def test_only_switch(self):
        self.c.do_process_key_event(IBus.KEY_F8, 0, 0)
        r = self.ui.rows()[0]
        self.assertEqual((r["source"], r["target"], r["original"], r["result"]), (0, 1, "", ""))

    def test_opt_out(self):
        self.ui.change("record", False)
        self.c.type("ghbdtn ")
        self.assertEqual(self.c.field, "привет ")
        self.c.type("hello")
        self.ui.change("record", True)
        self.c.type(" ")
        self.assertFalse(self.ui.rows())

    def test_private(self):
        self.c.do_set_content_type(IBus.InputPurpose.PASSWORD, 0)
        self.c.type("ghbdtn ")
        self.c.do_set_content_type(0, IBus.InputHints.PRIVATE)
        self.c.type("ghbdtn ")
        self.assertFalse(self.ui.rows())

    def test_limit_and_removal(self):
        old = self.ui.version()
        for i in range(LIMIT + 2):
            self.c.journal.save("x", str(i), 0, 1, "auto")
        self.assertNotEqual(self.ui.version(), old)
        rows = self.ui.rows()
        self.assertEqual(len(rows), LIMIT)
        self.assertEqual(rows[-1]["result"], "2")
        self.ui.remove(rows[0]["id"])
        self.assertEqual(len(self.c.journal.rows()), LIMIT - 1)
        self.ui.remove()
        self.assertFalse(self.c.journal.rows())

    def test_permissions(self):
        folder = self.root / "perekladka"
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual((folder / "history.sqlite3").stat().st_mode & 0o777, 0o600)

    def test_focus_with_history_disabled(self):
        self.ui.change("record", False)
        self.c.type("ghbdtn")
        self.c.do_reset()
        self.c.type("rfr ")
        self.assertEqual(self.c.field, "приветкак ")
        self.assertEqual(self.ui.rows(), [])
