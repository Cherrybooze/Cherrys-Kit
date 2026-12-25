-- Cherry's Kit: Ultimate Mail Mod settings window. /umm opens it, and so do the hub's Settings button
-- and the gear of the mail window. Every option here is also a /umm command; both write
-- UMMConfig.Settings. The window has the modern mail window's look (Modern/Skin.lua) and is built the
-- first time it opens; its frames come from Menu/Settings.xml (tools/gen_umm_modern_xml.py).

local function default(name, text)
  if (_G[name] == nil) then _G[name] = text; end
end

default("UMM_SET_TITLE", "Ultimate Mail Mod  ·  Settings");
default("UMM_SET_HEAD_SPEED", "Sending speed");
default("UMM_SET_HEAD_GOLD", "Gold presets");
default("UMM_SET_HEAD_WINDOW", "Mail window");
default("UMM_SET_HEAD_OPTIONS", "Options");
default("UMM_SET_HEAD_TOOLS", "Tools");
default("UMM_SET_FAST", "Send fast: wait between mails");
default("UMM_SET_SAFE", "Send safely: wait between mails");
default("UMM_SET_BATCH", "Send safely: pause after");
default("UMM_SET_PAUSE", "Send safely: pause for");
default("UMM_SET_RETRIES", "Send safely: tries again");
default("UMM_SET_SECONDS", "%s s");
default("UMM_SET_MAILS", "%s mails");
default("UMM_SET_NEVER", "never");
default("UMM_SET_TIMES", "%sx");
default("UMM_SET_DEFAULT_WAS", "Default: %s. Now: %s.");
default("UMM_SET_TIP_FAST", "Seconds between two mails when you click Send fast. Lower is quicker, but past about 60 quick mails the server may drop the connection. Also /umm fastdelay.");
default("UMM_SET_TIP_SAFE", "Seconds between two mails when you click Send safely. Higher is gentler on the connection. Also /umm delay.");
default("UMM_SET_TIP_BATCH", "Send safely takes a break after this many mails. 0 = no breaks. Also /umm batch.");
default("UMM_SET_TIP_PAUSE", "How long Send safely's break lasts, in seconds. Also /umm batch.");
default("UMM_SET_TIP_RETRIES", "How often Send safely tries a mail again when the game refuses it, before it gives up on that mail and stops. Also /umm retries.");
default("UMM_SET_SPEEDDEFAULTS", "Default speeds");
default("UMM_SET_TIP_SPEEDDEFAULTS", "Puts the five sending speed values back to their defaults. Nothing else changes.");
default("UMM_SET_SPEEDS_RESET", "sending speeds back to defaults");
default("UMM_SET_SLOTCHECK", "Wait for item in send slot");
default("UMM_SET_TIP_SLOTCHECK", "On (the default): a mail goes out only once the game shows its item in the send slot, so no mail leaves empty or with the wrong item. Also /umm slotcheck on|off.");
default("UMM_SET_SOUND", "Sound on new mail");
default("UMM_SET_TIP_SOUND", "Plays a sound when new mail arrives. On by default. Also /umm sound.");
default("UMM_SET_EVENTS", "Mail events in chat");
default("UMM_SET_TIP_EVENTS", "Writes every step of sending into chat as it happens (for finding problems). Off after a Reload UI. Also /umm trace on|off.");
default("UMM_SET_PRESET_HINT", "no button");
default("UMM_SET_TIP_PRESET", "A gold button of the Compose page: a click there adds this amount, a right click takes it off again. With an empty box it has no button.");
default("UMM_SET_PRESETS_DIRTY", "Not saved yet: press Enter or click Save presets.");
default("UMM_SET_TIP_SAVEPRESETS", "Saves all ten gold presets. Enter in a box saves too.");
default("UMM_SET_CHECK", "Run check");
default("UMM_SET_TIP_CHECK", "Prints what UMM sees right now (mailbox, send slot, cursor, pacing) into chat. Also /umm x.");
default("UMM_SET_TRACE", "Show trace");
default("UMM_SET_TIP_TRACE", "Prints the last 30 mail events into chat, to share when something went wrong. Also /umm trace.");
default("UMM_SET_DEFAULTS", "All defaults");
default("UMM_SET_TIP_DEFAULTS", "Puts every setting in this window back to its default (asks first): speeds, window size, tick boxes and gold presets.");
default("UMM_SET_ASK_DEFAULTS", "Put every setting in this window back to its default?");
default("UMM_SET_DEFAULTS_DONE", "every setting is back to its default");
default("UMM_SET_RESET", "Forget own chars");
default("UMM_SET_TIP_RESET", "Forgets the list of your characters on this server (asks first). It fills again as you log in, and from the login screen's list.");
default("UMM_SET_ASK_RESET", "Forget the list of your characters on this server?");
default("UMM_SET_YES", "Yes");
default("UMM_SET_NO", "No");
default("UMM_SET_FAILED", "the settings window could not load (%s). /umm help lists every setting as a command.");

-- number rows: setting, label, step, low, high, format, tooltip, unit
local ROWS = {
  { "FastDelay",  UMM_SET_FAST,    0.1, 0.1, 10,  "%.1f", UMM_SET_TIP_FAST,    UMM_SET_SECONDS },
  { "SendDelay",  UMM_SET_SAFE,    0.1, 0.2, 10,  "%.1f", UMM_SET_TIP_SAFE,    UMM_SET_SECONDS },
  { "BatchSize",  UMM_SET_BATCH,   5,   0,   200, "%d",   UMM_SET_TIP_BATCH,   UMM_SET_MAILS },
  { "BatchPause", UMM_SET_PAUSE,   1,   0,   120, "%d",   UMM_SET_TIP_PAUSE,   UMM_SET_SECONDS },
  { "MaxRetries", UMM_SET_RETRIES, 1,   0,   10,  "%d",   UMM_SET_TIP_RETRIES, UMM_SET_TIMES },
  { "WindowScale", UMM_SETTINGS_SCALE, 0.05, UMM_WINDOW_SCALE_LOW, UMM_WINDOW_SCALE_HIGH, "%.2f", UMM_SETTINGS_TIP_SCALE },
};
local SCALE_ROW = 6;
local SPEED_ROWS = 5;   -- rows 1-5: the "Default speeds" button

-- A yes/no setting that is on unless it was switched off.
local function onUnlessOff(setting)
  return function() return UMMSettings:Get(setting) ~= false; end,
    function(on) UMMSettings:Set(setting, on); end;
end

local shortcutsOn, setShortcuts = onUnlessOff("MailShortcuts");
local listOn, setList = onUnlessOff("AutoNameList");
local inboxOn, setInbox = onUnlessOff("UseInboxGold");
local askOn, setAsk = onUnlessOff("ConfirmReturn");

-- tick boxes: label, read, write, tooltip, default
local CHECKS = {
  { UMM_SET_SLOTCHECK,
    function() return UMMSettings:Get("NoSlotCheck") ~= true end,
    function(on) UMMSettings:Set("NoSlotCheck", not on) end, UMM_SET_TIP_SLOTCHECK, true },
  { UMM_SET_SOUND,
    function() return UMMSettings:Get("AudioWarning") == true end,
    function(on)
      UMMSettings:Set("AudioWarning", on);
      local box = getglobal("UMMFrameSettingAudioAlert");
      if (box) then box:SetChecked(on and 1 or nil); end
    end, UMM_SET_TIP_SOUND, true },
  { UMM_SET_EVENTS,
    function() return UMMTrace.live == true end,
    function(on) UMMTrace.live = on end, UMM_SET_TIP_EVENTS, false },
  { UMM_SETTINGS_MAILSHORTCUTS, shortcutsOn, setShortcuts, UMM_SETTINGS_TIP_MAILSHORTCUTS, true },
  { UMM_SETTINGS_CLASSICUI,
    function() return UMMUIStyle() == "classic" end,
    function(on)
      if (on == (UMMUIStyle() == "classic")) then return; end
      UMMSetUIStyle(on and "classic" or "modern");
      UMMPrompt(string.format(UMM_UI_NOW, on and UMM_UI_CLASSIC or UMM_UI_MODERN));
    end, UMM_SETTINGS_TIP_CLASSICUI, false },
  { UMM_SETTINGS_AUTOLIST, listOn, setList, UMM_SETTINGS_TIP_AUTOLIST, true },
  { UMM_SETTINGS_USEINBOX, inboxOn, setInbox, UMM_SETTINGS_TIP_USEINBOX, true },
  { UMM_SETTINGS_ASKRETURN, askOn, setAsk, UMM_SETTINGS_TIP_ASKRETURN, true },
};

local W, H = 620, 432;
local LEFT, RIGHT, COL = 14, 318, 288;   -- two columns

local M, C = nil, nil;                   -- Modern/Skin.lua, once the window is built
local failed = nil;
local x0, y0 = nil, nil;                 -- where the window is
local goldDirty = false;                 -- a preset was edited and not saved
local asking = nil;                      -- what Yes does while the question stands where the tools are
local tools = {};

local function part(name)
  return getglobal("UMMSettingsFrame"..name);
end

local function value(i)
  return UMMSendSetting(ROWS[i][1]);
end

-- A row's value as shown: "0.6 s", "20 mails", "3x"; a pause after 0 mails is "never".
local function shown(i, number)
  local row = ROWS[i];
  if (row[1] == "BatchSize" and number == 0) then return UMM_SET_NEVER; end
  local text = string.format(row[6], number);
  if (row[8]) then text = string.format(row[8], text); end
  return text;
end

local function status(text, rgb)
  M.SetText(part("PresetStatus"), text, rgb or C.dim);
end

-- ### Building ###

local function label(name, x, y, w, h, size, rgb, how, text)
  local fs = M.Label(UMMSettingsFrame, size, rgb, how, nil, "UMMSettingsFrame"..name);
  M.Place(fs, UMMSettingsFrame, x, y, w, h);
  fs:SetText(text or "");
  return fs;
end

local function head(name, x, y, text)
  label("Head"..name, x, y, COL, 20, 13, C.head, "LEFT", text);
  M.Line(UMMSettingsFrame, x, y + 22, COL, 1, C.line, 0.6);
end

-- A button at the right end of a head's line.
local function headButton(name, x, y, text, tip, action)
  local w = M.FitWidth(text, 0, 11);
  M.Button(part(name), UMMSettingsFrame, x + COL - w, y, w, 19, { text = text, size = 11, style = "quiet",
    tip = { text, tip }, click = action });
end

-- What a number row does, its default and its value now.
local function rowTip(row)
  local i = row.ummRowNumber;
  return { ROWS[i][2], ROWS[i][7], string.format(UMM_SET_DEFAULT_WAS, shown(i, UMM_SEND_DEFAULTS[ROWS[i][1]]), shown(i, value(i))) };
end

local function buildRow(i, x, y)
  local name = "Row"..i;
  local row = part(name);
  row.ummRowNumber = i;
  M.Hit(row, UMMSettingsFrame, x, y, COL, 22);
  local back = M.Texture(row, "BACKGROUND", "white", M.STYLES.row.fill, 1);
  M.Place(back, row, 0, 0, COL, 22);
  back:Hide();
  local function enter(b)
    back:Show();
    b.ummTip = rowTip(row);
    M.Tooltip(b);
  end
  local function leave() back:Hide(); end
  row.ummEnter, row.ummLeave = enter, leave;
  local text = M.Label(row, 12, C.text, "LEFT", nil, "UMMSettingsFrame"..name.."Label");
  M.Place(text, row, 4, 0, COL - 122, 22);
  text:SetText(ROWS[i][2]);
  local number = M.Label(row, 12, C.gold, "CENTER", nil, "UMMSettingsFrame"..name.."Value");
  M.Place(number, row, COL - 90, 0, 64, 22);
  for sign, where in pairs({ Minus = COL - 114, Plus = COL - 24 }) do
    local b = part(name..sign);
    M.Button(b, row, where, 1, 22, 20, { text = sign == "Plus" and "+" or "-", size = 13, style = "quiet",
      click = function() UMMSettingsUI_Step(i, sign == "Plus" and 1 or -1); end });
    b.ummEnter, b.ummLeave = enter, leave;
  end
end

local function buildCheck(i, x, y)
  local check = CHECKS[i];
  M.Check(part("Check"..i), UMMSettingsFrame, x, y, COL, 22, { text = check[1], tip = { check[1], check[4] },
    click = function(b) UMMSettingsUI_Check(i, not b.ummChecked); end });
end

local function presetEdited()
  goldDirty = true;
  status(UMM_SET_PRESETS_DIRTY, C.warn);
end

local function buildPresets(y)
  for i = 1, UMM_GOLD_PRESETS do
    local box = part("Preset"..i);
    local col, row = math.floor((i - 1) / 5), (i - 1) % 5;
    local x = RIGHT + col * 148;
    local number = M.Label(UMMSettingsFrame, 11, C.dim, "RIGHT");
    M.Place(number, UMMSettingsFrame, x, y + row * 26, 16, 22);
    number:SetText(tostring(i));
    M.Edit(box, UMMSettingsFrame, x + 21, y + row * 26, 119, 22, { gold = true, max = UMM_GOLD_PRESET_MAX,
      hint = UMM_SET_PRESET_HINT, text = presetEdited, nextBox = part("Preset"..(i % UMM_GOLD_PRESETS + 1)),
      tip = { string.format(UMM_SETTINGS_GOLDPRESET, i), UMM_SET_TIP_PRESET, UMM_SETTINGS_PRESETHELP } });
    box.ummEnterKey = function(e)
      if (UMMSettingsUI_SavePresets()) then e:ClearFocus(); end
    end;
    box.ummEsc = function() UMMSettingsUI_Refresh(true); end;
  end
end

local function buildTools(y)
  local w = math.floor((COL - 6) / 2);
  tools = {
    { "Check", UMM_SET_CHECK, UMM_SET_TIP_CHECK, function() SlashCmdList["UMM"](nil, "x"); end },
    { "Trace", UMM_SET_TRACE, UMM_SET_TIP_TRACE, function() UMMTraceDump(30); end },
    { "Defaults", UMM_SET_DEFAULTS, UMM_SET_TIP_DEFAULTS, function() UMMSettingsUI_Button("defaults"); end },
    { "Reset", UMM_SET_RESET, UMM_SET_TIP_RESET, function() UMMSettingsUI_Button("resetchars"); end },
  };
  for i, tool in ipairs(tools) do
    local col, row = (i - 1) % 2, math.floor((i - 1) / 2);
    tool.x, tool.y, tool.w = LEFT + col * (w + 6), y + row * 28, w;
    M.Button(part(tool[1]), UMMSettingsFrame, tool.x, tool.y, w, 24, { text = tool[2], size = 12, style = "quiet",
      tip = { tool[2], tool[3] }, click = tool[4] });
  end
  -- the question takes their place
  label("ConfirmText", LEFT, y - 2, COL, 28, 12, C.text, "LEFT"):Hide();
  M.Button(part("ConfirmNo"), UMMSettingsFrame, LEFT, y + 28, w, 24, { text = UMM_SET_NO, size = 12, style = "quiet",
    click = function() UMMSettingsUI_Confirm(false); end });
  M.Button(part("ConfirmYes"), UMMSettingsFrame, LEFT + w + 6, y + 28, w, 24, { text = UMM_SET_YES, size = 12,
    style = "danger", click = function() UMMSettingsUI_Confirm(true); end });
  part("ConfirmNo"):Hide();
  part("ConfirmYes"):Hide();
end

local function placeWindow(x, y)
  x0, y0 = M.PutWindow(UMMSettingsFrame, x, y, W, H, M.BASE_SCALE);
end

local function buildWindow()
  local f = UMMSettingsFrame;
  M.Size(f, W, H);
  M.Panel(f, 0, 0, W, H, C.bg, M.STYLES.quiet.edge, 1);
  M.Panel(f, 1, 1, W - 2, 36, C.bar, false);
  M.Line(f, 1, 37, W - 2, 1, C.line, 0.8);
  M.Hit(part("Title"), f, 0, 0, W - 36, 37);
  M.AddLater(part("Later"));
  part("Mover").ummOn = { update = M.UpdateDrag };
  M.DragBar(part("Title"), function() return x0 or 0, y0 or 0; end, placeWindow, nil, part("Mover"));
  M.Place(M.Texture(f, "ARTWORK", "gear"), f, LEFT, 10, 18, 18);
  label("Name", LEFT + 26, 1, W - 100, 36, 14, C.head, "LEFT", UMM_SET_TITLE);
  M.Button(part("Close"), f, W - 32, 8, 24, 22, { icon = "Close", iconSize = 14, style = "danger",
    click = function() f:Hide(); end });

  head("Speed", LEFT, 46, UMM_SET_HEAD_SPEED);
  headButton("SpeedDefaults", LEFT, 46, UMM_SET_SPEEDDEFAULTS, UMM_SET_TIP_SPEEDDEFAULTS,
    function() UMMSettingsUI_Button("speeds"); end);
  for i = 1, SPEED_ROWS do buildRow(i, LEFT, 50 + i * 24); end
  head("Window", LEFT, 202, UMM_SET_HEAD_WINDOW);
  buildRow(SCALE_ROW, LEFT, 230);
  buildCheck(5, LEFT, 256);
  buildCheck(6, LEFT, 282);
  buildCheck(8, LEFT, 308);
  head("Tools", LEFT, 340, UMM_SET_HEAD_TOOLS);
  buildTools(368);

  head("Gold", RIGHT, 46, UMM_SET_HEAD_GOLD);
  headButton("SavePresets", RIGHT, 46, UMM_SETTINGS_SAVEPRESETS, UMM_SET_TIP_SAVEPRESETS,
    function() UMMSettingsUI_SavePresets(); end);
  buildPresets(76);
  label("PresetStatus", RIGHT, 204, COL, 32, 11, C.dim, "LEFT");
  buildCheck(4, RIGHT, 240);
  buildCheck(7, RIGHT, 266);
  head("Options", RIGHT, 298, UMM_SET_HEAD_OPTIONS);
  for i = 1, 3 do buildCheck(i, RIGHT, 300 + i * 26); end
  placeWindow();
end

-- Builds the window once. False when it can't be: every setting is a command too, so the chat says that.
local function ready()
  if (M) then return true; end
  if (not failed) then
    local skin, err = UMMModern_Skin();
    if (skin) then
      M, C = skin, skin.C;
      local ok, wrong = pcall(buildWindow);
      if (ok) then return true; end
      M, C, err = nil, nil, wrong;
    end
    failed = tostring(err);
  end
  UMMPrompt(string.format(UMM_SET_FAILED, failed));
  return false;
end

-- ### The window ###

-- The handlers in Settings.xml call this. The real one is in Modern/Loader.lua, which loads after them.
UMMModern_On = UMMModern_On or function() end;

function UMMSettingsUI_Show()
  if (ready()) then
    UMMSettingsUI_Refresh(true);
  else
    UMMSettingsFrame:Hide();
  end
end

function UMMSettingsUI_Hide()
  if (not M) then return; end
  UMMSettingsUI_Confirm(false);
  M.HideTip();
  if (M.Dragging()) then M.StopDrag(true); end
end

function UMMSettingsUI_Toggle()
  if (UMMSettingsFrame:IsVisible()) then
    UMMSettingsFrame:Hide();
  elseif (ready()) then
    UMMSettingsFrame:Show();
  end
end

-- Shows every setting as it is. An edited preset that is not saved yet stays, unless resetGold.
function UMMSettingsUI_Refresh(resetGold)
  if (not M or not UMMConfig) then return; end
  for i, row in ipairs(ROWS) do
    local number = value(i);
    -- a changed value stands out from the defaults
    local same = math.abs(number - UMM_SEND_DEFAULTS[row[1]]) < 0.001;
    M.SetText(part("Row"..i.."Value"), shown(i, number), same and C.gold or C.good);
  end
  for i, check in ipairs(CHECKS) do
    M.SetCheck(part("Check"..i), check[2]());
  end
  if (resetGold or not goldDirty) then
    for i = 1, UMM_GOLD_PRESETS do M.SetGold(part("Preset"..i), UMMSettings:GoldPreset(i)); end
    goldDirty = false;
    status(UMM_SETTINGS_PRESETHELP);
  end
end

-- Groups an edited amount like the backpack's gold (1,234,567) and caps it at `limit` (999,999,999
-- unless given). Returns the new text and the caret position after the same digits. Every gold box of
-- both windows uses it (Modern/Skin.lua).
function UMMSettingsUI_RegroupGold(before, text, limit)
  -- the edit lies between the unchanged first p and last s characters
  local short, p, s = math.min(string.len(before), string.len(text)), 0, 0;
  while (p < short and string.byte(before, p + 1) == string.byte(text, p + 1)) do p = p + 1; end
  while (s < short - p and string.byte(before, -1 - s) == string.byte(text, -1 - s)) do s = s + 1; end
  local digits = string.gsub(text, "%D", "");
  local lead = string.len((string.gsub(string.sub(text, 1, string.len(text) - s), "%D", "")));
  if (lead > 0 and string.len(text) == string.len(before) - 1 and digits == string.gsub(before, "%D", "")) then
    -- only a comma went (Backspace over it): take the digit in front of it too
    digits = string.sub(digits, 1, lead - 1)..string.sub(digits, lead + 1);
    lead = lead - 1;
  end
  local most = string.format("%.0f", limit or UMM_GOLD_PRESET_MAX);
  if (string.len(digits) > string.len(most)) then digits, lead = most, string.len(most); end
  local result, caret = UMMGroupDigits(digits), 0;
  while (lead > 0 and caret < string.len(result)) do
    caret = caret + 1;
    if (string.sub(result, caret, caret) ~= ",") then lead = lead - 1; end
  end
  return result, caret;
end

function UMMSettingsUI_SavePresets()
  local values = {};
  for i = 1, UMM_GOLD_PRESETS do values[i] = part("Preset"..i):GetText() or ""; end
  local ok, wrong = UMMSettings:SetGoldPresets(values);
  if (not ok) then
    status(string.format(UMM_SETTINGS_GOLDPRESET, wrong)..": "..UMM_SETTINGS_PRESETERROR, C.bad);
    return false;
  end
  UMMSettingsUI_Refresh(true);
  status(UMM_SETTINGS_PRESETSAVED, C.good);
  return true;
end

function UMMSettingsUI_Step(i, direction)
  local row = ROWS[i];
  local number = value(i) + direction * row[3];
  number = math.floor(number / row[3] + 0.5) * row[3];   -- no 0.30000000004
  number = math.max(row[4], math.min(row[5], number));
  UMMSettings:Set(row[1], number);
  UMMSettingsUI_Refresh();
  if (i == SCALE_ROW) then UMMApplyWindowScale(); end
end

function UMMSettingsUI_Check(i, on)
  CHECKS[i][3](on and true or false);
  UMMSettingsUI_Refresh();
end

-- A question in place of the tools: No stands where the clicked button was, so a double click can't
-- say yes.
local function ask(clicked, text, onYes)
  asking = onYes;
  local yes = part("ConfirmYes");
  for _, tool in ipairs(tools) do
    part(tool[1]):Hide();
    if (tool[1] == clicked) then
      M.Place(part("ConfirmNo"), UMMSettingsFrame, tool.x, tool.y, tool.w, 24);
    elseif (tool.y == tools[4].y) then
      M.Place(yes, UMMSettingsFrame, tool.x, tool.y, tool.w, 24);
    end
  end
  M.HideTip();
  part("ConfirmText"):SetText(text);
  part("ConfirmText"):Show();
  part("ConfirmNo"):Show();
  yes:Show();
end

function UMMSettingsUI_Confirm(yes)
  local fn = asking;
  asking = nil;
  for _, name in ipairs({ "ConfirmText", "ConfirmNo", "ConfirmYes" }) do part(name):Hide(); end
  for _, tool in ipairs(tools) do part(tool[1]):Show(); end
  if (yes and fn) then fn(); end
end

local function allDefaults()
  for _, row in ipairs(ROWS) do UMMSettings:Set(row[1], UMM_SEND_DEFAULTS[row[1]]); end
  for _, check in ipairs(CHECKS) do check[3](check[5]); end
  UMMSettings:SetGoldPresets(UMM_GOLD_PRESET_DEFAULTS);
  UMMApplyWindowScale();
  UMMPrompt(UMM_SET_DEFAULTS_DONE);
  UMMSettingsUI_Refresh(true);
end

function UMMSettingsUI_Button(action)
  if (action == "speeds") then
    for i = 1, SPEED_ROWS do UMMSettings:Set(ROWS[i][1], UMM_SEND_DEFAULTS[ROWS[i][1]]); end
    UMMPrompt(UMM_SET_SPEEDS_RESET);
    UMMSettingsUI_Refresh();
  elseif (action == "defaults") then
    ask("Defaults", UMM_SET_ASK_DEFAULTS, allDefaults);
  elseif (action == "resetchars") then
    ask("Reset", UMM_SET_ASK_RESET, function() SlashCmdList["UMM"](nil, "reset"); end);
  end
end
