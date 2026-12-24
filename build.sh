#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 022
dest="${1:-.}"
mkdir -p "$dest"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
chmod 755 "$stage"
mkdir -p "$stage/DEBIAN" "$stage/usr/share/ibus-perekladka"
cat >"$stage/DEBIAN/control" <<'EOF'
Package: ibus-perekladka
Version: 0.6.1
Architecture: all
Homepage: https://github.com/sit241/perekladka
Section: utils
Priority: optional
Maintainer: Perekladka contributors <99269505+sit241@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1, gir1.2-ibus-1.0, ibus (>= 1.5.27), python3-ibus-1.0, gsettings-desktop-schemas, libhunspell-1.7-0, hunspell-en-us, hunspell-ru
Recommends: gnome-shell-extension-appindicator, gir1.2-atspi-2.0
Description: Automatic Russian and English keyboard layout correction for IBus
 Checks words locally with Hunspell, corrects the current word and
 provides a GNOME tray indicator and searchable local history.
EOF
install -m 644 engine.py feedback.py appfocus.py layout.py journal.py setup_ui.py style.css mark.svg "$stage/usr/share/ibus-perekladka/"
ext="$stage/usr/share/gnome-shell/extensions/perekladka-focus@local"
mkdir -p "$ext/schemas"
install -m 644 extension/extension.js extension/metadata.json "$ext/"
install -m 644 extension/schemas/*.xml "$ext/schemas/"
glib-compile-schemas --strict "$ext/schemas"
ln -s ../gnome-shell/extensions/perekladka-focus@local "$stage/usr/share/ibus-perekladka/extension"
install -Dm644 perekladka.xml "$stage/usr/share/ibus/component/perekladka.xml"
install -Dm644 ibus-perekladka.desktop "$stage/usr/share/applications/ibus-perekladka.desktop"
install -Dm644 ibus-perekladka.svg "$stage/usr/share/icons/hicolor/scalable/apps/ibus-perekladka.svg"
install -Dm644 ibus-perekladka-idle.svg "$stage/usr/share/icons/hicolor/scalable/apps/ibus-perekladka-idle.svg"
install -Dm644 autostart.desktop "$stage/etc/xdg/autostart/ibus-perekladka.desktop"
install -Dm644 LICENSE "$stage/usr/share/doc/ibus-perekladka/copyright"
install -Dm644 README.md "$stage/usr/share/doc/ibus-perekladka/README.md"
install -Dm644 README.ru.md "$stage/usr/share/doc/ibus-perekladka/README.ru.md"
install -Dm644 docs/guide.ru.md "$stage/usr/share/doc/ibus-perekladka/docs/guide.ru.md"
dpkg-deb --root-owner-group --build "$stage" "$dest/ibus-perekladka_0.6.1_all.deb"
