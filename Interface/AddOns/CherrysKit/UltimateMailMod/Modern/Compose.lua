-- Cherry's Kit: the Compose page of the modern mail window. One name in To, one mail in mind, and
-- whatever does not fit one mail goes out as more mails to the same name: each item in its own mail
-- (drop items on +), text longer than a mail holds in numbered parts, gold in mails of at most
-- 999,999,999. The box beside C.O.D. is the gold for the name in To (with the text when there are no
-- items), or the C.O.D. price of each item mail while C.O.D. is ticked. The gold presets add to that
-- box; a right click takes the amount off again. When this character does not carry enough, Send takes
-- gold from the inbox's gold mails, unless that is switched off (Modern/Plan.lua works out the order).
-- The panel on the right shows every step (Modern/Review.lua); Modern/Queue.lua sends them.

local M = UMMModern;
local C = M.C;
local P = M.Plan;
local K = M.Picker;
local R = M.Review;
local Page = { frame = UMMModernCompose };
M.pages.compose = Page;

M.Default("UMM_M_CO_SUBJECT", "Subject");
M.Default("UMM_M_CO_SUBJECT_HINT", "Item mails use the item's name when this is empty");
M.Default("UMM_M_CO_BODY_HINT", "Text. Longer than one mail holds? It goes out in numbered parts.");
M.Default("UMM_M_CO_COUNT", "%s / 2,000");
M.Default("UMM_M_CO_COUNT_PARTS", "%s letters: %d mails, numbered in the subject");
M.Default("UMM_M_CO_ITEMS", "Items");
M.Default("UMM_M_CO_SLOT_TIP", "Click to take it out of this mail.");
M.Default("UMM_M_CO_ADD", "Add an item");
M.Default("UMM_M_CO_ADD_TIP", "Drop an item from your bags here (or click here while holding one). It goes in its own mail to the same name, with the same subject.");
M.Default("UMM_M_CO_BOUND", "%s is bound and can't be mailed.");
M.Default("UMM_M_CO_TWICE", "%s is in this mail already.");
M.Default("UMM_M_CO_FULL", "10 items at most here. For more, use Mass send.");
M.Default("UMM_M_CO_GONE", "%s is no longer in that bag slot, so it was taken out of the mail.");
M.Default("UMM_M_CO_BAGERR", "The game did not say which bag slot that item came from. Move a few items in your bag and try again.");
M.Default("UMM_M_CO_COD", "C.O.D.");
M.Default("UMM_M_CO_COD_TIP", "Ticked: the box beside it is the C.O.D. price, the gold each item mail asks before the receiver can take its item. Unticked (always the start): the box is gold for the name in To. Switching empties the box.");
M.Default("UMM_M_CO_COD_HINT", "price per item");
M.Default("UMM_M_CO_GOLD", "Gold");
M.Default("UMM_M_CO_GOLD_HINT", "gold to send");
M.Default("UMM_M_CO_GOLD_TIP", "Gold for the name in To. One mail holds up to 999,999,999; more goes out as several mails. With text and no items it goes in the same mail. Gold for several names: the Gold mail tab.");
M.Default("UMM_M_CO_GOLD_CLEAR", "Empty the gold box");
M.Default("UMM_M_CO_PRESET_TIP", "Click: adds %s to the gold box. Right click: takes it off again.");
M.Default("UMM_M_CO_PRESET_COD", "Click: adds %s to the C.O.D. price. Right click: takes it off again.");
M.Default("UMM_M_CO_PRESET_LESS", "The box holds less than %s.");
M.Default("UMM_M_CO_PRESET_MORE", "%s is the most the box takes.");
M.Default("UMM_M_CO_SUM", "Added up: %s");
M.Default("UMM_M_CO_ADDSUM", "Its own mail");
M.Default("UMM_M_CO_ADDSUM_TIP", "Keeps the amount in the box as a sum of its own: every sum goes to the name in To in a mail of its own, then the box's gold. The box empties for the next amount.");
M.Default("UMM_M_CO_SUM_TAB_TIP", "%s gold in a mail of its own. Click: takes this sum off again.");
M.Default("UMM_M_CO_SUM_FULL", "No room for more sums: send these first, or take one off.");
M.Default("UMM_M_CO_SUM_NONE", "Enter an amount first, then + keeps it as its own mail.");
M.Default("UMM_M_PS_OPEN", "Gold presets");
M.Default("UMM_M_PS_OPEN_TIP", "The amounts of these buttons, in the settings: up to ten, an empty one has no button.");
M.Default("UMM_M_CO_COD_ITEM", "C.O.D. needs an item.");
M.Default("UMM_M_CO_COD_AMOUNT", "Enter the C.O.D. price.");
M.Default("UMM_M_CO_RESET", "Reset");
M.Default("UMM_M_CO_RESET_TIP", "Empties subject, text, items and gold; To stays. Once more empties To too.");
M.Default("UMM_M_CO_EMPTY", "Write a mail, drop items on +, or enter gold.");
M.Default("UMM_M_CO_STEPS_HELP", "Every mail Send makes shows up here, in order: items one by one, long text in parts, gold from the inbox where this character's does not reach.");
M.Default("UMM_M_CO_PLAN_MAIN", "%d mails to %s");
M.Default("UMM_M_CO_PLAN_MAIN1", "%d mail to %s");
M.Default("UMM_M_CO_PLAN_ITEMS", "%d with an item");
M.Default("UMM_M_CO_PLAN_PARTS", "text in %d parts");
M.Default("UMM_M_CO_PLAN_GOLDPART", "%s gold");
M.Default("UMM_M_CO_PLAN_TAKES", "Takes the gold out of %d inbox mails, one at a time.");
M.Default("UMM_M_CO_PLAN_TAKES1", "Takes the gold out of %d inbox mail.");
M.Default("UMM_M_CO_PLAN_COD", "C.O.D. %s on each item mail.");

local SLOTS, SLOT, SLOT_GAP = 10, 38, 42;
local X, W = 8, 462;             -- the form's left edge and width; the panel stands right of it
local PRESETS, PRESET_ROW = 10, 5;
local SUMS, SUM_GAP = 8, 4;
local MONEY_MAX = 99999999999;   -- the gold box; a C.O.D. price is at most M.CAP

local items = {};        -- { index, link, name, count, icon }: one mail each
local codOn = false;     -- the box beside C.O.D. is its price (else gold for To); off at every start
local sending = nil;     -- this page's run: { parts, sentParts, box } (box: its gold still to send)
local ui = {};
local slots, presets, sumTabs = {}, {}, {};
local sums = {};         -- { amount }: gold kept apart with +, one mail each (more past 999,999,999)
local shownPresets = {}; -- the presets' amounts in button order
local added = {};        -- what the gold box was made of: amount -> how often its preset was added
local lastPlan = nil;
local autoSubject = nil;  -- the subject as this page filled it in (nil: empty or typed by the player)
local firstKind = nil;    -- "item" or "gold": which came first, for that subject
local subjectEmptied = false;  -- the player emptied the subject: it fills in again once they leave it
local itemNote = nil;     -- the status line's last word on an item that could not go in

-- The text of the mail. Text pasted from Windows brings a carriage return with every line break;
-- the client keeps them in the box, so they are left out here and never reach the mail.
local function bodyText()
  local body = UMMModernComposeBody:GetText() or "";
  if (string.find(body, "\r", 1, true)) then body = string.gsub(body, "\r", ""); end
  return body;
end

local function readForm()
  local subject = UMMModernComposeSubject:GetText() or "";
  local form = { to = M.TextOf(UMMModernComposeTo), subject = subject, body = bodyText(), items = items, cod = 0, gold = {} };
  if (autoSubject and subject == autoSubject) then
    -- filled in from the first item or gold: item and gold mails still say what each one holds
    form.subject, form.autoSubject = "", subject;
  end
  -- the sums kept with + first, each its own row and so its own mail; then the box
  for _, sum in ipairs(sums) do table.insert(form.gold, { to = "", amount = sum.amount, row = sum }); end
  local money = M.GoldOf(UMMModernComposeMoney);
  if (codOn) then
    form.cod = money or 0;
  elseif (money) then
    table.insert(form.gold, { to = "", amount = money, row = "box" });
  end
  return form;
end

local function compute(form)
  local plan = P.Compose(form, R.Context());
  if (codOn) then
    if (table.getn(items) == 0) then
      table.insert(plan.errors, 1, UMM_M_CO_COD_ITEM);
    elseif (form.cod == 0) then
      table.insert(plan.errors, 1, UMM_M_CO_COD_AMOUNT);
    end
  end
  return plan;
end

local function isEmpty(form)
  return form.subject == "" and form.body == "" and table.getn(items) == 0 and table.getn(form.gold) == 0;
end

-- ### Drawing ###

local function drawCounter()
  local body = bodyText();
  local len = string.len(body);
  if (len <= P.BODY_LIMIT) then
    M.SetText(ui.counter, string.format(UMM_M_CO_COUNT, M.Gold(len)), C.dim);
  else
    M.SetText(ui.counter, string.format(UMM_M_CO_COUNT_PARTS, M.Gold(len), table.getn(P.SplitBody(body))), C.head);
  end
end

local function drawWho()
  M.SetText(ui.who, K.Who(M.TextOf(UMMModernComposeTo)));
end

local function drawSlots()
  local n = table.getn(items);
  for k = 1, SLOTS do
    local b = slots[k];
    local item = items[k];
    if (item) then
      b.ummIcon:SetTexture(item.icon or "");
      b.ummCount:SetText((item.count or 1) > 1 and tostring(item.count) or "");
      M.Enable(b, not sending);
      b:Show();
    else
      b:Hide();
    end
  end
  if (n < SLOTS) then
    M.Place(UMMModernComposeAdd, Page.frame, X + n * SLOT_GAP, ui.slotsY, SLOT, SLOT);
    M.Enable(UMMModernComposeAdd, not sending);
    UMMModernComposeAdd:Show();
  else
    UMMModernComposeAdd:Hide();
  end
end

-- What presets the box's amount was added up from, the biggest first, then anything typed. Only once
-- it is more than one of them.
local function drawSum()
  local parts, count, rest = {}, 0, M.GoldOf(UMMModernComposeMoney) or 0;
  local amounts = {};
  for amount, n in pairs(added) do
    table.insert(amounts, amount);
    count = count + n;
    rest = rest - amount * n;
  end
  table.sort(amounts, function(a, b) return a > b; end);
  for _, amount in ipairs(amounts) do
    table.insert(parts, (added[amount] > 1 and added[amount].." × " or "")..M.Gold(amount));
  end
  if (rest > 0 and count > 0) then
    table.insert(parts, M.Gold(rest));
    count = count + 1;
  end
  ui.sum:SetText(count > 1 and string.format(UMM_M_CO_SUM, table.concat(parts, " + ")) or "");
end

local function drawPlan(plan, form)
  lastPlan = plan;
  local errors = plan.errors;
  local main, note, rgb = "", "", C.text;
  if (isEmpty(form) and not codOn) then
    main, rgb = UMM_M_CO_EMPTY, C.dim;
  elseif (table.getn(errors) > 0) then
    main, note, rgb = errors[1], errors[2] or "", C.bad;
  else
    main = UMMCount(plan.mails, "UMM_M_CO_PLAN_MAIN", plan.mails, form.to);
    local detail = {};
    if (plan.mails > 1 and plan.itemMails > 0) then table.insert(detail, string.format(UMM_M_CO_PLAN_ITEMS, plan.itemMails)); end
    if (plan.textParts > 1) then table.insert(detail, string.format(UMM_M_CO_PLAN_PARTS, plan.textParts)); end
    if (plan.goldTotal > 0) then table.insert(detail, string.format(UMM_M_CO_PLAN_GOLDPART, M.Gold(plan.goldTotal))); end
    if (table.getn(detail) > 0) then main = main.." ("..table.concat(detail, ", ")..")"; end
    local notes = {};
    if (plan.takes > 0) then table.insert(notes, UMMCount(plan.takes, "UMM_M_CO_PLAN_TAKES", plan.takes)); end
    if (form.cod > 0 and plan.itemMails > 0) then table.insert(notes, string.format(UMM_M_CO_PLAN_COD, M.Gold(form.cod))); end
    note = table.concat(notes, "  ");
  end
  M.SetText(ui.plan, main, rgb);
  M.SetText(ui.note, note, table.getn(errors) > 0 and C.warn or C.dim);
  R.Draw(plan);

  local ok = table.getn(errors) == 0 and plan.mails > 0;
  M.ButtonText(UMMModernComposeSend, R.SendText(plan));
  M.Enable(UMMModernComposeSend, ok and not sending and not M.Busy());
  M.Enable(UMMModernComposeReset, not sending);
  M.Enable(UMMModernComposeClear, not sending);
  for i = 1, PRESETS do M.Enable(presets[i], not sending); end
  for k = 1, SUMS do M.Enable(sumTabs[k], not sending); end
  M.Enable(UMMModernComposeAddSum, not sending and not codOn);
end

-- The first item or gold amount put in names the mail while the subject is empty or still the one
-- filled in here; a subject you type stays.
local function subjectFromForm()
  local item = items[1];
  local gold = (not codOn) and M.GoldOf(UMMModernComposeMoney) or nil;
  if (not gold and sums[1]) then gold = sums[1].amount; end
  if (not item and not gold) then
    firstKind = nil;
    return "";
  end
  if (firstKind == "item" and not item) or (firstKind == "gold" and not gold) or not firstKind then
    firstKind = item and "item" or "gold";
  end
  if (firstKind == "item") then return P.ItemSubject(item); end
  return (UMM_COMPOSER_AUTOSUBJECT or "Money: ")..M.Gold(gold);
end

local function fillSubject()
  local box = UMMModernComposeSubject;
  local current = box:GetText() or "";
  if (current ~= "" and current ~= autoSubject) or (current == "" and subjectEmptied) then
    autoSubject = nil;
    return;
  end
  local text = string.sub(subjectFromForm(), 1, P.SUBJECT_LIMIT);
  if (text ~= current) then M.SetEditText(box, text); end
  autoSubject = (text ~= "") and text or nil;
end

local function updatePlan()
  if (not Page.frame:IsVisible()) then return; end
  fillSubject();
  local form = readForm();
  drawPlan(compute(form), form);
end

local function changed()
  M.Later(updatePlan);
end

local function toChanged()
  drawWho();
  changed();
end

-- ### Items ###

local function itemOf(slot)
  local entry = UMMBagManager:GetItem(slot);
  if (not entry or entry.Empty) then return nil; end
  return entry;
end

local function itemStatus(text, rgb)
  itemNote = text;
  M.Status(text, rgb);
end

-- The item on the cursor goes in slot k (k past the last one adds a mail).
local function addFromCursor(k)
  if (sending or not UMMCursorHasItem()) then return; end
  local slot = tonumber(GetCursorItemInfo and GetCursorItemInfo());
  if (not slot) then return; end
  if (slot == 0) then
    itemStatus(UMM_M_CO_BAGERR, C.bad);
    return;
  end
  local entry = itemOf(slot);
  if (not entry) then return; end
  PickupBagItem(slot);   -- the item goes back into its bag slot; the mail only remembers the slot
  for _, item in ipairs(items) do
    if (item.index == slot) then
      itemStatus(string.format(UMM_M_CO_TWICE, entry.Name or "?"), C.warn);
      return;
    end
  end
  if (UMMBagManager:IsBound(entry)) then
    itemStatus(string.format(UMM_M_CO_BOUND, entry.Name or "?"), C.bad);
    return;
  end
  local item = { index = slot, link = entry.Link, name = entry.Name, count = entry.Count or 1, icon = entry.Icon };
  if (items[k]) then
    items[k] = item;
  elseif (table.getn(items) >= SLOTS) then
    itemStatus(UMM_M_CO_FULL, C.warn);
    return;
  else
    table.insert(items, item);
  end
  -- an item went in: a line about one that could not is old news
  if (itemNote and M.status:GetText() == itemNote) then M.Status(""); end
  itemNote = nil;
  drawSlots();
  changed();
end

local function removeItem(k)
  if (sending or not items[k]) then return; end
  table.remove(items, k);
  M.HideTip();
  drawSlots();
  changed();
end

-- The game drops a carried item with a drag (OnReceiveDrag) or with a click (mouse up, maybe then
-- a click). Whichever comes first adds it, and puts it back in its bag slot, so it is added once.
local function dropTarget(b)
  b.ummDrop = function(btn) addFromCursor(btn.ummSlot or (table.getn(items) + 1)); end;
  b.ummDown = function(btn) btn.ummCarry = UMMCursorHasItem(); end;
  b.ummUp = function(btn, key)
    if ((key == nil or key == "LBUTTON" or key == "LeftButton") and UMMCursorHasItem()) then
      addFromCursor(btn.ummSlot or (table.getn(items) + 1));
    end
  end;
end

-- Items that left their bag slot are taken out of the mail (and counts follow stack changes).
local function checkItems()
  if (sending or M.Busy() or table.getn(items) == 0) then return; end
  local gone = false;
  for k = table.getn(items), 1, -1 do
    local item = items[k];
    local link = GetBagItemLink(item.index);
    if ((not link or not UMMSameItem(link, nil, item.link, item.name)) and UMMIsTransmutorSlot(item.index)) then
      -- taken back out of the arcane transmutor: the mail follows it to its bag slot
      local used = {};
      for _, other in ipairs(items) do used[other.index] = true; end
      local entry = UMMBagManager:FindInBag(item.link, item.name, used);
      if (entry) then
        item.index = entry.Index;
        link = entry.Link;
      end
    end
    if (not link or not UMMSameItem(link, nil, item.link, item.name)) then
      table.remove(items, k);
      itemStatus(string.format(UMM_M_CO_GONE, item.name or "?"), C.warn);
      gone = true;
    else
      local entry = UMMBagManager.BySlot[item.index];
      if (entry and not entry.Empty and entry.Count) then item.count = entry.Count; end
    end
  end
  if (gone or Page.frame:IsVisible()) then
    drawSlots();
    changed();
  end
end

-- ### The gold box and the presets ###

local function setMoney(amount)
  M.SetGold(UMMModernComposeMoney, amount);
  drawSum();
end

local function clearMoney()
  for amount in pairs(added) do added[amount] = nil; end
  setMoney(nil);
end

-- Typed by hand: the amount is no longer the one the presets added up to.
local function moneyTyped()
  for amount in pairs(added) do added[amount] = nil; end
  drawSum();
  changed();
end

-- C.O.D. ticked or not. The amount in the box meant the other thing, so it goes.
local function setCOD(on)
  codOn = on and true or false;
  M.SetCheck(UMMModernComposeCOD, codOn);
  UMMModernComposeMoney.ummMax = codOn and M.CAP or MONEY_MAX;
  clearMoney();
  M.Hint(UMMModernComposeMoney, codOn and UMM_M_CO_COD_HINT or UMM_M_CO_GOLD_HINT);
end

-- A preset button: its gold onto what the box holds, or off it again (right click).
local function usePreset(i, off)
  local amount = shownPresets[i];
  if (sending or not amount) then return; end
  local total = M.GoldOf(UMMModernComposeMoney) or 0;
  if (off and total < amount) then
    M.Status(string.format(UMM_M_CO_PRESET_LESS, M.Gold(amount)), C.warn);
    return;
  elseif (not off and total + amount > UMMModernComposeMoney.ummMax) then
    M.Status(string.format(UMM_M_CO_PRESET_MORE, M.Gold(UMMModernComposeMoney.ummMax)), C.warn);
    return;
  end
  if (not off) then
    added[amount] = (added[amount] or 0) + 1;
  elseif (added[amount]) then
    added[amount] = added[amount] > 1 and added[amount] - 1 or nil;
  end
  total = total + (off and -amount or amount);
  -- taken off an amount that was typed: what is left may be less than the other presets put in
  local fromPresets = 0;
  for value, n in pairs(added) do fromPresets = fromPresets + value * n; end
  if (fromPresets > total) then
    for value in pairs(added) do added[value] = nil; end
  end
  setMoney(total);
  changed();
end

-- The sums kept with +, as tabs in the row under the gold box, left to right.
local function drawSums()
  local x = X;
  for k = 1, SUMS do
    local b, sum = sumTabs[k], sums[k];
    if (sum) then
      local text = M.Gold(sum.amount);
      local w = M.FitWidth(text, 56, 12, 10);
      M.Button(b, Page.frame, x, ui.sumsY, w, 22, { text = text, icon = "Minus", iconSize = 10, size = 12, selected = true });
      M.ButtonText(b, text, C.gold);
      M.Enable(b, not sending);
      x = x + w + SUM_GAP;
    else
      b:Hide();
    end
  end
  ui.sumsRight = x;
end

local drawShortcuts;   -- below: lays out the rows under the text, presets and sums

-- +: the amount in the box becomes a sum of its own (its own mail), and the box empties.
local function addSum()
  if (sending or codOn) then return; end
  local amount = M.GoldOf(UMMModernComposeMoney);
  if (not amount or amount <= 0) then
    M.Status(UMM_M_CO_SUM_NONE, C.warn);
    UMMModernComposeMoney:SetFocus();
    return;
  end
  local w = M.FitWidth(M.Gold(amount), 56, 12, 10);
  if (table.getn(sums) >= SUMS or (sums[1] and (ui.sumsRight or X) + w > X + W)) then
    M.Status(UMM_M_CO_SUM_FULL, C.warn);
    return;
  end
  table.insert(sums, { amount = amount });
  clearMoney();
  drawShortcuts();
  UMMModernComposeMoney:SetFocus();
  changed();
end

local function removeSum(k)
  if (sending or not sums[k]) then return; end
  table.remove(sums, k);
  M.HideTip();
  drawShortcuts();
  changed();
end

-- The rows below the text move with how many presets (and sums) show; the text box takes the room
-- they leave.
local function layout()
  local f = Page.frame;
  local sumRow = sums[1] and 1 or 0;
  local presetRows = math.ceil(table.getn(shownPresets) / PRESET_ROW);
  local down = (2 - presetRows - sumRow) * 24;
  M.PlaceEdit(UMMModernComposeBody, f, X, 62, W, 128 + down);
  M.Place(ui.itemsLabel, f, X, 193 + down, 200, 14);
  M.Place(ui.counter, f, X + 162, 193 + down, 300, 14);
  ui.slotsY = 210 + down;
  for k = 1, SLOTS do M.Place(slots[k], f, X + (k - 1) * SLOT_GAP, ui.slotsY, SLOT, SLOT); end
  local y = 256 + down;
  M.Place(UMMModernComposeCOD, f, X, y, 96, 22);
  M.PlaceEdit(UMMModernComposeMoney, f, X + 100, y, 130, 22);
  M.Place(UMMModernComposeClear, f, X + 234, y, 22, 22);
  M.Place(UMMModernComposeAddSum, f, X + 260, y, 22, 22);
  M.Place(UMMModernComposePresets, f, X + W - ui.presetsW, y, ui.presetsW, 22);
  ui.sumsY = y + 26;
  ui.presetsY = y + 26 + sumRow * 24;
  M.Place(ui.sum, f, X, 331, W, 16);
  drawSums();
end

-- Use last and the presets follow the "Mail shortcuts" setting, like the classic window.
function drawShortcuts()
  local on = UMMSettings:ShortcutsEnabled();
  for i = table.getn(shownPresets), 1, -1 do shownPresets[i] = nil; end
  if (on) then
    for i = 1, UMM_GOLD_PRESETS do
      local amount = UMMSettings:GoldPreset(i);
      if (amount) then table.insert(shownPresets, amount); end
    end
  end
  layout();
  for i = 1, PRESETS do
    local b, amount = presets[i], shownPresets[i];
    if (amount) then
      local row = math.floor((i - 1) / PRESET_ROW);
      M.Place(b, Page.frame, X + ((i - 1) % PRESET_ROW) * 93, ui.presetsY + row * 24, 90, 22);
      M.ButtonText(b, "+"..M.Gold(amount), C.gold);
      b:Show();
    else
      b:Hide();
    end
  end
  if (on) then
    UMMModernComposeLast:Show();
    UMMModernComposePresets:Show();
  else
    UMMModernComposeLast:Hide();
    UMMModernComposePresets:Hide();
  end
  drawSlots();
end

-- ### Sending ###

local function startSend(plan, form)
  if (M.Busy()) then
    UMMPrompt(UMM_ERROR_STILLSENDING);
    return;
  end
  sending = { parts = P.SplitBody(form.body), sentParts = {}, box = (not codOn) and M.GoldOf(UMMModernComposeMoney) or 0 };
  if (not UMMQueue:Run(plan.steps, { owner = Page })) then
    sending = nil;
    UMMPrompt(UMM_ERROR_STILLSENDING);
    return;
  end
  R.CloseCheck();
  drawSlots();
  R.DrawGold();
  drawPlan(plan, form);
end

local function refreshCounts()
  for _, item in ipairs(items) do
    local entry = itemOf(item.index);
    if (entry and UMMSameItem(entry.Link, entry.Name, item.link, item.name)) then item.count = entry.Count or item.count; end
  end
end

-- What Send does now, worked out from the form as it stands; nil with the reason in the status line.
local function readyPlan()
  local form = readForm();
  local plan = compute(form);
  drawPlan(plan, form);
  if (table.getn(plan.errors) > 0 or plan.mails == 0) then
    M.Status(plan.errors[1] or UMM_M_CO_EMPTY, C.bad);
    return nil;
  end
  return plan, form;
end

-- Send in the list over the window: gold on hand or in the inbox may have changed while it was open
local function sendChecked()
  local plan, form = readyPlan();
  if (plan) then startSend(plan, form); else R.CloseCheck(); end
end

local function send()
  if (sending or M.Busy()) then
    UMMPrompt(UMM_ERROR_STILLSENDING);
    return;
  end
  K.Close();
  refreshCounts();
  local plan, form = readyPlan();
  if (not plan) then return; end
  if (plan.mails > 1 or plan.goldMails > 0 or plan.takes > 0) then
    R.Check(plan, sendChecked);
  else
    startSend(plan, form);
  end
end

local function clearForm(keepTo)
  if (not keepTo) then M.SetEditText(UMMModernComposeTo, ""); end
  M.SetEditText(UMMModernComposeSubject, "");
  autoSubject, firstKind, subjectEmptied = nil, nil, false;
  M.SetEditText(UMMModernComposeBody, "");
  items = {};
  for k = table.getn(sums), 1, -1 do sums[k] = nil; end
  setCOD(false);
  drawShortcuts();
  drawCounter();
  drawWho();
  changed();
end

local function reset()
  if (sending) then return; end
  clearForm(not isEmpty(readForm()) or codOn);
end

-- Queue: one step ended. What went out leaves the form at once.
function Page.QueueStep(step, status)
  if (not sending or status ~= "ok" or step.kind ~= "mail") then return; end
  local src = step.src or {};
  if (src.kind == "item") then
    for k, item in ipairs(items) do
      if (item == step.item) then table.remove(items, k); break; end
    end
    if (src.text) then sending.sentParts[src.n] = true; end
    drawSlots();
  elseif (src.kind == "text") then
    sending.sentParts[src.n] = true;
  elseif (src.kind == "gold") then
    if (src.row == "box") then
      local left = sending.box - step.money;
      -- an amount typed in meanwhile is not this run's: it is left alone
      if (M.GoldOf(UMMModernComposeMoney) == sending.box) then
        clearMoney();
        if (left > 0) then setMoney(left); end
      end
      sending.box = left;
    else
      -- a sum kept with +: what went out comes off its tab; an empty one goes
      for k, sum in ipairs(sums) do
        if (sum == src.row) then
          sum.amount = sum.amount - step.money;
          if (sum.amount <= 0) then table.remove(sums, k); end
          drawShortcuts();
          break;
        end
      end
    end
    if (src.text) then sending.sentParts[1] = true; end
  end
end

-- Queue: the run ended. All sent: the form empties, To stays. Stopped: what is left stays.
function Page.QueueDone(steps, done)
  local run = sending;
  sending = nil;
  if (not run) then return; end
  if (done) then
    clearForm(true);
  else
    if (next(run.sentParts)) then
      local left = {};
      for k, part in ipairs(run.parts) do
        if (not run.sentParts[k]) then table.insert(left, part); end
      end
      M.SetEditText(UMMModernComposeBody, table.concat(left, "\n"));
    end
    drawSlots();
    drawCounter();
  end
  R.DrawGold();
  changed();
end

-- ### Names ###

function Page.Reply(to, subject)
  M.SetEditText(UMMModernComposeTo, to or "");
  M.SetEditText(UMMModernComposeSubject, subject or "");
  toChanged();
  UMMModernComposeBody:SetFocus();
end

-- A name clicked in chat.
function Page.UseName(name)
  K.Close();
  K.Put(UMMModernComposeTo, name);
  return true;
end

-- ### Building ###

local function label(text, y, w)
  local fs = M.Label(Page.frame, 12, C.dim, "LEFT");
  M.Place(fs, Page.frame, X, y, w, 22);
  fs:SetText(text);
  return fs;
end

local function buildMail()
  local f = Page.frame;
  label(UMM_M_CO_TO, 6, 52);
  -- a name chosen (from the list, Enter or Use last): next comes the gold, so the cursor goes there;
  -- Tab still goes on to Subject
  K.NameBox(UMMModernComposeTo, f, 62, 6, 172, 22, { nextBox = UMMModernComposeSubject, changed = toChanged,
    chosen = function() UMMModernComposeMoney:SetFocus(); end });
  K.ListButton(UMMModernComposePick, f, 238, 6, 24, 22, UMMModernComposeTo);
  K.LastButton(UMMModernComposeLast, f, 266, 6, 74, 22, UMMModernComposeTo);
  ui.who = M.Label(f, 11, C.dim, "LEFT");
  M.Place(ui.who, f, 346, 6, 124, 22);

  label(UMM_M_CO_SUBJECT, 34, 52);
  M.Edit(UMMModernComposeSubject, f, 62, 34, W + X - 62, 22, { hint = UMM_M_CO_SUBJECT_HINT, nextBox = UMMModernComposeBody,
    text = function(box)
      subjectEmptied = (box:GetText() or "") == "";
      changed();
    end });
  UMMModernComposeSubject.ummEnterKey = function() UMMModernComposeBody:SetFocus(); end;
  -- the subject filled in from an item or gold is selected on the way in, so typing replaces it
  UMMModernComposeSubject.ummFocus = function(box)
    if (autoSubject and (box:GetText() or "") == autoSubject) then M.SelectAll(box); end
  end;
  UMMModernComposeSubject.ummUnfocus = function(box)
    if (subjectEmptied) then subjectEmptied = false; changed(); end
  end;

  M.Edit(UMMModernComposeBody, f, X, 62, W, 128, { hint = UMM_M_CO_BODY_HINT, panel = true, text = function()
    drawCounter();
    changed();
  end });
  ui.itemsLabel = M.Label(f, 11, C.dim, "LEFT");
  ui.itemsLabel:SetText(UMM_M_CO_ITEMS);
  ui.counter = M.Label(f, 11, C.dim, "RIGHT");
end

local function buildItems()
  local f = Page.frame;
  for k = 1, SLOTS do
    local b = getglobal("UMMModernComposeSlot"..k);
    slots[k] = b;
    M.Button(b, f, X + (k - 1) * SLOT_GAP, 210, SLOT, SLOT, { style = "choice", click = function(btn)
      if (UMMCursorHasItem()) then
        addFromCursor(btn.ummSlot);
      elseif (not btn.ummCarry) then
        removeItem(btn.ummSlot);   -- a plain click; not the click that just dropped an item here
      end
      btn.ummCarry = false;
    end });
    b.ummSlot = k;
    dropTarget(b);
    b.ummIcon = M.Icon(b, "ARTWORK", SLOT - 6);
    M.Place(b.ummIcon, b, 3, 3, SLOT - 6, SLOT - 6);
    b.ummCount = M.Label(b, 11, C.text, "RIGHT");
    M.Place(b.ummCount, b, 2, SLOT - 16, SLOT - 5, 14);
    b.ummEnter = function(btn)
      local item = items[btn.ummSlot];
      if (not item or not GameTooltip) then return; end
      GameTooltip:SetOwner(btn, "ANCHOR_RIGHT", 0, 0);
      if (item.link and GameTooltip.SetHyperLink) then
        GameTooltip:SetHyperLink(item.link);
      else
        GameTooltip:SetText(item.name or "?");
      end
      GameTooltip:AddLine(UMM_M_CO_SLOT_TIP, 0.7, 0.8, 1);
      GameTooltip:Show();
      M.tipOwner = btn;
    end;
    b:Hide();
  end
  M.Button(UMMModernComposeAdd, f, X, 210, SLOT, SLOT, { icon = "Plus", iconSize = 18, style = "quiet",
    tip = { UMM_M_CO_ADD, UMM_M_CO_ADD_TIP }, click = function(btn)
      addFromCursor(table.getn(items) + 1);
      btn.ummCarry = false;
    end });
  UMMModernComposeAdd.ummSlot = nil;   -- past the last item: a new mail
  dropTarget(UMMModernComposeAdd);
end

local function buildMoney()
  local f = Page.frame;
  -- C.O.D. only ever changes by a click on it: typing an amount never ticks it
  M.Check(UMMModernComposeCOD, f, X, 256, 96, 22, { text = UMM_M_CO_COD, tip = { UMM_M_CO_COD, UMM_M_CO_COD_TIP },
    click = function()
      if (sending) then return; end
      setCOD(not codOn);
      UMMModernComposeMoney:SetFocus();
      changed();
    end });
  M.Edit(UMMModernComposeMoney, f, X + 100, 256, 130, 22, { gold = true, max = MONEY_MAX, hint = UMM_M_CO_GOLD_HINT, text = moneyTyped,
    tip = function()
      if (codOn) then return { UMM_M_CO_COD, UMM_M_CO_COD_TIP }; end
      return { UMM_M_CO_GOLD, UMM_M_CO_GOLD_TIP };
    end });
  -- getting the cursor selects the amount, so typing replaces it
  UMMModernComposeMoney.ummFocus = function(box)
    if ((box:GetText() or "") ~= "") then M.SelectAll(box); end
  end;
  M.Button(UMMModernComposeClear, f, X + 234, 256, 22, 22, { icon = "Broom", iconSize = 14, style = "quiet",
    tip = { UMM_M_CO_GOLD_CLEAR }, click = function()
      if (sending) then return; end
      clearMoney();
      changed();
    end });
  M.Button(UMMModernComposeAddSum, f, X + 260, 256, 22, 22, { icon = "Plus", iconSize = 12, style = "quiet",
    tip = { UMM_M_CO_ADDSUM, UMM_M_CO_ADDSUM_TIP }, click = addSum });
  for k = 1, SUMS do
    local b = getglobal("UMMModernComposeSum"..k);
    sumTabs[k] = b;
    M.Button(b, f, X, 282, 56, 22, { text = "", icon = "Minus", iconSize = 10, size = 12, selected = true,
      tip = function() return { string.format(UMM_M_CO_SUM_TAB_TIP, M.Gold(sums[k] and sums[k].amount or 0)) }; end,
      click = function() removeSum(k); end });
    b:Hide();
  end
  ui.presetsW = M.FitWidth(UMM_M_PS_OPEN, 110, 12, 14);
  M.Button(UMMModernComposePresets, f, X + W - ui.presetsW, 256, ui.presetsW, 22, { text = UMM_M_PS_OPEN, icon = "gear",
    iconSize = 14, size = 12, style = "quiet", tip = { UMM_M_PS_OPEN, UMM_M_PS_OPEN_TIP },
    click = function() UMMSettingsUI_Toggle(); end });
  for i = 1, PRESETS do
    local b = getglobal("UMMModernComposePreset"..i);
    presets[i] = b;
    M.Button(b, f, X, 282, 90, 22, { text = "", size = 12, style = "quiet",
      tip = function() return { string.format(codOn and UMM_M_CO_PRESET_COD or UMM_M_CO_PRESET_TIP, M.Gold(shownPresets[i])) }; end,
      click = function() usePreset(i); end, right = function() usePreset(i, true); end });
  end
  ui.sum = M.Label(f, 11, C.gold, "LEFT");

  ui.plan = M.Label(f, 12, C.text, "LEFT");
  M.Place(ui.plan, f, X, 349, W, 18);
  ui.note = M.Label(f, 11, C.dim, "LEFT");
  M.Place(ui.note, f, X, 367, W, 16);
  M.Button(UMMModernComposeReset, f, X, 394, 96, 24, { text = UMM_M_CO_RESET, icon = "Broom", iconSize = 14, size = 12,
    style = "quiet", tip = { UMM_M_CO_RESET, UMM_M_CO_RESET_TIP }, click = reset });
  M.Button(UMMModernComposeSend, f, X + W - 180, 394, 180, 24, { text = UMM_M_CO_SEND, icon = "Mail", iconSize = 16, size = 13,
    style = "save", click = send });
end

function Page.Build()
  buildMail();
  buildItems();
  buildMoney();
  setCOD(false);
  drawShortcuts();
end

-- ### Page hooks ###

function Page.Show()
  R.Show({ help = UMM_M_CO_STEPS_HELP });
  drawShortcuts();
  drawCounter();
  drawWho();
  checkItems();
  drawSlots();
  updatePlan();
  if (M.TextOf(UMMModernComposeTo) == "" and not sending) then UMMModernComposeTo:SetFocus(); end
end

function Page.Hide()
  R.Hide();
end

function Page.MoneyChanged()
  if (Page.frame:IsVisible()) then
    R.DrawGold();
    changed();
  end
end

Page.InboxUpdated = Page.MoneyChanged;

function Page.BagsChanged()
  if (table.getn(items) > 0) then M.Later(checkItems); end
end

function Page.HistoryChanged()
  if (Page.frame:IsVisible()) then drawWho(); end
end

function Page.Tick()
  if (not Page.frame:IsVisible()) then return; end
  -- an item picked up in the bags: the name list must not cover where it goes
  if (K.IsOpenFor(UMMModernComposeTo) and UMMCursorHasItem()) then K.Close(); end
  -- Send's state follows the queue and the inbox automation of other pages
  if (lastPlan) then
    M.Enable(UMMModernComposeSend, table.getn(lastPlan.errors) == 0 and lastPlan.mails > 0 and not sending and not M.Busy());
  end
end

function Page.Closed()
  sending = nil;
  -- C.O.D. is off whenever a mailbox opens: a price from last time does not wait in the box
  if (codOn) then setCOD(false); end
end

-- The "Mail shortcuts" or "Use gold from the inbox" setting, or a gold preset, changed.
function Page.ShortcutsChanged()
  drawShortcuts();
  if (Page.frame:IsVisible()) then
    R.DrawGold();
    changed();
  end
end
