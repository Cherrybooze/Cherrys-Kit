"""A stand-in for the game's bags, bank, shop, item tooltips and frames, for tests of zBag under Lua 5.1.

The order of the tooltip's lines, their colours, what the bag functions return, which events the game sends and how
frames show follow the game client's own code (CGameTooltip, CBagFrame, CStoreFrame, CUiFrame). The words are the
game's where the kit knows them; the others ("Protected", the French ones) are examples, because the addon must take
them from TEXT anyway.

Client has the bag code only. Game has the whole addon, its windows included, loaded in the hub's order.
"""
import functools
import xml.etree.ElementTree as ET
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "Interface/AddOns/CherrysKit"
SOURCE = KIT / "zBag"
PATH = "Interface/AddOns/CherrysKit/zBag/"
NS = "{http://www.runewaker.com/}"

# The game's text table, per language. KEYS is the order of the words below it.
KEYS = (
    "SYS_ITEM_PROTECT", "TOOLTIP_LOCKED_ITEM", "TOOLTIP_SOULBOUND_ALREADY", "TOOLTIP_SOULBOUND_EQ", "SYS_SUITSKILL_LOCKED",
    "SYS_ACCOUNT_ITEM", "SYS_PKPROTECT", "SYS_NOTDROP", "GAMETOOLTIP_DISABLEREFINE", "GAMETOOLTIP_DISABLEPOWERQUALITY",
    "GAMETOOLTIP_DISABLEMAGICBOX", "GAMETOOLTIP_DISABLEDIGHODE", "SYS_UNIQUE", "SYS_ITEM_USE_COUNT", "SYS_STACK",
    "SYS_ITEM_LIVETIME", "SYS_TOOLTIP_RUNE_LEVEL", "SYS_ITEM_DURABLE", "SYS_POWER_MODIFY", "TOOLTIP_LIMIT_TEXT",
    "SYS_LEVEL", "SYS_SPECIALSUIT", "SYS_ITEM_COST", "SYS_CANT_SELL", "SYS_GOLD", "SYS_WEAPON_DMG", "SYS_WEAPON_ATKSPEED",
    "SYS_WEAPON_MDMG", "SYS_ARMOR_DEF", "SYS_ARMOR_MDEF", "SYS_ITEM_RUNE", "COMMA",
)
WORDS = {
    "en": ("Protected", "Locked item", "Bound", "Binds when equipped", "Skill locked", "Item Shop Item",
           "PK protection", "Not dropped on PK death", "Can't be refined", "Tier can't be raised",
           "Can't go into the Arcane Transmutor", "Can't be drilled", "Unique", "Uses left:", "Stacked Number: ",
           "Time till expiration:", "Tier %d", "Durability", "Power Modifier", "Requires", "Level", "Costume", "Worth: ",
           "Can't be sold", "Gold", "Physical Damage", "Attack Speed", "Magical Damage", "Physical Defense",
           "Magical Defense", "Rune", ","),
    "de": ("Geschützt", "Gesperrter Gegenstand", "Gebunden", "Wird beim Ausrüsten gebunden", "Fertigkeit gesperrt",
           "Item-Shop-Gegenstand", "PvP-Schutz", "Geht bei PvP-Tod nicht verloren", "Kann nicht verbessert werden",
           "Grad kann nicht erhöht werden", "Nicht für den Arkanen Transmutor", "Kann nicht gebohrt werden",
           "Einzigartig", "Benutzungen:", "Anzahl im Stapel: ", "Verbleibende Laufzeit:", "Grad %d", "Haltbarkeit",
           "Kraft-Modifizierer", "Benötigt", "Stufe", "Kostüm", "Ladenpreis: ", "Unverkäuflich", "Gold",
           "Physischer Schaden", "Angriffsgeschwindigkeit", "Magischer Schaden", "Physische Verteidigung",
           "Magische Verteidigung", "Runen", "."),
    # the Spanish words for tier and level are the same one
    "es": ("Protegido", "Objeto bloqueado", "Vínculado", "Se vincula cuando se equipa", "Habilidad bloqueada",
           "Objeto de la Tienda de Artículos", "Protección PK", "No se pierde tras muerte PK", "No se puede refinar",
           "No se puede subir", "No para el transmutador", "No se puede perforar", "Único", "Usos:", "Cantidad: ",
           "Tiempo restante: ", "Nivel %d", "Durabilidad", "Modificador de poder", "Requiere", "Nivel", "Disfraz",
           "Valor: ", "No se puede vender", "Oro", "Daño físico", "Velocidad de ataque", "Daño mágico",
           "Defensa física", "Defensa mágica", "Runa", "."),
    # there is no French language file: these are read by the game's own words only
    "fr": ("Protégé", "Objet verrouillé", "Lié", "Lié quand équipé", "Compétence verrouillée", "Objet de la boutique",
           "Protection JcJ", "Conservé à la mort JcJ", "Raffinage impossible", "Rang fixe", "Pas pour le transmutateur",
           "Ne peut pas être percé", "Unique", "Utilisations :", "Empilés : ", "Temps restant :", "Rang %d", "Durabilité",
           "Modificateur", "Requiert", "Niveau", "Costume", "Prix : ", "Invendable", "Or", "Dégâts physiques",
           "Vitesse d'attaque", "Dégâts magiques", "Défense physique", "Défense magique", "Rune", " "),
}
LANGUAGES = {"en": "ENEU", "de": "DE", "es": "ES", "fr": "FR"}

CLIENT = r'''
unpackArgs = unpack
chat, sold, used, now, shift, cursor = {}, {}, {}, 100, false, nil
STORE = { visible = true }
SlashCmdList = {}
function yecho(text) chat[#chat + 1] = text end
function GetTime() return now end
function IsShiftKeyDown() return shift end
function UnitName() return "Aria" end
function GetLanguage() return LANGUAGE end
function SaveVariables() end
function SaveVariablesPerCharacter() end
function GetUIScale() return 1 end
function Logout() end
function ReloadUI() end
function CancelLogout() end
function TEXT(key)
  if type(_G[key]) == "string" then return _G[key] end
  local text = hideTexts and "" or WORDS[key] or ""
  return text ~= "" and text or key
end
QUALITY = { [0] = {1, 1, 1}, {0, 1, 0}, {0, 0.45, 0.74}, {0.78, 0.02, 0.97}, {0.96, 0.55, 0.34}, {0.64, 0.49, 0.31},
  {0.43, 0.81, 0.96}, {0.93, 0.08, 0.36}, {0.66, 0.39, 0.66}, {0.97, 0.58, 0.11} }
function GetItemQualityColor(q) return unpack(QUALITY[q]) end

-- Frames. A method that isn't here does nothing.
local frame, listeners, updating = {}, {}, {}
local function nothing() end
frame.__index = function(_, key)
  local method = rawget(frame, key)
  if method then return method end
  -- a field that was never set is nil, as in the game
  if type(key) == "string" and string.find(key, "^%u%l") and not string.find(key, "^On%u") then return nothing end
end
local function run(self, script, ...)
  local fn = rawget(self, script)
  if fn then fn(self, ...) end
end
runScript = run
function frame.GetName(self) return rawget(self, "name") end
function frame.GetParent(self) return rawget(self, "parent") end
function frame.GetID(self) return rawget(self, "id") or 0 end
function frame.SetID(self, id) rawset(self, "id", id) end
-- only the frame's own state; IsVisible(true) asks its parents, too
function frame.IsVisible(self, parents)
  if not rawget(self, "visible") then return false end
  local parent = parents and rawget(self, "parent")
  return not parent or parent:IsVisible(true)
end
-- OnShow runs for the frame and everything shown in it, children first; OnHide for the frame alone
local function appear(self)
  local children = rawget(self, "children")
  for i = children and #children or 0, 1, -1 do
    if rawget(children[i], "visible") then appear(children[i]) end
  end
  run(self, "OnShow")
end
function frame.Show(self)
  if rawget(self, "visible") then return end
  rawset(self, "visible", true)
  if self:IsVisible(true) then appear(self) end
end
function frame.Hide(self)
  if rawget(self, "visible") then rawset(self, "visible", false); run(self, "OnHide") end
end
function frame.SetChecked(self, on) rawset(self, "checked", on == true) end
function frame.IsChecked(self) return rawget(self, "checked") == true end
function frame.GetSize(self) return rawget(self, "w") or 450, rawget(self, "h") or 300 end
frame.GetRealSize = frame.GetSize
function frame.GetWidth(self) return (self:GetSize()) end
function frame.GetHeight(self) return (select(2, self:GetSize())) end
function frame.SetSize(self, w, h) rawset(self, "w", w); rawset(self, "h", h) end
function frame.GetPos(self) return rawget(self, "x") or 10, rawget(self, "y") or 20 end
function frame.SetAnchor(self, point, relativePoint, to, x, y)
  local anchors = rawget(self, "anchors") or {}
  rawset(self, "anchors", anchors)
  anchors[#anchors + 1] = { point, relativePoint, type(to) == "table" and to:GetName() or to, x, y }
end
function frame.ClearAllAnchors(self) rawset(self, "anchors", {}) end
function frame.SetAlpha(self, alpha) rawset(self, "alpha", alpha) end
function frame.GetAlpha(self) return rawget(self, "alpha") or 1 end
function frame.SetMinMaxValues(self, low, high)
  rawset(self, "low", low); rawset(self, "high", high)
  self:SetValue(self:GetValue())
end
-- a slider keeps its value inside its limits and tells its script about a changed one
function frame.SetValue(self, value)
  value = math.max(rawget(self, "low") or 0, math.min(rawget(self, "high") or value, value))
  if value ~= self:GetValue() then rawset(self, "value", value); run(self, "OnValueChanged", value) end
end
function frame.GetValue(self) return rawget(self, "value") or 0 end
function frame.AddMessage(self, text) chat[#chat + 1] = text end
function frame.Enable(self) rawset(self, "enabled", true) end
function frame.Disable(self) rawset(self, "enabled", false) end
-- a box tells its script about a changed text at once
function frame.SetText(self, text)
  text = tostring(text)
  local changed = text ~= self:GetText()
  rawset(self, "text", text)
  if changed then run(self, "OnTextChanged") end
end
function frame.GetText(self) return rawget(self, "text") or "" end
function frame.SetColor(self, r, g, b) rawset(self, "color", { r, g, b }) end
function frame.GetColor(self) return unpack(rawget(self, "color") or { 1, 1, 1 }) end
function frame.RegisterEvent(self, event)
  local list = listeners[event] or {}
  listeners[event] = list
  for _, other in ipairs(list) do if other == self then return end end
  list[#list + 1] = self
end
function frame.UnregisterEvent(self, event)
  for i, other in ipairs(listeners[event] or {}) do
    if other == self then table.remove(listeners[event], i); return end
  end
end
function Frame(name, id, parent, visible)
  local made = setmetatable({ name = name, id = id, visible = visible == true, parent = parent }, frame)
  if parent then
    local children = rawget(parent, "children") or {}
    rawset(parent, "children", children)
    children[#children + 1] = made
  end
  _G[name] = made
  return made
end
for _, kind in ipairs({ "Normal", "Pushed", "Highlight" }) do
  local texture = Frame("StandIn" .. kind .. "Texture")
  frame["Get" .. kind .. "Texture"] = function() return texture end
end
-- an event reaches the frames in the order they asked for it, with its values in arg1, arg2
function SendEvent(event, a, b)
  arg1, arg2 = a, b
  for _, listener in ipairs({ unpack(listeners[event] or {}) }) do run(listener, "OnEvent", event) end
end
function SetScript(made, script, fn)
  if script == "OnUpdate" then updating[#updating + 1] = made end
  rawset(made, script, fn)
end
-- one picture of the game: every frame on screen gets its OnUpdate
function Picture(elapsed)
  now = now + elapsed
  AnswerMoves()
  for _, made in ipairs(updating) do
    if made:IsVisible(true) then run(made, "OnUpdate", elapsed) end
  end
end
function getglobal(name) return _G[name] end

-- item tooltips
local lines, tip = 0, "GameTooltip"
local function put(side, line, text, color)
  local label = _G[tip .. "Text" .. side .. line]
  label:SetText(text)
  label:SetColor(unpack(color or { 1, 1, 1 }))
end
local RED, GOLD, GREEN, BLUE, PURPLE = { 1, 0, 0 }, { 0.99, 0.8, 0.23 }, { 0, 1, 0 }, { 0, 0.75, 0.95 }, { 0.74, 0.18, 1 }
local function line(text, color)
  lines = lines + 1
  put("Left", lines, text, color)
end
local function double(left, right, color)
  if right == nil or right == "" then return line(left, color) end
  line(left, color)
  put("Right", lines, right)
end
local function money(n)
  local text = tostring(n)
  while true do
    local out, count = string.gsub(text, "^(%d+)(%d%d%d)", "%1" .. (WORDS.COMMA) .. "%2")
    if count == 0 then return text .. " " .. WORDS.SYS_GOLD end
    text = out
  end
end
local W = setmetatable({}, { __index = function(_, key) return WORDS[key] or "" end })
local function price(item)
  if item.cantSell then line(W.SYS_CANT_SELL)
  elseif (item.price or 0) > 0 then line(W.SYS_ITEM_COST .. money(item.price)) end
end
local function limits(item)
  local text, any = W.TOOLTIP_LIMIT_TEXT .. " ", false
  if (item.level or 0) > 1 then
    text = text .. (item.tooLow and "|cffff2020" .. W.SYS_LEVEL .. " " .. item.level .. "|r" or W.SYS_LEVEL .. " " .. item.level)
    any = true
  end
  if item.class then
    text = text .. (any and ", " or "") .. (item.wrongClass and "|cffff2020" .. item.class .. "|r" or item.class)
    any = true
  end
  if any then line(text) end
end
function BuildTooltip(item)
  lines = 0
  line(item.name, QUALITY[item.quality or 0])
  if item.newLine then line(item.newLine) end -- a line of a later game version
  if item.protect then line(W.SYS_ITEM_PROTECT) end
  if item.lock then line(W.TOOLTIP_LOCKED_ITEM, GOLD)
  elseif item.bound then line(W.TOOLTIP_SOULBOUND_ALREADY, GOLD)
  elseif item.binds then line(W.TOOLTIP_SOULBOUND_EQ, GOLD) end
  if item.suitSkill then line(W.SYS_SUITSKILL_LOCKED, RED) end
  if item.shop then line(W.SYS_ACCOUNT_ITEM, GOLD) end
  if item.pkProtect then line(W.SYS_PKPROTECT) end
  if item.noDrop then line(W.SYS_NOTDROP) end
  if item.noRefine then line(W.GAMETOOLTIP_DISABLEREFINE) end
  if item.noQuality then line(W.GAMETOOLTIP_DISABLEPOWERQUALITY) end
  if item.noBox then line(W.GAMETOOLTIP_DISABLEMAGICBOX) end
  if item.noDrill then line(W.GAMETOOLTIP_DISABLEDIGHODE) end
  if item.unique then line(W.SYS_UNIQUE, GOLD) end
  if item.uses then line(W.SYS_ITEM_USE_COUNT .. " " .. item.uses) end
  if (item.count or 1) > 1 then line(W.SYS_STACK .. item.count) end
  if item.time then line(W.SYS_ITEM_LIVETIME .. " " .. item.time) end
  if item.tier then
    local text = string.format(W.SYS_TOOLTIP_RUNE_LEVEL, item.tier)
    if item.dura then
      double(text, W.SYS_ITEM_DURABLE .. " " .. (item.duraNow or item.dura) .. "/" .. item.dura)
      if item.power then double(" ", W.SYS_POWER_MODIFY .. " |cff00ff00+" .. item.power .. "%|r") end
    else
      line(text)
    end
  end
  limits(item)
  if item.costume then line(W.SYS_SPECIALSUIT) end
  if item.type or item.position then double(item.type or "", item.position, item.cantWear and RED) end
  for _, extra in ipairs(item.plant or {}) do line(extra) end
  if item.pdef then double(W.SYS_ARMOR_DEF .. " |cff00ff00" .. item.pdef .. "|r", W.SYS_ARMOR_MDEF .. " " .. (item.mdef or 0)) end
  if item.patk then double(W.SYS_WEAPON_DMG .. " " .. item.patk .. " (DPS 12.0)", W.SYS_WEAPON_ATKSPEED .. " " .. (item.speed or 2)) end
  if item.matk then line(W.SYS_WEAPON_MDMG .. " " .. item.matk) end
  price(item)
  for _, stat in ipairs(item.stats or {}) do line(stat, GREEN) end
  if item.runes then line(W.SYS_ITEM_RUNE .. " (" .. item.runes .. ")", PURPLE) end
  if item.note then line(item.note, BLUE) end
end

-- the client's functions raise an error on a value that is no number
local function slotNumber(value)
  if not tonumber(value) then error("bad argument #1 (number expected, got " .. type(value) .. ")", 3) end
  return tonumber(value)
end
-- the bags: BAG[display slot] = item. The game's own number of a slot is another one (here 60 more).
BAG, RENT = {}, { [3] = 100, [4] = 100, [5] = 100, [6] = 100 }
LOCKED = {} -- [display slot] = true while the item is on the cursor or on its way
function GetBagItemInfo(slot)
  slot = slotNumber(slot)
  if slot < 1 or slot > 180 then return -1, "", "", 0, false, 0 end
  local item = BAG[slot]
  if not item then return slot + 60, "", "", 0, false, 0 end
  return slot + 60, "icon", item.name, item.count or 1, (item.locked or LOCKED[slot]) == true, item.quality or 0
end
-- a link holds the item's number, then its flags, then the time it was made or, for gear, its quality (item.made)
local numbers, last = {}, 200000
function ItemLink(item)
  if not item then return end
  if not numbers[item.name] then numbers[item.name], last = last, last + 1 end
  return string.format("|Hitem:%x 0 %x 0 0 0 0 0 0 0 0 beef|h|cffffffff[%s]|r|h", numbers[item.name], item.made or 0,
    item.name)
end
function ParseHyperlink(link)
  local kind, data, name = string.match(link, "|H([^:]*):(.-)|h(.-)|h")
  if kind then return kind, data, string.match(name, "%[(.-)%]") or name end
end
function GetBagItemLink(index) return ItemLink(BAG[slotNumber(index) - 60]) end
function GetBagPageLetTime(page)
  if slotNumber(page) <= 2 then return false end
  return true, RENT[page]
end
BANK = {} -- [slot] = item
local function describe(tooltip, item)
  tip = tooltip:GetName()
  lines = 0
  if item then BuildTooltip(item) end
end
function Tooltip(name, parent)
  local made = Frame(name, nil, parent)
  for i = 1, 40 do Frame(name .. "TextLeft" .. i); Frame(name .. "TextRight" .. i) end
  function made:SetBagItem(index) describe(self, BAG[slotNumber(index) - 60]); self:Show() end
  function made:SetBankItem(index) describe(self, BANK[slotNumber(index)]); self:Show() end
  function made:SetInventoryItem() describe(self); self:Show() end
  function made:SetText(text) describe(self); put("Left", 1, text) end
  function made:SetOwner(owner) self.owner = owner end
  function made:IsOwned(owner) return self.owner == owner end
  return made
end
Tooltip("GameTooltip")
-- with a shop open this sells the item, and it is locked until the server has answered
function UseBagItem(index)
  local item = BAG[slotNumber(index) - 60]
  if not item or item.locked or LOCKED[index - 60] then return end
  item.locked = true
  local list = STORE.visible and sold or used
  list[#list + 1] = item.name
end
Frame("StoreFrame"); function StoreFrame:IsVisible() return STORE.visible end
function ToggleUIFrame(which) if which:IsVisible() then which:Hide() else which:Show() end end
function HideUIPanel(which) which:Hide() end
Frame("DEFAULT_CHAT_FRAME"); Frame("UIParent"); Frame("BagFrame"); Frame("BankFrame")
for i = 1, 10 do Frame("ChatFrame" .. i) end

-- dropdowns: the list is made when the menu is set up
local filling
function UIDropDownMenu_Initialize(menu, fill)
  menu.buttons, filling = {}, menu
  fill()
end
function UIDropDownMenu_AddButton(info) filling.buttons[#filling.buttons + 1] = info end
function UIDropDownMenu_SetSelectedID(menu, id) menu.selected = id end
function UIDropDownMenu_GetSelectedID(menu) return menu.selected end
function UIDropDownMenu_SetText(menu, text) menu.shownText = text end

-- the item on the cursor is a bag item: { index = the game's number of the slot }
function CursorHasItem() return cursor ~= nil end
function CursorItemType() return cursor and "bag" end
function GetCursorItemInfo() return cursor and cursor.index end
function GetGoodsItemInfo(index) local item = BAG[index - 60]; return "icon", item and item.name or "", 1 end
-- A move is asked of the server. Both places are locked until its answer comes (SERVER.delay seconds later), and a
-- stack put on one of the same item goes into it as far as it fits (item.stack).
SERVER, moves = { delay = 0.2 }, {}
function PickupBagItem(index)
  local slot = slotNumber(index) - 60
  local item = BAG[slot]
  if not cursor then
    if item and not item.locked and not LOCKED[slot] then
      LOCKED[slot], cursor = true, { index = index }
    end
    return
  end
  local from = cursor.index - 60
  if from == slot then
    LOCKED[slot], cursor = nil, nil
  elseif not LOCKED[slot] and not (item and item.locked) and (slot <= 60 or RENT[math.ceil(slot / 30)] ~= -1) then
    LOCKED[slot], cursor = true, nil
    moves[#moves + 1] = { from, slot, now + SERVER.delay }
  end
end
function AnswerMoves()
  while moves[1] and now >= moves[1][3] do
    local from, to = unpack(table.remove(moves, 1))
    local item, other = BAG[from], BAG[to]
    if other and item.name == other.name and (item.stack or 1) > 1 then
      local both = (item.count or 1) + (other.count or 1)
      other.count = math.min(both, item.stack)
      if both > item.stack then item.count = both - item.stack else BAG[from] = nil end
    else
      BAG[from], BAG[to] = other, item
    end
    LOCKED[from], LOCKED[to] = nil, nil
    for _, slot in ipairs({ from, to }) do
      SendEvent("BAG_ITEM_UPDATE", slot + 60)
      SendEvent("PLAYER_BAG_CHANGED")
    end
  end
end
function PanelTemplates_GetSelectedTab() return 1 end
BAG_MAX_ITEMS = 30
'''

STOCK = r'''
local function slotNumber(value)
  if not tonumber(value) then error("bad argument #1 (number expected, got " .. type(value) .. ")", 3) end
  return tonumber(value)
end
-- the game's own windows and functions that the whole addon uses
clicks, alt, ctrl, mouse = {}, false, false, { 0, 0 }
function IsAltKeyDown() return alt end
function IsCtrlKeyDown() return ctrl end
function GetCursorPos() return mouse[1], mouse[2] end
function GetScreenWidth() return 1920 end
UIParent.visible = true
for _, name in ipairs({ "MailFrame", "TradeFrame", "GarbageFrame", "AskNumberFrame", "ItemPreviewFrame", "GoodsFrame",
    "ColorPickerFrame", "PartnerFrame", "MagicBoxFrame", "AddonManagerMiniFrame" }) do Frame(name, nil, UIParent) end
Frame("SendMailNameEditBox", nil, MailFrame, true)
Tooltip("GameTooltip1"); Tooltip("GameTooltip2")
-- the backpack (30 buttons a page; 180 in the view of all bags) and the bank
Frame("BagItemFrame", nil, BagFrame, true); Frame("BagItemFrame3", nil, BagFrame)
for i = 1, 180 do Frame("BagItemButton" .. i, i, BagItemFrame, i <= 30) end
for i = 1, 40 do Frame("BankItemButton" .. i, i, BankFrame, true) end
BankFrame.PageIndex = 1
for _, side in ipairs({ "Left", "Right", "Middle" }) do
  for i = 1, 6 do
    Frame("BagFrameTab" .. i .. side); Frame("BagFrameTab" .. i .. side .. "Disabled")
    Frame("BankFrameTab" .. i .. side); Frame("BankFrameTab" .. i .. side .. "Disabled")
  end
end
for i = 1, 50 do Frame("GoodsItemButton" .. i, i, GoodsFrame, true) end
BagFrame:RegisterEvent("BAG_ITEM_UPDATE"); BagFrame:RegisterEvent("BAG_UPDATE_COOLDOWN")
function BagFrame_Update() end
function BankFrame_Update() end
function GoodsFrame_Update() end
function ToggleBackpack() ToggleUIFrame(BagFrame) end
function ShowUIPanel(which) which:Show() end
-- the bank
BANKRENT = { BankBag2 = 100, BankBag3 = 100, BankBag4 = 100, BankBag5 = 100 }
function GetBankItemInfo(slot)
  local item = BANK[slotNumber(slot)]
  if item then return "icon", item.name, item.count or 1, item.locked == true end
end
function GetBankItemLink(slot) return ItemLink(BANK[slotNumber(slot)]) end
takenOut = {}
function DrawBankItem(slot) takenOut[#takenOut + 1] = slotNumber(slot) end
function TimeLet_GetLetTime(name) return BANKRENT[name] end
function RefreshBank() end
function RefreshBag() end
function GetBagCount() return 0, 0, 180 end
function GetGoodsItemLink() end
-- icons, counts, cooldowns
icons, cooldowns, asked = {}, {}, 0
function SetItemButtonTexture(button, texture) button.icon = texture end
function SetItemButtonCount(button, count) button.count = count end
function SetItemButtonLuminance(button, locked) button.dark = locked == true end
COOLDOWN = {} -- [the game's number of the slot] = { duration, remaining }
function GetBagItemCooldown(index)
  asked = asked + 1
  local own = COOLDOWN[index]
  if own then return own[1], own[2] end
  return 0, 0
end
equipmentAsked = 0
function GetEquipItemCooldown() equipmentAsked = equipmentAsked + 1; return 0, 0 end
function CooldownFrame_SetTime(shown, duration, remaining) shown.duration, shown.remaining = duration, remaining end
function GetInventorySlotInfo(name) return #name, "empty" end
function GetInventoryItemTexture() end
function GetInventoryItemInvalid() return false end
function GetInventoryItemQuality() return 0 end
function GetInventoryItemCount() return 0 end
-- what a click does with an item
deleted, split, trade, garbage = {}, {}, {}, {}
function DeleteCursorItem()
  if cursor then
    local slot = cursor.index - 60
    deleted[#deleted + 1] = BAG[slot].name
    BAG[slot], LOCKED[slot], cursor = nil, nil, nil
  end
end
function SplitBagItem(index, number) split[#split + 1] = { index, number } end
function GetTradePlayerItemInfo(slot) return trade[slot] end
function ClickTradeItem(slot) if cursor then trade[slot] = cursor.index; cursor = nil end end
function InsertGarbageItem(index) garbage[#garbage + 1] = slotNumber(index) end
function ClickSendMailItemButton() end
function SendMailFrame_SendMail() end
function ChatEdit_AddItemLink() return false end
function ItemPreviewFrame_SetItemLink() end
function OpenAskNumberFrame(_, most, owner) AskNumberFrame.owner = owner; AskNumberFrame:Show() end
function PickupEquipmentItem() end
function UseEquipmentItem() end
function PickupBankItem(slot) slotNumber(slot) end
function GetBankNumItems() return 300 end
function OpenMagicBoxButton_OnClick() end
function OpenPartnerFrameButton_OnClick() end
function OpenTimeFlagStoreUpFrame() end
function SetHyperlinkCursor() end
function UIPanelBackdropFrame_SetTexture() end
function MoneyFrameTemplate_OnLoad() end
function MoneyFrameTemplate_SetMode() end
function MoneyFrameTemplate_SetType() end
function UIDropDownMenu_SetWidth() end
function OpenColorPickerFrameEx(info) ColorPickerFrame.info = info; ColorPickerFrame:Show() end
function HouseServantTabButton_OnClick() end
BANK_LETTIME_MSG, BANK_LET_OVER_TIME = "%d days %d hours %d minutes", "No rent"
BAGREFRESH_TIPS = "Refresh"
-- saved: the tables the game writes at logout
saved, savedPerCharacter = {}, {}
function SaveVariables(name) saved[name] = true end
function SaveVariablesPerCharacter(name) savedPerCharacter[name] = true end
'''

# what a script is called with
ARGUMENTS = {"OnEvent": "this, event", "OnUpdate": "this, elapsedTime", "OnClick": "this, key",
             "OnDoubleClick": "this, key", "OnMouseDown": "this, key", "OnMouseUp": "this, key",
             "OnKeyDown": "this, key", "OnKeyUp": "this, key", "OnChar": "this, char", "OnMouseWheel": "this, delta",
             "OnValueChanged": "this, arg1"}
# the named parts of the game's templates that the addon reads or writes
STOCK_TEMPLATES = {"UIDropDownMenuTemplate": ("Text", "Button")}


def quoted(text):
    return '"%s"' % "".join(c if c.isalnum() or c in " _" else "\\%03d" % ord(c) if ord(c) < 128 else c for c in text)


@functools.lru_cache(maxsize=None)
def xml_as_lua(files):
    '''Lua code for each of these XML files that makes its named frames, texts and textures as the client does: a
    template's parts first, then the frame's own, children before the frame's OnLoad.'''
    templates, chunks = {}, []

    def parts(element):  # the element's templates, outermost first, then itself
        base = templates.get(element.get("inherits"))
        return (parts(base) if base is not None else []) + [element]

    def make(element, parent, lines, scripts):
        chain = parts(element)
        name = element.get("name").replace("$parent", parent or "")
        parent = element.get("parent") or parent
        got = {key: part.get(key) for part in chain for key in ("hidden", "id", "text") if part.get(key) is not None}
        lines.append("Frame(%s, %s, _G[%s], %s)" % (
            quoted(name), got.get("id", "nil"), quoted(parent or ""), "false" if got.get("hidden") == "true" else "true"))
        if element.tag == NS + "CheckButton":
            lines.append("_G[%s].ticks = true" % quoted(name))
        if got.get("text"):
            lines.append("rawset(_G[%s], 'text', %s)" % (quoted(name), quoted(got["text"])))
        for part in STOCK_TEMPLATES.get(chain[0].get("inherits"), ()):
            lines.append("Frame(%s, nil, _G[%s], true)" % (quoted(name + part), quoted(name)))
        if element.tag == NS + "GameTooltip":
            lines.append("Tooltip(%s, UIParent)" % quoted(name))
        own = {}
        for part in chain:
            children(part, name, lines, scripts)
            for entry in part.findall(NS + "Scripts/*"):
                own[entry.tag.replace(NS, "")] = entry.text or ""
        for script, body in own.items():
            number = scripts.setdefault((ARGUMENTS.get(script, "this"), body), len(scripts) + 1)
            if script != "OnLoad":
                lines.append("SetScript(_G[%s], %s, S[%d])" % (quoted(name), quoted(script), number))
        if "OnLoad" in own:
            lines.append("S[%d](_G[%s])" % (scripts[("this", own["OnLoad"])], quoted(name)))

    def children(element, name, lines, scripts):
        for child in element:
            if child.tag in (NS + "Frames", NS + "Layers", NS + "Layer"):
                children(child, name, lines, scripts)
            elif child.get("name") and child.tag not in (NS + "Scripts", NS + "Anchors"):
                make(child, name, lines, scripts)

    for file in files:
        lines, scripts = [], {}
        for element in ET.parse(KIT / file).getroot():
            if element.get("virtual") == "true":
                templates[element.get("name")] = element
            elif element.get("name"):
                make(element, None, lines, scripts)
        head = ["local S = {}"] + ["S[%d] = function(%s) %s\nend" % (number, arguments, body)
                                   for (arguments, body), number in scripts.items()]
        # a Lua function has room for a limited number of constants
        steps = ["do local function step()\n%s\nend step() end" % "\n".join(lines[i:i + 5000])
                 for i in range(0, len(lines), 5000)]
        chunks.append("\n".join(head + steps))
    return tuple(chunks)


def lua_value(lua, value):
    """A Python dict, list or plain value as a Lua one."""
    if isinstance(value, dict):
        return lua.table_from({key: lua_value(lua, item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return lua.table_from([lua_value(lua, item) for item in value])
    return value


class Client:
    """zBag's bag code (settings, BagSort, quick sell) in a game with these bags."""

    def __init__(self, language="en", texts=True, settings=None):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        g = self.g = self.lua.globals()
        words = dict(zip(KEYS, WORDS[language]))
        self.words = words
        g.WORDS = self.lua.table_from(words)
        g.LANGUAGE, g.hideTexts = LANGUAGES[language], not texts
        g.COMMA = words["COMMA"]
        self.lua.execute(CLIENT)
        load = self.lua.eval("function(read) loadfile = function(path) local text = read(path) "
                             "if not text then return nil, 'no file ' .. path end return loadstring(text, path) end "
                             "dofile = function(path) return assert(loadfile(path))() end end")
        load(self._read)
        self.lua.execute('CherrysKit_Paths = {zBag = "%s"}' % PATH)
        self._load()
        if settings is not None or type(self) is Client:
            self._settings(settings or {})

    def _load(self):
        self.lua.execute("Frame('zBag'); Frame('zBagBackground'); Frame('zBagSortFull'); Frame('BagSortConfigFrame') "
                         "Frame('BagSortUpdateFrame'); Frame('zBagQuickSellConfigFrame') "
                         "for i = 1, 180 do Frame('zBagItem' .. i, i).display = i <= 90 end")
        for name in ("Libs/Sol/LibStub.lua", "Libs/Sol/Sol.lua", "zBagKit.lua", "BagSort.lua", "zBag.lua",
                     "zBagQuickSellCfg.lua"):
            self.lua.execute((SOURCE / name).read_text(encoding="utf-8-sig"), name=name)

    def _settings(self, settings):
        self.g.zBag_VAR = self.lua.table_from({
            "quicksellstartslotnumber": 1, "quicksellendslotnumber": 180, "quickSellIgnoreOptions": 0,
            "dontQuickSellDurability": 0, "dontQuickSellLevel": 0, "displayDebugMessages": 0,
            **{"dontQuickSellRarity%d" % quality: 0 for quality in range(6)}, **settings})

    @staticmethod
    def _read(path):
        file = ROOT / path
        return file.read_text(encoding="utf-8-sig") if file.is_file() else None

    def item(self, slot, name=None, **fields):
        self.g.BAG[slot] = lua_value(self.lua, {"name": name or "Item %d" % slot, **fields})

    def data(self, slot):
        return self.g.BagSort.GetBagItemData(slot)

    def never(self, name, kind=2, char=None):
        self._entry(3, name, kind, char)

    def always(self, name, kind=2, char=None):
        self._entry(2, name, kind, char)

    def _entry(self, action, name, kind, char):
        self.lua.eval("function(e) table.insert(zBagQSItemFilter, e) end")(
            self.lua.table_from({"StoreAction": action, "EntryType": kind, "Name": name, "Char": char}))

    def quick_sell(self):
        """Clicks the button; returns the names of the items sold by it."""
        self.lua.execute("sold = {}")
        self.g.zBag_SellLots()
        return list(self.g.sold.values())

    @property
    def chat(self):
        return list(self.g.chat.values())


class Game(Client):
    """The whole addon in the hub's order, all windows included. saved: the saved tables of an earlier session."""

    def __init__(self, language="en", saved=None, start=True):
        self.saved = saved or {}
        super().__init__(language)
        if start:
            self.g.SendEvent("VARIABLES_LOADED")
            self.g.SendEvent("LOADING_END")
            self.g.Picture(1)

    def _load(self):
        self.lua.execute(STOCK)
        files = [line.strip() for line in (KIT / "CherrysKit.toc").read_text(encoding="utf-8-sig").splitlines()
                 if line.startswith("zBag/")]
        chunks = dict(zip([file for file in files if file.endswith(".xml")],
                          xml_as_lua(tuple(file for file in files if file.endswith(".xml")))))
        for file in files:
            self.lua.execute(chunks.get(file) or (KIT / file).read_text(encoding="utf-8-sig"), name=file)
        for name, value in self.saved.items():  # read before VARIABLES_LOADED is sent
            self.g[name] = lua_value(self.lua, value)

    def click(self, name, key="LBUTTON"):
        """Clicks a button; a tick box changes before its script runs, and a disabled one does nothing."""
        button = self.g[name]
        assert button, name
        if button.enabled is False:
            return
        if button.ticks:
            button.SetChecked(button, not button.checked)
        self.g.runScript(button, "OnClick", key)

    def tick(self, name, on):
        if self.g[name].checked != on:
            self.click(name)

    def pictures(self, count=1, elapsed=0.05):
        for _ in range(count):
            self.g.Picture(elapsed)
