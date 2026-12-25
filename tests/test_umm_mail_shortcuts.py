"""Shared UMM history/presets and actual XML actions around the send state machine."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from lupa.lua51 import LuaRuntime


ROOT = Path(__file__).resolve().parents[1]
UMM = ROOT / "Interface/AddOns/CherrysKit/UltimateMailMod"
NS = {"ui": "http://www.runewaker.com/"}


class MailShortcutsTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(Path(__file__).with_name("umm_fixtures.lua").read_text(encoding="utf-8"))
        self.g = self.lua.globals()
        self.templates = {}
        for name in ("Library/Colors.lua", "Locales/EN.lua", "Library/Config.lua", "Library/Kit.lua", "Library/PopUpDialog.lua",
                     "Compose/Compose.lua", "History/History.lua", "Menu/Menu.lua", "Menu/Settings.lua", "UltimateMailMod.lua"):
            self.load(name)
            if name == "Locales/EN.lua" and getattr(self, "locale", None):
                self.load(f"Locales/{self.locale}.lua")   # over the English, as Library/Tools.lua does it
        # Tools' only load-time dependency is locale loading through the game file API.
        # Stub that boundary; the actual number formatter and utility functions run.
        self.lua.execute('''
          LibStub=function() return {} end
          GetLanguage=function() return "EN" end
          loadfile=function() return nil,"locale supplied by fixture" end
        ''')
        self.load("Library/Tools.lua")
        if getattr(self, "recipient_lists", False):
            # the real name columns of Compose; the friend and guild lists are the game's boundary
            self.lua.execute('''
              ummFriends={{"Pal",true}};ummInGuild=false
              GetFriendCount=function() return #ummFriends end
              GetFriendInfo=function(_,i) return ummFriends[i][1],nil,ummFriends[i][2] end
              IsInGuild=function() return ummInGuild end
              GetNumGuildMembers=function() return 1 end
              GetGuildRosterInfo=function() return "Guildmate",nil,nil,nil,nil,nil,nil,nil,nil,nil,true end
            ''')
            self.load("Library/Templates.lua")
            self.load("Recipient/Recipient.lua")
            self.load_xml("Recipient/Recipient.xml")
        for name in ("Library/PopUpDialog.xml", "Compose/Compose.xml", "History/History.xml", "Menu/Menu.xml"):
            self.load_xml(name)
        self.g.UMMFrame_OnLoad(self.g.UMMFrame)
        # The native mailbox/inbox subsystem supplies the outer visible mail frame.
        self.g.UMMFrame.visible = True
        self.lua.execute("UMMSettings:Init()")
        self.composer = self.g.UMMFrameTab2Composer

    def load(self, name):
        self.lua.execute((UMM / name).read_text(encoding="utf-8-sig"), name=name)

    def load_xml(self, filename):
        root = ET.parse(UMM / filename).getroot()
        for node in root:
            if node.get("virtual") == "true":
                self.templates[node.get("name")] = node
            else:
                self.instantiate(node, "UIParent")

    def sources(self, node):
        base = self.templates.get(node.get("inherits"))
        return (self.sources(base) if base is not None else []) + [node]

    def instantiate(self, node, parent):
        kind = node.tag.split("}")[-1]
        if kind not in ("Frame", "Button", "CheckButton", "EditBox", "FontString", "Texture", "Slider"):
            return
        name = node.get("name")
        if not name:
            return  # unnamed native template decorations are outside these interactions
        name = name.replace("$parent", parent)
        parent = node.get("parent", parent).replace("$parent", parent)
        sources = self.sources(node)
        attributes = {}
        scripts = {}
        for source in sources:
            attributes.update(source.attrib)
            for script in source.findall("ui:Scripts/*", NS):
                scripts[script.tag.split("}")[-1]] = script.text or ""
        obj = self.g.UMMFixtureWidget(kind, name, parent)
        obj.id = int(attributes.get("id", 0))
        obj.visible = attributes.get("hidden") != "true"
        obj.text = attributes.get("text", "")
        obj.mouse = attributes.get("enableMouse") == "true"
        obj.alpha = float(attributes.get("alpha", 1))
        if kind == "EditBox":
            # what the client's typing goes by (test_umm_modern.py: ummChar)
            obj.numeric = attributes.get("numeric") == "true"
            obj.multiLine = attributes.get("multiLine") == "true"
            obj.letters = int(attributes.get("letters", 255))
        self.g.ummScripts[name] = self.lua.table_from(scripts)
        # These child labels come from the client's common panel/check templates.
        inherited = {source.get("inherits") for source in sources}
        if "ItemButtonTemplate" in inherited:
            obj.width = obj.height = 36
        if "UICommonFrameTemplate" in inherited:
            self.g.UMMFixtureWidget("FontString", name + "Title", name)
        if "CommonOptionsCheckButtonTemplate" in inherited:
            self.g.UMMFixtureWidget("FontString", name + "Name", name)
        # what tests/rom_layout.lua needs to load the frame as the client does
        obj.xmlStrata = attributes.get("frameStrata")
        obj.xmlLevel = attributes.get("frameLevel")
        for source in sources:
            dimensions = source.find("ui:Size/ui:AbsDimension", NS)
            if dimensions is not None:
                obj.width = float(dimensions.get("x", 0))
                obj.height = float(dimensions.get("y", 0))
                obj.xmlSized = True
            anchor = source.find("ui:Anchors/ui:Anchor", NS)
            if anchor is not None:
                offset = anchor.find("ui:Offset/ui:AbsDimension", NS)
                x, y = (float(offset.get("x", 0)), float(offset.get("y", 0))) if offset is not None else (0, 0)
                relative = anchor.get("relativeTo", parent).replace("$parent", parent)
                obj.SetAnchor(obj, anchor.get("point", "CENTER"), anchor.get("relativePoint", anchor.get("point", "CENTER")), relative, x, y)
            for child in source.findall("ui:Layers/ui:Layer/*", NS) + source.findall("ui:Frames/*", NS):
                self.instantiate(child, name)
        self.g.UMMFixtureDispatch(name, "OnLoad")
        return obj

    def script(self, name, event="OnClick"):
        self.g.UMMFixtureDispatch(name, event)

    def click(self, name):
        obj = self.g.ummWidgets[name]
        if obj.kind == "CheckButton":
            obj.checked = not bool(obj.checked)
        self.script(name)

    def compose(self):
        self.g.UMMMenuSelectTab(2)
        # Explicit native child OnShow, separate from the outer tab's event.
        self.script(self.composer.name, "OnShow")
        return self.composer

    def send(self, recipient, status="ok"):
        self.g.testRecipient = recipient
        self.lua.execute('''
          UMMMailComposer:Clear()
          UMMMailComposer:Recipient(testRecipient)
          UMMMailComposer:Subject("Test")
          assert(UMMMailComposer:Send()==0)
        ''')
        self.g.UMMMailComposer.SendCompleted(self.g.UMMMailComposer, status)

    def history(self):
        """The names mailed from the server the test plays on (UMMConfig.RecentByServer)."""
        return list(self.lua.eval("UMMSettings:History()").values())

    def test_old_profiles_get_default_on_shortcuts_without_changing_other_settings(self):
        self.lua.execute('''
          UMMConfig={Settings={AudioWarning=false,FastDelay=.9},Characters={"Alt"},NewMail={Alt=2}}
          UMMSettings:Init()
          assert(UMMConfig.Settings.MailShortcuts==true)
          assert(UMMSettings:Get("AudioWarning")==false)
          assert(UMMConfig.Settings.FastDelay==.9 and UMMConfig.Characters[1]=="Alt" and UMMConfig.NewMail.Alt==2)
          -- the defaults are not written to the save file
          assert(UMMSettings:GoldPreset(1)==100000 and UMMSettings:GoldPreset(2)==1000000 and UMMSettings:GoldPreset(10)==999999999)
          assert(UMMConfig.Settings.GoldPreset1==nil and UMMConfig.Settings.GoldPreset2==nil)
          UMMConfig.Settings.GoldPreset1,UMMConfig.Settings.GoldPreset2,UMMConfig.Settings.GoldPreset3=100000,2500000,"junk"
          UMMSettings:Init()
          assert(UMMConfig.Settings.GoldPreset1==nil and UMMSettings:GoldPreset(2)==2500000 and UMMSettings:GoldPreset(3)==10000000)
          UMMSettings:Set("MailShortcuts",false);UMMSettings:Init()
          assert(UMMSettings:ShortcutsEnabled()==false)
        ''')
        self.assertTrue(all(name == "UMMConfig" for name in self.g.ummSaves.values()))

    def test_last_recipient_changes_only_after_real_send_success_and_uses_send_snapshot(self):
        self.send("First")
        self.assertEqual(self.history(), ["First"])
        self.send("Failed", "failed")
        self.assertEqual(self.history(), ["First"])
        self.lua.execute('''
          UMMMailComposer:Recipient("TimedOut");UMMMailComposer:Subject("Test");assert(UMMMailComposer:Send()==0)
          UMMMailComposer:Tick(16)
          UMMMailComposer:SendCompleted("ok") -- late success has no active send
        ''')
        self.assertEqual(self.history(), ["First"])
        self.compose()
        self.composer.SetRecipient(self.composer, "Second")
        self.g.UMMFrameTab2ComposerHeaderSubject.SetText(self.g.UMMFrameTab2ComposerHeaderSubject, "Test")
        self.composer.Send(self.composer)
        self.g.UMMFrameTab2ComposerHeaderAuthor.SetText(self.g.UMMFrameTab2ComposerHeaderAuthor, "Edited while pending")
        self.g.UMMMailComposer.SendCompleted(self.g.UMMMailComposer, "ok")
        self.assertEqual(self.history(), ["Second", "First"])
        self.assertEqual(self.g.UMMSettings.LastRecipient(self.g.UMMSettings), "Second")

    def test_history_keeps_twenty_distinct_names_most_recent_first_for_all_send_callers(self):
        for i in range(1, 26):
            self.send(f"Recipient{i}")
        self.assertEqual(self.history(), [f"Recipient{i}" for i in range(25, 5, -1)])
        self.send("  RECIPIENT12  ")
        expected = ["RECIPIENT12"] + [f"Recipient{i}" for i in range(25, 5, -1) if i != 12]
        self.assertEqual(self.history(), expected)
        self.send("RECIPIENT12")
        self.assertEqual(self.history(), expected)

    def test_shared_reload_on_another_character_preserves_history_presets_and_opt_out(self):
        self.send("Destination")
        self.lua.execute('''
          UMMSettings:SetGoldPresets({250000,1750000})
          UMMSettings:Set("MailShortcuts",false)
          savedUMM=UMMConfig;ummPlayer="SenderTwo"
        ''')
        self.load("Library/Config.lua")
        self.lua.execute('''
          UMMConfig=savedUMM;UMMSettings:Init();UMMSettings:CheckCharacter()
          assert(UMMSettings:LastRecipient()=="Destination")
          assert(UMMSettings:GoldPreset(1)==250000 and UMMSettings:GoldPreset(2)==1750000)
          assert(not UMMSettings:ShortcutsEnabled() and UMMConfig.Characters[1]=="SenderTwo")
        ''')

    def test_use_last_fills_only_to_and_is_disabled_when_empty_busy_or_shortcuts_off(self):
        self.compose()
        button = self.g.UMMFrameTab2ComposerHeaderUseLast
        self.assertFalse(button.enabled)
        self.send("Destination")
        self.composer.SetRecipient(self.composer, "Original")
        self.composer.SetSubject(self.composer, "Keep subject")
        self.composer.SetBody(self.composer, "Keep body")
        self.click(button.name)
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderAuthor.text, "Destination")
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderSubject.text, "Keep subject")
        self.assertEqual(self.g.UMMFrameTab2ComposerBodyFrameInput.text, "Keep body")
        self.lua.execute('UMMSettings:Set("MailShortcuts",false)')
        self.assertFalse(button.visible)
        self.composer.SetRecipient(self.composer, "Original")
        self.click(button.name)  # queued stale click also respects the saved opt-out
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderAuthor.text, "Original")
        self.lua.execute('UMMSettings:Set("MailShortcuts",true);UMMMailComposer:SetState("sending")')
        self.g.UMMRefreshMailShortcuts()
        self.assertFalse(button.enabled)
        self.click(button.name)
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderAuthor.text, "Original")

    def test_gold_presets_fill_send_gold_clear_cod_and_never_send_automatically(self):
        self.compose()
        self.composer.SetRecipient(self.composer, "Destination")
        self.composer.SetSubject(self.composer, "Keep subject")
        self.composer.SetOption(self.composer, "cod", True)
        self.g.UMMFrameTab2ComposerFooterCOD.SetText(self.g.UMMFrameTab2ComposerFooterCOD, "123")
        self.click("UMMFrameTab2ComposerFooterGoldPreset1")
        self.assertEqual(self.g.UMMFrameTab2ComposerFooterMoney.text, "100000")
        self.assertTrue(self.g.UMMFrameTab2ComposerFooterOptionMoney.checked)
        self.assertFalse(bool(self.g.UMMFrameTab2ComposerFooterOptionCOD.checked))
        self.assertEqual(self.g.UMMFrameTab2ComposerFooterCOD.text, "")
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderSubject.text, "Keep subject")
        self.click("UMMFrameTab2ComposerFooterGoldPreset2")
        self.assertEqual(self.g.UMMFrameTab2ComposerFooterMoney.text, "1000000")
        self.assertEqual(len(self.g.ummSent), 0)
        self.assertEqual(self.history(), [])
        self.click("UMMFrameTab2ComposerSend")
        self.assertTrue(self.g.UMMComposeConfirm.IsVisible(self.g.UMMComposeConfirm))
        self.assertEqual(self.g.UMMComposeConfirm.priv_Money, 1000000)
        self.assertEqual(len(self.g.ummSent), 0)
        self.click("UMMComposeConfirmButton1")
        self.assertEqual(len(self.g.ummSent), 1)
        self.assertEqual(self.g.ummAttachedGold, 1000000)
        self.assertEqual(self.history(), [])
        self.g.UMMMailComposer.SendCompleted(self.g.UMMMailComposer, "ok")
        self.assertEqual(self.history(), ["Destination"])

    def test_the_classic_window_has_buttons_for_the_first_two_presets(self):
        self.compose()
        first, second = (self.g[f"UMMFrameTab2ComposerFooterGoldPreset{i}"] for i in (1, 2))
        self.assertEqual((first.text, second.text), ("100,000", "1,000,000"))
        self.lua.execute('assert(UMMSettings:SetGoldPresets({"250,000",1750000}))')
        self.assertEqual((first.text, second.text), ("250,000", "1,750,000"))
        self.lua.execute('assert(UMMSettings:SetGoldPresets({""}))')  # emptied: no button; the second stays
        self.assertEqual((first.visible, second.visible, second.text), (False, True, "1,750,000"))
        self.click("UMMFrameTab2ComposerFooterGoldPreset2")
        self.assertEqual(self.g.UMMFrameTab2ComposerFooterMoney.text, "1750000")
        self.lua.execute('UMMSettings:Set("MailShortcuts",false)')
        self.assertEqual((first.visible, second.visible), (False, False))
        self.lua.execute('UMMSettings:Set("MailShortcuts",true)')
        self.assertEqual((first.visible, second.visible), (False, True))

    def test_gold_presets_are_saved_all_or_none(self):
        save = self.lua.eval("function(...) return UMMSettings:SetGoldPresets({...}) end")
        self.assertTrue(save(250000, 1750000))
        for bad in ("-1", "1.5", "1000000000", "1e6", "NaN", "0", " "):
            self.assertEqual(save("5", "6", bad), (False, 3), bad)
            self.assertEqual(self.lua.eval("UMMSettings:GoldPreset(1)"), 250000, bad)
        # one given as the default goes back out of the save file
        self.assertTrue(save(100000))
        self.assertIsNone(self.g.UMMConfig.Settings.GoldPreset1)
        self.assertEqual(self.lua.eval("UMMSettings:GoldPreset(1)"), 100000)
        # an emptied one stays empty after the next login
        self.assertTrue(save(""))
        self.lua.execute("UMMSettings:Init()")
        self.assertEqual((self.lua.eval("UMMSettings:GoldPreset(1)"), self.lua.eval("UMMSettings:GoldPreset(2)")), (None, 1750000))

    def test_an_edited_amount_keeps_its_commas_and_its_caret(self):
        for before, text, expected in (("1,234", "1,2340", ("12,340", 6)), ("", "0001", ("0,001", 5)),
                                       ("1,234", "1234", ("234", 0)), ("999,999,999", "", ("", 0))):
            self.assertEqual(tuple(self.g.UMMSettingsUI_RegroupGold(before, text)), expected)
        # pasted over the old amount: as many digits, but that is not a comma taken out with Backspace
        for text, expected in (("25000000", "25,000,000"), ("10000000", "10,000,000")):
            self.assertEqual(self.g.UMMSettingsUI_RegroupGold("10,000,000", text)[0], expected)
        self.assertEqual(tuple(self.g.UMMSettingsUI_RegroupGold("", "12345678901")), ("999,999,999", 11))
        self.assertEqual(tuple(self.g.UMMSettingsUI_RegroupGold("", "12345678901", 99_999_999_999)), ("12,345,678,901", 14))

    def test_history_tab_is_visually_third_retains_mass_send_and_only_composes_on_selection(self):
        self.send("Older")
        self.send("Newest")
        self.assertEqual(self.g.UMMFrameTab4Button.text, "History")
        self.assertEqual(self.g.UMMFrameTab4Button.anchor[3], "UMMFrameTab2Button")
        self.assertEqual(self.g.UMMFrameTab3Button.anchor[3], "UMMFrameTab4Button")
        self.click("UMMFrameTab4Button")
        self.assertTrue(self.g.UMMFrameTab4.IsVisible(self.g.UMMFrameTab4))
        self.assertFalse(self.g.UMMFrameTab3.visible)
        self.assertEqual(self.g.UMMFrameTab4Entry1Name.text.strip(), "1.  Newest")
        self.assertEqual(self.g.UMMFrameTab4Entry2Name.text.strip(), "2.  Older")
        self.assertFalse(self.g.UMMFrameTab4Entry3.visible)
        self.assertEqual(self.g.UMMFrameTab4Empty.text, "")
        sent = len(self.g.ummSent)
        self.click("UMMFrameTab4Entry2")
        self.assertTrue(self.g.UMMFrameTab2.IsVisible(self.g.UMMFrameTab2))
        self.assertFalse(self.g.UMMFrameTab4.visible)
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderAuthor.text, "Older")
        self.assertEqual(len(self.g.ummSent), sent)
        self.assertEqual(self.history(), ["Newest", "Older"])
        self.click("UMMFrameTab3Button")
        self.assertTrue(self.g.UMMFrameTab3.visible)

    def test_history_rows_are_bounded_and_busy_or_hidden_selection_cannot_change_recipient(self):
        for i in range(22):
            self.send(f"Recipient{i}")
        count = len(list(self.g.ummWidgets.keys()))
        self.compose()
        self.composer.SetRecipient(self.composer, "Keep")
        self.click("UMMFrameTab4Entry1")  # hidden stale event
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderAuthor.text, "Keep")
        self.click("UMMFrameTab4Button")
        self.lua.execute('UMMMailComposer:Recipient("Pending");UMMMailComposer:Subject("Test");UMMMailComposer:Send()')
        self.click("UMMFrameTab4Entry1")
        self.assertTrue(self.g.UMMFrameTab4.visible)
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderAuthor.text, "Keep")
        self.g.UMMMailComposer.SendCompleted(self.g.UMMMailComposer, "ok")
        self.assertEqual(self.g.UMMFrameTab4Entry1Name.text.strip(), "1.  Pending")
        self.assertEqual(len(list(self.g.ummWidgets.keys())), count)
        self.assertEqual(len(self.history()), 20)

    def test_history_sanitizes_old_saved_data(self):
        self.lua.execute('''
          UMMConfig.RecipientHistory={"  Alpha  ","alpha","Beta","",false,"bad|link",string.rep("x",256),"Gamma"}
          UMMSettings:Init()
        ''')
        self.assertEqual(self.history(), ["Alpha", "Beta", "Gamma"])

    def test_recent_names_are_kept_per_server_and_the_old_shared_list_goes_to_the_first_server(self):
        self.lua.execute('UMMConfig.RecentByServer=nil; UMMConfig.RecipientHistory={"Old1","Old2"}; '
                         'ummRealm=nil; UMMSettings:Init()')
        # while no server is known, the old list shows and stays where it is
        self.assertEqual(self.history(), ["Old1", "Old2"])
        self.assertIsNotNone(self.g.UMMConfig.RecipientHistory)
        # the first server known takes it over (colour codes and spaces are not part of the name)
        self.g.ummRealm = "|cffffd100Alpha|r "
        self.assertEqual(self.history(), ["Old1", "Old2"])
        self.assertIsNone(self.g.UMMConfig.RecipientHistory)
        self.send("Ann")
        self.assertEqual(self.history(), ["Ann", "Old1", "Old2"])
        # another server starts empty and keeps its own names
        self.g.ummRealm = "Beta"
        self.assertEqual(self.history(), [])
        self.assertIsNone(self.g.UMMSettings.LastRecipient(self.g.UMMSettings))
        self.send("Bob")
        self.assertEqual(self.history(), ["Bob"])
        self.g.ummRealm = "Alpha"
        self.assertEqual(self.history(), ["Ann", "Old1", "Old2"])
        self.assertEqual(self.g.UMMSettings.LastRecipient(self.g.UMMSettings), "Ann")
        # the login screen's server name when the game gives none
        self.lua.execute('ummRealm=nil; LOGCHAR_SERVER="Beta"')
        self.assertEqual(self.history(), ["Bob"])
        # saved lists are cleaned when they load, as the old one was
        self.lua.execute('UMMConfig.RecentByServer.Beta={" Bob ","bob","",false,"Cid"}; UMMSettings:Init()')
        self.assertEqual(self.history(), ["Bob", "Cid"])

    def test_recent_and_own_lists_leave_out_own_characters_of_other_servers(self):
        # one account, two servers; loginxml leaves each server's character list (LOGCHAR_ROSTER)
        self.lua.execute('''
          UMMConfig.Characters={"Coralbankb","Coralbankg","Garygoldman","Mastersword"}
          UMMConfig.RecentByServer={Gaia={"Pal","Coralbankg","Mastersword","coralbankb"}}
          ummRealm="Gaia"; ummPlayer="Garygoldman"
        ''')
        own = lambda: list(self.lua.eval("UMMSettings:OwnCharacters()").values())
        # nothing known per server yet: every name as before
        self.assertEqual(self.history(), ["Pal", "Coralbankg", "Mastersword", "coralbankb"])
        self.assertEqual(own(), ["Coralbankb", "Coralbankg", "Garygoldman", "Mastersword"])
        self.lua.execute('''
          ummRealm="Aynara"; ummPlayer="Coralbankb"
          LOGCHAR_SERVER="Aynara"; LOGCHAR_ROSTER={"Coralbankb","Coralbankg"}
          UMMSettings:CheckCharacter()
        ''')
        self.assertEqual(own(), ["Coralbankb", "Coralbankg"])
        # on Gaia without its list yet: the Aynara characters leave Mine, Recent stays as saved
        self.lua.execute('ummRealm="Gaia"; ummPlayer="Garygoldman"; LOGCHAR_SERVER=nil; LOGCHAR_ROSTER=nil')
        self.assertEqual(own(), ["Garygoldman", "Mastersword"])
        self.assertEqual(self.history(), ["Pal", "Coralbankg", "Mastersword", "coralbankb"])
        # once Gaia's list is known, Recent leaves out the Aynara characters too
        self.lua.execute('''
          LOGCHAR_SERVER="Gaia"; LOGCHAR_ROSTER={"Garygoldman","Mastersword"}
          UMMSettings:CheckCharacter()
        ''')
        self.assertEqual(self.history(), ["Pal", "Mastersword"])
        self.assertEqual(own(), ["Garygoldman", "Mastersword"])
        self.send("Ann")
        self.assertEqual(self.history(), ["Ann", "Pal", "Mastersword"])
        # Aynara keeps its own names
        self.lua.execute('ummRealm="Aynara"; UMMConfig.RecentByServer.Aynara={"Coralbankg","Pal"}')
        self.assertEqual(self.history(), ["Coralbankg", "Pal"])
        # a name that is yours on both servers stays
        self.lua.execute('''
          ummRealm="Gaia"; LOGCHAR_ROSTER={"Garygoldman","Mastersword","Coralbankg"}
          UMMSettings:CheckCharacter()
          UMMConfig.RecentByServer.Gaia={"Coralbankg","Coralbankb"}
        ''')
        self.assertEqual(self.history(), ["Coralbankg"])

    def test_the_login_screen_list_counts_when_its_server_name_has_colour_codes(self):
        self.lua.execute('''
          UMMConfig.Characters={"Coralbankb","Coralbankg","Garygoldman"}
          ummRealm="Aynara"; ummPlayer="Coralbankb"
          LOGCHAR_SERVER="|cffffd100Aynara|r "; LOGCHAR_ROSTER={"Coralbankb","Coralbankg"}
          UMMSettings:CheckCharacter()
        ''')
        self.assertTrue(self.lua.eval("UMMConfig.RosterByServer.Aynara"))
        self.assertEqual(list(self.lua.eval("UMMSettings:OwnCharacters()").values()), ["Coralbankb", "Coralbankg"])

    def test_slash_configuration_matches_ui_and_large_amount_labels_keep_leading_zero_groups(self):
        self.lua.execute('''
          SlashCmdList.UMM(nil,"gold 1000001 2000002")
          assert(UMMSettings:GoldPreset(1)==1000001 and UMMSettings:GoldPreset(2)==2000002)
          assert(UMMFormatNumber(1000001)=="1,000,001")
          assert(UMMFormatNumber(1000000001)=="1,000,000,001")
          assert(UMMFormatNumber(999)=="999" and UMMFormatNumber(1000)=="1,000" and UMMFormatNumber(0)=="0")
          assert(UMMComposeConfirm:internal_FormatNumber(1000001)=="1,000,001")
          SlashCmdList.UMM(nil,"gold 1,500,000 2,500,000")
          assert(UMMSettings:GoldPreset(1)==1500000 and UMMSettings:GoldPreset(2)==2500000)
          SlashCmdList.UMM(nil,"shortcuts off");assert(not UMMSettings:ShortcutsEnabled())
          SlashCmdList.UMM(nil,"shortcuts on");assert(UMMSettings:ShortcutsEnabled())
        ''')


    def test_to_keeps_its_name_across_tabs_until_reset_or_erased(self):
        composer = self.compose()
        author = self.g.UMMFrameTab2ComposerHeaderAuthor
        subject = self.g.UMMFrameTab2ComposerHeaderSubject
        author.SetText(author, "Coralbanka")
        subject.SetText(subject, "Mats")
        def visit(tab):
            # the client sends the child composer its own hide and show with the tab
            self.g.UMMMenuSelectTab(tab)
            self.script(composer.name, "OnHide")
            self.compose()
        for tab in (1, 3, 4):
            visit(tab)
            self.assertEqual(author.text, "Coralbanka")
        self.assertEqual(subject.text, "", "only the name is kept")
        self.assertTrue(subject.focus)
        self.g.UMMComposeMailTemplateButton_OnClick(self.g.UMMFrameTab2ComposerReset, "reset")
        self.assertEqual(author.text, "")
        author.SetText(author, "Other")
        author.SetText(author, "")
        visit(1)
        self.assertEqual(author.text, "")
        self.assertTrue(author.focus)

    def test_clicking_into_a_filled_to_field_selects_the_whole_name(self):
        self.compose()
        author = self.g.UMMFrameTab2ComposerHeaderAuthor
        author.SetText(author, "Coralbanka")
        author.caret = 3
        self.script(author.name, "OnEditFocusGained")
        self.assertEqual((author.selStart, author.caret), (0, len("Coralbanka")))
        author.SetText(author, "")
        author.selStart = None
        self.script(author.name, "OnEditFocusGained")
        self.assertIsNone(author.selStart)


class ComposeRecentColumnTests(MailShortcutsTests):
    recipient_lists = True

    def names(self, column):
        frame = getattr(self.g, "UMMFrameTab2" + column)
        out = []
        for i in range(1, 29):
            button = getattr(self.g, frame.name + "ListName" + str(i))
            if button.visible:
                out.append(getattr(self.g, button.name + "Name").text)
        return out

    def test_recently_sent_column_comes_first_and_updates_after_a_send(self):
        self.send("Older")
        composer = self.compose()
        self.g.UMMFrameTab2History.visible = False
        composer.ClearMail(composer, True)
        self.assertTrue(self.g.UMMFrameTab2History.visible)
        self.assertEqual(self.g.UMMFrameTab2History.anchor[4], 340)
        self.assertEqual(self.g.UMMFrameTab2Own.anchor[3], "UMMFrameTab2History")
        self.assertIn("History", self.g.UMMFrameTab2HistoryHeaderTitle.text)
        self.assertEqual(len(self.names("History")), 1)
        self.send("Newest")
        names = self.names("History")
        self.assertEqual(len(names), 2)
        self.assertIn("Newest", names[0])
        self.g.UMMFixtureDispatch("UMMFrameTab2HistoryListName2", "OnClick")
        self.assertEqual(self.g.UMMFrameTab2ComposerHeaderAuthor.text, "Older")

    def test_window_widens_on_compose_only_in_a_guild(self):
        self.g.UMMMenuSelectTab(2)
        self.assertEqual(self.g.UMMFrame.width, 805)
        self.g.ummInGuild = True
        self.g.UMMMenuSelectTab(1)
        self.g.UMMMenuSelectTab(2)
        self.assertEqual(self.g.UMMFrame.width, 950)
        self.g.UMMMenuSelectTab(1)
        self.assertEqual(self.g.UMMFrame.width, 805)


class ClassicReturnTests(unittest.TestCase):
    """The classic inbox and its reader ask before mail goes back to its sender."""

    def setUp(self):
        self.h = MailShortcutsTests()
        self.h.setUp()
        self.lua, self.g = self.h.lua, self.h.g
        for name in ("Inbox/Inbox", "Inbox/MailViewer"):
            self.lua.execute((UMM / f"{name}.lua").read_bytes().decode("latin-1"), name=name)   # one of them is not UTF-8
            self.h.load_xml(f"{name}.xml")
        self.lua.execute('''
          returned={}
          local function mail(author,money,fields)
            local m={Author=author,Subject="From "..author,Tagged=true,CanReply=true,CODAmount=0,AttachedItems=0,
              AttachedMoney=money,AttachedDiamonds=0}
            for k,v in pairs(fields or {}) do m[k]=v end
            return m
          end
          UMMMailManager={MailCount=4,
            Mails={mail("Ann",5),mail("Bob",7),mail("Empty",0),mail("System",9,{CanReply=false})},
            GetTagCount=function() return 4 end,CanMassReturn=function() return true end,CanMassDelete=function() end,
            StartAutomation=function(_,action) table.insert(returned,action) end,
            ReturnMail=function(self,index) table.insert(returned,self.Mails[index].Author);return true end}
          UMMFixtureWidget("Frame","ClassicInbox","UIParent").ViewerClosed=function() end
          UIPanelBackdropFrame_SetTexture=function() end   -- the game's own template code
        ''')
        for name, template in (("UMMFrameTab1Tools", "UMMInboxToolsTemplate"), ("UMMFrameTab1Viewer", "UMMMailViewerTemplate")):
            self.h.instantiate(ET.fromstring(f'<Frame xmlns="http://www.runewaker.com/" name="{name}" inherits="{template}"/>'), "UMMFrameTab1")
        self.g.UMMFrameTab1.visible = True
        self.g.UMMFrameTab1Viewer.priv_ParentFrameName = "ClassicInbox"
        self.g.UMMFrameTab1Viewer.priv_ViewIndex = 2
        self.tools, self.reader = "UMMFrameTab1ToolsButtonReturn", "UMMFrameTab1ViewerReturn"

    def question(self):
        dialog = self.g.UMMReturnConfirm
        return self.g.UMMReturnConfirmLabel1.text if dialog.IsVisible(dialog) else None

    def returned(self):
        return list(self.g.returned.values())

    def answer(self, yes):
        self.h.script("UMMReturnConfirmButton1" if yes else "UMMReturnConfirmButton2")
        self.assertIsNone(self.question())

    def test_ticked_mails_go_back_only_after_yes(self):
        self.assertIsNone(self.question())
        self.h.script(self.tools)
        self.assertEqual(self.question(), "|cffffffffReturn 2 mails to their senders?|r", "the empty and the system mail stay")
        self.assertEqual((self.g.UMMReturnConfirmButton1.text, self.g.UMMReturnConfirmButton2.text), ("Yes", "No"))
        self.assertEqual(self.returned(), [])
        self.answer(False)
        self.assertEqual(self.returned(), [])
        self.h.script(self.tools)
        self.answer(True)
        self.assertEqual(self.returned(), ["return"])

    def test_a_list_that_changed_under_the_question_is_not_returned(self):
        self.h.script(self.tools)
        self.lua.execute("UMMMailManager.Mails[2].AttachedMoney=0")
        self.answer(True)
        self.assertEqual(self.returned(), [])

    def test_the_reader_returns_the_mail_it_asked_about_and_no_other(self):
        self.h.script(self.reader)
        self.assertEqual(self.question(), "|cffffffffReturn this mail to its sender?|r")
        self.lua.execute('UMMMailManager.Mails[2].Author="Someone else"')
        self.answer(True)
        self.assertEqual(self.returned(), [])
        self.h.script(self.reader)
        self.answer(True)
        self.assertEqual(self.returned(), ["Someone else"])
        self.assertFalse(self.g.UMMFrameTab1Viewer.visible, "the reader closes with its mail")

    def test_closing_the_reader_takes_its_question_along(self):
        self.h.script(self.reader)
        self.assertIsNotNone(self.question())
        self.g.UMMFrameTab1Viewer.Hide(self.g.UMMFrameTab1Viewer)
        self.assertIsNone(self.question())
        self.assertEqual(self.returned(), [])

    def test_with_the_question_switched_off_mail_goes_back_at_once(self):
        self.lua.execute('UMMSettings:Set("ConfirmReturn",false)')
        self.h.script(self.reader)
        self.assertIsNone(self.question())
        self.h.script(self.tools)
        self.assertIsNone(self.question())
        self.assertEqual(self.returned(), ["Bob", "return"])


if __name__ == "__main__":
    unittest.main()
