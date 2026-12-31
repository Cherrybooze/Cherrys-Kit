"""Cherry's Grid: where the frames sit, which profile the options window changes, click bindings for all
classes, and what a member shows after a class swap or when another player takes the slot."""

from pathlib import Path
import re
import unittest

from lupa.lua51 import LuaRuntime

from font_widths import FontWidths, GAME_FONT
import xml_templates


SOURCE = Path(__file__).resolve().parents[1] / "Interface/AddOns/CherrysKit/CherrysGrid"
FILES = ("Core.lua", "Roster.lua", "Auras.lua", "Statuses.lua", "Frames.lua", "Layout.lua", "Clicks.lua",
         "MouseActions.lua", "Mouse.lua", "Tooltip.lua", "Menu.lua", "Options.lua", "Probe.lua")

CLIENT = r'''
messages, clock, scale = {}, 0, 1
DEFAULT_CHAT_FRAME = { AddMessage = function(_, msg) messages[#messages + 1] = msg end }
function SaveVariables() end
function GetTime() return clock end
function GetUIScale() return scale end
-- as in the client: the screen in pixels, whatever the UI scale is
function GetScreenWidth() return 1920 end
function GetScreenHeight() return 1080 end

-- unit -> { name, class, sub, hp, maxhp, buffs, far }; "far" has no figure in the client's view
units = {}
target = nil
local function find(unit) if unit == "target" then return target end return units[unit] end
local function field(key, default)
  return function(unit) local u = find(unit); if u and u[key] ~= nil then return u[key] end return default end
end
UnitName = field("name")
UnitHealth, UnitMaxHealth = field("hp", 0), field("maxhp", 0)
UnitMana, UnitMaxMana = field("mp", 0), field("maxmp", 0)
UnitSkill, UnitMaxSkill = field("sp", 0), field("maxsp", 0)
function UnitManaType() return 1 end
function UnitSkillType() return 2 end
function UnitClassToken(unit) local u = find(unit); if u then return u.class, u.sub end end
UnitClass = UnitClassToken
function UnitIsDeadOrGhost(unit) local u = find(unit); return u and u.hp == 0 or false end
-- both seen: the client says whether they are one; else nil
function UnitIsUnit(a, b)
  local x, y = find(a), find(b)
  if x and y and not x.far and not y.far then return x == y end
end
function UnitBuff(unit, i)
  local u = find(unit); local b = u and u.buffs and u.buffs[i]
  if b then return b.name, "icon", b.stacks or 0, b.id end
end
function UnitBuffLeftTime(unit, i) local u = find(unit); return u.buffs[i].left end
function UnitDebuff() end
raidSize, partySize = 0, 0
function GetNumRaidMembers() return raidSize end
function GetNumPartyMembers() return partySize end
function GetRaidMember(i) local u = units["raid" .. i]; if u then return u.name, true end end
function GetPartyMember(i) local u = units["party" .. i]; if u then return u.name, true end end

local Frame = {}
Frame.__index = Frame
function Frame:GetName() return self.name end
function Frame:IsVisible() return self.visible end
function Frame:Show() self.visible = true end
function Frame:Hide() self.visible = false end
function Frame:SetText(text) self.text = text end
function Frame:GetText() return self.text or "" end
function Frame:SetChecked(on) self.checked = on end
function Frame:SetAnchor(point, relPoint, to, x, y) self.x, self.y = x, y end
function Frame:SetWidth(w) self.w = w end
function Frame:SetHeight(h) self.h = h end
function Frame:SetColor() end
function newFrame(name) _G[name] = setmetatable({ name = name, visible = false }, Frame) end

for _, name in ipairs({ "UIParent", "CGrid_Layout", "CGrid_LayoutBg", "CGrid_Tab", "CGrid_TabBg", "CGrid_TabText",
  "CGrid_Options", "CGrid_OptionsTitle", "CGrid_OptionsHint", "CGrid_OptionsScroll" }) do newFrame(name) end
for i = 1, 48 do
  newFrame("CGrid_Unit" .. i)
  for _, part in ipairs({ "Bg", "BarBg", "Bar", "Mana", "Skill", "Flash", "Hover", "BorderT", "BorderB", "BorderL", "BorderR",
    "CornerTL", "CornerTR", "CornerBL", "CornerBR", "Icon", "IconStack", "IconTime", "Text", "Text2", "Text3",
    "Buff1", "Buff2", "Buff3", "Debuff1", "Debuff2", "Debuff3", "Debuff4", "Debuff1Time", "Debuff2Time", "Debuff3Time",
    "Debuff4Time", "Spot1", "Spot2", "Spot3" }) do newFrame("CGrid_Unit" .. i .. part) end
end
for i = 1, 20 do
  newFrame("CGrid_OptRow" .. i)
  for _, part in ipairs({ "Label", "Check", "Minus", "Value", "Plus", "Choice", "Edit", "Swatch" }) do
    newFrame("CGrid_OptRow" .. i .. part)
  end
end

function member(name, class, sub, hp)
  return { name = name, class = class or "WARRIOR", sub = sub or "KNIGHT", hp = hp or 1000, maxhp = 1000, mp = 50, maxmp = 100 }
end
function tick(seconds) for i = 1, seconds * 10 do clock = clock + 0.1; CherrysGrid.OnUpdate(0.1) end end
'''

HELPERS = r'''
-- the row with this label on the page shown now, and its number on screen
function rowOf(label)
  local O = CherrysGrid.Options
  for i, d in ipairs(O.rows) do
    local text = type(d.label) == "function" and d.label() or d.label
    if text == label then
      if i > O.scroll + O.ROWS then O.scroll = i - O.ROWS; O.Draw() end
      return d, i - O.scroll
    end
  end
  error("no row " .. label)
end
-- picks an entry of a choice row, as its menu does
function pick(label, value)
  local O = CherrysGrid.Options
  local d, i = rowOf(label)
  CherrysGrid.Menu.Open = function(_, items, onPick)
    for _, item in ipairs(items) do if item.value == value then return onPick(item.value, item) end end
    error("no entry " .. tostring(value) .. " in " .. label)
  end
  O.Click(i, "choice", _G["CGrid_OptRow" .. i .. "Choice"])
end
function press(label) local _, i = rowOf(label); CherrysGrid.Options.Click(i, "choice", _G["CGrid_OptRow" .. i .. "Choice"]) end
function type_(label, text, enter)
  local _, i = rowOf(label)
  _G["CGrid_OptRow" .. i .. "Edit"]:SetText(text)
  if enter then CherrysGrid.Options.Click(i, "edit") end
end
function page(key)
  local O = CherrysGrid.Options
  for i, p in ipairs(O.PAGES) do if p.key == key then CGrid_Options:Show(); O.Nav(i) end end
end
function box() -- the layout on screen, in pixels: left, top, right, bottom
  local f = CGrid_Layout
  return f.x * scale, f.y * scale, (f.x + f.w) * scale, (f.y + f.h) * scale
end
'''


class GridTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(CLIENT)
        for name in FILES:
            self.lua.execute((SOURCE / name).read_text(encoding="utf-8-sig"))
        self.lua.execute(HELPERS)
        self.g = self.lua.globals()
        self.lua.execute('units.player = member("Me", "AUGUR", "DRUID"); units.pet = nil')

    def start(self, then=""):
        """Starts the addon as at login."""
        self.lua.execute('CherrysGrid.OnEvent("VARIABLES_LOADED"); tick(2)')
        self.assertTrue(self.g.CherrysGrid.ready)
        self.lua.execute(then)

    def party(self, count=3):
        self.lua.execute("partySize = %d" % (count + 1))
        for i in range(1, count + 1):
            self.lua.execute('units.party%d = member("Friend%d")' % (i, i))

    def box(self):
        return [round(v, 3) for v in self.g.box()]


class PositionTests(GridTests):
    CORNERS = ("TOPRIGHT", "BOTTOMRIGHT", "BOTTOMLEFT", "TOPLEFT")

    def test_grow_from_keeps_the_frames_where_they_are(self):
        for scale in (1, 0.8):
            with self.subTest(scale=scale):
                self.setUp()
                self.g.scale = scale
                self.party()
                self.start()
                before = self.box()
                for corner in self.CORNERS:
                    self.lua.execute('page("layout"); pick("Grow from", "%s")' % corner)
                    self.assertEqual(self.g.CherrysGrid.P.anchor, corner)
                    self.assertEqual(self.box(), before, corner)

    def test_the_chosen_corner_stays_when_someone_joins(self):
        self.party(2)
        self.start('page("layout")')
        self.lua.execute('pick("Grow from", "BOTTOMRIGHT")')
        before = self.box()
        self.party(5)
        self.lua.execute("tick(2)")
        after = self.box()
        self.assertEqual(after[2:], before[2:])
        self.assertLess(after[1], before[1])

    def test_middle_of_the_screen_from_every_corner(self):
        for way in ('CherrysGrid.Command("reset")', 'page("layout"); press("Move to the middle of the screen")'):
            for corner in self.CORNERS:
                for scale in (1, 0.8):
                    with self.subTest(way=way, corner=corner, scale=scale):
                        self.setUp()
                        self.g.scale = scale
                        self.party(5)
                        self.start('page("layout")')
                        self.lua.execute('CherrysGrid.P.x, CherrysGrid.P.y = 5000, -900; pick("Grow from", "%s")' % corner)
                        self.lua.execute(way)
                        left, top, right, bottom = self.box()
                        self.assertAlmostEqual(left + right, 1920, places=2)
                        self.assertAlmostEqual(top + bottom, 1080, places=2)

    def test_grow_from_while_nobody_is_shown_starts_where_the_frames_would_have(self):
        self.lua.execute("CherrysGrid_DB = { profiles = { Default = { showSolo = false, separatedLayout = true } } }")
        self.start()
        self.assertFalse(self.g.CGrid_Layout.visible)
        self.lua.execute('page("layout"); pick("Grow from", "BOTTOMRIGHT")')
        self.party(5)
        self.lua.execute("tick(2)")
        self.assertTrue(self.g.CGrid_Layout.visible)
        self.assertEqual(self.box()[:2], [300, 300])


class ProfileTests(GridTests):
    def start_with_two_profiles(self, key):
        self.lua.execute('''
          CherrysGrid_DB = { chars = { Me = { solo = "Default", party = "Dungeon", raid = "Default" } }, profiles = {
            Default = { separatedLayout = true, debuffList = "solo list", hotList = "solo hots" },
            Dungeon = { separatedLayout = true, debuffList = "party list", hotList = "party hots" } } }''')
        self.start('page("%s")' % key)

    def test_debuffs_page_follows_the_profile_of_the_group(self):
        self.start_with_two_profiles("debuffs")
        self.assertEqual(self.lua.eval('(rowOf("Priority list").get())'), "solo list")
        self.party()
        self.lua.execute("tick(2)")
        _, i = self.g.rowOf("Priority list")
        self.assertEqual(self.g["CGrid_OptRow%dEdit" % i].text, "party list")
        self.lua.execute('type_("Priority list", "changed in the party", true)')
        profiles = self.g.CherrysGrid_DB.profiles
        self.assertEqual(profiles.Default.debuffList, "solo list")
        self.assertEqual(profiles.Dungeon.debuffList, "changed in the party")

    def test_buffs_page_follows_the_profile_of_the_group(self):
        self.start_with_two_profiles("buffs")
        # a list opened before the group changed still writes into the profile in use
        self.lua.execute('heldRow = rowOf("Heals over time"); heldWatch = rowOf("Buff or debuff")')
        self.party()
        self.lua.execute('tick(2); heldRow.set("party change"); heldWatch.set("Poison")')
        profiles = self.g.CherrysGrid_DB.profiles
        self.assertEqual(profiles.Default.hotList, "solo hots")
        self.assertEqual(profiles.Default.watches[1].name, "")
        self.assertEqual(profiles.Dungeon.hotList, "party change")
        self.assertEqual(profiles.Dungeon.watches[1].name, "Poison")

    def test_a_new_profile_takes_the_name_without_enter(self):
        self.start('page("profiles")')
        self.lua.execute('type_("Name", "  Raids "); press("Create")')
        self.assertIsNotNone(self.g.CherrysGrid_DB.profiles["Raids"])
        self.assertIn('profile "Raids" made', self.g.messages[len(self.g.messages)])


class ClickPageTests(GridTests):
    def test_all_classes_shows_and_changes_its_own_bindings(self):
        self.lua.execute('''CherrysGrid_DB = { bindings = {
          ["AUGUR/DRUID"] = { LBUTTON = { type = "target", act = "kitty", kitty = "ds_heal" } },
          ["*"] = { LBUTTON = { type = "assist" } } } }''')
        self.start('page("clicks")')
        self.assertEqual(self.lua.eval('(rowOf("1st action").text())'), "Target")
        self.lua.execute('pick("Bindings for", "all")')
        self.assertEqual(self.lua.eval('(rowOf("1st action").text())'), "Assist (target their target)")
        self.assertEqual(self.lua.eval('(rowOf("2nd action").text())'), "Nothing")
        line = self.lua.eval("CherrysGrid.Options.rows[5].label()")
        self.assertIn("Assist", line)
        self.assertIn("this class has its own", line)
        self.assertIn("No key:  Assist (target their target)", self.all_labels())
        self.lua.execute('pick("1st action", "follow")')
        bindings = self.g.CherrysGrid_DB.bindings
        self.assertEqual(bindings["*"].LBUTTON.type, "follow")
        self.assertIsNone(bindings["*"].LBUTTON.kitty)
        self.assertEqual(bindings["AUGUR/DRUID"].LBUTTON.kitty, "ds_heal")
        # what a click does is still this class's binding
        self.assertEqual(self.g.CherrysGrid.Clicks.Get("LBUTTON")[0].kitty, "ds_heal")

    def test_this_class_still_starts_from_all_classes(self):
        self.lua.execute('CherrysGrid_DB = { bindings = { ["*"] = { MBUTTON = { type = "assist", delay = 200 } } } }')
        self.start('page("clicks"); pick("Mouse button", "MBUTTON")')
        self.assertIn("(from All classes)", self.lua.eval("CherrysGrid.Options.rows[5].label()"))
        self.lua.execute('pick("1st action", "follow")')
        own = self.g.CherrysGrid_DB.bindings["AUGUR/DRUID"].MBUTTON
        self.assertEqual((own.type, own.delay), ("follow", 200))
        self.assertEqual(self.g.CherrysGrid_DB.bindings["*"].MBUTTON.type, "assist")

    def all_labels(self):
        self.lua.execute('''labels = {}
          for i, d in ipairs(CherrysGrid.Options.rows) do labels[i] = type(d.label) == "function" and d.label() or d.label end''')
        return list(self.g.labels.values())


class TextTests(GridTests):
    """The client writes as many lines as a label's box is high and ends the rest with three dots."""
    KITTY = "Kitty = { VERSION = '1.7.22', attack = function() end%s }"

    def setUp(self):
        super().setUp()
        self.font = FontWidths(SOURCE.parent / "UltimateMailMod/Fonts/FiraSans-Medium.ttf")
        self.boxes = {}
        for node in xml_templates.parse(SOURCE / "CherrysGrid.xml").iter():
            size = node.find("{*}Size/{*}AbsDimension")
            if node.get("name") and size is not None:
                height = node.find("{*}FontHeight/{*}AbsValue")
                self.boxes[node.get("name")] = (float(size.get("x")), float(size.get("y")),
                                                float(height.get("val")) if height is not None else 12)

    def check(self, name, text, around=0):
        """The text drawn in this box, with room for the button's own edge around it."""
        width, height, size = self.boxes[name]
        width = (self.g[name].w or width) - around
        lines = max(1, int(height / size + 0.1))
        text = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", text or "")
        if self.font.lines(text, size * GAME_FONT, width) > lines:
            self.cut.append(f"{name} ({width:.0f} wide): {text}")

    def check_page(self):
        options = self.g.CherrysGrid.Options
        for start in range(0, max(1, len(options.rows)), options.ROWS):
            options.scroll = start
            options.Draw()
            for i in range(1, options.ROWS + 1):
                row = f"CGrid_OptRow{i}"
                if not self.g[row].visible:
                    continue
                self.check(row + "Label", self.g[row + "Label"].text)
                if self.g[row + "Choice"].visible:
                    self.check(row + "Choice", self.g[row + "Choice"].text, 12)
                options.Enter(i)
                self.check("CGrid_OptionsHint", self.g.CGrid_OptionsHint.text)

    def test_no_line_of_the_options_window_is_cut_off(self):
        self.cut = []
        for kitty in ("", self.KITTY % "", self.KITTY % ", attackOn = function() end"):
            self.lua.execute(kitty)
            self.start()
            self.lua.execute("CherrysGrid.Mouse.SetOn(true)")
            for page in [page.key for page in self.g.CherrysGrid.Options.PAGES.values()]:
                self.lua.execute('page("%s")' % page)
                self.check_page()
        for status in self.g.CherrysGrid.Statuses.LIST.values():
            self.lua.execute('page("statuses"); pick("Status", "%s")' % status.key)
            self.check_page()
        for button in self.g.CherrysGrid.Clicks.BUTTONS.values():
            for action in self.g.CherrysGrid.Clicks.ACTIONS.values():
                self.lua.execute('page("clicks"); pick("Mouse button", "%s"); pick("1st action", "%s")' % (button.key, action.key))
                self.check_page()
        self.assertEqual(sorted(set(self.cut)), [])

    def test_a_line_of_text_has_the_whole_row_and_a_setting_leaves_room_for_its_control(self):
        self.start('page("frame")')
        kinds = {"info": 8 + 436, "header": 444, "check": 30 + 414, "number": 8 + 228, "choice": 8 + 228}
        found = set()
        for page in ("frame", "debuffs", "clicks"):
            self.lua.execute('page("%s")' % page)
            for i in range(1, 21):
                row = self.g.CherrysGrid.Options.rows[i]
                label = self.g["CGrid_OptRow%dLabel" % i]
                if row and row.type in kinds:
                    found.add(row.type)
                    self.assertEqual(label.x + label.w, kinds[row.type], row.type)
        self.assertEqual(found, set(kinds))


class MemberTests(GridTests):
    def test_a_class_swap_shows_or_hides_the_mana_bar(self):
        self.party(1)
        self.start()
        mana = self.g.CGrid_Unit2Mana
        self.assertFalse(mana.visible)
        self.lua.execute('''units.party1.class, units.party1.sub = "DRUID", "WARRIOR"
          CherrysGrid.OnEvent("UNIT_CLASS_CHANGED", "party1"); tick(0.2)''')
        self.assertTrue(mana.visible)
        health = self.g.CherrysGrid.Frames.objs[2].health[4]
        self.assertLess(health, 50)
        # far members swap without an event: the next slow redraw finds out
        self.lua.execute('units.party1.class, units.party1.sub = "WARRIOR", "KNIGHT"; tick(1)')
        self.assertFalse(mana.visible)
        self.assertEqual(self.g.CherrysGrid.Frames.objs[2].health[4], 50)

    def test_another_player_in_the_slot_is_not_damage(self):
        self.lua.execute('raidSize = 1; units.raid1 = member("Tank", "KNIGHT", "WARRIOR", 1000)')
        self.start()
        flash = self.g.CherrysGrid.Frames.flash
        self.lua.execute('CherrysGrid.OnEvent("UNIT_HEALTH", "raid1")')
        self.lua.execute('units.raid1 = member("Mage", "MAGE", "DRUID", 400); CherrysGrid.OnEvent("UNIT_HEALTH", "raid1")')
        self.assertIsNone(flash.raid1)
        self.lua.execute('units.raid1.hp = 300; CherrysGrid.OnEvent("UNIT_HEALTH", "raid1")')
        self.assertEqual(flash.raid1.kind, "damage")

    def test_only_the_targeted_pet_of_two_with_one_name_is_marked(self):
        self.party(2)
        self.lua.execute('''CherrysGrid_DB = { profiles = { Default = { separatedLayout = true, showPets = true } } }
          units.party1pet, units.party2pet = member("Wolf"), member("Wolf"); target = units.party2pet''')
        self.start()
        slots = self.g.CherrysGrid.Frames.slotOf
        marked = {u: self.g["CGrid_Unit%dBorderT" % slots[u]].visible for u in ("party1", "party2", "party1pet", "party2pet")}
        self.assertEqual(marked, {"party1": False, "party2": False, "party1pet": False, "party2pet": True})
        # a member too far away for the client to see is still found by name
        self.lua.execute('units.party1.far = true; target = { name = "Friend1", far = true, hp = 1, maxhp = 1 }; tick(1)')
        self.assertTrue(self.g["CGrid_Unit%dBorderT" % slots["party1"]].visible)

    def test_hot_timers_reuse_their_tables(self):
        self.lua.execute('''CherrysGrid_DB = { profiles = { Default = { separatedLayout = true,
          statuses = { hotTimers = { on = true, prio = 99, ind = { text3 = true } } } } } }
          units.player.buffs = { { name = "Recover" }, { name = "Regenerate", left = 14, stacks = 2 } }''')
        self.start()
        self.lua.execute("CherrysGrid.Frames.Draw(1)")
        self.assertRegex(self.g.CGrid_Unit1Text3.text, r"^1\dx2 \+$")
        grown = self.lua.eval('''(function()
          local draw = CherrysGrid.Frames.Draw
          draw(1); draw(1)
          collectgarbage("collect"); collectgarbage("stop")
          local before = collectgarbage("count")
          for i = 1, 200 do draw(1) end
          local after = collectgarbage("count")
          collectgarbage("restart")
          return after - before
        end)()''')
        self.assertLess(grown, 5)  # KB for 200 draws


if __name__ == "__main__":
    unittest.main()
