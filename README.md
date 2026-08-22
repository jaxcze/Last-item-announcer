# Last Item Announcer – NVDA Add-on

**Version:** 2.0.0 &nbsp;|&nbsp; **NVDA:** 2025.3.0 – 2026.1.1 &nbsp;|&nbsp; **License:** GPL v2

An NVDA add-on that enhances navigation in HTML lists (`ul`, `ol`) by announcing information NVDA does not provide by default.

## Features

| Feature | Description |
|---|---|
| Last item alert | Announces (via speech and/or a configurable beep) when you reach the last item in a list |
| Position counting | Shows your current position: "item 3 of 7" — for every item, not just the last |
| Nesting level | Announces the depth of nested lists when the level changes |
| Jump shortcuts | Keyboard commands to jump to the first or last item of the current list |

Works in **browse mode** (web pages in Firefox, Chrome, Edge…) and **focus mode** (application list controls).

## Keyboard commands

No default shortcuts are assigned — assign them in **NVDA menu → Preferences → Input Gestures → Last Item Announcer**:

- Announce position and read the full item (includes the nesting level, if level announcement is configured and the threshold is reached)
- Announce only the position number (includes the nesting level under the same conditions)
- Jump to the first item of the current list
- Jump to the last item of the current list
- Toggle the add-on on/off
- Toggle item position counting on/off
- Announce the nesting level of the current list
- Toggle nesting level announcement on/off

## Installation

1. Download `last-item-announcer-2.0.0.nvda-addon` from the [Releases](../../releases) page.
2. Open it with NVDA (double-click or Enter in Windows Explorer).
3. Confirm installation and restart NVDA.

Or install directly from the **NVDA Add-on Store** (search for *Last Item Announcer*).

## Settings

**NVDA menu → Preferences → Settings → Last Item Announcer**

Full documentation (all settings and commands) is available in the Help button in the settings panel, or in `doc/<lang>/readme.html` inside the add-on package.

## Languages

| Language | Code | Status |
|---|---|---|
| Czech | cs | Complete |
| Slovak | sk | Complete |
| German | de | Complete |
| English | en | Complete (base language) |

Contributions for additional languages are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) if available, or open an issue.

## Building from source

```bash
git clone https://github.com/jaxcze/Last-item-announcer.git
cd Last-item-announcer

# Build the .nvda-addon package (requires Python and scons, or zip manually)
# The addon source is in the repository root — zip all files except .git and README:
zip -r last-item-announcer-2.0.0.nvda-addon \
    manifest.ini globalPlugins/ locale/ doc/
```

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
