"""What a stand-in for the game needs for any addon: frames with their scripts and events, and the frames of an addon's
XML files. How frames show, hide and get their events follows the client's own code (CUiFrame, CUiLayout).

FRAMES is Lua code to run first; xml_as_lua gives Lua code that makes the frames of XML files. LAYOUT, run after FRAMES,
adds where frames are on the screen and what the mouse does. Game runs an addon in all of this. A stand-in adds the
functions and frames of the game that its addon works with (zbag_client, cinfo_client, cbar_client).
"""
import functools
import xml.etree.ElementTree as ET
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "Interface/AddOns/CherrysKit"
NS = "{http://www.runewaker.com/}"

FRAMES = r'''
-- Frames. A method that isn't here does nothing.
local frame, all, listeners, updating = {}, {}, {}, {}
FrameMethods = frame -- for LAYOUT
local function nothing() end
frame.__index = function(_, key)
  local method = rawget(frame, key)
  if method then return method end
  -- a field that was never set is nil, as in the game
  if type(key) == "string" and string.find(key, "^%u%l") and not string.find(key, "^On%u") then return nothing end
end
local function run(self, script, ...)
  local fn = rawget(self, script)
  if fn then fn(self, ...) end
end
runScript = run
function frame.GetName(self) return rawget(self, "name") end
function frame.GetParent(self) return rawget(self, "parent") end
function frame.GetID(self) return rawget(self, "id") or 0 end
function frame.SetID(self, id) rawset(self, "id", id) end
-- only the frame's own state; IsVisible(true) asks its parents, too
function frame.IsVisible(self, parents)
  if not rawget(self, "visible") then return false end
  local parent = parents and rawget(self, "parent")
  return not parent or parent:IsVisible(true)
end
-- OnShow runs for the frame and everything shown in it, children first; OnHide for the frame alone
local function appear(self)
  local children = rawget(self, "children")
  for i = children and #children or 0, 1, -1 do
    if rawget(children[i], "visible") then appear(children[i]) end
  end
  run(self, "OnShow")
end
function frame.Show(self)
  if rawget(self, "visible") then return end
  rawset(self, "visible", true)
  if self:IsVisible(true) then appear(self) end
end
function frame.Hide(self)
  if rawget(self, "visible") then rawset(self, "visible", false); run(self, "OnHide") end
end
function frame.SetChecked(self, on) rawset(self, "checked", on ~= nil and on ~= false) end
function frame.IsChecked(self) return rawget(self, "checked") == true end
function frame.GetSize(self) return rawget(self, "w") or 450, rawget(self, "h") or 300 end
frame.GetRealSize = frame.GetSize
function frame.GetWidth(self) return (self:GetSize()) end
function frame.GetHeight(self) return (select(2, self:GetSize())) end
function frame.SetSize(self, w, h) rawset(self, "w", w); rawset(self, "h", h) end
function frame.GetPos(self) return rawget(self, "x") or 10, rawget(self, "y") or 20 end
function frame.SetAnchor(self, point, relativePoint, to, x, y)
  local anchors = rawget(self, "anchors") or {}
  rawset(self, "anchors", anchors)
  anchors[#anchors + 1] = { point, relativePoint, type(to) == "table" and to:GetName() or to, x, y }
end
function frame.ClearAllAnchors(self) rawset(self, "anchors", {}) end
function frame.SetAlpha(self, alpha) rawset(self, "alpha", alpha) end
function frame.GetAlpha(self) return rawget(self, "alpha") or 1 end
function frame.SetMinMaxValues(self, low, high)
  rawset(self, "low", low); rawset(self, "high", high)
  self:SetValue(self:GetValue())
end
-- a slider keeps its value inside its limits and tells its script about a changed one
function frame.SetValue(self, value)
  value = math.max(rawget(self, "low") or 0, math.min(rawget(self, "high") or value, value))
  if value ~= self:GetValue() then rawset(self, "value", value); run(self, "OnValueChanged", value) end
end
function frame.GetValue(self) return rawget(self, "value") or 0 end
function frame.AddMessage(self, text) chat[#chat + 1] = text end
function frame.Enable(self) rawset(self, "enabled", true) end
function frame.Disable(self) rawset(self, "enabled", false) end
-- The text that is there already is passed over. A new one is drawn in the font that the label has then: the font alone
-- changes nothing on the screen. A box tells its script about it at once.
function frame.SetText(self, text)
  text = tostring(text)
  if text == self:GetText() then return end
  rawset(self, "text", text); rawset(self, "drawn", rawget(self, "fontSize"))
  run(self, "OnTextChanged")
end
function frame.SetFont(self, path, size) rawset(self, "fontSize", size); return true end
function frame.SetFontSize(self, size) rawset(self, "fontSize", math.floor(size)) end
function frame.GetText(self) return rawget(self, "text") or "" end
function frame.SetColor(self, r, g, b) rawset(self, "color", { r, g, b }) end
function frame.GetColor(self) return unpack(rawget(self, "color") or { 1, 1, 1 }) end
local BUTTONS = { LBUTTON = "LeftButton", RBUTTON = "RightButton", MBUTTON = "MiddleButton", XBUTTON = "OtherButton" }
function frame.RegisterForClicks(self, ...)
  local clicks = {}
  for _, name in ipairs({ ... }) do clicks[name] = true end
  rawset(self, "clicks", clicks)
end
-- A mouse button pressed and let go on a frame. OnClick comes only for the buttons that the frame is registered for, by
-- itself the left one; a tick box changes before it. A disabled frame does nothing.
function Click(self, key)
  if rawget(self, "enabled") == false then return end
  run(self, "OnMouseDown", key)
  local clicks = rawget(self, "clicks")
  if clicks and clicks[BUTTONS[key]] or not clicks and key == "LBUTTON" then
    if rawget(self, "ticks") then self:SetChecked(not self:IsChecked()) end
    run(self, "OnClick", key)
  end
  run(self, "OnMouseUp", key)
end
function frame.RegisterEvent(self, event)
  local list = listeners[event] or {}
  listeners[event] = list
  for _, other in ipairs(list) do if other == self then return end end
  list[#list + 1] = self
end
function frame.UnregisterEvent(self, event)
  for i, other in ipairs(listeners[event] or {}) do
    if other == self then table.remove(listeners[event], i); return end
  end
end
function Frame(name, id, parent, visible)
  local made = setmetatable({ name = name, id = id, visible = visible == true, parent = parent }, frame)
  if parent then
    local children = rawget(parent, "children") or {}
    rawset(parent, "children", children)
    children[#children + 1] = made
  end
  _G[name], all[name] = made, made
  return made
end
function FrameNamed(name) return all[name] end
for _, kind in ipairs({ "Normal", "Pushed", "Highlight" }) do
  local texture = Frame("StandIn" .. kind .. "Texture")
  frame["Get" .. kind .. "Texture"] = function() return texture end
end
-- Reload UI: the client forgets its frames. Their tables stay where they are, but calling one is an error.
local gone = { __index = function(old, key)
  if type(key) == "string" and string.find(key, "^%u%l") and not string.find(key, "^On%u") then
    error("a frame of before Reload UI is used: " .. tostring(rawget(old, "name")) .. ":" .. key)
  end
end }
function ClearFrames()
  for name, old in pairs(all) do if not string.find(name, "^StandIn") then setmetatable(old, gone) end end
  all, listeners, updating = {}, {}, {}
end
-- an event reaches the frames in the order they asked for it, with its values in arg1, arg2
function SendEvent(event, a, b)
  arg1, arg2 = a, b
  for _, listener in ipairs({ unpack(listeners[event] or {}) }) do run(listener, "OnEvent", event) end
end
function SetScript(made, script, fn)
  if script == "OnUpdate" then updating[#updating + 1] = made end
  rawset(made, script, fn)
end
-- One picture of the game: what came from the server (beforePicture), then every frame on screen gets its OnUpdate,
-- then what the client itself writes into its frames (afterPicture).
now, beforePicture, afterPicture = 100, {}, {}
function Picture(elapsed)
  now = now + elapsed
  for _, step in ipairs(beforePicture) do step(elapsed) end
  for _, made in ipairs(updating) do
    if made:IsVisible(true) then run(made, "OnUpdate", elapsed) end
  end
  for _, step in ipairs(afterPicture) do step(elapsed) end
end
function GetTime() return now end
function getglobal(name) return _G[name] end

-- Reload UI: what is to be saved goes to the file, the frames and the game's own files (StockFiles, from the stand-in)
-- start anew, everything else that is in Lua stays. ReadSaved comes after the addons' files.
saved = {}
function SaveVariables(name) saved[name] = true end
local file = {}
function Reload()
  local function copy(value)
    if type(value) ~= "table" then return value end
    local out = {}
    for k, v in pairs(value) do out[k] = copy(v) end
    return out
  end
  file = {}
  for name in pairs(saved) do file[name] = copy(_G[name]) end
  saved = {}
  ClearFrames()
  StockFiles()
end
function ReadSaved() for name, value in pairs(file) do _G[name] = value end end
'''

LAYOUT = r'''
-- Where frames are, worked out from their anchors as CUiLayout::ResetAnchors does. Sizes and offsets are in the
-- interface's units; positions (GetPos) and the mouse are in pixels, which are units times the interface's scale. y goes
-- down. WorldFrame is the whole screen. Not here: a frame without a size of its own takes its parent's in the game.
local frame = FrameMethods
uiScale = uiScale or 1
function GetUIScale() return uiScale end

-- the game keeps an offset with 24 bits, so 0.1 comes back as 0.10000000149012
local function float(value)
  if value == 0 then return 0 end
  local digits, power = math.frexp(value)
  return math.ldexp(math.floor(digits * 2 ^ 24 + 0.5), power - 24)
end

-- where a point lies: 0 left or top, 0.5 the middle, 1 right or bottom
local function share(point)
  return string.find(point, "LEFT") and 0 or string.find(point, "RIGHT") and 1 or 0.5,
    string.find(point, "TOP") and 0 or string.find(point, "BOTTOM") and 1 or 0.5
end

local function textWidth(self) -- of the letters as drawn, colours left out
  local text = string.gsub(string.gsub(self:GetText(), "|c%x%x%x%x%x%x%x%x", ""), "|r", "")
  return #text * (rawget(self, "drawn") or 12) / 2
end

-- left, top, width and height in units
function Rect(self)
  local width, height = rawget(self, "w") or 0, rawget(self, "h") or 0
  if self.kind == "FontString" and width == 0 then width = textWidth(self) end
  local parent, anchors = rawget(self, "parent"), rawget(self, "anchors")
  if not parent then return 0, 0, width, height end
  if not anchors or not anchors[1] then
    local x, y = Rect(parent)
    return x, y, width, height
  end
  local function spot(anchor)
    local x, y, w, h = Rect(anchor[3])
    local sx, sy = share(anchor[2])
    return x + sx * w + anchor[4], y + sy * h + anchor[5]
  end
  local x, y = spot(anchors[1])
  local sx, sy = share(anchors[1][1])
  if anchors[2] then -- on opposite sides they set the size, too
    local x2, y2 = spot(anchors[2])
    local tx, ty = share(anchors[2][1])
    local corners = sx == sy and tx == ty and math.abs(sx - tx) == 1
    if corners or sy == ty and math.abs(sx - tx) == 1 then width = math.abs(x - x2) end
    if corners or sx == tx and math.abs(sy - ty) == 1 then height = math.abs(y - y2) end
  end
  return x - sx * width, y - sy * height, width, height
end
function frame.GetSize(self) return select(3, Rect(self)) end
frame.GetRealSize = frame.GetSize
function frame.GetPos(self) local x, y = Rect(self); return x * uiScale, y * uiScale end
function frame.SetWidth(self, w) rawset(self, "w", w) end
function frame.SetHeight(self, h) rawset(self, "h", h) end
function frame.SetAnchor(self, point, relativePoint, to, x, y)
  local anchors = rawget(self, "anchors") or {}
  rawset(self, "anchors", anchors)
  if type(to) == "string" then to = _G[to] end
  if to == nil or to == self then to = rawget(self, "parent") end
  anchors[#anchors + 1] = { point, relativePoint or point, to, float(x or 0), float(y or 0) }
end
function frame.GetAnchor(self, index)
  local anchor = (rawget(self, "anchors") or {})[(index or 0) + 1]
  if anchor then return unpack(anchor) end
  return "", "", nil, 0, 0
end

-- Children are kept from the lowest to the highest: strata, then frame level, then the last one made or clicked.
local STRATA = { BACKGROUND = 1, LOW = 2, MEDIUM = 3, HIGH = 4, DIALOG = 5, TOOLTIP = 6 }
local function above(a, b)
  if a.strata ~= b.strata then return a.strata > b.strata end
  return a.level > b.level
end
local function raise(self)
  local parent = rawget(self, "parent")
  if not parent then return end
  local children, at = parent.children, nil
  for i, child in ipairs(children) do if child == self then at = i end end
  table.remove(children, at)
  at = #children + 1
  while at > 1 and above(children[at - 1], self) do at = at - 1 end
  table.insert(children, at, self)
end
-- What an XML file says about a frame, text or texture; made without one, it is a frame that the mouse goes through.
function Place(self, kind, w, h, strata, level, mouse, fontSize)
  self.kind, self.w, self.h, self.mouse, self.fontSize, self.drawn = kind, w, h, mouse, fontSize, fontSize
  self.strata, self.level = STRATA[strata], level
  raise(self)
end
local make = Frame
function Frame(...)
  local made = make(...)
  made.kind, made.strata, made.level = "Frame", STRATA.MEDIUM, 0
  raise(made)
  return made
end

---------------------------------------------------------------------------
-- The mouse, as CUi::Update works: the buttons, then who has the mouse over it, then the frames that are being moved
---------------------------------------------------------------------------
local mouse = { x = 500, y = 400, wheel = 0, down = {}, up = {} } -- what is done with it until the next picture
local x, y, over, captured, capturedBy, pressed = 500, 400, nil, nil, nil, {}
function GetCursorPos(units)
  local by = units and uiScale or 1
  return x / by, y / by
end
local function contains(self)
  local left, top, width, height = Rect(self)
  return x >= left * uiScale and y >= top * uiScale and x <= (left + width) * uiScale and y <= (top + height) * uiScale
end
function UnderMouse(self)
  self = self or WorldFrame
  if not rawget(self, "visible") or self.kind == "Texture" or self.kind == "FontString" then return nil end
  local children = rawget(self, "children") or {}
  for i = #children, 1, -1 do
    local found = UnderMouse(children[i])
    if found then return found end
  end
  if rawget(self, "mouse") and contains(self) then return self end
end
local BUTTONS = { LBUTTON = "LeftButton", RBUTTON = "RightButton", MBUTTON = "MiddleButton" }
local function takes(self, key) -- a button's OnClick, by itself for the left one
  local clicks = rawget(self, "clicks")
  if clicks then return clicks[BUTTONS[key]] end
  return key == "LBUTTON"
end
local moving = {}
function frame.StartMoving(self) moving[self] = true end
function frame.StopMovingOrSizing(self) moving[self] = nil end
beforePicture[#beforePicture + 1] = function()
  local dx, dy = (mouse.x - x) / uiScale, (mouse.y - y) / uiScale
  x, y = mouse.x, mouse.y
  local on = UnderMouse()
  local first = captured or on
  if first and rawget(first, "enabled") ~= false then
    if mouse.wheel ~= 0 then runScript(first, "OnMouseWheel", mouse.wheel) end
    for key in pairs(mouse.down) do
      if not captured then
        captured, capturedBy = first, key
        local lift = first
        while lift do raise(lift); lift = rawget(lift, "parent") end
      end
      pressed[key] = first
      runScript(first, "OnMouseDown", key)
    end
    for key in pairs(mouse.up) do
      if pressed[key] == first and contains(first) and takes(first, key) then
        if rawget(first, "ticks") then first:SetChecked(not first:IsChecked()) end
        runScript(first, "OnClick", key)
      end
      if key == capturedBy then captured, capturedBy = nil, nil end
    end
  end
  for key in pairs(mouse.up) do -- comes to the frame that was pressed, wherever the mouse is by now
    local self = pressed[key]
    pressed[key] = nil
    if self and rawget(self, "enabled") ~= false then runScript(self, "OnMouseUp", key) end
  end
  mouse.wheel, mouse.down, mouse.up = 0, {}, {}
  if over ~= on then
    if over then runScript(over, "OnLeave") end
    over = on
    if over then runScript(over, "OnEnter") end
  end
  for self in pairs(moving) do
    if rawget(self, "visible") then
      for _, anchor in ipairs(self.anchors) do anchor[4], anchor[5] = float(anchor[4] + dx), float(anchor[5] + dy) end
    end
  end
end
-- What a hand does, a picture each. Positions are pixels.
local function picture() Picture(0.02) end
function MouseTo(toX, toY) mouse.x, mouse.y = toX, toY; picture() end
function MouseDown(key) mouse.down[key] = true; picture() end
function MouseUp(key) mouse.up[key] = true; picture() end
function Roll(delta) mouse.wheel = delta; picture() end
-- the middle of a frame, in pixels
function Middle(self)
  local left, top, width, height = Rect(self)
  return (left + width / 2) * uiScale, (top + height / 2) * uiScale
end
local clear = ClearFrames
function ClearFrames()
  clear()
  over, captured, capturedBy, pressed, moving = nil, nil, nil, {}, {}
end
'''

# what a script is called with
ARGUMENTS = {"OnEvent": "this, event", "OnUpdate": "this, elapsedTime", "OnClick": "this, key",
             "OnDoubleClick": "this, key", "OnMouseDown": "this, key", "OnMouseUp": "this, key",
             "OnKeyDown": "this, key", "OnKeyUp": "this, key", "OnChar": "this, char", "OnMouseWheel": "this, delta",
             "OnValueChanged": "this, arg1"}
# frames that may come without a name
UNNAMED = {NS + kind for kind in ("Frame", "Button", "CheckButton", "EditBox", "Slider", "StatusBar", "ScrollFrame")}
# these take the mouse whatever enableMouse says
ALWAYS_MOUSE = {NS + kind for kind in ("Button", "CheckButton", "EditBox", "Slider")}
# the named parts of the game's templates that the addon reads or writes
STOCK_TEMPLATES = {"UIDropDownMenuTemplate": ("Text", "Button"), "UIPanelFrameTemplate": ("TitleText",),
                   "UICommonFrameTemplate": ("Title",), "CommonOptionsCheckButtonTemplate": ("Name",)}


def quoted(text):
    return '"%s"' % "".join(c if c.isalnum() or c in " _" else "\\%03d" % ord(c) if ord(c) < 128 else c for c in text)


@functools.lru_cache(maxsize=None)
def xml_as_lua(files, layout=False):
    '''Lua code for each of these XML files that makes its frames, named texts and textures as the client does: a
    template's parts first, then the frame's own, children before the frame's OnLoad. layout: gives them their sizes,
    anchors and layers, too, for a stand-in with LAYOUT.'''
    templates, chunks = {}, []

    def parts(element):  # the element's templates, outermost first, then itself
        base = templates.get(element.get("inherits"))
        return (parts(base) if base is not None else []) + [element]

    def place(element, chain, name, parent, lines):
        def last(path):  # what the frame itself or else its last template says
            return next((found for part in reversed(chain) for found in part.findall(path)), None)

        def pair(found):
            return (found.get("x", "0"), found.get("y", "0")) if found is not None else ("0", "0")
        kind = element.tag.replace(NS, "")
        got = {key: part.get(key) for part in chain for key in ("frameStrata", "frameLevel", "enableMouse", "justifyH")
               if part.get(key)}
        font = last(NS + "FontHeight/" + NS + "AbsValue")
        lines.append("Place(_G[%s], '%s', %s, %s, '%s', %s, %s, %s, '%s')" % (
            quoted(name), kind, *pair(last(NS + "Size/" + NS + "AbsDimension")), got.get("frameStrata", "MEDIUM"),
            got.get("frameLevel", "0"), "true" if got.get("enableMouse") == "true" or NS + kind in ALWAYS_MOUSE else "false",
            font.get("val") if font is not None else "12", got.get("justifyH", "")))
        anchors = last(NS + "Anchors")
        for anchor in anchors if anchors is not None else ():
            to = anchor.get("relativeTo", "$parent").replace("$parent", parent or "")
            x, y = pair(anchor.find(NS + "Offset/" + NS + "AbsDimension"))
            lines.append("_G[%s]:SetAnchor('%s', '%s', %s, %s, %s)" % (
                quoted(name), anchor.get("point"), anchor.get("relativePoint", anchor.get("point")), quoted(to), x, y))

    def make(element, parent, lines, scripts):
        chain = parts(element)
        name = (element.get("name") or "%s_unnamed%d" % (parent, len(lines))).replace("$parent", parent or "")
        parent = element.get("parent") or parent
        got = {key: part.get(key) for part in chain for key in ("hidden", "id", "text") if part.get(key) is not None}
        lines.append("Frame(%s, %s, _G[%s], %s)" % (
            quoted(name), got.get("id", "nil"), quoted(parent or ""), "false" if got.get("hidden") == "true" else "true"))
        if layout:
            place(element, chain, name, parent, lines)
        if element.tag == NS + "CheckButton":
            lines.append("_G[%s].ticks = true" % quoted(name))
        if got.get("text"):
            lines.append("rawset(_G[%s], 'text', %s)" % (quoted(name), quoted(got["text"])))
        for part in STOCK_TEMPLATES.get(chain[0].get("inherits"), ()):
            lines.append("Frame(%s, nil, _G[%s], true)" % (quoted(name + part), quoted(name)))
        if element.tag == NS + "GameTooltip":
            lines.append("Tooltip(%s, UIParent)" % quoted(name))
        own = {}
        for part in chain:
            children(part, name, lines, scripts)
            for entry in part.findall(NS + "Scripts/*"):
                own[entry.tag.replace(NS, "")] = entry.text or ""
        for script, body in own.items():
            number = scripts.setdefault((ARGUMENTS.get(script, "this"), body), len(scripts) + 1)
            if script != "OnLoad":
                lines.append("SetScript(_G[%s], %s, S[%d])" % (quoted(name), quoted(script), number))
        if "OnLoad" in own:
            lines.append("S[%d](_G[%s])" % (scripts[("this", own["OnLoad"])], quoted(name)))

    def children(element, name, lines, scripts):
        for child in element:
            if child.tag in (NS + "Frames", NS + "Layers", NS + "Layer"):
                children(child, name, lines, scripts)
            elif child.get("name") and child.tag not in (NS + "Scripts", NS + "Anchors") or child.tag in UNNAMED:
                make(child, name, lines, scripts)

    for file in files:
        lines, scripts = [], {}
        for element in ET.parse(KIT / file).getroot():
            if element.get("virtual") == "true":
                templates[element.get("name")] = element
            elif element.get("name"):
                make(element, None, lines, scripts)
        head = ["local S = {}"] + ["S[%d] = function(%s) %s\nend" % (number, arguments, body)
                                   for (arguments, body), number in scripts.items()]
        # a Lua function has room for a limited number of constants
        steps = ["do local function step()\n%s\nend step() end" % "\n".join(lines[i:i + 5000])
                 for i in range(0, len(lines), 5000)]
        chunks.append("\n".join(head + steps))
    return tuple(chunks)


def lua_value(lua, value):
    """A Python dict, list or plain value as a Lua one."""
    if isinstance(value, dict):
        return lua.table_from({key: lua_value(lua, item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return lua.table_from([lua_value(lua, item) for item in value])
    return value


class Game:
    """The game after a login, with one addon of the kit. A stand-in says which folder the addon is in and gives the Lua
    code of its game (with a function StockFiles that makes the game's own frames). saved: the saved tables of an earlier
    session; setup: Lua code to run before the addon's files; given: globals that the stand-in's code needs."""

    folder, client, layout = None, None, False

    def __init__(self, saved=None, start=True, setup="", **given):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.g = self.lua.globals()
        for name, value in given.items():
            self.g[name] = lua_value(self.lua, value)
        self.lua.execute(self.client)
        load = self.lua.eval("function(read) loadfile = function(path) local text = read(path) "
                             "if not text then return nil, 'cannot open ' .. path end return loadstring(text, path) end "
                             "dofile = function(path) return assert(loadfile(path))() end end")
        load(self._read)
        # as in the game: no os and io library
        self.lua.execute("os, io, debug, package, require, module = nil "
                         'CherrysKit_Paths = { %s = "Interface/AddOns/CherrysKit/%s/" }' % (self.folder, self.folder))
        self.lua.execute(setup)
        self.load()
        for name, value in (saved or {}).items():  # read before VARIABLES_LOADED is sent
            self.g[name] = lua_value(self.lua, value)
        if start:
            self.start()

    @staticmethod
    def _read(path):
        file = ROOT / path.replace("\\", "/")
        return file.read_bytes().decode("utf-8-sig", "replace") if file.is_file() else None

    def load(self):
        """Runs the addon's files in the hub's order."""
        files = [line.strip() for line in (KIT / "CherrysKit.toc").read_text(encoding="utf-8-sig").splitlines()
                 if line.startswith(self.folder + "/")]
        xml = tuple(file for file in files if file.endswith(".xml"))
        chunks = dict(zip(xml, xml_as_lua(xml, self.layout)))
        for file in files:
            self.lua.execute(chunks.get(file) or (KIT / file).read_bytes().decode("utf-8-sig"), name=file)

    def start(self):
        self.g.SendEvent("VARIABLES_LOADED")
        self.g.SendEvent("LOADING_END")
        self.pictures(2)

    def reload(self):
        """Reload UI."""
        self.g.Reload()
        self.load()
        self.g.ReadSaved()
        self.start()

    def eval(self, code):
        return self.lua.eval(code)

    def run(self, code):
        self.lua.execute(code)

    def pictures(self, count=1, elapsed=0.02):
        for _ in range(count):
            self.g.Picture(elapsed)

    def seconds(self, seconds, elapsed=0.02):
        self.pictures(round(seconds / elapsed), elapsed)

    def click(self, name, key="LBUTTON"):
        """Clicks a frame that is on the screen."""
        assert self.g[name] and self.eval(f"{name}:IsVisible(true)"), f"{name} can't be clicked now"
        self.g.Click(self.g[name], key)

    def command(self, line):
        """Types a slash command."""
        name, _, rest = line.partition(" ")
        for key, handler in self.g.SlashCmdList.items():
            number = 1
            while self.g[f"SLASH_{key}{number}"]:
                if self.g[f"SLASH_{key}{number}"] == name:
                    return handler(self.g.DEFAULT_CHAT_EDITBOX, rest)
                number += 1
        raise AssertionError(f"no command {name}")

    @property
    def chat(self):
        return list(self.g.chat.values())
