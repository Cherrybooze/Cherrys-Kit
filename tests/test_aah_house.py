"""The whole Auction House addon in a simulated client: buying, own bids and sales, price histories,
sorting, money boxes, filters, saved searches and Reload UI (Lua 5.1, see aah_client.py)."""
import math
import random
import struct
import unittest
from lupa.lua51 import LuaRuntime
import aah_client


class HouseTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        aah_client.start(self.lua)
        self.g = self.lua.globals()
        self.lua.execute('''
          -- An auction. The item number follows the name's order; more: any other field.
          local known, numbers = 0, {}
          function add(name, price, buyout, more)
            if not numbers[name] then known = known + 1; numbers[name] = 0x33450 + known end
            local a = { name = name, item = numbers[name], cat = 1, level = 10, rarity = 1, count = 1, left = 100,
              seller = "Seller", money = "copper", price = price or 100, buyout = buyout or 0 }
            for k, v in pairs(more or {}) do a[k] = v end
            auctions[#auctions + 1] = a
            return a
          end
          function wait()
            for i = 1, 4000 do
              tick()
              if not AAH.Browse.Scan.active and not AAH.Browse.FilteringActive then return end
            end
            error("the search did not end")
          end
          function search(name)
            AAH_BrowseNameEditBox:SetText(name or "")
            AAH.Browse.SearchButton_OnClick()
            wait()
          end
          function names()
            local list = {}
            for i, row in ipairs(AAH.Browse.Results.list) do list[i] = row.name end
            return table.concat(list, " ")
          end
          function row(name)
            for _, r in ipairs(AAH.Browse.Results.list) do if r.name == name then return r end end
          end
          -- A click on what the window shows: a line of a list by its name, or a button that works.
          function click(list, name)
            for i = 1, 30 do
              local line = rawget(_G, list .. i)
              if line and line.shown and _G[list .. i .. "Name"].text == name then
                if list == "AAH_BrowseListItem" then AAH.Browse.ListItem_OnClick(line, "LBUTTON")
                elseif list == "AAH_BidListItem" then AAH.Bid.ListItem_OnClick(line)
                else AAH.Sell.Select(AAH.Sell.List.Items[line.index]) end
                return line
              end
            end
            error(name .. " is not in sight")
          end
          function selected(list)
            for i = 1, 30 do
              local line = rawget(_G, list .. i)
              if line and line.shown and line.locked then return _G[list .. i .. "Name"].text end
            end
          end
          local BUTTONS = {
            AAH_BrowseBidButton = function(b) AAH.Browse.BidButton_OnClick(b) end,
            AAH_BrowseBuyoutButton = function(b) AAH.Browse.BuyoutButton_OnClick(b) end,
            AAH_BrowseHistoryButton = function(b) AAH.Browse.HistoryButton_OnClick(b) end,
            AAH_BidListBidButton = function(b) AAH.Bid.BidSelection(b) end,
            AAH_BidListBuyoutButton = function(b) AAH.Bid.BuySelection(b) end,
            AAH_SellListCancelButton = function() AAH.Sell.CancelSelected() end,
            AAH_SellConfirmButton = function(b) AAH.Sell.ConfirmButton_OnClick(b, "LBUTTON") end,
            AAH_SellHistoryButton = function() AAH.Sell.RequestHistory() end,
          }
          function press(name)
            assert(_G[name].enabled, name .. " is off")
            BUTTONS[name](_G[name])
          end
          function typeMoney(frame, text)
            _G[frame:GetName() .. (frame.mode == "copper" and "Gold" or "Account")]:SetText(text)
          end
        ''')

    def names(self):
        return self.g.names().split()


class StartTests(HouseTests):
    def test_the_whole_addon_starts_and_shows_a_search(self):
        self.assertEqual(dict(self.g.AAH.Layout.errors), {})
        self.lua.execute('add("Ring", 100, 200) add("Belt", 50) search()')
        self.assertEqual(self.names(), ['Ring', 'Belt'])
        self.lua.execute('''
          assert(AAH_BrowseListItem1Name.text == "Ring" and AAH_BrowseListItem1BuyoutMoney.amount == 200)
          assert(AAH_BrowseListItem2Name.text == "Belt" and not AAH_BrowseListItem2BuyoutMoney.shown)
          assert(not AAH_BrowseListItem3.shown)
          messages = {} AAH.Kit.Probe()
          assert(#messages > 8 and string.find(table.concat(messages, "\\n"), "layout errors: none", 1, true))
        ''')

    def test_closing_the_window_during_a_search_leaves_nothing_to_wait_for(self):
        # The server forgets the search with the session, so its answer never comes.
        self.lua.execute('''
          add("Ring") add("Belt")
          searchTime = 9
          AAH_BrowseNameEditBox:SetText("Ring") AAH.Browse.SearchButton_OnClick() ticks(1)
          HideUIPanel(AAH_AuctionFrame)
          assert(not server.open and not AAH.Browse.Scan.active)
          ticks(4) searchTime = .3 openHouse()
          assert(AAH_AuctionFrame.shown)
          local from = now
          search("Belt")
          assert(now - from <= 2, "took " .. now - from)
        ''')
        self.assertEqual(self.names(), ['Belt'])
        self.assertEqual([r.dropped for r in self.g.requestsOf('search').values()], [None, None])

    def test_after_an_update_and_reload_a_hook_that_is_gone_only_passes_calls_on(self):
        # Reload UI keeps globals and wrapped functions: here the last version had one hook more.
        self.lua.execute('''
          shown = {}
          function SomethingOfTheGame(text) shown[#shown + 1] = text; return text .. "!" end
          AAH.Hook("old hook", _G, "SomethingOfTheGame", function(orig, text) return orig("changed " .. text) end)
          assert(SomethingOfTheGame("a") == "changed a!")
          local hooks, clicks = 0, 0
          for id in pairs(AAH_KitHooks) do hooks = hooks + 1 end
          assert(hooks > 10)
        ''')
        aah_client.load(self.lua)
        self.lua.execute('''
          fire("VARIABLES_LOADED")
          assert(SomethingOfTheGame("b") == "b!")
          -- the others work again, once
          bag[1] = { item = 0x33451, name = "Ring" }
          BagItemButton_OnClick({ index = 1 })
          assert(AAH.HookItemLink == itemLink(0x33451, "Ring"))
          SendSystemMsg("SYS_AC_HISTORY_NONE") -- the hook keeps this one out of the chat
          SendSystemMsg("hello")
          assert(messages[#messages] == "hello" and messages[#messages - 1] ~= "SYS_AC_HISTORY_NONE")
        ''')


class BuyingTests(HouseTests):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          for i, name in ipairs({ "Ring", "Belt", "Hood", "Cape", "Boots" }) do
            goods = goods or {}
            goods[name] = add(name, 1000 * i, 200000 * i)
          end
          search()
        ''')

    def bought(self):
        return [(p.auction.name, p.price) for p in self.g.purchases.values()]

    def test_an_own_buyout_takes_exactly_its_row_out_and_selects_the_next(self):
        self.lua.execute('''
          click("AAH_BrowseListItem", "Belt") press("AAH_BrowseBuyoutButton")
          assert(question("AAH_BUYOUT_NORMAL").text == "Belt" and StaticPopup1MoneyFrame.amount == 400000)
          accept("AAH_BUYOUT_NORMAL") ticks(2)
        ''')
        self.assertEqual(self.bought(), [('Belt', 400000)])
        self.assertEqual(self.names(), ['Ring', 'Hood', 'Cape', 'Boots'])
        self.assertEqual(self.g.selected('AAH_BrowseListItem'), 'Hood')
        # The next click buys the selected one, not a neighbour.
        self.lua.execute('press("AAH_BrowseBuyoutButton") accept("AAH_BUYOUT_NORMAL") ticks(2)')
        self.assertEqual(self.bought()[1:], [('Hood', 600000)])
        self.assertEqual(self.names(), ['Ring', 'Cape', 'Boots'])

    def test_an_auction_that_is_over_says_so_and_costs_nothing(self):
        self.lua.execute('''
          click("AAH_BrowseListItem", "Belt") sell(goods.Belt, "Somebody") ticks(1)
          press("AAH_BrowseBuyoutButton")
          assert(not question("AAH_BUYOUT_NORMAL") and #notices == 1)
        ''')
        self.assertEqual(self.names(), ['Ring', 'Hood', 'Cape', 'Boots'])
        # It can also be over by the time the question is answered.
        self.lua.execute('''
          click("AAH_BrowseListItem", "Hood") press("AAH_BrowseBuyoutButton") sell(goods.Hood, "Somebody") ticks(1)
          accept("AAH_BUYOUT_NORMAL")
          assert(#notices == 2)
          click("AAH_BrowseListItem", "Cape") sell(goods.Cape, "Somebody") ticks(1) press("AAH_BrowseBidButton")
          assert(#notices == 3)
          click("AAH_BrowseListItem", "Boots") sell(goods.Boots, "Somebody") ticks(1) press("AAH_BrowseHistoryButton")
          assert(#notices == 4)
          ticks(5)
        ''')
        self.assertEqual(self.bought(), [])
        self.assertEqual(self.names(), ['Ring'])

    def test_a_purchase_that_somebody_else_was_faster_with_changes_no_other_row(self):
        self.lua.execute('''
          click("AAH_BrowseListItem", "Belt") press("AAH_BrowseBuyoutButton")
          accept("AAH_BUYOUT_NORMAL") goods.Belt.sold = true -- sold just now, the message is still on its way
          ticks(8)
          assert(failures == 1)
        ''')
        self.assertEqual(self.names(), ['Ring', 'Belt', 'Hood', 'Cape', 'Boots'])
        self.lua.execute('search() ticks(2)')
        self.assertEqual(self.names(), ['Ring', 'Hood', 'Cape', 'Boots'])

    def test_a_question_stays_with_its_own_auction(self):
        self.lua.execute('''
          AAH_SavedSettings.BidAlertLimit = 3000
          click("AAH_BrowseListItem", "Ring") press("AAH_BrowseBuyoutButton")
          click("AAH_BrowseListItem", "Boots") press("AAH_BrowseBidButton")
          click("AAH_BrowseListItem", "Belt") press("AAH_BrowseBidButton") -- below the limit: sent at once
          assert(question("AAH_BUYOUT_NORMAL").text == "Ring" and question("AAH_BID_NORMAL").text == "Boots")
          accept("AAH_BUYOUT_NORMAL") accept("AAH_BID_NORMAL") ticks(2)
        ''')
        self.assertEqual(self.bought(), [('Belt', 2100), ('Ring', 200000), ('Boots', 5250)])

    def test_a_second_question_of_the_same_kind_replaces_the_first(self):
        self.lua.execute('''
          click("AAH_BrowseListItem", "Ring") press("AAH_BrowseBuyoutButton")
          click("AAH_BrowseListItem", "Boots") press("AAH_BrowseBuyoutButton")
          local p = question("AAH_BUYOUT_NORMAL")
          assert(p.text == "Boots" and _G[p.name .. "MoneyFrame"].amount == 1000000)
          accept("AAH_BUYOUT_NORMAL") ticks(2)
        ''')
        self.assertEqual(self.bought(), [('Boots', 1000000)])

    def test_a_bid_as_high_as_the_buyout_counts_as_a_purchase(self):
        self.lua.execute('''
          click("AAH_BrowseListItem", "Hood") typeMoney(AAH_BrowseBidMoneyInput, "700k") press("AAH_BrowseBidButton")
          accept("AAH_BID_NORMAL") ticks(2)
        ''')
        self.assertEqual(self.bought(), [('Hood', 600000)])
        self.assertEqual(self.names(), ['Ring', 'Belt', 'Cape', 'Boots'])

    def test_a_new_search_does_not_take_the_answer_to_a_purchase_for_its_own(self):
        self.lua.execute('''
          ticks(10)
          click("AAH_BrowseListItem", "Ring") press("AAH_BrowseBuyoutButton") accept("AAH_BUYOUT_NORMAL")
          search("Cape")
        ''')
        self.assertEqual(self.bought(), [('Ring', 200000)])
        self.assertEqual(self.names(), ['Cape'])
        # A purchase that failed is answered with a chat line only; the search does not wait for ever.
        self.lua.execute('''
          ticks(10)
          click("AAH_BrowseListItem", "Cape") press("AAH_BrowseBuyoutButton") accept("AAH_BUYOUT_NORMAL")
          goods.Cape.sold = true
          local from = now
          search("Hood")
          assert(now - from < 8)
        ''')
        self.assertEqual(self.names(), ['Hood'])

    def test_a_question_from_the_search_before_cannot_buy_in_the_new_list(self):
        self.lua.execute('''
          click("AAH_BrowseListItem", "Belt") press("AAH_BrowseBuyoutButton")
          search("Hood") accept("AAH_BUYOUT_NORMAL") ticks(5)
        ''')
        self.assertEqual(self.bought(), [])

    def test_diamond_auctions_ask_for_the_password_and_pass_it_on(self):
        self.lua.execute('''
          add("Pet", 10, 50, { money = "account" }) search("Pet")
          click("AAH_BrowseListItem", "Pet") press("AAH_BrowseBuyoutButton") accept("AAH_BUYOUT_PASSWORD", "secret")
          assert(StaticPopup1EditBox.text == "")
          ticks(2)
          assert(purchases[1].auction.name == "Pet" and purchases[1].password == "secret")
        ''')

    def test_the_players_purse_is_checked_first(self):
        self.lua.execute('''
          purse.copper = 1000
          click("AAH_BrowseListItem", "Ring") press("AAH_BrowseBuyoutButton") press("AAH_BrowseBidButton")
          assert(question("BUYOUT_ALERT") and not question("AAH_BUYOUT_NORMAL"))
          ticks(2)
        ''')
        self.assertEqual(self.bought(), [])

    def test_a_new_price_reaches_its_row_and_keeps_what_was_typed(self):
        self.lua.execute('''
          click("AAH_BrowseListItem", "Belt")
          assert(AAH_BrowseBidMoneyInputGold.text == "2,100")
          outbid(goods.Belt, 5000, "Somebody") ticks(1)
          assert(row("Belt").bidPrice == 5000 and AAH_BrowseBidMoneyInputGold.text == "5,250")
          typeMoney(AAH_BrowseBidMoneyInput, "9000")
          outbid(goods.Belt, 6000, "Somebody") ticks(1)
          assert(AAH_BrowseBidMoneyInputGold.text == "9000")
          click("AAH_BrowseListItem", "Belt") -- another click fills in the lowest bid again
          assert(AAH_BrowseBidMoneyInputGold.text == "6,300")
          press("AAH_BrowseBidButton") ticks(1)
          assert(row("Belt").isBuyer and not AAH_BrowseBidButton.enabled)
        ''')
        self.assertEqual(self.bought(), [('Belt', 6300)])


class HistoryTests(HouseTests):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          for i, name in ipairs({ "Ring", "Belt", "Hood", "Cape" }) do add(name, 100, 1000) end
          histories.Ring = { { name = "Ring", count = 1, price = 100 }, { name = "Ring", count = 1, price = 300 } }
          histories.Belt = { { name = "Belt", count = 2, price = 5000 } }
          histories.Hood = { { name = "Hood", count = 1, price = 70 } }
        ''')

    def averages(self):
        return {name: self.lua.eval('AAH.History.GetAveragePrice(%d)' % (0x33450 + i))
                for i, name in enumerate(('Ring', 'Belt', 'Hood', 'Cape'), 1)}

    def test_background_histories_are_kept_under_their_own_item(self):
        self.lua.execute('search() ticks(20)')
        self.assertEqual(self.averages(), {'Ring': 200, 'Belt': 2500, 'Hood': 70, 'Cape': None})
        self.assertFalse(self.g.AAH_HistoryList.shown)

    def test_the_history_button_opens_its_own_item_while_others_are_still_asked_for(self):
        for name, first in (('Belt', 'Belt'), ('Ring', 'Ring'), ('Hood', 'Hood')):
            for pause in (0, 1, 2, 3):
                with self.subTest(name=name, pause=pause):
                    self.lua.execute('''
                      AAH_HistoryList:Hide() AAH_SavedHistoryTable = {}
                      search() ticks(%s) click("AAH_BrowseListItem", "%s") press("AAH_BrowseHistoryButton")
                      ticks(3)
                    ''' % (pause / 2, name))
                    self.assertTrue(self.g.AAH_HistoryList.shown)
                    self.assertEqual(self.g.AAH_HistoryListItem1Name.text, first)

    def test_an_item_without_sales_says_so_only_when_the_player_asked(self):
        self.lua.execute('search("Cape") ticks(5) assert(messages[#messages] ~= AAHLocale.Messages.HISTORY_NO_DATA)')
        self.lua.execute('''
          click("AAH_BrowseListItem", "Cape") press("AAH_BrowseHistoryButton") ticks(2)
          assert(messages[#messages] == AAHLocale.Messages.HISTORY_NO_DATA and not AAH_HistoryList.shown)
          assert(AAH.History.Processing)
        ''')

    def test_an_answer_that_never_comes_does_not_shift_the_next_ones(self):
        self.lua.execute('''
          search() ticks(20) AAH_SavedHistoryTable = {}
          local ask = AuctionBrowseHistoryRequest
          AuctionBrowseHistoryRequest = function() end -- lost
          click("AAH_BrowseListItem", "Ring") press("AAH_BrowseHistoryButton")
          AuctionBrowseHistoryRequest = ask
          click("AAH_BrowseListItem", "Belt") press("AAH_BrowseHistoryButton") ticks(2)
        ''')
        self.assertEqual(self.averages(), {'Ring': None, 'Belt': 2500, 'Hood': None, 'Cape': None})
        self.assertEqual(self.g.AAH_HistoryListItem1Name.text, 'Belt')
        self.assertEqual(len(self.g.AAH.History.Requests), 0)

    def test_gold_and_diamond_auctions_are_two_items_of_their_own(self):
        self.lua.execute('''
          auctions = {}
          add("1,000,000 Gold", 10, 0, { item = 200000, money = "account" })
          add("50 Diamonds", 5000, 0, { item = 200003 })
          histories["1,000,000 Gold"] = { { name = "2,000,000 Gold", count = 1, price = 100 } }
          histories["50 Diamonds"] = { { name = "10 Diamonds", count = 1, price = 2000 } }
          search() ticks(10)
          assert(AAH.History.GetAveragePrice(200000) == 20000) -- gold for one diamond
          assert(AAH.History.GetAveragePrice(200003) == 200)
        ''')


class BidListTests(HouseTests):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          for i, name in ipairs({ "Ring", "Belt", "Hood" }) do
            local a = add(name, 1000 * i, 50000 * i)
            a.buyer = i == 2 and me or "Somebody"
            bids[i] = a
          end
          fire("AUCTION_BUY_UPDATE")
        ''')

    def paid(self):
        return [(p.auction.name, p.price) for p in self.g.bidPurchases.values()]

    def test_the_selection_stays_with_its_auction_when_the_list_moves_up(self):
        self.lua.execute('''
          click("AAH_BidListItem", "Hood") table.remove(bids, 1) fire("AUCTION_BUY_UPDATE")
          assert(selected("AAH_BidListItem") == "Hood")
          press("AAH_BidListBuyoutButton") accept("AAH_BUYOUT_NORMAL")
        ''')
        self.assertEqual([(p.auction.name, p.price) for p in self.g.bidPurchases.values()], [('Hood', None)])

    def test_the_list_is_read_again_before_paying(self):
        # The game's list changes at once, its event comes up to a second later.
        self.lua.execute('''
          click("AAH_BidListItem", "Hood") press("AAH_BidListBuyoutButton") table.remove(bids, 1)
          accept("AAH_BUYOUT_NORMAL")
        ''')
        self.assertEqual(self.paid(), [('Hood', None)])
        self.lua.execute('''
          click("AAH_BidListItem", "Belt") press("AAH_BidListBuyoutButton") table.remove(bids, 1)
          accept("AAH_BUYOUT_NORMAL")
          assert(#notices == 1)
        ''')
        self.assertEqual(len(self.paid()), 1)

    def test_a_typed_bid_survives_updates_of_the_list(self):
        self.lua.execute('''
          click("AAH_BidListItem", "Ring")
          assert(AAH_BidListBidMoneyInputGold.text == "1,050")
          typeMoney(AAH_BidListBidMoneyInput, "2500") fire("AUCTION_BUY_UPDATE")
          assert(AAH_BidListBidMoneyInputGold.text == "2500")
          press("AAH_BidListBidButton")
          click("AAH_BidListItem", "Hood")
          assert(AAH_BidListBidMoneyInputGold.text == "3,150")
          click("AAH_BidListItem", "Belt") -- the player's own bid is the highest
          assert(not AAH_BidListBidButton.enabled and AAH_BidListBuyoutButton.enabled)
        ''')
        self.assertEqual(self.paid(), [('Ring', 2500)])

    def test_sorting_keeps_selection_and_places_apart(self):
        self.lua.execute('''
          click("AAH_BidListItem", "Ring") AAH.Bid.SortList(-1)
          assert(AAH_BidListItem1Name.text == "Ring" and AAH_BidListItem3Name.text == "Belt")
          assert(selected("AAH_BidListItem") == "Ring")
          press("AAH_BidListBuyoutButton") accept("AAH_BUYOUT_NORMAL")
          AAH.Bid.SortList(1)
          assert(AAH_BidListItem1Name.text == "Belt" and AAH_BidListItem3Name.text == "Ring")
          fire("AUCTION_BUY_UPDATE")
          assert(AAH_BidListItem1Name.text == "Belt")
        ''')
        self.assertEqual(self.paid(), [('Ring', None)])

    def test_buttons_work_only_while_the_selected_line_is_in_sight(self):
        self.lua.execute('''
          for i = 1, 30 do bids[#bids + 1] = add("Item" .. i, 100, 1000) end
          fire("AUCTION_BUY_UPDATE")
          click("AAH_BidListItem", "Ring")
          assert(AAH_BidListBuyoutButton.enabled)
          AAH_BidListScrollBar:SetValue(5) AAH.Bid.DrawList()
          assert(not AAH_BidListBuyoutButton.enabled and not AAH_BidListBidButton.enabled)
          assert(not selected("AAH_BidListItem"))
          AAH_BidListScrollBar:SetValue(0) AAH.Bid.DrawList()
          assert(AAH_BidListBuyoutButton.enabled and selected("AAH_BidListItem") == "Ring")
        ''')

    def test_a_money_auction_is_priced_by_its_amount(self):
        self.lua.execute('''
          bids = { add("1,500 Gold", 3, 6, { money = "account" }) } fire("AUCTION_BUY_UPDATE")
          local r = AAH.Bid.List.Items[1]
          assert(r.itemid == 200000 and r.count == 1500 and r.bidppu == 500 and r.buyppu == 250)
          assert(AAH_BidListItem1Icon.count == 0)
        ''')


class SellTests(HouseTests):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          for i, name in ipairs({ "Ring", "Belt", "Hood", "Belt" }) do sales[i] = add(name, 100 * i, i == 2 and 900 or 0) end
          fire("AUCTION_SELL_UPDATE")
          bag[7] = { item = 0x33451, name = "Ring", count = 1, price = 250 }
          bag[8] = { item = 0x33452, name = "Belt", count = 3, price = 40 }
        ''')

    def cancelled(self):
        return [(a.name, a.price) for a in self.g.cancelled.values()]

    def test_cancel_takes_the_auction_that_was_clicked(self):
        self.lua.execute('''
          AAH.Sell.List_Sort(-1) -- names, highest first
          assert(AAH_SellListItem1Name.text == "Ring" and AAH_SellListItem4Name.text == "Belt")
          click("AAH_SellListItem", "Hood")
          table.remove(sales, 1) -- sold, and the game has not said so yet
          press("AAH_SellListCancelButton")
        ''')
        self.assertEqual(self.cancelled(), [('Hood', 300)])

    def test_cancel_does_nothing_once_the_auction_is_sold(self):
        self.lua.execute('''
          click("AAH_SellListItem", "Ring") table.remove(sales, 1) press("AAH_SellListCancelButton")
          assert(#notices == 1 and not AAH_SellListCancelButton.enabled)
        ''')
        self.assertEqual(self.cancelled(), [])

    def test_two_auctions_of_one_item_are_told_apart_by_their_buyout(self):
        self.lua.execute('''
          local line
          for i = 1, 4 do if AAH.Sell.List.Items[i].buyoutPrice == 0 and AAH.Sell.List.Items[i].name == "Belt" then line = AAH.Sell.List.Items[i] end end
          AAH.Sell.Select(line) table.remove(sales, 2) fire("AUCTION_SELL_UPDATE")
          assert(selected("AAH_SellListItem") == "Belt") press("AAH_SellListCancelButton")
        ''')
        self.assertEqual(self.cancelled(), [('Belt', 400)])

    def test_the_item_in_the_slot_is_found_however_it_got_there(self):
        self.lua.execute('''
          AAH.Main.ClickTab(3)
          BagItemButton_OnClick({ index = 7 }) putInSlot(7)
          assert(AAH.Sell.CurrentItem == 0x33451)
          -- another item, dragged in: no click on it
          putInSlot(8)
          assert(AAH.Sell.CurrentItem == 0x33452 and AAH.HookItemLink == itemLink(0x33452, "Belt"))
          putInSlot(nil)
          assert(AAH.Sell.CurrentItem == nil and not AAH_SellHistoryButton.enabled)
        ''')

    def test_the_last_price_comes_back_only_in_its_own_currency(self):
        self.lua.execute('''
          AAH.Tools.SetDropDown(AAH_SellAutoFillBidDropDown, 2) AAH.Tools.SetDropDown(AAH_SellAutoFillBuyoutDropDown, 2)
          putInSlot(8) ticks(1)
          typeMoney(AAH_SellPriceBid, "3000") typeMoney(AAH_SellPriceBuyoutPPU, "2000")
          assert(AAH_SellPriceBidPPUGold.text == "1,000" and AAH_SellPriceBuyoutGold.text == "6,000")
          press("AAH_SellConfirmButton")
          assert(created[1][3] == 3000 and created[1][5] == 6000)
          putInSlot(nil) putInSlot(8) ticks(1)
          assert(AAH_SellPriceBidPPUGold.text == "1,000" and AAH_SellPriceBuyoutPPUGold.text == "2,000")
          -- the same item for diamonds: no gold price as a diamond price
          AAH_SellPayMoneyMode.selected = 2 AAH.Sell.AuctionPayMoneyTypeChanged() ticks(1)
          assert(AAH_SellPriceBid.mode == "account" and AAH_SellPriceBidPPUAccount.text == "")
        ''')

    def test_gold_for_diamonds_is_priced_in_gold_for_one_diamond(self):
        self.lua.execute('''
          AAH_SellMoneyMode.selected = 1 AAH.Sell.ChangeAuctionType(true)
          typeMoney(AAH_SellMoneyAmount, "1m") typeMoney(AAH_SellPriceBid, "40")
          assert(AAH_SellPriceBidPPUGold.text == "25,000")
          typeMoney(AAH_SellPriceBuyoutPPU, "20k")
          assert(AAH_SellPriceBuyoutAccount.text == "50")
          press("AAH_SellConfirmButton")
          assert(created[1][1] == "money" and created[1][4] == 1000000 and created[1][5] == 40 and created[1][7] == 50)
          assert(AAH_LastSellPrice[200000].bid == 25000)
        ''')

    def test_the_history_of_the_item_in_the_slot_fills_in_its_average(self):
        self.lua.execute('''
          histories.Belt = { { name = "Belt", count = 2, price = 5000 } }
          AAH.Tools.SetDropDown(AAH_SellAutoFillBidDropDown, 3) AAH_SellAutoFillPercentBid:SetText("80")
          putInSlot(8)
          assert(AAH_SellPriceBidPPUGold:GetText() == "")
          ticks(1)
          assert(AAH_SellPriceBidPPUGold.text == "2,000" and AAH_SellPriceBidGold.text == "6,000")
          assert(not AAH_HistoryList.shown)
          press("AAH_SellHistoryButton") ticks(1)
          assert(AAH_HistoryList.shown and AAH_HistoryListItem1Name.text == "Belt")
        ''')


class ToolTests(HouseTests):
    ORDERS = ['SortBidLess', 'SortBuyoutLess', 'SortBidPPULess', 'SortBuyoutPPULess']

    def test_every_sort_order_works_on_any_list_and_the_reverse_is_the_exact_reverse(self):
        random.seed(5)
        rows = self.lua.eval('''function(...)
          local list = {}
          for i = 1, select("#", ...), 3 do
            local bid, buyout, count = select(i, ...)
            list[#list + 1] = { auctionid = #list, bidPrice = bid, buyoutPrice = buyout, count = count }
          end
          return list
        end''')
        order = self.lua.eval('''function(list, name)
          local copy = {}
          for i, r in ipairs(list) do copy[i] = r end
          table.sort(copy, AAH.Tools[name])
          for i, r in ipairs(copy) do copy[i] = r.auctionid end
          return table.concat(copy, " ")
        end''')
        for _ in range(150):
            numbers = []
            for _ in range(random.randint(2, 40)):
                numbers += [random.choice((0, 5, 5, 7, 100)), random.choice((0, 0, 9, 9, 300)), random.choice((1, 1, 2, 10))]
            made = rows(*numbers)
            for name in self.ORDERS:
                up = order(made, name).split()
                self.assertEqual(order(made, name.replace('Less', 'More')).split(), up[::-1], name)

    def test_auctions_without_a_buyout_come_after_the_others(self):
        self.lua.execute('''
          add("Ring", 10, 0) add("Belt", 20, 500) add("Hood", 5, 0) add("Cape", 30, 400)
          search() AAH.Browse.SortMode = 2 AAH.Browse.List_Sort(7)
        ''')
        self.assertEqual(self.names(), ['Cape', 'Belt', 'Hood', 'Ring'])

    def test_a_sorted_list_keeps_the_order_of_equal_rows(self):
        self.lua.execute('''
          list = {}
          for i, seller in ipairs({ "b", "A", "a", "B", "a" }) do list[i] = { seller = seller, i = i } end
          function sorted(down)
            AAH.Tools.SortList(list, "seller", down)
            local s = ""
            for _, r in ipairs(list) do s = s .. r.i end
            return s
          end
          assert(sorted(false) == "23514" and sorted(false) == "23514" and sorted(true) == "14235" and sorted(true) == "14235")
          -- values that cannot be compared do not break it
          list = { { level = 0 / 0, i = 1 }, { level = 3, i = 2 }, { i = 3 }, { level = 1, i = 4 } }
          AAH.Tools.SortList(list, "level", false)
          assert(list[4].i == 2 and list[3].i == 4)
          -- gold by its amount, not letter by letter
          list = { { name = "20,000 Gold", i = 1 }, { name = "3,000 Gold", i = 2 }, { name = "Apple", i = 3 }, { name = "900 Diamonds", i = 4 } }
          AAH.Tools.SortList(list, "name", false)
          assert(list[1].i == 3 and list[2].i == 4 and list[3].i == 2 and list[4].i == 1)
        ''')

    def test_the_suggested_bid_is_one_the_game_takes(self):
        random.seed(6)
        calc = self.g.AAH.Tools.CalcBidPrice

        def single(x):
            return struct.unpack('f', struct.pack('f', x))[0]
        prices = list(range(0, 2000)) + [random.randint(2000, 2 * 10 ** 9) for _ in range(20000)]
        for price in prices:
            bid = calc(price)
            self.assertGreaterEqual(bid, int(single(single(price) * single(1.05))), price)
            self.assertGreater(bid, price)
            self.assertLessEqual(bid, max(price + 1, price * 1.05 * (1 + 1 / 2 ** 22) + 1), price)

    def test_money_as_players_type_it(self):
        parse = self.g.AAH.Tools.ParseMoney
        valid = self.g.AAH.Tools.IsValidMoneyFormat
        for text, amount in (('1500', 1500), ('1,500', 1500), ('1.5k', 1500), ('2m', 2000000), ('1kk', 1000000), ('3.25M', 3250000)):
            self.assertAlmostEqual(parse(text), amount, msg=text)
            self.assertTrue(valid(text), text)
        for text in ('', 'k', '1..5k', '1,5', '12,34', 'abc', '1.5.2', '5x'):
            self.assertFalse(valid(text), text)
        for text in ('', 'k', 'mm', '1..5k', 'abc'):
            self.assertIsNone(parse(text), text)

    def test_rows_are_matched_in_order(self):
        # Random lists of three kinds of auctions: whatever goes, the rest keep their own rows.
        random.seed(7)
        update = self.lua.eval('''function(kinds)
          game = {}
          for kind in string.gmatch(kinds, "%d+:%d+") do
            local name, mark = string.match(kind, "(%d+):(%d+)")
            game[#game + 1] = { name = name, mark = mark }
          end
          old = rows or {}
          rows = AAH.Tools.UpdateRows(old, #game, function(i) return { name = game[i].name, mark = game[i].mark } end)
          return rows
        end''')
        for _ in range(300):
            self.lua.execute('rows = nil')
            game = [(random.randint(1, 3), i) for i in range(random.randint(1, 8))]
            before = list(update(' '.join('%d:%d' % g for g in game)).values())
            gone = random.randrange(len(game))
            rest = game[:gone] + game[gone + 1:]
            kinds = [k for k, _ in rest]
            after = list(update(' '.join('%d:%d' % g for g in rest)).values()) if rest else []
            self.assertEqual([r.auctionid for r in after], list(range(1, len(rest) + 1)))
            self.assertEqual([int(r.name) for r in after], kinds)
            if rest:
                kept = [r for r in before if r.auctionid]
                self.assertEqual(len(kept), len(rest))
                self.assertEqual(len([r for r in before if not r.auctionid]), 1)


class FilterTests(HouseTests):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          function tooltip(...)
            for i = 1, 40 do _G["AAH_TooltipTextLeft" .. i]:Hide() _G["AAH_TooltipTextRight" .. i]:Hide() end
            for i = 1, select("#", ...) do
              local line = _G["AAH_TooltipTextLeft" .. i]
              line:SetText((select(i, ...))) line:Show()
            end
          end
        ''')

    def test_keywords_are_taken_as_typed_and_still_as_a_pattern(self):
        self.lua.execute('''
          tooltip("Ring of Power (rare)", "+50% speed", "Worn on: finger-left", "Cost: 100")
          local find = AAH.Filters.SearchInTooltip
          for _, text in ipairs({ "power", "(rare)", "(", "%", "50%", "+50", "finger-left", "[^x]ing", "cost: %d+", "ring.*rare" }) do
            assert(find(text), text)
          end
          for _, text in ipairs({ "[", "(slow)", "finger+left", "cost: %a+", "100 000" }) do
            assert(not find(text), text)
          end
        ''')

    def test_vendor_filter_uses_what_the_item_really_costs(self):
        self.lua.execute('''
          local vendor = AAH.Filters.Vendor
          local item = { worth = 100, count = 2, bidPrice = 150, buyoutPrice = 180, bidppu = 1, buyppu = 1, leftTime = 60, moneyMode = "copper" }
          assert(vendor({ "vendor" }, item) and vendor({ "vendor", "10" }, item) and vendor({ "vendor", "25" }, item))
          assert(not vendor({ "vendor", "26" }, item) and not vendor({ "vendor", "15", "30" }, item))
          item.moneyMode = "account"
          assert(not vendor({ "vendor" }, item)) -- 150 diamonds are not 150 gold
          item.moneyMode, item.worth = "copper", 0
          assert(not vendor({ "vendor" }, item))
        ''')

    def test_bargain_filter_compares_like_with_like(self):
        self.lua.execute('''
          local bargain = AAH.Filters.Bargain
          AAH_SavedHistoryTable = { [0x33451] = { avg = 1000 }, [200000] = { avg = 20000 } }
          local item = { itemid = 0x33451, bidppu = 700, buyppu = 0, leftTime = 60 }
          assert(bargain({ "bargain" }, item) and not bargain({ "bargain", "40" }, item))
          item.bidppu, item.buyppu = 900, 600
          assert(bargain({ "bargain", "40" }, item) and not bargain({ "bargain", "41" }, item))
          -- gold: more of it for one diamond is the better price
          item = { itemid = 200000, bidppu = 30000, buyppu = 0, leftTime = 60 }
          assert(bargain({ "bargain" }, item))
          item.bidppu = 15000
          assert(not bargain({ "bargain" }, item))
        ''')


class SavedSearchTests(HouseTests):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          add("Ring", 100) add("Belt", 100)
          AAH_SavedSearch = {}
          for f = 1, 2 do
            AAH_SavedSearch[f] = { name = "Folder" .. f, contents = {} }
            for i, word in ipairs({ "Ring", "Belt" }) do
              AAH_SavedSearch[f].contents[i] = { name = word .. f, data = { Keyword = word, MinLvl = "", MaxLvl = "", Rarity = 1, Rune = 1 } }
            end
          end
          function clickSaved(layer, index) AAH.SavedSearch.Button_OnClick({ layer = layer, index = index }, "LBUTTON") end
        ''')

    def test_a_saved_search_starts_also_while_another_search_runs(self):
        self.lua.execute('''
          clickSaved(1, 1) clickSaved(2, 1) clickSaved(3, 1) ticks(1)
          clickSaved(2, 1) clickSaved(2, 2) clickSaved(3, 1)
          assert(AAH.Browse.Scan.active) wait()
        ''')
        self.assertEqual(self.names(), ['Belt'])

    def test_renaming_changes_the_search_the_question_was_for(self):
        self.lua.execute('''
          clickSaved(1, 1) clickSaved(2, 1) clickSaved(3, 2)
          clickSaved(1, 2) clickSaved(2, 2) -- another one is opened before the answer
          accept("SAVEDSEARCH_RENAMEITEM", "My rings")
          assert(AAH_SavedSearch[1].contents[1].name == "My rings" and AAH_SavedSearch[2].contents[2].name == "Belt2")
        ''')


if __name__ == '__main__':
    unittest.main()
