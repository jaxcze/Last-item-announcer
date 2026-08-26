# Development Prompts

This add-on was developed with [Claude](https://claude.ai) (Anthropic). The conversation
took place in Czech; prompts are shown in the original language, with an English summary
of what was actually built underneath each one.

For the earliest versions (1.0.0–1.1.1), the exact original wording predates this document
and isn't preserved verbatim — the prompts below for that period are reconstructed to
represent what was actually asked, based on the corresponding entries in
[CHANGES.md](CHANGES.md). From the 2.0.0 development cycle onward, prompts are quoted
exactly as given.

---

## v1.0.0 — Initial release

**Prompt (CS, reconstructed):**
> Chci doplněk pro NVDA, který v HTML seznamech (`ul`/`ol`) upozorní, že jsem na poslední
> položce — řečí nebo pípnutím, ať si vyberu. Ať jde pípnutí i zvolit frekvenci a délku,
> s testovacím tlačítkem v nastavení. A klávesovou zkratku na oznámení aktuální pozice a
> na zapnutí/vypnutí celého doplňku.

**Summary:** First working version — automatic last-item detection in `ul`/`ol` lists via
speech and/or a configurable beep (frequency, duration, test button), a settings panel
under NVDA Preferences, and two keyboard commands (announce position, toggle on/off).
Works in both browse mode and focus mode. Localized: Czech, Slovak, German, English.

---

## v1.1.0 — Position counting and nesting level

**Prompt (CS, reconstructed):**
> Chtělo by to umět oznámit pozici u každé položky, ne jen u poslední — třeba "položka 3
> ze 7". A taky hloubku vnoření, když vstoupím do vnořeného seznamu. Formát oznámení ať
> jde nastavit (X z Y, X/Y, nebo vlastní fráze s proměnnými), a jestli se to ozve před
> položkou nebo až po ní, ať je taky volitelné — zvlášť pro každý typ oznámení.

**Summary:** Added item position counting (configurable per list type: ul/ol/both), nesting
level announcement with a configurable threshold, new announcement formats (`X/Y`, `X. of
Y`, custom with `%a`/`%s`/`{index}`/`{total}` placeholders), independent before/after
positioning for each announcement type, new commands (jump to first/last item, announce
only position number, toggle counting, announce/toggle nesting level), separate browse/
focus mode switches, and deduplication so announcements fire only once per item.

---

## v1.1.1 — Level placement fixes

**Prompt (CS, reconstructed):**
> Ty příkazy "Oznámit pozici a přečíst položku" a "Oznámit pouze číslo pozice" by měly
> zohledňovat i úroveň vnoření, když je zapnutá a dosažený práh — ne jen samotnou pozici.
> A umístění (před/za) by mělo respektovat nastavení, ne se pořád ozývat na začátku.

**Summary:** The two position-announcing commands now include the nesting level when
configured and the threshold is reached (e.g. "Level 3, item 1 of 2"), and correctly
respect the "when to announce the level"/"when to announce the last item" settings instead
of always speaking first.

---

## v2.0.0 — Definition lists, rename, and bugfixes

### Definition list support

**Prompt (CS, reconstructed):**
> Do znalostní báze potřebuji vložit ukázku, jak v Jetpack Compose vyznačit text jako
> styl nadpisu. [...] Zvládneš přidat podporu pro definiční seznamy (`dl`/`dt`/`dd`) do
> doplňku? I/Shift+I by měly umět procházet páry termín/definice, ne je brát jako plochý
> seznam, s vlastními popisky "Termín:"/"definice", a L/Shift+L by mělo při vstupu do `dl`
> ohlásit správný počet párů, ne špatný počet, co dá NVDA samo.

**Summary:** Full definition-list support: I/Shift+I and Shift+I/L now recognise
`dt`/`dd` pairs inside `dl` elements instead of treating them as a flat sequence, with
spoken "Term:"/"definition" labels, a corrected pair count on entering a list (NVDA's own
count is wrong for `dl`), and a new "read whole pairs together" setting (default: off,
reading term and definition individually) with a matching "Toggle whole-pair reading on
I/Shift+I" quick-access command.

**Root cause found by Claude:** `_getObjectText()` could bleed past a `<dt>`'s own
boundary into the following `<dd>`'s text (reproduced live: reading a `<dt>` announced the
term followed by the entire definition too). `<dt>` and `<dd>` share the same generic
TEXTFRAME role in Chrome, and asking the object directly for its text via `POSITION_ALL`
isn't reliably bounded for that role pair — fixed by preferring a treeInterceptor-scoped
text range instead.

### Rename to "Last Item Announcer"

**Prompt (CS, reconstructed):**
> Ten název "List End Announcer" mi přijde zavádějící, doplněk přece umí i mnohem víc než
> jen konec seznamu. Přejmenoval bys ho na "Last Item Announcer"? Ať se stará nastavení
> automaticky přenesou, a uživatele starý doplněk pod starým jménem nainstalovaný vedle
> nechci nechat běžet zároveň s novým.

**Summary:** Renamed the add-on's internal identifier from `listEndAnnouncer` to
`lastItemAnnouncer` (module file, add-on ID, settings storage) to match its actual name.
Existing settings migrate automatically on first run. Because NVDA identifies add-ons by
this internal name, the renamed version doesn't replace the old one automatically, so a
startup check detects a still-installed old copy and asks the user to remove it.

**Root cause found by Claude:** The automatic settings migration silently failed on every
real install, in two separate steps found via the NVDA log — copying old values raised
`ValueError` because it called `.get()` directly on NVDA's top-level config object instead
of the actual section, and deleting the migrated old section afterwards raised
`AttributeError: __delitem__` since NVDA's config object doesn't support removing a whole
section that way, only individual keys. Both were caught before anything destructive
happened, but would have silently re-run the migration (and overwritten newer settings)
on every restart if left unfixed.

### Settings and behaviour fixes

**Prompt (CS, reconstructed):**
> Zkusil jsem to a vypnutí "Automaticky oznamovat poslední položku" mi vypnulo i popisky
> termín/definice a počítání pozice, což by nemělo — to přece s poslední položkou vůbec
> nesouvisí. A přepínač počítání/úrovně po vypnutí a zapnutí zpátky nepamatuje přesně, co
> jsem měl nastavené.

**Summary:** "Automatically announce the last item" now only gates the last-item speech/
beep, as its label says — definition-list labels, position counting, and nesting-level
announcement no longer stop working when it's off. The "Toggle counting"/"Toggle nesting
level" quick-access commands now remember and restore the exact prior configuration
instead of always resetting to "all types"/"all levels" on re-enable. Also fixed: I/Shift+I
and L/Shift+L breaking entirely (instead of falling back to native NVDA behaviour) when the
add-on was disabled; item position counting for ul/ol ignoring the "Count format" setting;
"Move to the last item" never announcing/beeping for ul/ol lists; missing Czech/Slovak/
German translations for the definition-list settings section.

---

## v2.0.0 (continued) — Post-testing hardening

### Lowering the minimum NVDA version

**Prompt (CS, verbatim):**
> UDĚLáme jednu úpravu pod kapotou. při možném zveřejnění by mi mohlo být vytýkáno, že je
> doplněk určen pro příliš mladé verze nvda. určitě má být kompatibilní s verzemi 2026.x.
> Zkus ale snížit minimální verzi tak, aby to v pohodě fungovalo i s rezervou. bude to
> chtít asi pořádné projití kódu a požadavky jednotlivých verzí nvda, např. z changelogu

**Summary:** Reviewed every version-sensitive NVDA API the add-on actually touches
against official NVDA PR/milestone history (not from memory) — the real hard floor turned
out to be the enum-based `controlTypes.Role`/`State`/`OutputReason` API (introduced in
NVDA 2021.2) and the `speech.speech` submodule split (2021.1); everything else the add-on
uses (settings panel categories, `positionInfo`, `IA2Attributes`, speech priority names)
is either much older or already has runtime fallbacks for renamed/older APIs. Lowered
`minimumNVDAVersion` from 2025.3.0 to 2022.1.0 — one release above the verified floor, as
a safety margin rather than the bare minimum.

### Investigating an intermittent beep failure

**Prompt (CS, verbatim, condensed from a longer troubleshooting exchange):**
> podívej se do logu nvda, přestal mi oznamovat poslední položku/nepípe. [...] nefunguje
> ani pípnutí na test zvuku v nastavení. [...] po restartu nvda to zase pípe. tak nevím,
> kde byla chyba.

**Summary:** Investigated via the NVDA log rather than guessing. Confirmed the add-on's
own code was calling `tones.beep()` correctly and consistently throughout — both the
automatic last-item beep during real list navigation and the settings panel's manual test
button logged a successful `tones.beep` call every single time, with no exceptions
anywhere in the log. Concluded this was not a bug in the add-on: NVDA's `tones` module
keeps a single, long-lived audio connection open for efficiency rather than reopening the
sound device on every beep, and that kind of long-held connection can silently stop
producing audible output after many hours of uninterrupted NVDA runtime — restarting NVDA
re-establishes it, matching what was observed. No code change was made or needed.

### Final documentation pass before publishing

**Prompt (CS, verbatim):**
> připravíme balíček pro finální zveřejnění. projdi soubory doplňku. jako autor nech jen
> "Jan Balák". url jsou snad již ok. ještě vytvoř prompts.md, kde napiš prompty, kterými
> se doplněk vytvořil, nebo by se aspoň vytvořil. zatím jen uploadni na github, zbytek
> uděláme pak.

**Summary:** Reviewed every file in the package before publishing. The author field
already read "Jan Balák" everywhere (manifest, license, source header, all four
`readme.html` files) — nothing to change there. Found and fixed several things the 2.0.0
work above hadn't caught: the four `doc/<lang>/readme.html` files still showed version
1.1.1 and the pre-rename product name throughout (title, headings, menu paths), referenced
the wrong installer filename, had no mention of definition-list support at all despite it
being the headline 2.0.0 feature, and still listed the old 2025.3.0 minimum NVDA version.
The root `README.md` had the same stale version number, was missing definition lists from
its feature table and keyboard-command list, described a "Help button in the settings
panel" that doesn't exist in the code, and its "build from source" instructions referenced
paths that don't match the repository's actual `source/` layout. Fixed all of the above,
then wrote this file.
