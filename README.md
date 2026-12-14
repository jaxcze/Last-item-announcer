# Last Item Announcer – NVDA Add-on

**Version:** 2.1.0 &nbsp;|&nbsp; **NVDA:** 2022.1.0 – 2026.1.1 &nbsp;|&nbsp; **License:** GPL v2

An NVDA add-on that enhances navigation in HTML lists — `ul`, `ol`, and definition/description lists (`dl`) — by announcing information NVDA does not provide by default.

Available in the **NVDA Add-on Store** (Available add-ons → search *Last Item Announcer*).

## Features

| Feature | Description |
|---|---|
| Last item alert | Announces (via speech and/or a configurable beep) when you reach the last item in a list |
| Position counting | Shows your current position: "item 3 of 7" — for every item, not just the last |
| Nesting level | Announces the depth of nested lists when the level changes |
| Jump shortcuts | Keyboard commands to jump to the first or last item of the current list |
| Definition lists (a.k.a. description lists) | Dedicated I/Shift+I and L/Shift+L pair-aware navigation for `dl`/`dt`/`dd`, with spoken term/definition labels and correct pair counts |

Each feature has its own on/off switch and works independently of the others — e.g. definition-list support without the last item alert, or the last item alert only for chosen list types (ul/ol/dl). Settings of a feature that is turned off are greyed out.

Works in **browse mode** (web pages in Firefox, Chrome, Edge…) and **focus mode** (application list controls).

## Keyboard commands

**I**, **Shift+I**, **L** and **Shift+L** are assigned by default in browse mode (like NVDA's own quick-navigation keys, e.g. H for headings) — they move to the next/previous list item, or the next/previous term/definition in a definition list. A "Toggle whole-pair reading on I/Shift+I" quick-access command switches between reading term/definition pairs individually or together.

Every other command has no default shortcut — assign them in **NVDA menu → Preferences → Input Gestures → Last Item Announcer**:

- Announce position and read the full item (includes the nesting level, if level announcement is configured and the threshold is reached)
- Announce only the position number (includes the nesting level under the same conditions)
- Jump to the first item of the current list
- Jump to the last item of the current list
- Toggle the add-on on/off
- Toggle item position counting on/off
- Announce the nesting level of the current list
- Toggle nesting level announcement on/off

## Installation

**Recommended — from the NVDA Add-on Store** (NVDA 2023.2 or newer):

1. Open **NVDA menu → Tools → Add-on Store**.
2. On the **Available add-ons** tab, search for *Last Item Announcer*.
3. Select it and choose **Install**, then restart NVDA when prompted.

Updates are then offered automatically by NVDA.

**Manual install** (any supported NVDA version):

1. Download `lastItemAnnouncer-2.1.0.nvda-addon` from the [Releases](../../releases) page.
2. Open it with NVDA (double-click or Enter in Windows Explorer).
3. Confirm installation and restart NVDA.

## Settings

**NVDA menu → Preferences → Settings → Last Item Announcer**

Full documentation (all settings and commands) is in `addon/doc/<lang>/readme.html` in this repository (`doc/<lang>/readme.html` inside the built add-on package, opened from **NVDA menu → Help → Last Item Announcer** once installed).

## Languages

| Language | Code | Status |
|---|---|---|
| Czech | cs | Complete |
| Slovak | sk | Complete |
| German | de | Complete |
| English | en | Complete (base language) |

Contributions for additional languages are welcome — open an issue or a pull request. Translatable strings live in `addon/locale/<lang>/LC_MESSAGES/nvda.po` (regenerate the template with `scons pot`); the per-language help pages are `addon/doc/<lang>/readme.html`.

## Building from source

This project follows the layout and build tooling of the official
[nvaccess/addonTemplate](https://github.com/nvaccess/addonTemplate): add-on
sources live under `addon/`, add-on metadata (name, summary, description,
version, author…) is defined once in `buildVars.py` and expanded into
`addon/manifest.ini` (and a translated `manifest.ini` per language) at build
time — `manifest.ini` itself is a generated file and is not committed.

```bash
git clone https://github.com/jaxcze/Last-item-announcer.git
cd Last-item-announcer

# Requires Python 3.10+, SCons, and gettext (msgfmt/xgettext) on PATH.
# Install build/lint tooling with uv (see pyproject.toml), or just:
pip install scons Markdown

scons          # builds lastItemAnnouncer-<version>.nvda-addon in the repo root
scons pot      # (optional) regenerates lastItemAnnouncer.pot for translators
scons -c       # removes build artifacts (does not touch hand-authored docs)
```

Note: unlike the upstream template, this add-on's `addon/doc/<lang>/readme.html`
files are hand-authored/translated per language rather than generated from a
single `readme.md` via the template's markdown pipeline (see the comment in
`sconstruct`) — they are committed as regular source files.

## Troubleshooting

**Beep sounds quiet/less distinct after a long NVDA session?** This is a
behaviour of NVDA / the Windows audio subsystem on long-running processes,
not a bug in the add-on — the beep parameters (frequency, duration) never
change during a session. Restarting NVDA resolves it.

## Changelog

See [CHANGES.md](CHANGES.md).

## License

GNU General Public License v2 — see [LICENSE](LICENSE).

## Author

Jan Balák
- Website: [nvda-addons.janbalak.name/en](https://nvda-addons.janbalak.name/en)
- Email: [honza.balak@gmail.com](mailto:honza.balak@gmail.com)
- GitHub: [github.com/jaxcze](https://github.com/jaxcze)
