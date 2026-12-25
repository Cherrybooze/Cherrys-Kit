"""A stand-in for the game's auction house, for the Advanced AuctionHouse tests (Lua 5.1).

It follows the rules of the game's own client and server, because the addon has to live with them:

* After a search the client makes a pause of 4 seconds, after a next page one of 6. During it a next
  page is refused with a message, but a search is dropped without a word. AUCTION_SEARCH_RESULT
  fires when that pause is over, whether an answer has come or not.
* The server makes a pause of 2 seconds after an answer. During it, and while it still works on a
  search, a search is dropped as silently, and a next page is answered with an empty result that
  wipes the client's list.
* The client keeps the last search's list until the first page of a new answer comes.
  AUCTION_BROWSE_UPDATE fires when every announced auction of a page has arrived, for an empty
  result, for a next page when there is none, and when this player has bought something.
* An auction that is sold leaves the client's list without an event; the others keep their places.
  Next pages leave out what was sold in the meantime.
* A minimum and a maximum level are put in order, with -1 for "none".
* The lists of own bids and sales are plain lists: later entries move up when one goes.
* Price histories are answered in order, with an event that does not say for which item.
* Closing the window ends the session on the server, and what it was working on is not answered any
  more. AUCTION_CLOSE fires only when it is the server that closes (closeHouse). AUCTION_OPEN starts
  a new session with empty lists.

Tests change things with sell(), outbid() and the settings at the top, and let time pass with
tick(). Everything asked of the game is noted in `requests`.

CLIENT is the auction house alone; HOUSE adds what the whole addon needs around it (its windows,
the player's bag, sell slot and purse, the game's questions), and start() loads the addon into it.
"""
from pathlib import Path

KIT = Path(__file__).resolve().parents[1] / 'Interface/AddOns/CherrysKit'
ADDON = KIT / 'AdvancedAuctionHouse'

CLIENT = r'''
now, latency, searchTime = 1000, .2, .3
serverSilent = false  -- the server drops everything
lastPage = nil        -- the server does not answer a next page after this one
SERVER_LIMIT = 1000
me = "Me"
auctions, requests, warnings, purchases, failures = {}, {}, {}, {}, 0
bids, sales, cancelled, bidPurchases = {}, {}, {}, {}
histories, shownHistory = {}, {}
sellSlot, sellMoneyType = nil, 0 -- the item in the sell slot; 1 gold or 2 diamonds are being sold

function GetTime() return now end

local mail, sequence = {}, 0 -- what is on its way between client and server, soonest first
local function later(delay, f)
  sequence = sequence + 1
  local at, place = now + delay, #mail + 1
  while place > 1 and mail[place - 1].at > at do place = place - 1 end
  table.insert(mail, place, { at = at, f = f })
end

function fire(event, a, b, c)
  arg1, arg2, arg3 = a, b, c
  if AAH.Events[event] then AAH.Events[event](eventFrame) end
end
local function warn(text) warnings[#warnings + 1] = text end

-- the client's list of a search
client = { wait = 0, list = {}, total = 0, nextCount = 0, last = 0, size = 0, count = 0 }
server = { list = {}, sent = 0, readyAt = 0, searching = false, open = true, session = 1 }

local function clearList()
  client.list, client.total, client.nextCount, client.last = {}, 0, 0, 0
end
local function onHeader(total, count, first)
  if first < 50 then
    clearList()
    client.total, client.nextCount = total, total
  end
  client.nextCount = client.nextCount - count
  client.size, client.count = count, 0
  if total == 0 then
    warn("SYS_AC_SEARCH_EMPTY")
    fire("AUCTION_BROWSE_UPDATE")
  end
end
local function onAuction(place, auction)
  if auction.unknown then return end -- an item this client does not have
  client.list[place] = auction
  client.last, client.count = place, client.count + 1
  if client.count >= client.size then fire("AUCTION_BROWSE_UPDATE") end
end
local function placeOf(auction)
  for place, other in pairs(client.list) do
    if other == auction then return place end
  end
end

local function sendPage(first)
  local total = #server.list
  local count = math.min(50, total - first)
  server.readyAt, server.sent = now + 2, first + count
  later(latency, function() onHeader(total, count, first) end)
  for place = first, first + count - 1 do
    local auction = server.list[place + 1]
    if first == 0 or not auction.sold then
      later(latency, function() onAuction(place, auction) end)
    end
  end
end

local function find(request)
  local low, high = request.low or 0, request.high or 0
  if low == 0 then low = -1 end
  if high == 0 or high > 100 then high = -1 end
  low, high = math.min(low, high), math.max(low, high)
  local found = {}
  for i, a in ipairs(auctions) do
    if not a.sold and (not request.cat or a.cat == request.cat) and (low == -1 or a.level >= low)
      and (high == -1 or a.level <= high) and string.find(a.name, request.name or "", 1, true) then
      found[#found + 1] = a
      a.order = i
    end
  end
  table.sort(found, function(a, b)
    if a.rarity ~= b.rarity then return a.rarity > b.rarity end
    if a.level ~= b.level then return a.level > b.level end
    return a.order < b.order
  end)
  for i = #found, SERVER_LIMIT + 1, -1 do found[i] = nil end
  return found
end

function AuctionBrowseSearchItem(name, low, high, rarity, money, rune, usable, cat1, cat2, cat3)
  local request = { kind = "search", at = now, name = name, low = low, high = high, cat = cat1, cat2 = cat2, cat3 = cat3 }
  requests[#requests + 1] = request
  if client.wait > .01 then request.dropped = "game"; return end
  client.wait = 4
  later(latency, function()
    if serverSilent or not server.open or server.searching or now < server.readyAt then request.dropped = "server"; return end
    server.searching = true
    local session = server.session
    later(searchTime, function()
      if server.session ~= session then return end
      server.searching = false
      server.list = find(request)
      sendPage(0)
    end)
  end)
end

function AuctionBrowseNextPage(page)
  local request = { kind = "page", at = now, page = page }
  requests[#requests + 1] = request
  if client.wait > .01 then
    request.dropped = "game"
    warn("SYS_AUCTION_WAIT_NEXT")
    return false
  end
  if client.nextCount <= 0 then
    fire("AUCTION_BROWSE_UPDATE")
    return true
  end
  client.wait = 6
  later(latency, function()
    if serverSilent or not server.open or lastPage and page > lastPage then return end
    if server.searching or now < server.readyAt then
      request.dropped = "server"
      later(latency, function() onHeader(0, 0, 0) end)
    else
      sendPage(server.sent)
    end
  end)
  return true
end

function GetAuctionBrowseMaxItems() return client.total end
function GetAuctionBrowseMaxPages() return math.floor((client.last + client.nextCount) / 50) + 1 end
function GetAuctionBrowseItemInfo(page, index)
  local place = (page - 1) * 50 + index - 1
  local a = client.list[place]
  if a then
    return place, a.name, a.count, a.rarity, "icon", a.level, a.left, a.seller, a.buyer == me, a.money, a.price, a.buyout
  end
end
function itemLink(item, name) return "item:" .. item end
function GetAuctionBrowseItemLink(place)
  local a = client.list[place]
  return a and itemLink(a.item, a.name)
end

-- An auction ends: bought by somebody, or cancelled (no buyer).
function sell(auction, buyer)
  auction.sold = true
  later(latency, function()
    local searched
    for _, other in ipairs(server.list) do searched = searched or other == auction end
    if searched then
      client.total = client.total - 1
      local place = placeOf(auction)
      if place then
        client.list[place] = nil
        client.last = 0
        for other in pairs(client.list) do
          if other < place and other > client.last then client.last = other end
        end
        if buyer == me then fire("AUCTION_BROWSE_UPDATE") end
      else
        client.nextCount = client.nextCount - 1
      end
    end
  end)
end
function outbid(auction, price, buyer)
  auction.price, auction.buyer = price, buyer
  later(latency, function()
    local place = placeOf(auction)
    if place then fire("AUCTION_BORWSE_PRICE_UPDATE", place, price, buyer == me) end
  end)
end
function AuctionBrowseBuyItem(place, price, password)
  local auction = client.list[place]
  if not auction then return end
  price = math.min(price or auction.buyout, auction.buyout > 0 and auction.buyout or 1e9)
  if price ~= auction.buyout and price < math.floor(auction.price * 1.05) then
    warn("SYS_AC_BID_PERICES_TO_LOW")
    return
  end
  later(latency, function()
    if auction.sold then
      failures = failures + 1
    else
      purchases[#purchases + 1] = { auction = auction, price = price, password = password }
      if price == auction.buyout then sell(auction, me) else outbid(auction, price, me) end
    end
  end)
end

-- own bids and sales
function GetAuctionNumBidItems() return #bids end
function GetAuctionBidItemInfo(i)
  local a = bids[i]
  if a then return a.name, a.count, a.rarity, "icon", a.level, a.left, a.seller, a.buyer == me, a.money, a.price, a.buyout end
end
function AuctionBidBuyItem(i, price, password)
  bidPurchases[#bidPurchases + 1] = { auction = bids[i], price = price, password = password }
end
function GetAuctionNumSellItems() return #sales end
function GetAuctionSellItemInfo(i)
  local a = sales[i]
  if a then return a.name, a.count, a.rarity, "icon", a.level, a.left, a.bidder or "", a.money, a.price, a.buyout end
end
function AuctionCancelSell(i) cancelled[#cancelled + 1] = sales[i] end

-- price histories
local function askHistory(name)
  requests[#requests + 1] = { kind = "history", at = now, name = name }
  later(2 * latency, function()
    shownHistory = histories[name] or {}
    fire(#shownHistory > 0 and "AUCTION_HISTORY_SHOW" or "AUCTION_HISTORY_HIDE")
  end)
end
function AuctionBrowseHistoryRequest(place)
  local auction = client.list[place]
  if auction then askHistory(auction.name) end
end
function AuctionItemHistoryRequest()
  if sellSlot then askHistory(sellSlot.name)
  elseif sellMoneyType > 0 then askHistory(sellMoneyType == 1 and "gold" or "diamonds") end
end
function GetAuctionHistoryItemNums() return #shownHistory end
function GetAuctionHistoryItemInfo(i)
  local h = shownHistory[i]
  if h then return h.name, h.count, h.rarity or 1, "icon", "Seller", "Buyer", "copper", h.price, 12, h.day or i, 10, 30 end
end

-- The addon closes the auction house, or the server does (nothing asked for ten minutes); the player
-- opens it.
function AuctionClose()
  server.open, server.list, server.readyAt, server.searching = false, {}, 0, false
  server.session = server.session + 1
end
function closeHouse()
  AuctionClose()
  clearList()
  fire("AUCTION_CLOSE")
end
function openHouse()
  clearList()
  server.open = true
  fire("AUCTION_OPEN")
end

function searchPageShown() return true end
function tick(seconds)
  seconds = seconds or .5
  now = now + seconds
  while mail[1] and mail[1].at <= now + 1e-6 do table.remove(mail, 1).f() end
  if client.wait > .001 then
    client.wait = client.wait - seconds
    if client.wait < .001 then
      client.wait = 0
      fire("AUCTION_SEARCH_RESULT")
    end
  end
  if searchPageShown() then AAH.Browse.Frame_OnUpdate(nil, seconds) end
end
function ticks(seconds)
  for i = 1, seconds * 2 do tick() end
end
function requestsOf(kind)
  local found = {}
  for _, r in ipairs(requests) do if r.kind == kind then found[#found + 1] = r end end
  return found
end
'''

HOUSE = r'''
-- Every AAH_ frame exists, as a widget that keeps what it is told.
local SAVED = { AAH_SavedSettings = 1, AAH_SavedSearch = 1, AAH_LastSellPrice = 1, AAH_SavedHistoryTable = 1,
  AAH_BroadOutbox = 1, AAH_KitHooks = 1 }
local Widget = {}
Widget.__index = Widget
function widget(name)
  local w = setmetatable({ name = name, shown = true, enabled = true, value = 0, width = 100, height = 20 }, Widget)
  _G[name] = w
  local box = string.match(name, "^(AAH_.*)Gold$") or string.match(name, "^(AAH_.*)Account$") -- see AAH_Templates.xml
  if box then w.OnTextChanged = function() AAH.MoneyFrame.OnTextChanged(_G[box]) end end
  return w
end
function getglobal(name) return _G[name] end
setmetatable(_G, { __index = function(_, name)
  if type(name) == "string" and string.find(name, "^AAH_") and not SAVED[name] then return widget(name) end
end })
function Widget:GetName() return self.name end
function Widget:GetID() return self.id end
function Widget:GetParent() return self.parent end
function Widget:SetText(text)
  text = text == nil and "" or tostring(text)
  if text ~= self.text then
    self.text = text
    if self.OnTextChanged then self.OnTextChanged() end
  end
end
function Widget:GetText() return self.text or "" end
function Widget:GetNumber() return tonumber(self.text) or 0 end
function Widget:GetTextWidth() return 6 * string.len(self.text or "") end
function Widget:Show()
  if not self.shown then
    self.shown = true
    if self.OnShow then self.OnShow(self) end
  end
end
function Widget:Hide()
  if self.shown then
    self.shown = false
    if self.OnHide then self.OnHide(self) end
  end
end
function Widget:IsVisible() return self.shown end
function Widget:Enable() self.enabled = true end
function Widget:Disable() self.enabled = false end
function Widget:SetChecked(on) self.checked = on and true or false end
function Widget:IsChecked() return self.checked or false end
function Widget:SetMinMaxValues(low, high)
  self.low, self.high = low, high
  self.value = math.max(low, math.min(high, self.value))
end
function Widget:SetValue(value) self.value = value end
function Widget:GetValue() return self.value end
function Widget:SetSize(w, h) self.width, self.height = w, h end
function Widget:SetWidth(w) self.width = w end
function Widget:SetHeight(h) self.height = h end
function Widget:GetWidth() return self.width end
function Widget:GetHeight() return self.height end
function Widget:SetColor(...) self.colour = { ... } end
function Widget:SetTextColor(...) self.colour = { ... } end
function Widget:LockHighlight() self.locked = true end
function Widget:UnlockHighlight() self.locked = false end
function Widget:SetFocus() focus = self end
function Widget:ClearFocus() if focus == self then focus = nil end end
function Widget:RegisterEvent(event) self.events = self.events or {}; self.events[event] = true end
function Widget:UnregisterEvent(event) if self.events then self.events[event] = nil end end
for _, name in ipairs({ "SetFile", "SetTexture", "SetTexCoord", "SetAlpha", "SetAnchor", "ClearAllAnchors", "SetOwner",
  "AddLine", "AddDoubleLine", "SetHyperLink", "SetBagItem", "SetAuctionBrowseItem", "SetAuctionItem", "SetBankItem",
  "SetCraftItem", "SetHouseItem", "SetBootyItem", "SetStoreItem", "SetAuctionBidItem", "SetAuctionSellItem", "SetScale" }) do
  Widget[name] = function() end
end
for _, name in ipairs({ "AuctionFrame", "GameTooltip", "GameTooltipHyperLink", "GameTooltip1", "GameTooltip2" }) do widget(name) end
AAH_HistoryList.shown = false
eventFrame = AAH_AuctionFrame
eventFrame.shown = false

-- texts, links, messages
local TEXTS = { SYS_GOLD = "Gold", SYS_MONEY_RUNE = "Diamond", Sys200000_name = "Gold", Sys200000_name_plural = "Gold",
  Sys200003_name = "Diamond", Sys200003_name_plural = "Diamonds" }
function TEXT(name) return TEXTS[name] or name end
COMMA, C_LEVEL, AUCTION_HIGHEST_PRICE, AUCTION_BID_EXCEED = ",", "Level", "Highest", "Outbid"
NORMAL_FONT_COLOR_CODE, GREEN_FONT_COLOR_CODE = "|cffffd200", "|cff00ff00"
function GetLanguage() return "ENUS" end
function itemLink(item, name) return string.format("|Hitem:%x 0 0|h|cffffffff[%s]|r|h", item, name) end
function ParseHyperlink(link)
  return string.match(link, "^|H(%a+):([^|]*)|h.-%[(.-)%]")
end
notices, messages = {}, {}
function SendWarningMsg(text) notices[#notices + 1] = text end
function SendSystemMsg(text) messages[#messages + 1] = text end
SlashCmdList = {}
DEFAULT_CHAT_FRAME = { AddMessage = function(_, text) messages[#messages + 1] = text end }
function PlaySoundByPath() end
function GetItemQualityColor() return 1, 1, 1 end
function IsShiftKeyDown() return false end
function IsAltKeyDown() return false end
function UnitName() return me end
function UnitClass() return "Mage" end
function GetServerName() return "Realm" end
function GetAuctionBrowseFilterList(a)
  if not a then return "Weapons", "Armor", "Money" end
end
function GetAuctionBrowseFilterMaxItems() return 3 end
function SaveVariables() end
function SaveVariablesPerCharacter() end
GlobalBank = { ReadBeat = function() GlobalBank_AAHCacheProtocol = 1; return 1700000000 + now end }

-- windows and menus
function searchPageShown() return AAH_AuctionFrame.shown and AAH_BrowseFrame.shown end
function ShowUIPanel(frame) frame:Show() end
function HideUIPanel(frame) frame:Hide() end
function PanelTemplates_SetNumTabs() end
function PanelTemplates_SetTab(frame, tab) frame.tab = tab end
function CloseDropDownMenus() end
function CloseAllWindows() end
function ChatEdit_AddItemLink() end
function UIDropDownMenu_Initialize(frame, f) frame.initialize = f end
function UIDropDownMenu_SetWidth() end
function UIDropDownMenu_StartCounting() end
function UIDropDownMenu_GetSelectedID(frame) return frame.selectedID end
function SetItemButtonCount(button, count) button.count = count end
function SetItemButtonTexture() end
function MoneyFrame_Update(name, amount, mode) _G[name].amount, _G[name].mode = amount, mode end
function MoneyFrameTemplate_SetMode(frame, mode) frame.mode = mode end
function MoneyModeFrame_GetSelected(frame) return frame.selected or 1 end
function MoneyInputFrame_SetOnvalueChangedFunc(frame, f) frame.onvalueChangedFunc = f end

-- The game's questions. One that is still open is used again for the next of its kind, without its
-- OnShow: the harder case for the addon.
StaticPopupDialogs = {}
for i = 1, 4 do
  local p = widget("StaticPopup" .. i)
  p.shown = false
  p.OnShow = function(this) local f = StaticPopupDialogs[this.which].OnShow; if f then f(this) end end
  p.OnHide = function(this) local f = StaticPopupDialogs[this.which].OnHide; if f then f(this) end end
  widget(p.name .. "EditBox")
  widget(p.name .. "MoneyFrame")
end
for _, which in ipairs({ "BUYOUT_ALERT", "AUCTIONCREATE_ALERT" }) do StaticPopupDialogs[which] = {} end
function question(which)
  for i = 1, 4 do
    if _G["StaticPopup" .. i].shown and _G["StaticPopup" .. i].which == which then return _G["StaticPopup" .. i] end
  end
end
function StaticPopup_Show(which, text)
  local p = question(which)
  for i = 1, 4 do
    if not p and not _G["StaticPopup" .. i].shown then p = _G["StaticPopup" .. i] end
  end
  p.which, p.text = which, text
  p:Show()
  return p
end
function StaticPopup_Hide(which)
  local p = question(which)
  if p then p:Hide() end
end
function accept(which, typed)
  local p = assert(question(which), which .. " is not asked")
  if typed then _G[p.name .. "EditBox"]:SetText(typed) end
  StaticPopupDialogs[which].OnAccept(p)
  p:Hide()
end

-- the player's purse, bag and sell slot
purse = { copper = 1e9, account = 1e6 }
function GetPlayerMoney(mode) return purse[mode] end
function CheckPasswordState() return true end
bag, created = {}, {} -- bag[slot] = { item, name, count, price }
function GetBagItemInfo(slot)
  local i = bag[slot]
  if i then return slot, "icon", i.name, i.count or 1, i.locked end
  return slot, nil, "", 0
end
function GetBagItemLink(slot) return bag[slot] and itemLink(bag[slot].item, bag[slot].name) end
function BagItemButton_OnClick() end
function putInSlot(slot)
  if sellSlot then sellSlot.locked = nil end
  sellSlot = bag[slot]
  if sellSlot then sellSlot.locked, sellMoneyType = true, 0 end
  fire("AUCTION_AUCTION_INFO_UPDATE")
end
function GetAuctionItem()
  if sellSlot then return sellSlot.name, "icon", sellSlot.count or 1, sellSlot.price or 100 end
end
function ClickAuctionItemButton() putInSlot(nil) end
function GetCursorItemInfo() end
function PickupBagItem() end
function SetSellMoneyType(kind)
  if not sellSlot then sellMoneyType = kind end
end
function CreateAuctionItem(...) created[#created + 1] = { "item", ... } end
function CreateAuctionMoney(...) created[#created + 1] = { "money", ... } end

-- the addon's files
CherrysKit_Paths = { AdvancedAuctionHouse = "Interface/AddOns/CherrysKit/AdvancedAuctionHouse/" }
function loadfile(path)
  local text = readFile(path)
  if not text then return nil, "cannot open " .. path end
  return loadstring(text, "@" .. path)
end
function dofile(path) return assert(loadfile(path))() end
'''


def start(lua):
    '''Loads the addon as the game does, up to an open auction house window.'''
    def read(path):
        file = ADDON / path.split('/AdvancedAuctionHouse/', 1)[1]
        return file.read_bytes().decode('utf-8-sig') if file.is_file() else None
    lua.globals().readFile = read
    lua.execute(CLIENT + HOUSE)
    load(lua)
    lua.execute('fire("VARIABLES_LOADED") tick(20) openHouse()')


def load(lua):
    '''Runs every file of the addon in the hub's order, and the windows' OnLoad code; sets their other scripts.'''
    toc = (KIT / 'CherrysKit.toc').read_text(encoding='utf-8-sig').splitlines()
    for line in toc:
        if line.startswith('AdvancedAuctionHouse/') and line.endswith('.lua'):
            lua.globals().dofile('Interface/AddOns/CherrysKit/' + line)
    lua.execute('''
      AAH.Main.OnLoad(AAH_AuctionFrame)
      AAH.Browse.Frame_OnLoad(AAH_BrowseFrame)
      AAH.SavedSearch.OnLoad()
      AAH.Bid.OnLoad(AAH_BidFrame)
      AAH.Sell.OnLoad(AAH_SellFrame)
      AAH_AuctionFrame.OnShow, AAH_AuctionFrame.OnHide = AAH.Main.OnShow, AAH.Main.OnHide
      AAH_SellFrame.OnShow, AAH_SellFrame.OnHide = AAH.Sell.OnShow, AAH.Sell.OnHide
      AAH_HistoryList.OnHide = AAH.History.List_OnClose
    ''')
