import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const IFACE = 'org.perekladka.Focus1';
const XML = `<node><interface name="${IFACE}">
    <property name="Paused" type="b" access="read"/>
</interface></node>`;

function norm(value) {
    return (value ?? '').toLowerCase().replace(/\.desktop$/, '');
}

// All matching stays in GNOME Shell. Only a boolean leaves the extension.
export default class PerekladkaFocus extends Extension {
    enable() {
        this._tracker = Shell.WindowTracker.get_default();
        this._settings = this.getSettings();
        this._paused = false;
        this._export = Gio.DBusExportedObject.wrapJSObject(XML, this);
        this._export.export(Gio.DBus.session, '/org/perekladka/Focus1');
        this._settingsId = this._settings.connect('changed::excluded', () => this._reload());
        this._windowId = global.display.connect('notify::focus-window', () => this._refresh());
        this._appId = this._tracker.connect('notify::focus-app', () => this._refresh());
        this._reload();
        this._owner = Gio.bus_own_name_on_connection(Gio.DBus.session, IFACE,
            Gio.BusNameOwnerFlags.NONE, null, null);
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
        global.display.disconnect(this._windowId);
        this._tracker.disconnect(this._appId);
        this._settings.disconnect(this._settingsId);
        Gio.bus_unown_name(this._owner);
        this._export.unexport();
        this._settings = this._tracker = this._ids = this._export = null;
    }
}
