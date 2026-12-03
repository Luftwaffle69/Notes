# Notable Interface

A tiny always-on-top, Windows 95-style notes app for Windows. Single small window, real `.txt`
files, no account and no cloud.

## ⬇ [Download the installer](https://github.com/Luftwaffle69/Notes/blob/main/NotableInterface-Setup.exe?raw=true)

Click that link (or the `NotableInterface-Setup.exe` file in this repo) and it downloads straight
away. Then:

1. Open the downloaded **`NotableInterface-Setup.exe`**.
2. If Windows says "Windows protected your PC", click **More info** → **Run anyway** (the app is
   unsigned, so Windows says this about every build).
3. That's it — **Notable Interface** is on your **Desktop** and in the **Start Menu**. Double-click
   the shortcut any time to open the app.

The installer is per-user: no admin password, nothing in `Program Files`. It lives in
`%LOCALAPPDATA%\Notable Interface`, where your writing is saved in `notes\` as plain text files.
Re-installing or updating never touches them, and uninstalling removes the app but leaves your
notes in place.

## Prefer no install?

Download **`Notable-Interface-portable.exe`** from the
[releases page](https://github.com/Luftwaffle69/Notes/releases/latest), put it in any folder and
double-click it. No Python needed.

## Using it

Starting the app again reopens the last file you were in, at the same size and tint. Notes are
ordinary `.txt` files you can open with anything — they are never uploaded.

## Source

- `scratchpad.py` — the app (Python + Tkinter)
- `installer.iss` — the installer (Inno Setup)
- `make_icon.py` — draws the icon
- [Releases](https://github.com/Luftwaffle69/Notes/releases) — built `.exe` downloads
