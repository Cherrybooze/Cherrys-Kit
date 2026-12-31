-- Cherry's Addon LoadTimes: how long each addon takes while the loading screen is up.
--
-- It lives in Cherry's Kit (CherrysKit/LoadTimes/) and loads first in the kit, through Load.lua and only
-- when Switch.txt turns it on (it is a troubleshooting tool). KitLoad/<Folder>.lua runs Mark("<Folder>")
-- before each kit addon's files, so the kit is split per addon.
--
-- Addon folders after the kit (later in the alphabet than "CherrysKit") can only be timed together: the
-- client runs every addon file without a name, so nothing says which folder is loading. Until
-- VARIABLES_LOADED this file watches new global names instead: the longest waits between two of them are
-- the slow spots, and the name made after a wait usually carries the addon's name. Folders before the kit
-- have loaded before this file runs, so they are in no figure.
-- Type /ckload after the loading screen; "/ckload probe" checks what this client allows.

-- RoM keeps Lua globals through Reload UI and a change of character. Every addon's names exist already
-- then, and the watcher sees only the few new ones. The hub's table tells, even if this addon was off so far.
local reloaded = CherrysLoadTimes ~= nil or CherrysKit ~= nil
CherrysLoadTimes = { version = "1.3.2", reloaded = reloaded }
CherrysKit_Load = CherrysLoadTimes
local L = CherrysLoadTimes
L.marks = {}     -- kit addons: { name, t, kb, pictures }, in load order; "end" comes after the last one
L.events = {}    -- event -> { first = t, last = t } (login only)
L.gaps = {}      -- waits after the kit: { wait, before, after }
L.globals = 0    -- new global names seen
L.pictures = 0   -- how often the loading screen has been drawn
L.own = 0        -- seconds that measuring itself took

local clock
if type(GetTickCount) == "function" then
  local tick = GetTickCount -- moves on in steps of about 16 ms
  clock, L.clock = function() return tick() / 1000 end, "GetTickCount"
elseif type(GetTime) == "function" then
  clock, L.clock = GetTime, "GetTime" -- only moves on from one picture to the next
else
  clock, L.clock = function() return 0 end, "none"
end

-- Seconds, without the time that measuring itself took
function L.Now()
  return clock() - L.own
end

-- Lua memory in use, in KB. What the garbage collector can free goes first, otherwise the figure mostly
-- shows when it last ran.
local function memory()
  if type(collectgarbage) ~= "function" then
    return nil
  end
  local from = clock()
  local collected = pcall(collectgarbage, "collect")
  local counted, kb = pcall(collectgarbage, "count")
  L.own = L.own + (clock() - from)
  return collected and counted and type(kb) == "number" and kb or nil
end

L.start = L.Now()

---------------------------------------------------------------------------
-- New globals, until VARIABLES_LOADED
---------------------------------------------------------------------------
local pcall, error, rawset, type, tostring = pcall, error, rawset, type, tostring -- whatever an addon does to them
L.GAP = 0.04 -- seconds; the picture drawn between two files alone takes 17 ms on many screens
local lastT, lastName = L.start, "the start"
local named  -- new names since the last picture
local ended  -- the kit's last addon has loaded

-- Runs in a pcall: the client gives frames their names outside any protection, so no error may leave this.
local function note(name)
  local now = L.Now()
  L.globals = L.globals + 1
  if L.settings then
    return
  end
  -- The clock has moved on: an addon file, or the saved settings of all addons? Those run after the last
  -- addon file, and only they have a name ("...SaveVariables.lua:12:", an addon's file is [string "?"]).
  -- The code that made the global is 5 levels up: pcall, this function, pcall, the watcher, that code.
  if now > lastT then
    local _, source = pcall(error, "", 5)
    if string.find(source, "SaveVariables%.lua") then
      L.settings = source
      if named or not L.filesEnd then
        L.filesEnd = lastT
      end
      L.waitEnd = math.max(L.filesEnd, L.lastPicture or 0)
      return
    end
  end
  -- A frame's handler passes through a global of the client's own (__uiLuaOnLoad__), which says nothing;
  -- the frame it belongs to is the last name.
  local handler = type(name) == "string" and string.find(name, "^__uiLua")
  if ended and now - lastT >= L.GAP then
    table.insert(L.gaps, { wait = now - lastT, before = lastName, after = not handler and tostring(name) or nil })
  end
  lastT, named = now, true
  if not handler then
    lastName = tostring(name)
  end
end

local watcher
local previous = getmetatable(_G)
local previousNewindex = type(previous) == "table" and previous.__newindex or nil

function L.Watch()
  if watcher or (previous ~= nil and type(previous) ~= "table") then
    return
  end
  watcher = {}
  if previous then
    for k, v in pairs(previous) do
      watcher[k] = v
    end
  end
  watcher.__newindex = function(t, k, v)
    pcall(note, k)
    if type(previousNewindex) == "function" then
      previousNewindex(t, k, v)
    elseif type(previousNewindex) == "table" then
      previousNewindex[k] = v
    else
      rawset(t, k, v)
    end
  end
  L.watched = pcall(setmetatable, _G, watcher)
  if not L.watched then
    watcher = nil
  end
end

function L.Unwatch()
  if watcher and getmetatable(_G) == watcher then
    pcall(setmetatable, _G, previous)
  end
end

-- The kit's marks (one before each kit addon).
function L.Mark(name)
  local mark = { name = name, t = L.Now(), kb = memory(), pictures = L.pictures }
  table.insert(L.marks, mark)
  lastT, lastName, ended = mark.t, "the kit", name == "end"
end

-- which = "first" (this addon's frame, before every kit addon's) or "last" (the kit's frame after its
-- addons). Only the first time each event fires counts: that is the login.
function L.Event(which, event)
  local e = L.events[event] or {}
  L.events[event] = e
  if e[which] == nil then
    e[which] = L.Now()
    if event == "VARIABLES_LOADED" and which == "first" then
      L.filesDone = e[which]
      L.Unwatch()
      L.filesDoneKb = memory()
      L.RegisterWithHub()
    end
  end
end

-- The client draws the loading screen after every two to four files, and updates the frames made so far
-- each time. The first picture after the login's LOADING_END: the loading screen is gone.
function L.Update(frame, elapsed)
  if L.ready or frame ~= CherrysLoadTimes_Frame then
    return
  end
  local now = L.Now()
  L.pictures, L.lastPicture = L.pictures + 1, now
  if named and not L.settings then
    L.filesEnd, named = now, false -- the files that made those names have run
  end
  -- The shortest picture while the kit loads: drawing alone can't take longer than that
  if L.marks[1] and not ended and type(elapsed) == "number" and elapsed > 0 then
    L.shortest = math.min(L.shortest or elapsed, elapsed)
  end
  local e = L.events.LOADING_END
  if e and e.first then
    L.ready = now
    -- Both probe frames stop here; the one that did not run first would keep its OnUpdate.
    for _, name in ipairs({ "CherrysLoadTimes_Frame", "CherrysKit_LoadLast" }) do
      local probe = _G[name]
      if probe and probe.Hide then
        probe:Hide()
      end
    end
  end
end

---------------------------------------------------------------------------
-- Report
---------------------------------------------------------------------------
local function ms(seconds)
  return string.format("%.0f ms", math.max(0, seconds) * 1000)
end

-- After a Reload UI an addon's new data takes the place of the old, so there is nothing to tell.
local function kb(a, b)
  if a and b and not L.reloaded then
    return string.format(", %+.0f KB", b - a)
  end
  return ""
end

-- The kit's marks end with "end" (after its last addon); a mark's time runs to the next one.
local function kitLines(lines)
  local marks = L.marks
  local first, last = marks[1], marks[#marks]
  if #marks < 2 then
    return
  end
  table.insert(lines, "Cherry's Kit, per addon:")
  local found = CherrysKit and CherrysKit.kitFound or {}
  for i = 1, #marks - 1 do
    local a, b = marks[i], marks[i + 1]
    if found[a.name] ~= false then -- false: the hub looked, and it isn't installed
      table.insert(lines, "  " .. a.name .. ": " .. ms(b.t - a.t) .. kb(a.kb, b.kb))
    end
  end
  table.insert(lines, "  all of the kit: " .. ms(last.t - first.t) .. kb(first.kb, last.kb))
  local drawn = last.pictures - first.pictures
  if drawn > 0 and L.shortest then
    table.insert(lines, "    of that, up to " .. ms(drawn * L.shortest) .. " went into drawing the loading screen, "
      .. drawn .. " times")
  end
end

-- From the kit's last file to VARIABLES_LOADED
local function restLines(lines)
  local last = L.marks[#L.marks]
  if not (last and L.filesDone) then
    return
  end
  table.insert(lines, "After the kit:")
  if L.settings and not L.reloaded then
    local filesEnd = math.max(L.filesEnd, last.t)
    local waitEnd = math.max(L.waitEnd, filesEnd)
    table.insert(lines, "  the addons after it in the alphabet: " .. ms(filesEnd - last.t))
    if waitEnd > filesEnd then
      table.insert(lines, "  nothing new, the game waits for its server: " .. ms(waitEnd - filesEnd))
    end
    table.insert(lines, (L.lastPicture and "  reading every addon's saved settings: "
      or "  waiting for the server, and reading every addon's saved settings: ") .. ms(L.filesDone - waitEnd))
    if last.kb and L.filesDoneKb then
      table.insert(lines, "  memory for these addons and all saved settings: " .. string.sub(kb(last.kb, L.filesDoneKb), 3))
    end
  else
    table.insert(lines, "  the addons after it in the alphabet, the server and all saved settings together: "
      .. ms(L.filesDone - last.t) .. kb(last.kb, L.filesDoneKb))
  end
  local slowest = {}
  for i, gap in ipairs(L.gaps) do
    slowest[i] = gap
  end
  table.sort(slowest, function(a, b) return a.wait > b.wait end)
  if #slowest > 0 then
    table.insert(lines, "Slowest spots after the kit (the name usually carries the addon's):")
    for i = 1, math.min(10, #slowest) do
      local gap = slowest[i]
      table.insert(lines, "  " .. ms(gap.wait) .. (gap.after and " before " .. gap.after .. " (after " .. gap.before .. ")"
        or " in " .. gap.before))
    end
  end
end

function L.Lines()
  local lines = { "Addon load times (clock: " .. L.clock .. ")" }
  if L.clock == "none" then
    table.insert(lines, "no clock in this client, nothing measured")
    return lines
  end
  if L.reloaded then
    table.insert(lines, "(The game kept everything from before this Reload UI or change of character. "
      .. "Memory and the slow spots only show after a restart of the game.)")
  end
  kitLines(lines)
  restLines(lines)
  for _, event in ipairs({ "VARIABLES_LOADED", "LOADING_END" }) do
    local e = L.events[event]
    if e and e.first and e.last then
      table.insert(lines, "The kit's own work at " .. event .. ": " .. ms(e.last - e.first))
    end
  end
  if L.ready then
    table.insert(lines, "From the kit's first file to the end of the loading screen: " .. ms(L.ready - L.start)
      .. " (with the game's own loading)")
  end
  table.insert(lines, "Addon folders before \"CherrysKit\" in the alphabet load before the timer starts. They are not in here.")
  return lines
end

local function chat(text)
  if DEFAULT_CHAT_FRAME then
    DEFAULT_CHAT_FRAME:AddMessage(text)
  end
end

function L.Print()
  for _, line in ipairs(L.Lines()) do
    chat(line)
  end
end

-- /ckload probe: what this client allows, for Cherry to check.
function L.ProbeLines()
  return {
    "LoadTimes probe " .. L.version,
    "clock: " .. L.clock .. ", memory: " .. tostring(L.filesDoneKb ~= nil),
    "watching globals worked: " .. tostring(L.watched == true and L.globals > 0) .. ", new globals: " .. L.globals
      .. ", waits over " .. ms(L.GAP) .. ": " .. #L.gaps,
    "saved settings seen: " .. tostring(L.settings),
    "kit marks: " .. #L.marks .. ", pictures of the loading screen: " .. L.pictures .. ", shortest: "
      .. (L.shortest and ms(L.shortest) or "unknown"),
    "time for measuring: " .. ms(L.own),
    "after Reload UI: " .. tostring(L.reloaded),
  }
end

function L.Probe()
  for _, line in ipairs(L.ProbeLines()) do
    chat("probe " .. line)
  end
end

function L.Slash(a, b)
  -- RoM passes (editBox, msg); WoW passes (msg, editBox).
  local msg = type(a) == "string" and a or (type(b) == "string" and b or "")
  if CherrysKit and CherrysKit.IsEnabled and not CherrysKit.IsEnabled("CherrysLoadTimes") then
    chat("Cherry's Addon LoadTimes is turned off in the Cherry's Kit window (/ck).")
    return
  end
  if string.lower(string.match(msg, "^%s*(%S*)") or "") == "probe" then
    L.Probe()
  else
    L.Print()
  end
end

SLASH_CherrysKitLoad1 = "/ckload"
SLASH_CherrysKitLoad2 = "/loadtimes"
SlashCmdList = SlashCmdList or {}
SlashCmdList["CherrysKitLoad"] = L.Slash

-- The hub loads after this folder, so the row is added once everything is loaded.
function L.RegisterWithHub()
  if CherrysKit and CherrysKit.Register and not L.registered then
    L.registered = true
    CherrysKit.Register({
      folder = "CherrysLoadTimes",
      title = "Cherry's Addon LoadTimes",
      version = L.version,
      installed = function()
        return true
      end,
      open = function()
        L.Print()
        return true
      end,
    })
  end
end

L.Watch()
