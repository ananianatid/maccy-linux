# Maccy for Linux (GNOME)

> **Unofficial port.** Not affiliated with or endorsed by [Maccy](https://github.com/p0deje/Maccy)
> or its author. The official Maccy is macOS-only and lives at [maccy.app](https://maccy.app).

A Python/GTK4 port of Maccy for Ubuntu/GNOME. It keeps the same behavior:
a clipboard history opened with a global shortcut, searchable from the
keyboard, with pins.

## Install

```sh
./install.sh              # per-user install, autostart, Shift+Super+C shortcut
sudo ./install-paste.sh   # optional: automatic paste through ydotool
./install.sh --uninstall
```

Requirements: `python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` (installed by default on Ubuntu).

Run from source without installing: `python3 -m maccy_linux`, then
`python3 -m maccy_linux --toggle`.

## Usage

| Key | Action |
|---|---|
| Shift+Super+C | Open/close the popup |
| Type | Search |
| ↑ / ↓, Page Up/Down | Move selection |
| Enter | Copy (and paste if "Paste automatically" is on) |
| Alt+Enter | Invert automatic paste |
| Shift+Enter | Invert "paste without formatting" |
| Ctrl+1…9 | Select the n-th unpinned item |
| Ctrl+letter | Select the pinned item with that letter |
| Alt+P | Pin / unpin |
| Alt+Shift+↑/↓ | Reorder pins |
| Alt+Delete | Delete item |
| Ctrl+Shift+Delete | Clear history (Ctrl+Alt+Shift+Delete also removes pins) |
| Ctrl+, | Preferences |
| Esc | Close |

Command line: `--toggle`, `--show`, `--preferences`, `--clear`, `--quit`,
`--install-shortcut`, `--verbose`.

## How it works on GNOME Wayland

* **Clipboard monitoring.** GNOME does not let Wayland clients watch the
  clipboard in the background. The app therefore runs on GTK's X11 backend
  (XWayland), where GNOME mirrors the clipboard and change notifications work.
* **Global shortcut.** Registered as a GNOME custom shortcut running
  `maccy-linux --toggle`. Change it in Settings › Keyboard.
* **Automatic paste.** Wayland forbids synthetic key presses, so Ctrl+V is
  sent through `ydotool` (uinput). Without it, items are copied only.
* **Top bar icon.** Published as a StatusNotifierItem with a DBusMenu
  (recent items, pause, clear, preferences, quit). It is shown by Ubuntu's
  AppIndicator extension, enabled by default. Left click opens the popup.
* **Popup position.** GTK4 cannot position windows; the compositor places the
  popup (centered).

## Differences from macOS Maccy

* Ignoring copies by application is impossible (the source app is not exposed
  on Wayland). Use ignored MIME types instead: KeePassXC and other password
  managers mark secrets with `x-kde-passwordManagerHint`, ignored by default.
* No updater, App Store review, Shortcuts/Intents or OCR of images.
* Pins use Ctrl+letter; `a c v x z q w` stay reserved for editing.
* Data: `~/.local/share/maccy-linux/history.db`, settings:
  `~/.config/maccy-linux/settings.json`.

## Tests

```sh
python3 -m unittest discover -s tests -t .
```
