# Changelog – Last Item Announcer

All notable changes to this add-on are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [2.0.0] – 2026-08-29

### Added
- **I/Shift+I can now read term/definition pairs individually instead of always together**, and L/Shift+L's list-entry announcement matches. New setting (and matching "Toggle whole-pair reading on I/Shift+I" quick-access command): when unchecked (the new default), I/Shift+I move to the next/previous term or definition individually, announcing just that one element ("Term: X", then "definition: Y" on the next press) — the same granularity as plain native list-item navigation — and entering a definition list with L/Shift+L likewise announces only the first/last term (not the whole pair). When checked, both keep the previous whole-pair behaviour. Either way, the beep/"last item" indication still fires on reaching the last term, and plain arrow-key navigation is unaffected.
- **Detects a still-installed old "List End Announcer" copy** and shows a message on startup asking you to remove it — the add-on's internal name changed (see Changed below), so NVDA treats the renamed version as a separate add-on and installs it alongside the old one instead of replacing it; running both at once causes duplicate announcements and I/Shift+I/L/Shift+L shortcut conflicts. Your settings are migrated automatically, so the old copy is safe to remove once this version is installed.

### Changed
- **Repository restructured to match the official [nvaccess/addonTemplate](https://github.com/nvaccess/addonTemplate)** ahead of add-on store submission: sources moved from `source/` to `addon/`; add-on metadata (name, summary, description, version, author, changelog…) now lives once in `buildVars.py` and is expanded into `addon/manifest.ini` (plus a translated `manifest.ini` per language) by `scons` at build time, rather than being hand-maintained directly in a committed `manifest.ini`. Code indentation switched from spaces to tabs throughout, matching NVDA's own coding standard (whitespace-only; verified with a diff that ignores whitespace, and separately by comparing the code's parsed AST before/after). No user-facing behaviour changes. See `README.md`'s "Building from source" section for the new build steps. Documentation stays hand-authored HTML per language (not the template's markdown pipeline) — see the comment in `sconstruct` for why.
- **Added `ruff` lint/format and `pyright` type checking**, wired into a GitHub Actions workflow (`.github/workflows/build_addon.yml`) that also builds and publishes a versioned GitHub Release whenever a version tag is pushed. `pyright`'s config is deliberately less strict than the template's default (`basic` instead of `strict`, missing-import errors for NVDA's own API modules silenced) since this repo doesn't vendor a copy of NVDA's source for type resolution — see the comment in `pyproject.toml`. Fixed everything `ruff check`/`ruff format` flagged along the way: reordered a couple of imports that had drifted after earlier fixes so all imports are contiguous at the top of the file again, removed two now-genuinely-unused imports (`time`, `core` — leftovers from the timing-window dedup code removed earlier), and replaced a `lambda` assignment with a `def`. All cosmetic/mechanical; behaviour is unchanged.
- **Lowered the minimum required NVDA version from 2025.3 to 2022.1** — the add-on's actual hard dependency is NVDA's enum-based `controlTypes.Role`/`controlTypes.State`/`controlTypes.OutputReason` API (introduced in 2021.2) and the `speech.speech` submodule split (introduced in 2021.1); 2022.1 was picked as a one-release safety margin above that verified floor, rather than the bare minimum. Everything else the add-on touches (settings panel categories, `positionInfo`, `IA2Attributes`, speech priority names) is either far older or already guarded with fallbacks for older/renamed NVDA APIs. The previous 2025.3 requirement was unnecessarily high and excluded users on any reasonably recent, but not bleeding-edge, NVDA install.
- **Removed the separate "extra pause before definition" field** — it and the separator field always concatenated into the same spot in the announcement anyway, so it was pure redundancy. The separator field alone now controls the whole gap (e.g. use `, , ` or `... ` there for a longer pause); its help text now also explains that plain spaces don't work as a pause at all (they carry no duration in synthesized speech and get collapsed away regardless of how many you add) — punctuation is required.

### Fixed
- **Settings silently reverted to old/default values on every NVDA restart** — most visibly the "Read whole term/definition pairs together on I/Shift+I" checkbox, but also item-position counting (`countUl`/`countOl`/`countDl`) whenever an old `countMode` value was still present. Root cause: both one-time settings migrations (from the add-on's old name, and from the old integer `countMode` setting) tried to detect "already migrated" by deleting the old key/section once copied — but NVDA's config section object doesn't support key deletion at all (`AttributeError: __delitem__`, confirmed live in the NVDA log), so the delete silently failed every time and the migration re-ran, and re-overwrote whatever had just been saved, on every single startup. Replaced with a persistent "already migrated" flag that doesn't depend on deleting anything, so the migration now genuinely runs at most once. As a best-effort cleanup on top of that (not required for correctness), the old key/section is now also deleted from the real underlying config profile objects directly (`config.conf.profiles`, which — unlike the aggregated view `config.conf[...]` returns — behave like plain dictionaries and do support deletion), so a successful migration no longer leaves the old data behind in `nvda.ini`. Existing installs need one more restart for this fix to take effect (that restart still applies the old values one last time), after which changes made in the settings panel finally stick across restarts as expected.
- **In individual mode, Shift+I moving backward through a definition list gave the "last item" beep/announcement one element too late** — on the last term (`<dt>`) instead of the last definition (`<dd>`), the element Shift+I actually reaches first when travelling upward. Arrow-key navigation and whole-pair mode already fire it on whichever of the pair is met first; individual-mode I/Shift+I now matches. It still fires only once per last pair (the other element of that pair stays silent).
- **In the new individual (non-whole-pair) mode, pressing I/Shift+I from outside a definition list skipped the whole `<dl>`** instead of stepping into it. Native "next/previous list item" quick nav does not visit `<dt>`/`<dd>` at all (a `<dl>` has the definition-list role, not the list role), so with nothing to intercept it, the cursor jumped straight over the definition list to the next real `<li>`. Individual mode now does the same silent look-ahead the whole-pair mode already did: if a `<dl>` is nearer than the next `<li>`, I lands on its first term (`<dt>`) and Shift+I on its last definition (`<dd>`), and each further press then walks the terms and definitions one element at a time.
- **`_getObjectText()` could bleed past a `<dt>`'s own boundary into the following `<dd>`'s text** (reproduced live: reading a `<dt>` announced the term followed by a run of dashes and then the entire definition too). Root cause: `<dt>` and `<dd>` share the same generic TEXTFRAME role in Chrome, and asking the object directly for its text via `POSITION_ALL` isn't reliably bounded for that role pair. Fixed by preferring a treeInterceptor-scoped text range (`ti.makeTextInfo(obj)`), which is bounded by the object's actual position in the document, falling back to the old method only if that's unavailable.
- **I/Shift+I and L/Shift+L stopped working entirely whenever the add-on (or just its definition-list support) was disabled.** The disabled-state fallback called `gesture.send()`, which re-injects the raw key press to the OS/document — but single-letter quick nav keys have no meaning there, so nothing happened. Now the disabled path explicitly invokes NVDA's own native browse-mode "next/previous list item"/"next/previous list" script instead, so turning the feature off correctly restores plain native NVDA behaviour rather than breaking these keys.
- Added the Czech, Slovak, and German translations for the definition list (`<dl>`) settings section, which had shipped with English-only text in the localized builds.
- **Turning off "Automatically announce the last item" silently disabled several unrelated settings too** — definition-list term/definition labels, item position counting (ul/ol/dl), and nesting-level announcement all stopped working during plain arrow-key navigation, even though none of them are about the last item specifically (they still worked correctly via the I/L keys). That setting now only gates the last-item speech/beep, as its label says.
- **Item position counting for ul/ol ignored the "Count format" setting** and always used the "Last item format" setting instead, so changing the count format had no effect (definition lists were unaffected). Position counting now uses the correct, dedicated format setting.
- **"Move to the last item of the current list" never announced "last item" or beeped for ul/ol lists**, unlike the same command inside a definition list. It now respects the announcement mode and position settings like every other way of reaching the last item.
- **The "Toggle counting" and "Toggle nesting level" quick-access commands didn't restore your exact settings-panel configuration when switching back on** — e.g. toggling off then back on turned counting on for *all* list types even if only "ul" had been checked, and turned nesting level to "all levels" even if "from a chosen level" had been configured. Both commands now remember and restore the exact prior state.
- **The automatic settings migration from the old "listEndAnnouncer" name (see Added above) silently failed on every real install**, in two separate steps found via the NVDA log:
  - Copying the old values raised `ValueError: dictionary update sequence element #0 has length N; 2 is required`, because it called `.get()` directly on NVDA's top-level config object instead of on the actual config section (the working pattern already used elsewhere in this add-on), which doesn't return a plain dict-like section. Fixed by accessing the section the same way the rest of the add-on already does - values now copy across correctly.
  - Deleting the now-migrated old section afterwards raised `AttributeError: __delitem__` - NVDA's config object doesn't support removing a whole section this way, only individual keys within one. Left as-is, this would have made the migration silently re-run and overwrite your settings back to the old values on every NVDA restart. Fixed by clearing the old section's keys one at a time instead.

  Neither failure was shown to the user (only logged at debug level), and both were caught before anything destructive happened, so no one who hit this lost their old settings - updating to this version is enough for the migration to run correctly.

### Changed
- **Renamed the add-on's internal identifier from "listEndAnnouncer" to "lastItemAnnouncer"** (module file, add-on ID, and settings storage) to match its actual name, "Last Item Announcer" — the previous internal name was left over from an early working title. Existing settings are migrated automatically on first run. Because NVDA identifies add-ons by this internal name, it treats this as a different add-on from the old "listEndAnnouncer" one and will not replace it automatically — uninstall the old "List End Announcer" copy after installing this version (a startup message will remind you if you forget; see Added above).
- The "Term/definition labels and pair navigation (I, L keys)" checkbox in settings now has an explanatory description of what it enables and disables.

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
