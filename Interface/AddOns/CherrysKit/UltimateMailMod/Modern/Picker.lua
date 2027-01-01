-- Cherry's Kit: boxes for a player's name in the modern window, and the name list they open. The list
-- opens when you click into the box or type in it (not when the page puts the cursor there) and
-- narrows down while you type: recently mailed names first, then your characters, friends and guild.
-- Click a name to use it; Enter takes the marked one. A click anywhere else closes the list.
-- It opens outside the window, on its left beside the box, so it covers none of the page; only when
-- the window stands too close to the screen's left edge does it open under (or over) the box.

local M = UMMModern;
local C = M.C;
local K = {};
M.Picker = K;

M.Default("UMM_M_PICK_ALL", "All");
M.Default("UMM_M_PICK_RECENT", "Recent");
M.Default("UMM_M_PICK_MINE", "Mine");
M.Default("UMM_M_PICK_FRIENDS", "Friends");
M.Default("UMM_M_PICK_GUILD", "Guild");
M.Default("UMM_M_PICK_NONE", "No name matches. Type the whole name.");
M.Default("UMM_M_CO_TO", "To");
M.Default("UMM_M_CO_TO_HINT", "Name");
M.Default("UMM_M_CO_PICK_TIP", "Names: recently mailed, your characters, friends, guild.");
M.Default("UMM_M_CO_LAST", "Use last");
M.Default("UMM_M_CO_LAST_TIP", "Puts the last name you mailed on this server in To. Shared by your characters there.");
M.Default("UMM_M_CO_YOU", "that is you");
M.Default("UMM_M_CO_WHO_OWN", "your character");
M.Default("UMM_M_CO_WHO_FRIEND", "friend");
M.Default("UMM_M_CO_WHO_GUILD", "guild");

local ROWS, ROW_H, WIDTH = 10, 20, 236;
local SIDE_GAP = 4;   -- between the list and the window's left edge
local CHIPS = {
  { key = "all", text = "UMM_M_PICK_ALL" },
  { key = "recent", text = "UMM_M_PICK_RECENT" },
  { key = "own", text = "UMM_M_PICK_MINE" },
  { key = "friend", text = "UMM_M_PICK_FRIENDS" },
  { key = "guild", text = "UMM_M_PICK_GUILD" },
};
local KIND_TEXT = { recent = "UMM_M_PICK_RECENT", own = "UMM_M_PICK_MINE", friend = "UMM_M_PICK_FRIENDS", guild = "UMM_M_PICK_GUILD" };

local entries = {};   -- { name, kind } in the order shown under "All"
local shown = {};     -- entries matching the filter
local source = "all";
local offset = 0;
local target = nil;   -- the box the list is open for
local frame, empty, mark;

local function kindColor(kind)
  if (kind == "own") then return C.own; end
  if (kind == "friend") then return C.friend; end
  if (kind == "guild") then return C.guild; end
  return C.other;
end

-- Everyone you could mail, once per name: recent, own, friends, guild.
function K.Collect()
  entries = {};
  local seen = {};
  local function add(name, kind)
    if (type(name) ~= "string" or name == "") then return; end
    local key = string.lower(name);
    if (seen[key]) then return; end
    seen[key] = true;
    table.insert(entries, { name = name, kind = kind, lower = key });
  end
  for _, name in ipairs(UMMSettings:History()) do add(name, "recent"); end
  local own, friends, guild = {}, {}, {};
  for name, info in pairs(UMMFriends.List or {}) do
    if (info.Own) then table.insert(own, name);
    elseif (info.Friend) then table.insert(friends, name);
    elseif (info.Guild) then table.insert(guild, name); end
  end
  -- your characters in the order of UMM_OwnCharacters (Recipient/Characters.lua), then by name
  local order = {};
  for i, name in ipairs(UMM_OwnCharacters or {}) do order[name] = i; end
  table.sort(own, function(a, b)
    local oa, ob = order[a] or 1000, order[b] or 1000;
    if (oa ~= ob) then return oa < ob; end
    return a < b;
  end);
  table.sort(friends);
  table.sort(guild);
  for _, name in ipairs(own) do add(name, "own"); end
  for _, name in ipairs(friends) do add(name, "friend"); end
  for _, name in ipairs(guild) do add(name, "guild"); end
end

local function kindOf(entry)
  -- a recent name keeps the colour of who it is
  if (entry.kind ~= "recent") then return entry.kind; end
  local info = UMMFriends.List and UMMFriends.List[entry.name];
  if (info and info.Own) then return "own"; end
  if (info and info.Friend) then return "friend"; end
  if (info and info.Guild) then return "guild"; end
  return "recent";
end

local function matches(entry, text)
  if (source ~= "all") then
    if (source == "recent" and entry.kind ~= "recent") then return false; end
    if (source ~= "recent" and kindOf(entry) ~= source) then return false; end
  end
  return text == "" or string.find(entry.lower, text, 1, true) ~= nil;
end

function K.Filter()
  local text = target and string.lower(target:GetText() or "") or "";
  -- names starting with what was typed first, then names containing it
  local n = 0;
  for i = table.getn(shown), 1, -1 do shown[i] = nil; end
  for _, entry in ipairs(entries) do
    if (matches(entry, text) and (text == "" or string.sub(entry.lower, 1, string.len(text)) == text)) then
      n = n + 1; shown[n] = entry;
    end
  end
  if (text ~= "") then
    for _, entry in ipairs(entries) do
      if (matches(entry, text) and string.sub(entry.lower, 1, string.len(text)) ~= text) then
        n = n + 1; shown[n] = entry;
      end
    end
  end
  offset = 0;
  K.Draw();
end

function K.Draw()
  local total = table.getn(shown);
  offset = math.max(0, math.min(offset, total - ROWS));
  mark:Set(offset, ROWS, total);
  local first = K.First();
  for i = 1, ROWS do
    local row = getglobal("UMMModernPickerRow"..i);
    local entry = shown[offset + i];
    if (entry) then
      row.ummEntry = entry;
      M.SetText(row.ummName, entry.name, kindColor(kindOf(entry)));
      row.ummKind:SetText(getglobal(KIND_TEXT[entry.kind] or "UMM_M_PICK_RECENT"));
      M.Select(row, entry.name == first);
      row:Show();
    else
      row.ummEntry = nil;
      row:Hide();
    end
  end
  empty:SetText(total == 0 and UMM_M_PICK_NONE or "");
  for i, chip in ipairs(CHIPS) do
    M.Select(getglobal("UMMModernPickerChip"..i), chip.key == source);
  end
end

-- The name Enter takes: the one typed in full if the list has it, else the first one the list offers,
-- or nil.
function K.First()
  if (not frame:IsVisible()) then return nil; end
  local text = target and string.lower(target:GetText() or "") or "";
  for i = 1, table.getn(shown) do
    if (shown[i].lower == text) then return shown[i].name; end
  end
  local entry = shown[1];
  return entry and entry.name;
end

function K.IsOpenFor(box)
  return frame:IsVisible() and target == box;
end

function K.Open(box)
  target = box;
  K.Collect();
  frame:ClearAllAnchors();
  -- the window's left edge in UI units (M.x) against the list's width at the window's scale
  local room = (M.x or 0) >= (WIDTH + SIDE_GAP) * (UMMModernFrame:GetScale() or 1);
  local x = -(box.ummNameX or 0) - SIDE_GAP;
  if (room and box.ummName.up) then
    frame:SetAnchor("BOTTOMRIGHT", "BOTTOMLEFT", box:GetName(), x, 4);
  elseif (room) then
    frame:SetAnchor("TOPRIGHT", "TOPLEFT", box:GetName(), x, -4);
  elseif (box.ummName.up) then
    frame:SetAnchor("BOTTOMLEFT", "TOPLEFT", box:GetName(), -4, -2);
  else
    frame:SetAnchor("TOPLEFT", "BOTTOMLEFT", box:GetName(), -4, 2);
  end
  frame:Show();
  K.Filter();
end

function K.Close()
  if (frame and frame:IsVisible()) then frame:Hide(); end
  target = nil;
end

function K.Toggle(box)
  if (K.IsOpenFor(box)) then K.Close(); else K.Open(box); box:SetFocus(); end
end

-- Puts a name in a name box. The list opens for names that are typed, not for this.
function K.Put(box, name)
  M.SetEditText(box, name);
  box.ummName.changed(box);
end

function K.Use(name)
  local box = target;
  K.Close();
  if (not box or not name) then return; end
  K.Put(box, name);
  box.ummName.chosen(box);
end

-- ### Name boxes ###

-- Who a name is, for the label beside its box: you, one of your characters, a friend, in the guild.
function K.Who(name)
  if (name == "") then return "", C.dim; end
  local player = UnitName("player");
  if (player and string.lower(name) == string.lower(player)) then return UMM_M_CO_YOU, C.bad; end
  local rgb, kind = M.WhoColor(name);
  return (kind == "Character" and UMM_M_CO_WHO_OWN) or (kind == "Friend" and UMM_M_CO_WHO_FRIEND)
    or (kind == "Guildie" and UMM_M_CO_WHO_GUILD) or "", rgb;
end

-- The box lost the cursor: to a click in the game world (then the list goes) or to the list itself.
local function checkTarget()
  if (not frame:IsVisible() or M.focus == target) then return; end
  local x, y, w, h = M.LocalCursor(frame);
  if (not x or x < 0 or y < 0 or x > w or y > h) then K.Close(); end
end

local function typed(box)
  if (K.IsOpenFor(box)) then
    K.Filter();
  elseif (M.focus == box and UMMAutoNameList() and (box:GetText() or "") ~= "") then
    K.Open(box);
  end
  box.ummName.changed(box);
end

local function clicked(box, key)
  if (key and key ~= "LBUTTON" and key ~= "LeftButton") then return; end
  if (UMMAutoNameList() and not K.IsOpenFor(box)) then K.Open(box); end
end

-- a name already in the box is selected on the way in: typing replaces it, Ctrl+C takes it
local function entered(box)
  if ((box:GetText() or "") ~= "") then M.SelectAll(box); end
end

local function left()
  if (frame:IsVisible()) then M.Later(checkTarget); end
end

local function enterKey(box)
  local first = K.IsOpenFor(box) and K.First();
  if (first) then
    K.Use(first);
  else
    K.Close();
    box.ummName.chosen(box);
  end
end

-- A box for a player's name. opts: hint (false: none), nextBox (Tab), changed(box) when its text
-- changes, chosen(box) when a name was taken from the list or confirmed with Enter, up (the list ends
-- at the box's lower edge instead of starting at its top; above the box when it cannot go left).
-- parent is a page, which starts at the window's left edge, so x is the box's place in the window.
function K.NameBox(e, parent, x, y, w, h, opts)
  local hint = nil;
  if (opts.hint ~= false) then hint = opts.hint or UMM_M_CO_TO_HINT; end
  M.Edit(e, parent, x, y, w, h, { hint = hint, name = true, text = typed, nextBox = opts.nextBox });
  e.ummName = opts;
  e.ummNameX = x;
  e.ummDown, e.ummFocus, e.ummUnfocus, e.ummEnterKey, e.ummEsc = clicked, entered, left, enterKey, K.Close;
  return e;
end

-- The button beside a name box that opens and closes its list.
function K.ListButton(b, parent, x, y, w, h, box)
  b.ummListOf = box;
  return M.Button(b, parent, x, y, w, h, { icon = "Characters", iconSize = 16, style = "quiet",
    tip = { UMM_M_CO_PICK_TIP }, click = function() K.Toggle(box); end });
end

-- "Use last": the last name mailed on this server into box.
function K.LastButton(b, parent, x, y, w, h, box)
  return M.Button(b, parent, x, y, w, h, { text = UMM_M_CO_LAST, size = 12, style = "quiet",
    tip = { UMM_M_CO_LAST, UMM_M_CO_LAST_TIP }, click = function()
      local last = UMMSettings:LastRecipient();
      if (not last) then return; end
      K.Close();
      K.Put(box, last);
      box.ummName.chosen(box);
    end });
end

function K.Build()
  frame = UMMModernPicker;
  local h = 34 + ROWS * ROW_H + 8;
  M.Size(frame, WIDTH, h);
  frame.ummOn = M.BUTTON;
  frame.ummList = true;
  frame.ummWheel = function(_, delta)
    offset = offset - (delta > 0 and 3 or -3);
    K.Draw();
  end;
  M.Panel(frame, 0, 0, WIDTH, h, C.bar, M.STYLES.choice.edge, 1);
  -- the five chips share the row: each its text, and an equal part of what is left
  local texts, gap = {}, 3;
  for i, chip in ipairs(CHIPS) do texts[i] = getglobal(chip.text); end
  local widths = M.ShareWidths(texts, WIDTH - 12 - gap * (table.getn(CHIPS) - 1), 11);
  local x = 6;
  for i, chip in ipairs(CHIPS) do
    local b = getglobal("UMMModernPickerChip"..i);
    M.Button(b, frame, x, 6, widths[i], 20, { text = texts[i], size = 11, style = "quiet",
      click = function() source = chip.key; K.Filter(); if (target) then target:SetFocus(); end end });
    b.ummWheel, b.ummList = frame.ummWheel, true;
    x = x + widths[i] + gap;
  end
  local rowW = WIDTH - 14;
  for i = 1, ROWS do
    local row = getglobal("UMMModernPickerRow"..i);
    M.Button(row, frame, 4, 32 + (i - 1) * ROW_H, rowW, ROW_H - 1, { style = "row",
      click = function(b) if (b.ummEntry) then K.Use(b.ummEntry.name); end end });
    row.ummName = M.Label(row, 12, C.text, "LEFT");
    M.Place(row.ummName, row, 6, 0, 146, ROW_H - 1);
    row.ummKind = M.Label(row, 10, C.dim, "RIGHT");
    M.Place(row.ummKind, row, 152, 0, rowW - 158, ROW_H - 1);
    row.ummWheel, row.ummList = frame.ummWheel, true;
  end
  mark = M.ScrollMark(frame, WIDTH - 8, 32, ROWS * ROW_H - 1);
  empty = M.Label(frame, 11, C.dim, "LEFT");
  M.Place(empty, frame, 10, 34, WIDTH - 20, 20);
  frame:Hide();
end

-- Another box got the cursor: the list belongs to its own box only.
function M.OnFocus(box)
  if (frame and frame:IsVisible() and box ~= target) then K.Close(); end
end

-- A mouse button went down on a part of the window: outside the list, its box and its button, that
-- closes it.
function M.OnDown(part)
  if (frame and frame:IsVisible() and part ~= target and not part.ummList and part.ummListOf ~= target) then K.Close(); end
end
