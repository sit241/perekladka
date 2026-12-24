#!/usr/bin/python3
"""IBus front end for Перекладка. Stores only completed changes when history is enabled."""
import sqlite3
import weakref
from appfocus import Focus
from journal import Journal, exception_word
import gi

gi.require_version("IBus", "1.0")
from gi.repository import GLib, IBus
from layout import Composer, Detector, WORD_KEYS, TO_RU, TO_EN, RU

ENGINE = "perekladka"
SERVICE = "org.freedesktop.IBus.Perekladka"
M = IBus.ModifierType
SHORTCUT = (
    M.CONTROL_MASK
    | M.MOD1_MASK
    | M.MOD4_MASK
    | M.MOD5_MASK
    | M.SUPER_MASK
    | M.HYPER_MASK
    | M.META_MASK
)
MODIFIERS = {
    IBus.KEY_Shift_L,
    IBus.KEY_Shift_R,
    IBus.KEY_Caps_Lock,
    IBus.KEY_Control_L,
    IBus.KEY_Control_R,
    IBus.KEY_Alt_L,
    IBus.KEY_Alt_R,
    IBus.KEY_Super_L,
    IBus.KEY_Super_R,
    IBus.KEY_Num_Lock,
    IBus.KEY_ISO_Level3_Shift,
}
T = IBus.Text.new_from_string


class Perekladka(IBus.Engine):
    __gtype_name__ = "PerekladkaEngine"
    instances = weakref.WeakSet()
    detector = None
    journal = None
    focus = None
    terminal = False
    bypass = False
    bypass_ru = False

    def _paused(self):
        return bool(self.focus and self.focus.paused)

    def _manual_key(self, keyval, state):
        # Excluded apps see normal key events in EN. F8 changes subsequent
        # input only. Never request context, buffer, undo, or save typed words.
        if state & SHORTCUT:
            return False
        if keyval == IBus.KEY_F8 and not state & M.SHIFT_MASK:
            self.bypass_ru = not self.bypass_ru
            self._indicator()
            return True
        if self.bypass_ru:
            key = IBus.keyval_to_unicode(keyval)
            if key and key.isascii() and key.isprintable():
                ru = key.translate(TO_RU)
                if state & M.LOCK_MASK and not key.isalpha() and ru.isalpha():
                    ru = ru.swapcase()
                if ru != key:
                    self.commit_text(T(ru))
                    return True
        return False

    def _sync_pause(self):
        paused = self._paused()
        if paused != self.bypass:
            if self.word.text and not self.live:
                self.update_preedit_text_with_mode(T(""), 0, False, IBus.PreeditFocusMode.CLEAR)
            self.word.clear()
            self.literal = False
            self.eligible = False
            self.written = ""
            self.bypass = paused
            self.bypass_ru = False
            self._indicator()
        return paused

    method = "auto"
    eligible = False

    def _options(self):
        if self.journal:
            try:
                self.word.protected = self.journal.protected()
                return self.journal.options()
            except sqlite3.Error:
                pass
        return {"auto": self.journal is None, "record": False}

    def _record(self, original, result, source, target, method):
        if (
            not self.journal
            or self.blocked
            or self._paused()
            or not self.eligible
            or source == target
        ):
            return
        try:
            self.journal.save(original, result, source, target, method)
        except sqlite3.Error:
            # A locked disk must never block typing indefinitely.
            pass

    def _toggle(self, method):
        w = self.word
        before = w.language
        self.method = method
        w.toggle()
        if not w.text:
            self.eligible = self._options()["record"]
            self._record("", "", before, w.language, method)
            self.eligible = False
        self._render()
        if not w.text and getattr(self.focus, "layout", ""):
            self.focus.switch(w.language)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.word = Composer(self.detector)
        self.blocked = False
        self.prop = None
        self.last = None
        self.live = False
        self.written = ""
        self.literal = False

        self.instances.add(self)

    @classmethod
    def reset_on_click(cls):
        for engine in list(cls.instances):
            if engine.word.text or engine.literal or engine.written:
                # A pointer press is not a delimiter. Never edit the new selection.
                engine.do_reset()

    def _indicator(self):
        lang = int(self.bypass_ru) if self.bypass else self.word.shown
        if self.prop is not None and lang != self.last:
            self.prop.set_symbol(T("РУ" if lang == RU else "EN"))
            self.update_property(self.prop)
            self.last = lang

    def do_set_capabilities(self, caps):
        live = bool(caps & IBus.Capabilite.SURROUNDING_TEXT)
        if live != self.live:
            self.do_reset()
        self.live = live

    def do_focus_in(self):
        self.prop = IBus.Property.new(
            "InputMode",
            IBus.PropType.NORMAL,
            T("Сменить раскладку (F8)"),
            "",
            T("Перекладка"),
            True,
            True,
            IBus.PropState.UNCHECKED,
            None,
        )
        self._sync_pause()
        self.last = int(self.bypass_ru) if self.bypass else self.word.shown
        self.prop.set_symbol(T("РУ" if self.last == RU else "EN"))
        props = IBus.PropList()
        props.append(self.prop)
        self.register_properties(props)

    def do_property_activate(self, name, state):
        if name == "InputMode" and not self.blocked:
            if self._sync_pause():
                self._manual_key(IBus.KEY_F8, 0)
            elif not self.terminal:
                self._toggle("menu")

    def do_set_content_type(self, purpose, hints):
        self.terminal = purpose == IBus.InputPurpose.TERMINAL
        blocked = purpose not in (
            IBus.InputPurpose.TERMINAL,
            IBus.InputPurpose.FREE_FORM,
            IBus.InputPurpose.ALPHA,
            IBus.InputPurpose.NAME,
        ) or bool(hints & IBus.InputHints.PRIVATE)
        self.blocked = blocked
        if blocked or self.terminal:
            self.eligible = False
            self.do_reset()

    _recent = False
    _last_letter = 0

    def _write(self, value, suffix="", added=False):
        # Prefer an exact, unselected suffix whenever the client exposes it.
        # An application can update its cursor asynchronously or ignore edits.
        before = self.written
        if not before or value.startswith(before):
            delta = value[len(before) :]
        else:
            surrounding, cursor, anchor = self.get_surrounding_text()
            # Some Wayland editors advertise surrounding text but always
            # supply an empty buffer. Only replay a short uninterrupted run.
            if (
                cursor == anchor == 0 and not surrounding.get_text()
                and getattr(self.focus, "pointer_reset", False)
                and self._recent and len(before) <= 12
                and GLib.get_monotonic_time() - self._last_letter < 500_000
                and (added or suffix == " " or self.method == "key" or self.word.manual is not None)
            ):
                for _ in before:
                    self.forward_key_event(IBus.KEY_BackSpace, 14, 0)
                    self.forward_key_event(IBus.KEY_BackSpace, 14, int(M.RELEASE_MASK))
                # Wayland delivers forwarded keys separately from text commits.
                # Preserve ordering, including when the next key is queued.
                GLib.usleep(16_000)
                self.commit_text(T(value + suffix))
                self.written = value
                return True
            if (
                cursor != anchor
                or cursor < len(before)
                or surrounding.get_text()[cursor - len(before) : cursor] != before
            ):
                if added:
                    delta = self.word.texts[self.word.language][-1:]
                else:
                    delta = ""
                if delta or suffix:
                    self.commit_text(T(delta + suffix))
                self.eligible = False
                self.do_reset()
                return False
            self.delete_surrounding_text(-len(before), len(before))
            delta = value
        if delta or suffix:
            self.commit_text(T(delta + suffix))
        self.written = value
        return True

    def _render(self, added=False):
        value = self.word.text
        success = True
        if self.live:
            success = self._write(value, added=added)
        else:
            display = T(value)
            if value:
                display.append_attribute(
                    IBus.AttrType.UNDERLINE, IBus.AttrUnderline.SINGLE, 0, len(value)
                )
            self.update_preedit_text_with_mode(
                display, len(value), bool(value), IBus.PreeditFocusMode.CLEAR
            )
        self._indicator()
        return success

    def _commit(self, suffix=""):
        if self.word.text:
            source = self.word.language
            original = self.word.texts[source]
            value = self.word.finish()
            success = True
            if self.live:
                success = self._write(value, suffix)
                self.written = ""
                self._indicator()
            else:
                self._render()
                self.commit_text(T(value + suffix))
            if success and getattr(self.focus, "layout", "") and not self._paused():
                self.focus.switch(self.word.language)
            if success:
                self._record(original, value, source, self.word.language, self.method)
            self.eligible = False
        elif suffix:
            self.commit_text(T(suffix))

    def do_reset(self):
        self._recent = False
        self._last_letter = 0
        # A click can end a live word without a delimiter. Do not retain
        # temporary prefix guesses, cancelled changes or uncommitted preedit.
        w = self.word
        if (
            self.live
            and not self.blocked
            and not self.terminal
            and not self._paused()
            and w.text
            and self.written == w.text
            and w.shown != w.language
        ):
            source, original, shown = w.language, w.texts[w.language], w.text
            if w.finish() == shown:
                self._record(original, shown, source, w.language, self.method)
        self.eligible = False
        self.written = ""
        self.word.clear()
        self.literal = False
        self._indicator()

    def do_focus_out(self):
        self.prop = None
        self.do_reset()

    def do_disable(self):
        self.do_focus_out()

    def do_process_key_event(self, keyval, keycode, state):
        if self.blocked or state & M.RELEASE_MASK or keyval in MODIFIERS:
            return False
        native = getattr(self.focus, "layout", "")
        if isinstance(self.focus, Focus) and not native:
            return False
        if native and getattr(self, "_source", None) != native:
            self.word.clear()
            self.written = ""
            self.eligible = self.literal = False
            self.word.language = int(native == "ru")
            self.word.clear()
            self._source = native
        if self._sync_pause():
            if native:
                if keyval == IBus.KEY_F8 and not state & (SHORTCUT | M.SHIFT_MASK):
                    self.focus.switch(int(native == "us"))
                    return True
                return False
            return self._manual_key(keyval, state)
        if self.terminal:
            return False
        if state & SHORTCUT:
            self._commit()
            self.literal = False
            return False
        w = self.word
        if keyval == IBus.KEY_F8 and not state & M.SHIFT_MASK:
            self.literal = False
            self._toggle("key")
            return True
        if keyval == IBus.KEY_Escape and w.text:
            auto_changed = (
                w.manual is None
                and w.shown != w.language
                and (not self.live or self.written == w.text)
            )
            original = exception_word(w.texts[w.language], w.text)
            w.restore()
            success = self._render()
            if success and auto_changed and self.journal:
                try:
                    self.journal.exclude(original, "esc")
                except sqlite3.Error:
                    pass
            return True
        if keyval == IBus.KEY_BackSpace and w.text:
            self._recent = False
            if self.live:
                # The application deletes one character, even if the cursor moved.
                self.written = self.written[:-1]
                w.erase()
                self._indicator()
                return False
            w.erase()
            self._render()
            return True
        key = IBus.keyval_to_unicode(keyval)
        if native == "ru" and key:
            key = key.translate(TO_EN)
        if key == " " and w.text and not state & M.SHIFT_MASK:
            self._commit(" ")
            return True
        if not key or not key.isascii() or not key.isprintable() or key.isspace():
            self._commit()
            self.literal = False
            return False
        if self.literal:
            return False
        if key in WORD_KEYS and len(w.text) < w.LIMIT:
            if not w.text:
                opts = self._options()
                self.eligible = opts["record"]
                self.method = "auto"
                if not opts["auto"]:
                    w.manual = w.language
                if self.live:
                    self.get_surrounding_text()
            now = GLib.get_monotonic_time()
            if not w.text:
                self._recent = True
            elif now - self._last_letter >= 500_000:
                self._recent = False
            self._last_letter = now
            w.add(key, bool(state & M.LOCK_MASK))
            self._render(added=True)
            return True
        # Digits, paths and identifiers should not trigger further correction.
        if key in "_@0123456789" or len(w.text) >= w.LIMIT:
            self.eligible = False
            self.literal = True
        self._commit()
        if w.language == RU and key.translate(TO_RU) != key:
            self._commit(key.translate(TO_RU))
            return True
        return False


def main():
    IBus.init()
    bus = IBus.Bus()
    if not bus.is_connected():
        raise SystemExit("Нет соединения с IBus")
    loop = GLib.MainLoop()
    bus.connect("disconnected", lambda *_: loop.quit())
    Perekladka.detector = Detector()
    try:
        Perekladka.journal = Journal()
    except (OSError, sqlite3.Error):
        pass
    Perekladka.focus = Focus(reset_word=Perekladka.reset_on_click)
    factory = IBus.Factory.new(bus.get_connection())
    factory.add_engine(ENGINE, Perekladka.__gtype__)
    if bus.request_name(SERVICE, 0) != 1:
        raise SystemExit("IBus не выдал имя движку")
    loop.run()


if __name__ == "__main__":
    main()
