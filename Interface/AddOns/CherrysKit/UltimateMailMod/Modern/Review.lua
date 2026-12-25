-- Cherry's Kit: what Compose and Gold mail share. The panel on their right shows the gold on this
-- character and in the inbox, the tick that lets Send use the inbox's gold, and every step Send takes
-- as the form stands. Send shows the same steps once more over the window ("Check before sending")
-- whenever it is more than one plain mail.

local M = UMMModern;
local C = M.C;
local P = M.Plan;
local R = {};
M.Review = R;

M.Default("UMM_M_GO_TITLE", "Gold");
M.Default("UMM_M_GO_HAND", "On this character");
M.Default("UMM_M_GO_INBOX", "In the inbox");
M.Default("UMM_M_GO_INBOXN", "%s in %d mails");
M.Default("UMM_M_GO_INBOXN1", "%s in %d mail");
M.Default("UMM_M_GO_NONE", "no gold mails");
M.Default("UMM_M_RV_STEPS", "What Send does");
M.Default("UMM_M_RV_TITLE", "Check before sending");
M.Default("UMM_M_RV_SUMMARY", "Mails: %d, in this order. Stop (bottom right) ends after the mail on its way.");
M.Default("UMM_M_RV_SUMMARY_TAKES", "Mails: %d. Times gold is taken from the inbox: %d. All in this order; Stop (bottom right) ends after the mail on its way.");
M.Default("UMM_M_RV_BACK", "Back");
M.Default("UMM_M_RV_TAKE", "Take from %s's mail");
M.Default("UMM_M_RV_GOLD", "Gold");
M.Default("UMM_M_RV_TO", "%s to %s");
M.Default("UMM_M_RV_TEXT", "Text");
M.Default("UMM_M_RV_TEXTPART", "Text %d/%d");
M.Default("UMM_M_RV_NOTE", " + the text");
M.Default("UMM_M_RV_PART", " + text %d/%d");
M.Default("UMM_M_RV_COD", "C.O.D. %s");
M.Default("UMM_M_CO_SEND", "Send");
M.Default("UMM_M_CO_SENDN", "Send %d mails");

local SIDE_X, SIDE_Y, SIDE_W, SIDE_H = 482, 6, 270, 412;
local STEPS, STEP_H, STEPS_Y = 13, 20, 144;
local CHECKS, CHECK_H = 14, 20;

local ui = {};
local side = nil;    -- the page the panel is shown for: { names, help }
local sidePlan, sideOffset = nil, 0;
local check = nil;   -- the list over the window: { plan, go, offset }

-- ### The inbox's gold ###

-- The inbox's gold mails a Send may take from: none while the setting is off.
function R.Pool()
  if (not UMMUseInboxGold()) then return {}; end
  return P.Pool(UMMMailManager.Mails, UMMMailManager.MailCount);
end

-- What a Send has to work with (Modern/Plan.lua).
function R.Context()
  return { hand = M.OnHand(), pool = R.Pool(), player = UnitName("player"), inboxOff = not UMMUseInboxGold() };
end

function R.DrawGold()
  if (not side) then return; end
  ui.hand:SetText(M.Gold(M.OnHand()));
  local pool = P.Pool(UMMMailManager.Mails, UMMMailManager.MailCount);
  local total, groups, amounts = 0, {}, {};
  for _, mail in ipairs(pool) do
    total = total + mail.money;
    if (not groups[mail.money]) then table.insert(amounts, mail.money); end
    groups[mail.money] = (groups[mail.money] or 0) + 1;
  end
  local n = table.getn(pool);
  local use = UMMUseInboxGold();
  M.SetText(ui.inbox, n > 0 and UMMCount(n, "UMM_M_GO_INBOXN", M.Gold(total), n) or UMM_M_GO_NONE,
    (use and n > 0) and C.gold or C.dim);
  -- the biggest mails, as many as the line holds
  table.sort(amounts, function(a, b) return a > b; end);
  local text = "";
  for i, amount in ipairs(amounts) do
    local more = text..(i > 1 and "   " or "")..M.Gold(amount).." ×"..groups[amount];
    if (M.TextWidth(more..(i < table.getn(amounts) and "   ..." or ""), 11) > SIDE_W - 20) then
      text = text.."   ...";
      break;
    end
    text = more;
  end
  ui.breakdown:SetText(text);
  M.SetCheck(UMMModernSideInbox, use);
end

-- ### Steps as lines ###

-- One step of a plan: what it is, its gold, and the colour. named: "to" adds the name each mail goes
-- to, "only" gives gold mails as their name alone (every step of Gold mail is one).
function R.StepText(step, plan, named)
  if (step.kind == "take") then
    return string.format(UMM_M_RV_TAKE, step.sender or "?"), "+"..M.Gold(step.money), C.dim;
  end
  local src = step.src or {};
  local text, amount, rgb = "", "", C.text;
  if (src.kind == "gold") then
    text, amount, rgb = UMM_M_RV_GOLD, M.Gold(step.money), C.gold;
    if (named == "only") then return step.to, amount, rgb; end
  elseif (src.kind == "item") then
    text = P.ItemSubject(step.item);
    if ((step.cod or 0) > 0) then amount = string.format(UMM_M_RV_COD, M.Gold(step.cod)); end
  elseif (plan.textParts > 1) then
    text = string.format(UMM_M_RV_TEXTPART, src.n or 1, plan.textParts);
  else
    text = (step.subject or "") ~= "" and '"'..step.subject..'"' or UMM_M_RV_TEXT;
  end
  if (named == "to") then text = string.format(UMM_M_RV_TO, text, step.to); end
  if (src.kind == "item" and src.text and plan.textParts > 1) then
    text = text..string.format(UMM_M_RV_PART, src.n, plan.textParts);
  elseif (src.text and (step.body or "") ~= "") then
    text = text..UMM_M_RV_NOTE;
  end
  return text, amount, rgb;
end

local function newLines(parent, count, w, h, size, amountW)
  local lines = {};
  for i = 1, count do
    local y = (i - 1) * h;
    local line = { number = M.Label(parent, size, C.dim, "RIGHT"), text = M.Label(parent, size, C.text, "LEFT"),
                   amount = M.Label(parent, size, C.gold, "RIGHT") };
    M.Place(line.number, parent, 0, y, 24, h);
    M.Place(line.text, parent, 30, y, w - 34 - amountW, h);
    M.Place(line.amount, parent, w - amountW, y, amountW, h);
    line.w, line.size = w, size;
    lines[i] = line;
  end
  return lines;
end

local function drawLines(lines, plan, offset, named, dim)
  for i, line in ipairs(lines) do
    local step = plan and plan.steps[offset + i];
    if (step) then
      local text, amount, rgb = R.StepText(step, plan, named);
      if (dim) then rgb = C.dim; end
      line.number:SetText((offset + i)..".");
      M.SetText(line.text, text, rgb);
      M.SetText(line.amount, amount, dim and C.dim or (step.kind == "take" and C.dim) or C.gold);
      -- a step without gold has the whole line for its text
      line.text:SetWidth(line.w - 34 - (amount ~= "" and math.ceil(M.TextWidth(amount, line.size)) + 4 or 0));
    else
      line.number:SetText("");
      line.text:SetText("");
      line.amount:SetText("");
    end
  end
end

local function clampOffset(offset, plan, rows)
  return math.max(0, math.min(offset, (plan and table.getn(plan.steps) or 0) - rows));
end

-- ### The panel ###

local function drawSteps()
  sideOffset = clampOffset(sideOffset, sidePlan, STEPS);
  local n = sidePlan and table.getn(sidePlan.steps) or 0;
  drawLines(ui.steps, sidePlan, sideOffset, side.names, sidePlan and table.getn(sidePlan.errors) > 0);
  ui.stepsMark:Set(sideOffset, STEPS, n);
  ui.help:SetText(n == 0 and side.help or "");
end

-- The panel for page: names is how its steps are named (R.StepText), help the text while there are none.
function R.Show(page)
  side = page;
  sidePlan, sideOffset = nil, 0;
  UMMModernSide:Show();
  R.DrawGold();
end

function R.Hide()
  R.CloseCheck();
  side = nil;
  UMMModernSide:Hide();
end

-- With too little gold there are no steps to show: what would go out is not what the page asks for.
function R.Draw(plan)
  if (not side) then return; end
  sidePlan = plan;
  if (plan and plan.short > 0) then sidePlan = nil; end
  drawSteps();
end

local function buildSide()
  local s = UMMModernSide;
  M.Place(s, UMMModernFrame, SIDE_X, M.TOP + SIDE_Y, SIDE_W, SIDE_H);
  M.Panel(s, 0, 0, SIDE_W, SIDE_H, C.panel, M.STYLES.quiet.edge, 0.95);
  local coin = M.Texture(s, "ARTWORK", "Gold");
  M.Place(coin, s, 10, 9, 16, 16);
  local title = M.Label(s, 13, C.head, "LEFT");
  M.Place(title, s, 32, 6, 200, 22);
  title:SetText(UMM_M_GO_TITLE);
  local function row(y, text)
    local label = M.Label(s, 11, C.dim, "LEFT");
    M.Place(label, s, 10, y, 110, 16);
    label:SetText(text);
    local value = M.Label(s, 12, C.gold, "RIGHT");
    M.Place(value, s, 96, y, SIDE_W - 106, 16);
    return value;
  end
  ui.hand = row(30, UMM_M_GO_HAND);
  ui.inbox = row(48, UMM_M_GO_INBOX);
  ui.breakdown = M.Label(s, 11, C.dim, "RIGHT");
  M.Place(ui.breakdown, s, 10, 66, SIDE_W - 20, 16);
  M.Check(UMMModernSideInbox, s, 8, 86, SIDE_W - 16, 22, { text = UMM_SETTINGS_USEINBOX,
    tip = { UMM_SETTINGS_USEINBOX, UMM_SETTINGS_TIP_USEINBOX },
    click = function()
      if (not M.Busy()) then UMMSettings:Set("UseInboxGold", not UMMUseInboxGold()); end
    end });
  M.Line(s, 8, 116, SIDE_W - 16, 1, C.line, 0.5);
  local head = M.Label(s, 12, C.head, "LEFT");
  M.Place(head, s, 10, 120, SIDE_W - 20, 20);
  head:SetText(UMM_M_RV_STEPS);
  local list = UMMModernSideList;
  M.Hit(list, s, 6, STEPS_Y, SIDE_W - 16, STEPS * STEP_H);
  list.ummWheel = function(_, delta)
    sideOffset = sideOffset - (delta > 0 and 3 or -3);
    if (side) then drawSteps(); end
  end;
  ui.steps = newLines(list, STEPS, SIDE_W - 18, STEP_H, 11, 96);
  ui.stepsMark = M.ScrollMark(s, SIDE_W - 7, STEPS_Y, STEPS * STEP_H);
  ui.help = M.Label(s, 11, C.dim, "CENTER");
  M.Place(ui.help, s, 24, STEPS_Y + 40, SIDE_W - 48, 110);
  s:Hide();
end

-- ### The list over the window ###

local function drawCheck()
  local plan = check.plan;
  check.offset = clampOffset(check.offset, plan, CHECKS);
  drawLines(ui.checks, plan, check.offset, "to", false);
  ui.checksMark:Set(check.offset, CHECKS, table.getn(plan.steps));
  if (plan.takes > 0) then
    ui.summary:SetText(string.format(UMM_M_RV_SUMMARY_TAKES, plan.mails, plan.takes));
  else
    ui.summary:SetText(string.format(UMM_M_RV_SUMMARY, plan.mails));
  end
  M.ButtonText(UMMModernReviewGo, R.SendText(plan));
end

function R.SendText(plan)
  return plan.mails > 1 and string.format(UMM_M_CO_SENDN, plan.mails) or UMM_M_CO_SEND;
end

function R.CloseCheck()
  check = nil;
  UMMModernReview:Hide();
end

-- Shows the steps of plan over the window; the Send button there runs go.
function R.Check(plan, go)
  if (M.focus) then M.focus:ClearFocus(); end
  M.Picker.Close();
  check = { plan = plan, go = go, offset = 0 };
  UMMModernReview:Show();
  drawCheck();
end

local function buildCheck()
  local r = UMMModernReview;
  local W, H = M.W - 2, M.BOTTOM - M.TOP;
  M.Hit(r, UMMModernFrame, 1, M.TOP, W, H);
  M.Panel(r, 0, 0, W, H, C.bg, false, 0.8);
  local x, y, w, h = 110, 10, 540, 404;
  M.Panel(r, x, y, w, h, C.bar, M.STYLES.choice.edge, 1);
  local title = M.Label(r, 14, C.head, "LEFT");
  M.Place(title, r, x + 12, y + 8, w - 24, 22);
  title:SetText(UMM_M_RV_TITLE);
  ui.summary = M.Label(r, 11, C.dim, "LEFT");
  M.Place(ui.summary, r, x + 12, y + 30, w - 24, 30);
  local list = UMMModernReviewList;
  M.Hit(list, r, x + 10, y + 68, w - 24, CHECKS * CHECK_H);
  local function wheel(_, delta)
    if (not check) then return; end
    check.offset = check.offset - (delta > 0 and 3 or -3);
    drawCheck();
  end
  list.ummWheel, r.ummWheel = wheel, wheel;
  ui.checks = newLines(list, CHECKS, w - 28, CHECK_H, 12, 140);
  ui.checksMark = M.ScrollMark(r, x + w - 10, y + 68, CHECKS * CHECK_H);
  M.Button(UMMModernReviewBack, r, x + 12, y + h - 34, 110, 24, { text = UMM_M_RV_BACK, size = 12, style = "quiet",
    click = R.CloseCheck });
  M.Button(UMMModernReviewGo, r, x + w - 192, y + h - 34, 180, 24, { text = UMM_M_CO_SEND, icon = "Mail", iconSize = 16,
    size = 13, style = "save", click = function() if (check) then check.go(); end end });
  r:Hide();
end

function R.Build()
  buildSide();
  buildCheck();
end
