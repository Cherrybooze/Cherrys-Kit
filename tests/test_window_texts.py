"""Texts in the kit's windows that don't fit: every window is opened in every language that it has, as a player would, and
window_texts measures what it shows. An addon's own drop-downs are filled with the choices that they offer."""
import re
import unittest

from window_texts import Windows, lines, plain, width


def click(name, key="LBUTTON"):
    return f'this = assert(FrameNamed("{name}"), "{name}") runScript(this, "OnClick", "{key}")'


class WindowCase(unittest.TestCase):
    def open(self, *folders, **options):
        windows = Windows(*folders, **options)
        self.assertEqual([line for line in windows.chat if "attempt" in line], [], "errors while loading")
        return windows

    def assertFits(self, windows, *states, left=()):
        """Each state is Lua code that opens something. left: texts that are known not to fit."""
        found = {}
        for state in states or ("",):
            windows.show(state)
            found.update(windows.misfits())
        self.assertEqual({key: why for key, why in found.items() if key[1] not in left}, {})


class MeasuringTests(WindowCase):
    def test_each_way_in_which_a_text_does_not_fit_is_found(self):
        long = "A text that is much too long for the place where it stands, wherever in the hub's window that is"
        new = 'local label = CreateUIComponent("FontString", "NewLabel", "CherrysKit_Frame") label:SetText("New") label:SetAnchor("TOPLEFT", "TOPLEFT", "CherrysKit_Frame", %d, 0) %s'
        for code, label, why in (
                (f'CherrysKit_FrameHint:SetText("{long}")', "CherrysKit_FrameHint", "lines of"),
                (f'CherrysKit_ReloadButton:SetText("{long}")', "CherrysKit_ReloadButton", "on a button of"),
                ('CherrysKit_FrameHint.w = 3', "CherrysKit_FrameHint", "not even one letter"),
                (new % (0, ""), "NewLabel", "without a size"),
                (new % (-15, "label:SetSize(30, 12)"), "NewLabel", "from -"),
                (new % (0, "label:SetSize(30, 12)"), None, None)):
            with self.subTest(code):
                hub = self.open("CherrysKit")
                self.assertFits(hub, "CherrysKit_Frame:Show()")
                hub.show(code)
                found = hub.misfits()
                self.assertEqual([name for name, _ in found], [label] if label else [])
                self.assertTrue(all(why in said for said in found.values()), found)

    def test_a_text_of_the_game_counts_as_a_short_word(self):
        self.assertEqual(plain("|cffff0000AUCTION_BALANCE_TIME|r: |Hitem:1|h[Sword]|h MP"), "Text: [Sword] MP")


KITTY = """
MAX_NUM_MACROS = 49
Missing("XBARVERSION") Missing("AddonManager")
function GetMacroInfo() return 0, "", "" end
function GetSkillDetail() end
function GetNumClasses() return 1 end
function GetPlayerNumClassInfo() return 1 end
function GetPlayerClassInfo() return "Druid", "AUGUR", 102 end
-- A command with every condition that the editor can show, the yes/no ones also with "no"
function EveryCondition()
  local M, command, names = Kitty.ComboManager, { commandName = "Vampiric Savagery", icon = "interface/icons/skill" }, {}
  for name in pairs(M.CONDITION_LABELS) do if name ~= "func" then names[#names + 1] = name end end
  table.sort(names)
  for _, name in ipairs(names) do
    local kind, row = M.getFormatType(name), { conditionType = name }
    if kind == M.TYPE_EFFECT then
      row[1] = { effectType = "name", name = "Vampiric Savagery", threshold = 12 }
      row[2] = { effectType = "original", name = "AuthoritativeDeterrence", threshold = 12 }
    elseif kind == M.TYPE_STRING_NUMBER_LIST then row[1] = { name = "Vampiric Savagery", threshold = 12, value = false }
    elseif kind == M.TYPE_ACTION then row.value = "QUICKSLOT_ACTION12"
    elseif kind == M.TYPE_BUILD then row.value = "WCh"
    elseif kind == M.TYPE_STRING then row.value = "Vampiric Savagery"
    elseif kind == M.TYPE_NUMBER then row.min, row.max = 10, 100000
    elseif kind == M.TYPE_WEAKAURA then row.name, row.field, row.min, row.max = "Hits per second", "remaining", 1, 100
    else row.value = true end
    command[#command + 1] = row
    if kind == M.TYPE_BOOLEAN then command[#command + 1] = { conditionType = name, value = false } end
  end
  return command
end
"""


class KittyComboTests(WindowCase):
    LANGUAGES = ("ENEU", "DE", "RU", "TR", "JP")
    HEADER = ("CommandListLabel", "CommandListNameLabel", "BuildLabel", "BuildNameLabel", "TargetLabel", "TargetNameLabel",
              "CommandLabel", "CommandNameLabel", "CommandIcon")

    def test_every_window_in_every_language(self):
        for language in self.LANGUAGES:
            with self.subTest(language):
                kitty = self.open("KittyCombo", client=KITTY, language=language)
                self.assertFits(kitty, "KittyBasicConfigFrame:Show()", "KittyBasicConfigFrame:Hide() Kitty.CommandListFrame.open()",
                                click("KittyCommandListFrame_Button1EditButton"))

    def test_every_page_of_what_is_new(self):
        kitty = self.open("KittyCombo", client=KITTY)
        pages = kitty.eval("#Kitty.Changelog.getPages()")
        self.assertGreater(pages, 5)
        self.assertFits(kitty, "Kitty.Changelog.open()", *[click("KittyChangelogFrame_NextButton")] * (pages - 1))
        self.assertEqual(kitty.g.KittyChangelogFrame_PageLabel.text, f"{pages} / {pages}")

    def test_every_condition_in_every_language(self):
        for language in self.LANGUAGES:
            with self.subTest(language):
                kitty = self.open("KittyCombo", client=KITTY, language=language)
                kitty.show('Kitty.CommandConditionFrame.open({ info = { name = "Kitty", class = "WRd", target = "all" }, EveryCondition() }, 1)')
                rows = kitty.eval("#Kitty.CommandConditionFrame.targetConditionList")
                self.assertGreater(rows, 40)
                for first in range(1, rows + 1, 10):
                    self.assertFits(kitty, f"KittyCommandConditionFrame_ScrollBar:SetValue({first})")
                    for row in range(1, 11):
                        self.assertRowIsTidy(kitty, f"KittyCommandConditionFrame_Button{row}")

    def test_the_tightest_texts(self):
        """Their widths are measured with the game's own font, whose letters are wider than the ones used here."""
        edit = "Kitty.CommandListFrame.open()"
        for language, code, name, text, needs in (
                ("RU", "KittyBasicConfigFrame:Show()", "KittyBasicConfigFrame_CloseButton", "Сохранить и Выйти", 110.2),
                ("RU", edit, "KittyCommandListFrame_Button1EditButton", "Редактирование", 92.6),
                ("DE", edit + " " + click("KittyCommandListFrame_Button1EditButton"), "KittyCommandConfigFrame_Button1CommandDropDownMenuText",
                 "Standard Kommando", 103.1)):
            kitty = self.open("KittyCombo", client=KITTY, language=language)
            kitty.show(code)
            kitty.g[name].SetText(kitty.g[name], text)
            self.assertGreaterEqual(kitty.g.Rect(kitty.g[name])[2], needs, text)
            self.assertLess(width(text, 12), needs)

    def assertRowIsTidy(self, kitty, row):
        """Its menus and boxes stand side by side, and the last one ends before the arrow buttons."""
        parts = []
        for name, frame in kitty.g.AllFrames().items():
            if frame.parent and frame.parent.name == row and re.search("DropDownMenu$|EditBox$|UpButton$", str(name)) and frame.IsVisible(frame, True):
                left, _, wide, _ = kitty.g.Rect(frame)
                parts.append((left, left + wide, str(name)))
        parts.sort()
        self.assertRegex(parts[-1][2], "UpButton$")
        for (_, end, part), (start, _, following) in zip(parts, parts[1:]):
            self.assertLessEqual(end, start, part + " / " + following)

    def test_the_conditions_header_stays_in_the_window(self):
        kitty = self.open("KittyCombo", client=KITTY)
        long, longer = "Kitty with a rather long name for its window", "Vampiric Savagery of the Ancestral Mystic " * 2
        for name, command, cut in (("Kitty", "Vampiric Savagery", []), (long, "Vampiric Savagery", ["CommandListNameLabel"]),
                                   (long, "Savagery", ["CommandListNameLabel"]), (long + " and more", longer, ["CommandListNameLabel", "CommandNameLabel"]),
                                   ("Kitty", longer, ["CommandNameLabel"]), ("Kitty", "Savagery", [])):
            with self.subTest(name + " / " + command):
                kitty.show('Kitty.CommandConditionFrame.open({ info = { name = "%s", class = "WRd", target = "all" }, '
                           '{ commandName = "%s", icon = "interface/icons/skill" } }, 1)' % (name, command))
                self.assertEqual(sorted(label.split("_")[1] for label, _ in kitty.misfits()), sorted(cut))
                window, _, wide, _ = kitty.g.Rect(kitty.g.KittyCommandConditionFrame)
                end = window + 15
                for part in self.HEADER:
                    label = kitty.g["KittyCommandConditionFrame_" + part]
                    left, _, room, _ = kitty.g.Rect(label)
                    self.assertAlmostEqual(left, end + (8 if part == "CommandIcon" else 5), msg=part)
                    if part in cut:
                        self.assertGreaterEqual(room, 60, part)
                    elif part != "CommandIcon":
                        self.assertAlmostEqual(room, width(label.text, label.drawn), msg=part)
                    end = left + room
                free = window + wide - 20 - end
                self.assertGreaterEqual(free, 0)
                if cut:
                    self.assertLess(free, 2, "the names get all the room there is")

    def test_what_the_menus_offer(self):
        """In the other languages some names of buffs are longer than the menu can get in its row."""
        for language in self.LANGUAGES:
            with self.subTest(language):
                kitty = self.open("KittyCombo", client=KITTY, language=language)
                kitty.show("Kitty.CommandListFrame.open()")
                kitty.show(click("KittyCommandListFrame_Button1EditButton"))
                conditions = ["", "EffectType", "Boolean", "Action", "Mode", "Build", "WeakAuraField"] + ["Condition"] * (language == "ENEU")
                for menu in ["KittyBasicConfigFrame_InstanceLevel", "KittyBasicConfigFrame_ShowDPSType", "KittyCommandConfigFrame_Build",
                             "KittyCommandConfigFrame_Target", "KittyCommandConfigFrame_Button1"] + ["KittyCommandConditionFrame_Button1" + kind for kind in conditions]:
                    self.assertEqual(kitty.cut_choices(menu + "DropDownMenu"), [], menu)
                # the lists that KittyCombo starts with; the players' own have names of any length
                self.assertNotIn("Standard Kommando", kitty.cut_choices("KittyCommandConfigFrame_Button1CommandDropDownMenu"))


class RomWeakAurasTests(WindowCase):
    def test_the_list_the_examples_and_every_aura(self):
        rwa = self.open("RomWeakAuras")
        auras = sorted(str(name) for name in rwa.g.RWA_DB.auras.keys())
        self.assertGreater(len(auras), 5)
        self.assertFits(rwa, "RWA.ToggleOptions()", "RWA.ShowTemplates()", *[f'RWA.ShowList() RWA.ShowEditor("{name}")' for name in auras])

    def test_long_names_are_cut_between_two_letters(self):
        rwa = self.open("RomWeakAuras")
        for name in ("ä" * 40, "a" + "ä" * 40, "ä" * 11 + " " + "é" * 90):
            for most in range(8, 40):
                first, rest, cut = rwa.g.RWA.WrapTwo(name, most)  # half a letter can't be read here
                self.assertTrue(cut)
                self.assertRegex(first + "|" + rest, r"^a?ä+ ?\|[äé ]+\.\.$")
        rwa.show('local id = "a" .. string.rep("ä", 40) RWA_DB.auras[id] = RWA_DB.auras[next(RWA_DB.auras)] '
                 'table.insert(RWA_DB.order, 1, id) RWA.ToggleOptions()')
        shown = {str(frame.text) for frame in rwa.g.AllFrames().values() if frame.text and "ää" in str(frame.text)}
        self.assertEqual(shown, {"a" + "ä" * 14 + ".."})


class ChatTests(WindowCase):
    CLIENT = """
Missing("WoWMap")
function GetNumChatWindows() return 10 end
function GetChatWindowInfo(i) return "Chat " .. i, 12, 0, 0, 0, 1, i == 1, false, i == 1 end
function GetChatWindowMessages() return "SAY", "GUILD" end
function GetChatWindowChannels() end
"""

    def test_the_settings(self):
        for language in ("ENEU", "DE"):
            with self.subTest(language):
                chat = self.open("CherrysChat", client=self.CLIENT, language=language)
                self.assertFits(chat, 'SlashCmdList["CherrysChat"]({ GetText = function() return "" end, SetText = function() end }, "")')


BAGS = """
function GetBagItemInfo(i) return i, "", "", 0, false, 0 end
function GetBankItemInfo() return "", "", 0, false, 0 end
function GetGoodsItemInfo() return "", "", 0, false, 0 end
function GetBagCount() return 0, 180 end
function GetItemQualityColor() return 1, 1, 1 end
function GetCVar() return "0" end
Missing("zBagQSItemFilter") Missing("PocketMaid")
"""


class BagTests(WindowCase):
    def test_the_settings_in_every_language(self):
        for language in ("ENEU", "DE", "FR", "ES", "PL", "RU", "JP", "KR", "TW"):
            with self.subTest(language):
                bags = self.open("zBag", client=BAGS, language=language)
                self.assertFits(bags, "zBagConfigFrame:Show()", "zBagConfigFrame:Hide() zBagQuickSellConfigFrame:Show()",
                                "zBagQuickSellConfigFrame:Hide() QSItemFilterFrame:Show()")


HOUSE = """
function GetAuctionBrowseMaxItems() return 0 end
function GetItemQualityColor() return 1, 1, 1 end
function ParseHyperlink() return end
tip = {}
GameTooltip.AddLine = function(self, text) tip[#tip + 1] = text end
"""
HOUSE_TEXTS = {"FOCUSFRAME_OPTION": "Settings", "AUCTION_BALANCE_TIME": "Time Left", "AUCTION_HISTORY_PRICE": "History", "C_ITEM_NAME": "Name",
               "C_LEVEL": "Level", "AUCTION_PRICE": "Price", "AUCTION_SELLER": "Seller", "AUCTION_BID": "Bid", "C_SEARCH": "Search", "BIDS": "Bids",
               "AUCTIONS": "Auctions"}


class AuctionHouseTests(WindowCase):
    OPEN = 'SendEvent("AUCTION_OPEN") AAH_AuctionFrame:Show()'

    def house(self, *others, **options):
        return self.open(*others, "AdvancedAuctionHouse", client=HOUSE, texts=HOUSE_TEXTS, **options)

    def test_every_tab_in_every_language(self):
        for language in ("ENEU", "DE", "FR", "ES", "PL", "RU", "JP", "KR", "TW", "CN"):
            with self.subTest(language):
                house = self.house(language=language)
                tabs = [click(f"AAH_AuctionFrameTab{tab}") for tab in (4, 5, 2, 3)]
                self.assertFits(house, self.OPEN, *tabs, "AAH_KitSettings:Show()")
                for menu in ("BrowseRarity", "BrowseRarityMin", "BrowseRune", "SellAutoFillBid", "SellAutoFillBuyout", "SellDuration"):
                    self.assertEqual(house.cut_choices(f"AAH_{menu}DropDown"), [], menu)
                if language == "ENEU":
                    self.assertFits(house, "AAH_KitSettings:Hide() AAH.Layout.Apply(9999, 9999)", *tabs)

    def test_the_longest_message_wraps_inside_the_list(self):
        house = self.house("GlobalBank")  # it says how to start its helper
        self.assertFits(house, self.OPEN, "AAH_BrowseProgressLabel:SetText(AAH.BroadUI.HelperMessage())")
        label = house.g.AAH_BrowseProgressLabel
        self.assertEqual(lines(label.text, label.drawn, 620), 3)
        for window in (1150, 1800):  # as narrow and as wide as the window gets
            self.assertFits(house, f"AAH.Layout.Apply({window}, 509)")
            left, _, wide, _ = house.g.Rect(label)
            start, _, room, _ = house.g.Rect(house.g.AAH_BrowseList)
            self.assertEqual(wide, room - 46)
            self.assertGreaterEqual(left, start)
            self.assertLessEqual(left + wide, start + room)

    def test_every_filter_s_name_fits_its_closed_menu(self):
        house = self.house()
        house.show(self.OPEN)
        filters, label = house.g.AAH.Filters, house.g.AAH_BrowseFilter1DropDownText
        kinds = [kind for of in (filters.Kinds(), filters.StatKinds, filters.StatMaxKinds) for kind in of.values()]
        self.assertGreater(len(kinds), 40)
        room = house.g.Rect(label)[2]
        shortened = 0
        for kind in kinds:
            filters.SetKind(1, kind)
            self.assertLessEqual(width(label.text, label.drawn or 12, label.drawnIn), room, kind.label)
            house.run("for i in ipairs(tip) do tip[i] = nil end AAH.Filters.DropDown_OnEnter(AAH_BrowseFilter1DropDown, 1)")
            self.assertIn(kind.label, list(house.g.tip.values()), "the tooltip has the whole name")
            shortened += label.text != kind.label
        self.assertGreater(shortened, 20)

    def test_a_column_s_title_is_as_wide_as_its_text(self):
        house = self.house()
        house.show(self.OPEN)
        house.show("AAH.Browse.List_UpdateItems()")
        for name in ("AAH_BrowseHeaderLeftTime", "AAH_BrowseHeaderPrice", "AAH_BrowseHeaderStats", "AAH_BrowseHeaderPPU", "AAH_BidHeaderPPU"):
            title = house.g[name]
            self.assertAlmostEqual(title.w, width(title.text, title.drawn or 12, title.drawnIn) + 12, msg=name)


class CherrysInfoTests(WindowCase):
    TEXTS = {"MACRO_MODIFY": "Change", "MACRO_RESET": "Reset", "MACRO_EDIT": "Edit"}
    TABS = [click("pbInfoConfig_Tab" + tab) for tab in ("General", "Tooltip", "Tooltip2", "QuestTracker", "QuestTracker2", "ChatLog", "ChatFrame", "CastingBar")]

    def test_every_window_in_every_language(self):
        for language in ("ENEU", "DE", "FR", "ES", "PL", "RU"):
            with self.subTest(language):
                info = self.open("CherrysInfo", language=language, texts=self.TEXTS)
                self.assertFits(info, "pbInfoConfig:Show()", *self.TABS)
                self.assertFits(info, "pbInfoConfig:Hide() CQ_Options:Show()", "CQ_Options:Hide() CEMI_MacroFrame:Show()",
                                "CEMI_MacroFrame:Hide() TooltipIdsFrame:Show()")

    def test_the_languages_to_choose_from(self):
        for language in ("Dutch", "French", "Hungarian", "Italian", "Lithuanian", "Polish", "Portuguese", "Romanian", "Russian", "Spanish", "Swedish"):
            with self.subTest(language):
                info = self.open("CherrysInfo", texts=self.TEXTS)
                info.run(f'pbInfoSettings.extraLanguage = "{language}" pbInfo.LoadExtraLanguage("{language}") '
                         'this = pbInfoConfig pbInfo.Config.Scripts.OnLoad(pbInfoConfig)')
                self.assertFits(info, "pbInfoConfig:Show()", *self.TABS, left=("! Nustatyti pbInfo per naują !", "Quest állapotkövetõ"))

    def test_importing_a_macro(self):
        info = self.open("CherrysInfo", texts=self.TEXTS)
        self.assertFits(info, "CEMI_MacroFrame:Show() CherrysEMI.ToggleImport()")
        self.assertIn("Refresh", info.g.CEMI_MacroImportFramePreview.text)
        self.assertFits(info, 'CherrysEMI.ImportInto(56, { name = "Vampiric Savagery of the Mystic", icon = 1, text = "/cast" })')
        self.assertIn("56", info.g.CEMI_MacroImportFrameStatus.text)


class SmallerWindowsTests(WindowCase):
    """The addons that speak English only"""

    def test_cherry_s_bar(self):
        bar = self.open("CherrysBar")
        displays = sorted(str(key) for key in bar.g.CherrysBar.Displays.byKey.keys())
        self.assertGreater(len(displays), 8)
        self.assertFits(bar, "CherrysBar.Options.Toggle()", *[
            f'local slot = CherrysBar.Displays.byKey["{key}"].slot CherrysBar.Options.ChipDown(slot, "LBUTTON") CherrysBar.Options.ChipUp(slot, "LBUTTON")'
            for key in displays])

    def test_cherry_s_grid(self):
        self.assertFits(self.open("CherrysGrid"), "CherrysGrid.Options.Toggle()")

    def test_zshop(self):
        self.assertFits(self.open("ZShop"), "ZShopFrame:Show()")

    def test_load_times(self):
        self.assertFits(self.open("LoadTimes", files={"Interface/AddOns/CherrysKit/LoadTimes/Switch.txt": "LoadTimes = true\n"}),
                        "CherrysLoadTimes_Frame:Show()")


class HubTests(WindowCase):
    def test_why_an_addon_is_off(self):
        """For each addon that the kit has a version of, and each way in which another copy of it can be in the way."""
        hub = self.open("CherrysKit")
        self.assertFits(hub, "CherrysKit_Frame:Show()")
        rows = hub.g.CherrysKit.MAX_ROWS
        origins = [(str(folder), origin) for folder, of in hub.g.CherrysKit.ORIGINS.items()
                   for origin in [of] + list((of.others or hub.eval("{}")).values())]
        self.assertGreater(len(origins), rows)
        for state in ("there", "gone", "unknown"):
            for folder, origin in origins:
                hub.g.CherrysKit.settled[folder] = True
                hub.g.CherrysKit.foundOrigin[folder] = origin
                hub.g.CherrysKit.originFolders[origin.folder] = state
                self.assertFits(hub, "CherrysKit.Refresh()")
            said = [str(hub.g[f"CherrysKit_Row{row}Cmd"].text or "") for row in range(1, rows + 1)]
            self.assertGreater(sum({"there": "runs instead", "gone": "restart the game", "unknown": "another copy"}[state] in line for line in said), 10)


DATABASE, BEAT = "Interface/GlobalBankHelper/GlobalBankDatabase.lua", "Interface/GlobalBankHelper/GlobalBankHelperBeat.lua"


def characters(names, server, family):
    """Characters that have each other on their lists of an account's characters, as the helper's database has them"""
    return ",\n".join("{saved='2026-12-31 23:10:00', s='GB1~%s~Mage~100~999999999~180~200~180~2026-12-31 23:10`C~Champion~100`S~%s`R~%s`B~1~99~200000~Necklace~i'}"
                      % (name, server, ";".join(family)) for name in names)


class GlobalBankTests(WindowCase):
    FAMILY = ["Zuuzuuhrurut", "Zuuzuuhrurus", "Zuuzuuhrurup"]  # as long as a name can be, without the widest letters

    def bank(self):
        database = 'GlobalBank_Import = {\n made = "2026-12-31 23:10:00",\n notes = "",\n %s }\n' % ",\n".join(
            characters(self.FAMILY, server, self.FAMILY) for server in ("Sonnenwind", "Macantacht", "Aynara"))
        client = "function GetBagItemInfo() end function GetBankItemInfo() end function GetPlayerMoney() return 999999999 end"
        bank = self.open("GlobalBank", client=client, files={DATABASE: database, BEAT: "GlobalBank_HelperBeat = 1700000000\n"})
        bank.show("GlobalBank.Toggle()", 3)
        return bank

    def column(self, bank, part):
        labels = [bank.g[f"GlobalBankRow{row}{part}"] for row in range(1, 20)]
        return [plain(str(label.text)) for label in labels if label.text and label.IsVisible(label, True)]

    def test_names_that_are_on_every_server(self):
        bank = self.bank()
        self.assertFits(bank, "", *[f"GlobalBank.OnServerTab({tab})" for tab in (2, 3, 4)])
        bank.show("GlobalBank.OnServerTab(4)")
        self.assertEqual(self.column(bank, "Group"), ["[-] Zuuzuuhrurup's account (3)"])
        names = ["  " + name for name in sorted(self.FAMILY)]
        self.assertEqual(self.column(bank, "Name"), names)
        # all servers: the headings say which
        self.assertFits(bank, "GlobalBank.OnServerTab(1)")
        self.assertEqual([heading[4:] for heading in self.column(bank, "Group")], [
            "Zuuzuuhrurup - Aynara (3)", "Zuuzuuhrurup - Macantacht (3)", "Zuuzuuhrurup - Sonnenwind (3)", "No account - Aynara (1)"])
        self.assertEqual(self.column(bank, "Name"), names * 3 + ["  Cherry"])
        self.assertEqual([note for note in self.column(bank, "Note") if "gold" not in note], [])
        # without headings the note's place does, in front of the note, for those that aren't on this server
        bank.run('GlobalBank.SetNote("Zuuzuuhrurus (Sonnenwind)", "mats") GlobalBank.SetNote("Zuuzuuhrurus", "herbs")')
        self.assertFits(bank, "GlobalBank.ToggleGroups() GlobalBank.Redraw()")
        self.assertEqual(self.column(bank, "Name"), ["Cherry"] + [name for name in sorted(self.FAMILY) for _ in range(3)])
        self.assertEqual(self.column(bank, "Note"), ["(Macantacht) ", "(Sonnenwind) ", "herbs", "(Macantacht) ", "(Sonnenwind) mats",
                                                     "(Macantacht) ", "(Sonnenwind) "])
        bank.show("GlobalBank.OnServerTab(4)")
        self.assertEqual((self.column(bank, "Name"), self.column(bank, "Note")), (sorted(self.FAMILY), ["mats"]))


class MailModTests(WindowCase):
    CLIENT = BAGS + """
function GetFriendCount() return 0 end
function GetNumGuildMembers() return 0 end
function GetInboxItem() end function GetInboxItemLink() end
function GetEmptyBagItemCount() return 20 end
function GetInboxNumItems() return 24 end
function GetInboxHeaderInfo(i) return "", "", "Zuuzuuhrurut" .. i, i % 2 == 0 and "Sold: Necklace of the Quick Ancestral Mystic" or "Buyout", i * 1000, 0, 29, 0, false, false, false, false end
"""
    # names that the translators gave, left as they made them: a little wider than the button
    LEFT = ("Massenversand Gegenstände", "Gildenmitglieder", "Zurückschicken", "Zurücksetzen", "envois en nombres d'objets", "mat. Quête jour")

    def test_the_classic_window_in_every_language(self):
        for language in ("ENEU", "DE", "FR"):
            with self.subTest(language):
                mail = self.open("UltimateMailMod", client=self.CLIENT, language=language, texts={"MAIL_RECIPIENT": "To:", "C_SEND": "Send"})
                self.assertFits(mail, "UMMFrame:Show()", *[click(f"UMMFrameTab{tab}Button") for tab in (1, 2, 3, 4)], left=self.LEFT)


if __name__ == "__main__":
    unittest.main()
