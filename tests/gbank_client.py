"""A stand-in for what Global Bank works with in the game: characters with a bag, a bank, worn items and gold, item
tooltips, the mailbox and its server, the save files, and every way out of the world (logout, Reload UI, kick).

What the functions return, which events come and in which order follow the code of the game's client (CBagFrame,
CBankFrame, CMailFrame, NetCli_MailChild, CGameTooltip, CUiTooltip, CInterface). The items and names are made up. The
addon's files load in the hub's order, its frames have their real places, and it is used with the mouse. The helper's
part is done here too: its database is put together from the save files.
"""
import re
import time

import rom_client
from rom_client import FRAMES, KIT, LAYOUT

CLIENT = FRAMES + LAYOUT + r'''
chat = {}
SlashCmdList = {}
function UIPanelScrollBar_OnValueChanged() end
function FrameMethods.SetTexture(self, path) rawset(self, "texture", path) end
function FrameMethods.SetMaxValue(self, high) self:SetMinMaxValues(0, high) end
function FrameMethods.GetLeft(self) return (self:GetPos()) end
function FrameMethods.GetTop(self) return select(2, self:GetPos()) end
function Chat_CopyToClipboard(text) clipboard = text end
function GetLanguage() return "ENEU" end
-- The hub
switchedOff, steam, clockUnknown = false, false, false
CherrysKit = { Register = function(entry) inKitWindow = entry end, IsEnabled = function() return not switchedOff end, IsSteam = function() return steam end }
CherrysClock = { UTC = function() if not clockUnknown then return 1700000000 + now end end }

---------------------------------------------------------------------------
-- What takes time: the server's answers, and whatever a test wants to happen later
---------------------------------------------------------------------------
local later = {}
function After(seconds, what) later[#later + 1] = { now + seconds, what } end
beforePicture[#beforePicture + 1] = function()
  local due, left = {}, {}
  for _, entry in ipairs(later) do
    if entry[1] <= now then due[#due + 1] = entry else left[#left + 1] = entry end
  end
  later = left
  for _, entry in ipairs(due) do entry[2]() end
end

---------------------------------------------------------------------------
-- Items. ITEMS says what there is; one of them somewhere is { item = its key, count, bound, plus, tier, dura, stats,
-- runes }. Its link has 12 numbers: the item, its mode, then for gear its worth, three numbers of two stats each, four
-- runes and its durability, for other things the time it was made, and last a checksum.
---------------------------------------------------------------------------
ITEMS = {
  potion = { id = 200001, name = "Healing Potion", stack = 99 },
  ore = { id = 200002, name = "Zinc Ore", stack = 999 },
  herb = { id = 200003, name = "Moxa Leaf", stack = 999 },
  rosin = { id = 200004, name = "Bl\195\188tenharz", stack = 99 },
  elixir = { id = 200005, name = "Elixir (50%)", stack = 99 },
  stone = { id = 202843, name = "Mana Stone Tier 4", stack = 1 },
  sword = { id = 210001, name = "Long Sword", wear = "MainHandSlot", dura = 100, note = "Forged in Logar.\nSharp." },
  helmet = { id = 220001, name = "Iron Helmet", wear = "HeadSlot", dura = 90, set = { "Iron Set (1/2)", "Iron Helmet", "Iron Boots" } },
  boots = { id = 220002, name = "Iron Boots", wear = "FeetSlot", dura = 80, set = { "Iron Set (1/2)", "Iron Helmet", "Iron Boots" } },
  ring = { id = 230001, name = "Ring of Dawn", wear = "Ring0Slot", dura = 50 },
}
local byId = {}
for key, kind in pairs(ITEMS) do byId[kind.id] = key; kind.icon = "interface\\icons\\" .. key .. ".dds" end
STATS = { "Stamina +10", "Strength +12", "Dexterity +7", "Wisdom +5" }
RUNES = { [520001] = "Fury I", [520002] = "Vigor II" }
function TEXT(key)
  local id = tonumber(string.match(key, "^Sys(%d+)_name$"))
  if id and RUNES[id] then return RUNES[id] end
  if id and byId[id] then return ITEMS[byId[id]].name end
  local stat = id and (STATS[id - 458752] or STATS[id - 500000])
  return stat or string.find(key, "^SYS_MONEY_TYPE_") and "Coin " .. string.match(key, "%d+$") or key
end
local function numbers(it)
  local kind, out = ITEMS[it.item], { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 }
  out[1], out[2] = kind.id, it.bound and 2 or 1
  if kind.dura then
    out[3] = kind.dura + ((it.tier or 0) + 10) * 256 + (it.plus or 0) * 65536 + (it.free or 0) * 65536 * 32
    out[11] = math.floor((it.dura or kind.dura) * 100)
  else
    out[3] = it.made or 0
  end
  for i, stat in ipairs(it.stats or {}) do
    local at = 4 + math.floor((i - 1) / 2)
    out[at] = out[at] + stat * (i % 2 == 1 and 1 or 65536)
  end
  for i, rune in ipairs(it.runes or {}) do out[6 + i] = rune end
  out[12] = 48879
  for i, number in ipairs(out) do out[i] = string.format("%x", number) end
  return table.concat(out, " ")
end
function Link(it)
  if it then return "|Hitem:" .. numbers(it) .. "|h|cff00ff00[" .. ITEMS[it.item].name .. "]|r|h" end
end
function ParseHyperlink(link)
  local kind, data, name = string.match(link, "|H([^:]*):(.-)|h(.-)|h")
  if kind then return kind, data, string.match(name, "%[(.-)%]") or name end
end

---------------------------------------------------------------------------
-- Characters, by "Name@Server". The game keeps one save file for a name, whatever its server.
---------------------------------------------------------------------------
function Person(name, server, fields)
  local made = { name = name, server = server, classes = { { "Warrior", "WARRIOR", 50 } }, gold = 1000, account = 5, bonus = 0, billdin = 0,
    bag = {}, bagSize = 60, bank = {}, bankSize = 40, worn = {}, points = {}, mails = {}, level = 50 }
  for key, value in pairs(fields or {}) do made[key] = value end
  PEOPLE[name .. "@" .. server] = made
end
PEOPLE = {}
Person("Cherry", "Aruna", { gold = 1234567, bag = { [1] = { item = "potion", count = 20 }, [2] = { item = "sword", plus = 3, tier = 2, free = 1,
    stats = { 1, 2, 3 }, runes = { 520001 } }, [5] = { item = "helmet", bound = true } },
  bank = { [1] = { item = "ore", count = 300 }, [33] = { item = "stone", stats = { 1, 4 } }, [201] = { item = "herb", count = 5, bound = true } },
  worn = { HeadSlot = { item = "helmet", plus = 6, tier = 3, bound = true }, MainHandSlot = { item = "sword", plus = 12, bound = true } } })
Person("Berry", "Aruna", { gold = 700, level = 20, classes = { { "Scout", "RANGER", 20 }, { "Mage", "MAGE", 15 } }, bag = { [3] = { item = "herb", count = 7 } } })
Person("Cherry", "Muinin", { gold = 42, level = 10, bag = { [1] = { item = "rosin", count = 3 } }, bank = { [2] = { item = "herb", count = 9 } } })
Person("K\195\164the", "Aruna", { gold = 5000, bag = { [1] = { item = "rosin", count = 12 } } })
function PersonAt(name, server) return PEOPLE[name .. "@" .. server] end
-- A server transfer, as the game's maintenance does it: all that it carries goes along, in the places where it was. Mail
-- and rubies don't. It logs in on its new server with the name it gets there.
local function copy(value)
  if type(value) ~= "table" then return value end
  local made = {}
  for key, inner in pairs(value) do made[key] = copy(inner) end
  return made
end
function Transfer(name, from, to, newName)
  local fields = copy(PersonAt(name, from))
  fields.name, fields.server, fields.mails, fields.bonus = nil, nil, {}, 0
  PEOPLE[name .. "@" .. from] = nil
  Person(newName or name, to, fields)
end
local me -- nil while nobody is in the world
function Enter(name, server) me, target, fighting = PEOPLE[name .. "@" .. server], nil, false end
function Me() return me end
function GetServerName() return serverUnknown and "" or serverName end
function UnitName(unit) if unit == "player" and me and not nameUnknown then return me.name end end
function UnitClass(unit) if me and unit == "player" then return me.classes[1][1], me.classes[2] and me.classes[2][1] or "" end end
function UnitClassToken(unit) if me and unit == "player" then return me.classes[1][2] end end
function UnitLevel(unit) if me and unit == "player" then return me.classes[1][3] end end
function GetPlayerNumClasses() if me then return #me.classes, 2 end end
function GetPlayerClassInfo(i) if me and me.classes[i] then return unpack(me.classes[i]) end end
function GetPlayerMoney(kind)
  if kind and me then return me[kind == "copper" and "gold" or kind] or 0 end
end
function GetPlayerPointInfo(group, row) return me and me.points[group * 10 + row] or 0, 0, "" end
function GetMagicBoxEnergy() return 0 end
function GetPlayerCombatState() return fighting or false end
function SetGold(gold) me.gold = gold; SendEvent("PLAYER_MONEY") end
function LevelUp() me.classes[1][3] = me.classes[1][3] + 1; SendEvent("UNIT_LEVEL", "player", me.classes[1][3]) end

---------------------------------------------------------------------------
-- Bag, bank and what is worn. The game's own number of a bag slot is 60 more than the slot's.
---------------------------------------------------------------------------
asked = { bag = 0, bank = 0, tip = 0 } -- how often the addon read a slot or a tooltip
local function changed(slot)
  SendEvent("BAG_ITEM_UPDATE", slot + 60)
  SendEvent("PLAYER_BAG_CHANGED")
end
function GetBagItemInfo(slot)
  asked.bag = asked.bag + 1
  local it = me and me.bag[slot]
  if not it then return slot + 60, "", "", 0, false, 0 end
  return slot + 60, ITEMS[it.item].icon, ITEMS[it.item].name, it.count or 1, false, 0
end
function GetBagItemLink(index) return Link(me and me.bag[index - 60]) end
function GetBagCount()
  if not me then return 0, 60, 180 end
  local used = 0
  for _ in pairs(me.bag) do used = used + 1 end
  return used, me.bagSize, 180
end
function GetBankItemInfo(slot)
  asked.bank = asked.bank + 1
  local it = me and me.bank[slot]
  if it then return ITEMS[it.item].icon, ITEMS[it.item].name, it.count or 1, false end
end
function GetBankItemLink(slot) return Link(me and me.bank[slot]) end
function GetBankNumItems() return me and me.bankSize or 0 end
function SetBag(slot, it) me.bag[slot] = it; changed(slot) end
function Loot(item, count)
  for slot = 1, me.bagSize do
    local it = me.bag[slot]
    if it and it.item == item and (it.count or 1) + count <= ITEMS[item].stack then
      it.count = (it.count or 1) + count
      return changed(slot)
    end
  end
  for slot = 1, me.bagSize do
    if not me.bag[slot] then
      me.bag[slot] = { item = item, count = count }
      return changed(slot)
    end
  end
end
local WORN = { "HeadSlot", "HandsSlot", "FeetSlot", "ChestSlot", "LegsSlot", "BackSlot", "WaistSlot", "ShoulderSlot", "NecklaceSlot",
  "AmmoSlot", "RangedSlot", "Ring0Slot", "Ring1Slot", "Earring0Slot", "Earring1Slot", "MainHandSlot", "SecondaryHandSlot",
  "Talisman0Slot", "Talisman1Slot", "Talisman2Slot", "AdornmentSlot" }
local wornId = {}
for i, name in ipairs(WORN) do wornId[name] = i - 1 end
function GetInventorySlotInfo(name) if wornId[name] then return wornId[name], "empty" end end
local function worn(unit, id) if me and unit == "player" then return me.worn[WORN[id + 1]] end end
function GetInventoryItemTexture(unit, id) local it = worn(unit, id); if it then return ITEMS[it.item].icon end end
function GetInventoryItemCount(unit, id) if worn(unit, id) then return 1 end end
function GetInventoryItemQuality(unit, id) return worn(unit, id) and 2 or 0 end
function GetInventoryItemDurable(unit, id)
  local it = worn(unit, id)
  if not it then return 0, 0, nil, 0, 0 end
  local most = ITEMS[it.item].dura
  return math.floor(it.dura or most), most, ITEMS[it.item].name, (it.dura or most) * 100, most * 100
end
-- The bank's window. The game says nothing about an item that moves inside the bank.
local bankAt = false
function OpenBank() bankAt = true; SendEvent("BANK_OPEN") end
function CloseBank() if bankAt then bankAt = false; After(0.1, function() SendEvent("BANKFRAME_CLOSEED") end) end end
function BankIsOpen() return bankAt end
function MoveInBank(from, to) me.bank[from], me.bank[to] = me.bank[to], me.bank[from] end
function ToBank(slot, to) me.bag[slot], me.bank[to] = me.bank[to], me.bag[slot]; changed(slot) end
function RentBankPage() me.bankSize = me.bankSize + 40; SendEvent("BANK_CAPACITY_CHANGED"); SendEvent("BANK_UPDATE") end

---------------------------------------------------------------------------
-- The mailbox. mails: what the server has, newest first, each { from, subject, gold, account, bonus, cod, items, days,
-- read, returned }. inbox: what the client has of it. send: what is on the mail that is being written.
---------------------------------------------------------------------------
local inbox, announced, atMailbox, mailLock, complete, openedAt = {}, 0, false, false, false, 0
local money, isCod, slots = 0, false, {}
mailDelay = 0.3 -- the server's answer to anything
multiItem = true
cursor = nil    -- a bag slot
delivered = {}  -- every mail that went out: { from, to, subject, gold, cod, items }
listed = 0      -- how often the list came
function MailboxIsOpen() return atMailbox end
function OpenMail()
  After(0.1, function()
    if atMailbox or not me then return end
    atMailbox, complete, openedAt = true, false, now
    local mine = me
    After(mailDelay, function()
      if me ~= mine then return end
      announced = #mine.mails
      -- the headers come over several pictures
      for i, mail in ipairs(mine.mails) do
        After(mailDelay + 0.02 * math.floor(i / 20), function()
          if me ~= mine then return end
          inbox[#inbox + 1] = mail
          if #inbox == announced then complete, listed = true, listed + 1; SendEvent("MAIL_INBOX_UPDATE") end
        end)
      end
    end)
    SendEvent("MAIL_SHOW")
  end)
end
seenMail = {} -- "Name@Server" -> what the client had of the mailbox when it closed, if its whole list was there
function SeeMail()
  -- an empty list looks like one that is still on its way
  local there = #inbox >= announced and (announced > 0 or complete or now - openedAt > 3.1)
  if atMailbox and there then
    local seen = {}
    for i = 1, math.min(announced, #inbox) do -- headers of the visit before can be in it, too
      seen[i] = {}
      for key, value in pairs(inbox[i]) do seen[i][key] = value end
    end
    seenMail[me.name .. "@" .. me.server] = seen
  end
end
local function forgetMailbox() atMailbox, complete, inbox, announced, slots, cursor = false, false, {}, 0, {}, nil end
function CloseMail()
  slots, cursor = {}, nil
  if atMailbox then
    SeeMail()
    forgetMailbox()
  end
end
function GetInboxNumItems() return announced end
function GetInboxHeaderInfo(i)
  local mail = inbox[i]
  if not mail then return end
  local kind, amount = "copper", mail.cod or mail.gold or 0
  if (mail.bonus or 0) > 0 then kind, amount = "bonus", mail.bonus elseif (mail.account or 0) > 0 then kind, amount = "account", mail.account end
  return (mail.items or 0) > 0 and "icon" or nil, mail.from, mail.subject, mail.cod ~= nil, kind, amount, mail.days, 0, mail.items or 0,
    mail.read == true, mail.returned == true, not mail.system
end
function GetInboxText(i)
  local mail = inbox[i]
  if mail then
    if not mail.read then mail.read, mail.days = true, math.min(mail.days, 4319 / 1440) end
    return "text"
  end
end
local function forget(mail)
  for i, other in ipairs(me.mails) do if other == mail then table.remove(me.mails, i) end end
end
local function empty(mail) return (mail.gold or 0) == 0 and (mail.account or 0) == 0 and (mail.items or 0) == 0 end
function TakeInboxItem(i)
  local mail = inbox[i]
  if not mail or empty(mail) or (mail.cod or 0) > me.gold then return end
  local mine = me
  After(mailDelay, function()
    if me ~= mine then return end
    if mail.gold or mail.cod then SetGold(me.gold + (mail.gold or 0) - (mail.cod or 0)) end
    for _ = 1, mail.items or 0 do Loot("ore", 1) end
    mail.gold, mail.account, mail.bonus, mail.cod, mail.items = nil, nil, nil, nil, nil
    for _, other in ipairs(inbox) do
      if other == mail then complete = true; SendEvent("MAIL_INBOX_UPDATE") end
    end
  end)
end
function DeleteInboxItem(i)
  if inbox[i] and empty(inbox[i]) then forget(inbox[i]); table.remove(inbox, i); announced = announced - 1 end
end
function ReturnInboxItem(i)
  if inbox[i] then forget(inbox[i]); table.remove(inbox, i); announced = announced - 1 end
end
-- Writing a mail. An item of the bag goes from the cursor into a slot; a bound one is refused.
function GetCursorItemInfo() if cursor then return cursor + 60 end end
function ClickSendMailItemButton(slot)
  slot = slot or 1
  if not cursor then
    cursor, slots[slot] = slots[slot], nil
  elseif not me.bag[cursor].bound and (slot == 1 or multiItem) then
    cursor, slots[slot] = slots[slot], cursor
  end
end
RawClickSendMailItemButton = ClickSendMailItemButton
function GetSendMailMultiItemEnable() return multiItem end
function GetSendMailItem(slot)
  local it = me and me.bag[slots[slot or 1]]
  if it then return ITEMS[it.item].name, ITEMS[it.item].icon, it.count or 1 end
  return nil, "", 0
end
local function whole(value) return tonumber(value) or error("number expected, got " .. type(value), 3) end
function SetSendMailMoney(copper, diamonds) money, isCod = whole(copper), false; whole(diamonds) end
function SetSendMailCOD(copper, diamonds) money, isCod = whole(copper), true; whole(diamonds) end
mailAnswer = "ok" -- or "refused" (MAIL_FAILED), "nothing", "closed" (the server closes the mailbox)
refusedHere = 0   -- mails that the client didn't take
function UnlockMail() mailLock = false end
function SendMail(to, subject, body)
  local trimmed = string.match(to, "^[ \t]*(.-)[ \t\r\n]*$")
  if trimmed == me.name or mailLock then refusedHere = refusedHere + 1; return end
  mailLock = true
  local mail = { from = me.name, server = me.server, to = trimmed, subject = subject, gold = isCod and 0 or money, cod = isCod and money or 0, items = {} }
  for slot = 1, 10 do
    local it = me.bag[slots[slot]]
    if it then mail.items[#mail.items + 1] = { item = it.item, count = it.count or 1, link = Link(it), from = slots[slot] } end
  end
  local mine, answer = me, mailAnswer
  After(mailDelay, function()
    if me ~= mine or answer == "nothing" then return end
    if answer == "closed" then
      mailLock = false
      return SendEvent("MAIL_CLOSED")
    end
    mailLock = false
    if answer == "refused" then return SendEvent("MAIL_FAILED") end
    delivered[#delivered + 1] = mail
    for _, it in ipairs(mail.items) do me.bag[it.from] = nil; changed(it.from) end
    if mail.gold > 0 then SetGold(me.gold - mail.gold) end
    slots, money, isCod = {}, 0, false
    SendEvent("MAIL_SEND_SUCCESS")
  end)
end
function SendGroupMail()
  if mailLock then refusedHere = refusedHere + 1; return end
  mailLock = true
  local mine = me
  After(6, function()
    if me ~= mine or not atMailbox then return end
    slots, money, isCod, mailLock = {}, 0, false, false
    SendEvent("MAIL_SEND_SUCCESS")
  end)
end
-- Away from the bank or the mailbox: the game says so every 0.2 seconds, until its window is closed.
away = false
local since = 0
beforePicture[#beforePicture + 1] = function(elapsed)
  since = since + elapsed
  if since < 0.2 then return end
  since = 0
  if away and bankAt then SendEvent("BANK_CLOSE") end
  if away and atMailbox then SendEvent("MAIL_CLOSED") end
end

---------------------------------------------------------------------------
-- Tooltips. A line without a right-hand side leaves the text of that label as it was, only hidden. Gear on any tooltip,
-- unless it is read as worn, opens the comparison tooltips for what is worn in its place, or hides them.
---------------------------------------------------------------------------
local function label(tip, side, i) return _G[tip:GetName() .. "Text" .. side .. i] end
local function write(tip, left, right, r, g, b)
  if right == "" then right = nil end
  tip.lines = tip.lines + 1
  local a, z = label(tip, "Left", tip.lines), label(tip, "Right", tip.lines)
  a:SetText(left); a:SetColor(r or 1, g or 1, b or 1); a:Show()
  if right then z:SetText(right); z:SetColor(1, 1, 1); z:Show() end
end
-- What the tooltip of an item says: { left, right, r, g, b }, and false for the line that is drawn above a set's pieces
local function describe(kind, numbers)
  local lines = {}
  local function add(...) lines[#lines + 1] = { ... } end
  add(kind.name .. ((numbers.plus or 0) > 0 and " + " .. numbers.plus or ""), nil, 0, 1, 0)
  if numbers.bound then add("Bound", nil, 0.99, 0.8, 0.23) end
  if kind.dura then add("Tier " .. numbers.tier, "Durability " .. math.floor(numbers.dura) .. "/" .. kind.dura, 1, 1, 1) end
  for _, stat in ipairs(numbers.stats) do add("|cff00ff00" .. TEXT("Sys" .. stat .. "_name") .. "|r", nil, 1, 1, 1) end
  for _, rune in ipairs(numbers.runes) do add(TEXT("Sys" .. rune .. "_name"), nil, 0.74, 0.18, 1) end
  if kind.note then add(kind.note, nil, 1, 1, 1) end
  if kind.set then
    lines[#lines + 1] = false
    for _, piece in ipairs(kind.set) do add(piece, nil, 0.5, 0.5, 0.5) end
  end
  return lines
end
local function fill(tip, lines)
  for _, line in ipairs(lines) do
    if line then write(tip, unpack(line, 1, 5)) else tip.lines = tip.lines + 1 end -- the drawn line takes a number, too
  end
end
local function fromLink(link)
  local out, data = { stats = {}, runes = {} }, {}
  for value in string.gmatch(string.match(link, "|Hitem:([%x ]+)|h") or "", "%x+") do data[#data + 1] = tonumber(value, 16) end
  local kind = ITEMS[byId[data[1]]]
  if not kind then return end
  out.bound = data[2] and data[2] % 2 == 0
  if kind.dura and data[3] then
    out.plus, out.tier = math.floor(data[3] / 65536) % 32, math.floor(data[3] / 256) % 32 - 10
    out.dura = data[11] and data[11] / 100 or 0
  elseif kind.dura then
    out.plus, out.tier, out.dura = 0, 0, kind.dura
  end
  for i = 4, 6 do
    for _, stat in ipairs({ (data[i] or 0) % 65536, math.floor((data[i] or 0) / 65536) }) do
      if stat > 0 then out.stats[#out.stats + 1] = stat + (kind.dura and 458752 or 500000) end
    end
  end
  for i = 7, 10 do if (data[i] or 0) > 0 then out.runes[#out.runes + 1] = data[i] end end
  return kind, out
end
function Tooltip(name, parent)
  local tip = Frame(name, nil, parent, false)
  Place(tip, "Frame", 200, 100, "TOOLTIP", 0, false, 12)
  tip.lines = 0
  for i = 1, 60 do Frame(name .. "TextLeft" .. i, nil, tip); Frame(name .. "TextRight" .. i, nil, tip) end
  function tip:ClearLines()
    for i = 1, self.lines do label(self, "Left", i):Hide(); label(self, "Right", i):Hide() end
    self.lines = 0
  end
  function tip:SetOwner(owner) rawset(self, "owner", owner) end
  function tip:SetText(text, r, g, b) self:ClearLines(); write(self, text, nil, r, g, b); self:Show() end
  function tip:AddLine(text, r, g, b) write(self, text, nil, r, g, b) end
  function tip:SetHyperLink(link)
    asked.tip = asked.tip + 1
    self:ClearLines()
    local kind, numbers = fromLink(link)
    if not kind then return self:Hide() end
    fill(self, describe(kind, numbers))
    local it = me and kind.wear and me.worn[kind.wear]
    if it then
      GameTooltip1:ClearLines()
      write(GameTooltip1, "Currently worn")
      fill(GameTooltip1, describe(fromLink(Link(it))))
      GameTooltip1:Show()
      GameTooltip2:Hide()
    end
    self:Show()
  end
  function tip:SetInventoryItem(unit, id)
    asked.tip = asked.tip + 1
    self:ClearLines()
    local it = worn(unit, id)
    if it then fill(self, describe(fromLink(Link(it)))) end
    self:Show()
  end
  return tip
end
-- The same as a record of GlobalBank_Tips has it, without its slot
function TipRecord(it)
  local record = {}
  local function color(text, r, g, b)
    return string.match(text, "^|c%x%x(%x%x%x%x%x%x)") or string.format("%02x%02x%02x", r * 255 + 0.5, g * 255 + 0.5, b * 255 + 0.5)
  end
  for _, line in ipairs(describe(fromLink(Link(it)))) do
    if line then
      local left = string.gsub(string.gsub(string.gsub(line[1], "|c%x%x%x%x%x%x%x%x", ""), "|r", ""), "\n", " ")
      record[#record + 1] = color(line[1], line[3], line[4], line[5]) .. "=" .. left .. (line[2] and "=ffffff=" .. line[2] or "")
    end
  end
  return table.concat(record, "^")
end
function TipText(tip)
  if not tip:IsVisible() then return "" end
  local lines = {}
  for i = 1, tip.lines do
    if label(tip, "Left", i):IsVisible() then lines[#lines + 1] = label(tip, "Left", i):GetText() end
  end
  return table.concat(lines, "\n")
end

---------------------------------------------------------------------------
-- The save files, one for a name. Written: what an addon named since the program started, with the value it has then; a
-- value of nil is left out. Read after the addons' files, and only what the file has is set.
---------------------------------------------------------------------------
FILES, WRITTEN = {}, {} -- by name: what is in it, and when it was written
local perCharacter = {}
function SaveVariablesPerCharacter(name) perCharacter[name] = true end
local function store(name, value, level)
  local kind = type(value)
  if kind == "string" then return name .. " = " .. string.format("%q", value) end
  if kind == "number" or kind == "boolean" then return name .. " = " .. tostring(value) end
  if kind ~= "table" then return nil end
  local parts = {}
  for key, inner in pairs(value) do
    parts[#parts + 1] = store("[" .. (type(key) == "number" and tostring(key) or string.format("%q", key)) .. "]", inner, level + 1)
  end
  table.sort(parts)
  return name .. " = {\n" .. table.concat(parts, ",\n") .. "\n}"
end
local function save(name)
  SendEvent("SAVE_VARIABLES")
  local parts = {}
  for variable in pairs(perCharacter) do
    if _G[variable] ~= nil then parts[#parts + 1] = store(variable, _G[variable], 1) end
  end
  table.sort(parts)
  FILES[name], WRITTEN[name] = table.concat(parts, "\n") .. "\n", now
end
function ReadFile() if FILES[me.name] then assert(loadstring(FILES[me.name]))() end end

---------------------------------------------------------------------------
-- Ways out. The character is gone from the game when its file is written, but not at a Reload UI.
---------------------------------------------------------------------------
LOGOUT_SECONDS = 10
local camping = nil
left = false     -- nobody is in the world
reloading = nil  -- seconds until the interface is made anew
function Leave()
  local name = me.name
  forgetMailbox()
  me, camping, bankAt, mailLock, later = nil, nil, false, false, {}
  save(name)
  left = true
end
function Logout() if me then camping = LOGOUT_SECONDS end end
function CancelLogout() camping = nil end
function IsLeaving() return camping ~= nil end
function ReloadUI() -- typed as /ReloadUI it is the same, without the Lua function
  save(me.name)
  reloading = 0.5
end
RawReloadUI = ReloadUI
beforePicture[#beforePicture + 1] = function(elapsed)
  if camping then
    camping = camping - elapsed
    if camping <= 0 then Leave() end
  end
  if reloading then reloading = reloading - elapsed end
end

---------------------------------------------------------------------------
-- The game's own files. Its bank and mail windows close by hand, and by themselves when the player walks away.
---------------------------------------------------------------------------
function StockFiles()
  forgetMailbox()
  bankAt = false
  Frame("WorldFrame", nil, nil, true)
  WorldFrame.w, WorldFrame.h = 1600, 900
  Frame("UIParent", nil, WorldFrame, true)
  UIParent:SetAnchor("TOPLEFT", "TOPLEFT", "WorldFrame", 0, 0)
  UIParent:SetAnchor("BOTTOMRIGHT", "BOTTOMRIGHT", "WorldFrame", 0, 0)
  Frame("DEFAULT_CHAT_FRAME", nil, UIParent, true)
  Frame("BagFrame", nil, UIParent, false)
  Place(BagFrame, "Frame", 300, 400, "MEDIUM", 0, true, 12)
  BagFrame:SetAnchor("BOTTOMRIGHT", "BOTTOMRIGHT", "UIParent", -10, -100)
  Tooltip("GameTooltip", UIParent); Tooltip("GameTooltip1", UIParent); Tooltip("GameTooltip2", UIParent)
  for name, close in pairs({ BankFrame = CloseBank, MailFrame = CloseMail }) do
    local window = Frame(name, nil, UIParent, false)
    Place(window, "Frame", 10, 10, "MEDIUM", 0, true, 12)
    window:SetAnchor("TOPLEFT", "TOPLEFT", "UIParent", 0, 0)
    SetScript(window, "OnHide", function() _G[name == "BankFrame" and "CloseBank" or "CloseMail"]() end)
    for _, event in ipairs({ "BANK_OPEN", "BANK_CLOSE", "MAIL_SHOW", "MAIL_CLOSED" }) do
      if string.sub(event, 1, 4) == string.upper(string.sub(name, 1, 4)) then window:RegisterEvent(event) end
    end
    SetScript(window, "OnEvent", function(this, event)
      if event == "BANK_OPEN" or event == "MAIL_SHOW" then this:Show() else this:Hide() end
    end)
  end
end
StockFiles()
serverName = SERVER
Enter(CHARACTER, SERVER)
'''

DATABASE = "Interface/GlobalBankHelper/GlobalBankDatabase.lua"
BEAT = "Interface/GlobalBankHelper/GlobalBankHelperBeat.lua"


def variable(text, name):
    """A text that a save file holds under this name, None without it."""
    found = re.search(r'(?m)^%s = "((?:[^"\\]|\\.)*)"$' % name, text or "", re.S)
    return re.sub(r"\\(.)", r"\1", found.group(1), flags=re.S) if found else None


def records(text):
    """The records of a text, each as its fields."""
    return [record.split("~") for record in (text or "").split("`") if record]


def snapshots(text):
    """The snapshots in a save file: this character's, then those of its name on other servers."""
    others = variable(text, "GlobalBank_Others")
    return [Snapshot(s) for s in [variable(text, "GlobalBank_Char")] + re.split("`(?=GB1~)", others or "") if s]


class Snapshot:
    """What a snapshot says. An item is its count, its name, whether it is bound, and gear and stones their link."""

    def __init__(self, text):
        self.text = text
        (_, self.name, self.cls, level, gold, bag_size, bank_size, seen, self.when), *rest = records(text)
        self.level, self.gold, self.bag_size, self.bank_size = int(level), int(gold), int(bag_size), int(bank_size)
        self.bank_seen, self.server, self.mail = seen == "1", None, None
        self.since, self.former = None, []
        self.bag, self.bank, self.worn, self.classes = {}, {}, {}, []
        for tag, *f in rest:
            if tag in "BK":
                (self.bag if tag == "B" else self.bank)[int(f[0])] = (
                    int(f[1]), f[3], f[5:6] == ["1"], f[-1] if len(f) > 6 else None)
            elif tag == "E":
                self.worn[f[2]] = f[3]
            elif tag == "C":
                self.classes.append((f[0], int(f[1])))
            elif tag == "S":
                self.server = f[0]
            elif tag == "A":
                self.since = int(f[0]), f[1]
            elif tag == "F":
                self.former.append((f[0], f[1], int(f[2])))
            elif tag == "P":
                self.mail = f

    @property
    def owned(self):
        return {"gold": self.gold, "bag": self.bag, "bank": self.bank, "worn": self.worn, "classes": self.classes}


class Bank(rom_client.Game):
    """Global Bank after a login. saves: save files of earlier sessions, by name. before, after: files of the kit that
    load before and after the addon's."""

    folder, client, layout = "GlobalBank", CLIENT, True

    def __init__(self, character="Cherry", server="Aruna", saves=None, before=(), after=(), start=True, setup=""):
        self.disk = {}  # the files that the helper writes
        self.dates, self.notes = {}, {}  # and what it knows from its last run
        self.waiting = {}  # who waits for a server transfer: "Name (Server)" -> where to, and when it is carried out (UTC)
        self.before, self.after = before, after
        super().__init__(None, False, setup, CHARACTER=character, SERVER=server)
        for name, text in (saves or {}).items():
            self.write(name, text)
        self.g.ReadFile()
        if start:
            self.start()

    def write(self, name, text):
        """A save file of earlier."""
        self.g.FILES[name], self.g.WRITTEN[name] = text, 0

    def _read(self, path):
        return self.disk[path] if path in self.disk else super()._read(path)

    def load(self):
        def run(files):
            for file in files:
                self.lua.execute((KIT / file).read_bytes().decode("utf-8-sig"), name=file)
        run(self.before)
        super().load()
        run(self.after)

    def start(self):
        """After the files and the save variables; LOADING_END comes a moment after the loading screen."""
        self.g.SendEvent("VARIABLES_LOADED")
        self.seconds(0.3)
        self.g.SendEvent("LOADING_END")

    # Ways out of a session

    def again(self):
        """The interface is made anew: frames and files, then the save variables."""
        self.g.reloading = None
        self.g.ClearFrames()
        self.g.StockFiles()
        self.load()
        self.g.ReadFile()
        self.start()

    def reload(self, typed=False):
        """Reload UI: by an addon's or the game's button, or the typed command, which calls no Lua function."""
        (self.g.RawReloadUI if typed else self.g.ReloadUI)()
        self.seconds(0.6)
        self.again()

    def logout(self):
        self.g.Logout()
        self.seconds(self.g.LOGOUT_SECONDS + 0.1)
        assert self.g.left

    def kick(self):
        """The server or the connection ends the session: no Lua function is called."""
        self.g.Leave()

    def enter(self, character, server="Aruna"):
        """The next character, without leaving the program: Lua stays."""
        self.g.left = False
        self.g.serverName = server
        self.g.Enter(character, server)
        self.again()

    # What the files hold afterwards

    def saved(self, name="Cherry", server="Aruna"):
        """The snapshot of this character in its save file, None without one."""
        return next((s for s in snapshots(self.g.FILES[name]) if s.server == server), None)

    def kept(self, what, name="Cherry"):
        """One of the addon's save variables in this name's file, None without it."""
        return variable(self.g.FILES[name], "GlobalBank_" + what)

    def owned(self, name="Cherry", server="Aruna"):
        """What this character really has, as Snapshot.owned gives it."""
        g, person = self.g, self.g.PEOPLE[f"{name}@{server}"]

        def item(it):
            kind = g.ITEMS[it.item]
            kept = kind.dura or it.stats
            return it.count or 1, kind.name, bool(it.bound), re.search(r"\|Hitem:([^|]*)", g.Link(it)).group(1) if kept else None
        return {"gold": person.gold, "bag": {slot: item(it) for slot, it in person.bag.items()},
                "bank": {slot: item(it) for slot, it in person.bank.items()},
                "worn": {slot[:-4]: g.ITEMS[it.item].name for slot, it in person.worn.items()},
                "classes": [(c[1], c[3]) for c in person.classes.values()]}

    def tips(self, name="Cherry", server="Aruna"):
        """The tooltips that belong to it: record -> text."""
        g, person = self.g, self.g.PEOPLE[f"{name}@{server}"]
        out = {}
        for tag, items in (("B", person.bag), ("K", person.bank)):
            out.update((f"{tag}{slot}", g.TipRecord(it)) for slot, it in items.items() if g.ITEMS[it.item].dura or it.stats)
        for slot, it in person.worn.items():
            out[f"E{g.GetInventorySlotInfo(slot)[0]}"] = g.TipRecord(it)
        return out

    # The helper

    def helper(self):
        """What it does after a logout: the database of every character in the save files, and its beat. One that says who it
        was before a server transfer takes the place of what that one saved until then."""
        def date(seconds):
            return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(1700000000 + seconds))
        files, removed, moved, entries, dates = dict(self.g.FILES.items()), {}, {}, [], {}
        for text in files.values():
            for who, stamp in records(variable(text, "GlobalBank_Removed")):
                removed[who] = max(removed.get(who, ""), stamp)
            for who, version, note in records(variable(text, "GlobalBank_Notes")):
                if int(version) > self.notes.get(who, (0, ""))[0]:
                    self.notes[who] = int(version), note
            for snapshot in snapshots(text):
                moved.update((was, date(seconds - 1700000000)) for *was, seconds in snapshot.former for was in [tuple(was)])
        for name, text in sorted(files.items()):
            for i, snapshot in enumerate(snapshots(text)):
                key = name, snapshot.server
                known = self.dates.get(key)
                saved = known[0] if i and known and known[1] == snapshot.text else date(self.g.WRITTEN[name])
                dates[key] = saved, snapshot.text
                if saved > max(removed.get(name, ""), removed.get(f"{name} ({snapshot.server})", ""), moved.get(key, "")):
                    entries.append(f'  {{ saved = "{saved}", s = "{snapshot.text}" }},\n')
        self.dates = dates
        notes = "`".join(f"{who}~{version}~{note}" for who, (version, note) in sorted(self.notes.items()))
        away = "`".join(f"{who}~{to}~{due}" for who, (to, due) in sorted(self.waiting.items()))
        head = f'  made = "{date(self.g.now)}",\n  notes = "{notes}",\n' + (f'  away = "{away}",\n' if away else "")
        self.disk[DATABASE] = f'GlobalBank_Import = {{\n{head}{"".join(entries)}}}\n'
        self.beat()

    def beat(self):
        self.disk[BEAT] = f"GlobalBank_HelperBeat = {1700000000 + int(self.g.now)}\n"

    # What is on the screen, and what a player does with it

    def shown(self, name):
        return self.eval(f"{name}:IsVisible(true)")

    def text(self, name):
        return re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", self.eval(f"{name}:GetText()"))

    @property
    def rows(self):
        """The list as it is drawn: the headings and the names."""
        return [self.text(f"GlobalBankRow{i}Group") or self.text(f"GlobalBankRow{i}Name").strip()
                for i in range(1, 49) if self.shown(f"GlobalBankRow{i}")]

    @property
    def listed(self):
        """The names in the list, each with its server if the heading above it or the place before its note says one."""
        names, heading = [], None
        for i in range(1, 49):
            if self.shown(f"GlobalBankRow{i}"):
                if self.text(f"GlobalBankRow{i}Group"):
                    heading = re.search(r" - (.+) \(\d+\)$", self.text(f"GlobalBankRow{i}Group"))
                else:
                    server = heading or re.match(r"\((.+?)\) ", self.text(f"GlobalBankRow{i}Note"))
                    names.append(self.text(f"GlobalBankRow{i}Name").strip() + (f" ({server.group(1)})" if server else ""))
        return names

    @property
    def cells(self):
        """The grid as it is drawn: cell -> icon and count, without the empty ones."""
        return {i: (self.eval(f"GlobalBankItem{i}Icon.texture"), self.text(f"GlobalBankItem{i}Count")) for i in range(1, 301)
                if self.shown(f"GlobalBankItem{i}Icon")}

    def to(self, name):
        """Moves the mouse onto a frame."""
        self.g.MouseTo(*self.eval(f"Middle({name})"))
        assert self.eval("UnderMouse():GetName()") == name, self.eval("UnderMouse():GetName()")

    def away(self):
        self.g.MouseTo(1590, 10)

    def click(self, name, key="LBUTTON"):
        self.to(name)
        self.g.MouseDown(key)
        self.g.MouseUp(key)

    def slash(self, text=""):
        self.g.SlashCmdList.GLOBALBANK(None, text)

    @property
    def tooltip(self):
        return self.eval("TipText(GameTooltip)")

    @property
    def said(self):
        return [re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", line) for line in self.g.chat.values()]
