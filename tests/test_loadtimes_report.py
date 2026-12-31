"""What Addon LoadTimes reports about a loading screen, on a stand-in that loads the way the client does.

From the client's source (CInterface::GetXmlLoadingStatus, CUi::LoadScriptFromBuffer, CInterface::CloseWorldXml):
two to four files are run between two pictures of the loading screen, and every picture updates the frames made so
far. An addon file runs without a name ([string "?"]); dofile, loadfile and the saved settings name theirs. Every
handler of an XML frame passes through a global of the client's own, like __uiLuaOnLoad__. The saved settings are
read after the last addon file, once the server has answered, and VARIABLES_LOADED follows.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

import test_addons_alone as alone

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "Interface/AddOns/CherrysKit"

CLIENT = r"""
now, frame_time = 5000000, 5000000 -- milliseconds since the computer started
GetTickCount = function() return now end
busy = function(ms) now = now + ms end
said = {}
DEFAULT_CHAT_FRAME = { AddMessage = function(_, text) said[#said + 1] = text end }
SlashCmdList = {}
local load, run, set = loadstring, pcall, rawset
function file(code) assert(load(code, "?"))() end
function named_file(path, code) assert(load(code, "@" .. path))() end
settings = "C:\\Users\\Someone\\Documents\\Runes of Magic\\SaveVariables.lua"
function frame(name, handlers)
  _G[name] = { name = name, Hide = function(self) self.hidden = true end }
  for _, handler in ipairs(handlers or {}) do
    _G["__uiLua" .. handler .. "__"] = function() end
    _G["__uiLua" .. handler .. "__"] = nil
  end
end
function picture(ms)
  now = now + ms
  local elapsed = (now - frame_time) / 1000
  frame_time = now
  for _, name in ipairs({ "CherrysLoadTimes_Frame", "CherrysKit_LoadLast" }) do
    if _G[name] and not _G[name].hidden then
      CherrysKit_Load.Update(_G[name], name == "CherrysLoadTimes_Frame" and elapsed or nil)
    end
  end
end
"""


class LoadTimesReportTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute("os, io, debug, package, require = nil, nil, nil, nil, nil")
        self.lua.execute(CLIENT)

    def run_lua(self, code):
        self.lua.execute(code)

    def start(self):
        path = "LoadTimes/CherrysLoadTimes.lua"
        self.lua.globals().named_file(f"Interface/AddOns/CherrysKit/{path}", (KIT / path).read_text(encoding="utf-8"))
        self.run_lua('frame("CherrysLoadTimes_Frame", { "OnLoad", "OnEvent", "OnUpdate" })')

    def kit(self):
        """Two addons: 200 ms with 3 pictures, and 100 ms with one."""
        self.run_lua("""
          CherrysKit_Load.Mark("hub")
          file("CherrysKit = { kitFound = {} } busy(60)")
          CherrysKit_Load.Mark("KittyCombo")
          file("Kitty = {} busy(60)")
          named_file("Interface/AddOns/CherrysKit/KittyCombo/locales/lang_ENEU.lua", "Suitskill = {} busy(40)")
          picture(20)
          file("busy(30)")
          picture(20)
          CherrysKit_Load.Mark("end")
          frame("CherrysKit_LoadLast", { "OnLoad", "OnEvent", "OnUpdate" })
        """)

    def loaded(self, settings="AAH_SavedSettings = {} XBar_Saved = {}"):
        self.lua.globals().named_file(self.lua.globals().settings, settings)
        self.run_lua("""
          busy(30)
          CherrysKit_Load.Event("first", "VARIABLES_LOADED")
          busy(45)
          CherrysKit_Load.Event("last", "VARIABLES_LOADED")
          picture(500)
          CherrysKit_Load.Event("first", "LOADING_END")
          busy(5)
          CherrysKit_Load.Event("last", "LOADING_END")
          picture(15)
        """)

    def lines(self):
        return list(self.lua.eval("CherrysLoadTimes.Lines()").values())

    def line(self, start):
        found = [line for line in self.lines() if line.strip().startswith(start)]
        self.assertEqual(len(found), 1, "\n".join(self.lines()))
        return found[0].strip()

    def login(self, settings="AAH_SavedSettings = {} XBar_Saved = {}"):
        self.start()
        self.kit()
        self.run_lua("""
          file("XBar = {} busy(20)")
          file("busy(200)")
          frame("XBar_Frame", { "OnLoad" })
          picture(20)
          file("Pet_Window = {} busy(90)")
          _G.__uiLuaOnLoad__ = 1
          _G.__uiLuaOnLoad__ = nil
          picture(20)
          picture(16) picture(16) picture(16)
          busy(350)
        """)
        self.loaded(settings)

    def test_a_whole_login(self):
        self.login()
        lines = [line for line in self.lines() if " KB" not in line]
        self.assertEqual(self.line("hub:").split(",")[0], "hub: 60 ms")
        self.assertEqual(self.line("KittyCombo:").split(",")[0], "KittyCombo: 170 ms")
        self.assertEqual(self.line("all of the kit:").split(",")[0], "all of the kit: 230 ms")
        self.assertEqual(self.line("the addons after it"), "the addons after it in the alphabet: 350 ms")
        self.assertEqual(self.line("nothing new"), "nothing new, the game waits for its server: 48 ms")
        self.assertEqual(self.line("reading every"), "reading every addon's saved settings: 380 ms")
        self.assertEqual(self.line("The kit's own work at VARIABLES_LOADED"), "The kit's own work at VARIABLES_LOADED: 45 ms")
        self.assertEqual(self.line("The kit's own work at LOADING_END"), "The kit's own work at LOADING_END: 5 ms")
        self.assertEqual(self.line("From the kit's first file"),
                         "From the kit's first file to the end of the loading screen: 1573 ms (with the game's own loading)")
        at = lines.index("Slowest spots after the kit (the name usually carries the addon's):")
        self.assertEqual(lines[at + 1:at + 3], ["  220 ms before XBar_Frame (after XBar)", "  90 ms in Pet_Window"])
        self.assertNotIn(" ms before AAH", "\n".join(lines))
        self.assertIn("load before the timer starts", lines[-1])

    def test_an_addon_that_runs_its_files_itself_does_not_end_the_list(self):
        # KittyCombo does: its files have names, and used to be taken for the only addon folder there is.
        self.login()
        text = "\n".join(self.lines())
        self.assertNotIn("Every addon folder", text)
        self.assertIn("Slowest spots after the kit", text)

    def test_the_pictures_of_the_loading_screen_are_told_apart(self):
        self.login()
        # Three pictures while the kit loaded: 120 ms, 50 ms, and the shortest counts
        self.assertEqual(self.line("of that, up to"),
                         "of that, up to 100 ms went into drawing the loading screen, 2 times")

    def test_the_second_probe_frame_counts_no_pictures(self):
        self.login()
        self.assertEqual(self.lua.eval("CherrysLoadTimes.pictures"), 9)
        self.assertTrue(self.lua.eval("CherrysLoadTimes_Frame.hidden and CherrysKit_LoadLast.hidden"))

    def test_garbage_does_not_count_as_memory(self):
        self.start()
        self.run_lua("""
          CherrysKit_Load.Mark("Messy")
          file("Messy = string.rep('x', 200 * 1024); for i = 1, 3000 do local t = { i, {} , tostring(i) .. 'garbage' } end")
          CherrysKit_Load.Mark("Tidy")
          file("Tidy = string.rep('y', 100 * 1024)")
          CherrysKit_Load.Mark("end")
        """)
        self.loaded()
        messy = float(self.line("Messy:").split("+")[1].split()[0])
        tidy = float(self.line("Tidy:").split("+")[1].split()[0])
        self.assertAlmostEqual(messy, 200, delta=40)  # it leaves about 600 KB of garbage
        self.assertAlmostEqual(tidy, 100, delta=15)

    def test_time_for_measuring_is_in_no_figure(self):
        self.run_lua("""
          local collect = collectgarbage
          collectgarbage = function(what) if what == "collect" then now = now + 1000 end return collect(what) end
        """)
        self.login()
        self.assertEqual(self.line("hub:").split(",")[0], "hub: 60 ms")
        self.assertEqual(self.line("all of the kit:").split(",")[0], "all of the kit: 230 ms")
        self.assertEqual(self.line("reading every"), "reading every addon's saved settings: 380 ms")
        self.assertEqual(self.line("The kit's own work at VARIABLES_LOADED"), "The kit's own work at VARIABLES_LOADED: 45 ms")
        self.assertIn("ending screen: 1573 ms", self.line("From the kit's first file").replace("loading", "ending"))
        self.assertEqual(list(self.lua.eval("CherrysLoadTimes.ProbeLines()").values())[5], "time for measuring: 4000 ms")

    def test_addons_that_are_not_installed_get_no_line(self):
        self.start()
        self.run_lua("""
          CherrysKit_Load.Mark("hub")
          file("CherrysKit = { kitFound = { zBag = false, ZShop = true } }")
          CherrysKit_Load.Mark("zBag")
          CherrysKit_Load.Mark("ZShop")
          CherrysKit_Load.Mark("end")
        """)
        self.loaded()
        text = "\n".join(self.lines())
        self.assertNotIn("zBag", text)
        self.assertIn("  ZShop: 0 ms", text)

    def test_the_last_files_and_the_settings_in_one_go(self):
        # The server has answered already, so no picture comes between the last addon file and the settings
        self.start()
        self.kit()
        self.run_lua('picture(20) file("busy(100) XBar = {} busy(50) Pet = {}") busy(400)')
        self.loaded()
        self.assertEqual(self.line("the addons after it"), "the addons after it in the alphabet: 170 ms")
        self.assertNotIn("nothing new", "\n".join(self.lines()))
        self.assertEqual(self.line("reading every"), "reading every addon's saved settings: 430 ms")

    def test_a_handler_is_never_the_name(self):
        self.start()
        self.kit()
        self.run_lua("""
          frame("XBar_Frame", { "OnLoad", "OnEvent" })
          file("busy(80) Pet_Window = {}")
        """)
        self.loaded()
        self.assertIn("  80 ms before Pet_Window (after XBar_Frame)", self.lines())
        self.assertNotIn("__uiLua", "\n".join(self.lines()))

    def test_without_a_sign_of_the_settings_it_does_not_guess(self):
        # Every saved variable already had a value, so reading them makes no new name
        self.start()
        self.kit()
        self.run_lua('file("XBar = {} busy(120)") picture(16) busy(300)')
        self.loaded(settings="XBar = {}")
        self.assertEqual(self.line("the addons after it").split(",")[0], "the addons after it in the alphabet")
        self.assertIn("the server and all saved settings together: 466 ms", self.line("the addons after it"))
        self.assertNotIn("reading every", "\n".join(self.lines()))

    def test_without_pictures_the_wait_is_not_blamed_on_the_settings(self):
        # If the client updated no frames behind the loading screen
        self.run_lua("picture = function(ms) now = now + ms end")
        self.start()
        self.kit()
        self.run_lua('file("XBar = {} busy(120)") busy(300)')
        self.loaded()
        self.assertEqual(self.line("waiting for the server"),
                         "waiting for the server, and reading every addon's saved settings: 450 ms")
        self.assertNotIn("drawing the loading screen", "\n".join(self.lines()))

    def test_after_reload_ui_it_says_what_is_missing(self):
        for off_before in (False, True):
            with self.subTest(switched_off_before=off_before):
                self.setUp()
                self.login()
                if off_before:
                    self.run_lua("CherrysLoadTimes = nil")
                self.login("Another_Addon_Saved = {}")  # the only new name; every other one is there already
                lines = self.lines()
                self.assertIn("after a restart of the game", lines[1])
                self.assertNotIn(" KB", "\n".join(lines))
                self.assertIn("saved settings together", self.line("the addons after it"))
        self.setUp()
        self.login()
        self.assertNotIn("restart of the game", "\n".join(self.lines()))

    def test_nothing_reaches_the_code_that_makes_a_global(self):
        # The client names frames outside any protection: an error there would end the game
        self.start()
        self.kit()
        self.run_lua("""
          table.insert, string.find, math.max = nil, nil, nil
          busy(500)
          Late = 1
          busy(500)
          _G[true] = 2
        """)
        self.assertEqual(self.lua.eval("Late"), 1)
        self.assertEqual(self.lua.eval("_G[true]"), 2)

    def test_globals_go_where_an_earlier_watcher_wants_them(self):
        self.run_lua("""
          kept = {}
          setmetatable(_G, { __index = kept, __newindex = kept })
        """)
        self.start()
        self.run_lua('file("Another = 5")')
        self.assertEqual(self.lua.eval("kept.Another"), 5)
        self.assertIsNone(self.lua.eval("rawget(_G, 'Another')"))
        self.assertEqual(self.lua.eval("Another"), 5)

    def test_the_probe_says_what_the_client_allowed(self):
        self.login()
        lines = list(self.lua.eval("CherrysLoadTimes.ProbeLines()").values())
        self.assertEqual(lines[1], "clock: GetTickCount, memory: true")
        self.assertTrue(lines[2].startswith("watching globals worked: true, new globals: "), lines[2])
        self.assertTrue(lines[2].endswith(", waits over 40 ms: 2"), lines[2])
        self.assertIn("SaveVariables.lua:1:", lines[3])
        self.assertEqual(lines[4], "kit marks: 3, pictures of the loading screen: 9, shortest: 50 ms")


class WholeKitTests(unittest.TestCase):
    """The real kit's files, with the switch on and one more addon after the kit."""

    CLIENT = r"""
      now = 5000000
      GetTickCount = function() return now end
      -- An addon file runs without a name
      function client_file(code)
        local fn, message = loadstring(code, "?")
        if not fn then note_error(message) return end
        local ok, failure = pcall(fn)
        if not ok then note_error(failure) end
      end
      -- A frame's name, and each of its handlers, is set as a global by the client
      local make = new_frame
      function new_frame(name)
        local frame = make(nil)
        frame._name = name
        if name then _G[name] = frame end
        return frame
      end
      local handler = set_handler
      function set_handler(frame, what, code, where)
        _G["__uiLua" .. what .. "__"] = 1
        _G["__uiLua" .. what .. "__"] = nil
        return handler(frame, what, code, where)
      end
    """

    class Install(alone.Install):
        def load(self, path):
            if path.lower().endswith(".lua") and Path(path).is_file():
                self.lua.globals().client_file(Path(path).read_text(encoding="utf-8-sig", errors="replace"))
            else:
                super().load(path)

    def report(self, addons):
        folders = alone.packages()
        install = self.Install(addons, folders, {"XtraAddon/XtraAddon.lua": "now = now + 700; Xtra_Window = {}"}, before=self.CLIENT)
        try:
            switch = install.game / alone.KIT_PATH / "LoadTimes/Switch.txt"
            switch.write_bytes(switch.read_bytes().replace(b"LoadTimes = false", b"LoadTimes = true"))
            install.run()
            return list(install.lua.eval("CherrysLoadTimes.Lines()").values())
        finally:
            install.close()

    def test_the_full_kit(self):
        lines = self.report(alone.packages())
        text = "\n".join(lines)
        self.assertIn("  700 ms before Xtra_Window (after ", text)
        for folder in alone.packages():
            if folder != "LoadTimes":
                self.assertIn(f"\n  {folder}: ", text)

    def test_only_what_is_installed(self):
        text = "\n".join(self.report(["LoadTimes", "ZShop"]))
        self.assertIn("  700 ms before Xtra_Window (after ", text)
        self.assertIn("\n  hub: ", text)
        self.assertIn("\n  ZShop: ", text)
        for folder in alone.packages():
            if folder not in ("LoadTimes", "ZShop"):
                self.assertNotIn(f"\n  {folder}: ", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
