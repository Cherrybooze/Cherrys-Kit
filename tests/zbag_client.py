"""A stand-in for the game's bags, bank, shop, item tooltips and frames, for tests of zBag under Lua 5.1.

The order of the tooltip's lines, their colours, what the bag functions return, which events the game sends and how
frames show follow the game client's own code (CGameTooltip, CBagFrame, CStoreFrame, CUiFrame). The words are the
game's where the kit knows them; the others ("Protected", the French ones) are examples, because the addon must take
them from TEXT anyway.

Client has the bag code only. Game has the whole addon, its windows included, loaded in the hub's order.
"""
from lupa.lua51 import LuaRuntime

from rom_client import FRAMES, KIT, ROOT, lua_value, xml_as_lua

SOURCE = KIT / "zBag"
PATH = "Interface/AddOns/CherrysKit/zBag/"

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

CLIENT = FRAMES + r'''
unpackArgs = unpack
chat, sold, used, shift, cursor = {}, {}, {}, false, nil
STORE = { visible = true }
SlashCmdList = {}
function yecho(text) chat[#chat + 1] = text end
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
beforePicture[#beforePicture + 1] = AnswerMoves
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
local bodySlots, bodySlotCount = {}, 0
function GetInventorySlotInfo(name)
  if not bodySlots[name] then bodySlots[name] = bodySlotCount; bodySlotCount = bodySlotCount + 1 end
  return bodySlots[name], "empty"
end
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
                             "if not text then return nil, 'cannot open ' .. path end return loadstring(text, path) end "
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
