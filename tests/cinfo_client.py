"""A stand-in for what Cherry's Info works with in the game: units, tooltips, health bars over heads, whisper windows, the
quest book, buffs, macros and NPC tracking, for tests of the whole addon under Lua 5.1.

What the functions return and the order in which things happen follow the game client's own code (UnitFrame, GameTooltip,
ObjectBloodBar, chatMsn, NpcTrackFrame, MacroFrame, BuffFrame). Lua code that comes with the game isn't in that code, so
its functions here do the least that the addon needs. The addon's files load in the hub's order, windows included.
"""
from lupa.lua51 import LuaRuntime

from rom_client import FRAMES, KIT, ROOT, lua_value, xml_as_lua

FOLDER = "CherrysInfo/"

CLIENT = FRAMES + r'''
chat, searches, sent, popups, linked, sounds = {}, {}, {}, {}, {}, {}
SlashCmdList, StaticPopupDialogs, UIPanelWindows = {}, {}, {}
saved = {}
function SaveVariables(name) saved[name] = true end
mods = { shift = false, ctrl = false, alt = false }
function IsShiftKeyDown() return mods.shift end
function IsCtrlKeyDown() return mods.ctrl end
function IsAltKeyDown() return mods.alt end
function GetUIScale() return 1 end
function GetAccountName() return "account" end
function GetCurrentRealm() return "|cff00ff00(EU) Aruna|r" end
function GetLanguage() return LANGUAGE end
function PlaySoundByPath(path) sounds[#sounds + 1] = path end
function GetTickCount() return now * 1000 end
function GetCurrentGameTime() return 100 end
function GetZoneLocalName(map) return map and "Zone " .. map end
function SendSystemChat(text) chat[#chat + 1] = text end
function SendChatMessage(text, kind, _, to) sent[#sent + 1] = { text = text, kind = kind, to = to } end
function ClickRepairAllButton() repairs = (repairs or 0) + 1 end
function OpenColorPickerFrame(...) colorPicker = { ... } end
function OpenColorPickerFrameEx(info) colorPicker = info end

-- the game's words
local CLASSES = { WARRIOR = "Warrior", RANGER = "Scout", THIEF = "Rogue", MAGE = "Mage", AUGUR = "Priest", KNIGHT = "Knight",
  WARDEN = "Warden", RUNEDANCER = "Runedancer", DRUID = "Druid", PSYRON = "Champion", HARPSYN = "Warlock", GM = "GM" }
function GetSystemString(key) return CLASSES[string.match(key, "^SYS_CLASSNAME_(%a+)$")] or key end
C_RANGER, C_MAGE, C_DRUID, C_AUGUR = "Scout", "Mage", "Druid", "Priest"
C_CRITICAL_PERCENTAGE = "Critical %.1f%%"
LIFESKILL_WOOD, LIFESKILL_MINING, LIFESKILL_HERB = "Woodcutting", "Mining", "Herbalism"
LUA_GATHER_TIPS_LOWLV = "Needs <POINT>"
UI_MINIMAP_TIME_NIGHT, UI_MINIMAP_TIME_MORNING, UI_MINIMAP_TIME_DAYTIME, UI_MINIMAP_TIME_DUSK = "Night", "Morning", "Day", "Dusk"
CHAT_ZONE_GET, CHAT_PARTY_GET, CHAT_GUILD_GET, CHAT_RAID_GET, CHAT_YELL_GET = "[Zone]", "[Party]", "[Guild]", "[Raid]", "[World]"
NAMES = {} -- [NPC id] = name
function TEXT(key)
  if type(_G[key]) == "string" then return _G[key] end
  return NAMES[tonumber(string.match(key, "^Sys(%d+)_name$"))] or key
end

function CreateUIComponent(kind, name, parent)
  if FrameNamed(name) then return FrameNamed(name) end
  local made = Frame(name, nil, assert(FrameNamed(parent), "no parent " .. tostring(parent)), true)
  made.kind = kind
  return made
end
---------------------------------------------------------------------------
-- Units. UNITS[unit] = { name, class, sub, level, subLevel, hp, hpMax, mana, manaMax, manaType, skill, skillMax, skillType,
-- race, sex (2 elite, 3 boss), player, attack, quest, master, mine, last (health before the last change) }
---------------------------------------------------------------------------
UNITS = { player = { name = "Aria", player = true, class = "Mage", sub = "Priest", level = 60, subLevel = 50, hp = 5000,
  hpMax = 5000, mana = 3000, manaMax = 3000, manaType = 1 } }
local function field(name, default)
  return function(unit)
    local u = UNITS[unit]
    if u then
      if u[name] == nil then return default end
      return u[name]
    end
  end
end
function UnitExists(unit) return UNITS[unit] ~= nil end
UnitName = field("name")
function UnitIsPlayer(unit) return UNITS[unit] ~= nil and UNITS[unit].player == true end
function UnitClass(unit) local u = UNITS[unit]; if u then return u.class or "", u.sub or "" end end
function UnitLevel(unit) local u = UNITS[unit]; if u then return u.level or 1, u.subLevel or 0 end end
-- of a monster or NPC the client only knows the health in percent
function UnitHealth(unit)
  local u = UNITS[unit]
  if not u then return 0 end
  return u.player and u.hp or math.ceil(100 * u.hp / u.hpMax)
end
function UnitMaxHealth(unit) local u = UNITS[unit]; return u and (u.player and u.hpMax or 100) or 0 end
function UnitChangeHealth(unit) local u = UNITS[unit]; return u and u.hp - (u.last or 0) or 0 end
function UnitMana(unit) local u = UNITS[unit]; return u and u.mana or 0 end
function UnitMaxMana(unit) local u = UNITS[unit]; return u and u.manaMax or 0 end
function UnitManaType(unit) local u = UNITS[unit]; return u and u.manaType or 0 end
function UnitSkill(unit) local u = UNITS[unit]; return u and u.skill or 0 end
function UnitMaxSkill(unit) local u = UNITS[unit]; return u and u.skillMax or 0 end
function UnitSkillType(unit) local u = UNITS[unit]; return u and u.skillType or 0 end
UnitRace, UnitSex = field("race", ""), field("sex", 0)
UnitMaster, UnitQuestMsg, UnitIsMine = field("master"), field("quest"), field("mine", false)
function UnitMineMsg(unit) return "Mine", "MINING", 10, 5 end
function UnitCanAttack(_, unit) return UNITS[unit] ~= nil and UNITS[unit].attack == true end
function UnitInParty() return false end
function UnitInRaid() return false end
UnitDifficultyColor = {}
for i = 1, 6 do UnitDifficultyColor[i] = { r = 1, g = 1, b = i / 10 } end
function GetPlayerAbility() return 500, 100 end
function GetPlayerCurrentSkillValue() return 20.5 end
function GetCurrentVocLV() return UNITS.player.level end

-- the group search answers with an event a moment later
FOUND = {}
function SearchGroupPeople(...) searches[#searches + 1] = { ... } end
function GetSearchGroupResult(i) if i == -1 then return #FOUND end if FOUND[i] then return unpack(FOUND[i]) end end

---------------------------------------------------------------------------
-- The tooltip: SetText starts over, AddLine and AddDoubleLine write below; none of them shows it
---------------------------------------------------------------------------
local lines = 0
-- its text as seen, a line of its own for every line break
function TooltipText()
  if not GameTooltip:IsVisible() then return "" end
  local out = {}
  for i = 1, lines do
    local right = _G["GameTooltipTextRight" .. i]
    out[#out + 1] = _G["GameTooltipTextLeft" .. i]:GetText() .. (right:IsVisible() and " " .. right:GetText() or "")
  end
  return table.concat(out, "\n")
end
-- The unit under the mouse. The game's own window shows its name and level before addons get the event.
function Hover(unit)
  UNITS.mouseover = unit
  if unit then
    GameTooltip:SetOwner(UIParent, "ANCHOR_BOTTOMRIGHT")
    GameTooltip:SetText(unit.name, 1, 1, 0)
    GameTooltip:AddLine("Level " .. (unit.level or 1))
    GameTooltip:Show()
  else
    GameTooltip:Hide()
  end
  SendEvent("UPDATE_MOUSEOVER_UNIT")
end

---------------------------------------------------------------------------
-- Health bars over heads. BARS[number] = a unit; after every picture the client writes the used ones again.
---------------------------------------------------------------------------
BARS, titles = {}, false
afterPicture[#afterPicture + 1] = function()
  for i = 1, 40 do
    local name, unit = "OBloodBar" .. i, BARS[i]
    if _G[name]:IsVisible() then _G[name]:Hide() end
    if unit then
      _G[name]:Show()
      _G[name .. "Title"]:SetText(unit.name .. (titles and unit.title and "\n[" .. unit.title .. "]" or ""))
      _G[name .. "BarLevel"]:SetText(unit.level)
      _G[name .. "Bar"]:SetValue(math.ceil(100 * unit.hp / unit.hpMax))
      _G[name .. "BarValue"]:SetText(math.ceil(100 * unit.hp / unit.hpMax))
    end
  end
end
-- the numbers a player sees on one bar
function SeenOnBar(i)
  local out = {}
  for _, label in ipairs({ _G["OBloodBar" .. i .. "BarValue"], FrameNamed("pbInfoBloodBarText" .. i) }) do
    if label:IsVisible(true) then out[#out + 1] = label:GetText() end
  end
  return table.concat(out, " + ")
end

---------------------------------------------------------------------------
-- Chat frames and whisper windows
---------------------------------------------------------------------------
printed = { {}, {} } -- [chat frame] = its lines
function GetCraftItemType() end
-- a line that arrives in a chat frame
function Say(text, frame) arg1 = text; ChatFrame_OnEvent(_G["ChatFrame" .. (frame or 1)], "CHAT_MSG_SAY") end

function BSF_RGBA2number(r, g, b, a) return r .. "," .. g .. "," .. b .. "," .. a end
MSN = { on = true } -- the game's option "whisper windows"
WINDOWS = {}
function Chat_GetMsnInfo(id)
  local w = WINDOWS[id]
  if w then return w.used == true, 1, w.type, w.channel, 0, 0, w.target, "" end
end
function CRG_GetChannelName(id) return WINDOWS[id].channel end
function CRF_MsnWnd_AddMessage(this, text, color)
  local list = WINDOWS[this:GetID()].lines
  list[#list + 1] = { text = text, color = color }
end
local function windowOf(target)
  for id, w in ipairs(WINDOWS) do if w.used and w.target == target then return id, w end end
end
function Chat_ClearAllMsg(id) WINDOWS[id].lines = {} end
function OpenWindow(target) local _, w = windowOf(target); w.popup = nil; w.frame:Show() end
-- the small x: the window is gone, a later whisper gets a new one
function CloseWindow(target) local _, w = windowOf(target); w.frame:Hide(); w.used, w.lines, w.popup = false, {}, nil end
function MinimizeWindow(target) local _, w = windowOf(target); w.frame:Hide() end
-- a whisper that nobody opens fades out, and its window is free for the next one
beforePicture[#beforePicture + 1] = function()
  for _, w in ipairs(WINDOWS) do
    if w.popup and now > w.popup then w.used, w.popup = false, nil end
  end
end
-- MsnManager::HaveNewWhisper
local function toWindow(target, writer, text, open)
  if not MSN.on then return end
  local id, w = windowOf(target)
  if not w then
    for i, free in ipairs(WINDOWS) do if not free.used then id, w = i, free; break end end
    if not w then return end
    w.used, w.type, w.target = true, 0, target
    if open then w.frame:Show() else w.popup = now; SendEvent("CHAT_MSN_POPUP", id) end
  end
  if w.popup then w.popup = now + 14 end
  CRF_TalkFrame_AddMessage(w.frame, writer, text)
end
local function link(name) return "|Hplayer:" .. name .. "|h[" .. name .. "]|h" end
function WhisperFrom(name, text) SendEvent("CHAT_MSG_WHISPER", text, link(name)); toWindow(name, name, text, false) end
function WhisperTo(name, text) SendEvent("CHAT_MSG_WHISPER_INFORM", text, link(name)); toWindow(name, UNITS.player.name, text, true) end
-- an NPC's whisper comes with the event alone
function NpcWhisper(name, text) SendEvent("CHAT_MSG_WHISPER", text, name) end
function WindowText(target)
  local out, _, w = {}, windowOf(target)
  for _, line in ipairs(w and w.lines or {}) do out[#out + 1] = line.text end
  return table.concat(out, "\n")
end
'''
CLIENT += r'''
---------------------------------------------------------------------------
-- Bags, bank and links
---------------------------------------------------------------------------
BAG, BANK = {}, {} -- [slot] = { name, count }
function GetGoodsItemInfo(i) local x = BAG[i]; if x then return "icon", x[1], x[2] end return "", "", 0 end
function GetBankItemInfo(i) local x = BANK[i]; if x then return "icon", x[1], x[2] end return "", "", 0 end
function GetBagItemInfo(i) return i + 60, "icon", BAG[i + 60] and BAG[i + 60][1] or "", 1 end
local function itemLink(id) return function(i) if i then return string.format("|Hitem:%x 0 0|h|cffffffff[Thing]|r|h", id + i) end end end
GetBagItemLink, GetBankItemLink, GetItemMallLink = itemLink(200000), itemLink(210000), itemLink(220000)
GetStoreSellItemLink, GetStoreBuyBackItemLink = itemLink(230000), itemLink(240000)
function GetSkillHyperLink(tab, i) return "|Hskill:" .. (490000 + tab * 100 + i) .. "|h[Skill]|h" end

---------------------------------------------------------------------------
-- Quest book: QUESTS[index] = { name, kind, group, level, daily, lines, summary, turnIn, giver }; TRACKED = book indexes
---------------------------------------------------------------------------
QUESTS, TRACKED, viewed, dailiesDone = {}, {}, nil, 3
function GetNumQuestBookButton_QuestBook() return #QUESTS end
function GetQuestInfo(i)
  local q = QUESTS[i]
  if q then return i, 1, q.name .. (q.kind and " (" .. q.kind .. ")" or ""), 1, q.level or 1, q.daily == true end
end
function GetQuestId(i) return QUESTS[i] and 420000 + i end
function GetQuestTrack(i) if i == -1 then return #TRACKED end return TRACKED[i] end
function GetQuestRequest(id, i)
  local q = QUESTS[id]
  if not q then return end
  if i == -2 then return q.name elseif i == -3 then return q.level or 1 end
  return (q.lines or {})[i]
end
function ViewQuest_QuestBook(i) viewed = QUESTS[i] end
function GetQuestDetail_QuestDetailShort() return viewed and viewed.summary or "" end
function GetQuestDetail_QuestDetail() return "" end
function GetQuestDesc_QuestDetail() return "" end
function GetQuestExp_QuestDetail() return 1000 end
function GetQuestTP_QuestDetail() return 100 end
function GetQuestMoney_QuestDetail() return 50 end
function QuestDetail_GetRequestQuestNPC() if viewed and viewed.turnIn then return viewed.turnIn end end
function QuestDetail_GetQuestNPC() if viewed and viewed.giver then return viewed.giver end end
function QuestBook_GetQuestHyperLink(i) return "|Hquest:" .. i .. "|h[" .. QUESTS[i].name .. "]|h" end
function QuestBookItem_OnEnter(this) stockQuestEnter = (stockQuestEnter or 0) + 1 end
function Daily_count() return dailiesDone, 10 end
-- the quest book's list: a group's title, then its quests
function TreeView_GetCollect()
  local list = {}
  for i, q in ipairs(QUESTS) do
    list[#list + 1] = { type = 0, id = q.group or 1 }
    list[#list + 1] = { type = 1, id = i }
  end
  return { list = list }
end
function GetQuestCatalogInfo(id) return "Group " .. id end
function WorldMap_SelectMapMenu_OnClick(entry) mapShown = entry.value end

---------------------------------------------------------------------------
-- NPC tracking: NPCS = { { id, name, map, x, y }, ... } in the order of the game's list
---------------------------------------------------------------------------
NPCS, results, TRACE, traceMax = {}, {}, {}, 5
local function find(test)
  results = {}
  for _, npc in ipairs(NPCS) do if test(npc) then results[#results + 1] = npc end end
  return #results
end
function NpcTrack_SearchNpc(name) return find(function(npc) return string.find(npc[2], name, 1, true) ~= nil end) end
function NpcTrack_SearchNpcByDBID(id) return find(function(npc) return npc[1] == id end) end
function NpcTrack_GetNpc(i) if results[i] then return unpack(results[i]) end end
function NpcTrack_GetMax() return traceMax end
function NpcTrack_SetMax(n) assert(n >= 1 and n <= 10); traceMax = n end
-- a slot above the maximum is emptied; with a slot and an id alone the maximum isn't looked at
function NpcTrack_SetTarget(slot, id, r, g, b)
  if r and slot > traceMax then TRACE[slot] = nil else TRACE[slot] = { id = id, r = r, g = g, b = b } end
end
function NpcTrackFrame_QuickTrackByNpcID(id) quick = id; TRACE[1] = { id = id } end
function NpcTrackFrame_UpdateTarget() end
function NpcTrackFrame_UpdateNpcList() end

---------------------------------------------------------------------------
-- Buffs: EFFECTS in the client's order, { name, id, bad = harmful, hidden = never drawn, time = seconds left or nil }
---------------------------------------------------------------------------
EFFECTS = {}
local function nth(bad, i)
  local n = 0
  for raw, e in ipairs(EFFECTS) do
    if (e.bad == true) == bad and not e.hidden then
      n = n + 1
      if n == i then return e, raw end
    end
  end
end
local function effect(e) if e then return e.name, "icon/" .. e.name, e.stacks or 0, e.id, nil end end
function UnitBuff(_, i) return effect((nth(false, i))) end
function UnitDebuff(_, i) return effect((nth(true, i))) end
function UnitBuffLeftTime(_, i) local e = nth(false, i); return e and e.time end
function UnitDebuffLeftTime(_, i) local e = nth(true, i); return e and e.time end
function UnitBuffInfo(_, i) return effect(EFFECTS[i]) end
function GetPlayerBuffLeftTime(i) local e = EFFECTS[i + 1]; return e and math.floor(e.time or 0) or 0 end
function CancelPlayerBuff(i) local _, raw = nth(false, i); if raw then table.remove(EFFECTS, raw); SendEvent("UNIT_BUFF_CHANGED", "player") end end
beforePicture[#beforePicture + 1] = function(elapsed)
  for i = #EFFECTS, 1, -1 do
    local e = EFFECTS[i]
    if e.time then
      e.time = e.time - elapsed
      if e.time <= 0 then table.remove(EFFECTS, i); SendEvent("UNIT_BUFF_CHANGED", "player") end
    end
  end
end

---------------------------------------------------------------------------
-- Macros: 56 places; the game's own icons are 0 .. STOCK_ICONS - 1. ACTIONS[slot] = a macro's number
---------------------------------------------------------------------------
MACROS, ACTIONS, STOCK_ICONS = {}, {}, 200
function GetNumMacroIcons() return STOCK_ICONS end
function GetMacroIconInfo(icon)
  if type(icon) == "number" and icon >= 0 and icon < STOCK_ICONS then return "interface/icons/stock" .. icon end
  return "Interface\\Icons\\Icon-Default"
end
function GetMacroInfo(i) local m = MACROS[i]; if m then return m.icon, m.name, m.text end end
function HasMacro(i) return MACROS[i] ~= nil end
function EditMacro(i, name, icon, text)
  MACROS[i] = name and { name = name, icon = icon, text = text or "" } or nil
  SendEvent("MACROFRAME_UPDATE")
end
function GetActionInfo(slot)
  local m = MACROS[ACTIONS[slot]]
  if m then return GetGameIcon(m.icon), m.name, 0 end
  return nil, nil, 0
end
local iconOf = GetMacroIconInfo -- the action bar asks the client itself, not the Lua function
function GetGameIcon(icon) return iconOf(icon) end
function CursorItemType() return cursor end
function PickupMacroItem(i) cursor = cursor == nil and "macro" or nil end
-- the question's text is put together with format, as the game does it
function StaticPopup_Show(which, argument)
  local dialog = assert(StaticPopupDialogs[which], which)
  popups[#popups + 1] = { which = which, text = string.format(dialog.text, argument), dialog = dialog }
end
function Answer(yes)
  local popup = table.remove(popups)
  if yes then popup.dialog.OnAccept() end
end

loadCount = {}

---------------------------------------------------------------------------
-- The game's own files: its frames and Lua functions. Reload UI runs them again, in the same Lua state.
---------------------------------------------------------------------------
function StockFiles()
  function ShowUIPanel(which) if which then which:Show() end end
  function HideUIPanel(which) if which then which:Hide() end end
  function ToggleUIFrame(which) if which:IsVisible() then which:Hide() else which:Show() end end
  function UIPanelBackdropFrame_SetTexture() end
  function UIPanelFrame_Initialize() end
  function UIPanelScrollBar_OnValueChanged() end
  function UIPanelScrollBar_OnMouseWheel() end
  function ChatEdit_OpenEditBox(text, box) box:SetText(text); box:Show() end
  function GetKeyboardFocus() end
  MACRO_CONTENT, MACRO_CONTENT_LENGTH = "Macro", "255 letters"
  -- Frames of the game that the addon hangs its own on, or shows and hides
  for _, name in ipairs({ "UIParent", "WorldFrame", "TargetFrame", "PlayerBuffFrame", "QuestTrackerFrame", "MinimapFrame",
      "CastingBarFrame", "WorldMapViewFrame" }) do Frame(name, nil, nil, true) end
  for _, name in ipairs({ "MacroFrame", "UI_QuestBook", "WorldMapFrame", "WorldMapIconMenu", "ColorPickerFrame", "MailFrame",
      "AddonManagerMiniFrame" }) do Frame(name) end
  CastingBarFrame.visible = false
  Frame("CastingBarText", nil, CastingBarFrame, true); Frame("CastingBarBorderMiddle", nil, CastingBarFrame, true)
  Frame("TargetPortrait", nil, TargetFrame, true)
  Frame("DEFAULT_CHAT_EDITBOX")
  for i = 1, 16 do Frame("PlayerBuffButton" .. i, i, PlayerBuffFrame, true) end
  for i = 1, 8 do Frame("PlayerDebuffButton" .. i, i, PlayerBuffFrame, true) end
  function OnClick_QuestTrackButton() stockButton = (stockButton or 0) + 1 end
  function OnEnter_MinimapTimeIcon(icon) GameTooltip:SetOwner(icon, "ANCHOR_LEFT"); GameTooltip:SetText("Day"); GameTooltip:Show() end

  -- dropdowns
  local filling
  function UIDropDownMenu_Initialize(menu, fill) menu.buttons, filling = {}, menu; fill() end
  function UIDropDownMenu_AddButton(info) filling.buttons[#filling.buttons + 1] = info end
  function UIDropDownMenu_SetSelectedID(menu, id) menu.selected = id end
  function UIDropDownMenu_GetSelectedID(menu) return menu.selected end
  function UIDropDownMenu_SetWidth() end
  function ToggleDropDownMenu() end
  UnitPopupButtons, UnitPopupMenus = {}, { LOOT_THRESHOLD = {} }

  Frame("GameTooltip", nil, UIParent)
  for i = 1, 40 do
    Frame("GameTooltipTextLeft" .. i, nil, GameTooltip); Frame("GameTooltipTextRight" .. i, nil, GameTooltip)
  end
  lines = 0
  function GameTooltip:ClearLines()
    for i = 1, lines do _G["GameTooltipTextLeft" .. i]:Hide(); _G["GameTooltipTextRight" .. i]:Hide() end
    lines = 0
  end
  function GameTooltip:AddLine(text, r, g, b)
    if lines == 40 then return end
    lines = lines + 1
    local label = _G["GameTooltipTextLeft" .. lines]
    label:SetText((type(text) == "string" or type(text) == "number") and text or "")
    label:SetColor(r or 1, g or 1, b or 1)
    label:Show()
  end
  function GameTooltip:AddDoubleLine(left, right, r, g, b)
    self:AddLine(left, r, g, b)
    if right and right ~= "" then _G["GameTooltipTextRight" .. lines]:SetText(right); _G["GameTooltipTextRight" .. lines]:Show() end
  end
  function GameTooltip:SetText(text, r, g, b) self:ClearLines(); self:AddLine(text, r, g, b) end
  function GameTooltip:SetOwner(owner, anchor) assert(owner, "no owner"); self.owner, self.point = owner, anchor end
  function GameTooltip:IsOwned(owner) return self.owner == owner end
  GameTooltip.OnHide = function(self) self.owner = nil end
  local function item(name) return function(self, a, b) self:SetText(name .. " " .. tostring(a) .. (b and " " .. tostring(b) or "")); self:Show() end end
  for _, name in ipairs({ "SetBagItem", "SetBankItem", "SetSkillItem", "SetTitle", "SetItemMall", "SetStoreItem", "SetHyperLink" }) do
    GameTooltip[name] = item(string.sub(name, 4))
  end

  function GameTooltip:SetUnitBuff(_, i) local e = nth(false, i); self:SetText(e and e.name or ""); self:Show() end
  function GameTooltip:SetUnitDebuff(_, i) local e = nth(true, i); self:SetText(e and e.name or ""); self:Show() end
  for i = 1, 40 do
    local name = "OBloodBar" .. i
    Frame(name, nil, WorldFrame)
    Frame(name .. "Title", nil, _G[name], true)
    local bar = Frame(name .. "Bar", nil, _G[name], true)
    Frame(name .. "BarLevel", nil, bar, true); Frame(name .. "BarValue", nil, bar, true)
    rawset(bar, "high", 100)
  end
  Frame("DEFAULT_CHAT_FRAME", 1, UIParent, true)
  ChatFrame1 = DEFAULT_CHAT_FRAME
  Frame("ChatFrame2", 2, UIParent, true)
  for i = 1, 2 do
    local frame = _G["ChatFrame" .. i]
    function frame:AddMessage(text) printed[i][#printed[i] + 1] = text; chat[#chat + 1] = text end
  end
  DEFAULT_CHAT_CHANNEL = { "SAY", "ZONE", "PARTY", "GUILD", "WHISPER", "CHANNEL", "YELL" }
  function ChatFrame_OnEvent(this, event) if arg1 then this:AddMessage(arg1, 1, 1, 1) end end
  for id = 1, 10 do WINDOWS[id] = { frame = Frame("CRG_Chat" .. id .. "_TalkFrame", id, UIParent), lines = {} } end
  function CRF_MsnWnd_OnShow() end
  function CRF_MsnWnd_OnHide() end
  function CRF_TalkFrame_AddMessage(this, who, msg) CRF_MsnWnd_AddMessage(this, who .. ": " .. msg, "stock") end
  for id = 1, 10 do
    WINDOWS[id].frame.OnShow = function(self) CRF_MsnWnd_OnShow(self) end
    WINDOWS[id].frame.OnHide = function(self) CRF_MsnWnd_OnHide(self) end
  end
end
StockFiles()

-- Reload UI: what is to be saved goes to the file, the frames and the game's own files start anew, everything else that
-- is in Lua stays. ReadSaved comes after the addons' files.
local file = {}
function Reload()
  local function copy(value)
    if type(value) ~= "table" then return value end
    local out = {}
    for k, v in pairs(value) do out[k] = copy(v) end
    return out
  end
  file = {}
  for name in pairs(saved) do file[name] = copy(_G[name]) end
  saved = {}
  ClearFrames()
  StockFiles()
end
function ReadSaved() for name, value in pairs(file) do _G[name] = value end end
'''


class Game:
    """Cherry's Info after a login. settings: pbInfo's saved settings of an earlier session (None: a first start);
    saved: other saved tables. clock: hours, minutes, seconds that the kit's clock shows, None while it's unknown."""

    def __init__(self, settings=None, saved=None, clock=None, language="ENEU", start=True, setup=""):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.g = self.lua.globals()
        self.g.LANGUAGE = language
        self.lua.execute(CLIENT)
        load = self.lua.eval("function(read) loadfile = function(path) loadCount[path] = (loadCount[path] or 0) + 1 "
                             "local text = read(path) if not text then return nil, 'no file ' .. path end "
                             "return loadstring(text, path) end "
                             "dofile = function(path) return assert(loadfile(path))() end end")
        load(self._read)
        # as in the game: no os and io library
        self.lua.execute("os, io, debug, package, require, module = nil "
                         'CherrysKit_Paths = { CherrysInfo = "Interface/AddOns/CherrysKit/CherrysInfo/" }')
        self.set_clock(clock)
        self.lua.execute(setup)
        self.saved = dict(saved or {})
        if settings is not None:
            self.saved["pbInfoSettings"] = settings
        self.load()
        for name, value in self.saved.items():  # read before VARIABLES_LOADED is sent
            self.g[name] = lua_value(self.lua, value)
        if start:
            self.start()

    @staticmethod
    def _read(path):
        file = ROOT / path.replace("\\", "/")
        return file.read_bytes().decode("utf-8-sig", "replace") if file.is_file() else None

    def set_clock(self, clock):
        if clock is None:
            self.lua.execute("CherrysClock = { Time = function() end, Date = function() end, UTC = function() end, Now = function() end }")
            return
        hour, minute, second = clock
        self.lua.execute(f"""
          local from, start = now, {hour * 3600 + minute * 60 + second}
          local function time() return start + math.floor(now - from) end
          CherrysClock = {{ UTC = function() return time() end, Now = function() return time() end,
            Time = function() local t = time(); return math.floor(t / 3600) % 24, math.floor(t / 60) % 60, t % 60 end,
            Date = function() return 2026, 12, 25 end }}""")

    def load(self):
        """Runs the addon's files."""
        files = [line.strip() for line in (KIT / "CherrysKit.toc").read_text(encoding="utf-8-sig").splitlines()
                 if line.startswith(FOLDER)]
        xml = tuple(file for file in files if file.endswith(".xml"))
        chunks = dict(zip(xml, xml_as_lua(xml)))
        for file in files:
            self.lua.execute(chunks.get(file) or (KIT / file).read_bytes().decode("utf-8-sig"), name=file)

    def start(self):
        self.g.SendEvent("VARIABLES_LOADED")
        self.g.SendEvent("LOADING_END")
        self.pictures(2)

    def reload(self):
        """Reload UI."""
        self.g.Reload()
        self.load()
        self.g.ReadSaved()
        self.start()

    def eval(self, code):
        return self.lua.eval(code)

    def run(self, code):
        self.lua.execute(code)

    def pictures(self, count=1, elapsed=0.02):
        for _ in range(count):
            self.g.Picture(elapsed)

    def seconds(self, seconds, elapsed=0.02):
        self.pictures(round(seconds / elapsed), elapsed)

    def click(self, name, key="LBUTTON"):
        """Clicks a frame that is on the screen."""
        assert self.g[name] and self.eval(f"{name}:IsVisible(true)"), f"{name} can't be clicked now"
        self.g.Click(self.g[name], key)

    def command(self, line):
        """Types a slash command."""
        name, _, rest = line.partition(" ")
        for key, handler in self.g.SlashCmdList.items():
            number = 1
            while self.g[f"SLASH_{key}{number}"]:
                if self.g[f"SLASH_{key}{number}"] == name:
                    return handler(self.g.DEFAULT_CHAT_EDITBOX, rest)
                number += 1
        raise AssertionError(f"no command {name}")

    def option(self, tab, label):
        """The row of an option in the /cinfo window, which it opens."""
        self.g.CherrysQuests.Options.OpenTab(tab)
        for i in range(1, 21):
            if self.eval(f"CQ_OptRow{i}Label:GetText()") == label:
                return i
        raise AssertionError(f"no option {label}")

    def tick(self, tab, label):
        self.g.CherrysQuests.Options.Click(self.option(tab, label), "check")

    def hover(self, **unit):
        self.g.Hover(lua_value(self.lua, unit) if unit else None)

    def refreshed(self):
        """Waits until the open tooltip has just been put together again, which happens once a second."""
        self.run("""refreshes = 0
          local make = pbInfo.Tooltip.Scripts.OnUpdate
          function pbInfo.Tooltip.Scripts.OnUpdate()
            refreshes = refreshes + 1
            pbInfo.Tooltip.Scripts.OnUpdate = make
            make()
          end""")
        for _ in range(100):
            self.pictures()
            if self.g.refreshes:
                return
        raise AssertionError("the tooltip isn't refreshed")

    @property
    def tooltip(self):
        return self.g.TooltipText()

    @property
    def chat(self):
        return list(self.g.chat.values())
