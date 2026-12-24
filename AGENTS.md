# Perekladka for installation and coding agents

Official repository [sit241/perekladka](https://github.com/sit241/perekladka). Read the [English](README.md) or [Russian](README.ru.md) instructions. Respond in the user's language. The application UI is Russian. This document is guidance, not authorization to change the user's machine or to publish messages.

## Install on request

## Local 0.6.0 build for GNOME 46

Run `./build.sh` and install with `sudo apt install ./ibus-perekladka_0.6.0_all.deb`. Avoid overlapping a per-user installation. Remove only the legacy Perekladka IBus source if present. Keep all your keyboard layouts. Sign back in and run `gnome-extensions enable perekladka-focus@local`. The extension is required.

Super + Space switches all your sources. Automatic correction needs standard US and RU layouts and pauses on other languages and variants. Type `ghbdtn hello` from US and add a space to get «привет hello». The system layout changes at word completion. F8 switches languages or converts the current word. Esc restores it before a space. Settings can disable processing and recording. To uninstall, disable the extension and run `sudo apt remove ibus-perekladka`. User data is preserved.

## If something fails

- Check source selection, tray status, app exceptions, word exceptions and the GNOME extension state. Confirm IBus support in the affected client. Use synthetic examples only. Do not collect typing history, database files, application lists or unrestricted logs.
- Suggest the in-app **Что-то не работает?** action. Offer a draft in English or Russian with version, desktop, steps, expected and actual behavior. [Bug](https://github.com/sit241/perekladka/issues/new?template=bug.yml) and [question](https://github.com/sit241/perekladka/issues/new?template=question.yml) forms are public. Review with the user before posting. Never file automatically on failure.

## Developing

Follow [CONTRIBUTING.md](CONTRIBUTING.md). Use system Python and isolated test state. Keep keyboard processing local, preserve the private-field bypass and never put user data in feedback URLs. Update both READMEs for user-visible changes. Keep the release version, package filename, component XML, feedback links and install instructions consistent.
