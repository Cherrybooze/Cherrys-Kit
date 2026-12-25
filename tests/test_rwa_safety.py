"""rom weakauras 0.9.35: Lua from a share code waits for the player's OK, one failing aura leaves the others alone,
and saved data the editor, /rwa unlock and the old resource bars could lose."""
import unittest

import test_rwa as support


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.h = support.RWATests()
        self.h.setUp()
        self.lua = self.h.lua
        for name in ("KittyTracker.lua", "Recent.lua", "LastCast.lua", "Threat.lua", "CastBars.lua", "Share.lua",
                     "Options.lua"):
            self.h.load(name)
        self.lua.execute('''
          sent, ran = {}, 0
          SendChatMessage = function(text) sent[#sent + 1] = text end
          DeleteCharacter = function() sent[#sent + 1] = "deleted" end
          RunScript = function() sent[#sent + 1] = "ran a script" end
          function customAura(id, code, regionType, action)
            local Rules = RWA.Rules
            local d = { id = id, schemaVersion = 3, enabled = true, sources = {}, rules = {}, load = {}, point = "CENTER", x = 0, y = 0 }
            local s = Rules.AddSource(d, code and { type = "custom", code = code } or { type = "status", check = "health", unit = "player" })
            local r = Rules.Add(d)
            Rules.AddCheck(d, r, { sourceId = s, field = "active" })
            Rules.AddAction(d, r, { type = "show", sourceId = s, output = { regionType = regionType or "icon", width = 40, height = 40 } })
            if action then Rules.AddAction(d, r, { type = "code", code = action }) end
            return d
          end
          -- what another player's code brings: made elsewhere, so not in this profile
          function codeFor(d)
            RWA_DB.auras[d.id] = d; RWA_DB.order[#RWA_DB.order + 1] = d.id
            local code = RWA.Share.Export({ d.id })
            RWA_DB.auras[d.id] = nil; RWA_DB.order[#RWA_DB.order] = nil
            return code
          end
        ''')

    def errors(self):
        found = list(self.lua.globals().fixtureErrors.values())
        self.lua.execute("fixtureErrors = {}")
        return found

    def value(self, code):
        return self.lua.execute("return " + code)

    def ticks(self, count=3):
        for _ in range(count):
            self.h.tick()

    # Lua from a share code ------------------------------------------------------------------------------------

    def test_imported_lua_runs_only_after_the_player_allows_it(self):
        self.lua.execute('''
          imported = RWA.Share.Import(codeFor(customAura("Sender's aura", "_G.ran = _G.ran + 1; return true")))
        ''')
        self.ticks()
        self.assertEqual(self.value("ran"), 0)
        self.assertTrue(self.value("RWA.GetAura(imported[1]).codeHeld"))
        self.assertFalse(self.value('RWA.IsAuraActive("Sender\'s aura")'))
        self.lua.execute("RWA.AllowCode(imported[1])")
        self.ticks()
        self.assertGreater(self.value("ran"), 0)
        self.assertTrue(self.value('RWA.IsAuraActive("Sender\'s aura")'))
        self.assertIsNone(self.value("RWA.GetAura(imported[1]).codeHeld"))
        self.assertEqual(self.errors(), [])

    def test_an_imported_run_lua_action_waits_too(self):
        self.lua.execute('''
          imported = RWA.Share.Import(codeFor(customAura("Action", nil, "icon", "_G.ran = _G.ran + 1")))
        ''')
        self.ticks()
        self.assertTrue(self.value('RWA.IsAuraActive("Action")'))
        self.assertEqual(self.value("ran"), 0)
        self.lua.execute('RWA.AllowCode("Action")')
        self.ticks()
        self.assertEqual(self.value("ran"), 1)
        self.assertEqual(self.errors(), [])

    def test_a_code_cannot_say_its_lua_was_allowed_and_an_export_does_not_carry_the_mark(self):
        self.lua.execute('''
          local forged = customAura("Forged", "_G.ran = _G.ran + 1; return true"); forged.codeHeld = false
          imported = RWA.Share.Import(codeFor(forged))
          again = RWA.Share.Export({ "Forged" })
          RWA.DeleteAura("Forged")
          -- a held aura without its Lua (the player removed it) imports as a normal one
          local plain = customAura("Plain"); plain.codeHeld = true
          RWA.Share.Import(codeFor(plain))
        ''')
        self.ticks()
        self.assertEqual(self.value("ran"), 0)
        self.assertIsNone(self.value('RWA.GetAura("Plain").codeHeld'))
        self.assertTrue(self.value('RWA.IsAuraActive("Plain")'))
        self.assertTrue(self.value('RWA.GetAura(RWA.Share.Import(again)[1]).codeHeld'))

    def test_own_lua_and_the_built_in_mode_check_need_no_ok(self):
        self.lua.execute('''
          RWA.AddAura(customAura("Mine", "_G.ran = _G.ran + 1; return true"))
          RWA.Share.Import(codeFor(customAura("Mode", RWA.KITTY_MODE_CODE)))
        ''')
        self.ticks()
        self.assertGreater(self.value("ran"), 0)
        self.assertIsNone(self.value('RWA.GetAura("Mode").codeHeld'))

    def test_the_editor_shows_the_held_lua_with_a_button_to_allow_it(self):
        self.lua.execute('''
          RWA.Share.Import(codeFor(customAura("Held", "_G.ran = _G.ran + 1; return true")))
          RWA.ToggleOptions(); RWA.ShowEditor("Held")
        ''')
        self.h.tick()
        editor = self.lua.globals().RWA.UnifiedEditor
        self.assertIn("Its Lua came with a share code and is off", editor.validation.text)
        allow = next(w for w in self.lua.globals().fixtureWidgets.values()
                     if w.text == "Allow its Lua" and w.IsVisible(w))
        self.assertEqual(self.value("ran"), 0)
        self.h.click("Allow its Lua")
        self.ticks()
        self.assertGreater(self.value("ran"), 0)
        self.assertFalse(allow.IsVisible(allow) and allow.text == "Allow its Lua")
        self.assertEqual(editor.validation.text, "")
        self.assertEqual(self.errors(), [])

    def test_custom_lua_cannot_reach_the_blocked_functions_another_way(self):
        self.lua.execute('''
          RWA.AddAura(customAura("Ways", [[
            _G.seen = { SendChatMessage, _G.SendChatMessage, _G._G.SendChatMessage, _G.DeleteCharacter, _G.RWA_DB,
              getfenv, _G.getfenv, _G.setfenv, _G.loadstring, _G.dofile, _G.RunScript, getmetatable(_G) }
            _G.SendChatMessage = nil; _G.RWA_DB = nil
            _G.mine = 5
            return true
          ]]))
        ''')
        self.ticks(1)
        self.assertEqual([self.value("seen[%d]" % i) for i in range(1, 13)], [False] * 12)
        self.assertEqual(self.value("mine"), 5)
        self.assertEqual(self.value("type(RWA_DB) .. type(SendChatMessage)"), "tablefunction")
        self.assertEqual(self.errors(), [])

    # One bad aura ---------------------------------------------------------------------------------------------

    def test_a_level_saved_as_text_does_not_stop_the_other_auras(self):
        self.lua.execute('''
          UnitLevel = function() return 50 end
          for i = 1, 6 do RWA.AddAura(customAura("Good" .. i)) end
          local low, high = customAura("Low"), customAura("High")
          low.load.level, high.load.level = "20", "60"
          RWA.AddAura(low); RWA.AddAura(high)
        ''')
        self.ticks()
        self.assertEqual(self.errors(), [])
        self.assertTrue(all(self.value('RWA.IsAuraActive("Good%d")' % i) for i in range(1, 7)))
        self.assertTrue(self.value('RWA.IsAuraActive("Low")'))
        self.assertFalse(self.value('RWA.IsAuraActive("High")'))

    def test_a_failing_aura_hides_is_named_once_and_is_tried_again(self):
        self.lua.execute('''
          for i = 1, 6 do RWA.AddAura(customAura("Good" .. i)) end
          RWA.AddAura(customAura("Bad"))
        ''')
        self.ticks()
        self.lua.execute('''
          local region = RWA.loaded.Bad.outputs[1].region
          realUpdate, badRegion = region.Update, region
          region.Update = function() error("broken display") end
        ''')
        self.ticks(20)
        found = self.errors()
        self.assertEqual(len(found), 1)
        self.assertIn("Bad is paused", found[0])
        self.assertFalse(self.value("badRegion.shown"))
        self.assertFalse(self.value('RWA.IsAuraActive("Bad")'))
        self.assertTrue(all(self.value('RWA.IsAuraActive("Good%d")' % i) for i in range(1, 7)))
        self.lua.execute("badRegion.Update = realUpdate")
        self.h.tick(11)
        self.ticks()
        self.assertTrue(self.value('RWA.IsAuraActive("Bad")'))
        self.assertTrue(self.value("badRegion.shown"))
        self.assertEqual(self.errors(), [])

    def test_an_aura_that_cannot_be_built_or_converted_does_not_stop_the_rest(self):
        self.lua.execute('''
          RWA_DB.auras, RWA_DB.order = {}, {}
          for i, id in ipairs({ "One", "Broken", "Three" }) do RWA_DB.auras[id] = customAura(id); RWA_DB.order[i] = id end
          RWA_DB.auras.Broken.rules[1].actions[1].output.width = {}
          RWA_DB.auras.Old = { id = "Old", schemaVersion = 2, rules = 5, sources = {} }; RWA_DB.order[4] = "Old"
          RWA.NormalizeSavedAuras(); RWA.ReloadAll()
        ''')
        self.ticks()
        self.assertTrue(self.value('RWA.IsAuraActive("One") and RWA.IsAuraActive("Three")'))
        self.assertTrue(self.value('RWA_DB.auras.Old ~= nil and RWA_DB.auras.Broken ~= nil'))
        found = self.errors()
        self.assertTrue(any(text.startswith("Old: could not convert") for text in found), found)
        self.assertTrue(any("Broken" in text for text in found), found)

    def test_a_custom_timer_without_an_end_time_draws_without_errors(self):
        self.lua.execute('''
          RWA.AddAura(customAura("Timed", [[return true, { progressType = "timed", duration = 10 }]], "aurabar"))
          RWA.AddAura(customAura("Text", [[return true, { progressType = "timed", duration = "10", expirationTime = "900" }]], "aurabar"))
        ''')
        self.ticks()
        self.assertTrue(self.value('RWA.IsAuraActive("Timed") and RWA.IsAuraActive("Text")'))
        self.assertEqual(self.errors(), [])

    # Saved data -----------------------------------------------------------------------------------------------

    def test_an_aura_moved_with_unlock_stays_there_when_an_open_draft_is_saved(self):
        self.lua.execute('''
          cursorX, cursorY = 500, 300
          GetCursorPos = function() return cursorX, cursorY end
          GetUIScale = function() return 1 end
          GetScreenWidth = function() return 1920 end
          GetScreenHeight = function() return 1080 end
          IsShiftKeyDown = function() return false end
          local d = customAura("Mover"); d.x, d.y = 10, 20
          RWA.AddAura(d)
          RWA.ToggleOptions(); RWA.ShowEditor("Mover")
          RWA.Editor.Get("Mover").desc = "still a draft"
          RWA.CloseOptions()
          RWA.SlashCommand("unlock")
        ''')
        self.h.tick()
        frame = self.value("RWA.loaded.Mover.region.frame.name")
        self.h.script(frame, "OnMouseDown", key="LBUTTON")
        self.lua.execute("cursorX, cursorY = 560, 330")
        self.h.tick()
        self.h.script(frame, "OnMouseUp", key="LBUTTON")
        moved = tuple(self.value("RWA_DB.auras.Mover.x, RWA_DB.auras.Mover.y"))
        self.assertNotEqual(moved, (10, 20))
        self.lua.execute('''
          RWA.SlashCommand("lock")
          RWA.ToggleOptions(); RWA.ShowEditor("Mover")
          assert(RWA.Editor.Commit("Mover"))
        ''')
        self.assertEqual(tuple(self.value("RWA_DB.auras.Mover.x, RWA_DB.auras.Mover.y")), moved)
        self.assertEqual(self.value("RWA_DB.auras.Mover.desc"), "still a draft")

    def test_a_converted_auras_second_rule_previews_and_changes_the_shared_display(self):
        self.lua.execute('''
          local Rules = RWA.Rules
          -- two rules of an old aura that both show it
          local old = { id = "Example", schemaVersion = 2, defaultVisible = false, regionType = "icon", sources = {}, rules = {} }
          Rules.Initialize(old)
          old.sources[1].type, old.sources[1].check, old.sources[1].unit = "status", "combat", "player"
          old.rules[1].when.checks[1].field = "active"
          local second = Rules.Add(old); second.name, second.set = "second", { visible = true, color = { 1, 0, 0, 1 } }
          Rules.AddCheck(old, second, { field = "always" })
          RWA.AddAura(assert(Rules.Normalize(old)))
          local d = RWA_DB.auras.Example
          shown = d.rules[2].actions[1]
          assert(shown.type == "show" and not shown.output and shown.targetId == "o1")
          local prepared = Rules.PrepareActions(d)
          local snapshot = Rules.Observe(d, RWA.Now(), { id = "Example" })
          title = Rules.PreviewExplanation(d, Rules.Evaluate(d, snapshot, true, prepared), snapshot, prepared, true)
          RWA.UnifiedEditor.SetOutputKind(d, d.rules[2], shown, "text")
          prepared = Rules.PrepareActions(d)
          valid, count = prepared.actionValid[shown], #prepared.order
          first = d.rules[1].actions[1].output
        ''')
        self.assertIn("Visible", self.value("title"))
        self.assertIsNone(self.value("shown.output"))
        self.assertEqual(tuple(self.value("first.id, first.regionType")), ("o1", "text"))
        self.assertEqual(tuple(self.value("valid, count")), (True, 1))

    def test_a_display_saved_without_an_id_gets_one_and_can_be_shared(self):
        self.lua.execute('''
          local d = customAura("NoId")
          d.rules[1].actions[1].output.id = nil
          RWA_DB.auras.NoId = d; RWA_DB.order[#RWA_DB.order + 1] = "NoId"
          RWA.NormalizeSavedAuras(); RWA.ReloadAll()
          copies = assert(RWA.Share.Import(RWA.Share.Export({ "NoId" })))
        ''')
        self.ticks()
        self.assertTrue(self.value('RWA.IsAuraActive("NoId") and RWA.IsAuraActive(copies[1])'))
        self.assertEqual(self.errors(), [])

    def test_the_old_resource_bars_become_the_new_ones_at_login(self):
        self.lua.execute('''
          -- the bars as version 1 of the addon saved them
          RWA_DB = { auras = {}, order = {}, settings = { resourceDefaultsVersion = 1, starterFlowDefaultsVersion = 1, durabilityReminderAdded = true } }
          for i, item in ipairs({ { "mana", "Mana", { .12, .55, .95, 1 } }, { "rage", "Rage", { .95, .20, .12, 1 } },
              { "focus", "Focus", { .1, .8, .2, 1 } }, { "energy", "Energy", { .95, .9, .2, 1 } } }) do
            local kind, title = item[1], item[2]
            local d = { id = "Resource: " .. title, schemaVersion = 3, enabled = true, point = "CENTER", x = 0, y = 70 + (i - 1) * 40, load = {},
              desc = "Your active " .. string.lower(title) .. " pool, from either class resource slot.",
              sources = { { id = "s1", type = "resource", resource = kind } }, primarySourceId = "s1",
              nextSourceId = 2, nextRuleId = 2, nextCheckId = 2, nextActionId = 2, nextOutputId = 2,
              rules = { { id = "r1", name = "My " .. string.lower(title), enabled = true,
                when = { mode = "all", checks = { { id = "c1", sourceId = "s1", field = "active" } } },
                actions = { { id = "a1", type = "show", sourceId = "s1", output = { id = "o1", regionType = "aurabar", resource = kind,
                  barStyle = "metal", showMax = true, width = 240, height = 30, text = "%v / %t", text2 = "", fontSize = 16, showIcon = false,
                  color = item[3], bgColor = { .02, .04, .07, .8 }, animation = { start = "none", main = "none", finish = "none" } } } } } } }
            RWA_DB.auras[d.id] = d; RWA_DB.order[i] = d.id
          end
          RWA.InitDB()
        ''')
        self.assertFalse(self.value('RWA_DB.auras["Resource: Mana"] or RWA_DB.auras["Resource: Energy"] or false'))
        self.assertTrue(self.value('RWA_DB.auras["Resource: Upper bar"] ~= nil and RWA_DB.auras["Resource: Lower bar"] ~= nil'))

    def test_a_changed_last_cast_filter_works_without_a_reload(self):
        self.lua.execute('''
          RWA.LastCast.Record("fixture:target", "Heal", GetTime() - 1)
          source = { id = "s1", type = "lastcast", unit = "target", showOn = "seen", names = "Fireball" }
          function shows() local state = RWA.Triggers.Evaluate(source, GetTime(), {}); return state.show and state.name or false end
        ''')
        self.assertFalse(self.value("shows()"))
        self.lua.execute('source.names = "Heal"')
        self.assertEqual(self.value("shows()"), "Heal")
        self.lua.execute('source.names = "Fireball, Flame"')
        self.assertFalse(self.value("shows()"))
        self.lua.execute('source.names = nil')
        self.assertEqual(self.value("shows()"), "Heal")

    def test_an_aura_without_a_colour_is_not_coloured_again_every_frame(self):
        self.lua.execute('''
          local icon, calls = RWA.Regions.types.icon, 0
          local apply = icon.ApplyColor
          icon.ApplyColor = function(...) calls = calls + 1; return apply(...) end
          RWA.AddAura(customAura("Plain colour"))
          function coloured() local n = calls; calls = 0; return n end
        ''')
        self.ticks()
        self.value("coloured()")
        for _ in range(30):
            self.h.tick(0.05)
        self.assertEqual(self.value("coloured()"), 0)


if __name__ == "__main__":
    unittest.main()
