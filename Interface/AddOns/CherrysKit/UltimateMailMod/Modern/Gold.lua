-- Cherry's Kit: the Gold mail page of the modern mail window: gold to many names in one go, a line per
-- mail with a name and up to 999,999,999 gold. Idea by pheenix. Empty lines are skipped, a name without
-- gold is left out. The panel on the right (Modern/Review.lua) lists what Send does, inbox gold
-- included; after a Send the names stay for the next time and the amounts are empty.

local M = UMMModern;
local C = M.C;
local P = M.Plan;
local K = M.Picker;
local R = M.Review;
local MM = UMMMailManager;
local Page = { frame = UMMModernGoldMail };
M.pages.gold = Page;

M.Default("UMM_M_GV_NAME", "Name");
M.Default("UMM_M_GV_AMOUNT", "Gold");
M.Default("UMM_M_GV_ALL_HINT", "amount for all");
M.Default("UMM_M_GV_ASSIGN", "Assign to all");
M.Default("UMM_M_GV_ASSIGN_TIP", "Puts the amount on the left in every line that has a name. Lines can still be changed one by one.");
M.Default("UMM_M_GV_ASSIGN_NONE", "Enter at least one name first.");
M.Default("UMM_M_GV_ASSIGN_AMOUNT", "Enter the amount for all first.");
M.Default("UMM_M_GV_FILL", "Pass on inbox gold");
M.Default("UMM_M_GV_FILL_TIP", "One line per gold mail in the inbox (up to 30), the biggest first, each with that mail's gold. Names already in the lines stay. Send takes the gold out of those mails and sends it on, one mail at a time, so this character never carries more than 999,999,999.");
M.Default("UMM_M_GV_FILL_MORE", "%d more gold mails in the inbox: 30 lines at most, send again for the rest.");
M.Default("UMM_M_GV_FILL_MORE1", "%d more gold mail in the inbox: 30 lines at most, send again for the rest.");
M.Default("UMM_M_GV_CLEAR", "Clear");
M.Default("UMM_M_GV_CLEAR_TIP", "Empties the amounts; the names stay. Once more empties the names too.");
M.Default("UMM_M_GV_LINE_TIP", "Empty this line");
M.Default("UMM_M_GV_EMPTY", "Enter a name and an amount, one line per gold mail.");
M.Default("UMM_M_GV_HELP", "Every gold mail shows up here, in the order it goes out, with the gold taken from the inbox where this character's does not reach.");
M.Default("UMM_M_GV_NONAME", "Line %d has gold but no name.");
M.Default("UMM_M_GV_NOGOLD", "%d names without gold are left out.");
M.Default("UMM_M_GV_NOGOLD1", "%d name without gold is left out.");
M.Default("UMM_M_GV_PLAN", "%d gold mails, %s gold");
M.Default("UMM_M_GV_PLAN1", "%d gold mail, %s gold");

local LINES, PER_COLUMN = 30, 15;
local COLUMN_X, COLUMN_W = { 8, 244 }, 226;
local TOP_Y, LINES_Y, LINE_STEP, LINE_H = 6, 42, 23, 21;
local NAME_W, AMOUNT_W = 102, 88;

local built = false;
local numbers, to, amounts, clears = {}, {}, {}, {};
local sending = false;
local due = {};          -- line -> gold the run still has to send for it
local lastPlan = nil;
local ui = {};

-- The lines as gold rows for Modern/Plan.lua, the first line with gold but no name, and how many
-- names have no gold.
local function readLines()
  local rows, noName, noGold = {}, nil, 0;
  for i = 1, LINES do
    local name, amount = M.TextOf(to[i]), M.GoldOf(amounts[i]);
    if (amount and name ~= "") then
      table.insert(rows, { to = name, amount = amount, row = i });
    elseif (amount) then
      noName = noName or i;
    elseif (name ~= "") then
      noGold = noGold + 1;
    end
  end
  return rows, noName, noGold;
end

local function compute()
  local rows, noName, noGold = readLines();
  local plan = P.Compose({ to = "", subject = "", body = "", items = {}, cod = 0, gold = rows }, R.Context());
  if (noName) then
    if (table.getn(rows) == 0) then plan.errors = {}; end   -- there is something to send, but to whom?
    table.insert(plan.errors, 1, string.format(UMM_M_GV_NONAME, noName));
  end
  plan.noGold = noGold;
  plan.nothing = table.getn(rows) == 0 and not noName;
  return plan;
end

local function sendable(plan)
  return table.getn(plan.errors) == 0 and plan.mails > 0;
end

local function drawPlan(plan)
  lastPlan = plan;
  local errors = plan.errors;
  local main, note, rgb = "", "", C.text;
  if (plan.nothing) then
    main, rgb = UMM_M_GV_EMPTY, C.dim;
  elseif (table.getn(errors) > 0) then
    main, note, rgb = errors[1], errors[2] or "", C.bad;
  else
    main = UMMCount(plan.mails, "UMM_M_GV_PLAN", plan.mails, M.Gold(plan.goldTotal));
    if (plan.noGold > 0) then note = UMMCount(plan.noGold, "UMM_M_GV_NOGOLD", plan.noGold); end
  end
  M.SetText(ui.plan, main, rgb);
  M.SetText(ui.note, note, table.getn(errors) > 0 and C.warn or C.dim);
  for i = 1, LINES do
    M.SetColor(numbers[i], plan.shortRows[i] and C.bad or C.dim);
    -- the button that empties a line shows on lines with something in them
    if ((to[i]:GetText() or "") ~= "" or (amounts[i]:GetText() or "") ~= "") then clears[i]:Show(); else clears[i]:Hide(); end
  end
  R.Draw(plan);
  M.ButtonText(UMMModernGoldSend, R.SendText(plan));
  M.Enable(UMMModernGoldSend, sendable(plan) and not sending and not M.Busy());
end

local function updatePlan()
  if (Page.frame:IsVisible()) then drawPlan(compute()); end
end

local function changed()
  M.Later(updatePlan);
end

local function drawButtons()
  local mails = table.getn(P.Pool(MM.Mails, MM.MailCount));
  M.Enable(UMMModernGoldFill, mails > 0 and not sending);
  M.Enable(UMMModernGoldAssign, not sending);
  M.Enable(UMMModernGoldClear, not sending);
  for i = 1, LINES do M.Enable(clears[i], not sending); end
end

-- ### The lines ###

local function clearLine(i)
  M.SetEditText(to[i], "");
  M.SetEditText(amounts[i], "");
end

-- The amounts first, the names with the next click.
local function clearLines()
  local gold = false;
  for i = 1, LINES do
    if ((amounts[i]:GetText() or "") ~= "") then gold = true; end
  end
  for i = 1, LINES do
    if (gold) then M.SetEditText(amounts[i], ""); else clearLine(i); end
  end
  changed();
end

local function assign()
  local amount = M.GoldOf(UMMModernGoldAll);
  if (not amount) then
    M.Status(UMM_M_GV_ASSIGN_AMOUNT, C.warn);
    UMMModernGoldAll:SetFocus();
    return;
  end
  local any = false;
  for i = 1, LINES do
    if (M.TextOf(to[i]) ~= "") then
      any = true;
      M.SetGold(amounts[i], amount);
    end
  end
  if (not any) then M.Status(UMM_M_GV_ASSIGN_NONE, C.warn); end
  changed();
end

-- One line per gold mail of the inbox, the biggest first, each with that mail's gold.
local function fillFromInbox()
  if (not UMMUseInboxGold()) then UMMSettings:Set("UseInboxGold", true); end
  local pool = P.Pool(MM.Mails, MM.MailCount);
  table.sort(pool, function(a, b) return a.money > b.money; end);
  for i = 1, LINES do M.SetGold(amounts[i], pool[i] and pool[i].money); end
  if (table.getn(pool) > LINES) then
    M.Status(UMMCount(table.getn(pool) - LINES, "UMM_M_GV_FILL_MORE", table.getn(pool) - LINES), C.warn);
  end
  changed();
end

-- ### Sending ###

local function startSend(plan)
  if (M.Busy()) then
    UMMPrompt(UMM_ERROR_STILLSENDING);
    return;
  end
  sending = true;
  if (not UMMQueue:Run(plan.steps, { owner = Page })) then
    sending = false;
    UMMPrompt(UMM_ERROR_STILLSENDING);
    return;
  end
  for row in pairs(due) do due[row] = nil; end
  for _, step in ipairs(plan.steps) do
    local row = step.kind == "mail" and step.src.row;
    if (row) then due[row] = (due[row] or 0) + step.money; end
  end
  R.CloseCheck();
  drawButtons();
  drawPlan(plan);
end

-- What Send does now; nil with the reason in the status line.
local function readyPlan()
  local plan = compute();
  drawPlan(plan);
  if (sendable(plan)) then return plan; end
  M.Status(plan.nothing and UMM_M_GV_EMPTY or plan.errors[1], C.bad);
  return nil;
end

local function sendChecked()
  local plan = readyPlan();
  if (plan) then startSend(plan); else R.CloseCheck(); end
end

local function send()
  if (sending or M.Busy()) then
    UMMPrompt(UMM_ERROR_STILLSENDING);
    return;
  end
  K.Close();
  local plan = readyPlan();
  if (plan) then R.Check(plan, sendChecked); end
end

-- Queue: gold that went out leaves its line. A line that no longer holds what was left to send was
-- typed in meanwhile: that amount is for the next time and stays.
function Page.QueueStep(step, status)
  local row = step.src and step.src.row;
  if (not sending or status ~= "ok" or step.kind ~= "mail" or not due[row]) then return; end
  local left = due[row] - step.money;
  if (M.GoldOf(amounts[row]) == due[row]) then M.SetGold(amounts[row], left); end
  due[row] = left;
end

function Page.QueueDone()
  sending = false;
  drawButtons();
  R.DrawGold();
  changed();
end

-- ### Building ###

local function buildTop()
  local f = Page.frame;
  local gap, h = 5, 22;
  local x = 8;
  local w = M.FitWidth(UMM_M_GV_FILL, 0, 12, 14);
  M.Button(UMMModernGoldFill, f, x, TOP_Y, w, h, { text = UMM_M_GV_FILL, icon = "caps", iconSize = 14, size = 12, style = "action",
    tip = { UMM_M_GV_FILL, UMM_M_GV_FILL_TIP }, click = fillFromInbox });
  x = x + w + gap + 4;
  -- from the right: Clear, Assign, and the amount takes what is between
  local clearW = M.FitWidth(UMM_M_GV_CLEAR, 0, 12, 14);
  local assignW = M.FitWidth(UMM_M_GV_ASSIGN, 0, 12);
  local right = 470;
  M.Button(UMMModernGoldClear, f, right - clearW, TOP_Y, clearW, h, { text = UMM_M_GV_CLEAR, icon = "Broom", iconSize = 14, size = 12,
    style = "quiet", tip = { UMM_M_GV_CLEAR, UMM_M_GV_CLEAR_TIP }, click = clearLines });
  right = right - clearW - gap;
  M.Button(UMMModernGoldAssign, f, right - assignW, TOP_Y, assignW, h, { text = UMM_M_GV_ASSIGN, size = 12, style = "choice",
    tip = { UMM_M_GV_ASSIGN, UMM_M_GV_ASSIGN_TIP }, click = assign });
  right = right - assignW - gap;
  M.Edit(UMMModernGoldAll, f, x, TOP_Y, right - x, h, { gold = true, hint = UMM_M_GV_ALL_HINT, tip = { UMM_M_GV_ASSIGN, UMM_M_GV_ASSIGN_TIP } });
  UMMModernGoldAll.ummEnterKey = assign;
end

local function buildLines()
  if (built) then return; end
  built = true;
  local f = Page.frame;
  for column = 1, 2 do
    local x = COLUMN_X[column] + 20;
    local head = M.Label(f, 10, C.dim, "LEFT");
    M.Place(head, f, x + 7, 30, NAME_W - 7, 11);
    head:SetText(UMM_M_GV_NAME);
    head = M.Label(f, 10, C.dim, "LEFT");
    M.Place(head, f, x + NAME_W + 9, 30, AMOUNT_W - 7, 11);
    head:SetText(UMM_M_GV_AMOUNT);
  end
  for i = 1, LINES do
    local line = (i - 1) % PER_COLUMN;
    local x, y = COLUMN_X[i > PER_COLUMN and 2 or 1], LINES_Y + line * LINE_STEP;
    numbers[i] = M.Label(f, 10, C.dim, "RIGHT");
    M.Place(numbers[i], f, x, y, 16, LINE_H);
    numbers[i]:SetText(tostring(i));
    K.NameBox(to[i], f, x + 20, y, NAME_W, LINE_H, { hint = false, nextBox = amounts[i], changed = changed,
      up = line > 6, chosen = function() amounts[i]:SetFocus(); end });
    M.Edit(amounts[i], f, x + 20 + NAME_W + 2, y, AMOUNT_W, LINE_H, { gold = true, text = changed, nextBox = to[i + 1] });
    amounts[i].ummFocus = function(box)
      if ((box:GetText() or "") ~= "") then M.SelectAll(box); end
    end;
    amounts[i].ummEnterKey = function(box)
      if (to[i + 1]) then to[i + 1]:SetFocus(); else box:ClearFocus(); end
    end;
    M.Button(clears[i], f, x + COLUMN_W - 13, y + 4, 13, 13, { icon = "Close", iconSize = 9, style = "quiet",
      tip = { UMM_M_GV_LINE_TIP }, click = function() clearLine(i); changed(); end });
    clears[i]:Hide();
  end
end

function Page.Build()
  for i = 1, LINES do
    to[i] = getglobal("UMMModernGoldLine"..i.."To");
    amounts[i] = getglobal("UMMModernGoldLine"..i.."Amount");
    clears[i] = getglobal("UMMModernGoldLine"..i.."Clear");
  end
  buildTop();
  local f = Page.frame;
  local sendW = M.FitWidth(string.format(UMM_M_CO_SENDN, LINES), 130, 13, 16);
  ui.plan = M.Label(f, 12, C.text, "LEFT");
  M.Place(ui.plan, f, 8, 389, 456 - sendW, 16);
  ui.note = M.Label(f, 11, C.dim, "LEFT");
  M.Place(ui.note, f, 8, 405, 456 - sendW, 14);
  M.Button(UMMModernGoldSend, f, 470 - sendW, 394, sendW, 24, { text = UMM_M_CO_SEND, icon = "Mail", iconSize = 16, size = 13,
    style = "save", click = send });
end

-- ### Page hooks ###

function Page.Show()
  buildLines();   -- the 30 lines get their look the first time the page opens
  R.Show({ names = "only", help = UMM_M_GV_HELP });
  drawButtons();
  updatePlan();
end

function Page.Hide()
  R.Hide();
end

function Page.MoneyChanged()
  if (not Page.frame:IsVisible()) then return; end
  R.DrawGold();
  drawButtons();
  changed();
end

Page.InboxUpdated = Page.MoneyChanged;
Page.ShortcutsChanged = Page.MoneyChanged;

function Page.Tick()
  if (lastPlan and Page.frame:IsVisible()) then
    M.Enable(UMMModernGoldSend, sendable(lastPlan) and not sending and not M.Busy());
  end
end

-- A name clicked in chat: into the line the cursor is in while that has no name, else the first
-- without one.
function Page.UseName(name)
  local line = nil;
  for i = 1, LINES do
    if (M.TextOf(to[i]) == "") then
      if (M.focus and (M.focus == to[i] or M.focus == amounts[i])) then line = i; break; end
      line = line or i;
    end
  end
  K.Close();
  if (line) then K.Put(to[line], name); end
  return true;
end

function Page.Closed()
  sending = false;
end
