# Perekladka — a Punto Switcher alternative for Linux

**[По-русски · Перекладка для Linux](README.ru.md)** · [Published releases](https://github.com/sit241/perekladka/releases/latest) · [Report a bug](https://github.com/sit241/perekladka/issues/new?template=bug.yml) · [Ask a question](https://github.com/sit241/perekladka/issues/new?template=question.yml)

Perekladka is an open-source keyboard layout switcher for people who type in Russian and English. Start typing `ghbdtn` on a US keyboard and Perekladka turns it into **привет**. It switches the language for the next word too. The reverse works as well, so `руддщ` becomes **hello**.

Built for **Ubuntu 24.04, GNOME 46, Wayland and IBus**. The app interface is in Russian. The instructions below include the button names. Independent project, unaffiliated with Yandex.

![Perekladka showing example corrections, manual changes and word exceptions](docs/history.png)

## Why I built Perekladka

I'm a programmer. I spent years working on Windows with Punto Switcher. Eventually I stopped checking the little language indicator. I could finish a line of code and start replying to a colleague in Russian without thinking about the keyboard layout.

As my career progressed, I moved to Linux. One of the things I missed most came down to six letters — `ghbdtn`. On Windows, by the time I finished typing them, I would already see **привет**. On Linux I was back to deleting the word, switching layouts and typing it again.

I went looking for Punto Switcher for Linux and couldn't find an alternative that worked the way I wanted. So I built one. I wanted help when writing messages and a way to leave my terminal and code editor alone. If you've made a similar move, I hope Perekladka makes it a little easier.

## Install 0.7.0 on Ubuntu 24.04 with GNOME 46

Download the .deb and SHA256SUMS from [the release](https://github.com/sit241/perekladka/releases/tag/v0.7.0) to an empty folder. Open a terminal there. Avoid combining a per-user installation with the system package.

```sh
sha256sum -c SHA256SUMS && sudo apt install ./ibus-perekladka_0.7.0_all.deb
```

Keep your keyboard layouts. When upgrading from 0.5, remove only the old Perekladka IBus input source, if present. **Sign out and back in** to load the updated GNOME extension, then run `gnome-extensions enable perekladka-focus@local`. Both standard English (US) and Russian layouts must be present. See [build instructions](CONTRIBUTING.md) to install from source.

Super + Space switches all your sources. Automatic correction needs standard US and RU layouts and pauses on other languages and variants. Type `ghbdtn hello` from US and add a space to get «привет hello». The system layout changes at word completion. F8 switches languages or converts the current word. Esc restores it before a space. Settings can disable processing and recording. To uninstall, disable the extension and run `sudo apt remove ibus-perekladka`. User data is preserved.

All text fields that send keystrokes through IBus use the same algorithm. Letters appear immediately. Perekladka keeps the current word in memory without requesting text from the editor. It sends Backspace for the changed part and inserts the correction. The same word rules apply in links and identifiers. To keep a word unchanged, add its original spelling to your exceptions. History and learning are disabled for fields marked as URLs or email addresses.

A mouse press, keyboard navigation, Ctrl shortcut, manual deletion or focus change clears the buffer. A pause of 0.5 seconds prevents erasure of the earlier prefix. Each replacement removes at most 12 characters. If an app silently moves the caret or edits text, a correction can affect unintended text. Use app exclusions in that case.

## What stays on your computer

The engine compares both layouts using local Hunspell dictionaries. There is no telemetry, cloud spell-checking or clipboard monitoring. The GNOME extension reports pause and layout state over the session bus. Mouse presses trigger a reset signal without coordinates or button numbers. The fallback checks application names and executable names on window changes.

**History and learning are on by default.** Up to 500 completed changes and your word exceptions are stored unencrypted in `~/.local/state/perekladka/history.sqlite3` (or under `$XDG_STATE_HOME`). Disable recording in **Настройки → Записывать историю** and use **Очистить** to remove previous entries. Learning is independent. Turning it off under **Исключения → Слова** clears pending counts but keeps existing exceptions. App IDs are in GSettings.

Fields marked private, password or PIN are skipped. Some apps fail to mark sensitive input. Disable processing for secrets. Do not share your database or real typing history in issues.

## Feedback and source

In Settings or the tray, **Что-то не работает?** opens a choice between a [bug report](https://github.com/sit241/perekladka/issues/new?template=bug.yml) and a [question or idea](https://github.com/sit241/perekladka/issues/new?template=question.yml). Only the form choice and app version go in the link. Review your public post before submitting on GitHub. English and Russian are both welcome.

[Build, test and contribute](CONTRIBUTING.md) · [AI installation guide](AGENTS.md) · [Source map](CONTRIBUTING.md#source-map) · [MIT license](LICENSE)

To see public package download counts by release, run `python3 tools/downloads.py` from a checkout. It queries GitHub only when you run it. Repeat downloads count and actual installations are unknown.
