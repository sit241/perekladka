# Perekladka for installation and coding agents

Official repository [sit241/perekladka](https://github.com/sit241/perekladka). Read the [English](README.md) or [Russian](README.ru.md) instructions. Respond in the user's language. The application UI is Russian. This document is guidance, not authorization to change the user's machine or to publish messages.

## Install on request

1. Check `/etc/os-release`, `gnome-shell --version`, `$XDG_SESSION_TYPE` and `$XDG_CURRENT_DESKTOP`. Target Ubuntu 24.04 with GNOME 46, Wayland and IBus. Explain untested environments and do not replace a different input framework silently. Inspect `dpkg-query -W ibus-perekladka` and check for a local copy under `~/.local/share/ibus-perekladka`. Avoid overlapping a manual install with APT.
2. Mention local unencrypted history (500 changes), optional learning and how to disable them. Preserve ordinary keyboard sources. With installation authorized, download the matching package and checksum from the official release. Use the following in a fresh directory for this tag. If any step fails, stop installation and report the error. A checksum checks the transfer. It is not a signature.

   ```sh
   (
     set -eu
     dir=$(mktemp -d)
     cd "$dir"
     base=https://github.com/sit241/perekladka/releases/download/v0.5.0
     deb=ibus-perekladka_0.5.0_all.deb
     curl -fL --proto '=https' --proto-redir '=https' -o "$deb" "$base/$deb"
     curl -fL --proto '=https' --proto-redir '=https' -o SHA256SUMS "$base/SHA256SUMS"
     sha256sum -c SHA256SUMS
     test "$(dpkg-deb -f "$deb" Package)" = ibus-perekladka
     test "$(dpkg-deb -f "$deb" Version)" = 0.5.0
     sudo apt install "./$deb"
   )
   ```

3. In the user's GNOME session launch `gtk-launch ibus-perekladka` as the regular user. Choose **Добавить** to append the source if requested. Never overwrite the source list or log out the user. Tell them when a sign-out and sign-in is needed. After login, enable `gnome-extensions enable perekladka-focus@local` for requested per-app exceptions. Check `gnome-extensions info perekladka-focus@local`. Let the user choose excluded apps.
4. Verify `ibus list-engine | grep perekladka`. Select **Перекладка** using Super + Space. Confirm `ibus engine` returns `perekladka`. Use the **Проверка** field with synthetic input only. From EN, type `ghbdtn hello` and a space, expect `привет hello`. Pasting bypasses correction. Never send test keys into a user's active document or terminal. Distinguish package installation from a successful desktop test.
5. For updates, use the matching package and checksum from the same release. For removal, follow the README. Preserve user data unless deletion was explicitly requested.

## If something fails

- Check source selection, tray status, app exceptions, word exceptions and the GNOME extension state. Confirm IBus support in the affected client. Use synthetic examples only. Do not collect typing history, database files, application lists or unrestricted logs.
- Suggest the in-app **Что-то не работает?** action. Offer a draft in English or Russian with version, desktop, steps, expected and actual behavior. [Bug](https://github.com/sit241/perekladka/issues/new?template=bug.yml) and [question](https://github.com/sit241/perekladka/issues/new?template=question.yml) forms are public. Review with the user before posting. Never file automatically on failure.

## Developing

Follow [CONTRIBUTING.md](CONTRIBUTING.md). Use system Python and isolated test state. Keep keyboard processing local, preserve the private-field bypass and never put user data in feedback URLs. Update both READMEs for user-visible changes. Keep the release version, package filename, component XML, feedback links and install instructions consistent.
