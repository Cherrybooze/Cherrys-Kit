-- ZShop: opens the item shop in your normal web browser (or the game's own shop window), and can open
-- it straight on the daily loyalty reward page or the item depot.
-- By Pyrr and Cherry. Cherry's Kit version: no pylib needed, daily loyalty reward button.
--
-- How it works: when you press the item shop button the game sends the shop link (WEBFRAM_URL).
-- ZShop takes that event away from the game's web frame (WebXX), changes the page part of the link
-- if you asked for another page, then opens it. The link carries your login for the shop, so ZShop
-- never prints it, never saves it and never sends it anywhere else.
--
-- The game can't see inside the shop page, so pressing Collect on the daily page stays your click.
--
-- On Steam the client hands every shop link to Steam's own browser and sends no WEBFRAM_URL, unless the player
-- turned Steam's overlay off. GC_OpenWebRadio has no such check and always uses the normal browser, and it fills in
-- the same [$...] placeholders itself. So the daily button gives it a page with placeholders, and the login never
-- reaches Lua. Everything else on Steam stays in Steam's browser. All of this was read from Client.exe.

ZShop = ZShop or {}
local me = ZShop

me.version = "1.2.0-ck7"
me.BASE_PATH = (CherrysKit_Paths and CherrysKit_Paths.ZShop) or "Interface/AddOns/ZShop/"
me.DAILY_LEVEL = 100

me.PAGES = {
  home = "",
  daily = "/dailies/display/5",
  depot = "/depotitems",
}

-- Defaults; config.lua next to this file overrides them (as in the original ZShop).
--   browser: true = your web browser, false = the game's shop window, "shift" = web browser while
--            Shift is held, "copy" = copy the link to the clipboard instead of opening anything
--   link:    "home", "daily" or "depot": the page every shop button press opens
--   open:    seconds the game keeps checking for bought items after the shop opens
--   shop_host: the shop's address, for Steam's daily button when the guess below is wrong
me.DEFAULTS = { browser = true, link = "home", open = 300 }

-- What config.lua doesn't say, or no longer says, is as in DEFAULTS.
local function useConfig(data)
  me.config = {}
  for _, values in ipairs({ me.DEFAULTS, data }) do
    for k, v in pairs(values) do
      me.config[k] = v
    end
  end
  if type(me.config.link) == "string" and string.find(me.config.link, "%%") then
    me.config.link = "home" -- old ZShop pattern ("%1?%2")
  end
  me.fileBrowser = me.config.browser
end
useConfig({})

-- The parts of a shop link after the page, as Steam's log shows them: sas is the session, c the language, pid the
-- character and sid the server.
me.STEAM_QUERY = "?sas=[$SESSIONID]&c=[$LANGUAGE]&shopType=ingame&pid=[$ROLEDBID]&sid=[$WORLDID]"
me.SHOP_EU = "https://eu-shop-runesofmagic.gameforge.com"
me.SHOP_US = "https://us-shop-runesofmagic.gameforge.com"
me.US_LANGUAGES = { ENUS = true, ESUS = true, LA = true }

-- The game keeps variables over a change of character: without this, one character's probe is saved for all that follow.
ZShop_Probe = nil
if SaveVariablesPerCharacter then
  SaveVariablesPerCharacter("ZShop_Probe")
end

me.events = me.events or {}   -- event -> times seen (probe)
me.pending = nil               -- { page = "daily", left = seconds } for the next shop link
me.dailyOnShow = nil           -- seconds left to show a linked daily page in the native window
me.waitTimer = nil             -- seconds until "click the shop button" hint
-- me.bagTimer: seconds left of SetOnTimeWebBagRequest(1). Not reset here: the client goes on asking the server through
-- Reload UI and a change of character, until it's told to stop or the game closes.
me.lastLink = nil              -- shape of the last link (host/path and parameter names, no values)

local function chat(text)
  if DEFAULT_CHAT_FRAME then
    DEFAULT_CHAT_FRAME:AddMessage("|cffffaa00ZShop:|r " .. text)
  end
end
me.Print = chat

function me.IsOn()
  return not (CherrysKit and CherrysKit.IsEnabled and not CherrysKit.IsEnabled("ZShop"))
end

-- Whether this character is high enough, and its level: nil until the game has made its figure.
function me.CanDaily()
  local level = UnitLevel and UnitLevel("player")
  return type(level) == "number" and level >= me.DAILY_LEVEL, level
end

---------------------------------------------------------------------------
-- Links
---------------------------------------------------------------------------

local function shape(link)
  local base, query = string.match(link, "^(.-)%?(.*)$")
  base = base or link
  local names = {}
  for name in string.gmatch(query or "", "([^&=]+)=[^&]*") do
    names[#names + 1] = name
  end
  return string.gsub(base, "^https?://", "") .. " ?" .. table.concat(names, ",")
end

-- The shop link with its page swapped: everything before "?" is the page, the rest is the login.
function me.Rewrite(link, page)
  local path = me.PAGES[page or "home"]
  if not path or path == "" then
    return link
  end
  local base, query = string.match(link, "^(.-)%?(.*)$")
  if not base then
    return link
  end
  local host = string.match(base, "^(https?://[^/]+)") or base
  return host .. path .. "?" .. query
end

local useBrowser = false

local function succeeded(fn, ...)
  if type(fn) ~= "function" then return false end
  local ok, value = pcall(fn, ...)
  return ok and value ~= false and value ~= 0
end

local function markDaily()
  if me.Button and me.Button.MarkClaimed then me.Button.MarkClaimed() end
end

function me.OnSteam()
  return CherrysKit and CherrysKit.IsSteam and CherrysKit.IsSteam() or false
end

-- The shop's address for Steam's links: yours in config.lua, the one a shop link last came from (only the address
-- is kept, and it holds no login), or the guess from the client's language.
function me.ShopHost()
  local pattern = "^https://[%w%-]+%-shop%-runesofmagic%.gameforge%.com$"
  if type(me.config.shop_host) == "string" and string.match(me.config.shop_host, "^https://[%w%-%.]+$") then
    return me.config.shop_host
  end
  local saved = type(ZShop_Settings) == "table" and ZShop_Settings.shopHost
  if type(saved) == "string" and string.match(saved, pattern) then
    return saved
  end
  local ok, language = false, nil
  if type(GetLanguage) == "function" then
    ok, language = pcall(GetLanguage)
  end
  if ok and type(language) == "string" and me.US_LANGUAGES[string.upper(language)] then
    return me.SHOP_US
  end
  return me.SHOP_EU
end

function me.SteamLink(page)
  return me.ShopHost() .. (me.PAGES[page] or "") .. me.STEAM_QUERY
end

-- Steam's way to a page. True when the page was handed over.
function me.OpenOnSteam(page)
  if page == "daily" then
    -- Elsewhere the client itself lets the second of two quick clicks pass; here each one would open a page.
    local now = type(GetTime) == "function" and GetTime() or nil
    if now and me.steamOpened and now >= me.steamOpened and now - me.steamOpened < 2 then
      return true
    end
    me.steamOpened = now
    if not succeeded(GC_OpenWebRadio, me.SteamLink("daily")) then
      chat("could not open the shop in your web browser.")
      return false
    end
    if succeeded(SetOnTimeWebBagRequest, 1) then
      me.bagTimer = tonumber(me.config.open) or 300
    end
    markDaily()
    return true
  end
  -- OpenTopupPage takes any page and goes to Steam's browser like the shop button
  if page == "depot" and succeeded(OpenTopupPage, me.SteamLink("depot")) then
    return true
  end
  me.opener = me.PressShopButton()
  if not me.opener then
    chat("this client gives addons no way to open the shop. Press the item shop button.")
  end
  return me.opener ~= nil
end

function me.OnShopLink(link)
  useBrowser = true -- no window for a link that isn't used
  if type(link) ~= "string" or not string.match(link, "^https?://[^/%s%?#]+[^%s]*$")
    or string.find(link, "%c") then
    chat("the game sent a shop link that can't be opened.")
    return false
  end
  me.lastLink = shape(link)
  local host = string.match(link, "^(https://[%w%-]+%-shop%-runesofmagic%.gameforge%.com)[/?]")
  if host and type(ZShop_Settings) == "table" then
    ZShop_Settings.shopHost = host
  end
  me.waitTimer = nil
  me.dailyOnShow = nil
  local conf = me.config
  local page = conf.link
  if me.pending then
    page = me.pending.page
    me.pending = nil
  end
  link = me.Rewrite(link, page)
  local path, query = string.match(link, "^https?://[^/]+([^?]*)%?(.+)$")
  local daily = page == "daily" and path == me.PAGES.daily and query ~= nil
  if page == "daily" and not daily then
    chat("this shop link has no login in it, so it can't open the daily page.")
    return false
  end

  useBrowser = false
  if conf.browser == true then
    useBrowser = true
  elseif conf.browser == "shift" then
    useBrowser = IsShiftKeyDown and IsShiftKeyDown() and true or false
  elseif conf.browser == "copy" then
    useBrowser = true
    if succeeded(Chat_CopyToClipboard, link) then
      chat("shop link copied. Paste it in your web browser (it holds your shop login, don't share it).")
      return true -- copying a link is not opening the daily page
    end
    chat("could not copy the shop link.")
    return false
  end
  if useBrowser then
    if not succeeded(GC_OpenWebRadio, link) then
      chat("could not open the shop in your web browser.")
      return false
    end
    if succeeded(SetOnTimeWebBagRequest, 1) then
      me.bagTimer = tonumber(conf.open) or 300
    end
    if daily then markDaily() end
  elseif MallWeb then
    local ok = pcall(function() MallWeb.link = link end)
    if not ok then return false end
    me.dailyOnShow = daily and 60 or nil
  else
    chat("the game's shop window is unavailable.")
    return false
  end
  return true
end

function me.OnShopShow()
  if not useBrowser then
    local daily = me.dailyOnShow
    me.dailyOnShow = nil
    if MoneyWebFrame and succeeded(MoneyWebFrame.Show, MoneyWebFrame) then
      if daily then markDaily() end
    end
  end
end

-- Functions the game's shop buttons may use, tried in order (the probe lists which exist).
me.OPENERS = {
  { "OnClick_MinimapStoreButton", { "MinimapFrameStoreButton", "MinimapStoreButton" } },
  { "ItemMallButton_OnClick", { "ItemMallButton" } },
}

function me.PressShopButton()
  for _, opener in ipairs(me.OPENERS) do
    local fn = _G[opener[1]]
    if type(fn) == "function" then
      local button
      for _, name in ipairs(opener[2]) do
        button = button or _G[name]
      end
      local saved = this
      this = button
      local ok, result = pcall(fn, button)
      this = saved
      if ok and result ~= false and result ~= 0 then
        return opener[1]
      end
    end
  end
  return nil
end

-- Opens the shop on page ("daily", "depot" or "home").
function me.Open(page)
  if not me.IsOn() then
    chat("turned off in the Cherry's Kit window (/ck).")
    return
  end
  if page == "daily" then
    local ok, level = me.CanDaily()
    if not ok then
      chat("the daily loyalty reward needs a level " .. me.DAILY_LEVEL .. " character (this one is " .. (level or "?") .. ").")
      return
    end
  end
  if me.OnSteam() then
    me.pending, me.dailyOnShow, me.waitTimer = nil, nil, nil
    me.OpenOnSteam(page)
    return
  end
  me.pending = { page = page, left = 60 }
  me.dailyOnShow = nil
  me.opener = me.PressShopButton()
  -- The link comes a second and a half after the server's answer, and the client waits up to 15 seconds for that.
  me.waitTimer = me.opener and 5 or 0
end

---------------------------------------------------------------------------
-- Events and timers (frame ZShopEvents in ZShop.xml)
---------------------------------------------------------------------------

-- Takes the shop link away from the game's web frame. Safe to run again (Reload UI, VARIABLES_LOADED).
function me.Take()
  if not me.IsOn() or not me.frame then
    return
  end
  if WebXX then
    pcall(WebXX.UnregisterEvent, WebXX, "WEBFRAM_URL")
    pcall(WebXX.UnregisterEvent, WebXX, "WEBFRAM_SHOW")
  end
  pcall(me.frame.RegisterEvent, me.frame, "WEBFRAM_URL")
  pcall(me.frame.RegisterEvent, me.frame, "WEBFRAM_SHOW")
end

function me.OnLoad(frame)
  me.frame = frame
  frame:RegisterEvent("VARIABLES_LOADED")
  frame:RegisterEvent("LOADING_END")
  me.LoadConfig(true)
  me.Take()
end

function me.OnEvent(event, arg1)
  me.events[event] = (me.events[event] or 0) + 1
  -- At login the character's name and level are often still unknown when its saved data come. They're there once the
  -- loading screen is over.
  if event == "VARIABLES_LOADED" or event == "LOADING_END" then
    me.Take()
    me.UseChosenBrowser()
    if me.Button and me.Button.Place then
      if me.Button.InitializePosition then me.Button.InitializePosition() end
      me.Button.Place()
      me.Button.Refresh()
    end
    me.UpdateWindow()
  elseif not me.IsOn() then
    return
  elseif event == "WEBFRAM_URL" then
    me.OnShopLink(arg1)
  elseif event == "WEBFRAM_SHOW" then
    me.OnShopShow()
  end
end

function me.OnUpdate(elapsed)
  elapsed = tonumber(elapsed) or 0
  if me.Button and me.Button.OnUpdate then
    me.Button.OnUpdate(elapsed)
  end
  if me.bagTimer then
    me.bagTimer = me.bagTimer - elapsed
    if me.bagTimer <= 0 then
      me.bagTimer = nil
      if SetOnTimeWebBagRequest then
        SetOnTimeWebBagRequest(0)
      end
    end
  end
  if me.pending then
    me.pending.left = me.pending.left - elapsed
    if me.pending.left <= 0 then
      me.pending = nil
    end
  end
  if me.dailyOnShow then
    me.dailyOnShow = me.dailyOnShow - elapsed
    if me.dailyOnShow <= 0 then me.dailyOnShow = nil end
  end
  if me.waitTimer then
    me.waitTimer = me.waitTimer - elapsed
    if me.waitTimer <= 0 then
      me.waitTimer = nil
      if me.pending then
        chat((me.opener and "no answer from the shop yet. If nothing opens, press the item shop button;"
          or "press the item shop button now;") .. " it opens on the " .. me.pending.page .. " page (for the next minute).")
      end
    end
  end
end

---------------------------------------------------------------------------
-- config.lua
---------------------------------------------------------------------------

function me.LoadConfig(quiet)
  local fn = loadfile and loadfile(me.BASE_PATH .. "config.lua")
  if not fn then
    if not quiet then
      chat("could not load config.lua.")
    end
    return
  end
  local ok, data = pcall(fn)
  if not ok or type(data) ~= "table" then
    chat("could not load config.lua: " .. tostring(data))
    return
  end
  useConfig(data)
  me.UseChosenBrowser()
  if not quiet then
    chat("config loaded.")
    me.UpdateWindow()
  end
end

-- How the shop opens, as the window's button and the chat say it
me.WAYS = {
  [true] = { "Opens in: web browser", "shop opens in your |cff00ff00web browser|r." },
  [false] = { "Opens in: game window", "shop opens in the |cffffff00game's window|r." },
  shift = { "Opens in: game (Shift: browser)",
    "shop opens in the |cffffff00game's window|r, or in your |cff00ff00web browser|r while Shift is held." },
  copy = { "Copies the shop link", "the item shop button copies the shop's link." },
}

function me.Way()
  return me.WAYS[me.config.browser] or me.WAYS[false]
end

-- The choice made in the window or with /zshop browser, as long as config.lua says what it said then
function me.UseChosenBrowser()
  local chosen = me.Button and me.Button.ChosenBrowser and me.Button.ChosenBrowser(me.fileBrowser)
  if chosen == nil then
    chosen = me.fileBrowser
  end
  me.config.browser = chosen
end

function me.SetBrowser(value)
  me.config.browser = value
  me.Button.ChooseBrowser(value, me.fileBrowser)
  chat(me.Way()[2])
  if me.OnSteam() then
    chat("on Steam this only counts with Steam's overlay turned off. With it on, the shop opens in Steam's browser and the daily page in your normal one.")
  end
  me.UpdateWindow()
end

-- The next way to open the shop: browser, game window, and config.lua's "shift" or "copy" if it has one of them
function me.NextBrowser()
  local now, own = me.config.browser, me.fileBrowser
  if now == true then
    me.SetBrowser(false)
  elseif now == false and (own == "shift" or own == "copy") then
    me.SetBrowser(own)
  else
    me.SetBrowser(true)
  end
end

---------------------------------------------------------------------------
-- Window (ZShopFrame in ZShop.xml)
---------------------------------------------------------------------------

function me.UpdateWindow()
  local frame = _G["ZShopFrame"]
  if not frame or not frame:IsVisible() then
    return
  end
  local B = me.Button
  ZShopFrameStatus:SetText((B and B.StatusText) and B.StatusText() or "")
  ZShopFrameBrowser:SetText(me.Way()[1])
  if B and B.Get then
    ZShopFrameShowButton:SetChecked(B.Get("show") and true or false)
    ZShopFrameLockButton:SetChecked(B.Get("lock") and true or false)
  end
end

function me.Toggle()
  local frame = _G["ZShopFrame"]
  if not frame then
    chat("the window didn't load. Type /zshop probe and send the result.")
    return
  end
  if frame:IsVisible() then
    frame:Hide()
  else
    frame:Show()
    me.UpdateWindow()
  end
end

---------------------------------------------------------------------------
-- /zshop probe: what this client offers. Saved per character; never holds the shop login.
---------------------------------------------------------------------------

local function kind(name)
  local v = _G[name]
  return v == nil and "-" or type(v)
end

function me.Probe()
  local lines = {}
  local function add(text)
    lines[#lines + 1] = text
    chat("|cffffd100probe|r " .. text)
  end
  add("version " .. me.version .. ", kit on " .. tostring(me.IsOn()) .. ", level " .. tostring(UnitLevel and UnitLevel("player"))
    .. "; config browser " .. tostring(me.config.browser) .. ", link " .. tostring(me.config.link) .. ", open " .. tostring(me.config.open))
  local seen = {}
  for event, n in pairs(me.events) do
    seen[#seen + 1] = event .. "=" .. n
  end
  table.sort(seen)
  add("events seen " .. table.concat(seen, " ") .. "; last link " .. tostring(me.lastLink) .. "; opener used " .. tostring(me.opener))
  add("client " .. (me.OnSteam() and "Steam" or "not Steam") .. ", shop address " .. me.ShopHost())
  local names = { "WebXX", "MallWeb", "MoneyWebFrame", "GC_OpenWebRadio", "OpenTopupPage", "SetOnTimeWebBagRequest", "OnClick_MinimapStoreButton",
    "MinimapFrameStoreButton", "MinimapStoreButton", "ItemMallButton_OnClick", "ItemMallButton", "ItemMallFrame", "ItemMallFrame_Open",
    "GetItemMallLink", "GetItemMallInfo", "GetNumItemMallItems", "CIMF_OpenMall2", "LuaFunc_WebBrowserFrame_LoadUrl", "LuaFunc_WebBrowserFrame_GetItemsList" }
  local parts = {}
  for _, name in ipairs(names) do
    parts[#parts + 1] = name .. "=" .. kind(name)
  end
  add(table.concat(parts, " "))
  -- Item shop chest (for Global Bank): what the first entries of GetItemMallLink return.
  if type(GetItemMallLink) == "function" then
    local items = {}
    for i = 1, 5 do
      local ok, a, b, c = pcall(GetItemMallLink, i)
      local name = type(a) == "string" and string.match(a, "%[(.-)%]")
      items[#items + 1] = i .. ":" .. (ok and (type(a) .. (name and ("[" .. name .. "]") or "") .. "," .. type(b) .. "," .. type(c)) or "error")
    end
    add("GetItemMallLink (open the item shop chest on your backpack first) " .. table.concat(items, " "))
  end
  local B = me.Button or {}
  local button = _G["ZShopDailyButton"]
  add("daily button: " .. (button and "loaded" or "MISSING") .. ", shown " .. tostring(button and button:IsVisible())
    .. ", state " .. tostring(B.State and B.State()) .. ", clock " .. tostring(B.clockSource or "unchecked") .. ", claimed stamp " .. tostring(type(ZShop_Char) == "table" and ZShop_Char.claimed)
    .. ", RegisterForClicks " .. tostring(button and button.RegisterForClicks ~= nil) .. ", StartMoving " .. tostring(button and button.StartMoving ~= nil)
    .. ", last mouse key " .. tostring(B.lastKey) .. " (right-click the button, then /zshop probe again: want RBUTTON or RightButton)")
  local found = {}
  for name in pairs(_G) do
    if type(name) == "string" and (string.find(name, "Mall") or string.find(name, "Depot") or string.find(name, "WebBag")
        or string.find(name, "Store") or string.find(name, "Shop")) then
      found[#found + 1] = name
    end
  end
  table.sort(found)
  add("globals (" .. #found .. "): " .. table.concat(found, " ", 1, math.min(#found, 120)))
  ZShop_Probe = lines
  add("saved in this character's save file (Documents\\Runes of Magic\\<name>\\SaveVariables.lua after logout).")
end

---------------------------------------------------------------------------
-- /zshop
---------------------------------------------------------------------------

function me.Help()
  chat("commands:")
  chat(" /zshop  opens the ZShop window")
  chat(" /zshop daily  opens the daily loyalty reward page (level " .. me.DAILY_LEVEL .. ")")
  chat(" /zshop depot  opens your item depot")
  chat(" /zshop unmark  clears today's daily-page opened mark on this character")
  chat(" /zshop button  shows or hides the daily reward button")
  chat(" /zshop browser  web browser or game window; the choice is kept")
  chat(" /zshop config  reloads config.lua")
  chat(" /zshop probe  checks what this client offers")
end

function me.Command(msg)
  msg = string.lower(tostring(msg or ""))
  if string.find(msg, "probe") then
    me.Probe()
  elseif string.find(msg, "help") then
    me.Help()
  elseif not me.IsOn() then
    chat("turned off in the Cherry's Kit window (/ck).")
  elseif string.find(msg, "daily") then
    me.Open("daily")
  elseif string.find(msg, "depot") then
    me.Open("depot")
  elseif string.find(msg, "unmark") then
    me.Button.Unmark()
  elseif string.find(msg, "button") then
    me.Button.SetShown(not me.Button.Get("show"))
  elseif string.find(msg, "browser") then
    me.NextBrowser()
  elseif string.find(msg, "config") then
    me.LoadConfig()
    me.Take()
  elseif string.find(msg, "shop") then
    me.Open("home")
  else
    me.Toggle()
  end
end

SlashCmdList = SlashCmdList or {}
SLASH_ZSHOP1 = "/zshop"
SlashCmdList["ZSHOP"] = function(editBox, msg)
  me.Command((type(editBox) == "string" and editBox) or msg)
end

if CherrysKit and CherrysKit.Register then
  CherrysKit.Register({
    folder = "ZShop",
    title = "ZShop",
    version = me.version,
    installed = function()
      return true
    end,
    open = function()
      me.Toggle()
      return true
    end,
  })
end
