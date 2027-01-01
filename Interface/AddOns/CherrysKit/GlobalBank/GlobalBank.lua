-- Global Bank (Cherry's Kit): what every character carries in its bag and bank, and its gold.
-- Cherry's code, GPL v2; see LICENSE.txt in the kit folder.
--
-- Where the data lives (nothing is ever stored in the addon folder):
--   GlobalBank_Char   this character's own snapshot, one compact string, saved by the game in
--                     Documents\Runes of Magic\<Name>\SaveVariables.lua (SaveVariablesPerCharacter).
--                     The shared account file is not used at all, so it can stay read-only.
--   GlobalBank_Others snapshots of characters with this name on other servers. The game has one save
--                     folder per name, whatever the server, so they share this file (see GB.SettleServer).
--   GlobalBank_Notes  notes this character wrote (and the window size), until the helper's database
--                     has them; the helper shares them with every character (see "Notes" below).
--   GlobalBank_Mail   what this character's mailbox held when it was last open, and the mail it sent (see "Mail"
--                     below). The helper reads it for the extension's page; the game never loads anyone else's.
--                     GlobalBank_MailOthers keeps the same name's on other servers, by server.
--   Helper\          "Start Global Bank helper.bat" in this addon's Helper folder. While its window
--                     is open it creates Interface\GlobalBankHelper (outside the kit, so the kit stays
--                     safe to share) and, a few seconds after any character logs out, collects every
--                     character's GlobalBank_Char into
--                     Interface\GlobalBankHelper\GlobalBankDatabase.lua, which the addon reads when
--                     the window opens and on Refresh (not during the loading screen).
--
-- Snapshot string: header and records joined by "`", fields by "~":
--   GB1~name~class~level~gold~bagSlots~bankSlots~bankSeen(0/1)~time
--   B~slot~count~id~name~icon   (bag)     K~slot~count~id~name~icon   (bank)   then ~1 if the item is bound
--   gear then adds ~durability~maxDurability~plus~tierAdded~freeRuneSlots~stats~runes~colour~link (stats and runes joined by ;, link as the numbers of the item's link)
--   mana and fusion stones with stats instead add ~bound~ST~stats~link
--   M~key~amount~name   a currency other than gold, left out at zero
--   S~server   the server this character was last saved on
--   T~token    its main class, the same in every client language
--   R~a;b;c    everyone the login screen listed with it: its account, on this server
--   L~steam    it was last saved from Steam
--   A~time~state   since when Global Bank knows it on this server (seconds since 1970, UTC; 0 unknown). state: "o" when it
--              was there before that already, "n" when it is new there and is still to be compared with the characters of
--              other servers (GB.Recognise), "" when that is done
--   F~name~server~time   who it was before a server transfer, and when it was recognised; the newest one first
--   W~count    its equipment was read, and this many slots hold something; each is then
--   E~slot~count~slotName~name~icon~durability~maxDurability~quality   (the game gives no link for what's worn)
--   P~mails~gold~itemMails~days~time   its mailbox as last read: mails, gold waiting (not C.O.D.), mails with
--              items, days until the first mail holding gold or items expires (-1 for none), and when. Only the
--              mail list's headers are read, with any mail addon, so no mail is opened (opening cuts it to 3 days).

GlobalBank = GlobalBank or {}
local GB = GlobalBank

GB.version = "1.6.16"
GB.DATABASE = "Interface/GlobalBankHelper/GlobalBankDatabase.lua"
GB.BEAT = "Interface/GlobalBankHelper/GlobalBankHelperBeat.lua" -- rewritten every 30 s while the helper runs
GB.BEAT_LATE = 75 -- seconds without a new beat before the helper counts as stopped
GB.HELPER_DIR = string.gsub(((CherrysKit_Paths and CherrysKit_Paths.GlobalBank) or "Interface/AddOns/GlobalBank/") .. "Helper", "/", "\\")
GB.BAG_SLOTS = 180
GB.BANK_SLOTS = 300 -- 1-200 bank pages, 201-300 the item shop tab
GB.QUIET = 3        -- seconds without bag changes before this character's bags are read again
GB.MAX_WAIT = 15    -- ...but no longer than this while things keep changing (looting, crafting)
GB.FIGHT_WAIT = 300 -- with the window closed a fight is waited out, up to this long
GB.GOLD_WAIT = 5    -- seconds after gold changed until it is written; a fight is waited out here, too

-- Per character only: the shared account file (often kept read-only) is never touched.
if SaveVariablesPerCharacter then
  SaveVariablesPerCharacter("GlobalBank_Char")
  SaveVariablesPerCharacter("GlobalBank_Others")
  SaveVariablesPerCharacter("GlobalBank_Probe")
  SaveVariablesPerCharacter("GlobalBank_Removed")
  SaveVariablesPerCharacter("GlobalBank_Notes")
  SaveVariablesPerCharacter("GlobalBank_Tips")
  SaveVariablesPerCharacter("GlobalBank_Mail")
  SaveVariablesPerCharacter("GlobalBank_MailOthers")
end

-- The game keeps Lua's values when another character enters, and a save file sets only the variables that it has: a
-- character without a mailbox yet would get the last one's. So what the last one left goes here. This character's own
-- file is read after the addons' files.
GlobalBank_Char, GlobalBank_Others, GlobalBank_Tips, GlobalBank_Mail, GlobalBank_MailOthers = nil, nil, nil, nil, nil
GlobalBank_Removed, GlobalBank_Notes, GlobalBank_Probe = nil, nil, nil

-- Per-session state: GlobalBank survives Reload UI, so it is reset here.
GB.started = false
GB.owner = nil      -- whose the save variables are (GB.CheckOwner)
GB.settled = nil    -- the server that they were sorted out for (GB.SettleServer)
GB.me = nil         -- this character, once it was read
GB.bankOpen = false
GB.bankDue = true   -- the bank is to be read (GB.Snapshot)
GB.flushedAt = nil  -- GetTime() when everything was last written before the game saves
GB.compared = false -- this session looked for the one it was before a server transfer already (GB.Recognise)
GB.recognised = {}  -- "Name (Server)" -> true: an old copy of this character, until the helper has taken it out
GB.lastBeat, GB.lastBeatAt, GB.helperState = nil, nil, nil
GB.drag, GB.noteName = nil, nil
GB.chars = {}       -- name -> character (see GB.Parse and GB.ParseLight)
GB.order = {}       -- names, sorted for the list
GB.events = {}      -- event -> times seen (for /gb probe)
GB.db = { loaded = false, count = 0, others = 0, away = 0 }

local function chat(text)
  if DEFAULT_CHAT_FRAME then
    DEFAULT_CHAT_FRAME:AddMessage("|cffffd100Global Bank|r: " .. text)
  end
end
GB.Print = chat

function GB.IsOn()
  return not (CherrysKit and CherrysKit.IsEnabled and not CherrysKit.IsEnabled("GlobalBank"))
end

-- False, and says why, when it is turned off or was turned on since the last Reload UI.
function GB.IsReady()
  if not GB.started then
    chat(GB.IsOn() and "starts after Reload UI." or "turned off in the Cherry's Kit window (/ck).")
  end
  return GB.started
end

---------------------------------------------------------------------------
-- Snapshot string
---------------------------------------------------------------------------

-- Names and icon paths lose the few characters the format and the save file need for themselves.
local function clean(text)
  text = tostring(text or "")
  text = string.gsub(text, "\\", "/")
  text = string.gsub(text, "[%c\"~`|]", "")
  return text
end
GB.Clean = clean

-- The first max bytes of a text, and no half of a letter at the end: one outside English takes two bytes or more, all
-- but the first of them 128 to 191.
local function cut(text, max)
  while max > 0 and math.floor((string.byte(text, max + 1) or 0) / 64) == 2 do
    max = max - 1
  end
  return string.sub(text, 1, max)
end
GB.Cut = cut

-- In small letters, also the ones that German, French and Spanish have besides those of English, which are all that
-- string.lower knows: a capital one is 195 and 128 to 158, the small one 32 further.
local function lower(text)
  text = string.gsub(text, "\195[\128-\158]", function(letter)
    return "\195" .. string.char(string.byte(letter, 2) + 32)
  end)
  return string.lower(text)
end

-- How many records of a string start with this letter
local function recordCount(text, tag)
  local n, at, mark = string.sub(text, 1, #tag + 1) == tag .. "~" and 1 or 0, 1, "`" .. tag .. "~"
  while true do
    at = string.find(text, mark, at, true)
    if not at then
      return n
    end
    n, at = n + 1, at + 1
  end
end

-- Whose snapshot this is: its name and its server, without taking the rest apart
local function owner(text)
  local name = type(text) == "string" and string.match(text, "^GB1~([^~`]+)") or nil
  return name, name and string.match(text, "`S~([^~`]+)")
end

-- Item id from a RoM item link ("|Hitem:7a120 ..."), as a decimal string; the name when there is no link.
function GB.ItemId(link, name)
  if type(link) == "string" then
    local hex = string.match(link, "|Hitem:(%x+)")
    if hex and tonumber(hex, 16) then
      return tostring(tonumber(hex, 16))
    end
  end
  return "n:" .. clean(name)
end

local function itemRecord(tag, it)
  local record = table.concat({ tag, it.slot, it.count, it.id, clean(it.name), clean(it.icon) }, "~")
  local gear = it.gear
  if gear then
    return table.concat({ record, it.bound and "1" or "", gear.dura, gear.maxDura, gear.plus, gear.tier, gear.freeSlots,
      clean(table.concat(gear.stats, ";")), clean(table.concat(gear.runes, ";")), clean(gear.color), clean(gear.link) }, "~")
  elseif it.stone then
    return table.concat({ record, it.bound and "1" or "", "ST", clean(table.concat(it.stone.stats, ";")), clean(it.stone.link) }, "~")
  elseif it.bound then
    return record .. "~1"
  end
  return record
end

function GB.Serialize(c)
  local parts = { table.concat({ "GB1", clean(c.name), clean(c.cls), tostring(c.lvl or 0), tostring(c.money or 0),
    tostring(c.bagMax or 0), tostring(c.bankMax or 0), c.bank and "1" or "0", clean(c.when) }, "~") }
  local function add(tag, list)
    for _, it in ipairs(list or {}) do
      it.record = it.record or itemRecord(tag, it) -- an item never changes (readSlots), so its record is made once
      parts[#parts + 1] = it.record
    end
  end
  for _, class in ipairs(c.classes or {}) do
    parts[#parts + 1] = table.concat({ "C", clean(class.name), tostring(class.level or 0) }, "~")
  end
  if c.server and c.server ~= "" then
    parts[#parts + 1] = "S~" .. clean(c.server)
  end
  if c.since then
    parts[#parts + 1] = "A~" .. c.since.time .. "~" .. c.since.state
  end
  for _, was in ipairs(c.former or {}) do
    parts[#parts + 1] = table.concat({ "F", clean(was.name), clean(was.server), was.time }, "~")
  end
  if c.clsToken and c.clsToken ~= "" then
    parts[#parts + 1] = "T~" .. clean(c.clsToken)
  end
  if c.roster and #c.roster > 0 then
    local names = {}
    for i, other in ipairs(c.roster) do
      names[i] = clean(other)
    end
    parts[#parts + 1] = "R~" .. table.concat(names, ";")
  end
  if c.steam then
    parts[#parts + 1] = "L~steam"
  end
  if c.mail then
    local m = c.mail
    parts[#parts + 1] = table.concat({ "P", tostring(m.mails), tostring(m.gold), tostring(m.items), tostring(m.days), clean(m.when) }, "~")
  end
  for _, money in ipairs(c.currencies or {}) do
    parts[#parts + 1] = table.concat({ "M", clean(money.key), tostring(money.amount), clean(money.name) }, "~")
  end
  if c.equip then
    parts[#parts + 1] = "W~" .. #c.equip
    for _, it in ipairs(c.equip) do
      parts[#parts + 1] = table.concat({ "E", it.slot, it.count, clean(it.where), clean(it.name), clean(it.icon), tostring(it.dura or 0),
        tostring(it.maxDura or 0), tostring(it.quality or 0) }, "~")
    end
  end
  add("B", c.bag)
  add("K", c.bank)
  return table.concat(parts, "`")
end

local function split(text, sep)
  local list, start = {}, 1
  while true do
    local i = string.find(text, sep, start, true)
    if not i then
      list[#list + 1] = string.sub(text, start)
      return list
    end
    list[#list + 1] = string.sub(text, start, i - 1)
    start = i + 1
  end
end

-- The gear fields of an item record, split into a table; nil for anything else.
function GB.ParseGear(f)
  if not tonumber(f[8]) then
    return nil
  end
  local function names(text)
    local list = {}
    if text and text ~= "" then
      list = split(text, ";")
    end
    return list
  end
  return { dura = tonumber(f[8]) or 0, maxDura = tonumber(f[9]) or 0, plus = tonumber(f[10]) or 0, tier = tonumber(f[11]) or 0,
    freeSlots = tonumber(f[12]) or 0, stats = names(f[13]), runes = names(f[14]), color = f[15] or "", link = f[16] or "" }
end

function GB.ParseStone(f)
  if f[8] ~= "ST" then
    return nil
  end
  return { stats = f[9] and f[9] ~= "" and split(f[9], ";") or {}, link = f[10] or "" }
end

-- What a snapshot's first record says, and whether its bank was ever seen; nil for anything that is not a GB1 string
local function header(text)
  if type(text) ~= "string" or string.sub(text, 1, 4) ~= "GB1~" then
    return nil
  end
  local h = split(string.match(text, "^[^`]*"), "~")
  if not h[2] or h[2] == "" then
    return nil
  end
  return { name = h[2], cls = h[3] or "", lvl = tonumber(h[4]) or 0, money = tonumber(h[5]) or 0,
    bagMax = tonumber(h[6]) or 0, bankMax = tonumber(h[7]) or 0, when = h[9] or "" }, h[8] == "1"
end

-- Returns the character table, or nil for anything that is not a GB1 string.
function GB.Parse(text)
  local c, bankSeen = header(text)
  if not c then
    return nil
  end
  c.bag, c.classes, c.currencies = {}, {}, {}
  if bankSeen then
    c.bank = {}
  end
  local records = split(text, "`")
  for i = 2, #records do
    local f = split(records[i], "~")
    if f[1] == "C" and f[2] and f[2] ~= "" and tonumber(f[3]) then
      c.classes[#c.classes + 1] = { name = f[2], level = tonumber(f[3]) }
    end
    if f[1] == "S" and f[2] and f[2] ~= "" then
      c.server = f[2]
    end
    if f[1] == "A" and tonumber(f[2]) then
      c.since = { time = tonumber(f[2]), state = f[3] or "" }
    end
    if f[1] == "F" and f[2] and f[2] ~= "" and tonumber(f[4]) then
      c.former = c.former or {}
      c.former[#c.former + 1] = { name = f[2], server = f[3], time = tonumber(f[4]) }
    end
    if f[1] == "T" and f[2] and f[2] ~= "" then
      c.clsToken = f[2]
    end
    if f[1] == "R" and f[2] and f[2] ~= "" then
      c.roster = split(f[2], ";")
    end
    if f[1] == "L" and f[2] == "steam" then
      c.steam = true
    end
    if f[1] == "P" and tonumber(f[2]) then
      c.mail = { mails = tonumber(f[2]), gold = tonumber(f[3]) or 0, items = tonumber(f[4]) or 0, days = tonumber(f[5]) or -1, when = f[6] or "" }
    end
    if f[1] == "M" and f[2] and f[2] ~= "" and tonumber(f[3]) then
      c.currencies[#c.currencies + 1] = { key = f[2], amount = tonumber(f[3]), name = f[4] or "" }
    end
    if f[1] == "W" then
      c.equip = c.equip or {}
    end
    if f[1] == "E" and c.equip and tonumber(f[2]) and f[5] then
      c.equip[#c.equip + 1] = { slot = tonumber(f[2]), count = tonumber(f[3]) or 1, where = f[4] or "", name = f[5], icon = f[6] or "",
        dura = tonumber(f[7]) or 0, maxDura = tonumber(f[8]) or 0, quality = tonumber(f[9]) or 0 }
    end
    local list = (f[1] == "B" and c.bag) or (f[1] == "K" and c.bank) or nil
    if list and f[4] then
      list[#list + 1] = { slot = tonumber(f[2]) or 0, count = tonumber(f[3]) or 1, id = f[4], bound = f[7] == "1" or nil, gear = GB.ParseGear(f), stone = GB.ParseStone(f), name = f[5] or "", icon = f[6] or "" }
    end
  end
  return c
end

-- A character of the helper's database keeps its string, and only what the list shows is taken out of it: in tables,
-- 250 full characters take over 50 MB, their strings a fifth of that.
function GB.ParseLight(text)
  local c, bankSeen = header(text)
  if not c then
    return nil
  end
  local roster = string.match(text, "`R~([^~`]+)")
  c.text = text
  c.server = string.match(text, "`S~([^~`]+)")
  c.roster = roster and split(roster, ";")
  c.steam = string.find(text, "`L~steam", 1, true) and true or nil
  c.counts = { bag = recordCount(text, "B"), bank = bankSeen and recordCount(text, "K") or nil }
  return c
end

-- What a character's bag or bank ("bag", "bank") holds, by slot; nil for a bank that was never seen. One of the database
-- is taken apart when it is looked at, and only the last one of them is kept.
function GB.Items(c, tab)
  if not c.text then
    return c[tab]
  end
  if GB.openedText ~= c.text then
    GB.openedText, GB.opened = c.text, GB.Parse(c.text)
  end
  return GB.opened[tab]
end

-- How many of its slots hold something; nil for a bank that was never seen
function GB.Count(c, tab)
  if c.counts then
    return c.counts[tab]
  end
  return c[tab] and #c[tab]
end

local function filled(c)
  return (GB.Count(c, "bag") or 0) + (GB.Count(c, "bank") or 0)
end
GB.Filled = filled

---------------------------------------------------------------------------
-- What waits. Reading and writing cost time and leave memory behind, so a change is only noted here, and GB.OnUpdate
-- does what GB.WHEN_DUE has for it once its seconds are over: one thing at a time, and with the window closed not in
-- a fight.
---------------------------------------------------------------------------
GB.waits = {}  -- what waits -> seconds left
GB.waited = {} -- what waits -> seconds since it was first asked for

-- longest: for changes that come in bursts (loot, crafting, mail). Each starts the wait again, so that a burst costs one
-- go, but not once it has waited this many seconds.
function GB.Schedule(what, seconds, longest)
  local left = GB.waits[what]
  if not left then
    GB.waits[what], GB.waited[what] = seconds, 0
  elseif seconds < left or (longest and GB.waited[what] < longest) then
    GB.waits[what] = seconds
  end
end

---------------------------------------------------------------------------
-- Reading this character (only called at the moments listed in GB.OnEvent, never every frame)
---------------------------------------------------------------------------

local function answer(ok, ...)
  if ok then
    return ...
  end
end

-- What a function of the game says, nothing when this client doesn't have it or it fails
local function call(fn, ...)
  if type(fn) == "function" then
    return answer(pcall(fn, ...))
  end
end

local function gameTime()
  return tonumber((call(GetTime)))
end

-- The login screen leaves the server behind too, for a client that can't say in game.
function GB.ServerNow()
  local server = call(GetServerName)
  if type(server) ~= "string" or server == "" then
    server = _G.LOGCHAR_SERVER
  end
  if type(server) == "string" and server ~= "" then
    return server
  end
end

function GB.PlayerName()
  local name = call(UnitName, "player")
  if type(name) == "string" and name ~= "" then
    return name
  end
end

function GB.ReadMoney()
  local money = call(GetPlayerMoney, "copper")
  if type(money) ~= "number" then
    money = call(GetPlayerMoney)
  end
  return type(money) == "number" and money or 0
end

-- An item link's second number is the item's mode, and its lowest bit says it can be traded. A nil is
-- no link to go by.
function GB.IsBound(link)
  local mode = type(link) == "string" and string.match(link, "|Hitem:%x+ (%x+)")
  mode = mode and tonumber(mode, 16)
  if mode then
    return mode % 2 == 0
  end
end

-- What a weapon's, armour's or jewellery's link holds, after its ID and mode: a number packing maximum durability,
-- tier and rarity, and plus and free rune slots; three numbers holding two stats each (their IDs less 0x70000);
-- four rune IDs; then durability times 100. Names come from the game's own strings, in the player's language.
local function objectName(id)
  local key = "Sys" .. id .. "_name"
  local name = call(TEXT, key)
  return type(name) == "string" and name ~= key and name or nil
end

function GB.ReadGear(id, link)
  id = tonumber(id)
  if type(link) ~= "string" or not id or id < 210000 or id >= 240000 then
    return nil
  end
  local hex = string.match(link, "|Hitem:([%x ]+)|h")
  if not hex then
    return nil
  end
  local data = {}
  for value in string.gmatch(hex, "%x+") do
    data[#data + 1] = tonumber(value, 16)
  end
  if not data[11] then
    return nil
  end
  local packed = data[3]
  local tierByte = math.floor(packed / 256) % 256
  local plusByte = math.floor(packed / 65536) % 256
  local gear = { dura = math.floor(data[11] / 100), maxDura = packed % 256, plus = plusByte % 32, freeSlots = math.floor(plusByte / 32),
    tier = math.max(tierByte % 32 - 10, 0), stats = {}, runes = {}, color = string.match(link, "|h|c%x%x(%x%x%x%x%x%x)%[") or "", link = hex }
  for i = 4, 6 do
    for _, short in ipairs({ data[i] % 65536, math.floor(data[i] / 65536) }) do
      if short > 0 then
        gear.stats[#gear.stats + 1] = objectName(short + 458752) or ("Stat " .. (short + 458752))
      end
    end
  end
  for i = 7, 10 do
    if data[i] > 0 then
      gear.runes[#gear.runes + 1] = objectName(data[i]) or ("Rune " .. data[i])
    end
  end
  return gear
end

-- The number of a mana or fusion stone
local function isStone(id)
  id = tonumber(id)
  return id ~= nil and ((id >= 202840 and id <= 202859) or (id >= 202880 and id <= 202885))
end

-- A mana or fusion stone's link, after its ID, mode and creation time: three numbers of two stats each, as
-- their IDs less 500000. Stones with no stats return nil and stack as usual.
function GB.ReadStone(id, link)
  if type(link) ~= "string" or not isStone(id) then
    return nil
  end
  local hex = string.match(link, "|Hitem:([%x ]+)|h")
  if not hex then
    return nil
  end
  local data = {}
  for value in string.gmatch(hex, "%x+") do
    data[#data + 1] = tonumber(value, 16)
  end
  local stats = {}
  for i = 4, 6 do
    if data[i] then
      for _, short in ipairs({ data[i] % 65536, math.floor(data[i] / 65536) }) do
        if short > 0 then
          stats[#stats + 1] = objectName(short + 500000) or ("Stat " .. (short + 500000))
        end
      end
    end
  end
  if #stats == 0 then
    return nil
  end
  return { stats = stats, link = hex }
end

-- LogNextChar's login screen leaves the character select list in the Lua state the game shares with the login screen.
-- Only one that has this character on it is believed.
function GB.ReadRoster(name)
  local roster = _G.LOGCHAR_ROSTER
  if type(roster) ~= "table" then
    return nil
  end
  local list, mine = {}, false
  for _, other in ipairs(roster) do
    if type(other) == "string" and other ~= "" then
      list[#list + 1] = other
      mine = mine or string.lower(other) == string.lower(name)
    end
  end
  return mine and list or nil
end

---------------------------------------------------------------------------
-- The game's own tooltip for gear and stones, for the extension's page. It's read on a hidden tooltip the
-- first time a link is seen, and goes in a save variable of its own rather than the snapshot, so the game never
-- has to load every character's tooltips. Records are <B or K><slot>~<lines> joined by backticks; lines are
-- joined by ^ and each is colour=text, or colour=text=colour=text with a right-hand side.
---------------------------------------------------------------------------
GB.TIP_LINES = 60
GB.TIPS_MAX = 120000
GB.TIPS_AT_ONCE = 5 -- tooltips read in one picture; the next ones follow with the next pictures
GB.tipCache = {}    -- the numbers of a link -> its tooltip, for what this character has now

local function tipPart(line)
  if not line or not line:IsVisible() then
    return nil
  end
  local text = line:GetText()
  if type(text) ~= "string" or text == "" then
    return nil
  end
  local color = string.match(text, "^|c%x%x(%x%x%x%x%x%x)")
  if not color then
    local r, g, b = line:GetColor()
    color = b and string.format("%02x%02x%02x", math.floor(r * 255 + 0.5), math.floor(g * 255 + 0.5), math.floor(b * 255 + 0.5)) or "ffffff"
  end
  text = string.gsub(string.gsub(text, "|c%x%x%x%x%x%x%x%x", ""), "|r", "")
  -- A line break inside a text would be lost with the other characters that clean takes out
  text = string.gsub(clean(string.gsub(text, "%c+", " ")), "[%^=]", " ")
  return string.lower(color), text
end

-- show(reader) puts the item on the hidden tooltip: a link, or a slot of what the character wears
local function readTipLines(show)
  local reader = _G.GlobalBankTipReader
  if not reader then
    return ""
  end
  show(reader)
  reader:Hide()
  local lines, drawn = {}, false
  for i = 1, GB.TIP_LINES do
    local leftColor, left = tipPart(_G["GlobalBankTipReaderTextLeft" .. i])
    local rightColor, right = tipPart(_G["GlobalBankTipReaderTextRight" .. i])
    if left or right then
      local line = (leftColor or "ffffff") .. "=" .. (left or "")
      if right then
        line = line .. "=" .. rightColor .. "=" .. right
      end
      lines[#lines + 1] = line
      drawn = false
    elseif drawn then
      break
    else
      drawn = true -- the line that the game draws above a set's pieces has a number, too, and no text
    end
  end
  return table.concat(lines, "^")
end

-- The comparison tooltips that the game opens beside a tooltip for gear
local function comparing()
  return (GameTooltip1 and GameTooltip1:IsVisible()) or (GameTooltip2 and GameTooltip2:IsVisible())
end

function GB.ReadTip(hex)
  if GB.tipCache[hex] == nil then
    local ok, text = pcall(readTipLines, function(reader) reader:SetHyperLink("|Hitem:" .. hex .. "|h|h") end)
    GB.tipCache[hex] = ok and text or ""
    -- A link on any tooltip, the hidden one too, opens them for what is worn in its place
    if GameTooltip1 then GameTooltip1:Hide() end
    if GameTooltip2 then GameTooltip2:Hide() end
  end
  return GB.tipCache[hex]
end

function GB.ReadSlotTip(id)
  local ok, text = pcall(readTipLines, function(reader) reader:SetInventoryItem("player", id) end)
  return ok and text or ""
end

-- The link of an item whose tooltip is kept: gear, and stones with stats
local function tipLink(it)
  local kept = it.gear or it.stone
  return kept and kept.link and kept.link ~= "" and kept.link or nil
end

-- GlobalBank_Tips for c. What's worn comes first: a few lines, and the page's character profile needs them.
function GB.TipsFor(c)
  local parts, size = {}, 0
  local function add(tag, slot, text)
    if text and text ~= "" and size + #text <= GB.TIPS_MAX then
      parts[#parts + 1] = tag .. slot .. "~" .. text
      size = size + #text
    end
  end
  local function addAll(tag, list)
    for _, it in ipairs(list or {}) do
      local link = tipLink(it)
      add(tag, it.slot, link and GB.tipCache[link])
    end
  end
  for _, it in ipairs(c.equip or {}) do
    add("E", it.slot, it.tip)
  end
  addAll("B", c.bag)
  addAll("K", c.bank)
  return table.concat(parts, "`")
end

-- Reads up to most of this character's tooltips that are not known yet, and writes them all once none is missing. last:
-- the game is about to save, so what is known is written. Reading one ends the game's comparison of an item with what
-- is worn, so while the player looks at one, it waits.
function GB.SaveTips(most, last)
  local c, used, missing = GB.me, {}, false
  if not last and comparing() then
    most = 0
  end
  for _, list in ipairs({ c.bag, c.bank or {} }) do
    for _, it in ipairs(list) do
      local link = tipLink(it)
      if link then
        if not GB.tipCache[link] and most > 0 then
          most = most - 1
          GB.ReadTip(link)
        end
        used[link] = GB.tipCache[link]
        missing = missing or not used[link]
      end
    end
  end
  if missing and not last then
    GB.Schedule("tips", 1)
    return
  end
  GB.waits.tips = nil
  GB.tipCache = used -- what the character doesn't have any more is forgotten
  GlobalBank_Tips = GB.TipsFor(c)
end

-- The rows of the game's own currency window: its group, its row, and the number of its name.
GB.CURRENCY_ROWS = {
  { 1, 1, 11 }, { 1, 2, 12 }, { 1, 3, 10 }, { 1, 4, 17 }, { 1, 5, 21 },
  { 2, 1, 9 }, { 2, 2, 13 }, { 2, 3, 15 }, { 2, 4, 16 },
  { 3, 1, 4 }, { 3, 2, 8 }, { 3, 3, 14 }, { 3, 4, 18 }, { 3, 5, 19 }, { 3, 6, 22 }, { 3, 7, 23 },
}
GB.SHOP_CURRENCIES = { "account", "bonus", "billdin" }

function GB.ReadCurrencies()
  local list = {}
  for _, row in ipairs(GB.CURRENCY_ROWS) do
    local amount = tonumber((call(GetPlayerPointInfo, row[1], row[2], "SYS_MONEY_TIPS_" .. row[3])))
    if amount and amount > 0 then
      list[#list + 1] = { key = tostring(row[3]), amount = amount, name = call(TEXT, "SYS_MONEY_TYPE_" .. row[3]) or "" }
    end
  end
  local charges = tonumber((call(GetMagicBoxEnergy)))
  if charges and charges > 0 then
    list[#list + 1] = { key = "transmutor", amount = charges, name = "" }
  end
  for _, key in ipairs(GB.SHOP_CURRENCIES) do
    local amount = tonumber((call(GetPlayerMoney, key)))
    if amount and amount > 0 then
      list[#list + 1] = { key = key, amount = amount, name = "" }
    end
  end
  return list
end

-- The items of the slots 1 to last, as ask(slot) gives them: icon, name, count, link. Most of them are the same as at the
-- last read (was): such an item keeps its table, so a read costs little and leaves little behind.
local function readSlots(last, was, ask)
  local list, at = {}, 1
  for slot = 1, last do
    local icon, name, number, link = ask(slot)
    if type(name) == "string" and name ~= "" then
      number = tonumber(number) or 1
      while was[at] and was[at].slot < slot do
        at = at + 1
      end
      local it = was[at]
      if not (it and it.read and it.slot == slot and it.link == link and it.name == name and it.icon == icon and it.count == number) then
        local id = GB.ItemId(link, name)
        it = { slot = slot, count = number, id = id, bound = GB.IsBound(link), gear = GB.ReadGear(id, link),
          stone = GB.ReadStone(id, link), name = name, icon = icon, link = link, read = true }
      end
      list[#list + 1] = it
    end
  end
  return list
end

local function bagSlot(slot)
  local index, icon, name, number = call(GetBagItemInfo, slot)
  if type(name) == "string" and name ~= "" then
    return icon, name, number, index and call(GetBagItemLink, index) or nil
  end
end

local function bankSlot(slot)
  local icon, name, number = call(GetBankItemInfo, slot)
  if type(name) == "string" and name ~= "" then
    return icon, name, number, call(GetBankItemLink, slot)
  end
end

-- was: the items of the last read
function GB.ReadBag(was)
  -- GetBagCount: used, available, total (180 with every page bought)
  local _, open = call(GetBagCount)
  return readSlots(GB.BAG_SLOTS, was or {}, bagSlot), tonumber(open) or 0
end

-- The character window's slots, by the names GetInventorySlotInfo knows them by ("HeadSlot" and so on)
GB.EQUIP_SLOTS = { "Head", "Shoulder", "Chest", "Hands", "Waist", "Feet", "Legs", "Back", "MainHand", "SecondaryHand", "Ranged", "Ammo",
  "Necklace", "Earring0", "Earring1", "Ring0", "Ring1", "Talisman0", "Talisman1", "Talisman2", "Adornment" }

-- What the character wears. The game has no link for a worn item, so its name and everything else come from its
-- tooltip, as the character window shows it. was: the last read, whose tooltip is taken again for an item that looks the
-- same, unless all are asked for (a stat added to a worn item doesn't show otherwise). nil when this client can't say.
function GB.ReadEquipment(was, all)
  if type(GetInventorySlotInfo) ~= "function" or type(GetInventoryItemTexture) ~= "function" then
    return nil
  end
  local before = {}
  for _, it in ipairs(was or {}) do
    before[it.slot] = it.tip and it or nil
  end
  local list = {}
  for _, where in ipairs(GB.EQUIP_SLOTS) do
    local id = tonumber((call(GetInventorySlotInfo, where .. "Slot")))
    local icon = id and call(GetInventoryItemTexture, "player", id)
    if type(icon) == "string" and icon ~= "" then
      local dura, maxDura, plain = call(GetInventoryItemDurable, "player", id)
      dura, maxDura = math.floor(tonumber(dura) or 0), math.floor(tonumber(maxDura) or 0)
      local number = math.max(1, tonumber((call(GetInventoryItemCount, "player", id))) or 1)
      local quality = tonumber((call(GetInventoryItemQuality, "player", id))) or 0
      local it = before[id]
      if all or not (it and it.icon == icon and it.plain == plain and it.dura == dura and it.maxDura == maxDura
          and it.count == number and it.quality == quality) then
        local tip = GB.ReadSlotTip(id)
        -- The tooltip's first line is the name, with its plus as " + 12"
        local first = string.match(tip, "^%x+=([^=%^]*)")
        first = first and string.gsub(first, "%s*%+%s*%d+%s*$", "")
        it = { slot = id, where = where, count = number, name = (first and first ~= "" and first) or (type(plain) == "string" and plain) or where,
          plain = plain, icon = icon, dura = dura, maxDura = maxDura, quality = quality, tip = tip }
      end
      list[#list + 1] = it
    end
  end
  return list
end

-- was: the items of the last read
function GB.ReadBank(was)
  local a, b = call(GetBankNumItems)
  return readSlots(GB.BANK_SLOTS, was or {}, bankSlot), tonumber(b) or tonumber(a) or 0
end

-- A time, or the time now, as text: "" in this client, which has no os table
local function dateText(time)
  if os and os.date then
    local ok, text = pcall(os.date, "%Y-%m-%d %H:%M", time)
    if ok then
      return text
    end
  end
  return ""
end

-- The snapshots of a string that holds several ("`"-joined, each starting GB1~)
local function snapshots(text)
  local list, from = {}, 1
  while type(text) == "string" and from <= #text do
    local at = string.find(text, "`GB1~", from, true)
    list[#list + 1] = string.sub(text, from, at and at - 1 or #text)
    from = at and at + 1 or #text + 1
  end
  return list
end

-- Same name on another server, same save file: GlobalBank_Char may hold the other character. It moves to
-- GlobalBank_Others, and this one's snapshot comes back from there. Its bag, bank and tooltips never carry over.
-- Only once the game says who is playing (GB.CheckOwner).
function GB.SettleServer()
  local server, name = GB.ServerNow(), GB.PlayerName()
  if not server or not name or GB.settled == server then
    return
  end
  GB.settled = server
  local others, order = {}, {}
  for _, snapshot in ipairs(snapshots(GlobalBank_Others)) do
    local _, from = owner(snapshot)
    if from then
      others[from] = snapshot
    end
  end
  local _, last = owner(GlobalBank_Char)
  if last and last ~= server then
    others[last] = GlobalBank_Char
    GlobalBank_Char = others[server]
    GlobalBank_Tips = nil
    GB.chars[name] = GB.Parse(GlobalBank_Char)
    -- Its mail can't be read again, so it waits in GlobalBank_MailOthers until that character logs in again
    if type(GlobalBank_MailOthers) ~= "table" then
      GlobalBank_MailOthers = {}
    end
    GlobalBank_MailOthers[last] = GlobalBank_Mail
    GlobalBank_Mail = GlobalBank_MailOthers[server]
    GlobalBank_MailOthers[server] = nil
    if next(GlobalBank_MailOthers) == nil then
      GlobalBank_MailOthers = nil
    end
    GB.LoadMail()
  end
  others[server] = nil
  for _, snapshot in pairs(others) do
    order[#order + 1] = snapshot
  end
  table.sort(order)
  GlobalBank_Others = #order > 0 and table.concat(order, "`") or nil
end

-- Writes what is known of this character into its save variable. Nothing is asked of the game, so it works while the
-- game saves, too, when the character is gone from it already.
function GB.Save()
  GB.waits.save = nil
  local c = GB.me
  if c then
    c.mail = GB.mailbox or c.mail
    GlobalBank_Char = GB.Serialize(c)
  end
end

-- Reads this character, its bag, bank and gold and the rest, and writes it. last: the game is about to save, so nothing
-- is left for later.
function GB.Snapshot(last)
  local name = GB.PlayerName()
  if not name then
    return
  end
  GB.CheckOwner()
  GB.SettleServer()
  GB.waits.character = nil
  local c = GB.chars[name] or { name = name, bag = {}, new = true }
  c.name, c.live = name, true
  c.cls = call(UnitClass, "player") or c.cls or ""
  c.lvl = call(UnitLevel, "player") or c.lvl or 0
  -- Classes learned, and the most there can be: only the first. Passed whole, the second became tonumber's base, and a
  -- character with as many classes as it can have, or two, saved none.
  local count = tonumber((call(GetPlayerNumClasses)))
  if count and count > 0 then
    local classes = {}
    for i = 1, count do
      local class, _, level = call(GetPlayerClassInfo, i, true)
      if type(class) == "string" and class ~= "" and tonumber(level) and tonumber(level) > 0 then
        classes[#classes + 1] = { name = class, level = tonumber(level) }
      end
    end
    if #classes == count then c.classes = classes end
  end
  c.money = GB.ReadMoney()
  c.currencies = GB.ReadCurrencies()
  c.server = GB.ServerNow() or c.server
  GB.NoteArrival(c)
  c.clsToken = call(UnitClassToken, "player") or c.clsToken
  c.roster = GB.ReadRoster(name) or c.roster
  c.steam = CherrysKit and CherrysKit.IsSteam and CherrysKit.IsSteam() or nil
  c.bag, c.bagMax = GB.ReadBag(c.bag)
  c.equip = GB.ReadEquipment(c.equip, last) or c.equip
  -- The server sends the whole bank at login, and the game's copy of it follows every move, so it can be read with the
  -- bank's window closed. It has no items and no size until it is there: then the bank stays as it was.
  if GB.bankDue or last then
    local bank, max = GB.ReadBank(c.bank)
    if #bank > 0 or max > 0 or GB.bankOpen then
      c.bank, c.bankMax, GB.bankDue = bank, max, GB.bankOpen
    end
  end
  c.when = dateText()
  c.saved = nil
  GB.chars[name], GB.me = c, c
  GB.Save()
  if c.bank and not GB.compared and c.since and c.since.state == "n" then
    GB.compared = true
    pcall(GB.Recognise, c)
  end
  pcall(GB.SaveTips, last and math.huge or GB.TIPS_AT_ONCE, last)
  GB.Changed()
  return c
end

---------------------------------------------------------------------------
-- Removed entries. GlobalBank_Removed (this character's save file) lists "name~stamp" records
-- joined by "`"; stamp is the removed snapshot's date. The helper reads every character's list and
-- leaves those snapshots out of the database. A character that logs in again saves a newer
-- snapshot, so it comes back by itself.
---------------------------------------------------------------------------

GB.removed = {}
GB.MAX_REMOVED = 300

function GB.LoadRemoved()
  GB.removed = {}
  if type(GlobalBank_Removed) ~= "string" then
    return
  end
  for _, rec in ipairs(split(GlobalBank_Removed, "`")) do
    local f = split(rec, "~")
    if f[1] and f[1] ~= "" then
      GB.removed[f[1]] = f[2] or ""
    end
  end
end

local function saveRemoved()
  local names, list = {}, {}
  for name in pairs(GB.removed) do
    names[#names + 1] = name
  end
  -- The newest first: with too many, the oldest go
  table.sort(names, function(a, b)
    local x, y = GB.removed[a], GB.removed[b]
    if x ~= y then
      return x > y
    end
    return a < b
  end)
  for i = 1, math.min(#names, GB.MAX_REMOVED) do
    list[i] = clean(names[i]) .. "~" .. clean(GB.removed[names[i]])
  end
  GlobalBank_Removed = table.concat(list, "`")
end

-- Takes the snapshot of this name on that server out of this character's save file
local function dropOther(from)
  local keep = {}
  for _, snapshot in ipairs(snapshots(GlobalBank_Others)) do
    local _, server = owner(snapshot)
    if server ~= from then
      keep[#keep + 1] = snapshot
    end
  end
  GlobalBank_Others = #keep > 0 and table.concat(keep, "`") or nil
end

-- Notes and removed entries go by name, or by "Name (Server)" for one of two characters who share a name: the list calls
-- the one on the server you're on by its name alone, whichever that is, and the helper knows them by both.
local function fullName(c)
  return c.server and (c.name .. " (" .. c.server .. ")") or c.name
end

local function isShared(c)
  for _, other in pairs(GB.chars) do
    if other ~= c and other.name == c.name then
      return true
    end
  end
  return false
end

-- True when c is a snapshot this character removed (and not a newer one).
function GB.IsRemoved(c)
  local stamp, own = GB.removed[c.name], GB.removed[fullName(c)]
  local saved = c.saved or ""
  return (stamp ~= nil and saved <= stamp) or (own ~= nil and saved <= own)
end

function GB.Remove(name)
  local c = GB.chars[name]
  if not c then
    return false
  end
  if c.live or name == GB.PlayerName() then
    chat("you're playing " .. name .. " right now, so it can't be removed.")
    return false
  end
  GB.removed[isShared(c) and fullName(c) or c.name] = c.saved or ""
  saveRemoved()
  -- The snapshot of this name on another server is in this character's own save file: without it, nobody has to remember
  -- for ever that it was removed. Its mail stays, since the game can't be asked for it again.
  if c.name == GB.PlayerName() then
    dropOther(c.server)
  end
  GB.chars[name] = nil
  if GB.selected == name then
    GB.selected = nil
  end
  GB.Changed()
  chat("removed " .. name .. ". It comes back by itself if " .. name .. " logs in again.")
  return true
end

---------------------------------------------------------------------------
-- Notes. GlobalBank_Notes (this character's save file) lists "name~version~text" records joined by
-- "`": the notes this character wrote. The helper keeps the highest version of each name from every
-- character and writes them to the database as GlobalBank_Import.notes, so a note written on one
-- character shows on all of them. Writing a note takes the highest version seen plus one; once the
-- database has caught up, the record leaves this character's save file again.
-- The window size is kept the same way, under the name "*size" (no character name has a "*").
---------------------------------------------------------------------------

GB.NOTE_MAX = 80
GB.SIZE_KEY = "*size"
GB.myNotes = {}     -- name -> { v = version, t = text }, written on this character
GB.dbNotes = {}     -- name -> { v, t }, from the helper's database

local function parseNotes(text)
  local list = {}
  if type(text) ~= "string" then
    return list
  end
  for _, rec in ipairs(split(text, "`")) do
    local f = split(rec, "~")
    local v = tonumber(f[2])
    if f[1] and f[1] ~= "" and v then
      list[f[1]] = { v = v, t = f[3] or "" }
    end
  end
  return list
end
GB.ParseNotes = parseNotes

local function saveNotes()
  local list = {}
  for name, n in pairs(GB.myNotes) do
    list[#list + 1] = clean(name) .. "~" .. n.v .. "~" .. clean(n.t)
  end
  table.sort(list)
  GlobalBank_Notes = #list > 0 and table.concat(list, "`") or nil
end

function GB.LoadNotes()
  GB.myNotes = parseNotes(GlobalBank_Notes)
end

-- The newest of this character's and the database's record for name.
function GB.NoteRecord(name)
  local mine, db = GB.myNotes[name], GB.dbNotes[name]
  if mine and (not db or mine.v >= db.v) then
    return mine
  end
  return db
end

-- A character's own note under its full name comes before one under the name alone, as in the helper. key: its place in
-- GB.chars, or a setting's name.
function GB.Note(key)
  local c = key and GB.chars[key]
  local n = c and GB.NoteRecord(fullName(c)) or GB.NoteRecord(c and c.name or key)
  return n and n.t or ""
end

function GB.TidyNote(text)
  text = clean(text)
  text = string.gsub(text, "^%s+", "")
  text = string.gsub(text, "%s+$", "")
  return cut(text, GB.NOTE_MAX)
end

function GB.SetNote(key, text, quiet)
  if not key or key == "" then
    return
  end
  text = GB.TidyNote(text)
  if text == GB.Note(key) then
    return
  end
  local c = GB.chars[key]
  local name = key
  if c then
    local own = fullName(c)
    name = (isShared(c) or GB.NoteRecord(own)) and own or c.name
  end
  local n = GB.NoteRecord(name)
  GB.myNotes[name] = { v = (n and n.v or 0) + 1, t = text }
  saveNotes()
  if not quiet then
    GB.Changed()
  end
end

-- Called with the database's notes string; drops this character's records the database has caught up with.
function GB.SetDatabaseNotes(text)
  GB.dbNotes = parseNotes(text)
  local changed = false
  for name, mine in pairs(GB.myNotes) do
    local db = GB.dbNotes[name]
    if db and (db.v > mine.v or (db.v == mine.v and db.t == mine.t)) then
      GB.myNotes[name] = nil
      changed = true
    end
  end
  if changed then
    saveNotes()
  end
end

---------------------------------------------------------------------------
-- The database the helper writes (other characters)
---------------------------------------------------------------------------

-- Its table, or nothing and why not
local function readDatabase()
  GlobalBank_Import = nil
  local ok, err = pcall(dofile, GB.DATABASE)
  local data = GlobalBank_Import
  GlobalBank_Import = nil
  if ok and type(data) == "table" then
    return data
  end
  return nil, (not ok) and tostring(err) or nil
end

-- Who waits for a server transfer, or for the first login after one: "Name (Server)" -> { to = the server, due = when that
-- maintenance starts (UTC) }. The helper has it from the extension, which sees the transfers on the game's site.
local function awaited(data)
  local list = {}
  for name, to, due in string.gmatch(type(data.away) == "string" and data.away or "", "([^~`]+)~([^~`]+)~(%d+)") do
    list[name] = { to = to, due = tonumber(due) }
  end
  return list
end

function GB.LoadDatabase()
  local data, err = readDatabase()
  -- count: every character in the list; others: without the one who is playing; away: those left out of it, because what
  -- they carry isn't at hand until they have logged in on their new server
  GB.db = { loaded = data ~= nil, count = 0, others = 0, away = 0, error = err }
  local me = GB.PlayerName()
  if data then
    GB.db.made = data.made
    GB.SetDatabaseNotes(data.notes)
    local seen, list, count = {}, {}, {}
    local server, away = GB.ServerNow(), awaited(data)
    for _, entry in ipairs(data) do
      local c = GB.ParseLight(type(entry) == "table" and entry.s or entry)
      if c then
        c.saved = type(entry) == "table" and entry.saved or nil
        local own = fullName(c)
        if GB.recognised[own] then
          c = nil
        elseif away[own] and not (c.name == me and c.server == server) then
          GB.db.away = GB.db.away + (GB.IsRemoved(c) and 0 or 1)
          c = nil
        end
      end
      if c then
        list[#list + 1] = c
        count[c.name] = (count[c.name] or 0) + 1
      end
    end
    -- In the list, a character is its name. One that shares its name with another server's is told apart there.
    for _, c in ipairs(list) do
      c.key = c.name
      if c.server and c.server ~= server and (c.name == me or count[c.name] > 1) then
        c.key = c.name .. " (" .. c.server .. ")"
      end
      GB.db.count = GB.db.count + 1
      if c.key ~= me then
        GB.db.others = GB.db.others + 1
      end
      seen[c.key] = true
      local old = GB.chars[c.key]
      if c.key ~= me and not (old and old.live) and not GB.IsRemoved(c) then
        GB.chars[c.key] = c
      end
    end
    -- Characters the helper no longer exports disappear right away, not at the next Reload UI.
    for name, old in pairs(GB.chars) do
      if name ~= me and not (old and old.live) and not seen[name] then
        GB.chars[name] = nil
      end
    end
  end
  return GB.db.loaded
end

-- With the window closed nobody looks at the other characters, and they take a lot of memory. It reads them again when it
-- opens.
function GB.Forget()
  for key, c in pairs(GB.chars) do
    if c.text then
      GB.chars[key] = nil
    end
  end
  GB.opened, GB.openedText, GB.accounts = nil, nil, nil
  GB.order, GB.found, GB.rows, GB.servers, GB.serverInfo = {}, {}, {}, {}, {}
end

---------------------------------------------------------------------------
-- Server transfers. The game moves a character in its weekly maintenance, with all that it carries. Its name is often
-- taken there, so it logs in under another one, and what its old name saved stays in that name's save file for good. So
-- at its first login on a server a character is compared with those of other servers. The one it was goes into its
-- snapshot (F), and by that the helper and the extension's page know that the two are one. When nobody can tell, such as
-- between characters that carry the same, the page has more to go by.
---------------------------------------------------------------------------
GB.TRANSFER_LEVEL = 85  -- the game moves no one below it
GB.FORMER_MAX = 5
-- How much two characters have to have in common, 0 to 1, and by weight (eachFact). Of those that could be it, one that
-- waits to come here (awaited) comes before others, and one with the same name too; the next one has to be well behind.
GB.LIKE = {
  name = 0.3, waiting = 0.2,                           -- what these two count for
  known = { like = 0.6, lead = 0.15, weight = 6 },     -- one that waits to come here
  unknown = { like = 0.9, lead = 0.25, weight = 15 },  -- one that nobody saw being registered for a transfer
}

-- Since when it is known on its server: from now on, when Global Bank has nothing from it there. One whose snapshot
-- doesn't say was there before now.
function GB.NoteArrival(c)
  local now = GB.Clock()
  if c.server and not c.since and (c.new or now > 0) then
    c.since = { time = now, state = c.new and "n" or "o" }
  elseif c.new and c.since and c.since.time == 0 then
    c.since.time = now
  end
end

local function goldOf(text)
  return tonumber(string.match(text, "^GB1~[^~`]*~[^~`]*~[^~`]*~(%d+)")) or 0
end

-- Gold that two characters hardly have by chance. Those that come out of the same boost package have all things alike, and
-- often none or a round sum.
local function isOwnGold(gold)
  return gold >= 1000 and gold % 5 ~= 0 and gold % 100 ~= 99
end

-- What tells a character from others: with(fact, weight) for each stack it holds, wherever that lies, for what it wears,
-- its points, its gold and its classes. Rubies don't move along, and diamonds belong to the account.
local function eachFact(text, bank, with)
  local gold = goldOf(text)
  if gold > 0 then
    with("G~" .. gold, 3)
  end
  for tag, rest in string.gmatch(text, "`(%u)~([^`]*)") do
    if tag == "B" or (tag == "K" and bank) then
      local count, id, more = string.match(rest, "^%d+~(%d+)~([^~]*)~[^~]*~[^~]*~?(.*)$")
      if id then
        -- A stone's stats, or the plus, tier, free rune slots, stats and runes of gear. Its durability changes.
        local own = string.match(more, "^%d*~ST~([^~]*)") or string.match(more, "^%d*~%d+~%d+~(%d+~%d+~%d+~[^~]*~[^~]*)")
        with("I~" .. count .. "~" .. id .. "~" .. (own or ""), 1)
      end
    elseif tag == "E" then
      local worn = string.match(rest, "^%d+~%d+~([^~]*~[^~]*)")
      if worn then
        with("E~" .. worn, 1)
      end
    elseif tag == "M" then
      local key, amount = string.match(rest, "^([^~]*)~(%d+)")
      if key and key ~= "account" and key ~= "bonus" then
        with("M~" .. key .. "~" .. amount, 1)
      end
    elseif tag == "C" then
      with("C~" .. rest, 2)
    end
  end
end

-- fact -> how often it is there, and what all of them weigh
local function factsOf(text, bank)
  local facts, all = {}, 0
  eachFact(text, bank, function(fact, weight)
    facts[fact], all = (facts[fact] or 0) + 1, all + weight
  end)
  return facts, all
end

-- How much of two characters is the same: 0 to 1, and its weight
local function likeness(facts, all, text, bank)
  local left, same, theirs = {}, 0, 0
  eachFact(text, bank, function(fact, weight)
    local n = left[fact] or facts[fact] or 0
    theirs = theirs + weight
    if n > 0 then
      left[fact], same = n - 1, same + weight
    end
  end)
  return same / math.max(all, theirs, 1), same
end

-- class -> level, and the highest of them
local function classLevels(text)
  local list, most = {}, 0
  for class, level in string.gmatch(text, "`C~([^~`]*)~(%d+)") do
    list[class] = tonumber(level)
  end
  if next(list) == nil then
    local class, level = string.match(text, "^GB1~[^~`]*~([^~`]*)~(%d+)")
    list[class or ""] = tonumber(level) or 0
  end
  for _, level in pairs(list) do
    most = math.max(most, level)
  end
  return list, most
end

-- Nobody unlearns a class or loses a level
local function hasGrown(from, to)
  for class, level in pairs(from) do
    if (to[class] or 0) < level then
      return false
    end
  end
  return true
end

local function sameServer(a, b)
  return string.lower(GB.ServerName(a) or "") == string.lower(GB.ServerName(b) or "")
end

-- The one of the helper's database that this character, new on its server, was before: { name, server, text }, or
-- nothing. And whether it was here before after all.
local function findOldSelf(c, text, data)
  local away, now = awaited(data), GB.Clock()
  local classes = classLevels(text)
  local facts, all = factsOf(text, true)
  local bagFacts, bagAll = factsOf(text, false)
  local best, second
  for _, entry in ipairs(data) do
    local other = type(entry) == "table" and entry.s or entry
    local name, server = owner(other)
    if server and sameServer(server, c.server) then
      -- Its own snapshot says the same time, unless it is from before its save file was lost
      if name == c.name and tonumber(string.match(other, "`A~(%d+)~")) ~= c.since.time then
        return nil, true
      end
    elseif server then
      local mark = away[name .. " (" .. server .. ")"]
      local waiting = mark and sameServer(mark.to, c.server) and (now == 0 or now >= mark.due)
      local theirs, most = classLevels(other)
      if (waiting or not mark) and most >= GB.TRANSFER_LEVEL and hasGrown(theirs, classes) then
        -- A bank that was never seen can't be compared
        local bank = string.find(other, "^[^`]*~1~[^~`]*`") ~= nil
        local one = { name = name, server = server, text = other, waiting = waiting }
        one.like, one.weight = likeness(bank and facts or bagFacts, bank and all or bagAll, other, bank)
        one.score = one.like + (name == c.name and GB.LIKE.name or 0) + (waiting and GB.LIKE.waiting or 0)
        if not best or one.score > best.score then
          best, second = one, best
        elseif not second or one.score > second.score then
          second = one
        end
      end
    end
  end
  if best then
    local need = best.waiting and GB.LIKE.known or GB.LIKE.unknown
    local named = best.waiting and best.name == c.name
    if best.like + (named and GB.LIKE.name or 0) >= need.like and (named or best.weight >= need.weight)
        and best.score - (second and second.score or 0) >= need.lead
        and (best.waiting or (isOwnGold(goldOf(text)) and goldOf(best.text) == goldOf(text))) then
      return best
    end
  end
end

-- Once in a session, for a character that is new on its server, after it was written (GB.Snapshot)
function GB.Recognise(c)
  local _, most = classLevels(GlobalBank_Char)
  local data = most >= GB.TRANSFER_LEVEL and readDatabase()
  if data == nil then
    return -- without the helper's database it is asked again next time
  end
  local was, known
  if data then
    was, known = findOldSelf(c, GlobalBank_Char, data)
  end
  c.since.state = known and "o" or ""
  if was then
    c.former = { { name = was.name, server = was.server, time = GB.Clock() } }
    for name, server, time in string.gmatch(was.text, "`F~([^~`]+)~([^~`]*)~(%d+)") do
      if #c.former < GB.FORMER_MAX then
        c.former[#c.former + 1] = { name = name, server = server, time = tonumber(time) }
      end
    end
    GB.recognised[was.name .. " (" .. was.server .. ")"] = true
    -- The same name has the same save file, with its old copy in it
    if was.name == c.name then
      dropOther(was.server)
      if type(GlobalBank_MailOthers) == "table" then
        GlobalBank_MailOthers[was.server] = nil
        if next(GlobalBank_MailOthers) == nil then
          GlobalBank_MailOthers = nil
        end
      end
    end
    if GB.db.loaded then
      GB.LoadDatabase()
    end
    chat("this is " .. was.name .. " from " .. was.server .. ", moved here by a server transfer, so its old copy is out of the lists. Should that be wrong, its next login on "
      .. was.server .. " brings it back.")
  end
  GB.Save()
end

---------------------------------------------------------------------------
-- Search and sort
---------------------------------------------------------------------------

GB.search = ""
GB.sortBy = "gold"
GB.sortDesc = true

-- "#clean" and "#dirty" (the whole search text), as in zBag: mana and fusion stones without stats, or with stats.
-- A stone's stats are saved with it, so this works for every character.
local function itemFound(it, text)
  if text == "#clean" or text == "#dirty" then
    return isStone(it.id) and (it.stone ~= nil and #it.stone.stats > 0) == (text == "#dirty")
  end
  it.lower = it.lower or lower(it.name)
  return string.find(it.lower, text, 1, true) ~= nil
end

-- The same for a character of the database, as a number of items: its string is searched, not taken apart. The names in
-- it are put together at the first search, a line for each.
local function foundIn(c, text)
  local n, at = 0, 1
  if text == "#clean" or text == "#dirty" then
    for id, rest in string.gmatch(c.text, "`[BK]~%d+~%d+~(2028%d%d)~([^`]*)") do
      if isStone(id) and (string.find(rest, "~ST~[^~]") ~= nil) == (text == "#dirty") then
        n = n + 1
      end
    end
    return n
  end
  if not c.names then
    local names = {}
    for name in string.gmatch(c.text, "`[BK]~%d+~%d+~[^~`]*~([^~`]*)") do
      names[#names + 1] = name
    end
    c.names = lower(table.concat(names, "\n")) .. "\n"
  end
  while true do
    at = string.find(c.names, text, at, true)
    if not at then
      return n
    end
    n, at = n + 1, string.find(c.names, "\n", at, true) + 1
  end
end

-- Number of items (stacks) of c whose name contains text (lower case); nil when nothing matches.
function GB.Matches(c, text)
  if text == "" then
    return 0
  end
  local n = 0
  if c.text then
    n = foundIn(c, text)
  else
    for _, list in ipairs({ c.bag, c.bank or {} }) do
      for _, it in ipairs(list) do
        if itemFound(it, text) then
          n = n + 1
        end
      end
    end
  end
  if n > 0 then
    return n
  end
  if string.find(lower(c.name), text, 1, true) then
    return 0
  end
  local note = GB.Note(c.key or c.name)
  if note ~= "" and string.find(lower(note), text, 1, true) then
    return 0
  end
  return nil
end

function GB.ItemMatches(it)
  if GB.search == "" then
    return true
  end
  return itemFound(it, GB.search)
end

function GB.SetSearch(text)
  text = string.gsub(lower(tostring(text or "")), "%c", "")
  text = string.gsub(text, "^%s+", "")
  text = string.gsub(text, "%s+$", "")
  GB.search = text
  GB.Changed()
end

function GB.SetSort(by)
  if GB.sortBy == by then
    GB.sortDesc = not GB.sortDesc
  else
    GB.sortBy = by
    GB.sortDesc = by ~= "name" and by ~= "note"
  end
  GB.Changed()
end

-- Servers and accounts, as the extension's page shows them: a server is the S~ name without any " (PvE)" after
-- it, and characters one login screen listed together (R~) are one account on one server, named after its first
-- name A to Z. Anyone not known to share an account is under "No account". No Gameforge account data is used.
-- Steam logs in to one account, so its characters are one account on each server, called that.
GB.NO_SERVER = "Server unknown"
GB.NO_ACCOUNT = "No account"
GB.STEAM_ACCOUNT = "Steam account"
GB.groupBy = "account" -- or "none"
GB.server = nil        -- the server tab: nil until first drawn, "" for all servers
GB.collapsed = {}      -- account id -> true while folded away

function GB.ServerName(server)
  server = string.gsub(tostring(server or ""), "%s*%(.*%)%s*$", "")
  server = string.gsub(string.gsub(server, "^%s+", ""), "%s+$", "")
  return server ~= "" and server or nil
end

function GB.ServerOf(c)
  return GB.ServerName(c.server) or GB.NO_SERVER
end

-- key -> { id = account id, label = account name }. Built only when the list is rebuilt, never while scrolling.
function GB.Accounts()
  local parent, shown, keyOf = {}, {}, {}
  local function find(id)
    while parent[id] ~= id do
      id = parent[id]
    end
    return id
  end
  local function add(server, name)
    local id = server .. "\n" .. string.lower(name)
    if not parent[id] then
      parent[id], shown[id] = id, name
    end
    return id
  end
  for key, c in pairs(GB.chars) do
    keyOf[key] = add(GB.ServerOf(c), c.name)
  end
  for key, c in pairs(GB.chars) do
    local server = GB.ServerOf(c)
    for _, other in ipairs(c.roster or {}) do
      if other ~= "" then
        local a, b = find(add(server, other)), find(keyOf[key])
        if a ~= b then
          parent[a] = b
        end
      end
    end
  end
  local steam = {}
  for key, c in pairs(GB.chars) do
    if c.steam then
      steam[find(keyOf[key])] = true
    end
  end
  local first, size = {}, {}
  for id in pairs(parent) do
    local root = find(id)
    size[root] = (size[root] or 0) + 1
    if not first[root] or string.lower(shown[id]) < string.lower(first[root]) then
      first[root] = shown[id]
    end
  end
  local out = {}
  for key, c in pairs(GB.chars) do
    local root = find(keyOf[key])
    if steam[root] then
      out[key] = { id = GB.ServerOf(c) .. "\nsteam", label = GB.STEAM_ACCOUNT }
    elseif size[root] > 1 then
      out[key] = { id = root, label = first[root] .. "'s account" }
    else
      out[key] = { id = GB.ServerOf(c) .. "\n*", label = GB.NO_ACCOUNT }
    end
  end
  return out
end

-- Rebuilds, for the chosen server tab:
--   GB.order  character keys shown, in order        GB.found  key -> matching stacks
--   GB.rows   what the list draws: a key, or an account heading { head = true, id, label, server, n, gold, items, found }
--   GB.servers  every server, A to Z (unknown last)  GB.serverInfo  server -> { n, gold, found }
-- Runs when the data, search, sort or tab change, never on scrolling.
function GB.BuildList()
  local order, found, info, servers = {}, {}, {}, {}
  local all = { n = 0, gold = 0, found = 0 }
  for key, c in pairs(GB.chars) do
    local server = GB.ServerOf(c)
    local s = info[server]
    if not s then
      s = { n = 0, gold = 0, found = 0 }
      info[server] = s
      servers[#servers + 1] = server
    end
    s.n, all.n = s.n + 1, all.n + 1
    s.gold, all.gold = s.gold + (c.money or 0), all.gold + (c.money or 0)
    local m = GB.Matches(c, GB.search)
    if m then
      if GB.search ~= "" then
        s.found, all.found = s.found + 1, all.found + 1
      end
      c.serverName = server
      found[key] = m
    end
  end
  table.sort(servers, function(a, b)
    if (a == GB.NO_SERVER) ~= (b == GB.NO_SERVER) then
      return b == GB.NO_SERVER
    end
    return string.lower(a) < string.lower(b)
  end)
  info[""] = all
  -- The first time: the server this character plays on, otherwise all of them.
  if GB.server == nil or (GB.server ~= "" and not info[GB.server]) then
    local here = GB.ServerName(GB.ServerNow())
    GB.server = (here and info[here]) and here or ""
  end
  for key in pairs(found) do
    if GB.server == "" or GB.chars[key].serverName == GB.server then
      order[#order + 1] = key
    end
  end
  GB.accounts = GB.Accounts()
  local by, desc = GB.sortBy, GB.sortDesc
  local function value(key)
    local c = GB.chars[key]
    if by == "gold" then
      return c.money or 0
    elseif by == "level" then
      return c.lvl or 0
    elseif by == "items" then
      return filled(c)
    elseif by == "found" then
      return found[key] or 0
    elseif by == "note" then
      -- notes A to Z, characters without one last (either way round)
      local note = string.lower(GB.Note(key))
      if note == "" then
        return desc and "" or "\255"
      end
      return note
    end
    return 0
  end
  local sortKey = {}
  for _, key in ipairs(order) do
    sortKey[key] = value(key)
  end
  table.sort(order, function(a, b)
    if by ~= "name" then
      local ka, kb = sortKey[a], sortKey[b]
      if ka ~= kb then
        if desc then
          return ka > kb
        end
        return ka < kb
      end
    end
    if by == "name" and desc then
      return string.lower(a) > string.lower(b)
    end
    return string.lower(a) < string.lower(b)
  end)
  local rows = order
  if GB.groupBy == "account" and #order > 0 then
    -- Accounts in the order of their first character under the chosen sort; "No account" last.
    local accounts, groups, list = GB.accounts, {}, {}
    for _, key in ipairs(order) do
      local a = accounts[key]
      local g = groups[a.id]
      if not g then
        g = { head = true, id = a.id, label = a.label, server = GB.chars[key].serverName, n = 0, gold = 0, items = 0, found = 0, keys = {} }
        groups[a.id] = g
        list[#list + 1] = g
      end
      local c = GB.chars[key]
      g.n, g.gold, g.items, g.found = g.n + 1, g.gold + (c.money or 0), g.items + filled(c), g.found + (found[key] or 0)
      g.keys[#g.keys + 1] = key
    end
    local position = {}
    for i, g in ipairs(list) do
      position[g] = i
    end
    table.sort(list, function(a, b)
      local na, nb = a.label == GB.NO_ACCOUNT, b.label == GB.NO_ACCOUNT
      if na ~= nb then
        return nb
      end
      return position[a] < position[b]
    end)
    rows = {}
    for _, g in ipairs(list) do
      rows[#rows + 1] = g
      -- A search always shows where things are, folded or not.
      if GB.search ~= "" or not GB.collapsed[g.id] then
        for _, key in ipairs(g.keys) do
          rows[#rows + 1] = key
        end
      end
    end
  end
  GB.order, GB.found, GB.rows, GB.servers, GB.serverInfo = order, found, rows, servers, info
  return order
end

function GB.FormatGold(n)
  local text = tostring(math.floor(tonumber(n) or 0))
  local out = ""
  while string.len(text) > 3 do
    out = "," .. string.sub(text, -3) .. out
    text = string.sub(text, 1, -4)
  end
  return text .. out
end

-- "1 character", "2 characters"
function GB.Counted(n, noun)
  return n .. " " .. noun .. (n == 1 and "" or "s")
end

-- The window (GlobalBankUI.lua) replaces these two.
function GB.Changed()
end

function GB.IsShown()
  return false
end

---------------------------------------------------------------------------
-- Mail. The game only says what a mailbox holds while it's open, so GlobalBank_Mail keeps what it held then, and
-- the mail this character sent, which the page adds to the mailboxes of your other characters. Records joined by
-- backticks, fields by "~", times as os.time():
--   I~time~count     the mailbox was read at this time and held this many mails, each then
--   N~sender~subject~gold~diamonds~cod~items~minutesLeft~flags   (flags: u unread, r returned)
--   O~time~to~subject~gold~diamonds~cod~items~send~details   a mail that went, oldest first, the last GB.MAIL_SENT_MAX
--       of them. send numbers this character's sends: mails that went one after another, each within GB.MAIL_SEND_GAP
--       seconds of the last with the mailbox still open, share one. details: each item as name*id*count*icon*plus*tier*
--       stats*runes, joined by "^", stats and runes by ";". Older records end at items.
-- The sent records are only kept in that string (it can be 300 KB; as tables they took 2 MB). GB.mailNew holds those
-- that are not in it yet.
---------------------------------------------------------------------------
GB.MAIL_SENT_MAX = 2400
GB.MAIL_SEND_GAP = 30
GB.MAIL_READ_MAX = 200
GB.MAIL_LIST_WAIT = 3    -- seconds after the mailbox opened, or changed, until it is read
GB.MAIL_SAVE_QUIET = 5   -- seconds after the last mail until the string is written again
GB.MAIL_ANSWER_WAIT = 15 -- seconds the server's answer to a mail may take
GB.MAIL_DETAILS_MAX = 2000
GB.mailbox = nil         -- the mailbox as it last was: { text = its records, mails, gold, items, days, when }
GB.mailNew = {}
GB.mailNumber = 0        -- the last send's number
GB.mailLastAt = nil      -- GetTime() of the last mail that went in this visit to the mailbox
GB.mailOpen = false
GB.mailListed = false    -- a list without any mail is the whole list, not one that is still on its way
GB.mailOut = nil         -- the mail on its way, until the server says it went or failed
GB.mailMoney, GB.mailCOD = GB.mailMoney or 0, GB.mailCOD or 0 -- the game keeps them, too, until a mail went
GB.mailAttached = {}     -- send slot -> the bag item's link, as it was put on the mail

-- Seconds since 1970, UTC. This client has no os table, so the time comes from CherrysClock (in the hub), which
-- the Global Bank for RoM extension keeps. 0 while neither knows.
local function clock()
  if os and os.time then
    local ok, value = pcall(os.time)
    if ok and type(value) == "number" then
      return value
    end
  end
  if type(CherrysClock) == "table" and type(CherrysClock.UTC) == "function" then
    local ok, value = pcall(CherrysClock.UTC)
    if ok and type(value) == "number" then
      return math.floor(value)
    end
  end
  return 0
end
GB.Clock = clock

-- A field inside a sent mail's item details
local function part(text)
  return (string.gsub(clean(text), "[%^%*;]", ""))
end

-- The two parts of a mail string: the mailbox's records, and those of the sent mail
local function mailParts(text)
  text = type(text) == "string" and text or ""
  if string.sub(text, 1, 2) == "O~" then
    return "", text
  end
  local at = string.find(text, "`O~", 1, true)
  if at then
    return string.sub(text, 1, at - 1), string.sub(text, at + 1)
  end
  return text, ""
end

-- A mailbox's records, with what they say in short for the snapshot's P record: mails, gold waiting (not C.O.D.), mails
-- with items, and days until the first mail holding gold or items expires (-1 for none). nil without a mailbox.
local function mailboxOf(text)
  local time = tonumber(string.match(text, "^I~(%d+)~"))
  if not time then
    return nil
  end
  local box = { text = text, mails = 0, gold = 0, items = 0, days = -1, when = time > 0 and dateText(time) or "" }
  for record in string.gmatch(text, "`(N~[^`]*)") do
    local f = split(record, "~")
    local gold, diamonds, items, days = tonumber(f[4]) or 0, tonumber(f[5]) or 0, tonumber(f[7]) or 0, (tonumber(f[8]) or 0) / 1440
    box.mails = box.mails + 1
    box.gold = box.gold + gold
    if items > 0 then
      box.items = box.items + 1
    end
    if (gold > 0 or diamonds > 0 or items > 0) and (box.days < 0 or days < box.days) then
      box.days = days
    end
  end
  if box.days >= 0 then
    box.days = math.floor(box.days * 10 + 0.5) / 10
  end
  return box
end

function GB.LoadMail()
  local box, sent = mailParts(GlobalBank_Mail)
  local last = string.match(sent, "O~[^`]*$")
  GB.mailbox = mailboxOf(box)
  GB.mailNumber = last and tonumber(split(last, "~")[9]) or 0
  GB.mailNew, GB.mailOut, GB.mailLastAt = {}, nil, nil
  GB.waits.mail = nil
end

-- Writes the mailbox as it last was and all mail sent, without the oldest once there are too many.
function GB.SaveMail()
  GB.waits.mail = nil
  local _, sent = mailParts(GlobalBank_Mail)
  if #GB.mailNew > 0 then
    sent = (sent ~= "" and sent .. "`" or "") .. table.concat(GB.mailNew, "`")
    GB.mailNew = {}
  end
  local from = 1
  for _ = GB.MAIL_SENT_MAX + 1, recordCount(sent, "O") do
    from = string.find(sent, "`O~", from, true) + 1
  end
  sent = string.sub(sent, from)
  local box = GB.mailbox and GB.mailbox.text or ""
  GlobalBank_Mail = box .. ((box ~= "" and sent ~= "") and "`" or "") .. sent
end

function GB.SaveMailNow()
  if GB.waits.mail then
    GB.SaveMail()
  end
end

-- The mail list's headers, once they are all there. Diamonds come as "account" money and rubies as "bonus"; cash on
-- delivery is what the receiver would pay, so it's none of them.
function GB.ReadMailbox()
  local count = GB.mailOpen and tonumber((call(GetInboxNumItems)))
  if not count or (count == 0 and not GB.mailListed) then
    return
  end
  local records = { "" }
  for i = 1, math.min(count, GB.MAIL_READ_MAX) do
    local _, sender, subject, cod, mode, money, days, _, items, opened, returned = call(GetInboxHeaderInfo, i)
    if type(sender) ~= "string" then
      return
    end
    money = tonumber(money) or 0
    local gold = not cod and mode ~= "account" and mode ~= "bonus"
    records[i + 1] = table.concat({ "N", clean(sender), clean(subject), gold and money or 0, not cod and mode == "account" and money or 0,
      cod and money or 0, tonumber(items) or 0, math.max(0, math.floor((tonumber(days) or 0) * 1440 + 0.5)),
      (opened and "" or "u") .. (returned and "r" or "") }, "~")
  end
  records[1] = "I~" .. clock() .. "~" .. (#records - 1)
  GB.mailbox = mailboxOf(table.concat(records, "`"))
  GB.Schedule("save", GB.GOLD_WAIT)
  GB.Schedule("mail", GB.MAIL_SAVE_QUIET, math.huge)
end

-- MAIL_SHOW: the game only asks the server for the list now. A visit to the mailbox starts a new send.
function GB.MailOpened()
  GB.mailOpen, GB.mailListed, GB.mailLastAt = true, false, nil
  GB.Schedule("mailbox", GB.MAIL_LIST_WAIT)
end

-- MAIL_INBOX_UPDATE: the last mail of the list is there, or one was emptied. An answer that comes after the mailbox
-- closed finds no list.
function GB.MailListed()
  if GB.mailOpen then
    GB.mailListed = true
    GB.Schedule("mailbox", GB.MAIL_LIST_WAIT, GB.MAX_WAIT)
  end
end

-- Before CloseMail() clears the list: opening, returning and deleting a mail change it without an event.
function GB.MailLeaving()
  if GB.mailOpen then
    GB.ReadMailbox()
    GB.mailOpen, GB.mailAttached = false, {}
    GB.waits.mailbox = nil
    GB.SaveMailNow()
  end
end

-- The item on the cursor goes into a send slot: its link is what tells its stats later. Taking an item out of a
-- slot leaves the cursor empty, and the slot is forgotten. A bound item is refused, and the slot stays as it was.
function GB.MailAttach(slot)
  local index = tonumber((call(GetCursorItemInfo)))
  local link = index and index > 0 and call(GetBagItemLink, index)
  link = type(link) == "string" and link or nil
  if not GB.IsBound(link) then
    GB.mailAttached[tonumber(slot) or 1] = link
  end
end

-- One item on a mail going out: name*id*count*icon*plus*tier*stats*runes. short: without its stats and runes
local function mailItem(it, short)
  local link = GB.mailAttached[it.slot]
  if link and not string.find(link, "[" .. it.name .. "]", 1, true) then
    link = nil
  end
  local id = GB.ItemId(link, it.name)
  local gear, stone = GB.ReadGear(id, link), GB.ReadStone(id, link)
  local function joined(list)
    local out = {}
    for i, text in ipairs(not short and list or {}) do
      out[i] = part(text)
    end
    return table.concat(out, ";")
  end
  return table.concat({ part(it.name), part(id), it.count, part(it.icon), gear and gear.plus or 0, gear and gear.tier or 0,
    joined((gear or stone or {}).stats), joined(gear and gear.runes) }, "*")
end

-- All of them. Ten items with every stat can be too long: then their stats are left out, and what is still too much goes
-- item by item, never cut in the middle of one.
local function mailItems(items)
  for _, short in ipairs({ false, true }) do
    local details = {}
    for i, it in ipairs(items) do
      details[i] = mailItem(it, short)
    end
    local text = table.concat(details, "^")
    while short and #text > GB.MAIL_DETAILS_MAX do
      table.remove(details)
      text = table.concat(details, "^")
    end
    if #text <= GB.MAIL_DETAILS_MAX then
      return text
    end
  end
end

-- SendMail itself carries no money: the game's window and mail addons set it before. Gold to send and cash on delivery
-- share one place in the game, so the last one set counts; diamonds are never sent.
function GB.MailMoney(copper)
  GB.mailMoney, GB.mailCOD = tonumber(copper) or 0, 0
end

function GB.MailCOD(copper)
  GB.mailMoney, GB.mailCOD = 0, tonumber(copper) or 0
end

-- One mail at a time: until the server has answered, the game refuses the next one.
local function sending()
  local at, now = GB.mailOut and GB.mailOut.at, gameTime()
  return at ~= nil and now ~= nil and now >= at and now - at < GB.MAIL_ANSWER_WAIT
end

function GB.MailSending(recipient, subject)
  local to = string.match(tostring(recipient or ""), "^%s*(.-)%s*$")
  if to == "" or to == GB.PlayerName() or sending() then
    return -- the game refuses it, and the one before may still be on its way
  end
  local items, names = {}, {}
  local function add(slot, name, icon, count)
    if type(name) == "string" and name ~= "" then
      count = tonumber(count) or 1
      items[#items + 1] = { slot = slot, name = name, icon = icon, count = count }
      names[#names + 1] = clean(name) .. (count > 1 and (" x" .. count) or "")
    end
  end
  if call(GetSendMailMultiItemEnable) then
    for i = 1, 10 do
      add(i, call(GetSendMailItem, i))
    end
  else
    add(1, call(GetSendMailItem))
  end
  GB.mailOut = { at = gameTime(), time = clock(), to = clean(to), subject = clean(subject), gold = GB.mailMoney, cod = GB.mailCOD,
    items = cut(table.concat(names, ", "), 160), details = mailItems(items) }
end

-- A mail to a whole group isn't kept, but it is on its way like any other.
function GB.MailSendingGroup()
  if not sending() then
    GB.mailOut = { at = gameTime() }
  end
end

-- The send a mail that just went belongs to: the last one's, while mail follows mail within GB.MAIL_SEND_GAP seconds
-- and the mailbox stays open, else a new one.
function GB.MailSendNumber()
  local now = gameTime()
  if not (GB.mailLastAt and now and now >= GB.mailLastAt and now - GB.mailLastAt <= GB.MAIL_SEND_GAP and GB.mailNumber > 0) then
    GB.mailNumber = GB.mailNumber + 1
  end
  GB.mailLastAt = now
  return GB.mailNumber
end

-- The server's answer to the mail on its way. When it went, the game clears the items and the money, and it is kept;
-- when it didn't, they stay on the mail for another try.
function GB.MailAnswered(went)
  local mail = GB.mailOut
  GB.mailOut = nil
  if not went then
    return
  end
  GB.mailMoney, GB.mailCOD, GB.mailAttached = 0, 0, {}
  if mail and mail.to then
    GB.mailNew[#GB.mailNew + 1] = table.concat({ "O", mail.time, mail.to, mail.subject, mail.gold, 0, mail.cod, mail.items,
      GB.MailSendNumber(), mail.details }, "~")
    GB.Schedule("mail", GB.MAIL_SAVE_QUIET, math.huge)
  end
end

-- MAIL_CLOSED: the game takes the next mail, whatever came of the last one. Its answer can still come.
function GB.MailClosed()
  if GB.mailOut then
    GB.mailOut.at = nil
  end
end

---------------------------------------------------------------------------
-- Whose data is it? Before version 1.6.16 a character without Global Bank data of its own could save the last one's as
-- its own, and its file may hold that still. A snapshot naming someone else marks all of it as the other's. The same
-- name on another server is the same file, and SettleServer's. GlobalBank_Others only ever holds this name on other
-- servers, so snapshots of another name in it came the same way.
---------------------------------------------------------------------------
function GB.DropInherited()
  local name, from = GB.PlayerName(), owner(GlobalBank_Char)
  if not name then
    return false
  end
  local me = string.lower(name)
  if from and string.lower(from) ~= me then
    GlobalBank_Char, GlobalBank_Tips, GlobalBank_Mail = nil, nil, nil
    GlobalBank_Others, GlobalBank_MailOthers = nil, nil
    return true
  end
  local keep = {}
  for _, snapshot in ipairs(snapshots(GlobalBank_Others)) do
    if string.lower(owner(snapshot) or "") == me then
      keep[#keep + 1] = snapshot
    end
  end
  GlobalBank_Others = #keep > 0 and table.concat(keep, "`") or nil
  return false
end

-- Takes this character's saved data once the game says who is playing. Some clients can't when the save variables load.
function GB.CheckOwner()
  local name = GB.PlayerName()
  if GB.owner or not name then
    return
  end
  GB.owner = name
  GB.DropInherited()
  GB.SettleServer()
  GB.LoadMail()
  GB.chars[name] = GB.Parse(GlobalBank_Char)
end

---------------------------------------------------------------------------
-- Events: the only moments anything is read from the game
---------------------------------------------------------------------------

-- BANK_CLOSE is walking away from the bank. Closing it by hand is BANKFRAME_CLOSEED, spelled like that in the game.
GB.EVENTS = { "VARIABLES_LOADED", "LOADING_END", "SAVE_VARIABLES", "BAG_ITEM_UPDATE", "PLAYER_BAG_CHANGED", "PLAYER_MONEY",
  "BANK_OPEN", "BANK_CLOSE", "BANKFRAME_CLOSEED", "BANK_UPDATE", "UNIT_LEVEL", "EXCHANGECLASS_SUCCESS",
  "MAIL_SHOW", "MAIL_INBOX_UPDATE", "MAIL_SEND_SUCCESS", "MAIL_FAILED", "MAIL_CLOSED" }

function GB.OnLoad(frame)
  GB.registered = {}
  for _, event in ipairs(GB.EVENTS) do
    if pcall(frame.RegisterEvent, frame, event) then
      GB.registered[#GB.registered + 1] = event
    end
  end
end

function GB.OnEvent(event)
  GB.events[event] = (GB.events[event] or 0) + 1
  if GB.started then
    GB.HookLeaving()
  end
  if event == "VARIABLES_LOADED" then
    if not GB.IsOn() then
      GB.HideButtons()
      return
    end
    GB.started = true
    GlobalBank_Probe = nil
    GB.CheckOwner()
    GB.LoadRemoved()
    GB.LoadNotes()
    if GB.ApplySavedSize then
      GB.ApplySavedSize()
    end
    -- Other characters are read when the window first opens, not during the loading screen; only
    -- the helper's one-line beat file is read now, to tell later whether it is still running.
    GB.HelperState()
    GB.Schedule("character", 5)
  elseif not GB.started then
    return
  elseif event == "LOADING_END" then
    GB.CheckOwner()
    GB.Schedule("character", 3)
  elseif event == "SAVE_VARIABLES" then
    GB.SaveWaiting()
  elseif event == "UNIT_LEVEL" or event == "EXCHANGECLASS_SUCCESS" then
    -- Ignore other units. Refresh only when the player levels or changes class.
    if event ~= "UNIT_LEVEL" or arg1 == nil or arg1 == "player" then
      GB.Schedule("character", 1)
    end
  elseif event == "BANK_OPEN" then
    GB.bankOpen, GB.bankDue = true, true
    GB.Schedule("character", 1)
  elseif event == "BANK_UPDATE" then
    GB.bankDue = true
    GB.Schedule("character", GB.QUIET, GB.MAX_WAIT)
  elseif event == "BANK_CLOSE" or event == "BANKFRAME_CLOSEED" then
    -- The game says nothing when an item moves inside the bank, so what was moved is read now.
    if GB.bankOpen then
      GB.bankOpen = false
      GB.Schedule("character", 1)
    end
  elseif event == "PLAYER_MONEY" then
    GB.UpdateMoney()
  elseif event == "MAIL_SHOW" then
    GB.MailOpened()
  elseif event == "MAIL_INBOX_UPDATE" then
    GB.MailListed()
  elseif event == "MAIL_SEND_SUCCESS" or event == "MAIL_FAILED" then
    GB.MailAnswered(event == "MAIL_SEND_SUCCESS")
  elseif event == "MAIL_CLOSED" then
    GB.MailClosed()
  else -- bags changed
    GB.Schedule("character", GB.QUIET, GB.MAX_WAIT)
  end
end

-- Gold only: no bag reads. It often changes many times in a row (loot, a vendor), so it is written a moment later.
function GB.UpdateMoney()
  local c = GB.me
  local money = c and GB.ReadMoney()
  if c and money ~= c.money then
    c.money = money
    GB.Schedule("save", GB.GOLD_WAIT)
    GB.Changed()
  end
end

-- SAVE_VARIABLES: the game writes the save file now, also when the server ends the session and no function below is
-- called. The character may be gone from the game already, so nothing is read.
function GB.SaveWaiting()
  if GB.waits.save then
    GB.Save()
  end
  if GB.waits.tips then
    GB.SaveTips(0, true)
  end
  GB.SaveMailNow()
end

-- Logout, quit and reload: everything is read again and written while the character is still there.
function GB.Flush()
  -- Once, however many times the function that was called is wrapped
  local now = gameTime()
  if now and GB.flushedAt and now >= GB.flushedAt and now - GB.flushedAt < 1 then
    return
  end
  GB.flushedAt = now
  pcall(GB.ReadMailbox)
  pcall(GB.Snapshot, true)
  pcall(GB.SaveMailNow)
end

-- The game's functions that are wrapped, so that a GlobalBank function sees each call first, with the same arguments.
-- Reload UI runs this file again in the same Lua state, so the wrappers are kept in GlobalBank itself. Each calls what it
-- replaced, whatever takes its place later, and the current GlobalBank code, never last session's. GB.originals is where
-- wrappers made before version 1.6.16 look up what they replaced.
GB.originals = GB.originals or {}
GB.hooks = GB.hooks or {} -- name -> { what was replaced -> its wrapper, and wrapper -> itself }
GB.hooked = {}            -- name -> wrappers made since this file ran
GB.HOOK_MAX = 5           -- not without end, should another addon do the same

local function hookBefore(name, method)
  local original = _G[name]
  if type(original) ~= "function" then
    return
  end
  local hooks = GB.hooks[name] or {}
  GB.hooks[name], GB.hooked[name] = hooks, GB.hooked[name] or 0
  if not hooks[original] and GB.hooked[name] < GB.HOOK_MAX then
    GB.hooked[name] = GB.hooked[name] + 1
    local function hook(...)
      local gb = GlobalBank
      if gb and gb.started and gb[method] then
        pcall(gb[method], ...)
      end
      return original(...)
    end
    hooks[original], hooks[hook] = hook, hook
  end
  _G[name] = hooks[original] or original
end

-- Again at every event: other addons put these back as they were for a logout, also for one that is called off then.
function GB.HookLeaving()
  hookBefore("Logout", "Flush")
  hookBefore("QuitGame", "Flush")
  hookBefore("ReloadUI", "Flush")
end

GB.HookLeaving()
-- Mail goes out through these, from the game's own mail window and from mail addons alike
hookBefore("SendMail", "MailSending")
hookBefore("SendGroupMail", "MailSendingGroup")
hookBefore("SetSendMailMoney", "MailMoney")
hookBefore("SetSendMailCOD", "MailCOD")
hookBefore("ClickSendMailItemButton", "MailAttach")
hookBefore("CloseMail", "MailLeaving")

GB.WHEN_DUE = {
  character = function() GB.Snapshot() end,
  save = function() GB.Save() end,
  tips = function() GB.SaveTips(GB.TIPS_AT_ONCE) end,
  mailbox = function()
    GB.mailListed = true -- the game sends no event for a mailbox without mail
    GB.ReadMailbox()
  end,
  mail = function() GB.SaveMail() end,
}

function GB.OnUpdate(elapsed)
  local due
  for what, left in pairs(GB.waits) do
    left = left - elapsed
    GB.waits[what] = left
    GB.waited[what] = GB.waited[what] + elapsed
    if left <= 0 then
      due = what
    end
  end
  if not due then
    return
  end
  if GB.waited[due] < GB.FIGHT_WAIT and not GB.IsShown() and call(GetPlayerCombatState) then
    GB.waits[due] = 2
    return
  end
  GB.waits[due] = nil
  GB.WHEN_DUE[due]()
end

-- Refresh button and /gb refresh: this character now, and the helper's file again.
function GB.Refresh()
  GB.Snapshot()
  GB.LoadDatabase()
  GB.helperState = GB.HelperState()
  if GB.helperState == "running" then
    chat(GB.Counted(GB.db.others, "other character") .. " read" .. (GB.db.away > 0 and (", " .. GB.db.away .. " in transfer left out") or "")
      .. (GB.db.made and (" (updated " .. GB.db.made .. ")") or "") .. ".")
  else
    GB.WarnHelper(GB.helperState, true)
  end
  if GB.IsShown() then
    GB.Changed()
  else
    GB.Forget()
  end
end

---------------------------------------------------------------------------
-- Is the helper set up and running? The helper rewrites GB.BEAT every 30 seconds with a new
-- number; the same number for longer than GB.BEAT_LATE means its window was closed.
---------------------------------------------------------------------------

function GB.ReadBeat()
  GlobalBank_HelperBeat = nil
  pcall(dofile, GB.BEAT)
  local beat = tonumber(GlobalBank_HelperBeat)
  GlobalBank_HelperBeat = nil
  return beat
end

-- "missing" (never set up, or an old helper without the beat file), "stopped" or "running".
function GB.HelperState()
  local beat = GB.ReadBeat()
  if not beat then
    return "missing"
  end
  local now, last = gameTime() or 0, GB.lastBeat
  if beat ~= last then
    GB.lastBeat, GB.lastBeatAt = beat, now
    if last then
      return "running"
    end
  end
  -- The beat is the time in UTC. At the first look only the clock, once it knows the time, can tell an old one.
  if now - GB.lastBeatAt > GB.BEAT_LATE or clock() - beat > GB.BEAT_LATE then
    return "stopped"
  end
  return "running"
end

function GB.HelperHelp()
  return "Run \"Start Global Bank helper.bat\" in " .. GB.HELPER_DIR .. " and keep its window open."
end

GB.warnedState = nil

function GB.WarnHelper(state, always)
  state = state or GB.helperState or "missing"
  if GB.warnedState == state and not always then
    return
  end
  GB.warnedState = state
  if state == "missing" then
    chat("|cffff6060only this character can be shown until the helper is set up.|r " .. GB.HelperHelp()
      .. " Your characters' bags, banks and gold then save automatically to Interface\\GlobalBankHelper."
      .. " Don't share that folder: it shows what all your characters own.")
  elseif state == "stopped" then
    chat("|cffffa040the helper isn't running, so other characters may be out of date.|r " .. GB.HelperHelp())
  end
end

function GB.HideButtons()
  if GlobalBankBagButton then
    GlobalBankBagButton:Hide()
  end
  if GlobalBankZBagButton then
    GlobalBankZBagButton:Hide()
  end
end

---------------------------------------------------------------------------
-- /gb, /gb refresh, /gb probe
---------------------------------------------------------------------------

local function yes(v)
  return v and "yes" or "NO"
end

-- What a function of the game says, as text. It may say nothing at all, which tostring takes for an error.
local function told(...)
  return tostring((call(...)))
end

function GB.Probe()
  local lines = {}
  local function add(text)
    lines[#lines + 1] = text
    if DEFAULT_CHAT_FRAME then
      DEFAULT_CHAT_FRAME:AddMessage("|cffffd100Global Bank probe|r " .. text)
    end
  end
  local me = GB.PlayerName()
  add("version " .. GB.version .. ", kit on " .. yes(GB.IsOn()) .. ", character " .. tostring(me)
    .. ", class " .. told(UnitClass, "player") .. ", level " .. told(UnitLevel, "player"))
  local used, open, total = call(GetBagCount)
  add("gold: GetPlayerMoney(\"copper\") " .. told(GetPlayerMoney, "copper") .. ", GetPlayerMoney() "
    .. told(GetPlayerMoney) .. ", GetBagCount " .. tostring(used) .. "/" .. tostring(open) .. "/" .. tostring(total))
  local bag = GB.ReadBag()
  local first = bag[1]
  local link = first and call(GetBagItemLink, (call(GetBagItemInfo, first.slot)))
  add("bag: " .. #bag .. " filled slots; first " .. (first and (first.name .. " x" .. first.count .. ", id " .. first.id
    .. ", icon " .. tostring(first.icon) .. ", link " .. string.gsub(tostring(link), "|", "!")) or "none"))
  local bank, max = GB.ReadBank()
  add("bank now (window " .. (GB.bankOpen and "open" or "closed") .. "): " .. #bank .. " filled, GetBankNumItems "
    .. tostring(max) .. (bank[1] and (", first " .. bank[1].name .. " in slot " .. bank[1].slot) or ""))
  local c = me and GB.chars[me]
  add("saved snapshot: " .. string.len(tostring(GlobalBank_Char or "")) .. " characters, bank "
    .. (c and c.bank and (#c.bank .. " items") or "not seen yet") .. ", taken " .. tostring(c and c.when)
    .. ", here since " .. (c and c.since and (c.since.time .. " \"" .. c.since.state .. "\"") or "?")
    .. (c and c.former and (", before that " .. c.former[1].name .. " on " .. c.former[1].server) or ""))
  add("helper: " .. GB.HelperState() .. ", beat " .. tostring(GB.lastBeat) .. ", folder " .. GB.HELPER_DIR)
  add("database " .. GB.DATABASE .. ": " .. (GB.db.loaded and (GB.db.count .. " characters, " .. GB.db.away .. " in transfer, made " .. tostring(GB.db.made))
    or ("not loaded (" .. tostring(GB.db.error) .. ")")))
  local seen = {}
  for event, n in pairs(GB.events) do
    seen[#seen + 1] = event .. "=" .. n
  end
  table.sort(seen)
  local hooks = {}
  for name in pairs(GB.hooked) do
    hooks[#hooks + 1] = name
  end
  table.sort(hooks)
  add("events registered " .. table.concat(GB.registered or {}, " ") .. "; seen " .. table.concat(seen, " ")
    .. "; hooked " .. (#hooks > 0 and table.concat(hooks, " ") or "nothing"))
  add("mail: " .. (GB.mailbox and (GB.mailbox.mails .. " in the mailbox when last open") or "mailbox not open yet") .. ", "
    .. recordCount(tostring(GlobalBank_Mail or ""), "O") + #GB.mailNew .. " sent kept; worn: " .. (c and c.equip and (#c.equip .. " items") or "not read yet"))
  local function shown(f)
    if not f then
      return "missing"
    end
    local ok, v = pcall(function() return f:IsVisible() end)
    return ok and (v and "shown" or "hidden") or "?"
  end
  add("window: " .. shown(GlobalBankFrame) .. ", list rows " .. ((GlobalBankRow1 and GlobalBankRow19) and "yes" or "NO")
    .. ", item slots " .. ((GlobalBankItem1 and GlobalBankItem80) and "yes" or "NO") .. ", search box "
    .. yes(GlobalBankFrameSearch) .. ", scroll bars " .. yes(GlobalBankFrameListScroll and GlobalBankFrameGridScroll)
    .. ", last error " .. tostring(GB.lastError))
  local sizeErrors = {}
  for what, err in pairs(GB.sizeErrors or {}) do
    sizeErrors[#sizeErrors + 1] = what .. ": " .. err
  end
  add("size " .. tostring(GB.width) .. " x " .. tostring(GB.height) .. ", rows " .. tostring(GB.ROWS) .. "/" .. tostring(GB.GRID_ROWS)
    .. ", GetCursorPos " .. yes(GetCursorPos) .. ", GetUIScale " .. tostring(GetUIScale and GetUIScale())
    .. ", errors " .. (#sizeErrors > 0 and table.concat(sizeErrors, "; ") or "none"))
  local mine = 0
  for _ in pairs(GB.myNotes or {}) do
    mine = mine + 1
  end
  add("notes: " .. mine .. " waiting for the helper, " .. string.len(tostring(GlobalBank_Notes or "")) .. " characters saved")
  add("buttons: backpack " .. shown(GlobalBankBagButton) .. " (bag window " .. shown(BagFrame) .. "), zBag one bag "
    .. shown(GlobalBankZBagButton) .. " (zBag window " .. shown(zBag) .. "); os.date " .. yes(os and os.date)
    .. ", SetHyperLink " .. yes(GameTooltip and GameTooltip.SetHyperLink))
  GlobalBank_Probe = lines
  add("saved in your character's save file. Screenshot this, or send Documents\\Runes of Magic\\" .. tostring(me)
    .. "\\SaveVariables.lua after logout.")
end

SlashCmdList = SlashCmdList or {}
SLASH_GLOBALBANK1 = "/gb"
SLASH_GLOBALBANK2 = "/globalbank"
SlashCmdList["GLOBALBANK"] = function(editBox, msg)
  local text = string.lower(tostring((type(editBox) == "string" and editBox) or msg or ""))
  if string.find(text, "probe") then
    GB.Probe()
  elseif not GB.IsReady() then
    return
  elseif string.find(text, "refresh") then
    GB.Refresh()
  elseif string.find(text, "size") and GB.ResetSize then
    GB.ResetSize()
  else
    GB.Toggle()
  end
end

if CherrysKit and CherrysKit.Register then
  CherrysKit.Register({
    folder = "GlobalBank",
    title = "Global Bank",
    version = GB.version,
    installed = function()
      return true
    end,
    open = function()
      GB.Toggle()
      return true
    end,
  })
end
