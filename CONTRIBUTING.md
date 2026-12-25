# Contributing · Участие в проекте

Questions, reproducible bugs, dictionary examples and patches are welcome in English or Russian. Use [Issues](https://github.com/sit241/perekladka/issues/new/choose) for support. Send code changes in a pull request with a short explanation, tests and a synthetic example. Never attach personal history or secrets.

Можно писать по-русски. Для вопросов и ошибок откройте [обращение](https://github.com/sit241/perekladka/issues/new/choose). Для исправления кода сделайте форк, создайте отдельную ветку, приложите тест и опишите проверку в pull request. Используйте придуманные примеры, без личных данных.

## Build and test · Сборка и тестирование

Run on Ubuntu 24.04. Use system Python for PyGObject. Команды для Ubuntu 24.04 с системным Python.

```sh
sudo apt install git dpkg libglib2.0-bin python3 python3-gi gir1.2-gtk-3.0 \
  gir1.2-ayatanaappindicator3-0.1 gir1.2-ibus-1.0 ibus python3-ibus-1.0 \
  gsettings-desktop-schemas libhunspell-1.7-0 hunspell-en-us hunspell-ru gir1.2-atspi-2.0
git clone https://github.com/sit241/perekladka.git
cd perekladka
glib-compile-schemas --strict extension/schemas
/usr/bin/python3 -B -m unittest discover -s tests -v
./build.sh
dpkg-deb --info ./ibus-perekladka_*_all.deb
```

For a local installation, use `sudo apt install ./ibus-perekladka_0.7.0_all.deb` and follow the README. CI builds the package and runs tests against its installed files. Test GUI changes separately in a disposable GNOME session. Check both directions, F8, Esc, app exceptions, resuming after focus changes, feedback cancellation and the two form links without posting an issue.

Для установки локальной сборки выполните `sudo apt install ./ibus-perekladka_0.7.0_all.deb` и продолжите по инструкции в README. Изменения интерфейса проверяйте в отдельном сеансе GNOME. Проверьте обе раскладки, F8, Esc, исключения, возврат из исключённого окна и формы обратной связи без публикации обращения.

## Source map

| File | Responsibility / Назначение |
| --- | --- |
| [layout.py](layout.py) | US ↔ ЙЦУКЕН mapping, dictionaries and word decisions / Раскладки, словари и распознавание |
| [engine.py](engine.py) | IBus integration, editing and private-field checks / Ввод, исправления и защита полей |
| [journal.py](journal.py) | SQLite storage, history limit, word exceptions / История и исключения слов |
| [appfocus.py](appfocus.py), [extension](extension/) | Application matching, GNOME pause and mouse reset signals and fallback / Определение приложения |
| [setup_ui.py](setup_ui.py), [style.css](style.css) | GTK window and tray / Окно и трей |
| [feedback.py](feedback.py), [forms](.github/ISSUE_TEMPLATE/) | Fixed public links and templates / Ссылки и шаблоны |
| [build.sh](build.sh), [tests](tests/) | Packaging and tests / Сборка пакета и тесты |
| [tools/downloads.py](tools/downloads.py) | Optional GitHub counts, outside the installed app / Статистика скачиваний вне приложения |

The project is licensed under [MIT](LICENSE). Dictionaries and libraries come from the distribution and keep their own licenses.
