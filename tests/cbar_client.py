"""A stand-in for what Cherry's Bar works with in the game: the character's figures, mail, friends, guild, fights, the
game's own frames around the screen's edges, and the mouse, for tests of the whole addon under Lua 5.1.

What the functions return, which events come and in which order follow the code of the game's client and server
(character values, level-up, class swap, the mail notice at login, the guild list, the volume slider). The texts are
made up. The addon's files load in the hub's order, its frames have their real places, and it is used with the mouse.
"""
import re

import rom_client
from rom_client import FRAMES, LAYOUT

CLIENT = FRAMES + LAYOUT + r'''
chat, opened, asked = {}, {}, {} -- opened: windows and dialogs; asked: whispers and invites
SlashCmdList = {}

---------------------------------------------------------------------------
-- The character. classes: main and second, each { name, level, XP, TP, all TP so far }. The class and level that
-- UnitClass and UnitLevel give are the figure's on the screen; XP and TP belong to the main class.
---------------------------------------------------------------------------
CHARACTERS = {
  Cherry = { classes = { { "Warrior", 50, 1000, 200, 90000 }, { "Mage", 45, 300, 100, 70000 } }, gold = 1234567,
    account = 12, bonus = 34, billdin = 56, used = 20, size = 60, bag = {}, bank = {}, points = {}, good = 1.5, goods = {} },
  Berry = { classes = { { "Scout", 20, 5000, 50, 2000 }, { "Rogue", 10, 10, 5, 100 } }, gold = 700,
    account = 12, bonus = 34, billdin = 0, used = 5, size = 60, bag = {}, bank = {}, points = {}, good = 0, goods = {} },
}
local main, figure
function Enter(name)
  myName, me = name, CHARACTERS[name]
  main = me.classes[1]
  figure = { main[1], main[2], me.classes[2][1], me.classes[2][2] }
end
Enter(CHARACTER or "Cherry")
TARGET = nil -- { name, hp, attack }
function UnitName(unit) if unit == "player" then return myName end return TARGET and TARGET.name end
function UnitClass() return figure[1], figure[3] end
function UnitLevel() return figure[2], figure[4] end
function UnitExists(unit) return unit == "player" or TARGET ~= nil end
function UnitHealth(unit) return unit == "player" and 100 or TARGET and TARGET.hp or 0 end
function UnitCanAttack(_, unit) return unit == "target" and TARGET ~= nil and TARGET.attack end
function GetPlayerCombatState() return fighting or false end
function XpFor(level) return level * 1000 end
function GetPlayerExp() return main[3] end
function GetPlayerMaxExp() return XpFor(main[2]) end
function GetTpExp() return main[4] end
function GetTotalTpExp() return main[5] end
function GetPlayerExpDebt() return 0, 0, 0, 0 end
-- What the server sends in one go can still reach the client in parts: with `slow` there is time between them.
local function part() if slow then Picture(0.3) end end
-- XP comes with TP. A level: its TP, then the new level with its larger XP bar, then the figure's level and 0 XP with
-- PLAYER_LEVEL_UP, and after the last level the XP that is left.
function GainXp(amount, tp)
  local xp = main[3] + amount
  while xp >= XpFor(main[2]) do
    xp = xp - XpFor(main[2])
    main[4] = main[4] + 1000 + 100 * main[2]
    SendEvent("TP_EXP_UPDATE")
    part()
    main[2] = main[2] + 1
    SendEvent("PLAYER_EXP_CHANGED")
    part()
    figure[2], main[3] = main[2], 0
    SendEvent("UNIT_LEVEL", "player", main[2])
    SendEvent("PLAYER_LEVEL_UP", main[2])
    part()
  end
  main[3] = xp
  SendEvent("PLAYER_EXP_CHANGED")
  if tp then main[4] = main[4] + tp; SendEvent("TP_EXP_UPDATE") end
end
function SpendTp(amount) main[4] = main[4] - amount; SendEvent("TP_EXP_UPDATE") end
function SwapClass()
  me.classes = { me.classes[2], me.classes[1] }
  local new, levelWas = me.classes[1], figure[2]
  figure = { new[1], new[2], main[1], main[2] }
  SendEvent("UNIT_CLASS_CHANGED", "player")
  if new[2] ~= levelWas then SendEvent("UNIT_LEVEL", "player", new[2]) end
  part()
  main = new
  SendEvent("PLAYER_EXP_CHANGED")
  SendEvent("EXCHANGECLASS_SUCCESS")
end
function SetGold(gold) me.gold = gold; SendEvent("PLAYER_MONEY") end
function GetPlayerMoney(kind) return me[kind == "copper" and "gold" or kind] end
function GetBagCount() return me.used, me.size, 180 end
function BagChange(used) me.used = used; SendEvent("PLAYER_BAG_CHANGED"); SendEvent("RESET_QUESTTRACK"); SendEvent("RESET_QUESTBOOK") end
function GetGoodsItemInfo(i) return "", me.goods[i] and "Thing" or "", me.goods[i] or 0, false end
function GetBagItemCount(id) return me.bag[id] or 0 end
function GetCountInBagByName(name) return me.bag[name] or 0 end
function GetCountInBankByName(name) return me.bank[name] or 0 end
-- one event for honor and for every currency that is kept as points
function SetPoint(group, index, points) me.points[group * 10 + index] = points; SendEvent("PLAYER_HONOR_CHANGED") end
function GetPlayerPointInfo(group, index) return me.points[group * 10 + index] or 0, 0, "" end
function SetGood(good) me.good = good; SendEvent("PLAYER_GOODEVIL_CHANGED") end
function GetPlayerGoodEvil() return me.good, 0 end
WORN = { [0] = { 80, 100, "Helmet", 8000 }, [9] = { 0, 0, "Arrow", 0 }, [16] = { 50, 100, "Sword", 5000 } }
function GetInventoryItemDurable(_, slot) if WORN[slot] then return unpack(WORN[slot]) end end
function GetInventoryItemCount(_, slot) if WORN[slot] then return slot == 9 and 200 or 1 end end
function GetPlayerCurrentSkillValue(skill) return ({ MINING = 12.5, LUMBERING = 3, HERBLISM = 0 })[skill] end
function Daily_count() return 3, 10 end
function GetNumQuestBookButton_QuestBook() return 2 end
function GetQuestInfo(i) return i, 1, "Quest " .. i, 0, 50, false, 0, 0, 1000 + i, i == 1 end
function GetFramerate() return fps or 60 end
function GetPing() return 40 end
function GetServerName() return "Aruna" end
function GetZoneName() return zone or "Varanas" end
function GetPlayerWorldMapPos() return 0.5, 0.25 end

---------------------------------------------------------------------------
-- System messages and mail
---------------------------------------------------------------------------
local TEXTS = { SYS_NEW_MAIL = "You have a new mail!", SYS_GOT_GIFT = "You got a gift. (Item Shop)",
  SYS_UNREAD_MAIL = "Unread mails: %d (%d gifts).", SYS_AC_SELL_SUCCESS = "[Auction] Your %s was sold!",
  SYS_AC_BUYOUT_SUCCESS = "[Auction] You bought %s!" }
function TEXT(key) return TEXTS[key] or key end
function SystemMessage(key, ...) SendEvent("CHAT_MSG_SYSTEM", string.format(TEXT(key), ...)) end
-- whatever comes by mail is announced, what the auction house sends too
function Mail(key, ...)
  if key then SystemMessage(key, ...) end
  SystemMessage("SYS_NEW_MAIL")
end
RENTED = { MailLet = 100, BankLet = 100 } -- the time left, -1 for something that isn't rented
function TimeLet_GetLetTime(key) return RENTED[key] end
function OpenMail() opened[#opened + 1] = "mail"; SendEvent("MAIL_SHOW") end

---------------------------------------------------------------------------
-- Friends and guild. With groups shown, the guild list has a row for each group and only the members of the open ones.
---------------------------------------------------------------------------
FRIENDS = { { "Ann", true }, { "Bob", false }, { "Cid", true } }
function GetFriendCount() return #FRIENDS end
function GetFriendInfo(_, i) local f = FRIENDS[i]; if f then return f[1], 1, f[2] end end
GUILD = { shown = false, closed = {}, members = { { "Dee", "Mage", 50, "Officers", true }, { "Eve", "Scout", 40, "Officers", false },
  { "Fay", "Knight", 30, "Members", true }, { "Gus", "Priest", 20, "Members", true } } }
local function guildList()
  local rows, group = {}, nil
  for _, m in ipairs(GUILD.members) do
    if GUILD.shown and m[4] ~= group then
      group = m[4]
      rows[#rows + 1] = { group, "", "", 0, "", 0, true, GUILD.closed[group] == true }
    end
    if not (GUILD.shown and GUILD.closed[m[4]]) then
      rows[#rows + 1] = { m[1], "Member", m[2], m[3], "", 0, false, false, 1, "", m[5], 0, "", "" }
    end
  end
  return rows
end
function GetNumGuildMembers() return #guildList() end
function GetGuildRosterInfo(i) local row = guildList()[i]; if row then return unpack(row, 1, 14) end end
function GetGuildInfo() return "The Kit" end
function InviteByName(name) asked[#asked + 1] = "invite " .. name end
function ChatFrame_SendTell(name) asked[#asked + 1] = "whisper " .. name end

---------------------------------------------------------------------------
-- Fights
---------------------------------------------------------------------------
function Hit(source, amount) _source, _damage = source, amount; SendEvent("COMBATMETER_DAMAGE") end
function Heal(source, amount) _source, _heal = source, amount; SendEvent("COMBATMETER_HEAL") end
function TargetHealth(hp) TARGET.hp = hp; SendEvent("UNIT_HEALTH", "target", hp) end
function MyHealth(hp) SendEvent("UNIT_HEALTH", "player", hp) end

---------------------------------------------------------------------------
-- Windows, the volume, the tooltip
---------------------------------------------------------------------------
function ToggleUIFrame(frame) opened[#opened + 1] = frame:GetName() end
function ToggleCharacter(name) opened[#opened + 1] = name end
function ToggleSocialFrame(name) opened[#opened + 1] = name end
function ToggleGameMenu() opened[#opened + 1] = "game menu" end
function StaticPopup_Show(which) opened[#opened + 1] = which end
function Logout() opened[#opened + 1] = "logout" end
function OpenBank() opened[#opened + 1] = "bank" end
function ReloadUI() opened[#opened + 1] = "reload" end
function UIPanelAnchorFrame_ResetAnchorAll() opened[#opened + 1] = "places" end
-- the client passes over a change of one percent or less
volume = 80
function MasterVolumeSlider_GetValue() return volume end
function MasterVolumeSlider_SetValue(value) if math.abs(value - volume) > 1 then volume = value end end

local tip = {}
function TooltipText() return GameTooltip:IsVisible() and table.concat(tip, "\n") or "" end
function GetScreenWidth() return SCREEN[1] end

---------------------------------------------------------------------------
-- The game's own files: its frames, at the places its layout files give them. Reload UI runs them again.
---------------------------------------------------------------------------
function StockFiles()
  Frame("WorldFrame", nil, nil, true)
  WorldFrame.w, WorldFrame.h = SCREEN[1] / uiScale, SCREEN[2] / uiScale
  Frame("UIParent", nil, WorldFrame, true)
  UIParent:SetAnchor("TOPLEFT", "TOPLEFT", "WorldFrame", 0, 0)
  UIParent:SetAnchor("BOTTOMRIGHT", "BOTTOMRIGHT", "WorldFrame", 0, 0)
  local function game(name, w, h, point, x, y, shown)
    Frame(name, nil, UIParent, shown ~= false)
    Place(_G[name], "Frame", w, h, "LOW", 0, true, 12)
    _G[name]:SetAnchor(point, point, "UIParent", x, y)
  end
  game("PlayerFrame", 300, 90, "TOPLEFT", 0, 0)
  game("TargetFrame", 200, 60, "TOP", -64, 2, false) -- shown with a target
  game("PlayerBuffButton1", 30, 30, "TOPRIGHT", -200, 10)
  game("UnitFrame_party1", 120, 50, "TOPLEFT", 2, 118)
  game("MinimapFrameBorder", 180, 180, "TOPRIGHT", 0, -1)
  game("MinimapFrame", 150, 150, "TOPRIGHT", -12, 32)
  game("HouseFrame", 60, 20, "TOPLEFT", 310, 0)
  game("PlayerBuffFrame", 200, 60, "TOPRIGHT", -200, 10, false)
  game("MainMenuFrame", 500, 40, "BOTTOM", 0, 0)
  game("MainActionBarFrame", 400, 40, "BOTTOMRIGHT", -96, -46)
  game("ChatFrame1", 400, 200, "BOTTOMLEFT", 0, -66)
  game("EquipDameFrame", 60, 90, "BOTTOMRIGHT", -10, -100)
  Frame("ExperienceFrame", nil, UIParent, true)
  Place(ExperienceFrame, "Frame", 0, 12, "LOW", 0, true, 12)
  ExperienceFrame:SetAnchor("BOTTOMLEFT", "BOTTOMLEFT", "UIParent", 100, 0)
  ExperienceFrame:SetAnchor("BOTTOMRIGHT", "BOTTOMRIGHT", "UIParent", -106, 0)
  for _, name in ipairs({ "BagFrame", "WorldMapFrame", "UI_QuestBook", "GameMenuFrame", "SYS_Settings_Frame", "MacroFrame" }) do
    game(name, 300, 400, "CENTER", 0, 0, false)
  end
  Frame("DEFAULT_CHAT_FRAME", nil, UIParent, true)
  Frame("SYS_AudioSettings_MasterVolumeSlider", nil, UIParent, false)
  Frame("GameTooltip", nil, UIParent, false)
  Place(GameTooltip, "Frame", 200, 80, "TOOLTIP", 0, false, 12)
  function GameTooltip:SetOwner(owner, anchor) self.owner, self.side = owner:GetName(), anchor end
  function GameTooltip:SetText(text) tip = { text } end
  function GameTooltip:AddLine(text) tip[#tip + 1] = text end
  function GameTooltip:AddDoubleLine(left, right) tip[#tip + 1] = left .. " " .. right end
end
StockFiles()
'''


def plain(text):
    """A text without its colours."""
    return re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", text)


class Bar(rom_client.Game):
    """Cherry's Bar after a login. saved: its settings of an earlier session, unread: the numbers of the game's message
    about unread mail (all, gifts), screen: its size in pixels, scale: the interface's."""

    folder, client, layout = "CherrysBar", CLIENT, True

    def __init__(self, saved=None, character="Cherry", unread=(0, 0), screen=(1600, 900), scale=1, start=True, setup=""):
        self.unread = unread
        super().__init__({"CherrysBar_DB": saved} if saved else None, start, setup, CHARACTER=character, SCREEN=screen, uiScale=scale)

    def start(self):
        """What the game does after the addon's files: the saved tables, then what the server had sent meanwhile (at a
        login the message about unread mail), and LOADING_END a moment after the loading screen."""
        self.g.SendEvent("VARIABLES_LOADED")
        if self.unread:
            self.g.SystemMessage("SYS_UNREAD_MAIL", *self.unread)
            self.g.SendEvent("CHAT_MSG_SYSTEM", "Welcome to Taborea!")
            self.unread = None
        self.seconds(0.3)
        self.g.SendEvent("LOADING_END")
        self.seconds(0.3)

    def switch(self, character, unread=(0, 0)):
        """Another character of the account, without leaving the game: Lua stays, the files run again."""
        self.unread = unread
        self.g.Enter(character)
        self.reload()

    # What is on the screen

    def frame(self, key):
        """The name of a display's frame."""
        return "CBar_D%d" % self.eval(f"CherrysBar.Displays.byKey.{key}.slot")

    def shown(self, name):
        return self.eval(f"{name}:IsVisible(true)")

    def box(self, name):
        """Left, top, width and height in the interface's units."""
        return self.eval(f"Rect({name})")

    def text(self, key):
        """A display's text, None while the display isn't on the screen."""
        name = self.frame(key)
        return plain(self.eval(f"{name}Text:GetText()")) if self.shown(name) else None

    @property
    def tooltip(self):
        return plain(self.g.TooltipText())

    @property
    def rows(self):
        """The texts of the open menu's rows."""
        if not self.shown("CBar_Menu"):
            return []
        return [plain(self.eval(f"CBar_MenuRow{i}Text:GetText()")) for i in range(1, 25) if self.shown(f"CBar_MenuRow{i}")]

    # What a player does

    def to(self, name):
        """The mouse goes to the middle of a frame, which has to be the one on top there."""
        self.g.MouseTo(*self.eval(f"Middle({name})"))
        assert self.eval("UnderMouse():GetName()") == name, self.eval("UnderMouse():GetName()")

    def away(self):
        """The mouse goes where nothing of the addon is."""
        self.g.MouseTo(*self.eval("Middle(WorldFrame)"))

    def click(self, name, key="LBUTTON"):
        self.to(name)
        self.g.MouseDown(key)
        self.g.MouseUp(key)

    def pick(self, text, key="LBUTTON"):
        """Clicks a row of the open menu."""
        self.click("CBar_MenuRow%d" % (self.rows.index(text) + 1), key)

    def put(self, key, bar, fmt=None):
        """Puts a display on a bar, with this text."""
        self.run(f"local D = CherrysBar.Displays; local def = D.byKey.{key}; "
                 + (f"D.Config(def).fmt = {rom_client.quoted(fmt)}; " if fmt else "") + f"D.SetBar(def, '{bar}')")
