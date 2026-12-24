"""Application exceptions. No titles, window contents or activity log."""

from pathlib import Path
import os
import gi
from gi.repository import GLib, Gio

UUID = "perekladka-focus@local"
INTERFACE = "org.perekladka.Focus1"
SCHEMA = "org.perekladka.applications"


def get_settings():
    folder = Path(__file__).resolve().parent / "extension" / "schemas"
    source = Gio.SettingsSchemaSource.new_from_directory(
        str(folder), Gio.SettingsSchemaSource.get_default(), False
    )
    return Gio.Settings.new_full(source.lookup(SCHEMA, False), None, None)


def normalize(name):
    return (name or "").casefold().removesuffix(".desktop")


def aliases(ids):
    names = set()
    for desktop_id in ids:
        names.add(normalize(desktop_id))
        try:
            info = Gio.DesktopAppInfo.new(desktop_id)
        except TypeError:
            info = None
        if info:
            names.add(normalize(info.get_name()))
            names.add(normalize(info.get_display_name()))
            names.add(normalize(info.get_startup_wm_class()))
            names.add(normalize(info.get_string("X-SnapInstanceName")))
            exe = normalize(os.path.basename(info.get_executable() or ""))
            if exe not in (
                "env",
                "sh",
                "bash",
                "python",
                "python3",
                "flatpak",
                "snap",
                "java",
                "electron",
            ):
                names.add(exe)
        if desktop_id == "org.gnome.Terminal.desktop":
            names.update(("gnome-terminal-server", "gnome-terminal", "org.gnome.terminal"))
        if desktop_id == "code_code.desktop":
            names.update(("code", "visual studio code"))
    return names - {""}


class Focus:
    def __init__(self, callback=None, reset_word=None):
        self.callback = callback
        self.settings = get_settings()
        self.paused = False
        self.backend = ""
        self.known = False
        self.listener = None
        self.current = set()
        self.proxy = Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SESSION,
            Gio.DBusProxyFlags.DO_NOT_AUTO_START,
            None,
            INTERFACE,
            "/org/perekladka/Focus1",
            INTERFACE,
            None,
        )
        if reset_word:
            self.proxy.connect("g-signal", self._signal, reset_word)
        self.proxy.connect("g-properties-changed", self.refresh)
        self.proxy.connect("notify::g-name-owner", self.refresh)
        self.settings.connect("changed::excluded", self._reload)
        self._reload()

    @staticmethod
    def _signal(proxy, sender, name, params, reset_word):
        if name == "ResetWord" and sender == proxy.get_name_owner():
            reset_word()

    @property
    def pointer_reset(self):
        value = self.proxy.get_cached_property("PointerReset")
        return bool(value and self.proxy.get_name_owner() and value.unpack())

    @property
    def layout(self):
        value = self.proxy.get_cached_property("Layout")
        return value.unpack() if value and self.proxy.get_name_owner() else ""

    def switch(self, lang):
        source = self.layout
        target = ("us", "ru")[lang]
        if source and source != target:
            self.proxy.call("Switch", GLib.Variant("(ss)", (source, target)),
                            Gio.DBusCallFlags.NONE, 800, None, None)

    def _reload(self, *_):
        self.names = aliases(self.settings.get_strv("excluded"))
        self.refresh()

    def _fallback(self):
        if self.listener is not None:
            return
        try:
            gi.require_version("Atspi", "2.0")
            from gi.repository import Atspi

            Atspi.init()
            Atspi.set_timeout(160, 160)
            events = Atspi.EventListener.new(self._window)
            if events.register("window:activate"):
                self.listener = events
                events.register("window:deactivate")
        except (ImportError, ValueError, GLib.Error):
            pass

    def _window(self, event, *_):
        if self.proxy.get_name_owner() or not self.names:
            return
        # Listen only to top-level window activation; resolve an application
        # name or executable, never query the focused widget or window title.
        if event.type == "window:deactivate":
            self.current = set()
        else:
            keys = set()
            try:
                app = event.source.get_application()
                if app:
                    keys.add(normalize(app.get_name()))
                    pid = app.get_process_id()
                    if pid > 0:
                        keys.add(normalize(os.path.basename(os.readlink(f"/proc/{pid}/exe"))))
            except (OSError, GLib.Error, AttributeError):
                pass
            self.current = keys - {""}
        self.refresh()

    def refresh(self, *_):
        value = self.proxy.get_cached_property("Paused") if self.proxy.get_name_owner() else None
        if value is not None or not self.names:
            if self.listener:
                for kind in ("window:activate", "window:deactivate"):
                    try:
                        self.listener.deregister(kind)
                    except GLib.Error:
                        pass
                self.listener = None
                self.current = set()
        else:
            self._fallback()
        mode = "shell" if value is not None else ("atspi" if self.listener else "none")
        paused = bool(self.names) and (
            value.unpack()
            if value is not None
            else (not self.current or bool(self.current & self.names))
        )
        known = mode == "shell" or bool(self.current)
        if (paused, mode, known) != (self.paused, self.backend, self.known):
            self.paused, self.backend, self.known = paused, mode, known
            if self.callback:
                self.callback()
