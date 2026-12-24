#!/usr/bin/python3
"""Desktop window and AppIndicator for Перекладка."""
from appfocus import Focus
from feedback import VERSION, issue_url
import os
import sys
import sqlite3
from datetime import datetime
from pathlib import Path
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("IBus", "1.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import Gio, GLib, Gtk, Gdk, IBus, Pango, AyatanaAppIndicator3 as AppIndicator
from journal import Journal, LIMIT, LANGUAGES, METHODS, exception_word, THRESHOLD

ROOT = Path(__file__).resolve().parent
PAGE = 40

SOURCE = ("ibus", "perekladka")


def change_sources(settings, add):
    current = list(settings.get_value("sources").unpack())
    if add:
        if SOURCE in current:
            return
        if not current:
            raise ValueError("Сначала добавьте обычную раскладку в настройках GNOME.")
        result = current + [SOURCE]
    else:
        result = [item for item in current if item != SOURCE]
        if not result:
            raise ValueError("Сначала добавьте другую раскладку в настройках GNOME.")
    if not settings.set_value("sources", GLib.Variant("a(ss)", result)):
        raise ValueError("GNOME не разрешил изменить список источников ввода.")
    Gio.Settings.sync()


def styled(widget, name):
    widget.get_style_context().add_class(name)
    return widget


def text(value, css="body", **kwargs):
    return styled(Gtk.Label(label=value, xalign=0, **kwargs), css)


def icon(name, size=16):
    item = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.BUTTON)
    item.set_pixel_size(size)
    return item


def button(label, fn, image=None, tip=None):
    item = Gtk.Button(label=label) if label else Gtk.Button()
    if image:
        item.set_image(icon(image))
        item.set_always_show_image(True)
    if tip:
        item.set_tooltip_text(tip)
        item.get_accessible().set_name(tip)
    item.connect("clicked", fn)
    return item


def box(vertical=False, spacing=10, css="plain", **kwargs):
    return styled(
        Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
            spacing=spacing,
            **kwargs,
        ),
        css,
    )


def column(widget, width):
    widget.set_size_request(width, -1)
    return widget


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Перекладка")
        self.app = app
        self.set_icon_name("ibus-perekladka")
        self.set_default_size(972, 640)
        self.set_size_request(748, 540)
        self.connect("delete-event", lambda *_: self.hide_on_delete())
        self.connect("key-press-event", self.key_pressed)
        self.page = 0
        self.settings_switches = {}
        self.header = Gtk.HeaderBar(show_close_button=True)
        self.set_titlebar(self.header)
        brand = box(spacing=9)
        brand.add(Gtk.Image.new_from_file(str(ROOT / "mark.svg")))
        brand.add(text("Перекладка", "brand"))
        self.header.pack_start(brand)
        self.gear = button(
            "Настройки", lambda *_: self.present_page("settings"), "emblem-system-symbolic"
        )
        self.header.pack_end(self.gear)
        self.exceptions_btn = button(
            "Исключения", lambda *_: self.present_page("exceptions"), "view-list-symbolic"
        )
        self.header.pack_end(self.exceptions_btn)
        self.back = button(
            "История", lambda *_: self.present_page("history"), "go-previous-symbolic"
        )
        self.header.pack_end(self.back)
        root = box(True, 0, "canvas")
        self.add(root)
        self.stack = Gtk.Stack()
        root.pack_start(self.stack, True, True, 0)
        self.make_history()
        self.make_settings()
        self.make_exceptions()
        foot = box(spacing=8, css="footer")
        self.lamp = text("●", "light")
        self.status = text("", "muted")
        foot.add(self.lamp)
        foot.add(self.status)
        self.note = text("", "muted")
        foot.pack_end(self.note, False, False, 0)
        root.add(foot)
        self.show_all()
        self.refresh()
        self.present_page("history")

    def key_pressed(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.stack.get_visible_child_name() != "history":
                self.present_page("history")
                return True
            if self.search.is_focus() and self.search.get_text():
                self.search.set_text("")
                return True
        if event.keyval == Gdk.KEY_f and event.state & Gdk.ModifierType.CONTROL_MASK:
            if self.stack.get_visible_child_name() == "exceptions":
                if self.tabs.get_visible_child_name() == "apps":
                    self.program_search.grab_focus()
                else:
                    self.exc_search.grab_focus()
                return True
            self.present_page("history")
            self.search.grab_focus()
            return True
        return False

    def present_page(self, page):
        self.stack.set_visible_child_name(page)
        self.gear.set_visible(page != "settings")
        self.exceptions_btn.set_visible(page != "exceptions")
        if page == "exceptions":
            self.refresh_exceptions()
        self.back.set_visible(page != "history")
        self.present()

    def make_history(self):
        main = box(True, 14, margin=22)
        self.stack.add_named(main, "history")
        title = box()
        title.add(text("История замен", "title"))
        self.count = text("0", "count", valign=Gtk.Align.CENTER)
        title.add(self.count)
        self.auto = self.option("auto", "Автозамена")
        title.pack_end(self.auto, False, False, 0)
        title.pack_end(text("Автозамена", "medium"), False, False, 0)
        main.add(title)
        self.banner = box(spacing=12, css="banner")
        self.banner.add(icon("input-keyboard-symbolic", 20))
        self.info = text("", wrap=True)
        self.banner.pack_start(self.info, True, True, 0)
        self.add_source = styled(button("Добавить", self.change), "suggested-action")
        self.banner.add(self.add_source)
        main.add(self.banner)
        bar = box()
        self.search = Gtk.SearchEntry(placeholder_text="Найти слово до или после замены")
        self.search.set_property("im-module", "gtk-im-context-simple")
        self.search.connect("search-changed", self.filter_changed)
        bar.pack_start(self.search, True, True, 0)
        filters = box(spacing=0, css="linked")
        self.filters = {}
        previous = None
        for code, name in [("all", "Все"), ("auto", "Авто"), ("manual", "Вручную")]:
            item = Gtk.RadioButton.new_with_label_from_widget(previous, name)
            previous = item
            item.set_mode(False)
            item.connect("toggled", lambda btn: self.filter_changed() if btn.get_active() else None)
            self.filters[code] = item
            filters.add(item)
        bar.add(filters)
        self.clear = button("Очистить", self.erase_all, "user-trash-symbolic")
        bar.add(self.clear)
        main.add(bar)
        table = box(True, 0, "card")
        main.pack_start(table, True, True, 0)
        table.add(self.line())
        self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.rows.set_activate_on_single_click(False)
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.scroll.add(self.rows)
        self.content = Gtk.Stack()
        table.pack_start(self.content, True, True, 0)
        self.content.add_named(self.scroll, "rows")
        empty = box(True, 9, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, margin=12)
        empty.add(styled(icon("document-open-recent-symbolic", 32), "muted"))
        self.empty_title = text("", "section", halign=Gtk.Align.CENTER)
        self.empty_detail = text(
            "", "muted", halign=Gtk.Align.CENTER, wrap=True, justify=Gtk.Justification.CENTER
        )
        empty.add(self.empty_title)
        empty.add(self.empty_detail)
        self.content.add_named(empty, "empty")
        self.pages = box(css="pages")
        self.position = text("", "muted")
        self.pages.pack_start(self.position, True, True, 0)
        self.prev = button(None, lambda *_: self.paginate(-1), "go-previous-symbolic", "Назад")
        self.next = button(None, lambda *_: self.paginate(1), "go-next-symbolic", "Дальше")
        self.pages.add(self.prev)
        self.pages.add(self.next)
        table.add(self.pages)
        test = box(spacing=12)
        test.add(text("Проверка", "medium"))
        self.entry = Gtk.Entry(placeholder_text="Наберите ghbdtn hello и пробел")
        self.entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "edit-clear-symbolic")
        self.entry.connect("icon-release", lambda *_: self.entry.set_text(""))
        test.pack_start(self.entry, True, True, 0)
        test.add(text("F8  Сменить язык", "muted"))
        main.add(test)

    def line(self, row=None):
        head = row is None
        cell = box(spacing=8, css="columns" if head else "history-row")
        if head:
            when, first, last, direction, method = "Время", "Было", "Стало", "Раскладка", "Способ"
        else:
            stamp = datetime.fromtimestamp(row["created"])
            when = stamp.strftime(
                "%H:%M:%S" if stamp.date() == datetime.now().date() else "%d.%m  %H:%M"
            )
            direction = LANGUAGES[row["source"]] + " → " + LANGUAGES[row["target"]]
            first = row["original"] or LANGUAGES[row["source"]]
            last = row["result"] or LANGUAGES[row["target"]]
            method = METHODS[row["method"]]
        date = text(when, "col" if head else "time")
        if not head:
            date.set_tooltip_text(stamp.strftime("%d.%m.%Y %H:%M:%S"))
        cell.add(column(date, 94))
        for value, style in ((first, "original"), (last, "result")):
            field = text(
                value, "col" if head else style, ellipsize=Pango.EllipsizeMode.END, width_chars=6
            )
            if not head:
                field.set_tooltip_text(value)
                field.set_selectable(True)
            cell.pack_start(field, True, True, 0)
            if style == "original":
                cell.add(column(text("" if head else "→", "arrow"), 22))
        cell.add(column(text(direction, "col" if head else "direction"), 90))
        badge = box()
        badge.add(
            text(
                method,
                "col" if head else ("automatic" if row["method"] == "auto" else "manual"),
                valign=Gtk.Align.CENTER,
            )
        )
        cell.add(column(badge, 136))
        if head:
            cell.add(column(text("Действия", "col"), 172))
        else:
            actions = box(spacing=4)
            word = exception_word(row["original"], row["result"])
            if word:
                saved = word.casefold() in self.excluded
                add = button(
                    "В списке" if saved else "В исключения",
                    lambda *_: self.add_exception(word, "history"),
                    "object-select-symbolic" if saved else None,
                    f"«{word}» уже в исключениях" if saved else f"Не менять «{word}» автоматически",
                )
                add.set_sensitive(not saved)
                actions.add(column(styled(add, "exclude"), 136))
            else:
                actions.add(column(text(""), 136))
            remove = button(
                None,
                lambda *_: self.remove_row(row["id"]),
                "window-close-symbolic",
                "Удалить запись",
            )
            actions.add(column(styled(remove, "flat"), 32))
            cell.add(actions)
        return cell

    def option(self, name, label):
        switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        switch.get_accessible().set_name(label)
        switch.connect(
            "notify::active", lambda item, _: self.app.set_option(name, item.get_active())
        )
        self.settings_switches[name] = switch
        return switch

    def make_exceptions(self):
        main = box(True, 14, margin=22)
        self.stack.add_named(main, "exceptions")
        title = box()
        title.add(text("Исключения", "title"))
        self.exc_count = text("0", "count", valign=Gtk.Align.CENTER)
        title.add(self.exc_count)
        self.tabs = Gtk.Stack()
        self.tab_bar = Gtk.StackSwitcher(stack=self.tabs)
        title.pack_end(self.tab_bar, False, False, 0)
        main.add(title)
        main.pack_start(self.tabs, True, True, 0)
        main = box(True, 14)
        self.tabs.add_titled(main, "words", "Слова")
        self.make_programs()
        self.tabs.connect("notify::visible-child-name", self.tab_changed)
        main.add(
            text(
                "Слова из этого списка сохраняют исходную раскладку. Регистр не важен. Для ручной смены нажмите F8.",
                "muted",
                wrap=True,
            )
        )
        learn = box(css="banner", spacing=16)
        details = box(True, 4)
        details.add(text("Добавлять после четырёх отмен через Esc", "medium"))
        details.add(
            text(
                "Учитываются только отмены автозамены. При выключении счётчики сбросятся.",
                "muted",
                wrap=True,
            )
        )
        learn.pack_start(details, True, True, 0)
        learn.add(self.option("learn", "Добавлять после четырёх отмен"))
        main.add(learn)
        tools = box()
        self.exc_search = Gtk.SearchEntry(placeholder_text="Найти в списке")
        self.exc_search.set_property("im-module", "gtk-im-context-simple")
        self.exc_search.connect("search-changed", lambda *_: self.refresh_exceptions())
        tools.pack_start(self.exc_search, True, True, 0)
        self.new_word = Gtk.Entry(placeholder_text="Исходное слово", width_chars=22, max_length=64)
        self.new_word.set_property("im-module", "gtk-im-context-simple")
        self.new_word.connect("activate", self.add_typed)
        self.new_word.connect(
            "changed", lambda field: self.add_word.set_sensitive(bool(field.get_text().strip()))
        )
        tools.add(self.new_word)
        self.add_word = styled(
            button("Добавить", self.add_typed, "list-add-symbolic"), "suggested-action"
        )
        self.add_word.set_sensitive(False)
        tools.add(self.add_word)
        main.add(tools)
        card = box(True, 0, "card")
        main.pack_start(card, True, True, 0)
        columns = box(css="columns")
        columns.pack_start(text("Исходное слово", "col"), True, True, 0)
        for label, width in [("Как добавлено", 185), ("Дата", 165), ("Действие", 128)]:
            columns.add(column(text(label, "col"), width))
        card.add(columns)
        self.exc_stack = Gtk.Stack()
        self.exc_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(self.exc_list)
        self.exc_stack.add_named(scroll, "rows")
        self.exc_empty = text(
            "", "muted", halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, wrap=True
        )
        self.exc_stack.add_named(self.exc_empty, "empty")
        card.pack_start(self.exc_stack, True, True, 0)

    def make_programs(self):
        main = box(True, 14)
        self.tabs.add_titled(main, "apps", "Приложения")
        banner = box(css="banner", spacing=14)
        banner.add(icon("preferences-system-symbolic", 22))
        details = box(True, 4)
        details.add(
            text("В выбранных приложениях работают только ручные переключения", "medium", wrap=True)
        )
        details.add(
            text(
                "Автозамена, история и обучение отключены. F8 меняет язык дальнейшего ввода.",
                "muted",
                wrap=True,
            )
        )
        banner.pack_start(details, True, True, 0)
        main.add(banner)
        tools = box()
        self.program_search = Gtk.SearchEntry(placeholder_text="Найти приложение")
        self.program_search.set_property("im-module", "gtk-im-context-simple")
        self.program_search.connect("search-changed", lambda *_: self.render_apps())
        tools.pack_start(self.program_search, True, True, 0)
        self.only_excluded = Gtk.ToggleButton(label="Только исключения")
        self.only_excluded.connect("toggled", lambda *_: self.render_apps())
        tools.add(self.only_excluded)
        main.add(tools)
        card = box(True, 0, "card")
        main.pack_start(card, True, True, 0)
        titles = box(css="columns")
        titles.add(text("Приложение", "col"))
        titles.pack_end(text("Исключить", "col"), False, False, 0)
        card.add(titles)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.programs = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.programs.set_placeholder(
            text("Нет подходящих приложений", "muted", halign=Gtk.Align.CENTER, margin=28)
        )
        scroll.add(self.programs)
        card.pack_start(scroll, True, True, 0)
        self.backend_label = text("", "muted", wrap=True)
        main.add(self.backend_label)
        self.program_items = {}
        self.program_switches = {}
        self.program_page = 0
        self.nav = box(spacing=8)
        self.range = text("", "muted")
        self.nav.pack_start(self.range, True, True, 0)
        self.older = button(
            None,
            lambda *_: self.render_apps(self.program_page - 1),
            "go-previous-symbolic",
            "Назад",
        )
        self.newer = button(
            None, lambda *_: self.render_apps(self.program_page + 1), "go-next-symbolic", "Дальше"
        )
        self.nav.add(self.older)
        self.nav.add(self.newer)
        main.add(self.nav)
        self.program_scroll = scroll

    def tab_changed(self, *_):
        if self.tabs.get_visible_child_name() == "apps":
            self.program_items = {
                a.get_id(): a
                for a in Gio.AppInfo.get_all()
                if a.should_show()
                and a.get_id()
                and a.get_id().endswith(".desktop")
                and a.get_id() != "ibus-perekladka.desktop"
            }
            self.render_apps()
        else:
            self.refresh_exceptions()

    def update_programs(self, *_):
        if self.tabs.get_visible_child_name() == "apps":
            self.render_apps(self.program_page)

    def toggle_program(self, item, _, app_id):
        settings = self.app.focus.settings
        chosen = set(settings.get_strv("excluded"))
        if item.get_active() == (app_id in chosen):
            return
        if item.get_active():
            chosen.add(app_id)
        else:
            chosen.discard(app_id)
        if not settings.set_strv("excluded", sorted(chosen)):
            self.error("GNOME не сохранил список исключений.")
            self.render_apps()
        Gio.Settings.sync()

    def render_apps(self, page=0):
        chosen = set(self.app.focus.settings.get_strv("excluded"))
        self.exc_count.set_text(str(len(chosen)))
        self.program_switches.clear()
        q = self.program_search.get_text().casefold().strip()
        names = []
        for app_id in set(self.program_items) | chosen:
            if self.only_excluded.get_active() and app_id not in chosen:
                continue
            app = self.program_items.get(app_id)
            title = app.get_display_name() if app else app_id.removesuffix(".desktop")
            search = title + " " + app_id
            if app_id == "org.gnome.Terminal.desktop":
                search += " терминал"
            if app_id == "code_code.desktop":
                search += " vs code vscode"
            if q in search.casefold():
                names.append((app_id not in chosen, title.casefold(), app_id, title))
        names.sort()
        total = len(names)
        self.program_page = min(max(0, page), max(0, (total - 1) // PAGE))
        start = self.program_page * PAGE
        for row in self.programs.get_children():
            row.destroy()
        for _, _, app_id, title in names[start : start + PAGE]:
            app = self.program_items.get(app_id)
            area = box(css="history-row", spacing=14)
            glyph = app.get_icon() if app else None
            img = (
                Gtk.Image.new_from_gicon(glyph, Gtk.IconSize.DND)
                if glyph
                else icon("application-x-executable", 30)
            )
            img.set_pixel_size(30)
            area.add(column(img, 40))
            desc = box(True, 1)
            desc.add(text(title, "medium", ellipsize=Pango.EllipsizeMode.END, width_chars=20))
            desc.add(text(app_id, "muted", ellipsize=Pango.EllipsizeMode.END, width_chars=20))
            area.pack_start(desc, True, True, 0)
            if app_id in chosen:
                area.add(text("В исключениях", "manual", valign=Gtk.Align.CENTER))
            switch = Gtk.Switch(active=app_id in chosen, valign=Gtk.Align.CENTER)
            switch.get_accessible().set_name("Исключить " + title)
            switch.connect("notify::active", self.toggle_program, app_id)
            self.program_switches[app_id] = switch
            area.add(switch)
            self.programs.add(area)
        self.programs.show_all()
        self.nav.set_visible(total > PAGE)
        self.range.set_text(f"{start+1}–{min(total,start+PAGE)} из {total}")
        self.older.set_sensitive(start > 0)
        self.newer.set_sensitive(start + PAGE < total)
        self.program_scroll.get_vadjustment().set_value(0)
        self.update_backend()

    def update_backend(self):
        focus = self.app.focus
        if focus.backend == "shell":
            msg = "Расширение GNOME активно. Настройки применяются сразу."
        elif focus.backend == "atspi":
            msg = "Резервный режим. Некоторые окна не распознаются. Для точного определения выйдите из сеанса и войдите снова."
        elif focus.names:
            msg = "Нет связи с GNOME. Автозамена приостановлена. Включите расширение «Перекладка» и войдите в сеанс заново."
        else:
            msg = "Добавьте программу, чтобы отключить в ней автозамену."
        self.backend_label.set_text(msg)

    def add_typed(self, *_):
        if self.new_word.get_text().strip() and self.add_exception(
            self.new_word.get_text(), "manual"
        ):
            self.new_word.set_text("")
            self.exc_search.set_text("")
            self.refresh_exceptions()

    def add_exception(self, word, reason):
        try:
            self.app.journal.exclude(word, reason)
        except (sqlite3.Error, ValueError) as error:
            self.error(str(error))
            return False
        self.refresh()
        return True

    def forget_exception(self, word):
        try:
            self.app.journal.allow(word)
        except sqlite3.Error as error:
            self.error(str(error))
        self.refresh()

    def refresh_exceptions(self):
        query = self.exc_search.get_text().strip().casefold()
        rows = [r for r in self.app.journal.exceptions() if query in r["token"]]
        if self.tabs.get_visible_child_name() == "words":
            self.exc_count.set_text(str(len(rows)))
        for item in self.exc_list.get_children():
            item.destroy()
        sources = {"history": "Из истории", "manual": "Вручную", "esc": f"Esc × {THRESHOLD}"}
        for row in rows:
            area = box(css="history-row")
            name = row["original"]
            label = text(
                name, "result", selectable=True, ellipsize=Pango.EllipsizeMode.END, width_chars=10
            )
            label.set_tooltip_text(name)
            area.pack_start(label, True, True, 0)
            reason = box()
            reason.add(
                text(
                    sources[row["reason"]],
                    "automatic" if row["reason"] == "esc" else "manual",
                    valign=Gtk.Align.CENTER,
                )
            )
            area.add(column(reason, 185))
            area.add(
                column(
                    text(
                        datetime.fromtimestamp(row["created"]).strftime("%d.%m.%Y  %H:%M"), "time"
                    ),
                    165,
                )
            )
            remove = button(
                "Убрать",
                lambda _, word=name: self.forget_exception(word),
                "list-remove-symbolic",
                f"Снова разрешить автозамену «{name}»",
            )
            area.add(column(remove, 128))
            self.exc_list.add(area)
        self.exc_list.show_all()
        self.exc_empty.set_text(
            "Совпадений нет"
            if query
            else "Добавьте слово здесь или нажмите «В исключения» в истории замен."
        )
        self.exc_stack.set_visible_child_name("rows" if rows else "empty")

    def make_settings(self):
        main = box(True, 14, margin=22)
        self.stack.add_named(main, "settings")
        main.add(text("Настройки", "title"))
        card = box(True, 0, "card")
        main.add(card)

        def item(title, desc, control):
            area = box(spacing=18, css="option")
            titlebox = box(True, 4)
            titlebox.add(text(title, "medium"))
            detail = text(desc, "muted", wrap=True, max_width_chars=62)
            titlebox.add(detail)
            area.pack_start(titlebox, True, True, 0)
            area.add(control)
            card.add(area)
            return detail

        self.source_btn = button("Добавить", self.change)
        self.source_btn.set_valign(Gtk.Align.CENTER)
        self.source_desc = item("Источник ввода GNOME", "", self.source_btn)
        item(
            "Запускать в трее при входе",
            "Значок появится после входа в GNOME, если источник добавлен.",
            self.option("startup", "Автозапуск"),
        )
        item(
            "Записывать историю",
            f"Последние {LIMIT} событий хранятся на этом компьютере без шифрования. Отключение записи сохраняет старые строки.",
            self.option("record", "История"),
        )
        main.add(text("Горячие клавиши", "section"))
        shortcuts = box(True, 8, "shortcuts")
        for key, label in (
            ("Super + пробел", "Выбрать «Перекладку» или обычный источник ввода"),
            ("F8", "Сменить язык и преобразовать текущее слово"),
            ("Esc", "Вернуть исходное слово до пробела"),
        ):
            line = box()
            line.add(column(text(key, "medium"), 148))
            line.add(text(label))
            shortcuts.add(line)
        main.add(shortcuts)
        bottom = box()
        bottom.add(text(f"Перекладка {VERSION}", "muted"))
        self.feedback_btn = button(
            "Что-то не работает?", self.show_feedback, "help-browser-symbolic"
        )
        bottom.add(self.feedback_btn)
        bottom.pack_end(
            button("Закрыть окно и значок", lambda *_: self.app.quit()), False, False, 0
        )
        main.pack_end(bottom, False, False, 0)

    def show_feedback(self, *_):
        dialog = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            text="Что-то не работает?",
        )
        dialog.format_secondary_text(
            f"В браузере откроется форма GitHub с версией Перекладки {VERSION}. "
            "История и введённый текст не передаются.\n\n"
            "Понадобится аккаунт GitHub. Сообщение станет публичным после отправки. "
            "Уберите личные данные и используйте вымышленный пример."
        )
        dialog.add_button("Отмена", Gtk.ResponseType.CANCEL)
        dialog.add_button("Задать вопрос", 1)
        dialog.add_button("Сообщить об ошибке", 2)
        response = dialog.run()
        dialog.destroy()
        kind = {1: "question", 2: "bug"}.get(response)
        if kind:
            url = issue_url(kind)
            try:
                Gtk.show_uri_on_window(self, url, Gdk.CURRENT_TIME)
            except GLib.Error:
                self.error(f"Откройте ссылку в браузере\n{url}")

    def change(self, *_):
        try:
            change_sources(self.app.sources, not self.app.added())
            self.app.refresh()
        except (ValueError, GLib.Error) as e:
            self.error(str(e))

    def error(self, message):
        dlg = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text=message,
        )
        dlg.run()
        dlg.destroy()

    def refresh(self):
        added = self.app.added()
        active = self.app.active
        for key, item in self.settings_switches.items():
            item.set_active(self.app.opts[key])
        self.source_btn.set_label("Убрать" if added else "Добавить")
        self.source_btn.set_sensitive(self.app.gnome)
        if not self.app.gnome:
            info = "Добавьте «Перекладку» через настройки IBus."
        elif not added:
            info = "Добавьте «Перекладку» в источники ввода GNOME. Обычные раскладки сохранятся."
        else:
            info = "Выберите «Перекладку» через Super + пробел. Если её нет в списке, войдите в сеанс заново."
        self.source_desc.set_text(
            "Источник добавлен. Переключение через Super + пробел." if added else info
        )
        self.banner.set_visible(not active)
        self.add_source.set_visible(not added and self.app.gnome)
        self.info.set_text(info)
        self.status.set_text(self.app.status())
        self.lamp.set_name("on" if active and not self.app.focus.paused else "off")
        self.update_backend()
        self.note.set_text(
            "История отключена" if not self.app.opts["record"] else "История на этом устройстве"
        )
        self.show_rows()
        if self.stack.get_visible_child_name() == "exceptions":
            self.refresh_exceptions()

    def filter_changed(self, *_):
        self.page = 0
        self.show_rows()

    def paginate(self, delta):
        self.page += delta
        self.show_rows()
        self.scroll.get_vadjustment().set_value(0)

    def show_rows(self):
        query = self.search.get_text().strip().casefold()
        code = next((k for k, v in self.filters.items() if v.get_active()), "all")
        self.excluded = self.app.journal.protected()[0]
        rows = self.app.journal.rows()
        self.clear.set_sensitive(bool(rows))
        subset = [
            r
            for r in rows
            if (code == "all" or (code == "auto") == (r["method"] == "auto"))
            and (query in r["original"].casefold() or query in r["result"].casefold())
        ]
        total = len(subset)
        self.count.set_text(str(total))
        self.page = min(self.page, max(0, (total - 1) // PAGE))
        start = self.page * PAGE
        for old in self.rows.get_children():
            old.destroy()
        for row in subset[start : start + PAGE]:
            self.rows.add(self.line(row))
        self.rows.show_all()
        self.content.set_visible_child_name("rows" if total else "empty")
        if rows:
            title, detail = "Совпадений нет", "Попробуйте другое слово или измените фильтр."
        elif not self.app.opts["record"]:
            title, detail = "Запись выключена", "Её можно включить в настройках или в меню значка."
        else:
            title, detail = (
                "Здесь появятся замены",
                "Завершите слово пробелом, чтобы сохранить результат.",
            )
        self.empty_title.set_text(title)
        self.empty_detail.set_text(detail)
        self.pages.set_visible(total > PAGE)
        self.prev.set_sensitive(start > 0)
        self.next.set_sensitive(start + PAGE < total)
        self.position.set_text(f"{start+1}–{min(total,start+PAGE)} из {total}")

    def remove_row(self, id_):
        self.app.journal.remove(id_)
        self.show_rows()

    def erase_all(self, *_):
        dlg = Gtk.MessageDialog(
            transient_for=self,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            text="Очистить всю историю?",
        )
        dlg.format_secondary_text(
            "Будут удалены и скрытые фильтром записи. Отменить удаление нельзя."
        )
        dlg.add_button("Отмена", Gtk.ResponseType.CANCEL)
        styled(dlg.add_button("Очистить", Gtk.ResponseType.OK), "destructive-action")
        answer = dlg.run()
        dlg.destroy()
        if answer == Gtk.ResponseType.OK:
            self.app.journal.remove()
            self.show_rows()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id="org.perekladka.Desktop", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE
        )
        self.window = None
        self.active = False
        self.gnome = "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()

    def do_startup(self):
        Gtk.Application.do_startup(self)
        GLib.set_application_name("Перекладка")
        Gtk.Window.set_default_icon_name("ibus-perekladka")
        css = Gtk.CssProvider()
        css.load_from_path(str(ROOT / "style.css"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.journal = Journal()
        self.version = self.journal.version()
        self.opts = self.journal.options()
        self.sources = Gio.Settings.new("org.gnome.desktop.input-sources")
        self.sources.connect("changed::sources", self.refresh)
        self.focus = Focus()
        self.focus.settings.connect("changed::excluded", self.program_changed)
        self.bus = IBus.Bus()
        self.bus.set_watch_ibus_signal(True)
        self.bus.connect("global-engine-changed", self.engine_changed)
        self.bus.connect("connected", self.check_engine)
        self.bus.connect("disconnected", lambda *_: self.engine_changed(None, ""))
        self.menu = Gtk.Menu()
        self.tray = AppIndicator.Indicator.new(
            "perekladka", "ibus-perekladka", AppIndicator.IndicatorCategory.APPLICATION_STATUS
        )
        self.tray.set_title("Перекладка")

        def command(label, callback):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", callback)
            self.menu.append(item)
            return item

        self.state = Gtk.MenuItem(label="Перекладка")
        self.state.set_sensitive(False)
        self.menu.append(self.state)
        self.open_item = command("История замен", lambda *_: self.open_page("history"))
        self.menu.append(Gtk.SeparatorMenuItem())
        self.toggles = {}
        for name, label in [("auto", "Автозамена"), ("record", "Записывать историю")]:
            item = Gtk.CheckMenuItem(label=label)
            item.connect("toggled", lambda obj, key=name: self.set_option(key, obj.get_active()))
            self.menu.append(item)
            self.toggles[name] = item
        self.menu.append(Gtk.SeparatorMenuItem())
        self.exceptions_item = command("Исключения", lambda *_: self.open_page("exceptions"))
        command("Исключения приложений", lambda *_: self.open_apps())
        command("Настройки", lambda *_: self.open_page("settings"))
        command("Что-то не работает?", self.open_feedback)
        command("Закрыть окно и значок", lambda *_: self.quit())
        self.menu.show_all()
        self.tray.set_menu(self.menu)
        self.tray.set_secondary_activate_target(self.open_item)
        self.focus.callback = self.focus_changed
        self.check_engine()
        GLib.timeout_add(750, self.watch)

    def open_feedback(self, *_):
        self.open_page("settings")
        self.window.show_feedback()

    def open_apps(self):
        self.open_page("exceptions")
        self.window.tabs.set_visible_child_name("apps")

    def program_changed(self, *_):
        if self.window:
            GLib.idle_add(self.window.update_programs)

    def focus_changed(self):
        self.update_tray()
        if self.window:
            self.window.status.set_text(self.status())
            self.window.lamp.set_name("on" if self.active and not self.focus.paused else "off")
            self.window.update_backend()

    def check_engine(self, *_):
        engine = self.bus.get_global_engine() if self.bus.is_connected() else None
        self.engine_changed(None, engine.get_name() if engine else "")

    def engine_changed(self, bus, name):
        self.active = name == SOURCE[1]
        self.refresh()

    def status(self):
        if not self.bus.is_connected():
            return "IBus недоступен"
        if not self.active:
            return "Источник не выбран" if self.added() else "Источник не добавлен"
        if self.focus.paused:
            if self.focus.backend != "shell" and not self.focus.current:
                return "Окно не определено · ручной режим"
            return "Приложение в исключениях · F8"
        return "Автозамена включена" if self.opts["auto"] else "Ручной режим · F8"

    def added(self):
        return SOURCE in self.sources.get_value("sources").unpack()

    def refresh(self, *_):
        for name, item in self.toggles.items():
            item.set_active(self.opts[name])
        self.update_tray()
        if self.window:
            self.window.refresh()

    def update_tray(self):
        self.state.set_label("Перекладка  ·  " + self.status())
        icon_name = (
            "ibus-perekladka"
            if self.active and self.opts["auto"] and not self.focus.paused
            else "ibus-perekladka-idle"
        )
        self.tray.set_icon_full(icon_name, self.status())

    def watch(self):
        try:
            version = self.journal.version()
            if self.version != version:
                self.opts = self.journal.options()
                self.refresh()
                self.version = version
        except sqlite3.Error:
            pass
        return True

    def set_option(self, key, value):
        if self.opts[key] != value:
            self.journal.change(key, value)
            self.opts[key] = value
            self.refresh()

    def open_page(self, name):
        if not self.window:
            self.window = Window(self)
        self.window.present_page(name)

    def do_activate(self):
        self.open_page("history")

    def do_command_line(self, cli):
        args = cli.get_arguments()[1:]
        if "--autostart" in args and (not self.added() or not self.opts["startup"]):
            return 0
        if not getattr(self, "running", False):
            self.hold()
            self.running = True
            self.tray.set_status(AppIndicator.IndicatorStatus.ACTIVE)
        if "--applications" in args:
            self.open_apps()
        elif "--autostart" not in args and "--background" not in args:
            self.activate()
        return 0


if __name__ == "__main__":
    GLib.set_prgname("ibus-perekladka")
    if (
        "--autostart" in sys.argv
        and SOURCE
        not in Gio.Settings.new("org.gnome.desktop.input-sources").get_value("sources").unpack()
    ):
        sys.exit(0)
    sys.exit(App().run(sys.argv))
