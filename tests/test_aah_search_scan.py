"""Serial native auction searches: partitioning, merge/filter and cancellation."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime
from aah_client import CLIENT

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'Interface/AddOns/CherrysKit/AdvancedAuctionHouse/Lua'


class AuctionSearchTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          function TEXT(s) return s end;function Trim(s)return s end
          C_LEVEL="Level";NORMAL_FONT_COLOR_CODE="|cffffffff";GREEN_FONT_COLOR_CODE="|cff00ff00";COMMA=","
          AAHLocale={Messages=setmetatable({},{__index=function(t,k)return k end})}
          AAH={Events={},Hook=function()end,Manifest={Root="Interface/AddOns/CherrysKit/AdvancedAuctionHouse"},Data={Recipes={},StatValues={Mage={}}},
            Tools={ParseLink=function(link)return tonumber(link:match("%d+")),"item" end,GetWhiteValue=function()return 1 end,
              SetHeader=function(button,text)button:SetText(text)end},
            History={Processing=false,PriceHistoryProcessed=true,ClearQueue=function()end,Queue_Insertitem=function()end,
              Forget=function()end},
            Filters={Prepare=function()end,Done=function()end,CheckFilter=function(item)return item.bidPrice>=(minimumPrice or 0) end}}
          AAH_SavedSettings={PageDelay=0,FilterSpeed=100}
          local methods={SetText=function(self,s)self.text=s end,Enable=function(self)self.enabled=true end,
            Disable=function(self)self.enabled=false end,SetMinMaxValues=function()end,
            Show=function(self)self.visible=true end,Hide=function(self)self.visible=false end,
            SetWidth=function(self,w)self.width=w end,GetWidth=function(self)return self.width or 630 end,
            SetTexture=function(self,p)self.texture=p end,SetColor=function(self,...)self.colour={...}end,
            GetValue=function()return 0 end,SetValue=function()end,IsVisible=function()return false end,GetText=function()return "" end}
          function widget()return setmetatable({},{__index=methods})end
          AAH_BrowseSearchButton=widget();AAH_BrowseProgressLabel=widget();AAH_BrowseInfoLabel=widget()
          AAH_BrowseBroadSearchButton=widget();AAH_BrowseScanBar=widget();AAH_BrowseScanBarBackground=widget()
          AAH_BrowseScanBarFill=widget();AAH_BrowseScanBarText=widget()
          AAH_BrowseHeaderPPU=widget();AAH_BrowseListScrollBar=widget()
          AAH_Tooltip=widget();AAH_Tooltip.SetHyperLink=function()tooltipReads=tooltipReads+1 end
          GameTooltip1=widget();GameTooltip2=widget();tooltipReads=0
          function getglobal(name)if not _G[name]then _G[name]=widget()end;return _G[name]end
          function UnitClass()return "Mage"end
          categoryCount=0
          function GetAuctionBrowseFilterList(a,b)
            if a then return end
            local names={};for i=1,categoryCount do names[i]="Category "..i end;return unpack(names)
          end
          function makeRecords(count,categories)
            auctions={};categoryCount=categories
            for i=1,count do
              auctions[i]={name="Item "..i,item=i,cat=(i-1)%math.max(1,categories)+1,level=i%100+1,rarity=1,
                count=1,left=100,seller="Seller",money="copper",price=i,buyout=i*2}
            end
          end
          -- The Global Bank helper runs: its beat follows the clock.
          perCharacter={}
          function UnitName()return "Tester"end;function GetServerName()return "Realm"end
          function SaveVariablesPerCharacter(name)perCharacter[name]=true end
          GlobalBank={ReadBeat=function()GlobalBank_AAHCacheProtocol=1;return 1700000000+now end}
          function loadfile()return nil,"no prior mirror"end
        '''+CLIENT)
        for name in ('AAH_Stats.lua','AAH_Browse.lua','AAH_BroadCache.lua','AAH_BroadUI.lua'):
            self.lua.execute((SOURCE/name).read_text(encoding='utf-8-sig'))
        self.lua.execute('''
          AAH.Browse.List_UpdateItems=function()end;AAH.Browse.ClearSortIcons=function()end
          AAH.BroadCache.Init();now=now+30;assert(AAH.BroadCache.State()=="running")
          function start(low,high,cat,broad)
            AAH.Browse.DoSearch("",low or 0,high or 0,1,1,false,cat,nil,nil,broad~=false)
          end
          function drain()
            for i=1,30000 do
              tick()
              if not AAH.Browse.Scan.active and not AAH.Browse.FilteringActive then return end
            end
            error("scan did not terminate")
          end
        ''')
        self.b=self.lua.globals().AAH.Browse

    def requests(self, kind=None):
        return [r for r in self.lua.globals().requests.values() if kind in (None, r.kind)]

    def names(self):
        """The names of the auctions the scan holds, sorted."""
        return sorted(item.name for item in self.b.Scan['items'].values() if item.auctionid is not None)

    def assertNothingDropped(self):
        self.assertEqual([r.kind for r in self.requests() if r.dropped], [])

    def test_broad_search_combines_more_than_one_thousand_without_duplicates(self):
        self.lua.execute('makeRecords(1300,2);start();drain()')
        self.assertEqual(len(self.b.Scan['items']),1300)
        self.assertEqual(len(self.b.Results.list),1300)
        self.assertEqual(self.b.Scan.queries,3)
        self.assertEqual(self.b.Scan.capped,0)
        self.assertEqual(self.lua.globals().tooltipReads,1300)
        self.assertEqual([r.cat for r in self.requests('search')],[None,1,2])
        # Finish the original two 500-item batches before any subdivision.
        first_child=next(i for i,r in enumerate(self.requests()) if r.kind=='search' and r.cat==1)
        self.assertEqual(first_child,20)
        self.assertEqual(self.b.LastSearch.cat1,None)
        self.assertNothingDropped()
        requests=len(self.requests())
        self.lua.execute('minimumPrice=1200;AAH.Browse.List_Update();drain()')
        self.assertEqual(len(self.b.Results.list),101)
        self.assertEqual(len(self.requests()),requests)
        self.assertEqual(self.lua.globals().tooltipReads,1300)

    def test_uncapped_search_is_one_query_and_level_splits_cover_every_level(self):
        self.lua.execute('makeRecords(90,2);start();drain()')
        self.assertEqual(self.b.Scan.queries,1)
        self.assertEqual(len(self.b.Results.list),90)
        self.lua.execute('makeRecords(1400,0);requests={};start();drain()')
        self.assertEqual(sum(1 for item in self.b.Scan['items'].values()),1400)
        self.assertEqual(self.b.Scan.queries,3)
        self.assertEqual(self.b.Scan.capped,0)
        # A minimum needs a maximum: alone, the game would search everything up to it.
        self.assertEqual([(r.low,r.high) for r in self.requests('search')],[(0,0),(0,50),(51,100)])
        self.lua.execute('''
          local halves=AAH.Browse.SplitSearch({minlvl=0,maxlvl=0,cat1=1,cat2=2,cat3=3})
          assert(halves[1].minlvl==0 and halves[1].maxlvl==50)
          assert(halves[2].minlvl==51 and halves[2].maxlvl==0)
          halves=AAH.Browse.SplitSearch({minlvl=51,maxlvl=0,cat1=1,cat2=2,cat3=3})
          assert(halves[1].minlvl==51 and halves[1].maxlvl==75)
          assert(halves[2].minlvl==76 and halves[2].maxlvl==0)
          assert(AAH.Browse.SplitSearch({minlvl=100,maxlvl=0,cat1=1,cat2=2,cat3=3})==nil)
          assert(AAH.Browse.SplitSearch({minlvl=0,maxlvl=1,cat1=1,cat2=2,cat3=3})==nil)
          assert(AAH.Browse.SplitSearch({minlvl=100,maxlvl=100,cat1=1,cat2=2,cat3=3})==nil)
        ''')

    def test_a_minimum_level_alone_finds_only_items_from_that_level_on(self):
        self.lua.execute('makeRecords(200,2);start(60,0,nil,false);drain()')
        levels=[item.level for item in self.b.Scan['items'].values()]
        self.assertEqual((min(levels),max(levels),len(levels)),(60,100,82))
        self.lua.execute('start(0,20,nil,false);drain()')
        self.assertEqual(max(item.level for item in self.b.Scan['items'].values()),20)

    def test_a_result_a_few_short_of_the_limit_is_split_too(self):
        # The server leaves out what was sold between its database and its answer.
        self.lua.execute('makeRecords(1300,2);SERVER_LIMIT=996;start();drain()')
        self.assertEqual(self.b.Scan.queries,3)
        self.assertEqual(len(self.b.Scan['items']),1300)

    def test_capped_identical_items_are_reported_partial_not_silently_complete(self):
        self.lua.execute('''makeRecords(1200,0);for _,r in ipairs(auctions)do r.level=1 end;start(1,1)
          for i=1,5000 do tick();if AAH.Browse.Scan.finished>=2 then break end end''')
        self.assertEqual(len(self.b.Results.list),1000)
        self.assertGreaterEqual(self.b.Scan.queries,2)
        self.assertEqual(self.b.Scan.capped,1)
        self.assertTrue(self.b.Scan.active)
        self.assertIn('server has not exposed',self.lua.globals().AAH_BrowseScanBarText.text)
        self.lua.execute('''
          -- New auctions exposed on a later poll join the same cache.
          for i=1,201 do table.remove(auctions,1) end
          drain()
        ''')
        self.assertEqual(len(self.b.Scan['items']),1200)
        self.assertEqual(self.b.Scan.capped,0)
        self.assertFalse(self.b.Scan.active)

    def test_stop_and_close_leave_no_request_behind(self):
        self.lua.execute('makeRecords(1400,2);start();tick();AAH.Browse.SearchButton_OnClick()')
        self.assertFalse(self.b.Scan.active)
        self.assertIn('partial',self.b.Scan.reason)
        before=len(self.requests())
        self.lua.execute('ticks(20)')
        self.assertEqual(len(self.requests()),before)
        self.lua.execute('start();tick();AAH.Browse.Frame_StopUpdates()')
        before=len(self.requests())
        self.lua.execute('ticks(20)')
        self.assertEqual(len(self.requests()),before)
        self.assertFalse(self.b.FilteringActive)

    def test_a_late_reply_to_a_stopped_search_does_not_become_the_new_result(self):
        self.lua.execute('makeRecords(1400,2);searchTime=3;start();AAH.Browse.SearchButton_OnClick();makeRecords(90,2);start()')
        sent=len(self.requests())
        self.lua.execute('ticks(4)')
        self.assertEqual(len(self.requests()),sent)
        self.assertEqual(self.b.Scan.queries,0)
        self.lua.execute('drain()')
        self.assertEqual(len(self.b.Results.list),90)
        self.assertNothingDropped()

    def test_a_search_after_a_stopped_one_waits_until_the_server_is_done_with_that(self):
        # The server drops a search without a word while it still works on another.
        for wait in (3,6,9,12):
            self.lua.execute('''
              ticks(20);requests={};makeRecords(90,2);searchTime=%s;start(nil,nil,1,false);ticks(2)
              AAH.Browse.SearchButton_OnClick();start(nil,nil,2,false);drain()
            '''%wait)
            self.assertEqual(self.names(),sorted('Item %d'%i for i in range(2,91,2)),wait)
            self.assertNothingDropped()
            # ... and not longer than needed.
            first,second=[r.at for r in self.requests('search')]
            self.assertLessEqual(second-first,max(4,wait+.4+2.5)+1,wait)

    def test_a_search_after_a_stopped_page_waits_for_that_page(self):
        self.lua.execute('''
          makeRecords(130,2);start(nil,nil,1,false);latency=4;repeat tick() until #requests==2
          AAH.Browse.SearchButton_OnClick();start(nil,nil,2,false);ticks(9);latency=.2;drain()
        ''')
        self.assertEqual([r.kind for r in self.requests()],['search','page','search','page'])
        self.assertEqual(self.names(),sorted('Item %d'%i for i in range(2,131,2)))
        self.assertGreaterEqual(self.requests()[2].at-self.requests()[1].at,8+2)

    def test_a_stopped_search_that_is_never_answered_holds_the_next_one_up_for_fifteen_seconds(self):
        self.lua.execute('''
          makeRecords(90,2);serverSilent=true;start(nil,nil,1,false);ticks(2)
          AAH.Browse.SearchButton_OnClick();serverSilent=false;start(nil,nil,2,false);drain()
        ''')
        first,second=[r.at for r in self.requests('search')]
        self.assertAlmostEqual(second-first,15,delta=.6)
        self.assertEqual(self.names(),sorted('Item %d'%i for i in range(2,91,2)))

    def test_a_server_that_does_not_answer_is_asked_again_every_fifteen_seconds(self):
        self.lua.execute('makeRecords(90,2);serverSilent=true;start();ticks(80)')
        self.assertTrue(self.b.Scan.active)
        self.assertIn('delayed',self.b.Scan.waitReason)
        times=[r.at for r in self.requests()]
        self.assertEqual(len(times),6)
        for previous,current in zip(times,times[1:]):
            self.assertGreaterEqual(current-previous,15)
        self.lua.execute('serverSilent=false;drain()')
        self.assertEqual(len(self.b.Results.list),90)

    def test_a_slow_answer_is_waited_for_and_the_old_list_is_not_taken_for_it(self):
        # The game's own pause (4 s) ends before the answer comes, and its list still shows the
        # search before: that event alone says nothing.
        self.lua.execute('''
          makeRecords(90,2);start(nil,nil,1,false);drain();searchTime=6;start(nil,nil,2,false);ticks(5)
          assert(AAH.Browse.Scan.stage=="header" and #AAH.Browse.Scan.items==0)
          drain()
        ''')
        self.assertEqual(self.names(),sorted('Item %d'%i for i in range(2,91,2)))
        self.assertNothingDropped()

    def test_searches_in_a_row_keep_the_pauses_of_the_game_and_the_server(self):
        self.lua.execute('''
          makeRecords(130,2);start(nil,nil,1,false);ticks(2)
          for i=1,3 do start(nil,nil,2,false);start(nil,nil,1,false);ticks(1) end
          start(nil,nil,2,false);drain()
        ''')
        self.assertEqual(self.names(),sorted('Item %d'%i for i in range(2,131,2)))
        self.assertNothingDropped()

    def test_a_search_dropped_in_an_unknown_pause_is_sent_again(self):
        # Another addon has asked for something, or this one just before a Reload UI. The game drops
        # a search in the rest of that pause without a word, and still shows its last list.
        self.lua.execute('''
          makeRecords(90,2);start(nil,nil,1,false);drain();ticks(10);requests={}
          client.wait=2.5;start(nil,nil,2,false);drain()
        ''')
        self.assertEqual([r.dropped for r in self.requests('search')],['game',None])
        self.assertEqual(self.names(),sorted('Item %d'%i for i in range(2,91,2)))
        first,second=[r.at for r in self.requests('search')]
        self.assertLessEqual(second-first,3) # at the end of that pause, not after 15 seconds

    def test_an_answer_without_its_own_event_is_taken_too(self):
        # An auctioned item this client does not have is left out, and the page is never complete.
        self.lua.execute('makeRecords(120,1);auctions[7].unknown=true;start(nil,nil,nil,false);drain()')
        self.assertEqual(len(self.b.Scan['items']),119)
        self.assertEqual(len(self.requests('search')),1)
        # ... also when it comes after the pause.
        self.lua.execute('searchTime=5;start(nil,nil,nil,false);drain()')

    def test_the_servers_pause_is_kept_after_an_answer_without_its_event_too(self):
        # Each answer comes just as the game's own pause ends: to the search, then to a page.
        for unknown,late in ((7,'searchTime=2.9'),(60,'ticks(3);latency=5.4;repeat tick() until #requests==2;latency=.2')):
            self.lua.execute('''
              ticks(10);requests={};makeRecords(160,1);for _,a in ipairs(auctions)do a.level=1 end
              auctions[%d].unknown=true;searchTime=.3
              start(nil,nil,nil,false)
              %s
              drain()
            '''%(unknown,late))
            self.assertEqual(self.names(),sorted('Item %d'%i for i in range(1,161) if i!=unknown))
            self.assertNothingDropped()
            self.assertEqual(len(self.requests()),4)

    def test_requests_wait_for_the_pauses_and_an_outstanding_history(self):
        self.lua.execute('''makeRecords(1300,2);start();tick()
          for i=1,2000 do tick();if AAH.Browse.Scan.stage=="wait"then break end end
          ticks(4)
          AAH.History.PriceHistoryProcessed=false;AAH.History.RequestedAt=AAH.Browse.Pace.clock
          sent=#requests;ticks(2.5);assert(#requests==sent and client.wait==0)
          AAH.History.PriceHistoryProcessed=true;tick();assert(#requests==sent+1)
          drain()
        ''')
        self.assertEqual(len(self.b.Scan['items']),1300)
        self.assertNothingDropped()
        self.assertEqual(len(self.lua.globals().warnings),0)
        requests=self.requests()
        for previous,current in zip(requests,requests[1:]):
            self.assertGreaterEqual(current.at-previous.at,6 if previous.kind=='page' else 4)

    def test_auto_goes_on_as_soon_as_the_game_allows_and_a_fixed_pause_is_kept(self):
        self.lua.execute('makeRecords(300,1);start(nil,nil,nil,false);drain()')
        pages=[r.at for r in self.requests('page')]
        self.assertEqual({round(b-a,1) for a,b in zip(pages,pages[1:])},{6.0})
        self.lua.execute('AAH_SavedSettings.PageDelay=9;requests={};start(nil,nil,nil,false);drain()')
        pages=[r.at for r in self.requests('page')]
        self.assertGreaterEqual(min(b-a for a,b in zip(pages,pages[1:])),9)
        self.lua.execute('AAH_SavedSettings.PageDelay=2;requests={};start(nil,nil,nil,false);drain()')
        self.assertEqual(len(self.b.Scan['items']),300)
        self.assertNothingDropped()

    def test_a_next_page_waits_for_the_servers_pause_after_a_slow_answer(self):
        # The answer comes just before the game's own pause ends. Asked at once for the next page the
        # server would say "nothing found", and the game would throw its whole list away.
        for wait in (2.4,2.7,3,3.3,3.6,5,7):
            self.lua.execute('ticks(8);requests={};searchTime=%s;makeRecords(130,1);start(nil,nil,nil,false);drain()'%wait)
            self.assertEqual(len(self.b.Scan['items']),130)
            self.assertNothingDropped()
            # ... and not longer than needed.
            search,page,_=[r.at for r in self.requests()]
            self.assertLessEqual(page-search,max(4,wait+.4+2.5)+1,wait)

    def test_a_list_thrown_away_by_the_game_is_searched_again(self):
        self.lua.execute('''
          makeRecords(130,1);start(nil,nil,nil,false);ticks(3)
          server.readyAt=now+30 -- the server is busy for longer than usual
          ticks(4);server.readyAt=0;drain()
        ''')
        self.assertEqual([r.dropped for r in self.requests()].count('server'),1)
        self.assertEqual(len(self.b.Scan['items']),130)
        self.assertIsNone(self.b.Scan.reason)

    def test_pages_that_stop_coming_end_a_normal_search_after_a_second_try(self):
        self.lua.execute('''makeRecords(300,1);lastPage=2;start(nil,nil,nil,false)
          for i=1,200 do tick();if AAH.Browse.Scan.waitReason then break end end''')
        self.assertIn('Page response delayed',self.b.Scan.waitReason)
        self.lua.execute('drain()')
        self.assertEqual(len(self.requests('search')),2)
        self.assertEqual(self.b.Scan.reason,'Not every page arrived; partial results')
        self.assertEqual(len(self.b.Results.list),100)

    def test_stalled_native_pages_are_partitioned_even_below_reported_cap(self):
        self.lua.execute('makeRecords(1300,2);lastPage=10;start();drain()')
        self.assertEqual(len(self.b.Scan['items']),1300)
        self.assertGreater(self.b.Scan.queries,3)
        self.assertEqual(self.b.Scan.capped,0)
        self.assertFalse(self.b.Scan.active)

    def test_auctions_sold_while_the_pages_load_do_not_stop_the_search(self):
        # Pages can stay short, and the last one empty or never asked for: the search still ends
        # after one round, with every auction that is still there.
        for sold in ([60],[60,99,100],[101,102],[1,2,3],[51]+list(range(90,101)),[149],[150],[149,150],[60,149,150]):
            total=150 if max(sold)>102 else 102
            self.lua.execute('''
              requests={};makeRecords(%d,1);for _,a in ipairs(auctions)do a.level=1 end
              start(nil,nil,nil,false);repeat tick()until AAH.Browse.Scan.items[50]
              for _,i in ipairs({%s})do sell(auctions[i],"Somebody")end
              local from=now;drain();took=now-from
            '''%(total,','.join(map(str,sold))))
            seen=set(self.names())
            gone={'Item %d'%i for i in sold if i>50}
            missing={'Item %d'%i for i in range(1,total+1)}-seen
            self.assertEqual(len(self.requests('search')),1,sold)
            took=self.lua.globals().took
            self.assertLess(took,13,sold)
            # The game itself counts wrongly when auctions of a page not yet loaded are sold, and does
            # not ask for a last page that is shorter than their number.
            rest=(total-1)%50+1
            if rest>len(gone):
                self.assertEqual(missing,gone,sold)
            else:
                self.assertLess(took,10,sold) # it says so at once
                self.assertTrue(gone<=missing,sold)
                self.assertLessEqual(missing-gone,{'Item %d'%i for i in range(total-rest+1,total+1)},sold)

    def test_large_search_does_not_stop_at_a_fixed_item_or_query_budget(self):
        self.lua.execute('makeRecords(5000,100);start();drain()')
        self.assertEqual(len(self.b.Scan['items']),5000)
        self.assertEqual(self.b.Scan.queries,101)
        self.assertIsNone(self.b.Scan.reason)

    def test_names_layout_uses_six_full_width_labels_and_restores_compact_values(self):
        self.lua.execute('''
          local methods=getmetatable(widget()).__index
          function methods:SetSize(w,h)self.width,self.height=w,h end
          function methods:SetWidth(w)self.width=w end
          function methods:SetHeight(h)self.height=h end
          function methods:ClearAllAnchors()end
          function methods:SetAnchor(...)self.anchor={...}end
          AAH.Layout={ROW=44,Try=function(o,m,...)return o[m](o,...)end}
          AAH.SavedSearch={ScrollBar_Update=function()end}
          AAH.Browse.CategoryScrollBar_Update=function()end
          AAH.Browse.List_UpdateScrollBar=function()end
          function UIDropDownMenu_SetWidth()end
          for _,name in ipairs({"AAH_BrowseList","AAH_BrowseCategory","AAH_BrowseSavedSearch","AAH_BrowseSearch","AAH_BrowseFilter",
            "AAH_BrowseRarityDropDown","AAH_BrowseRarityMinDropDown","AAH_BrowseHeaderName","AAH_BrowseHeaderCustom1",
            "AAH_BrowseHeaderCustom2","AAH_BrowseHeaderDura","AAH_BrowseHeaderStats","AAH_BrowseHeaderLeftTime",
            "AAH_BrowseHeaderSeller","AAH_BrowseHeaderPPU","AAH_BrowseHeaderPrice"})do getglobal(name)end
          for i=1,16 do
            local name="AAH_BrowseListItem"..i;getglobal(name)
            for _,suffix in ipairs({"Name","Dura","Stats","LeftTime","Seller","PPUBuy"})do getglobal(name..suffix)end
            for j=1,6 do getglobal(name.."StatsText"..j)end
          end
          AAH_SavedSettings.StatsColumn=true;AAH_SavedSettings.StatsDisplay="names"
          AAH.Browse.Resize(0,20,304)
          assert(AAH_BrowseListItem1.height==40 and AAH_BrowseListItem1Stats.height==36)
          assert(AAH.Browse.DisplayedItems==7 and AAH.Browse.TreeItems==7)
          for j=1,6 do assert(_G["AAH_BrowseListItem1StatsText"..j].width==258)end
          AAH_SavedSettings.StatsDisplay="values";AAH.Browse.Resize(0,20,304)
          assert(AAH_BrowseListItem1.height==40 and AAH_BrowseListItem1Stats.height==36)
          assert(AAH.Browse.DisplayedItems==7)
        ''')

    def test_normal_search_keeps_native_scope_and_broad_search_stays_inside_selected_category(self):
        self.lua.execute('makeRecords(2400,2);start(nil,nil,nil,false);drain()')
        self.assertEqual(self.b.Scan.queries,1)
        self.assertEqual(len(self.b.Results.list),1000)
        self.assertFalse(self.b.Scan.broad)
        self.assertFalse(self.lua.globals().AAH_BrowseScanBar.visible)
        self.lua.execute('requests={};start(nil,nil,1,true);drain()')
        self.assertTrue(self.b.Scan.broad)
        self.assertEqual(len(self.b.Results.list),1200)
        self.assertGreater(self.b.Scan.queries,1)
        for request in self.requests('search'):
            self.assertEqual(request.cat,1)
        self.assertEqual(self.b.LastSearch.cat1,1)
        self.assertIn('100% of known searches checked',self.lua.globals().AAH_BrowseInfoLabel.text)
        self.assertTrue(self.lua.globals().AAH_BrowseScanBar.visible)
        self.assertTrue(self.lua.globals().AAH_BrowseBroadSearchButton.enabled)
        self.assertEqual(self.lua.globals().AAH_BrowseScanBarFill.width,630)
        self.assertIn('100%',self.lua.globals().AAH_BrowseScanBarText.text)

    def test_native_session_close_retains_window_cache_and_resumes_only_after_reopen(self):
        source=(SOURCE/'AAH_Main.lua').read_text(encoding='utf-8-sig')
        events=source[source.index('function AAH.Events.AUCTION_CLOSE'):source.index('function AAH.Events.VARIABLES_LOADED')]
        hide=source[source.index('function Main.OnHide'):source.index('function Main.ClickTab')]
        self.lua.execute('''
          AAH.Main={sessionOpen=true};hideCalls,showCalls=0,0
          gameWindow={visible=true,IsVisible=function(self)return self.visible end}
          function HideUIPanel(w)hideCalls=hideCalls+1;w.visible=false end
          function ShowUIPanel(w)showCalls=showCalls+1;w.visible=true end
          function PlaySoundByPath()end;function CloseDropDownMenus()end;function SetSellMoneyType()end
          AAH.SavedSearch={MinimizeButton_OnClick=function()end};AAH_HistoryList=widget()
          local Main=AAH.Main
        '''+events+hide)
        self.lua.execute('eventFrame=gameWindow;makeRecords(1300,2);start();ticks(3);closeHouse()')
        self.assertTrue(self.lua.globals().gameWindow.visible)
        self.assertEqual(self.lua.globals().hideCalls,0)
        self.assertEqual(self.b.Scan.stage,'paused')
        requests=len(self.requests())
        self.lua.execute('minimumPrice=1000;AAH.Browse.List_Update();ticks(50)')
        self.assertEqual(len(self.requests()),requests)
        shown=len(self.b.Results.list)
        self.assertEqual(shown,10)
        self.lua.execute('''
          local methods=getmetatable(widget()).__index
          methods.UnlockHighlight=function()end
          methods.LockHighlight=function()end
          AAH_BrowseBidButton=widget();AAH_BrowseBuyoutButton=widget();AAH_BrowseHistoryButton=widget()
          AAH.Browse.List_SetSelected("40")
          assert(not AAH_BrowseBidButton.enabled and not AAH_BrowseBuyoutButton.enabled and not AAH_BrowseHistoryButton.enabled)
        ''')
        self.lua.execute('openHouse();minimumPrice=0;AAH.Browse.List_Update();drain()')
        self.assertEqual(len(self.b.Scan['items']),1300)
        self.assertEqual(self.lua.globals().showCalls,0)
        self.lua.execute('gameWindow.visible=false;AAH.Main.OnHide(gameWindow)')
        self.assertFalse(self.lua.globals().gameWindow.visible)
        self.assertFalse(self.lua.globals().server.open)


if __name__=='__main__':unittest.main()
