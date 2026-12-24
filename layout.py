"""Local bilingual composition. Input is a stream of US key symbols."""

import ctypes as c
import os
from pathlib import Path


EN, RU = 0, 1
LOW = "`qwertyuiop[]asdfghjkl;'zxcvbnm,./"
HIGH = '~QWERTYUIOP{}ASDFGHJKL:"ZXCVBNM<>?'
CYR = "ёйцукенгшщзхъфывапролджэячсмитьбю."
SHIFTED = CYR[:-1].upper() + ","
US = LOW + HIGH + "@#$^&|"
RUS = CYR + SHIFTED + '"№;:?/'
TO_RU = str.maketrans(US, RUS)
TO_EN = str.maketrans(RUS, US)
WORD_KEYS = frozenset(LOW + HIGH)
SHORT = (
    set("am an as at be by do go he hi if in is it me my no of on or so to up us we".split()),
    set("бы вы да до за из им их ко ли мы на не но ну он от по со ты уж что".split()),
)
EXTRA = (
    set("linux ubuntu git python github codex chatgpt api ok okay".split()),
    set("линукс убунту гит питон ок окей чат бот яндекс раскладка раскладку".split()),
)


class Dictionary:
    def __init__(self, path):
        aff, dic = path.with_suffix(".aff"), path.with_suffix(".dic")
        self.lib = lib = c.CDLL("libhunspell-1.7.so.0")
        lib.Hunspell_create.argtypes = [c.c_char_p, c.c_char_p]
        lib.Hunspell_create.restype = c.c_void_p
        lib.Hunspell_spell.argtypes = [c.c_void_p, c.c_char_p]
        lib.Hunspell_spell.restype = c.c_int
        lib.Hunspell_destroy.argtypes = [c.c_void_p]
        lib.Hunspell_destroy.restype = None
        if not (aff.is_file() and dic.is_file()):
            raise FileNotFoundError(f"Нет словаря {path}. Установите hunspell-ru и hunspell-en-us.")
        self.handle = lib.Hunspell_create(bytes(aff), bytes(dic))
        if not self.handle:
            raise RuntimeError(f"Не удалось открыть {path}")
        with dic.open(encoding="utf-8") as words:
            self.starts = {s[:4].lower() for s in words if len(s) >= 4 and s[:4].isalpha()}

    def __del__(self):
        if getattr(self, "handle", None):
            self.lib.Hunspell_destroy(self.handle)

    def has(self, word):
        return bool(self.lib.Hunspell_spell(self.handle, word.encode()))


class Detector:
    def __init__(self):
        root = Path(os.environ.get("PEREKLADKA_DICTS", "/usr/share/hunspell"))
        self.dicts = (Dictionary(root / "en_US"), Dictionary(root / "ru_RU"))

    def known(self, language, word):
        w = word.lower()
        if len(w) < 3:
            return w in SHORT[language]
        return (
            w in EXTRA[language]
            or self.dicts[language].has(w)
            or (word != w and self.dicts[language].has(word))
        )

    def choose(self, texts, base, final):
        # A punctuation mark in one layout may be a letter in the other.
        words = [s.strip(".,?!:;\"'()[]{}<>/") for s in texts]
        other = 1 - base
        a, b = words[base], words[other]
        if len(b) < 2 or not (b.isalpha() or ("'" in b and other == EN)):
            return base
        if self.known(base, a):
            return base
        if self.known(other, b):
            if final or len(b) >= 4:
                return other
        # While composing, prefer a plausible four-letter start to an
        # impossible one. A complete word in either dictionary wins above.
        if len(b) >= 4 and b[:4].lower() in self.dicts[other].starts:
            if a[:4].lower() not in self.dicts[base].starts and not final:
                return other
        return base


class Composer:
    LIMIT = 64

    def __init__(self, detector):
        self.detector = detector
        self.protected = (frozenset(), frozenset())
        self.language = EN
        self.clear()

    def clear(self):
        self.texts = ["", ""]
        self.manual = None
        self.punctuated = None
        self.shown = self.language

    @property
    def text(self):
        return self.punctuated or self.texts[self.shown]

    def _choose(self, final=False):
        self.punctuated = None
        en, ru = self.texts
        if self.manual is None and self.protected[0]:
            key = self.texts[self.language].casefold()
            words, starts = self.protected
            # Keep even partial matches in the original layout. At a boundary
            # only an exact match is exempt, so a shorter word still converts.
            if key in words or key.rstrip(".,!?:;…/") in words or (not final and key in starts):
                self.shown = self.language
                return
        # A typist may finish a Russian word with the US comma or period.
        if (
            self.manual is None
            and en.endswith((",", "."))
            and len(en) >= 4
            and self.detector.known(RU, ru[:-1])
            and not self.detector.known(RU, ru)
            and not self.detector.known(EN, en[:-1])
        ):
            self.shown = RU
            self.punctuated = ru[:-1] + en[-1]
            return
        self.shown = (
            self.manual
            if self.manual is not None
            else self.detector.choose(self.texts, self.language, final)
        )

    def add(self, key, caps=False):
        self.texts[EN] += key
        ru = key.translate(TO_RU)
        if caps and not key.isalpha() and ru.isalpha():
            ru = ru.swapcase()
        self.texts[RU] += ru
        self._choose()

    def erase(self):
        self.texts = [x[:-1] for x in self.texts]
        if not self.texts[EN]:
            self.clear()
        else:
            self._choose()

    def toggle(self):
        if self.text:
            self.punctuated = None
            self.manual = self.shown = 1 - self.shown
        else:
            self.language = 1 - self.language
            self.clear()

    def restore(self):
        self.punctuated = None
        self.manual = self.shown = self.language

    def finish(self):
        if not self.text:
            return ""
        self._choose(final=True)
        self.language = self.shown
        text = self.text
        self.clear()
        return text
