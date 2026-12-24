import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

import {getInputSourceManager} from 'resource:///org/gnome/shell/ui/status/keyboard.js';
import {getIBusManager} from 'resource:///org/gnome/shell/misc/ibusManager.js';

const IFACE = 'org.perekladka.Focus1';
const XML = `<node><interface name="${IFACE}">
    <property name="Layout" type="s" access="read"/>
    <method name="Switch"><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
    <property name="PointerReset" type="b" access="read"/>
    <signal name="ResetWord"/>
    <property name="Paused" type="b" access="read"/>
</interface></node>`;

function norm(value) {
    return (value ?? '').toLowerCase().replace(/\.desktop$/, '');
}

// Window identity stays in Shell. The reset signal carries no coordinates or button data.
export default class PerekladkaFocus extends Extension {
    enable() {
        this._tracker = Shell.WindowTracker.get_default();
        this._settings = this.getSettings();
        this._paused = false;
        this._export = Gio.DBusExportedObject.wrapJSObject(XML, this);
        // A press can move the caret without changing the focused window.
        this._pressId = global.stage.connect('captured-event', (_stage, event) => {
            this._checkPress(event);
            return Clutter.EVENT_PROPAGATE;
        });
        // Mutter routes client events directly to Wayland windows, bypassing
        // stage capture. Their user-time notification runs during the press.
        this._windows = new Map();
        this._createdId = global.display.connect('window-created',
            (_display, win) => this._watch(win));
        for (const actor of global.get_window_actors())
            this._watch(actor.meta_window);
        this._export.export(Gio.DBus.session, '/org/perekladka/Focus1');
        this._settingsId = this._settings.connect('changed::excluded', () => this._reload());
        this._windowId = global.display.connect('notify::focus-window', () => this._refresh());
        this._appId = this._tracker.connect('notify::focus-app', () => this._refresh());
        this._sources = getInputSourceManager();
        this._ibus = getIBusManager();
        this._layout = '';
        // GNOME 46 calls setEngine immediately before assigning currentSource.
        // Resolve its XKB pass-through request once the synchronous switch ends.
        this._injections = new InjectionManager();
        const ext = this;
        this._injections.overrideMethod(this._ibus, 'setEngine', original =>
            function (id, callback) {
                if (id !== 'xkb:us::eng' || !ext._settings?.get_boolean('native'))
                    return original.call(this, id, callback);
                return Promise.resolve().then(() => {
                    const active = ext._settings && ext._sources.currentSource?.type === 'xkb';
                    if (ext._settings && !active) {
                        callback?.();
                        return;
                    }
                    return original.call(this, active && ext._layout ? 'perekladka' : id, callback);
                });
            });
        this._sourceId = this._sources.connect('current-source-changed', () => this._sync(false));
        this._readyId = this._ibus.connect('ready', () => this._sync(false));
        this._nativeId = this._settings.connect('changed::native', () => this._sync());
        this._sync();
        this._reload();
        this._owner = Gio.bus_own_name_on_connection(Gio.DBus.session, IFACE,
            Gio.BusNameOwnerFlags.NONE, null, null);
    }

    get Layout() {
        return this._layout;
    }

    _pair() {
        const all = Object.values(this._sources.inputSources ?? {});
        if (!this._settings.get_boolean('native') ||
            all.some(s => s.type === 'ibus' && s.id === 'perekladka'))
            return [];
        const pair = all.filter(s => s.type === 'xkb' && ['us', 'ru'].includes(s.id));
        return new Set(pair.map(s => s.id)).size === 2 ? pair : [];
    }

    _sync(apply = true) {
        const current = this._sources.currentSource;
        const id = this._pair().includes(current) && this._ibus.getEngineDesc('perekladka')
            ? current.id : '';
        const previous = this._layout;
        this._layout = id;
        if (previous !== id)
            this._export.emit_property_changed('Layout', new GLib.Variant('s', id));
        // GNOME first selects its pass-through engine for every XKB layout.
        // Leave that selection untouched for variants and unrelated languages.
        if (!apply)
            return;
        if (id)
            this._ibus.setEngine('perekladka');
        else if (previous && current?.type === 'xkb')
            this._ibus.setEngine('xkb:us::eng');
    }

    Switch(from, to) {
        const current = this._sources.currentSource;
        if (!this._layout || this._layout !== from || current?.id !== from || from === to)
            return;
        this._pair().find(s => s.id === to)?.activate(true);
    }

    _checkPress(event) {
        if (this._layout && event?.type() === Clutter.EventType.BUTTON_PRESS)
            this._export.emit_signal('ResetWord', null);
    }

    _watch(win) {
        if (!win || this._windows.has(win))
            return;
        const timeId = win.connect('notify::user-time',
            () => this._checkPress(Clutter.get_current_event()));
        const endId = win.connect('unmanaged', () => this._unwatch(win));
        this._windows.set(win, [timeId, endId]);
    }

    _unwatch(win) {
        for (const id of this._windows.get(win))
            win.disconnect(id);
        this._windows.delete(win);
    }

    get PointerReset() {
        return Boolean(this._pressId);
    }

    get Paused() {
        return this._paused;
    }

    _reload() {
        this._ids = new Set();
        for (const id of this._settings.get_strv('excluded')) {
            this._ids.add(norm(id));
            const desktop = Gio.DesktopAppInfo.new(id);
            const wm = desktop?.get_startup_wm_class();
            if (wm)
                this._ids.add(norm(wm));
            const snap = desktop?.get_string('X-SnapInstanceName');
            if (snap)
                this._ids.add(norm(snap));
            if (id === 'code_code.desktop')
                this._ids.add('code');
            if (id === 'org.gnome.Terminal.desktop')
                this._ids.add('gnome-terminal-server');
        }
        this._refresh();
    }

    _refresh() {
        const win = global.display.focus_window;
        const app = win ? this._tracker.get_window_app(win) : null;
        const pause = this._ids.size > 0 && (!win ||
            [app?.get_id(), win.get_gtk_application_id(), win.get_wm_class(),
                win.get_wm_class_instance()].some(value => this._ids.has(norm(value))));
        if (pause !== this._paused) {
            this._paused = pause;
            this._export.emit_property_changed('Paused', new GLib.Variant('b', pause));
        }
    }

    disable() {
        global.display.disconnect(this._createdId);
        for (const win of this._windows.keys())
            this._unwatch(win);
        global.stage.disconnect(this._pressId);
        this._pressId = 0;
        this._injections.clear();
        this._sources.disconnect(this._sourceId);
        this._ibus.disconnect(this._readyId);
        this._settings.disconnect(this._nativeId);
        if (this._layout && this._sources.currentSource?.type === 'xkb')
            this._ibus.setEngine('xkb:us::eng');
        global.display.disconnect(this._windowId);
        this._tracker.disconnect(this._appId);
        this._settings.disconnect(this._settingsId);
        Gio.bus_unown_name(this._owner);
        this._export.unexport();
        this._settings = this._tracker = this._ids = this._export = null;
    }
}
