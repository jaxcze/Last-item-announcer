# -*- coding: utf-8 -*-
# Last Item Announcer - NVDA Add-on
# Oznamuje poslední položku v HTML seznamech (ul/ol), volitelně pořadí a úroveň.
# Funguje v aplikacích (focus) i na webu (prohlížecí režim / virtuální buffer).
# Kompatibilní s NVDA 2025.3+ a 2026.1+
# Autor: Jan Balák
# Licence: GPL v2

from logHandler import log
log.info("listEndAnnouncer: module import START")

import globalPluginHandler
from scriptHandler import script
import api
import ui
import tones
import config
import addonHandler
import controlTypes
import textInfos
import speech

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

config.conf.spec["listEndAnnouncer"] = {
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
    "countMode": "integer(default=0)",             # 0=ne 1=jen ul 2=jen ol 3=oba
    "countPosition": "integer(default=0)",         # 0=na začátku 1=na konci
    # Úroveň vnoření
    "levelMode": "integer(default=0)",             # 0=ne 1=všechny(>1) 2=od úrovně N
    "levelThreshold": "integer(default=2)",
    "levelPosition": "integer(default=1)",         # 0=před položkou 1=po položce
}


def getConf(key):
    return config.conf["listEndAnnouncer"][key]


def setConf(key, value):
    config.conf["listEndAnnouncer"][key] = value


class ListEndAnnouncerSettingsPanel(SettingsPanel):
    # Translators: Titulek panelu nastavení
    title = _("Last Item Announcer")

    def makeSettings(self, settingsSizer):
        helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)

        # Translators: Zaškrtávátko pro zapnutí doplňku
        self.enabledCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("&Enable Last Item Announcer")))
        self.enabledCheckbox.SetValue(getConf("enabled"))

        # Translators: Zaškrtávátko pro automatické oznamování poslední položky
        self.autoCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("&Automatically announce the last item")))
        self.autoCheckbox.SetValue(getConf("autoAnnounce"))

        # Translators: Zaškrtávátko pro oznamování v aplikacích
        self.appsCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("Announce in &applications (focus mode)")))
        self.appsCheckbox.SetValue(getConf("announceInApps"))

        # Translators: Zaškrtávátko pro oznamování na webu
        self.webCheckbox = helper.addItem(
            wx.CheckBox(self, label=_("Announce on the &web (browse mode)")))
        self.webCheckbox.SetValue(getConf("announceOnWeb"))

        # Translators: Popisek výběru režimu oznamování poslední položky
        modeChoices = [_("Speech only"), _("Beep only"), _("Speech and beep")]
        self.modeCombo = helper.addLabeledControl(
            _("Last item announcement &mode:"), wx.Choice, choices=modeChoices)
        self.modeCombo.SetSelection(getConf("announcementMode"))

        # Translators: Popisek výběru formátu oznámení poslední položky
        fmtChoices = [
            _("Last item"),
            _("item X of Y"),
            _("X/Y"),
            _("X. of Y"),
            _("Custom"),
        ]
        self.fmtCombo = helper.addLabeledControl(
            _("Last item announcement &format:"), wx.Choice, choices=fmtChoices)
        self.fmtCombo.SetSelection(getConf("lastItemFormat"))
        self.fmtCombo.Bind(wx.EVT_CHOICE, self.onFormatChange)

        # Translators: Popisek pole pro vlastní frázi
        self.customCtrl = helper.addLabeledControl(
            _("&Custom phrase:"), wx.TextCtrl)
        self.customCtrl.SetValue(getConf("customFormat"))

        # Translators: Nápověda k zástupným proměnným ve vlastní frázi
        helpText = _(
            "Placeholders: %a or {index} = current item number, "
            "%s or {total} = total number of items. "
            "Example: %a/%s or {index} of {total}")
        self.customHelp = helper.addItem(wx.StaticText(self, label=helpText))

        # Translators: Popisek výběru, kdy se poslední položka oznámí
        whenChoices = [
            _("At the start (before the item)"),
            _("At the end (after the item)"),
        ]
        self.lastPosCombo = helper.addLabeledControl(
            _("When to announce the &last item:"), wx.Choice, choices=whenChoices)
        self.lastPosCombo.SetSelection(getConf("lastItemPosition"))

        self.freqSpin = helper.addLabeledControl(
            _("Beep &frequency (Hz):"), wx.SpinCtrl,
            min=200, max=4000, initial=getConf("beepFrequency"))
        self.durSpin = helper.addLabeledControl(
            _("Beep &duration (ms):"), wx.SpinCtrl,
            min=20, max=1000, initial=getConf("beepDuration"))

        self.testBtn = helper.addItem(wx.Button(self, label=_("&Test beep")))
        self.testBtn.Bind(wx.EVT_BUTTON, self.onTestBeep)

        # Translators: Popisek výběru počítání pořadí položek
        countChoices = [
            _("Off"),
            _("Only unordered lists (ul)"),
            _("Only ordered lists (ol)"),
            _("Both list types"),
        ]
        self.countCombo = helper.addLabeledControl(
            _("Count item &position in:"), wx.Choice, choices=countChoices)
        self.countCombo.SetSelection(getConf("countMode"))
        self.countCombo.Bind(wx.EVT_CHOICE, self.onCountChange)

        # Translators: Popisek výběru, kdy se pořadí oznámí (stejné volby jako u poslední položky)
        self.countPosCombo = helper.addLabeledControl(
            _("When to announce the &count:"), wx.Choice, choices=whenChoices)
        self.countPosCombo.SetSelection(getConf("countPosition"))

        # Translators: Popisek výběru oznamování úrovně vnoření
        levelChoices = [
            _("Off"),
            _("All nested levels (above 1)"),
            _("From a chosen level"),
        ]
        self.levelCombo = helper.addLabeledControl(
            _("Announce nesting &level:"), wx.Choice, choices=levelChoices)
        self.levelCombo.SetSelection(getConf("levelMode"))
        self.levelCombo.Bind(wx.EVT_CHOICE, self.onLevelChange)

        # Translators: Popisek pole pro prahovou úroveň
        self.levelThreshold = helper.addLabeledControl(
            _("Announce from le&vel:"), wx.SpinCtrl,
            min=1, max=20, initial=getConf("levelThreshold"))

        # Translators: Popisek výběru, kdy se úroveň oznámí (před/po položce)
        self.levelPosCombo = helper.addLabeledControl(
            _("When to announce the le&vel:"), wx.Choice, choices=whenChoices)
        self.levelPosCombo.SetSelection(getConf("levelPosition"))

        self._updateEnabledStates()

    def _updateEnabledStates(self):
        isCustom = (self.fmtCombo.GetSelection() == 4)
        self.customCtrl.Enable(isCustom)
        self.customHelp.Enable(isCustom)
        countOn = (self.countCombo.GetSelection() != 0)
        self.countPosCombo.Enable(countOn)
        fromLevel = (self.levelCombo.GetSelection() == 2)
        self.levelThreshold.Enable(fromLevel)
        levelOn = (self.levelCombo.GetSelection() != 0)
        self.levelPosCombo.Enable(levelOn)

    def onFormatChange(self, evt):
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
        setConf("customFormat", self.customCtrl.GetValue())
        setConf("lastItemPosition", self.lastPosCombo.GetSelection())
        setConf("countMode", self.countCombo.GetSelection())
        setConf("countPosition", self.countPosCombo.GetSelection())
        setConf("levelMode", self.levelCombo.GetSelection())
        setConf("levelThreshold", self.levelThreshold.GetValue())
        setConf("levelPosition", self.levelPosCombo.GetSelection())
        setConf("beepFrequency", self.freqSpin.GetValue())
        setConf("beepDuration", self.durSpin.GetValue())


# ── Hlavní plugin ─────────────────────────────────────────────────────────────

class GlobalPlugin(globalPluginHandler.GlobalPlugin):

    # Translators: Kategorie v dialogu Klávesové zkratky
    scriptCategory = _("Last Item Announcer")

    _instance = None

    def __init__(self):
        super().__init__()
        log.info("listEndAnnouncer: __init__ START")
        GlobalPlugin._instance = self
        NVDASettingsDialog.categoryClasses.append(ListEndAnnouncerSettingsPanel)
        self._lastAnnouncedKey = None      # dedup pro aplikace (focus)
        self._lastSpokenItemRange = None   # dedup pro web (jednou za položku)
        self._lastLevel = None             # poslední oznámená úroveň
        self._patchSpeech()
        log.info("listEndAnnouncer: __init__ DONE")

    def terminate(self):
        self._unpatchSpeech()
        GlobalPlugin._instance = None
        try:
            NVDASettingsDialog.categoryClasses.remove(ListEndAnnouncerSettingsPanel)
        except ValueError:
            pass
        super().terminate()

    # ── Obalení speakTextInfo: vkládá oznámení před/za obsah položky ───────────

    def _patchSpeech(self):
        """Obalí speech.speakTextInfo. Toto je jediné spolehlivé místo, kde lze
        vložit oznámení (poslední položka, pořadí, úroveň) PŘED i PO obsahu
        položky — funguje pro šipky i rychlou navigaci v prohlížecím režimu."""
        try:
            self._origSpeakTextInfo = speech.speakTextInfo
        except Exception:
            self._origSpeakTextInfo = None
            return
        orig = self._origSpeakTextInfo

        def wrappedSpeakTextInfo(info, *args, **kwargs):
            inst = GlobalPlugin._instance
            before, after, doBeep = [], [], False
            if inst is not None:
                try:
                    before, after, doBeep = inst._extrasForSpokenInfo(
                        info, kwargs.get("reason"))
                except Exception as e:
                    log.debug("listEndAnnouncer: extras error: %r" % e)
            # Pípnutí hraje vždy před obsahem.
            if doBeep:
                try:
                    tones.beep(getConf("beepFrequency"), getConf("beepDuration"))
                except Exception:
                    pass
            # Oznámení "na začátku" — priorita NOW se předřadí před čtení obsahu.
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
            # Oznámení "na konci" — až po přečtení obsahu položky.
            for part in after:
                try:
                    speech.speakMessage(part)
                except Exception:
                    pass
            return ret

        try:
            speech.speakTextInfo = wrappedSpeakTextInfo
            log.info("listEndAnnouncer: speakTextInfo patch installed")
        except Exception as e:
            log.error("listEndAnnouncer: speakTextInfo patch FAILED: %r" % e)
            self._origSpeakTextInfo = None

    def _unpatchSpeech(self):
        try:
            if getattr(self, "_origSpeakTextInfo", None) is not None:
                speech.speakTextInfo = self._origSpeakTextInfo
                self._origSpeakTextInfo = None
        except Exception:
            pass

    def _extrasForSpokenInfo(self, info, reason):
        """Vrátí (beforeParts, afterParts, doBeep) pro právě předčítanou položku
        v prohlížecím režimu. Každé oznámení zazní jen jednou za položku
        (úroveň jen při změně úrovně)."""
        empty = ([], [], False)
        if not getConf("enabled") or not getConf("autoAnnounce"):
            return empty
        if not getConf("announceOnWeb"):
            return empty

        # Jen v prohlížecím režimu (browse mode), ne ve fokusovém čtení aplikací.
        tiObj = getattr(info, "obj", None)
        if (tiObj is None or not hasattr(tiObj, "passThrough")
                or getattr(tiObj, "passThrough", True)):
            return empty

        # Jen navigační čtení (šipky = CARET, rychlá navigace = QUICKNAV, FOCUS).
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
        item = self._climbToListItem(obj)
        if item is None:
            # Opustili jsme položku seznamu → povolit budoucí oznámení.
            self._lastSpokenItemRange = None
            self._lastLevel = None
            return empty

        # Rozsah CELÉ položky (stabilní identifikátor i pro víceřádkové položky).
        itemRange = None
        try:
            itemRange = tiObj.makeTextInfo(item)
        except Exception:
            itemRange = None
        sameItem = self._rangesSameStart(itemRange, self._lastSpokenItemRange)

        listInfo = self._infoFromItem(item)
        if listInfo is None:
            if itemRange is not None:
                self._lastSpokenItemRange = itemRange
            return empty
        idx, total, isLast = listInfo

        before, after = [], []
        doBeep = False

        # Úroveň vnoření — jen při ZMĚNĚ úrovně (na první položce dané úrovně).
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

        # Pořadí a poslední položka — jednou za položku.
        if not sameItem:
            countMsg = self._countMessage(item, idx, total)
            if countMsg is not None:
                if getConf("countPosition") == 0:
                    before.append(countMsg)
                else:
                    after.append(countMsg)
            if isLast:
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
        """True, pokud dva rozsahy začínají na stejném místě (tatáž položka)."""
        if a is None or b is None:
            return False
        try:
            return a.compareEndPoints(b, "startToStart") == 0
        except Exception:
            return False

    # ── Detekce položky seznamu ────────────────────────────────────────────────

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
        """Najde rodičovský objekt seznamu (Role.LIST) pro danou položku."""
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
        """Pokusí se rozpoznat, zda je seznam číslovaný (ol). Vrací True/False/None."""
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
        """Vrátí úroveň vnoření z accessibility API, nebo None."""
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

    # ── Formátování ─────────────────────────────────────────────────────────────

    def _formatNumber(self, idx, total):
        """Číselný formát pozice dle nastavení 'Formát oznámení poslední položky'.
        Volba 'Poslední položka' (0) nemá číselný tvar → použije se 'položka X z Y'."""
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
        """Text oznámení poslední položky dle zvoleného formátu."""
        if getConf("lastItemFormat") == 0:
            return _("Last list item")
        return self._formatNumber(idx, total)

    def _countMessage(self, item, idx, total):
        """Vrátí text s pořadím položky dle nastavení, nebo None."""
        countMode = getConf("countMode")
        if countMode == 0:
            return None
        container = self._getListContainer(item)
        isOrdered = self._isOrderedList(container)
        doCount = (
            countMode == 3
            or (countMode == 1 and isOrdered is False)
            or (countMode == 2 and isOrdered is True)
            or (countMode in (1, 2) and isOrdered is None)
        )
        if doCount:
            return self._formatNumber(idx, total)
        return None

    def _levelMessage(self, item):
        """Vrátí text s úrovní vnoření dle nastavení, nebo None."""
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

    # ── Získání aktuální položky (web i aplikace) ─────────────────────────────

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
        """Vrátí aktuální položku seznamu z webu i z aplikace, nebo None."""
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

    # ── Skok na první/poslední položku seznamu ─────────────────────────────────

    def _moveToItem(self, target):
        """target: 'first' nebo 'last'. Funguje jen uvnitř seznamu."""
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

        # Pozice a úroveň cílové položky (oznámíme ručně, je to explicitní skok).
        posMsg = None
        destInfo = self._infoFromItem(dest)
        if destInfo is not None:
            idx, total, _isLast = destInfo
            posMsg = self._formatNumber(idx, total)
        levelMsg = self._levelMessage(dest)
        destLevel = self._getLevel(dest)

        # Web (browse mode) vs. aplikace
        focus = api.getFocusObject()
        ti = getattr(focus, "treeInterceptor", None)
        if ti is not None and getattr(ti, "isReady", False) and not getattr(ti, "passThrough", True):
            try:
                fullInfo = ti.makeTextInfo(dest)
                caret = fullInfo.copy()
                caret.collapse()
                ti.selection = caret
                # potlač automatické oznámení wrapperu pro tuto položku
                self._lastSpokenItemRange = fullInfo.copy()
                self._lastLevel = destLevel
                speech.cancelSpeech()
                if posMsg:
                    speech.speakMessage(posMsg)
                if levelMsg and getConf("levelPosition") == 0:
                    speech.speakMessage(levelMsg)
                speech.speakTextInfo(
                    fullInfo, reason=controlTypes.OutputReason.CARET)
                if levelMsg and getConf("levelPosition") == 1:
                    speech.speakMessage(levelMsg)
                return
            except Exception as e:
                log.debug("listEndAnnouncer: move (web) failed: %r" % e)
        # Aplikace
        try:
            api.setNavigatorObject(dest)
            speech.cancelSpeech()
            if posMsg:
                speech.speakMessage(posMsg)
            if levelMsg and getConf("levelPosition") == 0:
                speech.speakMessage(levelMsg)
            if controlTypes.State.FOCUSABLE in dest.states:
                dest.setFocus()
            else:
                speech.speakObject(dest, reason=controlTypes.OutputReason.CARET)
            if levelMsg and getConf("levelPosition") == 1:
                speech.speakMessage(levelMsg)
        except Exception as e:
            log.debug("listEndAnnouncer: move (app) failed: %r" % e)

    # ── Skripty (klávesové zkratky) ────────────────────────────────────────────

    def _speakItemWithPosition(self, item, idx, total, isLast):
        """Oznámí úroveň vnoření, pořadí (dle zvoleného formátu), případně
        označení poslední položky, a přečte CELÝ obsah položky. Úroveň se
        připojí jen tehdy, je-li v nastavení zapnuté oznamování úrovně a
        aktuální úroveň dosahuje prahu nastaveného uživatelem (stejná logika
        jako u automatického oznamování úrovně při navigaci). Umístění
        úrovně (před položkou / po položce) respektuje nastavení 'Kdy
        oznámit úroveň'. Umístění označení poslední položky respektuje
        nastavení 'Kdy oznámit poslední položku' — při 'na konci' se ozve
        až PO přečtení obsahu položky, stejně jako u automatického
        oznamování při navigaci.
        Pro čtení obsahu volíme nenavigační důvod (QUERY), aby obalený
        speakTextInfo nepřidal automatická oznámení (pořadí/poslední/úroveň)."""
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

        # Sestavení promluvy PŘED obsahem položky: úroveň, pořadí, poslední položka.
        beforeParts = []
        if levelBefore:
            beforeParts.append(levelBefore)
        beforeParts.append(posMsg)
        if lastItemBefore:
            beforeParts.append(lastItemBefore)
        spokenBefore = ", ".join(beforeParts)

        # Sestavení promluvy PO obsahu položky: úroveň, poslední položka.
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

        # Web (browse mode): přečti rozsah celé položky.
        focus = api.getFocusObject()
        ti = getattr(focus, "treeInterceptor", None)
        if ti is not None and getattr(ti, "isReady", False) and not getattr(ti, "passThrough", True):
            try:
                itemInfo = ti.makeTextInfo(item)
                # pojistka proti dvojímu automatickému oznámení wrapperu
                self._lastSpokenItemRange = itemInfo.copy()
                speech.cancelSpeech()
                speech.speakMessage(spokenBefore)
                speech.speakTextInfo(itemInfo, reason=quietReason)
                if spokenAfter:
                    speech.speakMessage(spokenAfter)
                return
            except Exception as e:
                log.debug("listEndAnnouncer: speak item+pos (web) failed: %r" % e)

        # Aplikace: přečti celý objekt položky.
        try:
            speech.cancelSpeech()
            speech.speakMessage(spokenBefore)
            speech.speakObject(item, reason=quietReason)
            if spokenAfter:
                speech.speakMessage(spokenAfter)
        except Exception as e:
            log.debug("listEndAnnouncer: speak item+pos (app) failed: %r" % e)
            ui.message(spokenBefore)

    @script(
        # Translators: Popis skriptu – oznámí úroveň, pořadí a přečte celý obsah položky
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
        item = self._getCurrentItem()
        listInfo = self._infoFromItem(item)
        if listInfo is None:
            ui.message(_("Not in a list"))
            return
        idx, total, isLast = listInfo
        self._speakItemWithPosition(item, idx, total, isLast)

    @script(
        # Translators: Popis skriptu pro zapnutí/vypnutí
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
        # Translators: Popis skriptu pro skok na první položku
        description=_("Move to the first item of the current list"),
        category=_("Last Item Announcer"),
    )
    def script_moveToFirst(self, gesture):
        if not getConf("enabled"):
            ui.message(_("Last Item Announcer is disabled"))
            return
        self._moveToItem("first")

    @script(
        # Translators: Popis skriptu pro skok na poslední položku
        description=_("Move to the last item of the current list"),
        category=_("Last Item Announcer"),
    )
    def script_moveToLast(self, gesture):
        if not getConf("enabled"):
            ui.message(_("Last Item Announcer is disabled"))
            return
        self._moveToItem("last")

    @script(
        # Translators: Popis skriptu – oznámí úroveň a pořadí položky bez čtení obsahu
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
        # Translators: Popis skriptu pro přepnutí počítání pořadí
        description=_("Toggle counting item position on or off"),
        category=_("Last Item Announcer"),
    )
    def script_toggleCount(self, gesture):
        current = getConf("countMode")
        if current == 0:
            setConf("countMode", 3)
            ui.message(_("Item position counting enabled"))
        else:
            setConf("countMode", 0)
            ui.message(_("Item position counting disabled"))

    @script(
        # Translators: Popis skriptu pro oznámení úrovně vnoření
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
        # Translators: Popis skriptu pro přepnutí oznamování úrovně
        description=_("Toggle nesting level announcement on or off"),
        category=_("Last Item Announcer"),
    )
    def script_toggleLevel(self, gesture):
        current = getConf("levelMode")
        if current == 0:
            setConf("levelMode", 1)
            ui.message(_("Nesting level announcement enabled"))
        else:
            setConf("levelMode", 0)
            ui.message(_("Nesting level announcement disabled"))


log.info("listEndAnnouncer: module import END")
