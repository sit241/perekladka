"""Small per-user database shared only by the input method and tray app."""

import hashlib
import os
from pathlib import Path
import sqlite3
import time

LIMIT = 500
THRESHOLD = 4


def exception_word(value, converted=""):
    """Remove a mark only if it is punctuation in both versions.
    A final US period, for example, can represent the Russian letter ю.
    """
    original = value.strip()
    marks = ".,!?:;…/"
    end = min(len(original), len(converted))
    while end > 1 and original[end - 1] in marks and converted[end - 1] in marks:
        end -= 1
    return original[:end] if converted and len(original) == len(converted) else original


def counter_key(key):
    # No plaintext record of rejected guesses before they become exceptions.
    return hashlib.sha256(key.encode("utf-8")).digest()


METHODS = {"auto": "Автоматически", "key": "Клавиша F8", "menu": "Меню IBus"}
LANGUAGES = ("EN", "RU")


class Journal:
    def __init__(self, directory=None):
        root = (
            Path(directory or os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
            / "perekladka"
        )
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        root.chmod(0o700)
        path = root / "history.sqlite3"
        if not path.exists():
            path.touch(mode=0o600, exist_ok=True)
        path.chmod(0o600)
        self.db = sqlite3.connect(path, timeout=0.08)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            PRAGMA secure_delete=ON;
            CREATE TABLE IF NOT EXISTS exceptions (
                token TEXT PRIMARY KEY, original TEXT NOT NULL, created REAL NOT NULL,
                reason TEXT NOT NULL CHECK(reason IN ('history','manual','esc')));
            CREATE TABLE IF NOT EXISTS undo_counts (
                token_hash BLOB PRIMARY KEY, total INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS options (
                name TEXT PRIMARY KEY, enabled INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, created REAL NOT NULL,
                original TEXT NOT NULL, result TEXT NOT NULL,
                source INTEGER NOT NULL, target INTEGER NOT NULL, method TEXT NOT NULL);
        """
        )

    def options(self):
        opts = {"auto": True, "record": True, "startup": True, "learn": True}
        opts.update({key: bool(value) for key, value in self.db.execute("SELECT * FROM options")})
        return opts

    def change(self, name, enabled):
        if name not in ("auto", "record", "startup", "learn"):
            raise ValueError(name)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO options VALUES (?, ?)", (name, int(enabled)))
            if name == "learn" and not enabled:
                self.db.execute("DELETE FROM undo_counts")

    def save(self, original, result, source, target, method):
        if source == target or method not in METHODS:
            return
        if original == result and (original or method == "auto"):
            return
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if not self.options()["record"]:
                return
            self.db.execute(
                """INSERT INTO history(created,original,result,source,target,method)
                               VALUES (?,?,?,?,?,?)""",
                (time.time(), original, result, source, target, method),
            )
            self.db.execute(
                """DELETE FROM history WHERE id <=
                              (SELECT id FROM history ORDER BY id DESC LIMIT 1 OFFSET ?)""",
                (LIMIT,),
            )

    def rows(self):
        return list(self.db.execute("SELECT * FROM history ORDER BY id DESC"))

    def version(self):
        return self.db.execute("PRAGMA data_version").fetchone()[0]

    def remove(self, row_id=None):
        with self.db:
            if row_id is None:
                self.db.execute("DELETE FROM history")
            else:
                self.db.execute("DELETE FROM history WHERE id=?", (row_id,))

    def exceptions(self):
        return list(self.db.execute("SELECT * FROM exceptions ORDER BY created DESC"))

    def protected(self):
        # Refresh on the next word. No database access on each keystroke.
        version = self.version()
        if version != getattr(self, "_snapshot", None):
            words = frozenset(r[0] for r in self.db.execute("SELECT token FROM exceptions"))
            starts = frozenset(w[:n] for w in words for n in range(1, len(w)))
            self._protected = (words, starts)
            self._snapshot = version
        return self._protected

    def exclude(self, original, reason="manual"):
        word = exception_word(original)
        if not word or len(word) > 64 or any(c.isspace() for c in word):
            raise ValueError("Введите одно слово длиной до 64 символов.")
        key = word.casefold()
        digest = counter_key(key)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.db.execute("SELECT 1 FROM exceptions WHERE token=?", (key,)).fetchone():
                return False
            if reason == "esc":
                if not self.options()["learn"]:
                    return False
                count = self.db.execute(
                    "INSERT INTO undo_counts VALUES (?,1) ON CONFLICT(token_hash) "
                    "DO UPDATE SET total=total+1 RETURNING total",
                    (digest,),
                ).fetchone()[0]
                if count < THRESHOLD:
                    return False
            self.db.execute(
                "INSERT INTO exceptions VALUES (?,?,?,?)", (key, word, time.time(), reason)
            )
            self.db.execute("DELETE FROM undo_counts WHERE token_hash=?", (digest,))
        self._snapshot = None
        return True

    def allow(self, original):
        key = exception_word(original).casefold()
        with self.db:
            self.db.execute("DELETE FROM exceptions WHERE token=?", (key,))
            self.db.execute("DELETE FROM undo_counts WHERE token_hash=?", (counter_key(key),))
        self._snapshot = None
