"""Random use of the whole Auction House addon in a simulated client (Lua 5.1, see aah_client.py).

Whatever the player, the other players and the server do in whatever order: no error, no request that
the game or the server drops, no auction twice in the list, no payment but the one that was asked
about, no price history under another item, and a search at the end shows exactly what is there."""
import random
import unittest
import test_aah_house

SETUP = '''
  steps = {}
  local function pick(list) return list[rand(#list)] end

  -- The sales of an item are worth ten times its number, to see which item a history belongs to.
  local FIRST, made = 0x33450, 0
  local function newAuction()
    made = made + 1
    local name = "Item" .. rand(12) .. (rand(3) == 1 and " x" .. made or "")
    local a = add(name, rand(90000), rand(3) == 1 and 0 or 90000 + rand(310000), { cat = rand(3), level = rand(100),
      rarity = rand(6) - 1, count = rand(4) == 1 and rand(99) or 1, seller = pick({ "Ann", "Bob", "Cid" }) })
    if a.item % 4 > 0 then histories[name] = { { name = name, count = 1, price = 10 * (a.item - FIRST) } } end
  end
  for i = 1, 130 do newAuction() end

  AAH_SavedSettings.BidAlertLimit = 0 -- ask before every bid
  local confirmed
  local buy = AuctionBrowseBuyItem
  function AuctionBrowseBuyItem(place, price, password)
    local auction, want = client.list[place], confirmed
    assert(auction and want and auction.name == want.name and auction.seller == want.seller
      and auction.buyout == want.buyoutPrice and price == want.pay, "paid for something nobody confirmed")
    confirmed = nil
    return buy(place, price, password)
  end
  local function selectLine()
    local line = rawget(_G, "AAH_BrowseListItem" .. rand(8))
    if line and line.shown and AAH.Browse.List_FindAuctionIndex(line.auctionid) then
      AAH.Browse.ListItem_OnClick(line, "LBUTTON")
    end
  end
  -- Presses a button of the search page and notes what the question it asks is about.
  local function ask(button, which, pay)
    local _, row = AAH.Browse.List_GetSelected()
    if not row or not _G[button].enabled then return end
    press(button)
    local popup = question(which)
    if popup and popup.payment == AAH.Pay.Current and popup.noted ~= popup.payment then
      popup.noted = popup.payment
      popup.about = { name = row.name, seller = row.seller, buyoutPrice = row.buyoutPrice, pay = pay }
    end
  end
  local wanted = {} -- the price histories the player has asked for

  local ACTIONS = {
    search = function()
      AAH_BrowseNameEditBox:SetText(pick({ "", "", "Item1", "Item7", "x1" }))
      AAH.Browse.SearchButton_OnClick(false) -- "Stop" while one is running
    end,
    broad = function() AAH.Browse.SearchButton_OnClick(true) end,
    levels = function()
      AAH_BrowseMinLvlEditBox:SetText(pick({ "", "", "", "50" })) AAH_BrowseMaxLvlEditBox:SetText(pick({ "", "", "", "70" }))
    end,
    reset = function() AAH.Browse.ResetButton_OnClick() end,
    sort = function()
      local header = setmetatable({ id = pick({ 1, 2, 3, 4, 5, 6, 7, 9 }), name = "AAH_BrowseHeaderName" }, getmetatable(AAH_BrowseHeaderName))
      AAH.Browse.Header_OnClick(header, "LBUTTON")
    end,
    filter = function()
      local phrase = pick({ "$tier/2", "$plus/1", "!x", "(", "$vendor", "$bargain/20" })
      for i = 1, 3 do AAH.Filters.SetPhrase(i, rand(6) == 1 and phrase or "") end
      AAH_BrowseFilterMinPriceEditBox:SetText(pick({ "", "", "1000", "100000" })) AAH.Browse.FilterChange()
    end,
    scroll = function()
      AAH_BrowseListScrollBar:SetValue(rand((AAH_BrowseListScrollBar.high or 0) + 1) - 1) AAH.Browse.List_UpdateItems()
    end,
    pay = function()
      selectLine()
      if rand(2) == 1 then ask("AAH_BrowseBuyoutButton", "AAH_BUYOUT_NORMAL")
      else ask("AAH_BrowseBidButton", "AAH_BID_NORMAL", AAH.MoneyFrame.GetMoney(AAH_BrowseBidMoneyInput)) end
    end,
    answer = function()
      local which = pick({ "AAH_BUYOUT_NORMAL", "AAH_BID_NORMAL" })
      local popup = question(which)
      if not popup or not popup.about then return end
      if rand(4) == 1 then
        popup:Hide()
      else
        confirmed = popup.about
        accept(which)
        confirmed = nil
      end
      popup.about = nil
    end,
    history = function()
      selectLine()
      local _, row = AAH.Browse.List_GetSelected()
      if AAH_BrowseHistoryButton.enabled and row then wanted[row.name] = true press("AAH_BrowseHistoryButton") end
    end,
    noHistory = function() AAH_HistoryList:Hide() end,
    tab = function() if AAH_AuctionFrame.shown then AAH.Main.ClickTab(pick({ 1, 1, 1, 5, 2, 3, 4 }), rand(2) == 1) end end,
    house = function()
      if not server.open then openHouse()
      elseif rand(4) == 1 then closeHouse()
      elseif rand(3) == 1 then HideUIPanel(AAH_AuctionFrame) end
    end,
    sold = function()
      for i = 1, rand(6) do
        local a = rand(2) == 1 and client.list[rand(#auctions)] or pick(auctions)
        if not a.sold then sell(a, "Somebody") end
      end
    end,
    new = function() for i = 1, rand(3) do newAuction() end end,
    outbid = function() local a = pick(auctions) if not a.sold then outbid(a, math.floor(a.price * 1.1) + 1, "Somebody") end end,
    speed = function() searchTime, latency = pick({ .1, .3, 1, 3, 5, 9 }), pick({ .05, .2, .6 }) end,
  }
  local OFTEN = { search = 5, pay = 9, answer = 8, history = 3, sold = 3, outbid = 2, tab = 2 }
  local NAMES = {}
  for name in pairs(ACTIONS) do for i = 1, OFTEN[name] or 1 do NAMES[#NAMES + 1] = name end end
  table.sort(NAMES)

  function check()
    local seen = {}
    for _, row in ipairs(AAH.Browse.Results.list) do
      assert(row.auctionid and not seen[row.auctionid], "the same auction twice")
      seen[row.auctionid] = true
    end
    for _, request in ipairs(requests) do
      assert(not request.dropped, "a " .. request.kind .. " was dropped by the " .. tostring(request.dropped))
    end
    requests = {}
    for _, a in ipairs(auctions) do
      local price = AAH.History.GetAveragePrice(a.item)
      assert(not price or price == 10 * (a.item - FIRST), a.name .. " has the price history of another item")
    end
    if not AAH_HistoryList.shown then
      if #AAH.History.Requests == 0 then wanted = {} end
    else
      assert(wanted[AAH_HistoryListItem1Name.text], "a price history nobody asked for")
    end
  end
  function step()
    local name = pick(NAMES)
    steps[#steps + 1] = string.format("%.1f %s", now, name)
    ACTIONS[name]()
    if rand(3) > 1 then ticks(pick({ .5, .5, 1, 2, 5, 12 })) end
    check()
  end
  function finish()
    steps[#steps + 1] = string.format("%.1f the last search", now)
    if not server.open then openHouse() end
    AAH.Main.ClickTab(1)
    if AAH.Browse.Scan and AAH.Browse.Scan.active then AAH.Browse.SearchButton_OnClick() end
    AAH.Browse.ResetButton_OnClick()
    ticks(20)
    search("")
    check()
    local left = 0
    for _, a in ipairs(auctions) do if not a.sold then left = left + 1 end end
    assert(#AAH.Browse.Results.list == left, #AAH.Browse.Results.list .. " auctions shown, " .. left .. " are there")
  end
'''


class RandomUseTests(test_aah_house.HouseTests):
    SESSIONS, STEPS = range(1, 25), 250

    def test_random_sessions(self):
        for seed in self.SESSIONS:
            with self.subTest(seed=seed):
                self.setUp()
                numbers = random.Random(seed)
                self.g.rand = lambda top: numbers.randint(1, int(top))
                self.lua.execute(SETUP)
                try:
                    for _ in range(self.STEPS):
                        self.g.step()
                    self.g.finish()
                except Exception as error:
                    self.fail('%s\nlast steps: %s' % (error, ', '.join(list(self.g.steps.values())[-15:])))


if __name__ == '__main__':
    unittest.main()
