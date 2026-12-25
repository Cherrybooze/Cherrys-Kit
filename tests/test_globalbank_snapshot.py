"""Focused checks of Global Bank's backwards-compatible snapshot format."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

SOURCE = Path(__file__).resolve().parents[1] / 'Interface/AddOns/CherrysKit/GlobalBank/GlobalBank.lua'

class GlobalBankSnapshotTests(unittest.TestCase):
    def test_classes_round_trip_and_level_changes(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Warrior' end
          UnitLevel=function() return playerLevel end
          GetPlayerNumClasses=function() return 2 end
          GetPlayerClassInfo=function(i) if i == 1 then return 'Warrior', 'WARRIOR', playerLevel else return 'Mage', 'MAGE', 100 end end
          playerLevel=60
          GlobalBank.ReadBag=function() return {}, 0 end
          GlobalBank.ReadMoney=function() return 0 end
          GlobalBank.Snapshot(false,false)
        """)
        self.assertEqual(lua.eval('GlobalBank.Parse(GlobalBank_Char).classes[2].level'), 100)
        self.assertEqual(lua.eval('GlobalBank.Parse("GB1~Old~Warrior~40~0~0~0~0~x").lvl'), 40)
        lua.execute('playerLevel=61; GlobalBank.started=true; arg1="player"; GlobalBank.OnEvent("UNIT_LEVEL"); GlobalBank.OnUpdate(2)')
        self.assertEqual(lua.eval('GlobalBank.Parse(GlobalBank_Char).lvl'), 61)
        lua.execute('playerLevel=62; GlobalBank.Flush()')
        self.assertEqual(lua.eval('GlobalBank.Parse(GlobalBank_Char).classes[1].level'), 62)

    def test_every_class_is_saved_whatever_the_most_allowed(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Mage' end
          UnitLevel=function() return 100 end
          CLASSES={{'Mage', 'MAGE', 100}, {'Priest', 'AUGUR', 100}, {'Druid', 'DRUID', 72}}
          -- The game gives the classes learned, then the most there can be, as its character window shows them
          GetPlayerNumClasses=function() return #CLASSES, most end
          GetPlayerClassInfo=function(i) return unpack(CLASSES[i]) end
          GlobalBank.ReadBag=function() return {}, 0 end
          GlobalBank.ReadMoney=function() return 0 end
        """)
        for most in (3, 2, 10):
            lua.execute(f'most={most}; GlobalBank.chars={{}}; GlobalBank.Snapshot(false,false)')
            self.assertEqual(lua.eval('#GlobalBank.Parse(GlobalBank_Char).classes'), 3, most)
        self.assertEqual(lua.eval('GlobalBank.Parse(GlobalBank_Char).classes[3].level'), 72)

    def test_currencies_and_bound_items_round_trip(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Warrior' end
          UnitLevel=function() return 60 end
          TEXT=function(key) return 'Name of ' .. key end
          GetPlayerMoney=function(mode) if mode == 'account' then return 12 end return 0 end
          GetMagicBoxEnergy=function() return 8 end
          GetServerName=function() return 'Aynara' end
          GetPlayerPointInfo=function(group, row, tips)
            asked=tips
            if group == 1 and row == 2 then return 345, 0, 'tip' end
            return 0, 0, 'tip'
          end
          GetBagItemInfo=function(i) if i <= 3 then return i, 'icon', 'Item' .. i, 1 end end
          GetBagItemLink=function(i)
            if i == 1 then return '|Hitem:30d40 1 0|h|cffffffff[Item1]|r|h' end
            if i == 2 then return '|Hitem:30d41 0 0|h|cffffffff[Item2]|r|h' end
          end
          GetBagCount=function() return 3, 30, 180 end
          GlobalBank.ReadMoney=function() return 7 end
          GlobalBank.Snapshot(false,false)
          parsed=GlobalBank.Parse(GlobalBank_Char)
        """)
        self.assertEqual(lua.eval('parsed.server'), 'Aynara')
        self.assertEqual(lua.eval('#parsed.currencies'), 3)
        self.assertEqual(lua.eval('parsed.currencies[2].key'), 'transmutor')
        self.assertEqual(lua.eval('parsed.currencies[2].amount'), 8)
        self.assertEqual(lua.eval('parsed.currencies[1].key'), '12')
        self.assertEqual(lua.eval('parsed.currencies[1].amount'), 345)
        self.assertEqual(lua.eval('parsed.currencies[1].name'), 'Name of SYS_MONEY_TYPE_12')
        self.assertEqual(lua.eval('parsed.currencies[3].key'), 'account')
        self.assertEqual(lua.eval('parsed.bag[1].bound'), None)
        self.assertEqual(lua.eval('parsed.bag[2].bound'), True)
        self.assertEqual(lua.eval('parsed.bag[3].bound'), None)
        # Reading a record back and saving it again keeps both
        self.assertEqual(lua.eval('GlobalBank.Serialize(parsed)'), lua.eval('GlobalBank_Char'))
        # Older snapshots still read
        self.assertEqual(lua.eval('#GlobalBank.Parse("GB1~Old~Warrior~40~0~0~0~0~x`B~1~1~5~Name~icon").currencies'), 0)
        self.assertEqual(lua.eval('GlobalBank.Parse("GB1~Old~Warrior~40~0~0~0~0~x`B~1~1~5~Name~icon").bag[1].name'), 'Name')

    def login_on(self, server, carried, money=1):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute(f"""
          UnitName=function() return 'Same' end
          UnitClass=function() return 'Mage' end
          UnitLevel=function() return 60 end
          GetServerName=function() return '{server}' end
          GlobalBank.ReadMoney=function() return {money} end
          GlobalBank.ReadBank=function() return {{}}, 0 end
        """)
        lua.globals().GlobalBank_Char = carried[0]
        lua.globals().GlobalBank_Others = carried[1]
        lua.globals().GlobalBank_Tips = carried[2]
        lua.execute('GlobalBank.Snapshot(false,false)')
        return lua

    @staticmethod
    def carried(lua):
        g = lua.globals()
        return g.GlobalBank_Char, g.GlobalBank_Others, g.GlobalBank_Tips

    def test_the_same_name_on_two_servers_shares_a_save_file_without_mixing(self):
        first = self.login_on('Aynara', (None, None, None), 111)
        kept = list(self.carried(first))
        kept[0] = kept[0] + '`K~7~1~5~Banked~icon'
        second = self.login_on('Sonnenwind', tuple(kept[:2]) + ('B1~ffffff=Aynara tip',), 222)
        self.assertEqual(second.eval('GlobalBank.Parse(GlobalBank_Char).server'), 'Sonnenwind')
        self.assertEqual(second.eval('GlobalBank.Parse(GlobalBank_Char).money'), 222)
        self.assertNotIn('Banked', second.globals().GlobalBank_Char)
        self.assertIn('Aynara', second.globals().GlobalBank_Others)
        self.assertNotIn('Aynara tip', str(second.globals().GlobalBank_Tips))
        back = self.login_on('Aynara', self.carried(second), 333)
        self.assertEqual(back.eval('GlobalBank.Parse(GlobalBank_Char).server'), 'Aynara')
        self.assertEqual(back.eval('GlobalBank.Parse(GlobalBank_Char).money'), 333)
        self.assertIn('Sonnenwind', back.globals().GlobalBank_Others)
        self.assertNotIn('`S~Aynara', back.globals().GlobalBank_Others)

    def test_three_servers_all_stay_in_the_one_file(self):
        lua = self.login_on('One', (None, None, None))
        lua = self.login_on('Two', self.carried(lua))
        lua = self.login_on('Three', self.carried(lua))
        others = lua.globals().GlobalBank_Others
        self.assertIn('`S~One', others)
        self.assertIn('`S~Two', others)

    def test_the_login_screen_can_tell_it_the_server(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("LOGCHAR_SERVER = 'FromLogin'")
        self.assertEqual(lua.eval('GlobalBank.ServerNow()'), 'FromLogin')

    def test_the_window_lists_the_same_name_on_two_servers_apart(self):
        lua = self.login_on('Aynara', (None, None, None), 111)
        lua.execute("""
          dofile=function()
            GlobalBank_Import={
              {saved='a', s='GB1~Same~Mage~60~999~0~0~0~a`S~Aynara'},
              {saved='b', s='GB1~Same~Mage~60~222~0~0~0~b`S~Sonnenwind'},
              {saved='c', s='GB1~Twin~Mage~60~1~0~0~0~c`S~Aynara'},
              {saved='d', s='GB1~Twin~Mage~60~2~0~0~0~d`S~Sonnenwind'},
              {saved='e', s='GB1~Solo~Mage~60~3~0~0~0~e`S~Sonnenwind'}}
          end
          GlobalBank.LoadDatabase()
        """)
        self.assertEqual(lua.eval("GlobalBank.chars['Same'].money"), 111)
        self.assertEqual(lua.eval("GlobalBank.chars['Same (Sonnenwind)'].money"), 222)
        self.assertEqual(lua.eval("GlobalBank.chars['Twin'].money"), 1)
        self.assertEqual(lua.eval("GlobalBank.chars['Twin (Sonnenwind)'].money"), 2)
        self.assertEqual(lua.eval("GlobalBank.chars['Solo'].money"), 3)

    def test_gear_details_come_from_the_link_and_round_trip(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Warrior' end
          UnitLevel=function() return 60 end
          NAMES={Sys511040_name='Genius I', Sys511904_name='Devour V', Sys520090_name='Quick II'}
          TEXT=function(key) return NAMES[key] or key end
          -- Real links from the auction cache, the first with a rune added
          LINKS={'|Hitem:34182 3 74000a5f cfa0cc40 0 0 7ef8a 0 0 0 251c 967d|h|cffc805f8[Craft Crystal Staff]|r|h',
                 '|Hitem:36e61 23 120f64 db3fdb3e db4bdaa0 dbbedace 0 0 0 0 4e20 3c3c|h|cffa864a8[Sparkling Wings]|r|h',
                 '|Hitem:30d40 3 0|h|cffffffff[Stone]|r|h'}
          GetBagItemInfo=function(i) if LINKS[i] then return i, 'icon', 'Item' .. i, 1 end end
          GetBagItemLink=function(i) return LINKS[i] end
          GetBagCount=function() return 3, 30, 180 end
          GlobalBank.ReadMoney=function() return 7 end
          GlobalBank.Snapshot(false,false)
          parsed=GlobalBank.Parse(GlobalBank_Char)
        """)
        for path, value in (('dura', 95), ('maxDura', 95), ('plus', 0), ('tier', 0), ('freeSlots', 0)):
            self.assertEqual(lua.eval('parsed.bag[1].gear.%s' % path), value, path)
        self.assertEqual(lua.eval('table.concat(parsed.bag[1].gear.stats, ",")'), 'Genius I,Devour V')
        self.assertEqual(lua.eval('parsed.bag[1].gear.color'), 'c805f8')
        self.assertEqual(lua.eval('parsed.bag[2].gear.plus'), 18)
        self.assertEqual(lua.eval('parsed.bag[2].gear.tier'), 5)
        self.assertEqual(lua.eval('parsed.bag[2].gear.maxDura'), 100)
        self.assertEqual(lua.eval('#parsed.bag[2].gear.stats'), 6)
        self.assertEqual(lua.eval('parsed.bag[3].gear'), None)
        self.assertEqual(lua.eval('parsed.bag[1].gear.link'), '34182 3 74000a5f cfa0cc40 0 0 7ef8a 0 0 0 251c 967d')
        self.assertEqual(lua.eval('GlobalBank.Serialize(parsed)'), lua.eval('GlobalBank_Char'))

    def test_mana_stone_stats_come_from_the_link_and_round_trip(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Warrior' end
          UnitLevel=function() return 60 end
          NAMES={Sys515088_name='Cold of the Dreamer', Sys510400_name='Energy I', Sys510564_name='Spirit I', Sys514722_name='Dark I', Sys510700_name='Annihilation'}
          TEXT=function(key) return NAMES[key] or key end
          -- Real links from the auction cache: one stat, four stats, and a stone with none
          LINKS={'|Hitem:3185d 1 6ade63d3 3af0 0 0 0 0 0 0 0 fc7e|h|cffffffff[Mana Stone Tier 6]|r|h',
                 '|Hitem:3185d 1 6ade63d3 286428a0 38a2292c 0 0 0 0 0 0 9e7d|h|cffffffff[Mana Stone Tier 6]|r|h',
                 '|Hitem:3185d 1 6ade63d3 0 0 0 0 0 0 0 0 1234|h|cffffffff[Mana Stone Tier 6]|r|h',
                 '|Hitem:30d40 1 6ade63d3 3af0 0 0|h|cffffffff[Not a stone]|r|h'}
          GetBagItemInfo=function(i) if LINKS[i] then return i, 'icon', 'Item' .. i, 1 end end
          GetBagItemLink=function(i) return LINKS[i] end
          GetBagCount=function() return 4, 30, 180 end
          GlobalBank.ReadMoney=function() return 7 end
          GlobalBank.Snapshot(false,false)
          parsed=GlobalBank.Parse(GlobalBank_Char)
        """)
        self.assertEqual(lua.eval('table.concat(parsed.bag[1].stone.stats, ",")'), 'Cold of the Dreamer')
        self.assertEqual(lua.eval('#parsed.bag[2].stone.stats'), 4)
        self.assertEqual(lua.eval('parsed.bag[3].stone'), None)
        self.assertEqual(lua.eval('parsed.bag[4].stone'), None)
        self.assertEqual(lua.eval('parsed.bag[1].stone.link'), '3185d 1 6ade63d3 3af0 0 0 0 0 0 0 0 fc7e')
        self.assertEqual(lua.eval('GlobalBank.Serialize(parsed)'), lua.eval('GlobalBank_Char'))

    def test_clean_and_dirty_find_mana_stones(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          clean = {id = '202845', name = 'Mana Stone Tier 6'}
          dirty = {id = '202845', name = 'Mana Stone Tier 6', stone = {stats = {'Dark I'}, link = ''}}
          fusion = {id = '202881', name = 'Fusion Stone', stone = {stats = {'Dark I'}, link = ''}}
          herb = {id = '200000', name = 'Herb'}
          named = {id = 'n:Odd', name = '#clean'}
          holder = {name = 'Ann', bag = {clean, dirty}, bank = {fusion, herb, named}}
          function search(text) GlobalBank.search = text; return GlobalBank.ItemMatches end
        """)
        found = lambda text, item: lua.eval(f'search("{text}")({item})')
        self.assertTrue(found('#clean', 'clean'))
        self.assertFalse(found('#clean', 'dirty'))
        self.assertFalse(found('#clean', 'herb'))
        self.assertFalse(found('#clean', 'named'))
        self.assertTrue(found('#dirty', 'dirty'))
        self.assertTrue(found('#dirty', 'fusion'))
        self.assertFalse(found('#dirty', 'clean'))
        self.assertFalse(found('#dirty', 'herb'))
        self.assertTrue(found('stone', 'dirty'))
        self.assertEqual(lua.eval('GlobalBank.Matches(holder, "#clean")'), 1)
        self.assertEqual(lua.eval('GlobalBank.Matches(holder, "#dirty")'), 2)
        self.assertEqual(lua.eval('GlobalBank.Matches({name = "Bob", bag = {herb}}, "#dirty")'), None)
        lua.execute('GlobalBank.Changed = function() end; GlobalBank.SetSearch("  #CLEAN ")')
        self.assertEqual(lua.eval('GlobalBank.search'), '#clean')

    def test_the_account_list_class_and_game_tooltips_are_saved(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Mage' end
          UnitClassToken=function() return 'MAGE' end
          UnitLevel=function() return 60 end
          TEXT=function(key) return key end
          LOGCHAR_ROSTER={'Other', 'Example', 'Third'}
          reads=0
          local function line(text, r, g, b)
            return {IsVisible=function() return text ~= nil end, GetText=function() return text end, GetColor=function() return r, g, b end}
          end
          GlobalBankTipReader={SetHyperLink=function(self, link) reads=reads+1; asked=link end, Hide=function() end}
          GlobalBankTipReaderTextLeft1=line('|cffa864a8Sword +3|r')
          GlobalBankTipReaderTextRight1=line(nil)
          GlobalBankTipReaderTextLeft2=line('Stamina +5', 0.2, 1, 0.2)
          GlobalBankTipReaderTextRight2=line('Monk V=x', 1, 1, 1)
          GlobalBankTipReaderTextLeft3=line(nil)
          GlobalBankTipReaderTextRight3=line(nil)
          LINKS={'|Hitem:34182 3 74000a5f cfa0cc40 0 0 0 0 0 0 251c 967d|h|cffc805f8[Staff]|r|h', '|Hitem:30d40 1 0|h|cffffffff[Plain]|r|h'}
          GetBagItemInfo=function(i) if LINKS[i] then return i, 'icon', 'Item' .. i, 1 end end
          GetBagItemLink=function(i) return LINKS[i] end
          GetBagCount=function() return 2, 30, 180 end
          GlobalBank.ReadMoney=function() return 7 end
          GlobalBank.Snapshot(false,false)
          parsed=GlobalBank.Parse(GlobalBank_Char)
        """)
        self.assertEqual(lua.eval('parsed.clsToken'), 'MAGE')
        self.assertEqual(lua.eval('table.concat(parsed.roster, ",")'), 'Other,Example,Third')
        self.assertEqual(lua.eval('GlobalBank.Serialize(parsed)'), lua.eval('GlobalBank_Char'))
        self.assertEqual(lua.eval('asked'), '|Hitem:34182 3 74000a5f cfa0cc40 0 0 0 0 0 0 251c 967d|h|h')
        self.assertEqual(lua.eval('GlobalBank_Tips'), 'B1~a864a8=Sword +3^33ff33=Stamina +5=ffffff=Monk V x')
        self.assertNotIn('Stamina', lua.eval('GlobalBank_Char'))
        # Each link is only read once
        lua.execute('GlobalBank.Snapshot(false,false)')
        self.assertEqual(lua.eval('reads'), 1)
        # A list without this character on it isn't believed
        lua.execute('LOGCHAR_ROSTER={"Someone"}; GlobalBank.chars={}; GlobalBank.Snapshot(false,false)')
        self.assertIsNone(lua.eval('GlobalBank.Parse(GlobalBank_Char).roster'))
        # Without a reader, saving still works
        lua.execute('GlobalBank.tipCache={}; GlobalBankTipReader=nil; GlobalBank.Snapshot(false,false)')
        self.assertEqual(lua.eval('GlobalBank_Tips'), '')

    def test_hovering_an_item_uses_the_game_tooltip(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute(SOURCE.with_name('GlobalBankUI.lua').read_text(encoding='utf-8'))
        lua.execute("""
          tipTitle=nil; asked=nil; lines={}
          GameTooltipTextLeft1={GetText=function() return tipTitle end}
          GameTooltip={SetOwner=function() end, Show=function() end,
            SetHyperLink=function(self, link) asked=link; if failLink then error('no') end; if hasTitle then tipTitle='From the game' end end,
            SetText=function(self, text) tipTitle=text end,
            AddLine=function(self, text) lines[#lines+1]=text end}
          ITEMS={{id='211000', name='Sword', count=1, slot=4, gear={link='33a18 3 5f'}},
                 {id='200000', name='Herb', count=5, slot=2}, {id='n:Odd', name='Odd', count=1, slot=3}}
          GlobalBank.cells=ITEMS
          GlobalBank.gridOffset, GlobalBank.COLS, GlobalBank.tab = 0, 10, 'bag'
          hasTitle=true
        """)
        lua.execute('GlobalBank.OnItemEnter({}, 1)')
        self.assertEqual(lua.eval('asked'), '|Hitem:33a18 3 5f|h|h')
        self.assertEqual(lua.eval('tipTitle'), 'From the game')
        lua.execute('tipTitle=nil; GlobalBank.OnItemEnter({}, 2)')
        self.assertEqual(lua.eval('asked'), '|Hitem:30d40|h|h')
        self.assertEqual(lua.eval('lines[#lines-1]'), 'Count: 5')
        # With no ID, or if the game can't show it, the saved name still shows
        lua.execute('tipTitle=nil; asked=nil; GlobalBank.OnItemEnter({}, 3)')
        self.assertIsNone(lua.eval('asked'))
        self.assertEqual(lua.eval('tipTitle'), 'Odd')
        lua.execute('tipTitle=nil; failLink=true; GlobalBank.OnItemEnter({}, 1)')
        self.assertEqual(lua.eval('tipTitle'), 'Sword')

    def test_a_closed_bank_read_at_login_counts_when_the_bank_is_known(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Warrior' end
          UnitLevel=function() return 60 end
          GlobalBank.ReadBag=function() return {}, 0 end
          GlobalBank.ReadMoney=function() return 0 end
          bankSize=0
          GetBankNumItems=function() return bankSize end
          GetBankItemInfo=function() return nil end
          GlobalBank.Snapshot(true,false)
          before=GlobalBank.Parse(GlobalBank_Char)
          bankSize=80
          GlobalBank.Snapshot(true,false)
          after=GlobalBank.Parse(GlobalBank_Char)
        """)
        # no bank data at all: the bank stays "not seen yet"
        self.assertIsNone(lua.eval('before.bank'))
        # the game knows the bank's size: an empty bank is saved as empty
        self.assertEqual(lua.eval('#after.bank'), 0)
        self.assertEqual(lua.eval('after.bankMax'), 80)

    def test_what_is_worn_comes_from_its_tooltip_and_round_trips(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Mage' end
          UnitLevel=function() return 100 end
          GlobalBank.ReadBag=function() return {}, 0 end
          GlobalBank.ReadMoney=function() return 0 end
          SLOTS={HeadSlot=0, NecklaceSlot=8, MainHandSlot=15}
          GetInventorySlotInfo=function(name) return SLOTS[name], 'bg' end
          WORN={[0]='interface/icons/eq_head', [15]='interface/icons/wp_staff'}
          GetInventoryItemTexture=function(unit, id) return WORN[id] end
          GetInventoryItemDurable=function(unit, id) return 118.4, 120, 'Plain name' end
          GetInventoryItemCount=function() return 0 end
          GetInventoryItemQuality=function(unit, id) return id == 15 and 4 or 2 end
          local function line(text) return {IsVisible=function() return text ~= nil end, GetText=function() return text end, GetColor=function() return 1, 1, 1 end} end
          GlobalBankTipReader={SetInventoryItem=function(self, unit, id) asked=id; GlobalBankTipReaderTextLeft1=line(id == 15 and '|cffc805f8Staff of Ash + 12|r' or 'Hood') end,
            SetHyperLink=function() end, Hide=function() end}
          GlobalBankTipReaderTextRight1=line(nil)
          GlobalBankTipReaderTextLeft2=line('Tier 9')
          GlobalBankTipReaderTextRight2=line('Durability 118/120')
          GlobalBankTipReaderTextLeft3=line(nil)
          GlobalBankTipReaderTextRight3=line(nil)
          GlobalBank.Snapshot(false,false)
          parsed=GlobalBank.Parse(GlobalBank_Char)
        """)
        self.assertEqual(lua.eval('#parsed.equip'), 2)
        self.assertEqual(lua.eval('parsed.equip[1].where'), 'Head')
        self.assertEqual(lua.eval('parsed.equip[1].name'), 'Hood')
        # The plus is on the tooltip's first line, not in the name
        self.assertEqual(lua.eval('parsed.equip[2].name'), 'Staff of Ash')
        self.assertEqual(lua.eval('parsed.equip[2].slot'), 15)
        self.assertEqual(lua.eval('parsed.equip[2].dura'), 118)
        self.assertEqual(lua.eval('parsed.equip[2].maxDura'), 120)
        self.assertEqual(lua.eval('parsed.equip[2].quality'), 4)
        self.assertEqual(lua.eval('parsed.equip[2].count'), 1)
        self.assertEqual(lua.eval('GlobalBank.Serialize(parsed)'), lua.eval('GlobalBank_Char'))
        self.assertIn('`W~2`E~0~1~Head~Hood~interface/icons/eq_head~118~120~2', lua.eval('GlobalBank_Char'))
        tips = lua.eval('GlobalBank_Tips')
        self.assertTrue(tips.startswith('E0~ffffff=Hood^ffffff=Tier 9=ffffff=Durability 118/120`E15~c805f8=Staff of Ash + 12^'), tips)
        # Nothing worn is still recorded as read; a client that can't say leaves what was saved alone
        lua.execute('WORN={}; GlobalBank.Snapshot(false,false); empty=GlobalBank.Parse(GlobalBank_Char)')
        self.assertEqual(lua.eval('#empty.equip'), 0)
        lua.execute('WORN={[8]="interface/icons/neck"}; GlobalBank.Snapshot(false,false); GetInventorySlotInfo=nil; GlobalBank.Snapshot(false,false); kept=GlobalBank.Parse(GlobalBank_Char)')
        self.assertEqual(lua.eval('kept.equip[1].where'), 'Necklace')
        # A snapshot from before equipment was read has none, which isn't the same as nothing worn
        self.assertIsNone(lua.eval('GlobalBank.Parse("GB1~Old~Warrior~40~0~0~0~0~x").equip'))

    def test_the_mailbox_and_the_mail_sent_are_kept(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
          sent={}
          SendMail=function(to, subject, body) sent[#sent+1]=to end
          SetSendMailMoney=function() end
          SetSendMailCOD=function() end
          CloseMail=function() MAILS={} end
        """)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          os.time=function() return 1800000000 end
          UnitName=function() return 'Example' end
          GlobalBank.OnEvent('VARIABLES_LOADED')
          MAILS={{nil, 'Alt', 'Gold', false, 'copper', 5000, 1.5, 0, 0, true, false},
                 {nil, 'Shop', 'Gems', false, 'account', 30, 0.25, 0, 0, false, false},
                 {nil, 'Trader', 'Pay me', true, 'copper', 900, 2, 0, 1, false, true}}
          GetInboxNumItems=function() return #MAILS end
          GetInboxHeaderInfo=function(i) if arrived then return unpack(MAILS[i]) end end
          GetSendMailMultiItemEnable=function() return false end
          GetSendMailItem=function() return 'Herb', 'icon', 3 end
          clockNow=100
          GetTime=function() return clockNow end
          GlobalBank.OnEvent('MAIL_SHOW')
          GlobalBank.OnUpdate(3)
        """)
        self.assertIsNone(lua.eval('GlobalBank.mailbox'), "the list is still on its way")
        lua.execute("arrived=true; GlobalBank.OnEvent('MAIL_INBOX_UPDATE'); for _ = 1, 9 do GlobalBank.OnUpdate(1) end")
        self.assertEqual(lua.eval('GlobalBank_Mail'),
            'I~1800000000~3`N~Alt~Gold~5000~0~0~0~2160~`N~Shop~Gems~0~30~0~0~360~u`N~Trader~Pay me~0~0~900~1~2880~ur')
        # Money set just before SendMail goes with it, once the server says it went; the list is written once the
        # burst of mail is over (or the mailbox closes, or the game saves)
        lua.execute("""
          SetSendMailMoney(250000, 0)
          SendMail('Bank~1', 'Some gold', '')
          GlobalBank.OnEvent('MAIL_SEND_SUCCESS')
        """)
        self.assertEqual(lua.eval('sent[1]'), 'Bank~1')
        self.assertFalse(lua.eval('GlobalBank_Mail').endswith('Herb x3~1~Herb**3*icon*0*0**'))
        lua.execute('GlobalBank.OnUpdate(6)')
        self.assertTrue(lua.eval('GlobalBank_Mail').endswith('`O~1800000000~Bank1~Some gold~250000~0~0~Herb x3~1~Herb*n:Herb*3*icon*0*0**'))
        # A mail that failed isn't kept. The game keeps its money for the next one, sent 10 s later: same send
        lua.execute("""
          SetSendMailMoney(7, 0)
          SendMail('Other', 'No', '')
          GlobalBank.OnEvent('MAIL_FAILED')
          GetSendMailItem=function() return nil end
          clockNow=110
          SendMail('Other', 'Letter', '')
          GlobalBank.OnEvent('MAIL_SEND_SUCCESS')
          CloseMail()
        """)
        self.assertTrue(lua.eval('GlobalBank_Mail').endswith('`O~1800000000~Other~Letter~7~0~0~~1~'))
        self.assertEqual(lua.eval('GlobalBank_Mail').count('`O~'), 2)
        # At the next visit to the mailbox a new send starts
        lua.execute("GlobalBank.OnEvent('MAIL_SHOW'); SendMail('Other', 'Later', ''); GlobalBank.OnEvent('MAIL_SEND_SUCCESS'); GlobalBank.Flush()")
        self.assertTrue(lua.eval('GlobalBank_Mail').endswith('`O~1800000000~Other~Later~0~0~0~~2~'))
        # Only the newest are kept, and they come back after a reload
        lua.execute("""
          for i = 1, 2405 do SendMail('Alt', 'n' .. i, ''); GlobalBank.OnEvent('MAIL_SEND_SUCCESS') end
          GlobalBank.SaveMail()
          saved=GlobalBank_Mail
          GlobalBank.LoadMail()
          GlobalBank.SaveMail()
        """)
        saved = lua.eval('saved')
        self.assertEqual(lua.eval('GlobalBank_Mail'), saved)
        self.assertEqual(saved.count('`O~'), 2400)
        self.assertEqual(saved.split('`O~')[1], '1800000000~Alt~n6~0~0~0~~2~')
        self.assertTrue(saved.endswith('`O~1800000000~Alt~n2405~0~0~0~~2~'))
        self.assertTrue(saved.startswith('I~1800000000~3`N~Alt~Gold~'))
        self.assertEqual((lua.eval('GlobalBank.mailbox.mails'), lua.eval('GlobalBank.mailbox.gold'), lua.eval('GlobalBank.mailNumber')), (3, 5000, 2))
        # Records from before send numbers still read and save as they were
        lua.execute("GlobalBank_Mail='O~5~Alt~Old~1~0~0~Herb'; GlobalBank.LoadMail(); GlobalBank.SaveMail()")
        self.assertEqual(lua.eval('GlobalBank_Mail'), 'O~5~Alt~Old~1~0~0~Herb')

    def test_sent_mail_keeps_its_items_stats_and_the_clock_time(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
          SendMail=function() end
          ClickSendMailItemButton=function() end
          SetSendMailMoney=function() end
          SetSendMailCOD=function() end
        """)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          os=nil
          CherrysClock={UTC=function() return 1800000123.6 end}
          GetTime=function() return 5 end
          GlobalBank.OnEvent('VARIABLES_LOADED')
          NAMES={Sys511040_name='Genius I', Sys511904_name='Devour V', Sys520074_name='Quick II', Sys500102_name='Wisdom V'}
          TEXT=function(key) return NAMES[key] or key end
          LINKS={[12]='|Hitem:34182 3 74000a5f cfa0cc40 0 0 7ef8a 0 0 0 251c 967d|h|cffc805f8[Craft Crystal Staff]|r|h',
                 [13]='|Hitem:3185d 3 0 66 0 0|h|cffffffff[Mana Stone Tier 6]|r|h'}
          GetBagItemLink=function(i) return LINKS[i] end
          cursor=12
          GetCursorItemInfo=function() return cursor end
          GetSendMailMultiItemEnable=function() return true end
          SLOTS={}
          GetSendMailItem=function(i) local s = SLOTS[i]; if s then return s[1], s[2], s[3] end end
          ClickSendMailItemButton(1); SLOTS[1]={'Craft Crystal Staff', 'interface/icons/wp_staff', 1}
          cursor=13
          ClickSendMailItemButton(2); SLOTS[2]={'Mana Stone Tier 6', 'interface/icons/power stone', 2}
          SendMail('Alt', 'Gear', '')
          GlobalBank.OnEvent('MAIL_SEND_SUCCESS')
        """)
        mail = lua.eval('GlobalBank.mailNew[1]').split('~')
        self.assertEqual(mail[1], '1800000123')
        self.assertEqual(mail[7], 'Craft Crystal Staff, Mana Stone Tier 6 x2')
        self.assertEqual(mail[9],
            'Craft Crystal Staff*213378*1*interface/icons/wp_staff*0*0*Genius I;Devour V*Quick II^Mana Stone Tier 6*202845*2*interface/icons/power stone*0*0*Wisdom V*')
        # The send slots are forgotten once the mail went
        self.assertIsNone(lua.eval('GlobalBank.mailAttached[1]'))

    def test_mail_of_the_same_name_on_another_server_waits_for_it(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          GlobalBank_Char='GB1~Example~Mage~10~0~0~0~0~x`S~Kerub'
          GlobalBank_Mail='I~5~0'
          server='Aynara'
          GetServerName=function() return server end
          GlobalBank.LoadMail()
          GlobalBank.SettleServer()
        """)
        self.assertIsNone(lua.eval('GlobalBank_Mail'))
        self.assertIsNone(lua.eval('GlobalBank.mailbox'))
        self.assertEqual(lua.eval('GlobalBank_MailOthers.Kerub'), 'I~5~0')
        lua.execute("""
          GlobalBank_Char='GB1~Example~Mage~10~0~0~0~0~x`S~Aynara'
          GlobalBank_Mail='O~9~Alt~Hi~0~0~0~'
          server='Kerub'; GlobalBank.settled=nil
          GlobalBank.SettleServer()
        """)
        self.assertEqual(lua.eval('GlobalBank_Mail'), 'I~5~0')
        self.assertEqual(lua.eval('GlobalBank_MailOthers.Aynara'), 'O~9~Alt~Hi~0~0~0~')
        self.assertEqual(lua.eval('GlobalBank.mailbox.text'), 'I~5~0')

    def test_known_mailbox_without_os_table_still_saves(self):
        # This client has no os table; reading the mailbox's date once stopped every snapshot.
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Example' end
          UnitClass=function() return 'Druid' end
          UnitLevel=function() return 1 end
          GlobalBank.ReadBag=function() return {}, 0 end
          GlobalBank.ReadMoney=function() return 5 end
          GlobalBank_Mail='I~0~1`N~RoM Team~Hi~0~0~0~1~100~u'
          GlobalBank.LoadMail()
          os=nil
          GlobalBank.Snapshot(false,false)
        """)
        self.assertEqual(lua.eval('GlobalBank.Parse(GlobalBank_Char).name'), 'Example')
        self.assertEqual(lua.eval('GlobalBank.Parse(GlobalBank_Char).mail.mails'), 1)

    def test_snapshot_left_by_the_previous_character_is_dropped(self):
        # Switching characters keeps the Lua state; a character with no data of its own starts with the last one's.
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(SOURCE.read_text(encoding='utf-8'))
        lua.execute("""
          UnitName=function() return 'Modulus' end
          GlobalBank_Char='GB1~Friar~Druid~1~100~60~300~1~'
          GlobalBank_Tips='E3~x'
          GlobalBank_Mail='I~0~1`N~RoM Sweetheart~Hi~0~0~0~1~100~u'
          GlobalBank.IsOn=function() return true end
          GlobalBank.HelperState=function() end
          GlobalBank.OnEvent('VARIABLES_LOADED')
        """)
        self.assertIsNone(lua.eval('GlobalBank_Char'))
        self.assertIsNone(lua.eval('GlobalBank_Mail'))
        self.assertIsNone(lua.eval('GlobalBank.mailbox'))
        self.assertIsNone(lua.eval('GlobalBank.chars.Friar'))
        # Its own snapshot (any case) is kept
        lua.execute("GlobalBank_Char='GB1~modulus~Druid~1~100~60~300~1~'; GlobalBank_Mail='I~0~0'")
        self.assertFalse(lua.eval('GlobalBank.DropInherited()'))
        self.assertIsNotNone(lua.eval('GlobalBank_Mail'))

if __name__ == '__main__': unittest.main()
