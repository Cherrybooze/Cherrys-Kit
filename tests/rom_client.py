"""What a stand-in for the game needs for any addon: frames with their scripts and events, and the frames of an addon's
XML files. How frames show, hide and get their events follows the client's own code (CUiFrame, CUiLayout).

FRAMES is Lua code to run first; xml_as_lua gives Lua code that makes the frames of XML files. A stand-in adds the
functions and frames of the game that its addon works with (zbag_client, cinfo_client).
"""
import functools
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "Interface/AddOns/CherrysKit"
NS = "{http://www.runewaker.com/}"

FRAMES = r'''
-- Frames. A method that isn't here does nothing.
local frame, all, listeners, updating = {}, {}, {}, {}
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
-- a box tells its script about a changed text at once
function frame.SetText(self, text)
  text = tostring(text)
  local changed = text ~= self:GetText()
  rawset(self, "text", text)
  if changed then run(self, "OnTextChanged") end
end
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
'''

# what a script is called with
ARGUMENTS = {"OnEvent": "this, event", "OnUpdate": "this, elapsedTime", "OnClick": "this, key",
             "OnDoubleClick": "this, key", "OnMouseDown": "this, key", "OnMouseUp": "this, key",
             "OnKeyDown": "this, key", "OnKeyUp": "this, key", "OnChar": "this, char", "OnMouseWheel": "this, delta",
             "OnValueChanged": "this, arg1"}
# frames that may come without a name
UNNAMED = {NS + kind for kind in ("Frame", "Button", "CheckButton", "EditBox", "Slider", "StatusBar", "ScrollFrame")}
# the named parts of the game's templates that the addon reads or writes
STOCK_TEMPLATES = {"UIDropDownMenuTemplate": ("Text", "Button"), "UIPanelFrameTemplate": ("TitleText",),
                   "UICommonFrameTemplate": ("Title",), "CommonOptionsCheckButtonTemplate": ("Name",)}


def quoted(text):
    return '"%s"' % "".join(c if c.isalnum() or c in " _" else "\\%03d" % ord(c) if ord(c) < 128 else c for c in text)


@functools.lru_cache(maxsize=None)
def xml_as_lua(files):
    '''Lua code for each of these XML files that makes its frames, named texts and textures as the client does: a
    template's parts first, then the frame's own, children before the frame's OnLoad.'''
    templates, chunks = {}, []

    def parts(element):  # the element's templates, outermost first, then itself
        base = templates.get(element.get("inherits"))
        return (parts(base) if base is not None else []) + [element]

    def make(element, parent, lines, scripts):
        chain = parts(element)
        name = (element.get("name") or "%s_unnamed%d" % (parent, len(lines))).replace("$parent", parent or "")
        parent = element.get("parent") or parent
        got = {key: part.get(key) for part in chain for key in ("hidden", "id", "text") if part.get(key) is not None}
        lines.append("Frame(%s, %s, _G[%s], %s)" % (
            quoted(name), got.get("id", "nil"), quoted(parent or ""), "false" if got.get("hidden") == "true" else "true"))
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
