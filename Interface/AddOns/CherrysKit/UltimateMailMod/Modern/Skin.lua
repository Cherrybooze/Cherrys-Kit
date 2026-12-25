-- Cherry's Kit: the look of the modern mail window and of the settings window: colours, labels,
-- buttons, text boxes and what they do with the mouse and the keyboard. Read by Modern/Loader.lua the
-- first time either window opens. Skins follow rom weakauras (WeakAuras' textures and colours); the
-- icons come from rom weakauras and Cherry's Bar, copied into Textures/Modern so Ultimate Mail Mod
-- works on its own (tools/build_umm_modern_assets.py).
--
-- Frames come from Modern.xml and Menu/Settings.xml; their handlers call UMMModern_On, which runs
-- frame.ummOn[event]. All buttons share one handler table and read what to do from fields on the
-- button (ummClick and so on), so nothing is created while a window is used. Textures and labels are
-- made here, once.

local M = UMMModern;

local function default(name, text)
  if (_G[name] == nil) then _G[name] = text; end
end
M.Default = default;

-- Both windows are laid out in units and drawn at this scale (the mail window times its own scale
-- setting, /umm scale): 1.2 made the first in-game build easier to read.
M.BASE_SCALE = 1.2;
M.CAP = 999999999;
local MEDIA = UMMPath.."Textures/Modern/";
local FONT = UMMPath.."Fonts/FiraSans-Medium.ttf";
M.MEDIA, M.FONT = MEDIA, FONT;

-- ### Colours (rom weakauras' skin) ###

local STYLES = {
  choice   = { edge = {0.12, 0.43, 0.53}, fill = {0.035, 0.085, 0.12}, text = {0.90, 0.95, 1.00} },
  action   = { edge = {0.70, 0.51, 0.14}, fill = {0.06, 0.06, 0.05},   text = {1.00, 0.86, 0.55} },
  save     = { edge = {0.95, 0.73, 0.20}, fill = {0.55, 0.37, 0.12},   text = {1.00, 0.97, 0.88} },
  positive = { edge = {0.12, 0.65, 0.32}, fill = {0.03, 0.11, 0.08},   text = {0.30, 1.00, 0.55} },
  danger   = { edge = {0.72, 0.27, 0.25}, fill = {0.10, 0.04, 0.05},   text = {1.00, 0.42, 0.42} },
  quiet    = { edge = {0.22, 0.31, 0.40}, fill = {0.035, 0.085, 0.12}, text = {0.72, 0.80, 0.86} },
  row      = { edge = {0.07, 0.15, 0.19}, fill = {0.025, 0.055, 0.075}, text = {0.86, 0.92, 0.96} },
};
M.STYLES = STYLES;
local HOVER_EDGE, HOVER_FILL = {0, 0.85, 0.88}, {0.06, 0.17, 0.22};
local PRESS_FILL = {0.015, 0.045, 0.07};
local SELECT_EDGE, SELECT_FILL = {0, 0.85, 0.88}, {0.04, 0.22, 0.28};

M.C = {
  bg      = {0.016, 0.04, 0.055},
  bar     = {0.03, 0.075, 0.10},
  panel   = {0.025, 0.06, 0.08},
  line    = {0.12, 0.43, 0.53},
  dim     = {0.50, 0.60, 0.66},
  text    = {0.88, 0.94, 0.98},
  head    = {0.55, 0.86, 0.95},
  gold    = {1.00, 0.83, 0.37},
  gem     = {0.56, 0.89, 1.00},
  good    = {0.30, 1.00, 0.55},
  warn    = {1.00, 0.80, 0.30},
  bad     = {1.00, 0.40, 0.40},
  own     = {1.00, 0.60, 0.46},
  friend  = {0.45, 0.82, 1.00},
  guild   = {0.45, 0.95, 0.55},
  other   = {0.96, 0.90, 0.70},
};
local C = M.C;

-- ### Making textures and labels (once, while building) ###

local LAYERS = { BACKGROUND = 1, BORDER = 2, ARTWORK = 3, OVERLAY = 4, HIGHLIGHT = 5 };
local made = 0;

local function newName(kind)
  made = made + 1;
  return "UMMModern"..kind..made;
end

local function setColor(obj, rgb, alpha)
  if (obj.SetColor) then obj:SetColor(rgb[1], rgb[2], rgb[3]); else obj:SetVertexColor(rgb[1], rgb[2], rgb[3]); end
  if (alpha) then obj:SetAlpha(alpha); end
end
M.SetColor = setColor;

function M.Size(obj, w, h)
  if (w) then obj:SetWidth(w); end
  if (h) then obj:SetHeight(h); end
end

-- Places obj by its top left corner at x, y (down is +y) inside rel (a frame or its name).
function M.Place(obj, rel, x, y, w, h, point, relPoint)
  obj:ClearAllAnchors();
  obj:SetAnchor(point or "TOPLEFT", relPoint or point or "TOPLEFT", type(rel) == "string" and rel or rel:GetName(), x or 0, y or 0);
  M.Size(obj, w, h);
end

function M.Texture(parent, layer, file, rgb, alpha)
  local t = CreateUIComponent("Texture", newName("T"), parent:GetName());
  parent:SetLayers(LAYERS[layer] or 3, t);
  t:SetTexture(MEDIA..(file or "white")..".tga");
  if (rgb) then setColor(t, rgb, alpha); end
  return t;
end

-- A texture from anywhere (item icons): path as the game gives it.
function M.Icon(parent, layer, size)
  local t = CreateUIComponent("Texture", newName("I"), parent:GetName());
  parent:SetLayers(LAYERS[layer] or 3, t);
  M.Size(t, size, size);
  return t;
end

local function justify(fs, how)
  if (fs.SetJustifyHType) then fs:SetJustifyHType(how); elseif (fs.SetJustifyH) then fs:SetJustifyH(how); end
end
M.Justify = justify;

function M.Font(fs, size)
  fs:SetFont(FONT, size or 12, "NORMAL", "NORMAL");
end

-- A label. name: a global of its own (the settings window's), else it gets a number.
function M.Label(parent, size, rgb, how, layer, name)
  local fs = CreateUIComponent("FontString", name or newName("F"), parent:GetName());
  parent:SetLayers(LAYERS[layer or "OVERLAY"], fs);
  M.Font(fs, size);
  setColor(fs, rgb or C.text);
  justify(fs, how or "LEFT");
  return fs;
end

-- Text with a colour, for labels that change colour with their text.
function M.SetText(fs, text, rgb)
  fs:SetText(text or "");
  if (rgb) then setColor(fs, rgb); end
end

-- How wide text is in the windows' font. The game sizes a label that Modern.xml gives no size by its
-- text (UMMModernRuler); without its answer the width is guessed from the number of letters.
function M.TextWidth(text, size)
  size = size or 12;
  local ruler = UMMModernRuler;
  if (ruler) then
    ruler:SetText("");
    M.Font(ruler, size);
    ruler:SetText(text);
    local w = ruler:GetWidth();
    ruler:SetText("");
    if (type(w) == "number" and w > 0) then return w; end
  end
  local letters = string.gsub(text, "[\128-\191]", "");
  return string.len(letters) * size * 0.55;
end

-- The width a button needs for its text, at least `least`; iconSize for one with an icon in front.
function M.FitWidth(text, least, size, iconSize)
  local w = math.ceil(M.TextWidth(text, size)) + (iconSize and iconSize + 17 or 16);
  return math.max(least or 0, w);
end

-- The widest of these texts.
function M.Widest(texts, size)
  local widest, most = "", -1;
  for i = 1, table.getn(texts) do
    local w = M.TextWidth(texts[i], size);
    if (w > most) then widest, most = texts[i], w; end
  end
  return widest;
end

-- Widths for a row of buttons that share `room` (its gaps left out): each its text (texts: the widest
-- each will show) and an equal part of the rest. Also returns the letter size: `size`, or 11 where that
-- leaves the texts no air.
function M.ShareWidths(texts, room, size)
  local n = table.getn(texts);
  for s = size, math.min(size, 11), -1 do
    local widths, rest = {}, room;
    for i = 1, n do
      widths[i] = math.ceil(M.TextWidth(texts[i], s));
      rest = rest - widths[i];
    end
    local pad = math.floor(rest / n);
    if (pad >= 8 or s <= 11) then
      for i = 1, n do widths[i] = widths[i] + math.max(4, pad); end
      widths[n] = widths[n] + math.max(0, rest - pad * n);
      return widths, s;
    end
  end
end

-- The same for a row with widths of its own: they stay as long as every text fits in them.
function M.RowWidths(widths, texts, size)
  local room, fits = 0, true;
  for i = 1, table.getn(widths) do
    room = room + widths[i];
    if (M.TextWidth(texts[i], size) + 6 > widths[i]) then fits = false; end
  end
  if (fits) then return widths, size; end
  return M.ShareWidths(texts, room, size);
end

-- A flat panel: fill and four 1 px edges in parent's background layers, placed at x, y.
function M.Panel(parent, x, y, w, h, fill, edge, alpha)
  local p = { fill = M.Texture(parent, "BACKGROUND", "white", fill or C.panel, alpha or 1) };
  M.Place(p.fill, parent, x, y, w, h);
  if (edge ~= false) then
    local rgb = edge or STYLES.quiet.edge;
    p.top = M.Texture(parent, "BORDER", "white", rgb); M.Place(p.top, parent, x, y, w, 1);
    p.bottom = M.Texture(parent, "BORDER", "white", rgb); M.Place(p.bottom, parent, x, y + h - 1, w, 1);
    p.left = M.Texture(parent, "BORDER", "white", rgb); M.Place(p.left, parent, x, y, 1, h);
    p.right = M.Texture(parent, "BORDER", "white", rgb); M.Place(p.right, parent, x + w - 1, y, 1, h);
  end
  return p;
end

-- A thin line (separator or accent).
function M.Line(parent, x, y, w, h, rgb, alpha)
  local t = M.Texture(parent, "BORDER", "white", rgb or C.line, alpha or 0.6);
  M.Place(t, parent, x, y, w, h);
  return t;
end

-- Where a list the mouse wheel scrolls stands: a thin mark along its right edge, shown only while the
-- list has more rows than fit. mark:Set(offset, rows, total) moves it.
local Mark = {};
Mark.__index = Mark;

function Mark:Set(offset, rows, total)
  if (total <= rows) then
    self.track:Hide(); self.thumb:Hide();
    return;
  end
  local size = math.max(14, math.floor(self.h * rows / total));
  local y = math.floor((self.h - size) * offset / (total - rows) + 0.5);
  M.Place(self.thumb, self.parent, self.x, self.y + y, self.w, size);
  self.track:Show(); self.thumb:Show();
end

function M.ScrollMark(parent, x, y, h)
  local mark = setmetatable({ parent = parent, x = x, y = y, w = 4, h = h }, Mark);
  mark.track = M.Texture(parent, "BORDER", "white", C.bar, 1);
  M.Place(mark.track, parent, x, y, mark.w, h);
  mark.thumb = M.Texture(parent, "ARTWORK", "white", STYLES.choice.edge, 0.9);
  M.Place(mark.thumb, parent, x, y, mark.w, 14);
  mark.track:Hide(); mark.thumb:Hide();
  return mark;
end

-- ### Formatting ###

function M.Gold(n)
  return UMMFormatNumber(n or 0);
end

-- Gold the character carries (the game's GetPlayerMoney("copper")).
function M.OnHand()
  local value = GetPlayerMoney and GetPlayerMoney("copper");
  return tonumber(value) or 0;
end

-- Name colour by who it is: own character, friend, guild member, anyone else.
function M.WhoColor(name)
  local kind = UMMFriends:GetFriendType(name or "");
  if (kind == "Character") then return C.own, kind; end
  if (kind == "Friend") then return C.friend, kind; end
  if (kind == "Guildie") then return C.guild, kind; end
  return C.other, kind;
end

-- "3d", "20h": the time a mail has left, and its colour.
function M.Days(days)
  days = tonumber(days) or 0;
  if (days < 1) then
    return string.format("%dh", math.max(1, math.floor(days * 24))), C.bad;
  end
  local whole = math.floor(days) + 1;
  if (whole <= 1) then return "1d", C.bad; end
  if (whole <= 3) then return whole.."d", C.warn; end
  return whole.."d", C.dim;
end

-- ### Buttons: one handler table for all of them ###

local function mask(w, h)
  if (h > 48) then return "white"; end
  local mw = (w <= 40 and 32) or (w <= 80 and 64) or (w <= 160 and 128) or 256;
  return "round-"..mw.."-32";
end

function M.Paint(b)
  local s = b.umm;
  if (not s) then return; end
  local style = STYLES[s.style] or STYLES.choice;
  local edge, fill = style.edge, style.fill;
  if (s.selected) then
    edge, fill = SELECT_EDGE, SELECT_FILL;
  end
  if (s.hover and s.enabled and s.style ~= "row") then edge = HOVER_EDGE; end
  if (s.hover and s.enabled and not s.selected and s.style ~= "save") then fill = HOVER_FILL; end
  if (s.pressed and s.enabled) then fill = PRESS_FILL; end
  local alpha = s.enabled and 1 or 0.45;
  if (s.style == "row" and not s.selected and not s.hover) then
    setColor(s.edge, edge, s.rowAlpha or 0.0);
  else
    setColor(s.edge, edge, alpha);
  end
  setColor(s.fill, fill, s.style == "row" and (s.selected and 0.95 or (s.hover and 0.85 or 0.0)) or alpha);
  if (s.label) then setColor(s.label, s.textColor or style.text, alpha); end
  if (s.icon) then s.icon:SetAlpha(alpha); end
end

local function tooltip(b)
  local tip = b.ummTip;
  if (type(tip) == "function") then tip = tip(b); end
  if (not tip or not GameTooltip) then return; end
  GameTooltip:SetOwner(b, "ANCHOR_BOTTOMRIGHT", 0, 0);
  GameTooltip:SetText(tip[1]);
  for i = 2, table.getn(tip) do GameTooltip:AddLine(tip[i], 1, 1, 1); end
  GameTooltip:Show();
  M.tipOwner = b;
end
M.Tooltip = tooltip;

function M.HideTip(b)
  if (M.tipOwner == b or b == nil) then
    M.tipOwner = nil;
    if (GameTooltip) then GameTooltip:Hide(); end
  end
end

-- A mouse button went down on a part of the window: an open name list closes unless it was on it
-- (Modern/Picker.lua).
local function anyDown(part)
  if (M.OnDown) then M.OnDown(part); end
end

M.BUTTON = {
  enter = function(b)
    if (b.umm) then b.umm.hover = true; M.Paint(b); end
    if (b.ummEnter) then b.ummEnter(b); elseif (b.ummTip) then tooltip(b); end
  end,
  leave = function(b)
    if (b.umm) then b.umm.hover = false; b.umm.pressed = false; M.Paint(b); end
    if (b.ummLeave) then b.ummLeave(b); end
    M.HideTip(b);
  end,
  down = function(b, key)
    anyDown(b);
    if (b.umm and (key ~= "RBUTTON" or b.ummRight)) then b.umm.pressed = true; M.Paint(b); end
    if (b.ummDown) then b.ummDown(b, key); end
  end,
  up = function(b, key)
    local s = b.umm;
    local pressed = s and s.pressed;
    if (s) then s.pressed = false; M.Paint(b); end
    if (b.ummUp) then b.ummUp(b, key); end
    -- the game's OnClick comes for the left button only: a right click is one that starts and ends here
    if (pressed and s.enabled and key == "RBUTTON" and b.ummRight) then b.ummRight(b); end
  end,
  click = function(b, key)
    if (b.umm and not b.umm.enabled) then return; end
    if (b.ummClick) then b.ummClick(b, key); end
  end,
  wheel = function(b, delta)
    if (b.ummWheel) then b.ummWheel(b, tonumber(delta) or 0); end
  end,
  drop = function(b)
    if (b.ummDrop) then b.ummDrop(b); end
  end,
};

-- Skins a button from Modern.xml and places it. opts: style, text, icon, iconSize, justify, tip,
-- click, right (what a right click does), size (label), selected.
function M.Button(b, parent, x, y, w, h, opts)
  opts = opts or {};
  M.Place(b, parent, x, y, w, h);
  local s = b.umm;
  if (not s) then
    s = { enabled = true };
    b.umm = s;
    s.edge = M.Texture(b, "BACKGROUND", mask(w, h));
    s.fill = M.Texture(b, "BORDER", mask(w, h));
    M.Place(s.edge, b, 0, 0, w, h);
    M.Place(s.fill, b, 1, 1, w - 2, h - 2);
  end
  s.style = opts.style or "choice";
  s.selected = opts.selected and true or false;
  local left = 6;
  if (opts.icon) then
    local size = opts.iconSize or math.min(18, h - 6);
    s.icon = s.icon or M.Texture(b, "ARTWORK", opts.icon);
    s.icon:SetTexture(MEDIA..opts.icon..".tga");
    local ix = (opts.text and opts.text ~= "") and 6 or math.floor((w - size) / 2);
    M.Place(s.icon, b, ix, math.floor((h - size) / 2), size, size);
    left = ix + size + 5;
  end
  if (opts.text) then
    s.label = s.label or M.Label(b, opts.size or 12, nil, opts.justify or (opts.icon and "LEFT" or "CENTER"));
    local how = opts.justify or (opts.icon and "LEFT" or "CENTER");
    justify(s.label, how);
    if (how == "CENTER" and not opts.icon) then
      M.Place(s.label, b, 2, 0, w - 4, h);
    else
      M.Place(s.label, b, left, 0, w - left - 4, h);
    end
    s.label:SetText(opts.text);
  end
  b.ummOn = M.BUTTON;
  b.ummClick = opts.click or b.ummClick;
  b.ummRight = opts.right or b.ummRight;
  b.ummTip = opts.tip or b.ummTip;
  b:Show();
  M.Paint(b);
  return b;
end

function M.ButtonText(b, text, rgb)
  local s = b.umm;
  if (s and s.label) then
    s.label:SetText(text or "");
    s.textColor = rgb;
    M.Paint(b);
  end
end

function M.ButtonIcon(b, icon)
  local s = b.umm;
  if (s and s.icon) then s.icon:SetTexture(MEDIA..icon..".tga"); end
end

-- A tick box with its text beside it: a button whose icon is the box. opts as for M.Button.
function M.Check(b, parent, x, y, w, h, opts)
  opts.icon, opts.iconSize, opts.size = "CheckboxOff", 14, opts.size or 12;
  opts.style = opts.style or "quiet";
  return M.Button(b, parent, x, y, w, h, opts);
end

function M.SetCheck(b, on)
  b.ummChecked = on and true or false;
  M.ButtonIcon(b, on and "CheckboxOn" or "CheckboxOff");
end

function M.Enable(b, on)
  on = on and true or false;
  local s = b.umm;
  if (s and s.enabled == on) then return; end
  if (on) then b:Enable(); else b:Disable(); end
  if (s) then s.enabled = on; s.pressed = false; M.Paint(b); end
end

function M.Select(b, on)
  local s = b.umm;
  on = on and true or false;
  if (s and s.selected ~= on) then s.selected = on; M.Paint(b); end
end

-- A frame that only takes the mouse (lists, the title bar): handlers by field, like buttons.
function M.Hit(f, parent, x, y, w, h)
  if (parent) then M.Place(f, parent, x, y, w, h); end
  f.ummOn = M.BUTTON;
  f:Show();
  return f;
end

-- ### Edit boxes ###
-- A box from Modern.xml draws nothing but its text: the rounded box around it is made here, like a
-- button's, with a bright edge while the cursor is in it.

local EDIT_FILL = {0.010, 0.026, 0.036};
local EDIT_LEFT = 7;   -- where Modern.xml starts a one-line box's text (TextInsets)

function M.PaintEdit(e)
  local s = e.ummSkin;
  if (not s) then return; end
  setColor(s.edge, (M.focus == e and SELECT_EDGE) or (s.hover and STYLES.choice.edge) or STYLES.quiet.edge);
end

local pendingGold = {};

local function regroupGold()
  for box in pairs(pendingGold) do
    pendingGold[box] = nil;
    local text = box:GetText() or "";
    if (text ~= box.ummShown) then
      local grouped, caret = UMMSettingsUI_RegroupGold(box.ummShown or "", text, box.ummMax);
      box.ummShown = grouped;
      if (grouped ~= text) then
        box.ummQuiet = true;
        box:SetText(grouped);
        box.ummQuiet = false;
        box:HighlightText(caret, caret);   -- caret without a selection
      end
    end
    if (box.ummAfter) then box.ummAfter(box); end
  end
end

-- ### Ctrl+Backspace ###
-- The client has none of its own. With Ctrl held, Windows turns Backspace into a DEL character:
-- a text box types it where the caret is (after deleting a selection), a number box drops it.
-- OnKeyDown says the keys were pressed; the work waits a frame, as the client places the caret
-- only after the text handler. The caret counts UTF-16 units, Lua strings count UTF-8 bytes.

local DEL = "\127";
local pendingBack = {};

-- bytes of the character starting with byte b, and the UTF-16 units it takes
local function charSize(b)
  if (b >= 240) then return 4, 2; end
  if (b >= 224) then return 3, 1; end
  if (b >= 192) then return 2, 1; end
  return 1, 1;
end

-- Bytes in text before caret position `units`.
function M.TextBytes(text, units)
  local pos, n, len = 1, 0, string.len(text);
  while (pos <= len and n < units) do
    local size, u = charSize(string.byte(text, pos));
    pos = pos + size;
    n = n + u;
  end
  return math.min(pos - 1, len);
end

-- Caret position (UTF-16 units) after the first `bytes` bytes of text.
function M.TextUnits(text, bytes)
  local pos, n, stop = 1, 0, math.min(bytes, string.len(text));
  while (pos <= stop) do
    local size, u = charSize(string.byte(text, pos));
    pos = pos + size;
    n = n + u;
  end
  return n;
end

-- What Ctrl+Backspace leaves of text with the caret after `caret` bytes: "name" empties the box,
-- "gold" takes the digits back to the comma before them (the comma too), "text" a line break
-- alone or the word before the caret and the spaces after it. Returns the text and the caret.
function M.CtrlBack(kind, text, caret)
  text = text or "";
  local len = string.len(text);
  if (not caret or caret > len) then caret = len; end
  if (kind == "name") then return "", 0; end
  if (caret <= 0) then return text, 0; end
  local head, tail = string.sub(text, 1, caret), string.sub(text, caret + 1);
  if (kind == "gold") then
    head = string.gsub(head, "%D+$", "");
    head = string.gsub(head, "%d+$", "");
    local digits = string.gsub(head, "%D", "");
    local keep = string.len(digits);
    digits = digits..(string.gsub(tail, "%D", ""));
    local _, zeros = string.find(digits, "^0*");
    digits = string.sub(digits, zeros + 1);
    keep = math.max(keep - zeros, 0);
    local grouped, at = UMMGroupDigits(digits), 0;
    while (keep > 0 and at < string.len(grouped)) do
      at = at + 1;
      if (string.sub(grouped, at, at) ~= ",") then keep = keep - 1; end
    end
    return grouped, at;
  end
  if (string.sub(head, -1) == "\n") then
    head = string.sub(head, 1, -2);
  else
    head = string.gsub(head, "[ \t]+$", "");
    head = string.gsub(head, "[^%s]+$", "");
  end
  return head..tail, string.len(head);
end

local function setBack(e, text, caret)
  e.ummQuiet = true;
  e:SetText(text);
  e.ummQuiet = false;
  if (e.ummGold) then e.ummShown = text; end
  local units = M.TextUnits(text, caret);
  e:HighlightText(units, units);
  e.ummCaret, e.ummAll = units, nil;
  M.Hint(e);
  if (e.ummGold) then
    if (e.ummAfter) then e.ummAfter(e); end
  elseif (e.ummText) then
    e.ummText(e);
  end
end

local function backLater()
  for e in pairs(pendingBack) do
    local state = e.ummBack;
    local text = e:GetText() or "";
    local at = string.find(text, DEL, 1, true);
    if (at) then
      pendingBack[e], e.ummBack = nil, nil;
      local clean, n = string.gsub(text, DEL, "");
      local caret = at - 1;
      if (state == "selection") then n = n - 1; end   -- that press took the selection out
      for i = 1, n do clean, caret = M.CtrlBack(e.ummKind, clean, caret); end
      setBack(e, clean, caret);
    elseif (state == "key" and e.ummWait > 1) then
      -- a text box's DEL may come a frame late: wait for it rather than take the word twice
      e.ummWait = e.ummWait - 1;
      M.Later(backLater);
    else
      pendingBack[e], e.ummBack = nil, nil;
      if (state == "key" and not e.ummMulti) then
        -- nothing typed: a number box, or a full one
        if (e.ummAll) then
          setBack(e, "", 0);
        else
          local caret = e.ummCaret and M.TextBytes(text, e.ummCaret) or string.len(text);
          setBack(e, M.CtrlBack(e.ummKind, text, caret));
        end
      end
    end
  end
end

-- Selects the whole text; Ctrl+Backspace then empties the box, even a number box.
function M.SelectAll(e)
  e:HighlightText();
  e.ummAll = true;
end

-- ### Ctrl+A and Ctrl+V ###
-- The client's own text box does Ctrl+C, Ctrl+X, Ctrl+V and Shift+Insert (uieditbox.cpp: the keys
-- arrive as characters 3, 24 and 22), so those are left alone. It has no Ctrl+A: that one selects the
-- whole text here, which Ctrl+C and Ctrl+X then take. A one-line box pastes up to the first line
-- break or tab of the clipboard text, so a clipboard that starts with one pastes nothing, and a
-- locked or empty clipboard pastes nothing in any box. The paste is checked a few frames after the
-- key and says so in the status line when the box did not change.

M.Default("UMM_M_PASTE_NONE", "Ctrl+V pasted nothing: the clipboard holds no text, or its text starts with a line break.");

local PASTE_FRAMES = 3;
local pendingPaste = {};

local function pasteLater()
  local waiting = false;
  for e, left in pairs(pendingPaste) do
    local seen = e.ummPasted;
    if ((e:GetText() or "") ~= seen) then
      pendingPaste[e], e.ummPasted = nil, nil;
    elseif (left > 1) then
      pendingPaste[e] = left - 1;
      waiting = true;
    else
      pendingPaste[e], e.ummPasted = nil, nil;
      if (M.focus == e) then M.Status(UMM_M_PASTE_NONE, C.warn); end
    end
  end
  if (waiting) then M.Later(pasteLater); end
end

local function watchPaste(e)
  e.ummPasted = e:GetText() or "";
  pendingPaste[e] = PASTE_FRAMES;
  M.Later(pasteLater);
end

M.EDIT = {
  text = function(e)
    if (e.ummQuiet) then return; end
    if (string.find(e:GetText() or "", DEL, 1, true)) then
      if (not e.ummBack) then e.ummBack, e.ummWait = "key", 1; end
      pendingBack[e] = true;
      M.Later(backLater);
      return;
    end
    -- Ctrl+Backspace over a selection: the client takes the selection out, then types the DEL
    if (e.ummBack == "key") then e.ummBack = "selection"; end
    M.Hint(e);
    if (e.ummGold) then
      -- the client moves the caret after this handler: the commas go back in next frame
      pendingGold[e] = true;
      M.Later(regroupGold);
      return;
    end
    if (e.ummText) then e.ummText(e); end
  end,
  enterkey = function(e)
    if (e.ummEnterKey) then e.ummEnterKey(e); else e:ClearFocus(); end
  end,
  esc = function(e)
    if (e.ummEsc) then e.ummEsc(e); end
    e:ClearFocus();
  end,
  tab = function(e)
    local nextBox = e.ummNext;
    if (type(nextBox) == "function") then nextBox = nextBox(e); end
    e:ClearFocus();
    if (nextBox) then nextBox:SetFocus(); end
  end,
  down = function(e, key)
    anyDown(e);
    if (e.ummDown) then e.ummDown(e, key); end
  end,
  focus = function(e)
    local before = M.focus;
    M.focus = e;
    if (before) then M.PaintEdit(before); end
    M.PaintEdit(e);
    if (M.OnFocus) then M.OnFocus(e); end
    if (e.ummFocus) then e.ummFocus(e); end
  end,
  unfocus = function(e)
    if (M.focus == e) then M.focus = nil; end
    M.PaintEdit(e);
    if (e.ummUnfocus) then e.ummUnfocus(e); end
  end,
  enter = function(e)
    if (e.ummSkin) then e.ummSkin.hover = true; M.PaintEdit(e); end
    if (e.ummTip) then tooltip(e); end
  end,
  leave = function(e)
    if (e.ummSkin) then e.ummSkin.hover = false; M.PaintEdit(e); end
    M.HideTip(e);
  end,
  keydown = function(e, key)
    if ((key ~= "BACKSPACE" and key ~= "A" and key ~= "V") or not M.Held(IsCtrlKeyDown)) then return; end
    if (key == "A") then M.SelectAll(e); return; end
    if (key == "V") then watchPaste(e); return; end
    e.ummBack = "key";
    e.ummWait = e.ummGold and 1 or 3;
    pendingBack[e] = true;
    M.Later(backLater);
  end,
  cursor = function(e, caret)
    -- one-line boxes only (Modern.xml): the caret, in UTF-16 units
    e.ummCaret = tonumber(caret);
    e.ummAll = nil;
  end,
};

-- Moves a box with its skin.
function M.PlaceEdit(e, parent, x, y, w, h)
  M.Place(e, parent, x, y, w, h);
  M.Place(e.ummSkin.edge, e, 0, 0, w, h);
  M.Place(e.ummSkin.fill, e, 1, 1, w - 2, h - 2);
end

-- Places an edit box from Modern.xml. opts: text (runs when it changes), hint (grey while it is empty),
-- tip, nextBox (Tab), name (a player's name), gold (an amount with commas, at most `max`), panel (a
-- multi-line box to type in), multi (one that only shows text: no box around it).
function M.Edit(e, parent, x, y, w, h, opts)
  opts = opts or {};
  M.Place(e, parent, x, y, w, h);
  e.ummOn = M.EDIT;
  e.ummText = opts.text;
  e.ummTip = opts.tip;
  e.ummNext = opts.nextBox;
  -- what Ctrl+Backspace takes (M.CtrlBack); a multi-line box gives no caret to go by (Modern.xml)
  e.ummKind = opts.gold and "gold" or opts.name and "name" or "text";
  e.ummMulti = (opts.panel or opts.multi) and true or nil;
  if (opts.gold) then
    e.ummGold = true;
    e.ummMax = opts.max or M.CAP;
    e.ummShown = "";
    e.ummAfter = opts.text;
    e.ummText = nil;
    if (e.SetTextColor) then e:SetTextColor(C.gold[1], C.gold[2], C.gold[3]); end
  end
  if (not opts.multi) then
    e.ummSkin = e.ummSkin or { edge = M.Texture(e, "BACKGROUND", mask(w, h)), fill = M.Texture(e, "BORDER", mask(w, h), EDIT_FILL) };
    M.PlaceEdit(e, parent, x, y, w, h);
    M.PaintEdit(e);
  end
  if (opts.hint) then
    -- on the box itself: the box's own background would cover a label of the page
    e.ummHint = e.ummHint or M.Label(e, 12, C.dim, "LEFT", "OVERLAY");
    if (opts.panel) then
      M.Place(e.ummHint, e, 8, 7, w - 16, 14);
    else
      M.Place(e.ummHint, e, EDIT_LEFT, 0, w - EDIT_LEFT - 5, h);
    end
    e.ummHintText = opts.hint;
    e.ummHint:SetText(opts.hint);
  end
  e:Show();
  return e;
end

-- What stands in a box, without the spaces around it.
function M.TextOf(e)
  return string.match(e:GetText() or "", "^%s*(.-)%s*$") or "";
end

-- Hides the hint while the box has text (call from the box's text handler).
function M.Hint(e, text)
  if (not e.ummHint) then return; end
  if (text) then e.ummHintText = text; end
  local empty = (e:GetText() or "") == "";
  e.ummHint:SetText(empty and (e.ummHintText or "") or "");
end

function M.SetEditText(e, text)
  text = text or "";
  e.ummQuiet = true;
  e:SetText(text);
  e.ummQuiet = false;
  if (e.ummGold) then e.ummShown = text; end
  -- SetText puts the caret at the start; while typing there, it goes to the end
  e.ummCaret, e.ummAll = 0, nil;
  if (M.focus == e and text ~= "") then
    local units = M.TextUnits(text, string.len(text));
    e:HighlightText(units, units);
    e.ummCaret = units;
  end
  M.Hint(e);
end

-- A gold box's amount, or nil when it is empty or not a whole amount from 1 to the most it takes.
function M.GoldOf(e)
  return UMMGoldAmount(e:GetText() or "", e.ummMax);
end

function M.SetGold(e, amount)
  M.SetEditText(e, amount and amount > 0 and M.Gold(amount) or "");
end

-- ### Next frame and dragging ###

-- The mail window and the settings window each have a frame that ticks once (M.AddLater); a frame of a
-- closed window does not tick, so all of them are asked and the first to tick does the work.
local later, laterSpare = {}, {};
local laterFrames = {};

function M.Later(fn)
  for i = 1, table.getn(later) do
    if (later[i] == fn) then return; end
  end
  table.insert(later, fn);
  for i = 1, table.getn(laterFrames) do laterFrames[i]:Show(); end
end

local function runLater(f)
  f:Hide();
  local run = later;
  later, laterSpare = laterSpare, run;
  local wrong = nil;
  for i = 1, table.getn(run) do
    local fn = run[i];
    run[i] = nil;
    local ok, err = pcall(fn);   -- one that fails must not keep the others waiting
    if (not ok) then wrong = wrong or err; end
  end
  if (wrong) then error(wrong, 0); end   -- Modern/Loader.lua says it once
end

function M.AddLater(f)
  f.ummOn = { update = runLater };
  table.insert(laterFrames, f);
end

-- A box of a window that is not open yet can say something before the window's status line exists.
function M.Status() end

local drag = nil;

-- update(elapsed) runs every frame until M.StopDrag; finish(cancelled) once at the end. mover: the frame
-- of the window that ticks meanwhile (the mail window's unless given).
function M.StartDrag(update, finish, mover)
  if (drag) then M.StopDrag(true); end
  drag = { update = update, finish = finish, mover = mover or UMMModernMover };
  drag.mover:Show();
end

function M.UpdateDrag(mover, elapsed)
  if (drag) then drag.update(elapsed); else mover:Hide(); end
end

function M.StopDrag(cancelled)
  local d = drag;
  drag = nil;
  if (not d) then return; end
  d.mover:Hide();
  if (d.finish) then d.finish(cancelled and true or false); end
end

function M.Dragging()
  return drag ~= nil;
end

-- Cursor in UI units (the game gives screen pixels).
function M.Cursor()
  if (not GetCursorPos) then return nil; end
  local x, y = GetCursorPos();
  local scale = (GetUIScale and GetUIScale()) or 1;
  if (not scale or scale <= 0) then scale = 1; end
  return x / scale, y / scale;
end

-- The cursor inside frame in the frame's own units (x from its left edge, y from its top), and the
-- frame's width and height. The game gives the cursor and frame positions in screen pixels; the
-- frame's real size against its width covers every UI scale on the way (like Mass Send's boxes).
function M.LocalCursor(frame)
  if (not GetCursorPos or not frame.GetPos or not frame.GetRealSize) then return nil; end
  local cx, cy = GetCursorPos();
  local fx, fy = frame:GetPos();
  local rw, rh = frame:GetRealSize();
  local w, h = frame:GetWidth(), frame:GetHeight();
  if (not cx or not cy or not fx or not fy or not rw or not rh or rw <= 0 or rh <= 0 or not w or not h or w <= 0 or h <= 0) then
    return nil;
  end
  return (cx - fx) * w / rw, (cy - fy) * h / rh, w, h;
end

-- ### Windows ###

-- Puts a window of w x h at scale with its top left corner at x, y of the screen (UI units), so that its
-- title bar stays on the screen. Returns where it went. The client multiplies a frame's anchor offset by
-- the frame's own scale, so the offset is x / scale.
function M.PutWindow(frame, x, y, w, h, scale)
  local uiW, uiH = UIParent:GetWidth() or 1024, UIParent:GetHeight() or 768;
  x = math.max(0, math.min(x or math.floor((uiW - w * scale) / 2), uiW - w * scale));
  y = math.max(0, math.min(y or math.floor((uiH - h * scale) / 2), uiH - 40 * scale));
  if (frame:GetScale() ~= scale) then frame:SetScale(scale); end
  frame:ClearAllAnchors();
  frame:SetAnchor("TOPLEFT", "TOPLEFT", "UIParent", x / scale, y / scale);
  return x, y;
end

-- A title bar that moves its window while it is held: at() says where the window is, place(x, y) puts it
-- there, dropped(cancelled) comes at the end.
function M.DragBar(bar, at, place, dropped, mover)
  bar.ummDown = function(_, key)
    if (key and key ~= "LBUTTON" and key ~= "LeftButton") then return; end
    local startX, startY = M.Cursor();
    if (not startX) then return; end
    local wx, wy = at();
    M.StartDrag(function()
      local x, y = M.Cursor();
      if (x) then place(wx + x - startX, wy + y - startY); end
    end, dropped, mover);
  end;
  bar.ummUp = function()
    if (M.Dragging()) then M.StopDrag(); end
  end;
end

-- A key or modifier held now (IsCtrlKeyDown and friends may be missing or return 1/nil).
function M.Held(fn)
  if (type(fn) ~= "function") then return false; end
  local value = fn();
  return value ~= nil and value ~= false and value ~= 0;
end

