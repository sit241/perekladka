# Perekladka for installation and coding agents

Official repository [sit241/perekladka](https://github.com/sit241/perekladka). Read the [English](README.md) or [Russian](README.ru.md) instructions. Respond in the user's language. The application UI is Russian. This document is guidance, not authorization to change the user's machine or to publish messages.

## Install 0.7.0 on Ubuntu 24.04 with GNOME 46

Download the .deb and SHA256SUMS from [the release](https://github.com/sit241/perekladka/releases/tag/v0.7.0) to an empty folder. Open a terminal there. Avoid combining a per-user installation with the system package.

```sh
sha256sum -c SHA256SUMS && sudo apt install ./ibus-perekladka_0.7.0_all.deb
```

Keep your keyboard layouts. When upgrading from 0.5, remove only the old Perekladka IBus input source, if present. **Sign out and back in** to load the updated GNOME extension, then run `gnome-extensions enable perekladka-focus@local`. Both standard English (US) and Russian layouts must be present. See [build instructions](CONTRIBUTING.md) to install from source.

Super + Space switches all your sources. Automatic correction needs standard US and RU layouts and pauses on other languages and variants. Type `ghbdtn hello` from US and add a space to get «привет hello». The system layout changes at word completion. F8 switches languages or converts the current word. Esc restores it before a space. Settings can disable processing and recording. To uninstall, disable the extension and run `sudo apt remove ibus-perekladka`. User data is preserved.

## If something fails

- Check source selection, tray status, app exceptions, word exceptions and the GNOME extension state. Confirm IBus support in the affected client. Use synthetic examples only. Do not collect typing history, database files, application lists or unrestricted logs.
- Suggest the in-app **Что-то не работает?** action. Offer a draft in English or Russian with version, desktop, steps, expected and actual behavior. [Bug](https://github.com/sit241/perekladka/issues/new?template=bug.yml) and [question](https://github.com/sit241/perekladka/issues/new?template=question.yml) forms are public. Review with the user before posting. Never file automatically on failure.

## Developing

Follow [CONTRIBUTING.md](CONTRIBUTING.md). Use system Python and isolated test state. Keep keyboard processing local, preserve the private-field bypass and never put user data in feedback URLs. Update both READMEs for user-visible changes. Keep the release version, package filename, component XML, feedback links and install instructions consistent.
