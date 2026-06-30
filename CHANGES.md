# Changelog – Last Item Announcer

All notable changes to this add-on are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [1.1.1] – 2026-06-30

### Changed
- The **"Announce position and read item"** and **"Announce only position number"** keyboard commands now also include the nesting level when level announcement is enabled in settings and the current level reaches the configured threshold (e.g. "Level 3, item 1 of 2"). At levels below the threshold, the commands behave exactly as before (position only).
- The placement of the level for these two commands (before the position / after the item content is read) now correctly respects the "When to announce the level" setting. Previously the level was always spoken first regardless of this setting.
- The "last item" indication on the "Announce position and read item" command now respects the "When to announce the last item" setting — with "At the end" selected, it is spoken only after the entire item content has been read. Previously it was always spoken at the start regardless of this setting.

---

## [1.1.0] – 2026-06-28

### Added
- **Item position counting** – announces "item N of M" for every list item (not just the last one). Configurable per list type: unordered (ul), ordered (ol), or both.
- **Nesting level announcement** – announces the depth of nested lists when the level changes. Configurable threshold (all levels above 1, or from a chosen level).
- **New announcement formats** for the last item: `X/Y`, `X. of Y`, and a fully **custom** format using `%a`/`%s` or `{index}`/`{total}` placeholders.
- **Independent positioning** – each announcement type (last item, count, level) can be placed before or after the item text independently.
- **New keyboard commands**:
  - Jump to the **first** item of the current list
  - Jump to the **last** item of the current list
  - Announce **only the position number** (without reading the full item)
  - **Toggle item position counting** on/off (quick-access)
  - Announce the **nesting level** of the current list
  - **Toggle nesting level announcement** on/off (quick-access)
- **Separate mode switches** – independent enable/disable for browse mode (web) and focus mode (applications).

### Changed
- Improved deduplication: each announcement fires only once per item when navigating with arrow keys or NVDA quick navigation keys.
- Speech priority for "at the start" announcements upgraded to `SPRI.NOW`, ensuring they are spoken before the item content.

---

## [1.0.0] – initial release

### Added
- Automatic announcement of the last item in HTML lists (`ul`/`ol`) via speech and/or a configurable beep tone.
- Configurable beep frequency (200–4000 Hz) and duration (20–1000 ms) with a test button in settings.
- Keyboard shortcut to announce the current position in the list.
- Keyboard shortcut to toggle the add-on on/off.
- Works in both browse mode (web) and focus mode (applications).
- Settings panel integrated into NVDA Preferences → Settings.
- Localizations: Czech (cs), Slovak (sk), German (de), English (en).
