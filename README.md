# Perekladka — a Punto Switcher alternative for Linux

**[По-русски · Перекладка для Linux](README.ru.md)** · [Download for Ubuntu](https://github.com/sit241/perekladka/releases/latest) · [Report a bug](https://github.com/sit241/perekladka/issues/new?template=bug.yml) · [Ask a question](https://github.com/sit241/perekladka/issues/new?template=question.yml)

Perekladka is an open-source keyboard layout switcher for people who type in Russian and English. Start typing `ghbdtn` on a US keyboard and Perekladka turns it into **привет**. It switches the language for the next word too. The reverse works as well, so `руддщ` becomes **hello**.

Built for **Ubuntu 24.04, GNOME 46, Wayland and IBus**. The app interface is in Russian. The instructions below include the button names. Independent project, unaffiliated with Yandex.

![Perekladka showing example corrections, manual changes and word exceptions](docs/history.png)

## Why I built Perekladka

I'm a programmer. I spent years working on Windows with Punto Switcher. Eventually I stopped checking the little language indicator. I could finish a line of code and start replying to a colleague in Russian without thinking about the keyboard layout.

As my career progressed, I moved to Linux. One of the things I missed most came down to six letters — `ghbdtn`. On Windows, by the time I finished typing them, I would already see **привет**. On Linux I was back to deleting the word, switching layouts and typing it again.

I went looking for Punto Switcher for Linux and couldn't find an alternative that worked the way I wanted. So I built one. I wanted help when writing messages and a way to leave my terminal and code editor alone. If you've made a similar move, I hope Perekladka makes it a little easier.

## Install in three steps

1. Download [ibus-perekladka_0.5.0_all.deb](https://github.com/sit241/perekladka/releases/download/v0.5.0/ibus-perekladka_0.5.0_all.deb) and [SHA256SUMS](https://github.com/sit241/perekladka/releases/download/v0.5.0/SHA256SUMS) into the same empty folder. Open a terminal there. APT installs IBus, GTK bindings and Hunspell dictionaries. Stop if verification fails.

   ```sh
   sha256sum -c SHA256SUMS && sudo apt install ./ibus-perekladka_0.5.0_all.deb
   ```

2. Open **Перекладка** from Applications and click **Добавить** (Add). Keep your existing keyboard sources. Save your work, sign out of GNOME and sign back in to load the new input method.
3. Press **Super + Space** and choose **Перекладка (RU ↔ EN)**. Starting in EN, type `ghbdtn hello` followed by a space in the **Проверка** field. You should see **привет hello**. Type the keys individually. Pasted text is left alone.

For **application exceptions**, enable the bundled GNOME 46 extension once after signing back in.

```sh
gnome-extensions enable perekladka-focus@local
```

Go to **Исключения → Приложения** and select apps such as Terminal or VS Code. No apps are excluded by default. In an excluded app the icon turns grey, automatic correction, history and learning pause, and F8 changes future input only. Without the extension, window detection via AT-SPI is less reliable. If an unknown window triggers a pause, switch to another window and check the tray status.

## Everyday use

| Action | How |
| --- | --- |
| Switch language and convert the current word | **F8** |
| Restore the original word before a space | **Esc** |
| Leave a word alone in the future | Click **В исключения** on a history row. Four Esc reversals of the same word also add it when learning is on. |
| Search or clear history | **Ctrl + F** or **Очистить** on **История замен** |
| Pause automatic changes | Turn off **Автозамена**. Select a regular source with **Super + Space** to bypass Perekladka entirely. |

The blue tray icon means automatic correction is active. Closing the window hides it. Closing the tray does not stop the IBus engine. [View settings](docs/settings.png).

## What stays on your computer

The engine compares both layouts using local Hunspell dictionaries. There is no telemetry, cloud spell-checking or clipboard monitoring. The GNOME extension sends a pause flag over the session bus. The fallback checks application names and executable names on window changes.

**History and learning are on by default.** Up to 500 completed changes and your word exceptions are stored unencrypted in `~/.local/state/perekladka/history.sqlite3` (or under `$XDG_STATE_HOME`). Disable recording in **Настройки → Записывать историю** and use **Очистить** to remove previous entries. Learning is independent. Turning it off under **Исключения → Слова** clears pending counts but keeps existing exceptions. App IDs are in GSettings.

Fields marked private, password or PIN are skipped. Some apps fail to mark sensitive input. Use a regular keyboard source for secrets. Do not share your database or real typing history in issues.

## Troubleshooting and updates

- **No correction?** Run `ibus engine` while the source is selected. Expect `perekladka`. Check the tray status, automatic mode, word exceptions and app exceptions. If the source is missing, sign back in and check `ibus list-engine | grep perekladka`.
- **No icon?** Enable Ubuntu AppIndicators or launch **Перекладка** again. The tray and IBus run separately.
- **Unexpected changes?** Short words, names and technical terms are ambiguous. Only the current word can be corrected. Some clients intercept F8 or lack IBus support. In clients using preedit, finish the word before leaving the field. Other desktops and GNOME versions are untested.
- **Update** with the newer package from [Releases](https://github.com/sit241/perekladka/releases), then sign back in. These standalone packages have no automatic update service.
- **Remove** by selecting a regular layout, opening **Настройки → Убрать**, then choosing **Закрыть окно и значок**. Disable the extension if enabled and remove the package. User data is preserved.

```sh
gnome-extensions disable perekladka-focus@local
sudo apt remove ibus-perekladka
```

## Feedback and source

In Settings or the tray, **Что-то не работает?** opens a choice between a [bug report](https://github.com/sit241/perekladka/issues/new?template=bug.yml) and a [question or idea](https://github.com/sit241/perekladka/issues/new?template=question.yml). Only the form choice and app version go in the link. Review your public post before submitting on GitHub. English and Russian are both welcome.

[Build, test and contribute](CONTRIBUTING.md) · [AI installation guide](AGENTS.md) · [Source map](CONTRIBUTING.md#source-map) · [MIT license](LICENSE)

To see public package download counts by release, run `python3 tools/downloads.py` from a checkout. It queries GitHub only when you run it. Repeat downloads count and actual installations are unknown.
