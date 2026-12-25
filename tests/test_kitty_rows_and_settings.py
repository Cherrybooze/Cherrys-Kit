"""KittyCombo: rows that used to stop or mislead a kitty, the editor's last row, macro text and older settings."""
import re
import unittest
import xml.etree.ElementTree as ET

import test_kitty_startup

GUI = test_kitty_startup.KITTY / "gui"


def click_script(name, button):
    """The OnClick of a button in a gui XML file."""
    for node in ET.parse(GUI / name).getroot().iter():
        if node.tag.endswith("}Button") and node.get("name") == button:
            for script in node.iter():
                if script.tag.endswith("}OnClick"):
                    return script.text
    raise AssertionError(f"{name} has no {button}")


class KittyRowsTests(unittest.TestCase):
    def setUp(self):
        self.lua = test_kitty_startup.KittyStartupTests().runtime()
        self.lua.execute("""
          now = 100
          Kitty.getTime = function() return now end
          said = {}
          Kitty.sendMessage = function(text) said[#said + 1] = tostring(text) end
          Kitty.slotManager, Kitty.macroManager = {}, {}
          Kitty.cooldownManager = Kitty.CooldownManager()
          function engine() return Kitty.ComboManager(Kitty.slotManager, Kitty.cooldownManager, Kitty.macroManager) end
        """)

    def test_a_cast_without_a_cooldown_is_not_on_cooldown(self):
        self.lua.execute("""
          skills = {
            Flame = {isAvailable=true, isSuitSkill=false, remaining=0},
            Slow = {isAvailable=true, isSuitSkill=false, remaining=5},
            Suit = {isAvailable=true, isSuitSkill=true},
          }
          Kitty.SkillManager.fetchSkill = function(name) return skills[name] end
          Kitty.cooldownManager:onCast('Flame')   -- CASTING_START does this for every cast
          Kitty.cooldownManager:onCast('Suit')
          now = 101
          local m = engine()
          assert(not m:canCast({{name='Flame', threshold=0, value=false}}))
          assert(m:canCast({{name='Slow', threshold=0, value=false}}))
          -- a suit skill has no cooldown of its own to read, so its 3 s count for both
          assert(m:canCast({{name='Suit', threshold=0, value=false}}))
          assert(not m:canCast({{name='Suit', threshold=0, value=true}}))
        """)

    def test_suit_skill_cooldown_comes_from_its_slot_on_the_plate(self):
        self.lua.execute("""
          plate = { {'First', 'a', 60, 10}, {'Second', 'b', 30, 20} }
          SkillPlateUpdate = function(slot)
            if slot == -1 then return #plate end
            local s = plate[slot + 1]
            return s[1], s[2], s[3], s[4]
          end
          GetNumSkill = function() return 0 end
          SetSuitSkill_List = function() return 0, 3 end
          learnt = { 'Second', 'Unworn', 'First' }   -- another order than on the plate
          GetSuitSkill_List = function(class, i) return learnt[i + 1], 'icon', i end
          Kitty.SkillManager.invalidateIndex()
          for name, left in pairs({First=10, Second=20}) do
            local lazy = Kitty.SkillManager.fetchSkill(name)
            assert(lazy.remaining == left and lazy.isAvailable, name)
          end
          local unworn = Kitty.SkillManager.fetchSkill('Unworn')
          assert(unworn.remaining == nil and unworn.isAvailable == false)
          local all = Kitty.SkillManager(Kitty.cooldownManager)
          all:update()
          assert(all.skillTable.First.remaining == 10 and all.skillTable.Second.remaining == 20)
        """)

    def test_a_row_for_a_deleted_kitty_is_skipped(self):
        self.lua.execute("""
          Kitty.SkillManager.fetchSkill = function(name) return {isAvailable=true, isSuitSkill=false, remaining=0} end
          list = {info={name='Main', class='any', target='all'},
            {commandType='proc', commandName='Gone'}, {commandType='skill', commandName='Testcut'}}
          Kitty.SettingManager.setting = {command={list}}
          for press = 1, 5 do
            local kind, name = engine():check(list)
            assert(kind == 'skill' and name == 'Testcut')
          end
          assert(#said == 1 and string.find(said[1], 'Gone', 1, true), #said)
          now = 131
          assert(Kitty.Predict.compute('Main', 1)[1].name == 'Testcut' and #said == 1)   -- the tracker only looks
          engine():check(list)
          assert(#said == 2)
        """)

    def test_seconds_below_zero_mean_that_much_or_less_left(self):
        self.lua.execute("""
          function buffs(left) return setmetatable({
              effectNameTable = {Song = {duration=left}}, effectTable = {[501] = {duration=left}},
            }, {__index = Kitty.BuffManager}) end
          Kitty.BuffManager.effectNameList.Song = {id=501, isBuff=true, name='Song'}
          function has(left, kind, threshold, negate)
            local m = setmetatable({playerBuffManager=buffs(left), targetBuffManager=buffs(left)}, {__index=Kitty.ComboManager})
            local name = kind == 'id' and 501 or 'Song'
            local mine = m[negate and 'playerNonEffect' or 'playerEffect'](m, {{effectType=kind, name=name, threshold=threshold}})
            local theirs = m[negate and 'targetNonEffect' or 'targetEffect'](m, {{effectType=kind, name=name, threshold=threshold}})
            assert(mine == theirs)
            return mine
          end
          for _, kind in ipairs({'name', 'id', 'original'}) do
            assert(has(12, kind, 5) and not has(3, kind, 5))          -- more than 5 s left
            assert(has(3, kind, -5) and not has(12, kind, -5), kind)  -- 5 s or less left
            assert(has(12, kind, 0) and has(nil, kind, 0))
            assert(has(nil, kind, 5) and not has(nil, kind, -5))      -- without a time it never runs out
            assert(not has(12, kind, -5, true) and not has(3, kind, -5, true))  -- "don't have it"
          end
          local none = setmetatable({effectNameTable={}, effectTable={}}, {__index=Kitty.BuffManager})
          assert(not none:hasEffectByName('Song', -5) and not none:hasEffectById(501, -5) and not none:hasEffect('Song', -5))
        """)

    def test_autoshot_without_setaction_costs_no_press(self):
        self.lua.execute("""
          UnitClassToken = function() return 'RANGER', 'MAGE' end
          SetAction = nil
          GetActionInfo = function(slot) if slot < 80 then return 'other' end end
          UseAction = function() error('nothing to use') end
          Kitty.autoshotSlot, Kitty.autoshotMissing = nil, false
          Kitty.Autoshot()
          assert(Kitty.autoshotMissing == true)
          Kitty.Autoshot()
        """)

    def test_deleting_the_last_row_leaves_an_empty_one(self):
        self.lua.execute("""
          Kitty.protectFunction = function(fn) return fn end
          IsShiftKeyDown = function() return false end
          Kitty.CommandConfigFrame.onRedraw = function() end
          Kitty.CommandConditionFrame.onRedraw = function() end
          KittyCommandConfigFrame_ScrollBar = {GetValue=function() return 1 end}
          KittyCommandConditionFrame_ScrollBar = {GetValue=function() return 1 end}
          this = {GetParent=function() return {GetID=function() return 1 end} end}
          Kitty.CommandConfigFrame.targetCommandList = Kitty.ListManager({info={name='K'},
            {commandType='skill', commandName='A'}, {commandType='skill', commandName='B'}})
          Kitty.CommandConditionFrame.targetConditionList = Kitty.ListManager({{conditionType='onCombat'}})
        """)
        minus = click_script("KittyCommandConfigFrame.xml", "$parentMinusButton")
        self.lua.execute(minus)
        self.assertEqual(self.lua.eval("Kitty.CommandConfigFrame.targetCommandList[1].commandName"), "B")
        self.lua.execute(minus)
        self.assertEqual(self.lua.eval("#Kitty.CommandConfigFrame.targetCommandList"), 1)
        self.assertEqual(self.lua.eval("Kitty.CommandConfigFrame.targetCommandList[1].commandName"), "")
        self.lua.execute(click_script("KittyCommandConfigFrame.xml", "$parentPlusButton"))
        self.assertEqual(self.lua.eval("#Kitty.CommandConfigFrame.targetCommandList"), 2)
        self.lua.execute(click_script("KittyCommandConditionFrame.xml", "$parentMinusButton"))
        self.assertEqual(self.lua.eval("Kitty.CommandConditionFrame.targetConditionList[1].conditionType"), "")

    def test_macro_text_runs_the_kitty_whatever_its_name(self):
        for name in ("Boss", "[Boss]", "a]]b", "]", "x]=", "a]=]b]", "it's \"ok\""):
            with self.subTest(name=name):
                body = self.lua.globals().Kitty.Macro.getBody(name)
                self.lua.execute("ran = nil; Kitty.attack = function(kitty) ran = kitty end")
                self.lua.execute(re.sub(r"^/run ", "", body))
                self.assertEqual(self.lua.eval("ran"), name)
                self.assertTrue(self.lua.globals().Kitty.Macro.isKittyBody(body, name))

    def test_an_older_save_gets_the_missing_settings(self):
        self.lua.execute("""
          KittyCombo_Setting = {window={framePositionX=5}, basic={skipTarget=false}, command={}, gradation={startR=9}}
          Kitty.SettingManager.onVariablesLoaded('test')
          local saved = Kitty.SettingManager.setting
          assert(saved.window.framePositionX == 5 and saved.window.framePositionY == 100)
          assert(saved.basic.skipTarget == false and saved.basic.showModeButton == false and saved.basic.useAutoshot == true)
          assert(saved.gradation.startR == 9 and saved.gradation.endG == 255)
          function box() return {SetChecked=function(self, on) self.on = on end} end
          Known_CheckButton, Unknown_CheckButton, Off_CheckButton = box(), box(), box()
          Kitty.settingToComponent({known=true, off=false}, {
            Known_CheckButton='known', Unknown_CheckButton='notSavedYet', Off_CheckButton='off'})
          assert(Known_CheckButton.on == true and Unknown_CheckButton.on == false and Off_CheckButton.on == false)
        """)

    def test_trim_keeps_whole_characters(self):
        trim = self.lua.eval("string.trim")
        wide = "\u3000"
        for text, wanted in (("  /cast A\t", "/cast A"), (wide + " \u3042\u3044 " + wide + wide, "\u3042\u3044"),
                             ("\u3042", "\u3042"), ("VOIL\u00c0", "VOIL\u00c0"), (wide, ""), ("", "")):
            with self.subTest(text=text):
                self.assertEqual(trim(text), wanted)
        self.assertEqual(self.lua.eval("string.trim('--x--', '-')"), "x")
        self.assertIsNone(self.lua.eval("rawget(_G, 'set')"))


if __name__ == "__main__":
    unittest.main()
