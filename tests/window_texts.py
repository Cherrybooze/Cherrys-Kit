"""The windows of the kit's addons with their real sizes, to find texts that don't fit.

The client ends a label's text with "..." when its box is too small, and lets a button's text stick out on both sides.
Windows runs the hub and some addons in a loose stand-in for the game, where every frame has its size, place and text, and
where anything else of the game is nothing, 0 or the name of a text. misfits() gives the visible texts that don't fit.

The game's own font can't be in this repository. Its texts are measured with Fira Sans, which the kit ships, and taken to be
6 % wider: 99 in 100 of the kit's texts are at least that much wider in the game's font, most of them 11 %. So what is
found here is cut in the game, and a text that only just doesn't fit there can go unnoticed here.
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from font_widths import FontWidths
from rom_client import FRAMES, KIT, LAYOUT, Game, xml_as_lua
from test_addons_alone import ADDON_PREFIXES, kit_wide_names

STOCK = Path(__file__).resolve().parent / "stock_templates.xml"
FONTS = {path.name.lower(): path for path in KIT.rglob("*.ttf")}
WIDER = 1.06
measured = {}


def font(path):
    """(how wide its letters are, how much wider than that the game draws them) for a font file, or for the game's own"""
    name = str(path or "").replace("\\", "/").split("/")[-1].lower()
    if name not in measured:
        measured[name] = (FontWidths(FONTS.get(name) or FONTS["firasans-medium.ttf"]), 1 if name in FONTS else WIDER)
    return measured[name]


def plain(text):
    """As it is drawn. A text of the game itself is here only by its name and counts as a short word."""
    text = re.sub(r"\|c[0-9a-fA-F]{8}|\|r|\|H.*?\|h|\|h", "", text or "")
    return re.sub(r"\b[A-Z][A-Z0-9]*(_[A-Z0-9]+)+\b", "Text", text)


def width(text, size, path=None):
    widths, wider = font(path)
    return max(widths.width(line, size) for line in plain(text).split("\n")) * wider


def lines(text, size, room, path=None):
    widths, wider = font(path)
    return widths.lines(plain(text), size * wider, room if room > 0 else 1e9)


CLIENT = FRAMES + LAYOUT + r'''
local real = { type = type, tostring = tostring }
-- Anything of the game that isn't here is this: it can be called, has every field, and counts as 0 or an empty text.
local F
F = function() return 0 end
local zero = function() return 0 end
local function text(value) return real.type(value) == "function" and "" or real.tostring(value) end
debug.setmetatable(F, { __index = function() return F end, __newindex = function() end, __add = zero, __sub = zero, __mul = zero,
  __div = zero, __mod = zero, __pow = zero, __unm = zero, __lt = function() return false end, __le = function() return false end,
  __concat = function(a, b) return text(a) .. text(b) end })
debug.setmetatable(0, { __index = function() return F end })

-- How big a frame is: as its parent, if its XML gives no size. A label without one is as big as its text, each time it gets
-- a new one; until then it keeps what Lua gave it. With only a width, it is as tall as its lines.
local frame, place, settext, setfont, rect = FrameMethods, Place, FrameMethods.SetText, FrameMethods.SetFont, Rect
local function face(self) return rawget(self, "drawn") or 12, rawget(self, "drawnIn") end
function AllFrames() return all end
function Place(self, kind, w, h, strata, level, mouse, fontSize, justify)
  place(self, kind, w, h, strata, level, mouse, fontSize)
  self.givenW, self.givenH, self.justify = w, h, justify ~= "" and justify or nil
end
function frame.SetFont(self, path, ...) rawset(self, "fontFile", path); return setfont(self, path, ...) end
function frame.SetText(self, text, ...)
  local before = rawget(self, "text")
  settext(self, text, ...)
  if rawget(self, "text") == before then return end
  rawset(self, "drawnIn", rawget(self, "fontFile"))
  if self.kind == "FontString" and (self.givenW == 0 or self.givenH == 0) then self.w, self.h = self.givenW, self.givenH end
end
function Rect(self)
  local w, h, parent = self.w, self.h, rawget(self, "parent")
  if self.kind == "FontString" and self:GetText() ~= "" and (w == 0 or h == 0) then
    local size, path = face(self)
    if w == 0 then self.w = WIDTH(self:GetText(), size, path) end
    if h == 0 then self.h = LINES(self:GetText(), size, w, path) * size end
  elseif self.kind ~= "FontString" and parent and w == 0 and h == 0 and self.givenW == 0 then
    self.w, self.h = select(3, Rect(parent))
  end
  local x, y, wide, tall = rect(self)
  self.w, self.h = w, h
  return x, y, wide, tall
end
function frame.GetTextWidth(self) return WIDTH(self:GetText(), face(self)) end
frame.GetDisplayWidth = frame.GetTextWidth
function frame.GetMaxValue(self) return rawget(self, "high") or 0 end
frame.GetMaxValues = frame.GetMaxValue
function frame.GetMinMaxValues(self) return rawget(self, "low") or 0, rawget(self, "high") or 0 end

chat, SlashCmdList, StaticPopupDialogs, UIPanelWindows = {}, {}, {}, {}
function SendSystemChat(text) chat[#chat + 1] = text end
WorldFrame = Frame("WorldFrame", nil, nil, true)
Place(WorldFrame, "Frame", 1366, 768, "BACKGROUND", 0, true, 12)
UIParent = Frame("UIParent", nil, WorldFrame, true)
Place(UIParent, "Frame", 1366, 768, "MEDIUM", 0, false, 12)
for _, name in ipairs({ "GameTooltip", "DEFAULT_CHAT_FRAME", "ChatFrame1", "DEFAULT_CHAT_EDITBOX", "GameMenuFrame", "MinimapViewFrame" }) do
  Frame(name, nil, UIParent, false)
end
function Tooltip(name)
  for i = 1, 40 do for _, side in ipairs({ "Left", "Right" }) do Frame(name .. "Text" .. side .. i, nil, _G[name], false) end end
end
local made = 0
function CreateUIComponent(kind, name, parent, template)
  if name and FrameNamed(name) then return FrameNamed(name) end
  made = made + 1
  local new = Frame(name or "made" .. made, nil, type(parent) == "string" and _G[parent] or parent or UIParent, true)
  Place(new, kind, 0, 0, "MEDIUM", 0, false, 12)
  if not template then rawset(new, "fromLua", true) new.givenW, new.givenH = -1, -1 end -- such a label keeps the size that Lua gives it
  return new
end
function UIDropDownMenu_SetWidth(menu, width)
  if type(menu) == "number" then menu, width = width or this, menu end
  menu.w, _G[menu.name .. "Text"].w = width + 25, width - 18
end
function UIDropDownMenu_SetText(menu, text)
  if type(menu) == "string" then menu, text = text, menu end
  if type(menu) == "table" then _G[menu.name .. "Text"]:SetText(text or "") end
end
function UIDropDownMenu_Initialize(menu, fill) if type(menu) == "table" then menu.fill = fill end end
function UIDropDownMenu_SetSelectedID() end
-- what a menu offers, with the menus inside it
local offered
function UIDropDownMenu_AddButton(info) if offered then offered[#offered + 1] = info end end
function Choices(menu, level, value)
  local outer = offered
  offered, this = {}, menu
  UIDROPDOWNMENU_MENU_LEVEL, UIDROPDOWNMENU_MENU_VALUE = level or 1, value
  menu.fill(level or 1)
  local found = offered
  offered = outer
  for _, info in ipairs({ unpack(found) }) do
    if info.hasArrow and info.value then for _, inner in ipairs(Choices(menu, 2, info.value)) do found[#found + 1] = inner end end
  end
  return found
end
function GetTickCount() return math.floor(GetTime() * 1000) end
function GetScreenWidth() return 1366 end
function GetScreenHeight() return 768 end
function TEXT(key) return TEXTS[key] or key end
function GetLanguage() return LANGUAGE end
function GetServerName() return "Aynara" end
GetCurrentRealm = GetServerName
function UnitName(unit) return unit == "player" and "Cherry" or nil end
function UnitExists(unit) return unit == "player" end
function UnitClass() return "Druid", "Warden", "DRUID", "WARDEN" end
function UnitClassToken() return "AUGUR", "RANGER" end
function UnitLevel() return 102, 100 end

-- What isn't there reads as nil in the game, too: the parts of Lua it leaves out, and the kit's names until they are made.
local missing = { [""] = true }
for _, name in ipairs({ "os", "io", "package", "debug", "require", "module", "event", "this", "LibStub", "Sol", "elapsedTime" }) do missing[name] = true end
for i = 1, 9 do missing["arg" .. i] = true end
for _, name in ipairs(KIT_NAMES) do missing[name] = true end
function Missing(name) missing[name] = true end
setmetatable(_G, { __index = function(_, name)
  if missing[name] or string.find(name, "_Settings$") then return nil end -- an addon's settings before they are saved
  for _, prefix in ipairs(PREFIXES) do if string.find(name, prefix, 1, true) == 1 then return nil end end
  if string.find(name, "^[A-Z][A-Z0-9_]+$") then return TEXTS[name] or name end
  return F
end })
'''


class Windows(Game):
    """texts: what the game's own texts say, by their names. client: Lua code with functions of the game that an addon needs to
    say more than nothing. files: other contents for files that an addon reads."""
    client, layout = CLIENT, True

    def __init__(self, *folders, language="ENEU", texts=None, client="", files=None):
        self.folders, self.folder, self.files = folders, folders[-1], files or {}
        paths = ", ".join(f'{folder} = "Interface/AddOns/CherrysKit/{folder}/"' for folder in folders)
        super().__init__(setup=f"CherrysKit_Paths = {{ {paths} }} {client}", WIDTH=width, LINES=lines, LANGUAGE=language,
                         TEXTS=texts or {}, PREFIXES=ADDON_PREFIXES, KIT_NAMES=sorted(kit_wide_names() - {"UIParent", "WorldFrame"}))

    def _read(self, path):
        return self.files.get(path.replace("\\", "/")) or Game._read(path)

    def load(self):
        files = [line.strip().replace("\\", "/") for line in (KIT / "CherrysKit.toc").read_text(encoding="utf-8-sig").splitlines()]
        files = [file for file in files if file and not file.startswith("#")
                 and ("/" not in file or file.split("/")[0] in self.folders + ("KitLoad",))]
        xml = tuple(file for file in files if file.endswith(".xml"))
        # frames of the game that the addons' windows are in or beside
        named = [[element.get(key) for file in xml for element in ET.parse(KIT / file).getroot().iter() if element.get(key)]
                 for key in ("name", "parent", "relativeTo")]
        for name in sorted({name for name in named[1] + named[2] if "$" not in name} - set(named[0])):
            self.run(f'if not FrameNamed("{name}") then Place(Frame("{name}", nil, UIParent, true), "Frame", 200, 200, "MEDIUM", 0, false, 12) end')
        chunks = dict(zip((str(STOCK),) + xml, xml_as_lua((str(STOCK),) + xml, True)))
        for file in files:
            code = chunks.get(file) or (KIT / file).read_bytes().decode("utf-8-sig", "replace")
            # a parent's name with $parent in it
            self.lua.execute(code.replace('_G["\\036parentBody"]', '_G["UMMFrameBody"]'), name=file)

    def start(self):
        for event in ("VARIABLES_LOADED", "PLAYER_ENTERING_WORLD", "LOADING_END"):
            self.g.SendEvent(event)
        self.pictures(3)

    def show(self, code, pictures=2):
        self.run(code)
        self.pictures(pictures)

    def window(self, frame):
        """(left edge, width) of the window that a frame is in. A big one that opens beside its parent is a window of its own."""
        left, _, wide, _ = self.g.Rect(frame)
        parent = frame.parent
        if not parent or not parent.parent or str(parent.name) == "UIParent":
            return left, wide
        start, _, room, _ = self.g.Rect(parent)
        inside = min(left + wide, start + room) - max(left, start)
        return (left, wide) if frame.kind == "Frame" and wide > 100 and inside < wide / 2 else self.window(parent)

    def misfits(self):
        """{(label with # for its numbers, text): why} for what is on the screen now."""
        found = {}
        for name, box in list(self.g.AllFrames().items()):
            text = plain(str(box.text or ""))
            if not text.strip() or box.kind not in ("FontString", "Button") or not box.IsVisible(box, True):
                continue
            size, path = box.drawn or 12, box.drawnIn
            left, _, wide, tall = self.g.Rect(box)
            needs = width(text, size, path)
            why = None
            if box.kind == "Button":
                if wide > 4 and needs > wide - 4:
                    why = f"{needs:.0f} wide on a button of {wide:.0f}"
            elif box.w or len(box.anchors or ()) > 1:
                room = max(1, int(tall / size + 0.1))
                rows = lines(text, size, wide, path)
                if width(text.strip()[0], size, path) > wide:
                    why = f"{wide:.0f} wide, so that not even one letter shows"
                elif rows > room:
                    why = f"{rows} lines of {wide:.0f} in a box for {room}"
            elif box.fromLua:
                why = "a label without a size"
            if box.kind == "FontString" and box.parent:
                start, room = self.window(box.parent)
                free = max(0, wide - needs)
                at = left + {"LEFT": 0, "RIGHT": free}.get(box.justify, free / 2)
                if at < start - 1 or at + wide - free > start + room + 1:
                    why = f"from {at - start:.0f} to {at - start + wide - free:.0f} in a window of {room:.0f}"
            if why:
                found[re.sub(r"\d+", "#", str(name)), text] = why
        return found

    def cut_choices(self, menu):
        """The choices of a drop-down whose text has no room in the closed menu."""
        label = self.g[menu + "Text"]
        room = self.g.Rect(label)[2]
        choices = [str(choice.text) for choice in self.g.Choices(self.g[menu]).values()]
        assert choices, menu + " offers nothing"
        return [choice for choice in choices if width(choice, label.drawn or 12, label.drawnIn) > room + 0.1]
