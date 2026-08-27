# -*- coding: utf-8 -*-
# Last Item Announcer - NVDA Add-on  v2.0.0
# Oznamuje poslední položku v HTML seznamech (ul/ol/dl), pořadí a úroveň.
# Plná podpora HTML definičních seznamů (<dl>/<dt>/<dd>):
#   – navigace párů termín/definice klávesou I/Shift+I a L/Shift+L,
#   – oznamování počtu párů při vstupu do <dl>,
#   – prefixní popisky „Termín:" / „definice" při šipkové navigaci,
#   – detekce první/poslední položky, výpis pořadí.
# Funguje v prohlížecím i fokusovém režimu.
# Latence: jediný háček speakTextInfo, navigace párů přes sourozence O(1).
# Autor: Jan Balák
# Licence: GPL v2

from logHandler import log
log.info("lastItemAnnouncer: module import START")

import globalPluginHandler
from scriptHandler import script
import api
import browseMode
import ui
import tones
import config
import addonHandler
import controlTypes
import textInfos
import time as _time
import speech
import core

SPRI_NOW = None
try:
    from speech.priorities import Spri as _Spri
    SPRI_NOW = _Spri.NOW
except Exception:
    try:
        from speech.priorities import SpeechPriority as _SP
        SPRI_NOW = _SP.NOW
    except Exception:
        SPRI_NOW = None

import wx
import gui
from gui import guiHelper
from gui.settingsDialogs import NVDASettingsDialog, SettingsPanel

addonHandler.initTranslation()

# ── Konfigurace ───────────────────────────────────────────────────────────────

config.conf.spec["lastItemAnnouncer"] = {
    "enabled": "boolean(default=True)",
    "autoAnnounce": "boolean(default=True)",
    "announceInApps": "boolean(default=True)",
    "announceOnWeb": "boolean(default=True)",
    # Poslední položka
    "announcementMode": "integer(default=0)",     # 0=řeč 1=pípnutí 2=obojí
    "lastItemFormat": "integer(default=0)",        # 0=poslední položka 1=X z Y 2=X/Y 3=X. z Y 4=vlastní
    "customFormat": "string(default='%a/%s')",
    "lastItemPosition": "integer(default=0)",      # 0=na začátku 1=na konci
    "beepFrequency": "integer(default=880)",
    "beepDuration": "integer(default=80)",
    # Pořadí položky
    "countUl": "boolean(default=False)",            # počítat pořadí v ul
    "countOl": "boolean(default=False)",            # počítat pořadí v ol
    "countDl": "boolean(default=False)",            # počítat pořadí v dl
    "countFormat": "integer(default=0)",            # formát pořadí: 0=itemXzY 1=X/Y 2=X.zY 3=vlastní
    "countPosition": "integer(default=0)",         # 0=na začátku 1=na konci
    # Úroveň vnoření
    "levelMode": "integer(default=0)",             # 0=ne 1=všechny(>1) 2=od úrovně N
    "levelThreshold": "integer(default=2)",
    "levelPosition": "integer(default=1)",         # 0=před položkou 1=po položce
    # Definiční seznamy <dl>
    "defListEnabled": "boolean(default=True)",
    "dlWholePairMode": "boolean(default=False)",   # False=jednotlivě (dt/dd zvlášť) True=celý pár najednou
    "termText": "string(default='')",
    "definitionText": "string(default='')",
    "pairSeparator": "string(default='')",
}


def getConf(key):
    return config.conf["lastItemAnnouncer"][key]


def setConf(key, value):
    config.conf["lastItemAnnouncer"][key] = value


# ── Výchozí texty pro definiční seznamy ──────────────────────────────────────

def _defaultTermText():
    # Translators: výchozí popisek oznamovaný před obsahem prvku <dt> (termín)
    return _("Term:")


def _defaultDefinitionText():
    # Translators: výchozí popisek oznamovaný před obsahem prvku <dd> (definice)
    return _("definition")


def _defaultPairSeparator():
    # Translators: výchozí oddělovač vkládaný mezi termín a popisek „definice"
    # v souhrnném oznámení (např. „Termín: X, definice Y") u I/Shift+I a L/Shift+L
    return _(", ")


def _getTermText():
    v = getConf("termText")
    return v if v else _defaultTermText()


def _getDefinitionText():
    v = getConf("definitionText")
    return v if v else _defaultDefinitionText()


def _getPairSeparator():
    v = getConf("pairSeparator")
    return v if v else _defaultPairSeparator()


def _dlListAnnouncement(count):
    try:
        # Translators: oznámení při vstupu do definičního seznamu; %s = počet párů
        text = ngettext(
            "Definition list with %s item",
            "Definition list with %s items",
            count,
        )
    except NameError:
        text = _("Definition list with %s items")
    return text % count


# ── Panel nastavení ───────────────────────────────────────────────────────────

class LastItemAnnouncerSettingsPanel(SettingsPanel):
    # Translators: Titulek panelu nastavení
    title = _("Last Item Announcer")

    def makeSettings(self, settingsSizer):
        helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)

        whenChoices = [
            _("At the start (before the item)"),
            _("At the end (after the item)"),
        ]

        # ── Základní přepínače ────────────────────────────────────────────────
        self.enabledCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("&Enable Last Item Announcer")))
        self.enabledCheckbox.SetValue(getConf("enabled"))

        self.autoCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("&Automatically announce the last item")))
        self.autoCheckbox.SetValue(getConf("autoAnnounce"))

        self.appsCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("Announce in &applications (focus mode)")))
        self.appsCheckbox.SetValue(getConf("announceInApps"))

        self.webCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("Announce on the &web (browse mode)")))
        self.webCheckbox.SetValue(getConf("announceOnWeb"))

        # ── Skupina: Oznámení poslední položky ────────────────────────────────
        lastBox = wx.StaticBox(self, label=_("Last item"))
        lastSizer = wx.StaticBoxSizer(lastBox, wx.VERTICAL)
        lastHelper = guiHelper.BoxSizerHelper(self, sizer=lastSizer)

        modeChoices = [_("Speech only"), _("Beep only"), _("Speech and beep")]
        self.modeCombo = lastHelper.addLabeledControl(
            _("Last item announcement &mode:"), wx.Choice, choices=modeChoices)
        self.modeCombo.SetSelection(getConf("announcementMode"))

        fmtChoices = [
            _("Last item"),
            _("item X of Y"),
            _("X/Y"),
            _("X. of Y"),
            _("Custom"),
        ]
        self.fmtCombo = lastHelper.addLabeledControl(
            _("Last item announcement &format:"), wx.Choice, choices=fmtChoices)
        self.fmtCombo.SetSelection(getConf("lastItemFormat"))
        self.fmtCombo.Bind(wx.EVT_CHOICE, self.onFormatChange)

        self.lastPosCombo = lastHelper.addLabeledControl(
            _("When to announce the &last item:"), wx.Choice, choices=whenChoices)
        self.lastPosCombo.SetSelection(getConf("lastItemPosition"))

        self.freqSpin = lastHelper.addLabeledControl(
            _("Beep &frequency (Hz):"), wx.SpinCtrl,
            min=200, max=4000, initial=getConf("beepFrequency"))
        self.durSpin = lastHelper.addLabeledControl(
            _("Beep &duration (ms):"), wx.SpinCtrl,
            min=20, max=1000, initial=getConf("beepDuration"))

        self.testBtn = lastHelper.addItem(wx.Button(self, label=_("&Test beep")))
        self.testBtn.Bind(wx.EVT_BUTTON, self.onTestBeep)

        helper.addItem(lastSizer)

        # ── Skupina: Počítání pořadí položek ──────────────────────────────────
        cntBox = wx.StaticBox(self, label=_("Position &counting"))
        cntSizer = wx.StaticBoxSizer(cntBox, wx.VERTICAL)
        cntHelper = guiHelper.BoxSizerHelper(self, sizer=cntSizer)

        # Vnořený fieldset "Počítat v:"
        countBox = wx.StaticBox(self, label=_("Count item &position in:"))
        countSizer = wx.StaticBoxSizer(countBox, wx.VERTICAL)
        countHelper = guiHelper.BoxSizerHelper(self, sizer=countSizer)
        self.countUlCheck = countHelper.addItem(
            wx.CheckBox(self, label=_("&Unordered lists (ul)")))
        self.countUlCheck.SetValue(getConf("countUl"))
        self.countUlCheck.Bind(wx.EVT_CHECKBOX, self.onCountChange)
        self.countOlCheck = countHelper.addItem(
            wx.CheckBox(self, label=_("&Ordered lists (ol)")))
        self.countOlCheck.SetValue(getConf("countOl"))
        self.countOlCheck.Bind(wx.EVT_CHECKBOX, self.onCountChange)
        self.countDlCheck = countHelper.addItem(
            wx.CheckBox(self, label=_("Definition &lists (dl)")))
        self.countDlCheck.SetValue(getConf("countDl"))
        self.countDlCheck.Bind(wx.EVT_CHECKBOX, self.onCountChange)
        cntHelper.addItem(countSizer)

        countFmtChoices = [
            _("item X of Y"),
            _("X/Y"),
            _("X. of Y"),
            _("Custom"),
        ]
        cntHelper.addItem(wx.StaticText(self,
            label=_("Format and timing below apply to the list types checked above:")))
        self.countFmtCombo = cntHelper.addLabeledControl(
            _("Count &format:"), wx.Choice, choices=countFmtChoices)
        self.countFmtCombo.SetSelection(getConf("countFormat"))
        self.countFmtCombo.Bind(wx.EVT_CHOICE, self.onCountFmtChange)

        # Vlastní fráze — sdílená pro obě nastavení formátu (viz nápověda)
        self.customCtrl = cntHelper.addLabeledControl(
            _("&Custom phrase:"), wx.TextCtrl)
        self.customCtrl.SetValue(getConf("customFormat"))
        helpText = _(
            "Placeholders: %a or {index} = current item number, "
            "%s or {total} = total number of items. "
            "Example: %a/%s or {index} of {total}")
        self.customHelp = cntHelper.addItem(wx.StaticText(self, label=helpText))

        self.countPosCombo = cntHelper.addLabeledControl(
            _("When to announce the &count:"), wx.Choice, choices=whenChoices)
        self.countPosCombo.SetSelection(getConf("countPosition"))

        helper.addItem(cntSizer)

        # ── Úroveň vnoření ────────────────────────────────────────────────────
        levelChoices = [
            _("Off"),
            _("All nested levels (above 1)"),
            _("From a chosen level"),
        ]
        self.levelCombo = helper.addLabeledControl(
            _("Announce nesting &level:"), wx.Choice, choices=levelChoices)
        self.levelCombo.SetSelection(getConf("levelMode"))
        self.levelCombo.Bind(wx.EVT_CHOICE, self.onLevelChange)

        self.levelThreshold = helper.addLabeledControl(
            _("Announce from le&vel:"), wx.SpinCtrl,
            min=1, max=20, initial=getConf("levelThreshold"))

        self.levelPosCombo = helper.addLabeledControl(
            _("When to announce the le&vel:"), wx.Choice, choices=whenChoices)
        self.levelPosCombo.SetSelection(getConf("levelPosition"))

        # ── Sekce: Definiční seznamy ──────────────────────────────────────────
        dlBox = wx.StaticBox(self, label=_("Definition lists (<dl>)"))
        dlSizer = wx.StaticBoxSizer(dlBox, wx.VERTICAL)
        dlHelper = guiHelper.BoxSizerHelper(self, sizer=dlSizer)
        helper.addItem(dlSizer)

        self.defListCheckbox = dlHelper.addItem(
            wx.CheckBox(self, label=_(
                "&Term/definition labels and pair-aware navigation (I, L "
                "keys): announces each term (<dt>) and definition (<dd>) "
                "with a label, and makes I/Shift+I and L/Shift+L aware of "
                "term/definition pairs instead of treating them as one "
                "flat list"
            )))
        self.defListCheckbox.SetValue(getConf("defListEnabled"))
        dlHelper.addItem(wx.StaticText(self, label=_(
            "The term/definition labels are configurable below. When "
            "unchecked, definition lists are announced like any other "
            "list, with no extra labels, and I/L navigate line by line "
            "as usual."
        )))

        self.dlWholePairCheckbox = dlHelper.addItem(
            wx.CheckBox(self, label=_(
                "&Read whole term/definition pairs together on I/Shift+I "
                "(instead of one at a time)"
            )))
        self.dlWholePairCheckbox.SetValue(getConf("dlWholePairMode"))
        dlHelper.addItem(wx.StaticText(self, label=_(
            "When unchecked (default), I/Shift+I move to the next/previous "
            "term or definition individually, announcing just that one "
            "element - e.g. first press \"Term: X\", next press "
            "\"definition: Y\" - and L/Shift+L likewise announces only the "
            "first/last term when entering a definition list. When "
            "checked, I/Shift+I move to the next/previous whole pair "
            "instead, announcing the term and its definition together in "
            "one message, and L/Shift+L announces the whole first/last "
            "pair when entering a definition list. Either way, the beep "
            "or \"last item\" indication fires when reaching the last "
            "term, and plain arrow-key navigation is not affected by this "
            "setting. This can also be switched at any time with the "
            "\"Toggle whole-pair reading on I/Shift+I\" command, "
            "assignable in Input Gestures."
        )))

        self.termTextCtrl = dlHelper.addLabeledControl(
            _("Announcement for &term (<dt>):"), wx.TextCtrl)
        self.termTextCtrl.SetValue(getConf("termText"))
        self.termTextCtrl.SetHint(_defaultTermText())

        self.definitionTextCtrl = dlHelper.addLabeledControl(
            _("Announcement for &definition (<dd>):"), wx.TextCtrl)
        self.definitionTextCtrl.SetValue(getConf("definitionText"))
        self.definitionTextCtrl.SetHint(_defaultDefinitionText())

        self.pairSeparatorCtrl = dlHelper.addLabeledControl(
            _("Separator between term and de&finition (e.g. \", \" or "
              "\"... \" for a longer pause):"), wx.TextCtrl)
        self.pairSeparatorCtrl.SetValue(getConf("pairSeparator"))
        self.pairSeparatorCtrl.SetHint(_defaultPairSeparator())

        dlHelp = _(
            "Leave the field empty to use the default, localised "
            "separator. For a longer pause between term and definition, "
            "use extra punctuation, e.g. \", , \" or \"... \" — use "
            "punctuation (commas, an ellipsis) for pauses, not plain "
            "spaces: spaces carry no pause duration in synthesized "
            "speech and get collapsed away, however many you add. This "
            "separator is only used when the term and definition are "
            "announced together as one message (the next/previous "
            "term/definition pair commands, the next/previous list "
            "commands, and jumping to the first/last item) — it does not "
            "apply to plain arrow-key line-by-line navigation. Some "
            "speech synthesizers (e.g. RH Voice) produce a burst of noise "
            "instead of silence when a genuine pause/break is inserted "
            "into speech, because they mishandle very short or empty "
            "audio segments; punctuation avoids this since it goes "
            "through the synthesizer's normal, safe pause handling "
            "instead of raw inserted silence.")
        dlHelper.addItem(wx.StaticText(self, label=dlHelp))

        self._updateEnabledStates()

    def _updateEnabledStates(self):
        # Vlastní fráze viditelná pokud je Custom v lastItemFormat NEBO countFormat
        isCustom = (self.fmtCombo.GetSelection() == 4
                    or self.countFmtCombo.GetSelection() == 3)
        self.customCtrl.Enable(isCustom)
        self.customHelp.Enable(isCustom)
        countOn = (self.countUlCheck.GetValue()
                   or self.countOlCheck.GetValue()
                   or self.countDlCheck.GetValue())
        self.countPosCombo.Enable(countOn)
        self.countFmtCombo.Enable(countOn)
        fromLevel = (self.levelCombo.GetSelection() == 2)
        self.levelThreshold.Enable(fromLevel)
        levelOn = (self.levelCombo.GetSelection() != 0)
        self.levelPosCombo.Enable(levelOn)

    def onFormatChange(self, evt):
        self._updateEnabledStates()

    def onCountFmtChange(self, evt):
        self._updateEnabledStates()

    def onCountChange(self, evt):
        self._updateEnabledStates()

    def onLevelChange(self, evt):
        self._updateEnabledStates()

    def onTestBeep(self, evt):
        tones.beep(self.freqSpin.GetValue(), self.durSpin.GetValue())

    def onSave(self):
        setConf("enabled", self.enabledCheckbox.GetValue())
        setConf("autoAnnounce", self.autoCheckbox.GetValue())
        setConf("announceInApps", self.appsCheckbox.GetValue())
        setConf("announceOnWeb", self.webCheckbox.GetValue())
        setConf("announcementMode", self.modeCombo.GetSelection())
        setConf("lastItemFormat", self.fmtCombo.GetSelection())
        setConf("lastItemPosition", self.lastPosCombo.GetSelection())
        setConf("countUl", self.countUlCheck.GetValue())
        setConf("countOl", self.countOlCheck.GetValue())
        setConf("countDl", self.countDlCheck.GetValue())
        setConf("countFormat", self.countFmtCombo.GetSelection())
        setConf("customFormat", self.customCtrl.GetValue())
        setConf("countPosition", self.countPosCombo.GetSelection())
        setConf("levelMode", self.levelCombo.GetSelection())
        setConf("levelThreshold", self.levelThreshold.GetValue())
        setConf("levelPosition", self.levelPosCombo.GetSelection())
        setConf("beepFrequency", self.freqSpin.GetValue())
        setConf("beepDuration", self.durSpin.GetValue())
        setConf("defListEnabled", self.defListCheckbox.GetValue())
        setConf("dlWholePairMode", self.dlWholePairCheckbox.GetValue())
        setConf("termText", self.termTextCtrl.GetValue().strip())
        setConf("definitionText", self.definitionTextCtrl.GetValue().strip())
        setConf("pairSeparator", self.pairSeparatorCtrl.GetValue())


# ── Bezpečnostní seznam: jen prohlížeče (kvůli IA2 voláním pro <dl>) ─────────

_HTML_APP_MODULES = frozenset({
    "firefox", "chrome", "msedge", "iexplore", "thunderbird", "seamonkey",
    "waterfox", "brave", "opera", "vivaldi", "chromium", "librewolf",
})


# ── Hlavní plugin ─────────────────────────────────────────────────────────────

class GlobalPlugin(globalPluginHandler.GlobalPlugin):

    # Translators: Kategorie v dialogu Klávesové zkratky
    scriptCategory = _("Last Item Announcer")

    _instance = None

    def __init__(self):
        super().__init__()
        log.info("lastItemAnnouncer: __init__ START")
        self._migrateFromOldAddonName()
        self._migrateCountMode()
        self._checkOldVersionInstalled()
        GlobalPlugin._instance = self
        if LastItemAnnouncerSettingsPanel not in NVDASettingsDialog.categoryClasses:
            NVDASettingsDialog.categoryClasses.append(LastItemAnnouncerSettingsPanel)
        self._lastAnnouncedKey = None      # dedup pro aplikace (focus)
        self._lastSpokenItemRange = None   # dedup pro web – li položky
        self._lastLevel = None             # poslední oznámená úroveň
        self._lastDlPairObj = None         # dedup pro dt/dd v háčku
        self._lastDlObj = None             # poslední <dl> (pro oznámení počtu)
        self._lastDlAnnouncedPairDT = None  # dt páru, pro který už zaznělo "poslední"
        self._lastElementNavObj = None     # dt/dd, na který nás naposledy posunul _handleDlElementNav
        self._countTogglePrevState = None  # zapamatovaná kombinace countUl/Ol/Dl pro script_toggleCount
        self._levelTogglePrevMode = None   # zapamatovaný levelMode (1 nebo 2) pro script_toggleLevel
        self._patchSpeech()
        try:
            import api as _api
            _fo = _api.getFocusObject()
            _am = getattr(_fo, "appModule", None)
            _an = getattr(_am, "appName", "?") if _am else "?"
            log.info("lastItemAnnouncer: init – fokus v appModule %r" % _an)
        except Exception:
            pass
        log.info("lastItemAnnouncer: __init__ DONE")

    def terminate(self):
        self._unpatchSpeech()
        GlobalPlugin._instance = None
        try:
            NVDASettingsDialog.categoryClasses.remove(LastItemAnnouncerSettingsPanel)
        except ValueError:
            pass
        super().terminate()

    # ── Háček speakTextInfo ───────────────────────────────────────────────────

    def _migrateFromOldAddonName(self):
        """Jednorázová migrace nastavení ze staré konfigurační sekce
        "listEndAnnouncer" (doplněk se dřív jmenoval List End Announcer;
        interní jméno doplňku, modulu i konfigurace bylo přejmenováno na
        lastItemAnnouncer/Last Item Announcer) do nové sekce
        "lastItemAnnouncer". Stará sekce se po zkopírování smaže, takže se
        migrace při příštím startu neopakuje a nepřepisuje uživatelovy
        nové úpravy zpátky na stará data ze staré verze."""
        try:
            # config.conf.get(...) volané přímo na ConfigManageru NENÍ totéž
            # co .get() na běžné sekci/dictu - u NVDA config objektu to
            # nevrací sekci, ale něco jiného, jehož iterace pak shodí
            # dict(x) chybou "dictionary update sequence element #0 has
            # length N; 2 is required" (ověřeno naživo v NVDA logu).
            # Hranatá závorka (jako už dřív _migrateCountMode) je správný,
            # funkční způsob přístupu k sekci.
            old = config.conf["listEndAnnouncer"]
        except KeyError:
            return  # Stará sekce neexistuje - čistá instalace, nic k migraci
        try:
            oldItems = list(old.items())
            if oldItems:
                newSection = config.conf["lastItemAnnouncer"]
                for key, value in oldItems:
                    newSection[key] = value
                # config.conf nepodporuje smazání CELÉ sekce přes
                # "del config.conf[...]" (AttributeError: __delitem__,
                # ověřeno naživo) - jen mazání jednotlivých klíčů uvnitř
                # už existující sekce funguje (stejně jako u
                # _migrateCountMode níže). Vyprázdníme starou sekci klíč
                # po klíči, aby se při příštím startu nenašlo nic k
                # migraci a nepřepsalo to případné novější úpravy.
                for key, _value in oldItems:
                    del old[key]
                log.info(
                    "lastItemAnnouncer: migrováno %d klíčů ze staré sekce "
                    "'listEndAnnouncer'" % len(oldItems))
        except Exception as e:
            log.debug("lastItemAnnouncer: migrace ze staré sekce: %r" % e)

    def _checkOldVersionInstalled(self):
        """Pokud je vedle téhle (přejmenované) verze pořád nainstalovaný i
        starý doplněk pod původním jménem "listEndAnnouncer", oba by běžely
        současně - dvojité oznamování, konflikty klávesových zkratek I/L.
        Upozorní uživatele, aby starou verzi odinstaloval. Kontrola se
        spouští při každém startu NVDA, dokud stará verze zůstává
        nainstalovaná; jakmile ji uživatel odinstaluje, přestane se
        zobrazovat sama od sebe."""
        try:
            import addonHandler as _addonHandler
            for addon in _addonHandler.getAvailableAddons():
                try:
                    name = addon.name
                except Exception:
                    continue
                if name == "listEndAnnouncer":
                    wx.CallAfter(self._warnOldVersionInstalled)
                    break
        except Exception as e:
            log.debug("lastItemAnnouncer: kontrola staré verze: %r" % e)

    def _warnOldVersionInstalled(self):
        gui.messageBox(
            _(
                "An older version of this add-on is still installed under "
                "its previous name, \"List End Announcer\". Both versions "
                "would now be active at the same time, which causes "
                "duplicate announcements and keyboard shortcut conflicts "
                "(I, Shift+I, L, Shift+L).\n\n"
                "Please open the Add-on Store, find \"List End "
                "Announcer\", and remove it - your settings have already "
                "been transferred to this new version, \"Last Item "
                "Announcer\"."
            ),
            # Translators: titulek dialogu s upozorněním na starou verzi doplňku
            _("Last Item Announcer"),
            wx.OK | wx.ICON_WARNING,
        )

    def _migrateCountMode(self):
        """Jednorázová migrace countMode (integer) → countUl/Ol/Dl (boolean).
        Spouští se jen jednou — po úspěšné migraci odstraní starý klíč
        z konfigurace, takže příští starty migraci přeskočí."""
        try:
            raw = config.conf["lastItemAnnouncer"]
            old = raw.get("countMode")
            if old is None:
                return  # Již migrováno (klíč byl odstraněn) nebo neexistuje
            mode = int(old)
            setConf("countUl", mode in (1, 3))
            setConf("countOl", mode in (2, 3))
            setConf("countDl", mode == 3)
            # Odstraň starý klíč — jinak by se migrace opakovala každý restart
            # a přepisovala by nastavení uživatele zpět na hodnoty z v1.x
            try:
                del config.conf["lastItemAnnouncer"]["countMode"]
            except Exception:
                pass
            log.info("lastItemAnnouncer: migrován countMode=%d → ul=%s ol=%s dl=%s"
                     % (mode, getConf("countUl"), getConf("countOl"), getConf("countDl")))
        except Exception as e:
            log.debug("lastItemAnnouncer: migrace countMode: %r" % e)

    def _patchSpeech(self):
        """Idempotentní obalení speech.speakTextInfo.
        Jeden háček obsluhuje jak LIA (li) tak DL (dt/dd) logiku."""
        self._origSpeakTextInfo = None
        try:
            current = speech.speakTextInfo
        except Exception as e:
            log.error("lastItemAnnouncer: cannot read speakTextInfo: %r" % e)
            return

        if getattr(current, "_lastItemAnnouncer", False):
            self._origSpeakTextInfo = getattr(current, "_lastItemAnnouncerOrig", None)
            return

        orig = current
        self._origSpeakTextInfo = orig

        def wrappedSpeakTextInfo(info, *args, **kwargs):
            inst = GlobalPlugin._instance
            before, after, doBeep, skipNative = [], [], False, False
            if inst is not None:
                try:
                    result = inst._extrasForSpokenInfo(info, kwargs.get("reason"))
                    before, after, doBeep = result[:3]
                    skipNative = len(result) > 3 and bool(result[3])
                except Exception as e:
                    log.debug("lastItemAnnouncer: extras error: %r" % e)
            if skipNative:
                # speakTextInfo volá speech.speech.speak (podmodul), ne speech.speak.
                # Musíme patchovat oba, jinak nativní řeč propadne nepatchovanou cestou.
                import speech.speech as _ss
                _orig_speak = speech.speak
                _orig_ss_speak = _ss.speak
                _noop = lambda *a, **k: None
                speech.speak = _noop
                _ss.speak = _noop
                try:
                    orig(info, *args, **kwargs)
                except Exception:
                    pass
                finally:
                    speech.speak = _orig_speak
                    _ss.speak = _orig_ss_speak
                if doBeep:
                    try:
                        tones.beep(getConf("beepFrequency"), getConf("beepDuration"))
                    except Exception:
                        pass
                for part in before:
                    try:
                        if SPRI_NOW is not None:
                            speech.speakMessage(part, priority=SPRI_NOW)
                        else:
                            speech.speakMessage(part)
                    except TypeError:
                        speech.speakMessage(part)
                    except Exception:
                        pass
                return None
            if doBeep:
                try:
                    tones.beep(getConf("beepFrequency"), getConf("beepDuration"))
                except Exception:
                    pass
            for part in before:
                try:
                    if SPRI_NOW is not None:
                        speech.speakMessage(part, priority=SPRI_NOW)
                    else:
                        speech.speakMessage(part)
                except TypeError:
                    speech.speakMessage(part)
                except Exception:
                    pass
            ret = orig(info, *args, **kwargs)
            for part in after:
                try:
                    speech.speakMessage(part)
                except Exception:
                    pass
            return ret

        wrappedSpeakTextInfo._lastItemAnnouncer = True
        wrappedSpeakTextInfo._lastItemAnnouncerOrig = orig

        try:
            speech.speakTextInfo = wrappedSpeakTextInfo
            log.info("lastItemAnnouncer: speakTextInfo patch installed")
        except Exception as e:
            log.error("lastItemAnnouncer: speakTextInfo patch FAILED: %r" % e)
            self._origSpeakTextInfo = None

    def _unpatchSpeech(self):
        try:
            current = getattr(speech, "speakTextInfo", None)
            if getattr(current, "_lastItemAnnouncer", False):
                speech.speakTextInfo = getattr(
                    current, "_lastItemAnnouncerOrig", current)
        except Exception:
            pass
        self._origSpeakTextInfo = None

    def _extrasForSpokenInfo(self, info, reason):
        """Vrátí (beforeParts, afterParts, doBeep).
        Pořadí: nejdříve ověříme DL kontext (pro popisky dt/dd), pak LIA kontext.
        POZOR: autoAnnounce se NESMÍ kontrolovat tady na vstupu - řídí jen
        samotné oznámení "poslední položka" (viz jednotlivé kontroly níže u
        každého doBeep/liMsg). Term/definition popisky, počítání pořadí
        (countUl/Ol/Dl) a úroveň vnoření jsou na autoAnnounce nezávislé
        funkce a musí fungovat, i když je autoAnnounce vypnuté."""
        empty = ([], [], False)
        if not getConf("enabled"):
            return empty
        if not getConf("announceOnWeb"):
            return empty

        tiObj = getattr(info, "obj", None)
        if (tiObj is None or not hasattr(tiObj, "passThrough")
                or getattr(tiObj, "passThrough", True)):
            return empty

        okReasons = []
        for name in ("CARET", "QUICKNAV", "FOCUS"):
            r = getattr(controlTypes.OutputReason, name, None)
            if r is not None:
                okReasons.append(r)
        if reason not in okReasons:
            return empty

        try:
            obj = info.NVDAObjectAtStart
        except Exception:
            return empty

        # ── 1. DL cesta: dt/dd (jen v prohlížečích) ──────────────────────────
        if getConf("defListEnabled") and self._isBrowserTI(tiObj):
            # _climbToDtOrDd vždy — textové uzly (STATICTEXT) uvnitř dt/dd
            # nemají roli LISTITEM/TEXTFRAME, takže role-based filter by je přeskočil.
            # Latence je přijatelná: _getHTMLTag je role-first a IA2 se volá jen
            # pro LISTITEM/LIST/TEXTFRAME, kde je nutné rozlišení.
            dtDd = self._climbToDtOrDd(obj)
            if dtDd is None:
                # Zkontroluj jestli jsme přímo NA dl elementu (ne uvnitř dt/dd).
                # V takovém případě NVDA oznámí "Definiční seznam" s nativním (špatným)
                # počtem. Potlačíme to a oznámíme správný počet párů.
                # Nastavíme _lastDlObj = dl hned teď, aby příští dt (při enteredNewDl)
                # nenašlo "new dl" a neoznamovalo počet podruhé.
                if getConf("defListEnabled"):
                    _dlSelf = self._isDlObject(obj) and obj or None
                    if _dlSelf is None:
                        # Zkus ještě přes IA2 tag přímo
                        try:
                            if self._getHTMLTag(obj) == "dl":
                                _dlSelf = obj
                        except Exception:
                            pass
                    if _dlSelf is not None:
                        _cnt = self._countDlPairs(_dlSelf)
                        self._lastDlObj = _dlSelf
                        self._lastDlPairObj = None
                        self._lastDlAnnouncedPairDT = None
                        return ([_dlListAnnouncement(_cnt)], [], False, True)
                # Mimo dt/dd/dl — resetuj lastDl* aby příští vstup do dl
                # triggeroval enteredNewDl=True a doBeep správně pípnul.
                self._lastDlObj = None
                self._lastDlPairObj = None
                self._lastDlAnnouncedPairDT = None
            if dtDd is not None:
                tag, pairObj = dtDd
                sameAsBefore = (
                    self._lastDlPairObj is not None
                    and pairObj == self._lastDlPairObj
                )
                self._lastDlPairObj = pairObj

                if not sameAsBefore:
                    dl = self._getDlAncestor(pairObj)
                    before = []
                    after = []

                    # Vstup do nového <dl>? Oznámíme počet párů.
                    if dl is not None:
                        enteredNewDl = (
                            self._lastDlObj is None
                            or dl != self._lastDlObj
                        )
                        self._lastDlObj = dl
                        # Zjistíme dtObj + pairInfo PŘED enteredNewDl blokem
                        # (closure v enteredNewDl by jinak dostala UnboundLocalError)
                        _dtObj = pairObj if tag == "dt" else self._findMatchingDT(pairObj)
                        _pairInfo = self._getDlPairInfo(_dtObj) if _dtObj is not None else None
                        # Přešli jsme na jiný pár, než pro který už zaznělo
                        # "poslední" — zrušíme příznak, aby při pozdějším
                        # návratu na poslední pár oznámení/pípnutí zaznělo znovu.
                        if (_dtObj is not None and self._lastDlAnnouncedPairDT is not None
                                and _dtObj != self._lastDlAnnouncedPairDT):
                            self._lastDlAnnouncedPairDT = None

                        if enteredNewDl:
                            cnt = self._countDlPairs(dl)
                            _ddObj = self._findMatchingDD(_dtObj) if _dtObj else (
                                pairObj if tag == "dd" else None)
                            # Při šipkové navigaci stačí přečíst jen AKTUÁLNÍ element
                            # (dt nebo dd), ne celý pár. Celý pár čte L a I klávesa.
                            # skipNative=True potlačí nativní "seznam, má N položky".
                            _idx, _total, _isLast = _pairInfo if _pairInfo else (None, None, False)
                            if tag == "dt":
                                _curText = self._getObjectText(_dtObj) if _dtObj else ""
                                _label = _getTermText()
                            else:
                                _curText = self._getObjectText(pairObj)
                                _label = _getDefinitionText()
                            parts_b = [_dlListAnnouncement(cnt)]
                            if _idx is not None and _total is not None and getConf("countDl"):
                                p = self._formatCountNumber(_idx, _total, forDl=True)
                                if getConf("countPosition") == 0:
                                    parts_b.append(p)
                            # "Poslední položka" patří páru dt+dd jako celku, ne
                            # jen dt: podle směru navigace narazíme první buď na
                            # dt (dolů), nebo na dd (nahoru zezadu) — oznámíme
                            # to tedy jen jednou za pár, bez ohledu na to, který
                            # z obou prvků byl dosažen jako první.
                            doBeep2 = False
                            alreadyAnnounced = (
                                _dtObj is not None
                                and self._lastDlAnnouncedPairDT is not None
                                and _dtObj == self._lastDlAnnouncedPairDT
                            )
                            if _isLast and not alreadyAnnounced and getConf("autoAnnounce"):
                                if _dtObj is not None:
                                    self._lastDlAnnouncedPairDT = _dtObj
                                if getConf("announcementMode") in (0, 2):
                                    liMsg = self._lastItemMessage(_idx, _total)
                                    if getConf("lastItemPosition") == 0:
                                        parts_b.insert(0, liMsg)
                                if getConf("announcementMode") in (1, 2):
                                    doBeep2 = True
                            parts_b.append(_label + " " + _curText)
                            return (parts_b, [], doBeep2, True)
                    else:
                        self._lastDlObj = None
                        self._lastDlPairObj = None
                        self._lastDlAnnouncedPairDT = None
                        _dtObj = pairObj if tag == "dt" else self._findMatchingDT(pairObj)
                        _pairInfo = self._getDlPairInfo(_dtObj) if _dtObj is not None else None

                    dtObj = _dtObj
                    pairInfo = _pairInfo
                    idx, total, isLast = pairInfo if pairInfo else (None, None, False)

                    # Pořadí (countDl)
                    if idx is not None and total is not None and getConf("countDl"):
                        posMsg = self._formatCountNumber(idx, total, forDl=True)
                        if getConf("countPosition") == 0:
                            before.append(posMsg)
                        else:
                            after.append(posMsg)

                    # Popisek termínu / definice
                    label = _getTermText() if tag == "dt" else _getDefinitionText()
                    before.append(label)

                    # Oznámení poslední položky (řeč i pípnutí) — jednou za PÁR
                    # dt+dd jako celek, bez ohledu na to, který z prvků byl
                    # dosažen jako první (závisí na směru navigace: dolů
                    # narazíme nejdřív na dt, nahoru zezadu nejdřív na dd).
                    doBeep = False
                    alreadyAnnounced = (
                        dtObj is not None
                        and self._lastDlAnnouncedPairDT is not None
                        and dtObj == self._lastDlAnnouncedPairDT
                    )
                    if isLast and not alreadyAnnounced and getConf("autoAnnounce"):
                        if dtObj is not None:
                            self._lastDlAnnouncedPairDT = dtObj
                        mode = getConf("announcementMode")
                        if mode in (0, 2):
                            liMsg = self._lastItemMessage(idx, total)
                            if getConf("lastItemPosition") == 0:
                                before.insert(0, liMsg)
                            else:
                                after.append(liMsg)
                        if mode in (1, 2):
                            doBeep = True

                    return (before, after, doBeep)

                return empty

        # ── 2. LIA cesta: li položky ──────────────────────────────────────────
        item = self._climbToListItem(obj)
        if item is None:
            # Nepodařilo se vyšplhat na LISTITEM — může jít o skutečný odchod
            # ze seznamu, ale i o mezilehlý řádek/uzel uvnitř víceřádkové
            # položky (např. vnořený <p>/<br> blok). Než zahodíme dedup stav,
            # ověříme, zda čtená pozice ještě leží uvnitř naposledy oznámené
            # položky — pokud ano, jde jen o jiný řádek téže položky a stav
            # ponecháme, jinak by se pípnutí/oznámení poslední položky spustilo
            # znovu pro každý takový řádek.
            stillInside = False
            if self._lastSpokenItemRange is not None:
                try:
                    stillInside = info.isOverlapping(self._lastSpokenItemRange)
                except Exception:
                    stillInside = False
            if not stillInside:
                self._lastSpokenItemRange = None
                self._lastLevel = None
            return empty

        itemRange = None
        try:
            itemRange = tiObj.makeTextInfo(item)
        except Exception:
            pass
        sameItem = self._rangesSameStart(itemRange, self._lastSpokenItemRange)

        listInfo = self._infoFromItem(item)
        if listInfo is None:
            if itemRange is not None:
                self._lastSpokenItemRange = itemRange
            return empty
        idx, total, isLast = listInfo

        before, after = [], []
        doBeep = False

        level = self._getLevel(item)
        if getConf("levelMode") != 0 and level is not None and not sameItem:
            threshold = 2 if getConf("levelMode") == 1 else getConf("levelThreshold")
            prevLevel = self._lastLevel
            self._lastLevel = level
            if level >= threshold and level != prevLevel:
                msg = _("Level {level}").format(level=level)
                if getConf("levelPosition") == 0:
                    before.append(msg)
                else:
                    after.append(msg)

        if not sameItem:
            countMsg = self._countMessage(item, idx, total)
            if countMsg is not None:
                if getConf("countPosition") == 0:
                    before.append(countMsg)
                else:
                    after.append(countMsg)
            if isLast and getConf("autoAnnounce"):
                mode = getConf("announcementMode")
                if mode in (1, 2):
                    doBeep = True
                if mode in (0, 2):
                    liMsg = self._lastItemMessage(idx, total)
                    if getConf("lastItemPosition") == 0:
                        before.append(liMsg)
                    else:
                        after.append(liMsg)

        if itemRange is not None:
            self._lastSpokenItemRange = itemRange
        return before, after, doBeep

    def _rangesSameStart(self, a, b):
        if a is None or b is None:
            return False
        try:
            return a.compareEndPoints(b, "startToStart") == 0
        except Exception:
            return False

    # ── DL pomocné metody ─────────────────────────────────────────────────────

    def _isBrowserTI(self, ti):
        """Ověří, zda treeInterceptor patří rozpoznanému webovému prohlížeči."""
        try:
            appName = ti.rootNVDAObject.appModule.appName
            return bool(appName) and appName.lower() in _HTML_APP_MODULES
        except Exception:
            return False

    def _getHTMLTag(self, obj):
        """Vrátí HTML tag objektu nebo None.
        Pořadí: NVDA role (rychlé, virtual buffer má role cached bez IPC)
                → IA2Attributes jen pro dvojznačné role (LISTITEM/LIST/TEXTFRAME)
                → UIA ARIA properties jako poslední záloha.
        Cíl: minimalizovat cross-process COM volání pro snížení latence při šipkách."""
        if obj is None:
            return None
        # 1. NVDA role — virtual buffer má role cached, většinou bez IPC
        try:
            role = obj.role
            # Jednoznačné role — přímý výsledek bez IA2
            if role == controlTypes.Role.DEFINITIONLIST:
                return "dl"
            if hasattr(controlTypes.Role, "TERM") and role == controlTypes.Role.TERM:
                return "dt"
            if hasattr(controlTypes.Role, "DEFINITION") and role == controlTypes.Role.DEFINITION:
                return "dd"
            # Pro LISTITEM a LIST: IA2 nutné (li vs dt/dd jsou oba LISTITEM v Chrome)
            if role in (controlTypes.Role.LISTITEM, controlTypes.Role.LIST):
                try:
                    attrs = obj.IA2Attributes
                    if attrs:
                        tag = attrs.get("tag", "").lower()
                        if tag:
                            return tag
                except Exception:
                    pass
                return "list" if role == controlTypes.Role.LIST else None
            # TEXTFRAME (hodnota 91 v Chrome): IA2 nutné (dt i dd mají TEXTFRAME)
            try:
                if int(role) == 91:
                    try:
                        attrs = obj.IA2Attributes
                        if attrs:
                            tag = attrs.get("tag", "").lower()
                            if tag in ("dt", "dd", "dl"):
                                return tag
                    except Exception:
                        pass
                    return None  # Bez IA2 nelze rozlišit dt od dd
            except Exception:
                pass
            # Ostatní role (HEADING, LINK, PARAGRAPH, BUTTON…) nejsou dt/dd/dl
            return None
        except Exception:
            pass
        # 2. IA2 pro případ, kdy obj.role selže úplně
        try:
            attrs = obj.IA2Attributes
            if attrs:
                tag = attrs.get("tag", "").lower()
                if tag:
                    return tag
        except Exception:
            pass
        # 3. UIA ARIA properties (Chrome/Edge bez IA2)
        try:
            uiaEl = obj.UIAElement
            props = uiaEl.currentAriaProperties
            if props:
                for part in props.split(";"):
                    part = part.strip()
                    if part.lower().startswith("tag="):
                        return part.split("=", 1)[1].strip().lower()
        except Exception:
            pass
        return None

    def _isDlObject(self, obj):
        """Vrátí True pokud je obj element <dl>."""
        if obj is None:
            return False
        tag = self._getHTMLTag(obj)
        if tag == "dl":
            return True
        # Záloha přes roli + heuristika (první dítě je dt/TERM)
        try:
            role = obj.role
            if role in (controlTypes.Role.DEFINITIONLIST, controlTypes.Role.LIST):
                try:
                    first = None
                    sc = obj.simpleFirstChild
                    if sc is not None:
                        first = sc
                    else:
                        kids = obj.children
                        if kids:
                            first = kids[0]
                    if first is not None:
                        if self._getHTMLTag(first) == "dt":
                            return True
                        frole = first.role
                        if hasattr(controlTypes.Role, "TERM") and frole == controlTypes.Role.TERM:
                            return True
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def _isDtElement(self, obj):
        """Vrátí True pokud je obj element <dt> (potvrzeno přes IA2 nebo Role.TERM)."""
        if obj is None:
            return False
        tag = self._getHTMLTag(obj)
        if tag == "dt":
            return True
        try:
            r = obj.role
            if hasattr(controlTypes.Role, "TERM") and r == controlTypes.Role.TERM:
                return True
        except Exception:
            pass
        return False

    def _climbToDtOrDd(self, obj, maxDepth=10):
        """Stoupá stromem nahoru a hledá <dt> nebo <dd>. Vrací (tag, obj) nebo None."""
        cur = obj
        for depth in range(maxDepth):
            if cur is None:
                return None
            try:
                tag = self._getHTMLTag(cur)
                if tag in ("dt", "dd"):
                    return (tag, cur)
                if tag in ("dl", "ul", "ol", "li", "list"):
                    return None  # Prošli hranici bez nalezení dt/dd
                # Záloha: NVDA role pro případ, kdy IA2 selže
                r = cur.role
                if hasattr(controlTypes.Role, "TERM") and r == controlTypes.Role.TERM:
                    return ("dt", cur)
                if hasattr(controlTypes.Role, "DEFINITION") and r == controlTypes.Role.DEFINITION:
                    return ("dd", cur)
                if r == controlTypes.Role.DEFINITIONLIST:
                    return None
            except Exception:
                pass
            try:
                parent = cur.parent
                if parent is cur:
                    break
                cur = parent
            except Exception:
                break
        return None

    def _getDlAncestor(self, obj, maxDepth=15):
        """Najde nejbližšího předka dl. Vrací obj nebo None."""
        cur = obj
        for _ in range(maxDepth):
            if cur is None:
                return None
            try:
                if self._isDlObject(cur):
                    return cur
            except Exception:
                pass
            try:
                parent = cur.parent
                if parent is cur:
                    break
                cur = parent
            except Exception:
                break
        return None

    def _findMatchingDD(self, dtObj):
        """Vrátí bezprostředního sourozence dd za daným dt, nebo None."""
        try:
            nxt = dtObj.next
            if nxt is not None:
                tag = self._getHTMLTag(nxt)
                if tag == "dd":
                    return nxt
                # Záloha: cokoli po dt co není dt ani hranice listu = dd
                if tag not in ("dt", "dl", "ul", "ol", "list", "li") and not self._isDtElement(nxt):
                    return nxt
        except Exception:
            pass
        return None

    def _findMatchingDT(self, ddObj):
        """Vrátí bezprostředního sourozence dt před daným dd, nebo None."""
        try:
            prev = ddObj.previous
            if prev is not None and self._isDtElement(prev):
                return prev
        except Exception:
            pass
        return None

    def _findNextDT(self, curDT):
        """Najde následující dt sourozenec (přeskočí dd)."""
        if curDT is None:
            return None
        try:
            nxt = curDT.next
            if nxt is None:
                return None
            # Přeskočíme dd (nebo jiný ne-dt element mezi páry)
            tag = self._getHTMLTag(nxt)
            if tag != "dt" and not self._isDtElement(nxt):
                nxt = nxt.next
            if nxt is not None and self._isDtElement(nxt):
                return nxt
        except Exception:
            pass
        return None

    def _findPrevDT(self, curDT):
        """Najde předcházející dt sourozenec (přeskočí dd)."""
        if curDT is None:
            return None
        try:
            prev = curDT.previous
            if prev is None:
                return None
            tag = self._getHTMLTag(prev)
            if tag != "dt" and not self._isDtElement(prev):
                prev = prev.previous
            if prev is not None and self._isDtElement(prev):
                return prev
        except Exception:
            pass
        return None

    def _findNextDtOrDd(self, cur):
        """Najde bezprostředně následující sourozenec dt nebo dd (na rozdíl
        od _findNextDT nepřeskakuje dd) - pro krok 'jednotlivě' po I.
        Vrací (tag, obj) nebo None."""
        if cur is None:
            return None
        try:
            nxt = cur.next
            if nxt is None:
                return None
            tag = self._getHTMLTag(nxt)
            if tag == "dt" or self._isDtElement(nxt):
                return ("dt", nxt)
            if tag == "dd":
                return ("dd", nxt)
            if tag not in ("dl", "ul", "ol", "list", "li"):
                # Záloha: cokoli mezi páry, co není hranice seznamu, bereme
                # jako dd (stejná heuristika jako _findMatchingDD).
                return ("dd", nxt)
        except Exception:
            pass
        return None

    def _findPrevDtOrDd(self, cur):
        """Najde bezprostředně předcházející sourozenec dt nebo dd - pro
        krok 'jednotlivě' po Shift+I. Vrací (tag, obj) nebo None."""
        if cur is None:
            return None
        try:
            prev = cur.previous
            if prev is None:
                return None
            tag = self._getHTMLTag(prev)
            if tag == "dt" or self._isDtElement(prev):
                return ("dt", prev)
            if tag == "dd":
                return ("dd", prev)
            if tag not in ("dl", "ul", "ol", "list", "li"):
                return ("dd", prev)
        except Exception:
            pass
        return None

    def _getFirstDT(self, dlObj):
        """Vrátí první dt dítě dl, nebo None.
        Prochází sourozence od prvního dítěte."""
        try:
            cur = dlObj.firstChild
            while cur is not None:
                tag = self._getHTMLTag(cur)
                if tag == "dt":
                    return cur
                if tag not in ("dd",):
                    break
                cur = cur.next
        except Exception:
            pass
        # Záloha: projdi children (dražší, ale spolehlivé)
        try:
            for child in dlObj.children:
                if self._getHTMLTag(child) == "dt":
                    return child
        except Exception:
            pass
        return None

    def _getLastDT(self, dlObj):
        """Vrátí poslední dt dítě dl, nebo None."""
        try:
            cur = dlObj.lastChild
            while cur is not None:
                tag = self._getHTMLTag(cur)
                if tag == "dt":
                    return cur
                if tag not in ("dd",):
                    break
                cur = cur.previous
        except Exception:
            pass
        # Záloha
        try:
            last = None
            for child in dlObj.children:
                if self._getHTMLTag(child) == "dt":
                    last = child
            return last
        except Exception:
            pass
        return None

    def _countDlPairs(self, dlObj):
        """Spočítá počet dt dětí v dl.
        Volá se jen při vstupu do nového dl (ne na každý stisk klávesy)."""
        count = 0
        try:
            for child in dlObj.children:
                if self._getHTMLTag(child) == "dt":
                    count += 1
        except Exception:
            pass
        return count

    def _getDlPairInfo(self, dtObj):
        """Vrátí (idx, total, isLast) pro daný dt pomocí procházení sourozenců.
        Nejprve zkusí positionInfo (O(1)), jinak projde sourozence (O(n)).
        V typickém dl jsou IPC volání minimální díky přeskakování dd."""
        if dtObj is None:
            return None
        # Rychlá cesta: positionInfo (funguje v některých prohlížečích)
        try:
            posInfo = dtObj.positionInfo or {}
            idx = posInfo.get("indexInGroup")
            total = posInfo.get("similarItemsInGroup")
            if idx is not None and total is not None and total > 0:
                return (idx, total, idx == total)
        except Exception:
            pass
        # Záloha: procházení sourozenců
        try:
            # Počítáme dt's dozadu (včetně sebe) → idx
            idx = 1
            prev = dtObj.previous
            while prev is not None:
                tag = self._getHTMLTag(prev)
                if tag == "dt":
                    idx += 1
                    prev = prev.previous
                elif tag == "dd":
                    prev = prev.previous
                else:
                    break
            # Počítáme dt's dopředu → afterCount
            afterCount = 0
            nxt = dtObj.next
            while nxt is not None:
                tag = self._getHTMLTag(nxt)
                if tag == "dt":
                    afterCount += 1
                    nxt = nxt.next
                elif tag == "dd":
                    nxt = nxt.next
                else:
                    break
            total = idx + afterCount
            return (idx, total, idx == total)
        except Exception:
            pass
        return None

    def _getObjectText(self, obj):
        """Vrátí textový obsah objektu.
        Nejdřív zkusí rozsah přes treeInterceptor (ti.makeTextInfo(obj)) -
        ten je ohraničený přesně hranicí objektu v dokumentu virtuálního
        bufferu. To je spolehlivější než obj.makeTextInfo(POSITION_ALL)
        pro dt/dd: v Chrome sdílí obě nejednoznačnou roli TEXTFRAME (viz
        _getHTMLTag), a POSITION_ALL přímo na objektu se u nich neohraničí
        spolehlivě - přeteče až do sousedního dt/dd (ověřeno naživo: text
        dt obsahoval i celou definici navazujícího dd)."""
        ti = self._getActiveBrowserTI()
        if ti is not None:
            try:
                text = ti.makeTextInfo(obj).text
                if text:
                    return text.strip()
            except Exception:
                pass
        try:
            info = obj.makeTextInfo(textInfos.POSITION_ALL)
            text = info.text
            return text.strip() if text else ""
        except Exception:
            try:
                return obj.name or ""
            except Exception:
                return ""

    def _getActiveBrowserTI(self):
        """Vrátí treeInterceptor, pokud jsme v prohlížecím režimu, jinak None.
        Nevyžaduje konkrétní prohlížeč — funguje s libovolným BrowseMode TI."""
        try:
            obj = api.getFocusObject()
            ti = obj.treeInterceptor
        except Exception:
            return None
        if not (isinstance(ti, browseMode.BrowseModeDocumentTreeInterceptor)
                and not ti.passThrough):
            return None
        return ti

    def _getCaretObject(self, ti):
        """Vrátí NVDAObject na pozici strojku (caret) v treeInterceptoru."""
        try:
            info = ti.makeTextInfo(textInfos.POSITION_CARET)
            return info.NVDAObjectAtStart
        except Exception:
            return None

    def _silentlyFindNextNode(self, ti, itemType, forward, fromInfo):
        """Tichý výhled na další uzel daného typu (bez pohybu kurzoru a řeči).
        Používá interní NVDA API _iterNodesByType. Vrací TextInfo nebo None."""
        direction = "next" if forward else "previous"
        try:
            gen = ti._iterNodesByType(itemType, direction, fromInfo)
            node = next(gen)
            return node.textInfo
        except StopIteration:
            return None
        except Exception:
            return None

    def _speakDlPair(self, dtObj, ddObj, dl, idx, total, isLast,
                     prefixCountMsg=None, forceCount=False):
        """Vysloví pár termín/definice s volitelným počtem párů na začátku
        a s LIA oznamovacími doplňky (pořadí, poslední položka, pípnutí)."""
        dtText = self._getObjectText(dtObj) if dtObj else ""
        ddText = self._getObjectText(ddObj) if ddObj else ""
        sep = _getPairSeparator()
        pair = "{term} {dt}{sep}{definition} {dd}".format(
            term=_getTermText(), dt=dtText,
            sep=sep, definition=_getDefinitionText(), dd=ddText
        )

        parts_before = []
        parts_after = []

        if prefixCountMsg:
            parts_before.append(prefixCountMsg)

        # Pořadí (dle nastavení countDl a countPosition)
        if idx is not None and total is not None and (getConf("countDl") or forceCount):
            posMsg = self._formatCountNumber(idx, total, forDl=True)
            if getConf("countPosition") == 0:
                parts_before.append(posMsg)
            else:
                parts_after.append(posMsg)

        # Poslední položka (dle nastavení)
        if isLast and getConf("autoAnnounce") and getConf("announcementMode") in (0, 2):
            liMsg = self._lastItemMessage(idx, total)
            if getConf("lastItemPosition") == 0:
                parts_before.append(liMsg)
            else:
                parts_after.append(liMsg)

        # Sestavení zprávy
        msg_parts = parts_before + [pair] + parts_after

        # Pípnutí PŘED řečí — aby nebylo překryto TTS syntetizérem
        # (ui.message spouští TTS asynchronně; beep spuštěný po ui.message hraje
        #  zároveň s TTS a je překryt → voláme ho dříve)
        if isLast and getConf("autoAnnounce") and getConf("announcementMode") in (1, 2):
            tones.beep(getConf("beepFrequency"), getConf("beepDuration"))

        ui.message(", ".join(p for p in msg_parts if p))

    def _jumpIntoNearestDl(self, forward, ti, wholePair):
        """Tichý výhled používaný I/Shift+I, když stojíme mimo jakýkoli <dl>.

        Nativní quicknav "další/předchozí položka seznamu" prvky uvnitř <dl>
        (dt/dd) vůbec neprochází — <dl> má roli DEFINITIONLIST, ne LIST — takže
        by ho beze zbytku přeskočil. Tiše proto ověříme, jestli není <dl> blíž
        než další skutečná <li>; pokud ano, skočíme na jeho okrajový prvek a
        oznámíme ho: celý pár (wholePair=True, párový režim), nebo jen jeden
        termín/definici (wholePair=False, jednotlivý režim). V jednotlivém
        režimu dopředu přistaneme na prvním <dt>, dozadu na posledním <dd> —
        aby další stisk I/Shift+I plynule pokračoval po jednotlivých prvcích
        dovnitř (poslední <dt> by jinak dozadu přeskočilo své <dd>).

        Vrací True, pokud skok proběhl (volající pak už nic nedělá), jinak False.
        """
        try:
            fromInfo = ti.selection.copy()
        except Exception:
            return False
        try:
            listInfo = self._silentlyFindNextNode(ti, "list", forward, fromInfo)
            if listInfo is None:
                return False
            try:
                listObj = listInfo.NVDAObjectAtStart
                foundDl = (listObj if self._isDlObject(listObj)
                           else self._getDlAncestor(listObj))
            except Exception:
                foundDl = None
            if foundDl is None:
                return False
            # Je <dl> blíž (nebo shodně) než další skutečná <li>?
            itemInfo = self._silentlyFindNextNode(ti, "listItem", forward, fromInfo)
            if itemInfo is not None:
                try:
                    cmp = listInfo.compareEndPoints(itemInfo, "startToStart")
                    closer = (cmp <= 0) if forward else (cmp >= 0)
                except Exception:
                    closer = True
                if not closer:
                    return False
            edgeDT = (self._getFirstDT(foundDl) if forward
                      else self._getLastDT(foundDl))
            if edgeDT is None:
                return False
            cnt = self._countDlPairs(foundDl)

            if wholePair or forward:
                target = edgeDT
            else:
                target = self._findMatchingDD(edgeDT) or edgeDT

            try:
                info = ti.makeTextInfo(target)
                info.collapse()
                ti.selection = info
            except Exception as e:
                log.debug("lastItemAnnouncer: dl jump caret: %r" % e)

            speech.cancelSpeech()
            self._lastDlObj = foundDl

            if wholePair:
                ddObj = self._findMatchingDD(edgeDT)
                idx, total, isLast = (
                    self._getDlPairInfo(edgeDT) or (None, None, False))
                self._lastDlPairObj = edgeDT
                if isLast:
                    self._lastDlAnnouncedPairDT = edgeDT
                self._speakDlPair(edgeDT, ddObj, foundDl, idx, total, isLast,
                                  prefixCountMsg=_dlListAnnouncement(cnt))
            else:
                tag = "dt" if target is edgeDT else "dd"
                self._announceDlElement(
                    tag, target, prefixCountMsg=_dlListAnnouncement(cnt))
            return True
        except Exception as e:
            log.debug("lastItemAnnouncer: dl lookahead error: %r" % e)
            return False

    # ── Navigace I/Shift+I v definičních seznamech ───────────────────────────

    def _handleDlItemNav(self, gesture, forward):
        """Zpracuje stisk I nebo Shift+I s podporou definičních seznamů.
        Zjistí sdílený kontext (jsme v prohlížeči? v dl? na dt/dd?) a podle
        nastavení dlWholePairMode předá dál buď _handleDlPairNav (celý pár
        najednou), nebo _handleDlElementNav (po jednom termínu/definici)."""
        ti = self._getActiveBrowserTI()
        if ti is None:
            # Mimo prohlížecí režim nemá I/L jako quicknav klávesa žádný
            # nativní význam - gesture.send() je zde v pořádku.
            gesture.send()
            return

        nativeScriptName = (
            "script_nextListItem" if forward else "script_previousListItem"
        )
        boundScript = getattr(ti, nativeScriptName, None)

        if not getConf("enabled") or not getConf("defListEnabled"):
            # Vypnuto - chováme se přesně jako nativní NVDA quicknav "další/
            # předchozí položka seznamu". gesture.send() by tu NEfungovalo:
            # jednopísmenné quicknav klávesy nemají mimo NVDA žádný význam,
            # takže by se jen bezvýsledně poslaly do stránky/OS místo toho,
            # aby spustily nativní příkaz NVDA.
            if boundScript is not None:
                try:
                    boundScript(gesture)
                except Exception as e:
                    log.debug("lastItemAnnouncer: native list item (disabled): %r" % e)
                    gesture.send()
            else:
                gesture.send()
            return

        startObj = self._getCaretObject(ti)
        try:
            _r = getattr(startObj, "role", "?")
            _a = getattr(startObj, "IA2Attributes", {}) or {}
            log.info("lastItemAnnouncer I: startObj role=%r ia2tag=%r" % (_r, _a.get("tag", "–")))
        except Exception as _e:
            log.info("lastItemAnnouncer I: startObj log err %r" % _e)

        # ── Detekce: jsme uvnitř dt nebo dd? ─────────────────────────────────
        startDtDd = self._climbToDtOrDd(startObj)
        dl = self._getDlAncestor(startObj) if startDtDd is None else self._getDlAncestor(startDtDd[1])
        log.info("lastItemAnnouncer I: startDtDd=%r dl=%r" % (
            None if startDtDd is None else startDtDd[0], dl is not None))

        if getConf("dlWholePairMode"):
            self._handleDlPairNav(gesture, forward, ti, boundScript, startDtDd, dl)
        else:
            self._handleDlElementNav(gesture, forward, ti, boundScript, startDtDd, dl)

    def _handleDlPairNav(self, gesture, forward, ti, boundScript, startDtDd, dl):
        """I/Shift+I v režimu 'celý pár najednou': přeskakuje mezi celými
        páry termín/definice a čte je dohromady jednou zprávou."""
        # ── Nejsme v dl: možná dl leží mezi námi a dalším li ─────────────────
        if startDtDd is None and dl is None:
            if self._jumpIntoNearestDl(forward, ti, wholePair=True):
                return
            if boundScript is not None:
                try:
                    boundScript(gesture)
                except Exception as e:
                    log.debug("lastItemAnnouncer: native list item: %r" % e)
                    gesture.send()
            else:
                gesture.send()
            return

        # ── Jsme v dl: navigujeme mezi dt páry ───────────────────────────────
        # Zjistíme aktuální dt (startDtDd jsme již zjistili výše)
        if startDtDd is not None:
            tag, pairObj = startDtDd
            curDT = (pairObj if tag == "dt" else self._findMatchingDT(pairObj))
        else:
            curDT = None

        nextDT = (
            self._findNextDT(curDT) if forward
            else self._findPrevDT(curDT)
        )

        if nextDT is None:
            # Dosáhli jsme konce dl – pokusíme se nativně přejít dál
            if boundScript is not None:
                try:
                    boundScript(gesture)
                except Exception:
                    gesture.send()
            else:
                gesture.send()
            return

        # Posun kurzoru na nextDT
        try:
            info = ti.makeTextInfo(nextDT)
            info.collapse()
            ti.selection = info
        except Exception as e:
            log.debug("lastItemAnnouncer: dl pair move caret: %r" % e)
            return

        ddObj = self._findMatchingDD(nextDT)
        pairInfo = self._getDlPairInfo(nextDT)
        idx, total, isLast = pairInfo or (None, None, False)

        # Potlačíme hook pro tento pár (oznamujeme sami)
        self._lastDlPairObj = nextDT
        self._lastDlObj = dl
        if isLast:
            self._lastDlAnnouncedPairDT = nextDT

        speech.cancelSpeech()
        self._speakDlPair(nextDT, ddObj, dl, idx, total, isLast)

    def _handleDlElementNav(self, gesture, forward, ti, boundScript, startDtDd, dl):
        """I/Shift+I v režimu 'jednotlivě' (výchozí): krok po jednom termínu
        nebo definici, každý s vlastním popiskem - stejná zrnitost jako
        nativní 'další/předchozí položka seznamu'. Mimo jakýkoli <dl> se
        stejně jako v párovém režimu tiše ověří, jestli není <dl> blíž než
        další <li>, a pokud ano, skočí se dovnitř (viz _jumpIntoNearestDl) -
        jinak by nativní quicknav <dl> úplně přeskočil, protože dt/dd nejsou
        skutečné položky seznamu."""
        if startDtDd is None and dl is None:
            if self._jumpIntoNearestDl(forward, ti, wholePair=False):
                return
            if boundScript is not None:
                try:
                    boundScript(gesture)
                except Exception:
                    gesture.send()
            else:
                gesture.send()
            return

        if startDtDd is not None:
            curTag, curObj = startDtDd
            if curObj == self._lastElementNavObj:
                # Poslední akce, co nás sem posunula, byl sám krok "po
                # jednom" - pokračujeme dál na další/předchozí prvek.
                nxt = (
                    self._findNextDtOrDd(curObj) if forward
                    else self._findPrevDtOrDd(curObj)
                )
            else:
                # Sem jsme se dostali jinak než krokováním po I/Shift+I
                # (L, šipky, přímý skok) - první stisk přečte AKTUÁLNÍ
                # prvek, teprve další stisk posune dál. Bez tohohle by po
                # L (které nás postaví přímo na první dt a celý pár už
                # přečte) první I skočilo rovnou na definici, protože dt
                # by se bral jako už "vyřízený".
                nxt = (curTag, curObj)
        else:
            # Jsme přímo v dl, ale mimo dt/dd (např. na samotném <dl>) -
            # začni od první/poslední dvojice.
            edgeDT = self._getFirstDT(dl) if forward else self._getLastDT(dl)
            nxt = ("dt", edgeDT) if edgeDT is not None else None

        if nxt is None:
            # Konec dl - zkusíme nativně přejít dál na další skutečnou položku.
            if boundScript is not None:
                try:
                    boundScript(gesture)
                except Exception:
                    gesture.send()
            else:
                gesture.send()
            return

        tag, obj = nxt

        try:
            info = ti.makeTextInfo(obj)
            info.collapse()
            ti.selection = info
        except Exception as e:
            log.debug("lastItemAnnouncer: dl element move caret: %r" % e)
            return

        self._lastDlObj = dl
        speech.cancelSpeech()
        self._announceDlElement(tag, obj)

    def _announceDlElement(self, tag, obj, prefixCountMsg=None):
        """Ohlásí jeden termín nebo definici (popisek + text), volitelně s
        prefixem (např. oznámení počtu párů při vstupu do nového dl přes
        L v jednotlivém režimu). Řeší i počítání pořadí (countDl) a
        pípnutí/řeč 'poslední položka' - to jednou za poslední PÁR, na tom
        z prvků dt/dd, který navigace potká první (viz níže).
        Nehýbe kurzorem ani nevolá speech.cancelSpeech() - to má na
        starosti volající, protože se to liší podle kontextu (I vs L)."""
        # Potlačíme hook pro tuhle položku (oznamujeme sami)
        self._lastDlPairObj = obj
        self._lastElementNavObj = obj

        dtObj = obj if tag == "dt" else self._findMatchingDT(obj)
        pairInfo = self._getDlPairInfo(dtObj) if dtObj is not None else None
        idx, total, isLast = pairInfo or (None, None, False)

        label = _getTermText() if tag == "dt" else _getDefinitionText()
        text = self._getObjectText(obj)

        parts_before, parts_after = [], []
        if prefixCountMsg:
            parts_before.append(prefixCountMsg)

        if idx is not None and total is not None and getConf("countDl"):
            posMsg = self._formatCountNumber(idx, total, forDl=True)
            if getConf("countPosition") == 0:
                parts_before.append(posMsg)
            else:
                parts_after.append(posMsg)

        # "Poslední položka" (řeč/pípnutí) patří poslednímu PÁRU dt+dd jako
        # celku a ozve se jen jednou - na tom z prvků, který navigace potká
        # první: dopředu (I) na posledním dt, dozadu (Shift+I) na posledním
        # dd. Stejně to dělá i šipková navigace přes háček speakTextInfo a
        # párový režim; dedup přes _lastDlAnnouncedPairDT (klíčem je vždy dt
        # páru) zajistí, že druhý prvek téhož páru už znovu nepípne.
        doBeep = False
        alreadyAnnounced = (
            dtObj is not None
            and self._lastDlAnnouncedPairDT is not None
            and dtObj == self._lastDlAnnouncedPairDT
        )
        if isLast and not alreadyAnnounced and getConf("autoAnnounce"):
            if dtObj is not None:
                self._lastDlAnnouncedPairDT = dtObj
            mode = getConf("announcementMode")
            if mode in (0, 2):
                liMsg = self._lastItemMessage(idx, total)
                if getConf("lastItemPosition") == 0:
                    parts_before.append(liMsg)
                else:
                    parts_after.append(liMsg)
            if mode in (1, 2):
                doBeep = True
        elif (dtObj is not None and self._lastDlAnnouncedPairDT is not None
                and dtObj != self._lastDlAnnouncedPairDT):
            # Odešli jsme od naposledy oznámeného posledního páru - zrušíme
            # příznak, aby se při návratu na poslední termín oznámení/
            # pípnutí ozvalo znovu.
            self._lastDlAnnouncedPairDT = None

        # Pípnutí PŘED řečí, ze stejného důvodu jako v _speakDlPair - jinak
        # by ho asynchronní TTS z ui.message překrylo.
        if doBeep:
            tones.beep(getConf("beepFrequency"), getConf("beepDuration"))
        ui.message(", ".join(
            p for p in (parts_before + [label + " " + text] + parts_after) if p
        ))

    # ── Navigace L/Shift+L pro definiční seznamy ─────────────────────────────

    def _handleListNav(self, gesture, forward):
        """Zpracuje L nebo Shift+L; opraví oznámení počtu u <dl>."""
        ti = self._getActiveBrowserTI()
        if ti is None:
            # Mimo prohlížecí režim nemá L jako quicknav klávesa žádný
            # nativní význam - gesture.send() je zde v pořádku.
            gesture.send()
            return

        scriptName = "script_nextList" if forward else "script_previousList"
        boundScript = getattr(ti, scriptName, None)
        if boundScript is None:
            gesture.send()
            return

        # Necháme NVDA nejprve navigovat normálně (vždy se něco řekne).
        # Tohle proběhne VŽDY, i když je doplněk/dl podpora vypnutá -
        # gesture.send() by tu nefungovalo (jednopísmenné quicknav klávesy
        # nemají mimo NVDA žádný význam), takže vypnutí by jinak úplně
        # rozbilo nativní navigaci L/Shift+L.
        try:
            boundScript(gesture)
        except Exception as e:
            log.debug("lastItemAnnouncer: L native script: %r" % e)
            return

        if not getConf("enabled") or not getConf("defListEnabled"):
            return

        obj = self._getCaretObject(ti)
        try:
            _r = getattr(obj, "role", "?")
            _a = getattr(obj, "IA2Attributes", {}) or {}
            log.info("lastItemAnnouncer L: obj role=%r ia2tag=%r isDl=%r" % (
                _r, _a.get("tag", "–"), self._isDlObject(obj)))
        except Exception as _e:
            log.info("lastItemAnnouncer L: obj log err %r" % _e)
        # Zjisti dl: nejprve přímá detekce objektu pod kurzorem, pak strom nahoru
        if self._isDlObject(obj):
            dl = obj
        else:
            dl = self._getDlAncestor(obj)
        if dl is None:
            # Normální seznam (ul/ol): NVDA oznámení je správné
            return

        # Je to <dl>: přerušíme a nahradíme správným počtem + prvním
        # termínem (jednotlivý režim) nebo celým prvním párem (párový režim)
        try:
            speech.cancelSpeech()
            cnt = self._countDlPairs(dl)
            firstDT = self._getFirstDT(dl) if forward else self._getLastDT(dl)
            self._lastDlObj = dl
            if firstDT is not None:
                if getConf("dlWholePairMode"):
                    ddObj = self._findMatchingDD(firstDT)
                    pairInfo = self._getDlPairInfo(firstDT)
                    idx, total, isLast = pairInfo or (None, None, False)
                    self._lastDlPairObj = firstDT
                    if isLast:
                        self._lastDlAnnouncedPairDT = firstDT
                    self._speakDlPair(
                        firstDT, ddObj, dl, idx, total, isLast,
                        prefixCountMsg=_dlListAnnouncement(cnt))
                else:
                    self._announceDlElement(
                        "dt", firstDT, prefixCountMsg=_dlListAnnouncement(cnt))
            else:
                self._lastDlPairObj = None
                ui.message(_dlListAnnouncement(cnt))
        except Exception as e:
            log.debug("lastItemAnnouncer: L dl announce: %r" % e)

    # ── Detekce položky seznamu (LIA – ul/ol) ─────────────────────────────────

    def _climbToListItem(self, obj):
        cur = obj
        depth = 0
        while cur is not None and depth < 12:
            try:
                if cur.role == controlTypes.Role.LISTITEM:
                    return cur
            except Exception:
                pass
            try:
                cur = cur.parent
            except Exception:
                break
            depth += 1
        return None

    def _getListContainer(self, item):
        cur = item
        depth = 0
        while cur is not None and depth < 4:
            try:
                if cur.role == controlTypes.Role.LIST:
                    return cur
            except Exception:
                pass
            try:
                cur = cur.parent
            except Exception:
                break
            depth += 1
        return None

    def _isOrderedList(self, container):
        if container is None:
            return None
        try:
            ia2 = getattr(container, "IA2Attributes", None)
            if ia2:
                tag = ia2.get("tag", "").lower()
                if tag == "ol":
                    return True
                if tag == "ul":
                    return False
        except Exception:
            pass
        return None

    def _infoFromItem(self, item):
        if item is None:
            return None
        try:
            posInfo = item.positionInfo or {}
            idx = posInfo.get("indexInGroup")
            total = posInfo.get("similarItemsInGroup")
            if idx is not None and total is not None and total > 0:
                return (idx, total, idx == total)
        except Exception:
            pass
        try:
            parent = item.parent
            if parent is not None:
                items = [c for c in parent.children
                         if c.role == controlTypes.Role.LISTITEM]
                total = len(items)
                for i, child in enumerate(items, start=1):
                    if child == item:
                        return (i, total, i == total)
        except Exception:
            pass
        return None

    def _getLevel(self, item):
        if item is None:
            return None
        try:
            posInfo = item.positionInfo or {}
            level = posInfo.get("level")
            if level is not None and level > 0:
                return level
        except Exception:
            pass
        return None

    def _itemKey(self, item):
        try:
            return (id(item.parent), item.positionInfo.get("indexInGroup"))
        except Exception:
            return id(item)

    # ── Formátování ───────────────────────────────────────────────────────────

    def _formatCountNumber(self, idx, total, forDl=False):
        """Formátuje pořadí pro počítání (platí pro všechny položky).
        Používá countFormat; při forDl=True a fmt=0 říká 'definice X z Y'."""
        fmt = getConf("countFormat")
        if fmt == 3:  # Vlastní
            template = getConf("customFormat") or "%a/%s"
            result = template.replace("%a", str(idx)).replace("%s", str(total))
            result = result.replace("{index}", str(idx)).replace("{total}", str(total))
            return result
        if fmt == 1:
            return _("{index}/{total}").format(index=idx, total=total)
        if fmt == 2:
            return _("{index}. of {total}").format(index=idx, total=total)
        # fmt=0: výchozí
        if forDl:
            return _("definition {index} of {total}").format(index=idx, total=total)
        return _("item {index} of {total}").format(index=idx, total=total)

    def _formatNumber(self, idx, total):
        fmt = getConf("lastItemFormat")
        if fmt == 4:
            template = getConf("customFormat") or "%a/%s"
            result = template
            result = result.replace("%a", str(idx)).replace("%s", str(total))
            result = result.replace("{index}", str(idx)).replace("{total}", str(total))
            return result
        if fmt == 2:
            return _("{index}/{total}").format(index=idx, total=total)
        if fmt == 3:
            return _("{index}. of {total}").format(index=idx, total=total)
        return _("item {index} of {total}").format(index=idx, total=total)

    def _lastItemMessage(self, idx, total):
        if getConf("lastItemFormat") == 0:
            return _("Last list item")
        return self._formatNumber(idx, total)

    def _countMessage(self, item, idx, total):
        container = self._getListContainer(item)
        isOrdered = self._isOrderedList(container)
        # isOrdered: True=ol, False=ul, None=dl
        if isOrdered is True and not getConf("countOl"):
            return None
        if isOrdered is False and not getConf("countUl"):
            return None
        if isOrdered is None and not getConf("countDl"):
            return None
        # _formatCountNumber (countFormat) - NE _formatNumber (lastItemFormat),
        # to je jiné, na "poslední položku" vázané nastavení formátu.
        return self._formatCountNumber(idx, total, forDl=(isOrdered is None))

    def _levelMessage(self, item):
        levelMode = getConf("levelMode")
        if levelMode == 0:
            return None
        level = self._getLevel(item)
        if level is None:
            return None
        threshold = 2 if levelMode == 1 else getConf("levelThreshold")
        if level >= threshold:
            return _("Level {level}").format(level=level)
        return None

    # ── Oznámení v aplikacích (focus mode) ────────────────────────────────────

    def _announce(self, idx=None, total=None):
        mode = getConf("announcementMode")
        if mode in (1, 2):
            tones.beep(getConf("beepFrequency"), getConf("beepDuration"))
        if mode in (0, 2):
            if idx is not None and total is not None:
                ui.message(self._lastItemMessage(idx, total))
            else:
                ui.message(_("Last list item"))

    def event_gainFocus(self, obj, nextHandler):
        self._patchSpeech()
        if getConf("enabled") and getConf("autoAnnounce") and getConf("announceInApps"):
            item = self._climbToListItem(obj)
            if item is not None:
                listInfo = self._infoFromItem(item)
                if listInfo and listInfo[2]:
                    idx, total, _isLast = listInfo
                    key = self._itemKey(item)
                    if key != self._lastAnnouncedKey:
                        self._lastAnnouncedKey = key
                        self._announce(idx, total)
        nextHandler()

    # ── Získání aktuální položky ──────────────────────────────────────────────

    def _getBrowseModeObject(self):
        focus = api.getFocusObject()
        ti = getattr(focus, "treeInterceptor", None)
        if ti is None or not getattr(ti, "isReady", False):
            return None
        if getattr(ti, "passThrough", True):
            return None
        try:
            info = ti.makeTextInfo(textInfos.POSITION_CARET)
            info.expand(textInfos.UNIT_CHARACTER)
            return info.NVDAObjectAtStart
        except Exception:
            return None

    def _getCurrentItem(self):
        """Vrátí aktuální položku seznamu nebo None."""
        bmObj = self._getBrowseModeObject()
        if bmObj is not None:
            item = self._climbToListItem(bmObj)
            if item is not None:
                return item
        focus = api.getFocusObject()
        return self._climbToListItem(focus)

    def _getCurrentInfo(self):
        item = self._getCurrentItem()
        return self._infoFromItem(item)

    # ── Skok na první/poslední položku ────────────────────────────────────────

    def _moveToItem(self, target):
        """Přejde na první nebo poslední položku aktuálního seznamu.
        Rozlišuje dl (dt páry) a ul/ol (li položky)."""

        # Zjistíme, zda jsme v dl
        if getConf("defListEnabled"):
            bmObj = self._getBrowseModeObject()
            if bmObj is None:
                bmObj = api.getFocusObject()
            dtDd = self._climbToDtOrDd(bmObj)
            if dtDd is not None:
                _tag, pairObj = dtDd
                dl = self._getDlAncestor(pairObj)
                if dl is not None:
                    self._moveToItemInDl(dl, target)
                    return

        # Standardní ul/ol cesta
        item = self._getCurrentItem()
        if item is None:
            ui.message(_("Not in a list"))
            return
        container = self._getListContainer(item)
        if container is None:
            ui.message(_("Not in a list"))
            return
        try:
            items = [c for c in container.children
                     if c.role == controlTypes.Role.LISTITEM]
        except Exception:
            items = []
        if not items:
            ui.message(_("Not in a list"))
            return
        dest = items[0] if target == "first" else items[-1]

        posMsg = None
        isLastDest = False
        idx = total = None
        destInfo = self._infoFromItem(dest)
        if destInfo is not None:
            idx, total, isLastDest = destInfo
            posMsg = self._formatNumber(idx, total)
        levelMsg = self._levelMessage(dest)
        destLevel = self._getLevel(dest)

        # "Poslední položka" (řeč/pípnutí) i při cíleném skoku na poslední
        # položku - jinak by announcementMode/lastItemPosition neměly na
        # tenhle příkaz žádný vliv (na rozdíl od _moveToItemInDl, který to
        # už dělá správně). Respektuje autoAnnounce stejně jako všechny
        # ostatní "poslední položka" oznámení v doplňku.
        lastItemMsg = None
        doBeepMove = False
        if isLastDest and getConf("autoAnnounce"):
            mode = getConf("announcementMode")
            if mode in (0, 2):
                lastItemMsg = self._lastItemMessage(idx, total)
            if mode in (1, 2):
                doBeepMove = True

        focus = api.getFocusObject()
        ti = getattr(focus, "treeInterceptor", None)
        if ti is not None and getattr(ti, "isReady", False) and not getattr(ti, "passThrough", True):
            try:
                fullInfo = ti.makeTextInfo(dest)
                caret = fullInfo.copy()
                caret.collapse()
                ti.selection = caret
                self._lastSpokenItemRange = fullInfo.copy()
                self._lastLevel = destLevel
                speech.cancelSpeech()
                # Pípnutí PŘED řečí - asynchronní TTS z ui.message/speakMessage
                # by ho jinak překrylo (stejný důvod jako jinde v doplňku).
                if doBeepMove:
                    tones.beep(getConf("beepFrequency"), getConf("beepDuration"))
                if posMsg:
                    speech.speakMessage(posMsg)
                if lastItemMsg and getConf("lastItemPosition") == 0:
                    speech.speakMessage(lastItemMsg)
                if levelMsg and getConf("levelPosition") == 0:
                    speech.speakMessage(levelMsg)
                speech.speakTextInfo(
                    fullInfo, reason=controlTypes.OutputReason.CARET)
                if levelMsg and getConf("levelPosition") == 1:
                    speech.speakMessage(levelMsg)
                if lastItemMsg and getConf("lastItemPosition") == 1:
                    speech.speakMessage(lastItemMsg)
                return
            except Exception as e:
                log.debug("lastItemAnnouncer: move (web) failed: %r" % e)
        try:
            api.setNavigatorObject(dest)
            speech.cancelSpeech()
            if doBeepMove:
                tones.beep(getConf("beepFrequency"), getConf("beepDuration"))
            if posMsg:
                speech.speakMessage(posMsg)
            if lastItemMsg and getConf("lastItemPosition") == 0:
                speech.speakMessage(lastItemMsg)
            if levelMsg and getConf("levelPosition") == 0:
                speech.speakMessage(levelMsg)
            if controlTypes.State.FOCUSABLE in dest.states:
                dest.setFocus()
            else:
                speech.speakObject(dest, reason=controlTypes.OutputReason.CARET)
            if levelMsg and getConf("levelPosition") == 1:
                speech.speakMessage(levelMsg)
            if lastItemMsg and getConf("lastItemPosition") == 1:
                speech.speakMessage(lastItemMsg)
        except Exception as e:
            log.debug("lastItemAnnouncer: move (app) failed: %r" % e)

    def _moveToItemInDl(self, dl, target):
        """Přejde na první nebo poslední dt pár v definičním seznamu."""
        destDT = (
            self._getFirstDT(dl) if target == "first"
            else self._getLastDT(dl)
        )
        if destDT is None:
            ui.message(_("Not in a list"))
            return

        ddObj = self._findMatchingDD(destDT)
        pairInfo = self._getDlPairInfo(destDT)
        idx, total, isLast = pairInfo or (None, None, False)

        focus = api.getFocusObject()
        ti = getattr(focus, "treeInterceptor", None)
        if (ti is not None and getattr(ti, "isReady", False)
                and not getattr(ti, "passThrough", True)):
            try:
                info = ti.makeTextInfo(destDT)
                caret = info.copy()
                caret.collapse()
                ti.selection = caret
                self._lastDlPairObj = destDT
                self._lastDlObj = dl
                if isLast:
                    self._lastDlAnnouncedPairDT = destDT
                speech.cancelSpeech()
                self._speakDlPair(destDT, ddObj, dl, idx, total, isLast)
                return
            except Exception as e:
                log.debug("lastItemAnnouncer: dl move (web) failed: %r" % e)
        # Aplikace
        try:
            api.setNavigatorObject(destDT)
            if isLast:
                self._lastDlAnnouncedPairDT = destDT
            speech.cancelSpeech()
            self._speakDlPair(destDT, ddObj, dl, idx, total, isLast)
        except Exception as e:
            log.debug("lastItemAnnouncer: dl move (app) failed: %r" % e)

    # ── Oznámení pozice + čtení položky (ul/ol) ───────────────────────────────

    def _speakItemWithPosition(self, item, idx, total, isLast):
        posMsg = self._formatNumber(idx, total)

        lastItemBefore = None
        lastItemAfter = None
        if isLast:
            suffix = _("last item")
            if getConf("lastItemPosition") == 0:
                lastItemBefore = suffix
            else:
                lastItemAfter = suffix

        levelMsg = self._levelMessage(item)
        levelBefore = None
        levelAfter = None
        if levelMsg:
            if getConf("levelPosition") == 0:
                levelBefore = levelMsg
            else:
                levelAfter = levelMsg

        beforeParts = []
        if levelBefore:
            beforeParts.append(levelBefore)
        beforeParts.append(posMsg)
        if lastItemBefore:
            beforeParts.append(lastItemBefore)
        spokenBefore = ", ".join(beforeParts)

        afterParts = []
        if levelAfter:
            afterParts.append(levelAfter)
        if lastItemAfter:
            afterParts.append(lastItemAfter)
        spokenAfter = ", ".join(afterParts) if afterParts else None

        quietReason = getattr(controlTypes.OutputReason, "QUERY", None)
        if quietReason is None:
            quietReason = getattr(
                controlTypes.OutputReason, "MESSAGE",
                getattr(controlTypes.OutputReason, "CARET"))

        focus = api.getFocusObject()
        ti = getattr(focus, "treeInterceptor", None)
        if ti is not None and getattr(ti, "isReady", False) and not getattr(ti, "passThrough", True):
            try:
                itemInfo = ti.makeTextInfo(item)
                self._lastSpokenItemRange = itemInfo.copy()
                speech.cancelSpeech()
                speech.speakMessage(spokenBefore)
                speech.speakTextInfo(itemInfo, reason=quietReason)
                if spokenAfter:
                    speech.speakMessage(spokenAfter)
                return
            except Exception as e:
                log.debug("lastItemAnnouncer: speak item+pos (web) failed: %r" % e)

        try:
            speech.cancelSpeech()
            speech.speakMessage(spokenBefore)
            speech.speakObject(item, reason=quietReason)
            if spokenAfter:
                speech.speakMessage(spokenAfter)
        except Exception as e:
            log.debug("lastItemAnnouncer: speak item+pos (app) failed: %r" % e)
            ui.message(spokenBefore)

    # ── Skripty ───────────────────────────────────────────────────────────────

    @script(
        description=_(
            "Announce the current item's position and read the whole item: "
            "the position in the chosen format, then the entire item "
            "content; if applicable, the \"last item\" indication and the "
            "nesting level (when level announcement is configured) are "
            "each placed before or after according to their own "
            "announcement position settings"),
        category=_("Last Item Announcer"),
    )
    def script_announcePosition(self, gesture):
        if not getConf("enabled"):
            ui.message(_("Last Item Announcer is disabled"))
            return

        # DL kontext?
        if getConf("defListEnabled"):
            bmObj = self._getBrowseModeObject() or api.getFocusObject()
            dtDd = self._climbToDtOrDd(bmObj)
            if dtDd is not None:
                _tag, pairObj = dtDd
                dl = self._getDlAncestor(pairObj)
                dtObj = (pairObj if _tag == "dt"
                         else self._findMatchingDT(pairObj))
                if dtObj is not None:
                    ddObj = self._findMatchingDD(dtObj)
                    pairInfo = self._getDlPairInfo(dtObj)
                    idx, total, isLast = pairInfo or (None, None, False)
                    speech.cancelSpeech()
                    # forceCount=True: pozice se oznamuje vždy (bez ohledu na countDl)
                    self._speakDlPair(dtObj, ddObj, dl, idx, total, isLast,
                                     forceCount=True)
                    return

        item = self._getCurrentItem()
        listInfo = self._infoFromItem(item)
        if listInfo is None:
            ui.message(_("Not in a list"))
            return
        idx, total, isLast = listInfo
        self._speakItemWithPosition(item, idx, total, isLast)

    @script(
        description=_("Toggle Last Item Announcer on or off"),
        category=_("Last Item Announcer"),
    )
    def script_toggle(self, gesture):
        current = getConf("enabled")
        setConf("enabled", not current)
        if not current:
            ui.message(_("Last Item Announcer enabled"))
        else:
            ui.message(_("Last Item Announcer disabled"))

    @script(
        description=_("Move to the first item of the current list"),
        category=_("Last Item Announcer"),
    )
    def script_moveToFirst(self, gesture):
        if not getConf("enabled"):
            ui.message(_("Last Item Announcer is disabled"))
            return
        self._moveToItem("first")

    @script(
        description=_("Move to the last item of the current list"),
        category=_("Last Item Announcer"),
    )
    def script_moveToLast(self, gesture):
        if not getConf("enabled"):
            ui.message(_("Last Item Announcer is disabled"))
            return
        self._moveToItem("last")

    @script(
        description=_(
            "Announce only the current item's position number in the chosen "
            "format, together with the nesting level if level announcement "
            "is configured (placed before or after the position according "
            "to the level announcement position setting), without reading "
            "the item content"),
        category=_("Last Item Announcer"),
    )
    def script_announceNumber(self, gesture):
        if not getConf("enabled"):
            ui.message(_("Last Item Announcer is disabled"))
            return

        # DL kontext?
        if getConf("defListEnabled"):
            bmObj = self._getBrowseModeObject() or api.getFocusObject()
            dtDd = self._climbToDtOrDd(bmObj)
            if dtDd is not None:
                _tag, pairObj = dtDd
                dtObj = (pairObj if _tag == "dt"
                         else self._findMatchingDT(pairObj))
                if dtObj is not None:
                    pairInfo = self._getDlPairInfo(dtObj)
                    if pairInfo:
                        idx, total, _isLast = pairInfo
                        ui.message(self._formatCountNumber(idx, total, forDl=True))
                        return

        item = self._getCurrentItem()
        listInfo = self._infoFromItem(item)
        if listInfo is None:
            ui.message(_("Not in a list"))
            return
        idx, total, isLast = listInfo
        posMsg = self._formatNumber(idx, total)
        levelMsg = self._levelMessage(item)
        if levelMsg:
            if getConf("levelPosition") == 0:
                posMsg = levelMsg + ", " + posMsg
            else:
                posMsg = posMsg + ", " + levelMsg
        ui.message(posMsg)

    @script(
        description=_("Toggle counting item position on or off"),
        category=_("Last Item Announcer"),
    )
    def script_toggleCount(self, gesture):
        anyOn = getConf("countUl") or getConf("countOl") or getConf("countDl")
        if anyOn:
            # Zapamatujeme si přesnou kombinaci zaškrtnutých typů seznamů,
            # aby ji šlo obnovit při opětovném zapnutí - jinak by druhý
            # stisk vždy zapnul všechny tři typy bez ohledu na to, co bylo
            # skutečně nastaveno v panelu nastavení (např. jen ul).
            self._countTogglePrevState = {
                "countUl": getConf("countUl"),
                "countOl": getConf("countOl"),
                "countDl": getConf("countDl"),
            }
            for key in ("countUl", "countOl", "countDl"):
                setConf(key, False)
            ui.message(_("Item position counting disabled"))
        else:
            prev = self._countTogglePrevState
            if prev and any(prev.values()):
                for key, value in prev.items():
                    setConf(key, value)
            else:
                # Není co obnovit (např. první stisk po instalaci, nebo
                # uživatel neměl zapnutý žádný typ) - zapneme všechny.
                for key in ("countUl", "countOl", "countDl"):
                    setConf(key, True)
            ui.message(_("Item position counting enabled"))

    @script(
        description=_("Announce the nesting level of the current list"),
        category=_("Last Item Announcer"),
    )
    def script_announceLevel(self, gesture):
        if not getConf("enabled"):
            ui.message(_("Last Item Announcer is disabled"))
            return
        item = self._getCurrentItem()
        if item is None:
            ui.message(_("Not in a list"))
            return
        level = self._getLevel(item)
        if level is None:
            ui.message(_("List nesting level is not available"))
            return
        ui.message(_("Level {level}").format(level=level))

    @script(
        description=_("Toggle nesting level announcement on or off"),
        category=_("Last Item Announcer"),
    )
    def script_toggleLevel(self, gesture):
        current = getConf("levelMode")
        if current == 0:
            # Obnovíme naposledy zapamatovaný režim (např. "od úrovně N"),
            # jinak by opětovné zapnutí vždy skočilo na "všechny úrovně" a
            # tiše zahodilo uživatelovo nastavení z panelu nastavení.
            setConf("levelMode", self._levelTogglePrevMode or 1)
            ui.message(_("Nesting level announcement enabled"))
        else:
            self._levelTogglePrevMode = current
            setConf("levelMode", 0)
            ui.message(_("Nesting level announcement disabled"))

    @script(
        description=_("Toggle whole-pair reading on I/Shift+I"),
        category=_("Last Item Announcer"),
    )
    def script_toggleDlWholePairMode(self, gesture):
        newValue = not getConf("dlWholePairMode")
        setConf("dlWholePairMode", newValue)
        if newValue:
            ui.message(_("I/Shift+I now read whole term/definition pairs together"))
        else:
            ui.message(_("I/Shift+I now read terms and definitions one at a time"))

    # ── Skripty pro navigaci I/Shift+I a L/Shift+L (definiční seznamy) ───────

    @script(
        # Translators: popis skriptu pro přesun na následující položku seznamu,
        # nebo na další termín/definici (příp. celý pár - dle nastavení dlWholePairMode)
        description=_(
            "Moves to the next list item, or the next term/definition (or "
            "whole pair, depending on settings) inside a definition list"),
        gesture="kb:i",
    )
    def script_nextListItemOrDlTerm(self, gesture):
        try:
            self._handleDlItemNav(gesture, forward=True)
        except Exception as e:
            log.error("lastItemAnnouncer: next DL term error: %r" % e, exc_info=True)
            gesture.send()

    @script(
        # Translators: popis skriptu pro přesun na předchozí položku seznamu,
        # nebo na předchozí termín/definici (příp. celý pár - dle nastavení dlWholePairMode)
        description=_(
            "Moves to the previous list item, or the previous "
            "term/definition (or whole pair, depending on settings) "
            "inside a definition list"),
        gesture="kb:shift+i",
    )
    def script_prevListItemOrDlTerm(self, gesture):
        try:
            self._handleDlItemNav(gesture, forward=False)
        except Exception as e:
            log.error("lastItemAnnouncer: prev DL term error: %r" % e, exc_info=True)
            gesture.send()

    @script(
        # Translators: popis skriptu pro přesun na následující seznam (opravuje počet pro dl)
        description=_(
            "Moves to the next list, announcing definition lists with their "
            "number of term/definition pairs"),
        gesture="kb:l",
    )
    def script_nextListOrDl(self, gesture):
        try:
            self._handleListNav(gesture, forward=True)
        except Exception as e:
            log.error("lastItemAnnouncer: next list/dl error: %r" % e, exc_info=True)
            gesture.send()

    @script(
        # Translators: popis skriptu pro přesun na předchozí seznam (opravuje počet pro dl)
        description=_(
            "Moves to the previous list, announcing definition lists with their "
            "number of term/definition pairs"),
        gesture="kb:shift+l",
    )
    def script_prevListOrDl(self, gesture):
        try:
            self._handleListNav(gesture, forward=False)
        except Exception as e:
            log.error("lastItemAnnouncer: prev list/dl error: %r" % e, exc_info=True)
            gesture.send()


log.info("lastItemAnnouncer: module import END")
