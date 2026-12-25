-- Cherry's Kit: the Mass send page of the modern window. All six bag pages at once; click items to
-- mark them (Ctrl-click: every stack of that item), drag a box over them, click a category box under
-- the bags, or type part of a name and press Enter. Every marked item goes in its own mail to To.
-- With C.O.D. ticked, a list takes the place of the bags and asks a price for each kind of marked
-- item (by pheenix).
--
-- The bag grid is one mouse frame: the slot under the cursor is worked out from the cursor, so the
-- 180 slots are only textures, made the first time the page opens.

local M = UMMModern;
local C = M.C;
local P = M.Plan;
local K = M.Picker;
local BM = UMMBagManager;
local Prices = UMMModernMassPrices;
local Page = { frame = UMMModernMass };
M.pages.mass = Page;

M.Default("UMM_M_MS_SEARCH", "Mark by name, then Enter");
M.Default("UMM_M_MS_SEARCH_TIP", "Items whose name has these letters stay bright; Enter marks all of them. In the bags: a click marks an item or unmarks it, Ctrl-click every stack of it. A box dragged over items marks what is inside; started on a marked item, it unmarks.");
M.Default("UMM_M_MS_MARKED", "Marked");
M.Default("UMM_M_MS_UNMARK_TIP", "Click to unmark all of these.");
M.Default("UMM_M_MS_CAT_TIP", "Click to mark every item of this kind in your bags.");
M.Default("UMM_M_MS_CAT_TO", "Fills an empty To with %s (Recipient/Characters.lua).");
M.Default("UMM_M_MS_ALLCATS", "All categories");
M.Default("UMM_M_MS_ALLCATS_TIP", "Click to mark every item of all the kinds here.");
M.Default("UMM_M_MS_ALL", "All");
M.Default("UMM_M_MS_NONE", "Nothing marked. Click items, drag a box, or click a category under the bags.");
M.Default("UMM_M_MS_SUMMARY", "%d marked: %d mails to %s");
M.Default("UMM_M_MS_SUMMARY1", "%d marked: %d mail to %s");
M.Default("UMM_M_MS_SUMMARY_NOTO", "%d marked: enter a name in To.");
M.Default("UMM_M_MS_BOUND", "  (%d bound, left out)");
M.Default("UMM_M_MS_CLEAR", "Unmark all");
M.Default("UMM_M_MS_COD", "C.O.D.");
M.Default("UMM_M_MS_COD_TIP", "Ticked: a list asks a price for each kind of marked item. Each of its mails then asks that much gold before the receiver can take the item. An item without a price goes out without C.O.D.; Send asks before it does that.");
M.Default("UMM_M_MS_COD_TITLE", "C.O.D. prices");
M.Default("UMM_M_MS_COD_ALL_HINT", "price for all");
M.Default("UMM_M_MS_COD_ASSIGN", "Assign to all");
M.Default("UMM_M_MS_COD_ASSIGN_TIP", "Puts the price on the left on every marked item. An empty box takes the prices off.");
M.Default("UMM_M_MS_COD_BACK", "Bags");
M.Default("UMM_M_MS_COD_BACK_TIP", "Shows the bags again, to mark more items. The prices stay.");
M.Default("UMM_M_MS_COD_PRICES", "Prices");
M.Default("UMM_M_MS_COD_PRICES_TIP", "Shows the list with a C.O.D. price for each marked item.");
M.Default("UMM_M_MS_COD_EMPTY", "Nothing marked yet: go back to the bags and mark items.");
M.Default("UMM_M_MS_COD_ITEM", "Item");
M.Default("UMM_M_MS_COD_MAILS", "Mails");
M.Default("UMM_M_MS_COD_PRICE", "Price of each mail");
M.Default("UMM_M_MS_COD_ROW_HINT", "no C.O.D.");
M.Default("UMM_M_MS_COD_SUM", "C.O.D. on %d of them, %s gold in all.");
M.Default("UMM_M_MS_COD_NEED", "C.O.D. is ticked: enter at least one price.");
M.Default("UMM_M_MS_COD_FREE", "Without a price: %d");
M.Default("UMM_M_MS_COD_FREE_TEXT", "These go out without C.O.D., so the receiver gets them for nothing: %s");
M.Default("UMM_M_MS_COD_FREE_YES", "Send anyway");
M.Default("UMM_M_MS_SAFE", "Send safely %d");
M.Default("UMM_M_MS_FAST", "Send fast");
M.Default("UMM_M_MS_TOSET", "This category goes to %s (Recipient/Characters.lua).");

local CELL, STEP = 28, 30;
local BAG_W, BAG_H, BAG_GAP = 6 * STEP - 2, 5 * STEP - 2, 10;
-- Drawn like the game's bags: each bag on a rounded panel, each slot a rounded box. The pictures
-- (Textures/Modern/bagpanel and slot, from tools/build_umm_modern_assets.py) are made for these
-- sizes; their edge takes the tint and their inside a darker share of it.
local PANEL_PAD = 3;
local PANEL_TINT, SLOT_TINT = {0.08, 0.16, 0.20}, {0.20, 0.30, 0.38};
local GRID_X, GRID_Y = 8, 36;
local GRID_W, GRID_H = BAG_W * 3 + BAG_GAP * 2, BAG_H * 2 + BAG_GAP;
local LIST_ROWS, LIST_ROW = 14, 22;
local SIDE_X, SIDE_W = 572, 180;
local BOTTOM_Y = 398;
local PRICE_ROWS, PRICE_ROW, PRICE_Y = 14, 22, 46;

-- ### Categories ###
-- The 35 kinds UMMMassMarkCategory marks (Library/ItemDB.lua's GetTypeByID, in that order), then
-- all of them as box 36. Each box shows the game's own icon of a typical item of its kind
-- (GetObjImage), so Library/ItemDB.lua (550 KB) is still read only when a box is clicked. A client
-- without GetObjImage gets a picture from Interface/icons instead. Kinds whose items look alike
-- (T6 gear, recipes, pet eggs, Cenedril) also carry a short tag; pet egg tags take their element's
-- colour.
local CATS = 36;
local CAT_SIZE, CAT_STEP = 22, 24;
local CAT_Y = GRID_Y + GRID_H + 6;
local ELEMENT = {
  dark = {0.74, 0.58, 1.00}, earth = {0.86, 0.66, 0.36}, fire = {1.00, 0.48, 0.32}, light = {1.00, 0.92, 0.45},
  water = {0.42, 0.76, 1.00}, rune = {0.45, 0.95, 0.90}, wind = {0.56, 1.00, 0.56},
};
local CATEGORY = {
  { item = 520021, icon = "runes_stone01_01" },                     -- 1 runes (Power I)
  { item = 200854, icon = "rune_crystal_001" },                     -- 2 production runes (Purify Rune)
  { item = 202882, icon = "fusion_stone001" },                      -- 3 fusion stones
  { item = 202849, icon = "mana stone10" },                         -- 4 mana stones (tier 10)
  { item = 202939, icon = "item_mat_001" },                         -- 5 general materials (Life Crystal)
  { item = 200473, icon = "item_mat_002" },                         -- 6 raw materials (Apple)
  { item = 200084, icon = "item_food_010_001" },                    -- 7 foods and desserts (Roasted Meat)
  { item = 200154, icon = "item_potion_000_001" },                  -- 8 potions (Basic Healing Potion)
  { item = 224451, icon = "bag01", tag = "Bag" },                   -- 9 T6 bag stat items
  { item = 212635, tag = "Cln" },                                   -- 10 clean T6 items
  { item = 214843, tag = "!" },                                     -- 11 T6 items to check before sending
  { item = 210438, tag = "Abl" },                                   -- 12 T6 items with an ability
  { item = 550676, tag = "Alc" },                                   -- 13 alchemy recipes
  { item = 550432, tag = "Ck" },                                    -- 14 cooking recipes
  { item = 550483, tag = "Tl" },                                    -- 15 tailoring recipes
  { item = 550257, tag = "Cp" },                                    -- 16 carpentry recipes
  { item = 550579, tag = "Ar" },                                    -- 17 armorcrafting recipes
  { item = 550346, tag = "Bs" },                                    -- 18 blacksmithing recipes
  { item = 550952, tag = "+" },                                     -- 19 other recipes
  { item = 200234, icon = "item_ore_001" },                         -- 20 ores (Iron Ore)
  { item = 200293, icon = "item_lum_001" },                         -- 21 wood (Ash Wood)
  { item = 200333, icon = "item_her_001" },                         -- 22 herbs (Bitterleaf)
  { item = 770004, icon = "item_moncard" },                         -- 23 monster cards
  { item = 202916, icon = "guildwar_001" },                         -- 24 guild contributions (Guild Rune)
  { item = 204481, icon = "shop_goods/egg_01", tag = "Dk", color = ELEMENT.dark },    -- 25 pet eggs
  { item = 204476, icon = "shop_goods/egg_01", tag = "Ea", color = ELEMENT.earth },   -- 26
  { item = 204478, icon = "shop_goods/egg_01", tag = "Fi", color = ELEMENT.fire },    -- 27
  { item = 204480, icon = "shop_goods/egg_01", tag = "Li", color = ELEMENT.light },   -- 28
  { item = 204477, icon = "shop_goods/egg_01", tag = "Wa", color = ELEMENT.water },   -- 29
  { item = 204509, icon = "shop_goods/egg_01", tag = "Ru", color = ELEMENT.rune },    -- 30
  { item = 204479, icon = "shop_goods/egg_01", tag = "Wi", color = ELEMENT.wind },    -- 31
  { item = 209873, tag = "Dyn" },                                   -- 32 Cenedril: dynamic
  { item = 209875, tag = "Mys" },                                   -- 33 mystical
  { item = 209874, tag = "Std" },                                   -- 34 steadfast
  { item = 200016, icon = "quest_bag01" },                          -- 35 daily quest materials
};
local catButtons = {};

local built = false;
local cells = {};
local groups = {};
local markedOffset = 0;
local search = "";
local codOn = false;
local priceView = false;       -- the price list stands where the bags are
local priceRows = {};          -- marked items that can be sent, one row for each kind of stack
local prices = {};             -- row key -> C.O.D. price of each of its mails, until the mailbox closes
local priceOffset = 0;
local dirty = false;
local running = false;
local hoverIndex, hoverTime = nil, 0;
local selBox = nil;
local ui = {};
local sendCount, boundCount = 0, 0;
local TIP_SAFE = { UMM_MSI_BUTTON_SENDSAFE, UMM_MSI_TIP_SENDSAFE };

local function recipient()
  return M.TextOf(UMMModernMassTo);
end

-- Top left corner of bag slot i (1 to 180) in the grid: 6 bag pages, 3 across and 2 down, each
-- 6 slots wide and 5 high, like the classic window.
local function cellPos(i)
  local bag = math.floor((i - 1) / 30);
  local slot = (i - 1) - bag * 30;
  return (bag % 3) * (BAG_W + BAG_GAP) + (slot % 6) * STEP, math.floor(bag / 3) * (BAG_H + BAG_GAP) + math.floor(slot / 6) * STEP;
end

-- The bag slot at x, y in the grid, or nil between slots.
local function cellAt(x, y)
  if (not x or not y or x < 0 or y < 0 or x >= GRID_W or y >= GRID_H) then return nil; end
  local bx, by = math.floor(x / (BAG_W + BAG_GAP)), math.floor(y / (BAG_H + BAG_GAP));
  local lx, ly = x - bx * (BAG_W + BAG_GAP), y - by * (BAG_H + BAG_GAP);
  if (lx >= BAG_W or ly >= BAG_H) then return nil; end
  local sx, sy = math.floor(lx / STEP), math.floor(ly / STEP);
  if (lx - sx * STEP >= CELL or ly - sy * STEP >= CELL) then return nil; end
  return (by * 3 + bx) * 30 + sy * 6 + sx + 1;
end
Page.CellAt, Page.CellPos = cellAt, cellPos;

local function itemAt(i)
  local item = BM.ItemList[i];
  if (item and not item.Empty and item.Link) then return item; end
  return nil;
end

local function quality(item)
  if (item.ummQLink ~= item.Link) then
    item.ummQLink = item.Link;
    local r, g, b = UMMLinkColor(item.Link);
    if (r and not (r == 255 and g == 255 and b == 255)) then
      item.ummQ = { r / 255, g / 255, b / 255 };
    else
      item.ummQ = false;
    end
  end
  return item.ummQ;
end

local function matches(item)
  if (search == "") then return true; end
  if (item.ummLowerOf ~= item.Name) then
    item.ummLowerOf = item.Name;
    item.ummLower = string.lower(item.Name or "");
  end
  return string.find(item.ummLower, search, 1, true) ~= nil;
end

-- ### The grid ###

local function drawCell(i)
  local cell = cells[i];
  local item = itemAt(i);
  if (not item) then
    cell.icon:Hide();
    cell.quality:Hide();
    cell.mark:Hide();
    cell.count:SetText("");
    return;
  end
  cell.icon:SetTexture(item.Icon or "");
  cell.icon:SetAlpha(matches(item) and 1 or 0.25);
  cell.icon:Show();
  cell.count:SetText((item.Count or 1) > 1 and tostring(item.Count) or "");
  local q = quality(item);
  if (q) then
    M.SetColor(cell.quality, q, 0.9);
    cell.quality:Show();
  else
    cell.quality:Hide();
  end
  if (item.Marked == true) then
    M.SetColor(cell.mark, BM:IsBound(item) and C.bad or C.gold, 0.42);
    cell.mark:Show();
  else
    cell.mark:Hide();
  end
end

local function drawGrid()
  if (not built) then return; end
  BM:Ensure();
  for i = 1, 180 do drawCell(i); end
  dirty = false;
end

local function buildGrid()
  if (built) then return; end
  built = true;
  local g = UMMModernMassGrid;
  for bag = 0, 5 do
    local x, y = cellPos(bag * 30 + 1);
    M.Place(M.Texture(g, "BACKGROUND", "bagpanel", PANEL_TINT, 1), g, x - PANEL_PAD, y - PANEL_PAD,
      BAG_W + 2 * PANEL_PAD, BAG_H + 2 * PANEL_PAD);
  end
  for i = 1, 180 do
    local x, y = cellPos(i);
    local cell = {};
    cell.back = M.Texture(g, "BORDER", "slot", SLOT_TINT, 1);
    M.Place(cell.back, g, x, y, CELL, CELL);
    -- the icon stays inside the box's edge and round corners
    cell.icon = M.Icon(g, "ARTWORK", CELL - 4);
    M.Place(cell.icon, g, x + 2, y + 2, CELL - 4, CELL - 4);
    cell.quality = M.Texture(g, "ARTWORK", "white", C.line, 0.9);
    M.Place(cell.quality, g, x + 3, y + CELL - 4, CELL - 6, 2);
    cell.mark = M.Texture(g, "OVERLAY", "round-32-32", C.gold, 0.42);
    M.Place(cell.mark, g, x, y, CELL, CELL);
    cell.count = M.Label(g, 10, C.text, "RIGHT");
    M.Place(cell.count, g, x, y + CELL - 14, CELL - 3, 12);
    cells[i] = cell;
  end
  selBox = M.Texture(g, "OVERLAY", "white", M.STYLES.choice.edge, 0.3);
  M.Place(selBox, g, 0, 0, 1, 1);
  selBox:Hide();
end

-- ### Marked items, the summary and the buttons ###

local function buildGroups()
  for i = table.getn(groups), 1, -1 do groups[i] = nil; end
  local byName = {};
  local send, bound = 0, 0;
  BM:Ensure();
  for i = 1, 180 do
    local item = BM.ItemList[i];
    if (item and item.Marked == true and not item.Empty) then
      local isBound = BM:IsBound(item);
      if (isBound) then bound = bound + 1; else send = send + 1; end
      local key = item.Name or "?";
      local group = byName[key];
      if (not group) then
        group = { name = key, icon = item.Icon, stacks = 0, total = 0, bound = 0 };
        byName[key] = group;
        table.insert(groups, group);
      end
      group.stacks = group.stacks + 1;
      group.total = group.total + (item.Count or 1);
      if (isBound) then group.bound = group.bound + 1; end
    end
  end
  table.sort(groups, function(a, b) return a.name < b.name; end);
  sendCount, boundCount = send, bound;
end

-- The item in bag slot i that Send mails: marked and not bound, or nil.
local function toSend(i)
  local item = BM.ItemList[i];
  if (item and item.Marked == true and not item.Empty and not BM:IsBound(item)) then return item; end
  return nil;
end

-- Stacks of one item with the same count share a price: their mails hold the same.
local function priceKey(item)
  return (item.Link or item.Name or "?").."#"..(item.Count or 1);
end

local function buildPriceRows()
  if (not codOn) then return; end
  for i = table.getn(priceRows), 1, -1 do priceRows[i] = nil; end
  local byKey = {};
  for i = 1, 180 do
    local item = toSend(i);
    if (item) then
      local key = priceKey(item);
      local row = byKey[key];
      if (not row) then
        row = { key = key, item = item, name = P.ItemSubject({ name = item.Name, count = item.Count }), mails = 0 };
        byKey[key] = row;
        table.insert(priceRows, row);
      end
      row.mails = row.mails + 1;
    end
  end
  table.sort(priceRows, function(a, b)
    if (a.name ~= b.name) then return a.name < b.name; end
    return a.key < b.key;
  end);
end

-- Mails with a price and the gold they ask in all.
local function priceSum()
  local with, gold = 0, 0;
  for _, row in ipairs(priceRows) do
    if (prices[row.key]) then
      with, gold = with + row.mails, gold + row.mails * prices[row.key];
    end
  end
  return with, gold;
end

local function drawPrices()
  if (not priceView) then return; end
  local total = table.getn(priceRows);
  priceOffset = math.max(0, math.min(priceOffset, total - PRICE_ROWS));
  for i = 1, PRICE_ROWS do
    local line, row = ui.prices[i], priceRows[priceOffset + i];
    local box = line.box;
    if (row) then
      line.row.ummItem = row.item;
      line.icon:SetTexture(row.item.Icon or "");
      M.SetText(line.name, row.name, quality(row.item) or C.text);
      line.mails:SetText(tostring(row.mails));
      if (box.ummRowKey ~= row.key) then
        -- typing goes on in the line it started in, not in what moved there
        if (M.focus == box) then box:ClearFocus(); end
        box.ummRowKey = row.key;
      end
      if (M.focus ~= box) then M.SetGold(box, prices[row.key]); end
      line.row:Show();
      box:Show();
    else
      if (M.focus == box) then box:ClearFocus(); end
      box.ummRowKey = nil;
      line.row:Hide();
      box:Hide();
    end
  end
  ui.pricesMark:Set(priceOffset, PRICE_ROWS, total);
  ui.pricesEmpty:SetText(total == 0 and UMM_M_MS_COD_EMPTY or "");
end

local function drawMarked()
  local total = table.getn(groups);
  markedOffset = math.max(0, math.min(markedOffset, total - LIST_ROWS));
  for i = 1, LIST_ROWS do
    local row = getglobal("UMMModernMassMarkedRow"..i);
    local group = groups[markedOffset + i];
    row.ummGroup = group;
    if (group) then
      row.ummIcon:SetTexture(group.icon or "");
      M.SetText(row.ummName, group.name, group.bound > 0 and C.bad or C.text);
      row.ummCount:SetText((group.stacks > 1 and ("×"..group.stacks.."  ") or "")..group.total);
      row:Show();
    else
      row:Hide();
    end
  end
  ui.markedHead:SetText(UMM_M_MS_MARKED..(sendCount + boundCount > 0 and ("  "..(sendCount + boundCount)) or ""));
end

local function sendOK()
  local to = recipient();
  local player = UnitName("player");
  return sendCount > 0 and to ~= "" and not (player and string.lower(to) == string.lower(player))
    and not running and not M.Busy() and (not codOn or priceSum() > 0);
end

local function drawControls()
  local to = recipient();
  local text, rgb;
  if (sendCount + boundCount == 0) then
    text = UMM_M_MS_NONE;
  elseif (to == "") then
    text = string.format(UMM_M_MS_SUMMARY_NOTO, sendCount + boundCount);
  else
    text = UMMCount(sendCount, "UMM_M_MS_SUMMARY", sendCount + boundCount, sendCount, to);
  end
  if (boundCount > 0) then text = text..string.format(UMM_M_MS_BOUND, boundCount); end
  if (codOn and sendCount > 0) then
    local with, gold = priceSum();
    text = text.."\n"..(with > 0 and string.format(UMM_M_MS_COD_SUM, with, M.Gold(gold)) or UMM_M_MS_COD_NEED);
    rgb = with == 0 and C.warn or nil;
  end
  M.SetText(ui.summary, text, rgb or (sendCount > 0 and C.text or C.dim));
  local ok = sendOK();
  -- Send safely and Send fast side by side, whatever the number of mails (7.0.1-ck17)
  M.ButtonText(UMMModernMassSend, string.format(UMM_M_MS_SAFE, sendCount));
  M.Enable(UMMModernMassFast, ok);
  M.Enable(UMMModernMassSend, ok);
  M.Enable(UMMModernMassClear, sendCount + boundCount > 0 and not running);
  for i = 1, table.getn(catButtons) do M.Enable(catButtons[i], not running); end
end

-- The bags with their category boxes, or the price list in their place.
local function showView(asPrices)
  priceView = asPrices and true or false;
  if (priceView) then
    UMMModernMassHover:Hide();
    UMMModernMassGrid:Hide();
    Prices:Show();
    drawPrices();
  else
    if (M.focus and M.focus.ummRowKey) then M.focus:ClearFocus(); end
    Prices:Hide();
    UMMModernMassGrid:Show();
  end
  for i = 1, table.getn(catButtons) do
    if (priceView) then catButtons[i]:Hide(); else catButtons[i]:Show(); end
  end
  M.ButtonText(UMMModernMassView, priceView and UMM_M_MS_COD_BACK or UMM_M_MS_COD_PRICES);
end

-- C.O.D. is off until ticked. With something marked, ticking it goes on to the prices.
local function setCOD(on)
  codOn = on and true or false;
  M.SetCheck(UMMModernMassCOD, codOn);
  if (codOn) then UMMModernMassView:Show(); else UMMModernMassView:Hide(); end
  buildPriceRows();
  showView(codOn and sendCount > 0);
end

-- Use last follows the "Mail shortcuts" setting, like the classic window.
local function drawShortcuts()
  if (UMMSettings:ShortcutsEnabled()) then UMMModernMassLast:Show(); else UMMModernMassLast:Hide(); end
end

local function marksChanged()
  buildGroups();
  buildPriceRows();
  drawMarked();
  drawPrices();
  drawControls();
end

local function drawWho()
  M.SetText(ui.who, K.Who(recipient()));
end

-- ### Marking ###

local function warnBound(item)
  if (item and item.Marked == true and BM:IsBound(item)) then
    UMMPrompt("|r|cff"..UMMColor.Red..UMM_ERROR_CANTSENDBOUND);
  end
end

local function toggleMark(i)
  local item = itemAt(i);
  if (not item) then return; end
  item.Marked = not (item.Marked == true);
  warnBound(item);
  drawCell(i);
end

-- every stack of the clicked item; on a marked item, unmarks them all
local function toggleGroup(i)
  local clicked = itemAt(i);
  if (not clicked or not clicked.Name) then return; end
  local state = not (clicked.Marked == true);
  local anyBound = false;
  for j = 1, 180 do
    local item = itemAt(j);
    if (item and item.Name == clicked.Name) then
      item.Marked = state;
      if (state and BM:IsBound(item)) then anyBound = true; end
      drawCell(j);
    end
  end
  if (anyBound) then UMMPrompt("|r|cff"..UMMColor.Red..UMM_ERROR_CANTSENDBOUND); end
end

local function unmarkName(name)
  for j = 1, 180 do
    local item = itemAt(j);
    if (item and item.Name == name and item.Marked) then
      item.Marked = false;
      drawCell(j);
    end
  end
  marksChanged();
end

local function clearMarks()
  if (running) then return; end
  BM:ClearMarks();
  drawGrid();
  marksChanged();
end

local function markSearch()
  if (running or search == "") then return; end
  BM:Ensure();
  for i = 1, 180 do
    local item = itemAt(i);
    if (item and matches(item)) then item.Marked = true; end
  end
  drawGrid();
  marksChanged();
end

local function markCategory(id)
  if (running) then return; end
  local to = UMMMassMarkCategory(id);
  if (to and recipient() == "") then
    K.Put(UMMModernMassTo, to);
    M.Status(string.format(UMM_M_MS_TOSET, to), C.dim);
  end
  drawGrid();
  marksChanged();
end

-- Mouse down on the grid: a click (mouse up close by) marks one slot, a drag draws a box. The box marks
-- what is inside and leaves the rest as it is; started on a marked item it unmarks instead.
local function gridDown(g, key)
  if (running or (key and key ~= "LBUTTON" and key ~= "LeftButton")) then return; end
  local x, y = M.LocalCursor(g);
  if (not x) then return; end
  BM:Ensure();
  local ctrl = M.Held(IsCtrlKeyDown);
  local saved = {};
  for i = 1, 180 do
    local item = BM.ItemList[i];
    saved[i] = item ~= nil and item.Marked == true;
  end
  local start = cellAt(x, y);
  local mark = not (start and saved[start]);
  local active = false;
  M.HideTip(g);
  M.StartDrag(function()
    local cx, cy = M.LocalCursor(g);
    if (not cx) then return; end
    if (not active) then
      if ((cx - x) * (cx - x) + (cy - y) * (cy - y) < 16) then return; end
      active = true;
    end
    local l, t = math.max(0, math.min(x, cx)), math.max(0, math.min(y, cy));
    local r, b = math.min(GRID_W, math.max(x, cx)), math.min(GRID_H, math.max(y, cy));
    M.Place(selBox, g, l, t, math.max(1, r - l), math.max(1, b - t));
    selBox:Show();
    for i = 1, 180 do
      local item = itemAt(i);
      if (item) then
        local px, py = cellPos(i);
        local want = saved[i];
        if (px < r and px + CELL > l and py < b and py + CELL > t) then want = mark; end
        if ((item.Marked == true) ~= want) then
          item.Marked = want;
          drawCell(i);
        end
      end
    end
  end, function(cancelled)
    selBox:Hide();
    if (cancelled) then
      for i = 1, 180 do
        local item = BM.ItemList[i];
        if (item) then item.Marked = saved[i]; end
      end
      drawGrid();
    elseif (not active and start) then
      if (ctrl) then toggleGroup(start); else toggleMark(start); end
    end
    marksChanged();
  end);
end

local function hoverUpdate(f, elapsed)
  hoverTime = hoverTime + (elapsed or 0);
  if (hoverTime < 0.1) then return; end
  hoverTime = 0;
  if (M.Dragging()) then return; end
  local g = UMMModernMassGrid;
  local x, y = M.LocalCursor(g);
  local i = cellAt(x, y);
  if (i == hoverIndex) then return; end
  hoverIndex = i;
  local item = i and itemAt(i);
  if (item and GameTooltip) then
    GameTooltip:SetOwner(g, "ANCHOR_RIGHT", 0, 0);
    if (GameTooltip.SetHyperLink) then GameTooltip:SetHyperLink(item.Link); else GameTooltip:SetText(item.Name or "?"); end
    GameTooltip:Show();
    M.tipOwner = g;
  else
    M.HideTip(g);
  end
end

-- ### Sending ###

local function sendNow(mode)
  local to = recipient();
  local steps = {};
  for i = 1, 180 do
    local entry = toSend(i);
    if (entry) then
      local item = { index = entry.Index, link = entry.Link, name = entry.Name, count = entry.Count or 1, icon = entry.Icon };
      table.insert(steps, { kind = "mail", to = to, subject = P.ItemSubject(item), body = "", item = item,
        money = 0, cod = codOn and prices[priceKey(entry)] or 0, src = { kind = "mass" } });
    end
  end
  if (table.getn(steps) == 0) then return; end
  K.Close();
  if (M.focus) then M.focus:ClearFocus(); end
  running = true;
  if (not UMMQueue:Run(steps, { fast = mode == "fast", owner = Page })) then
    running = false;
    UMMPrompt(UMM_ERROR_STILLSENDING);
  end
  drawControls();
end

-- With C.O.D. ticked, items without a price are asked about: they would go out for nothing. A price
-- belongs to a stack's count, so a stack that changed in the bags has none: the bags are read fresh
-- before the question and after its answer, and what it did not name (asked: row key -> mails) is asked
-- about again.
local function send(mode, asked)
  if (running or M.Busy()) then
    UMMPrompt(UMM_ERROR_STILLSENDING);
    return;
  end
  BM:Load();
  marksChanged();
  if (not sendOK()) then   -- the marked items, or the stacks that had a price, are gone
    M.Status(sendCount > 0 and UMM_M_MS_COD_NEED or UMM_M_MS_NONE, C.warn);
    return;
  end
  local free, names, mails, unasked = {}, {}, 0, false;
  for _, row in ipairs(codOn and priceRows or {}) do
    if (not prices[row.key]) then
      free[row.key] = row.mails;
      mails = mails + row.mails;
      table.insert(names, row.name);
      if (row.mails > (asked and asked[row.key] or 0)) then unasked = true; end
    end
  end
  if (not unasked) then
    sendNow(mode);
    return;
  end
  local list = table.concat(names, ", ", 1, math.min(6, table.getn(names)))..(table.getn(names) > 6 and ", ..." or "");
  M.Ask(string.format(UMM_M_MS_COD_FREE, mails), string.format(UMM_M_MS_COD_FREE_TEXT, list), UMM_M_MS_COD_FREE_YES,
    function() send(mode, free); end);
end

function Page.QueueStep(step, status)
  if (status == "ok") then dirty = true; end
end

function Page.QueueDone()
  running = false;
  dirty = true;
  drawGrid();
  marksChanged();
  if (priceView and sendCount == 0) then showView(false); end
end

-- ### Building ###

local function markedWheel(_, delta)
  markedOffset = markedOffset + (delta > 0 and -2 or 2);
  drawMarked();
end

local function buildTop()
  local f = Page.frame;
  local toLabel = M.Label(f, 12, C.dim, "LEFT");
  M.Place(toLabel, f, 8, 6, 52, 22);
  toLabel:SetText(UMM_M_CO_TO);
  K.NameBox(UMMModernMassTo, f, 62, 6, 172, 22, { changed = function() drawWho(); drawControls(); end,
    chosen = function(box) box:ClearFocus(); end });
  K.ListButton(UMMModernMassPick, f, 238, 6, 24, 22, UMMModernMassTo);
  K.LastButton(UMMModernMassLast, f, 266, 6, 74, 22, UMMModernMassTo);
  ui.who = M.Label(f, 11, C.dim, "LEFT");
  M.Place(ui.who, f, 346, 6, 216, 22);

  M.Edit(UMMModernMassSearch, f, SIDE_X + 4, 6, SIDE_W - 8, 22, { hint = UMM_M_MS_SEARCH, tip = { UMM_M_MS_SEARCH, UMM_M_MS_SEARCH_TIP },
    text = function(box)
      search = string.lower(M.TextOf(box));
      drawGrid();
    end });
  UMMModernMassSearch.ummEnterKey = function(box) markSearch(); box:ClearFocus(); end;
  UMMModernMassSearch.ummEsc = function(box) box:SetText(""); end;
end

local function buildSide()
  local f = Page.frame;
  ui.markedHead = M.Label(f, 11, C.dim, "LEFT");
  M.Place(ui.markedHead, f, SIDE_X + 2, 34, SIDE_W, 14);
  local marked = UMMModernMassMarked;
  M.Hit(marked, f, SIDE_X, 50, SIDE_W, LIST_ROWS * LIST_ROW);
  marked.ummWheel = markedWheel;
  for i = 1, LIST_ROWS do
    local row = getglobal("UMMModernMassMarkedRow"..i);
    M.Button(row, marked, 0, (i - 1) * LIST_ROW, SIDE_W, LIST_ROW - 1, { style = "row",
      tip = { UMM_M_MS_MARKED, UMM_M_MS_UNMARK_TIP },
      click = function(b) if (b.ummGroup and not running) then unmarkName(b.ummGroup.name); end end });
    row.umm.rowAlpha = 0.25;
    row.ummWheel = marked.ummWheel;
    row.ummIcon = M.Icon(row, "ARTWORK", 16);
    M.Place(row.ummIcon, row, 3, 3, 16, 16);
    row.ummName = M.Label(row, 11, C.text, "LEFT");
    M.Place(row.ummName, row, 24, 0, 100, LIST_ROW - 1);
    row.ummCount = M.Label(row, 11, C.dim, "RIGHT");
    M.Place(row.ummCount, row, 120, 0, SIDE_W - 124, LIST_ROW - 1);
    row:Hide();
  end
  -- what Send would do, beside the Send button: up to four lines
  ui.summary = M.Label(f, 12, C.text, "LEFT");
  M.Place(ui.summary, f, SIDE_X + 2, 50 + LIST_ROWS * LIST_ROW + 6, SIDE_W - 4, 54);
end

-- Name and help for category box b; the name set for that kind in Recipient/Characters.lua too.
local function catTip(b)
  local id = b.ummCat;
  local tip;
  if (id == CATS) then
    tip = { UMM_M_MS_ALLCATS, UMM_M_MS_ALLCATS_TIP };
  else
    tip = { getglobal("UMM_MSI_MARK_TOOLTIP"..id) or tostring(id), UMM_M_MS_CAT_TIP };
  end
  local to = getglobal("UMM_MSI_RECIPE_SEND_TO"..id);
  if (to and to ~= "") then table.insert(tip, string.format(UMM_M_MS_CAT_TO, to)); end
  return tip;
end

-- The picture of category c: the game's icon of its item, else one from Interface/icons.
local function catIcon(c)
  local path;
  if (type(GetObjImage) == "function") then
    local ok, found = pcall(GetObjImage, c.item);
    if (ok and type(found) == "string" and found ~= "") then path = found; end
  end
  return path or ("Interface/icons/"..(c.icon or "icon-default"));
end

-- The category boxes: 2 rows of 18 under the bags, each centred under a column of bag slots.
local function buildCats()
  local f = Page.frame;
  local inset = math.floor((CELL - CAT_SIZE) / 2);
  for id = 1, CATS do
    local b = getglobal("UMMModernMassCat"..id);
    local col, row = (id - 1) % 18, math.floor((id - 1) / 18);
    local x = GRID_X + math.floor(col / 6) * (BAG_W + BAG_GAP) + (col % 6) * STEP + inset;
    local c = CATEGORY[id];
    M.Button(b, f, x, CAT_Y + row * CAT_STEP, CAT_SIZE, CAT_SIZE, { style = "quiet", tip = catTip,
      text = (id == CATS) and UMM_M_MS_ALL or nil, size = 10,
      click = function(button) markCategory(button.ummCat); end });
    b.ummCat = id;
    if (c) then
      local icon = M.Icon(b, "ARTWORK", CAT_SIZE - 4);
      M.Place(icon, b, 2, 2, CAT_SIZE - 4, CAT_SIZE - 4);
      icon:SetTexture(catIcon(c));
      b.umm.icon = icon;   -- dims with the button while a send runs
      if (c.tag) then
        M.Default("UMM_M_MS_TAG"..id, c.tag);
        local shade = M.Texture(b, "OVERLAY", "white", C.bg, 0.72);
        M.Place(shade, b, 2, CAT_SIZE - 11, CAT_SIZE - 4, 9);
        local tag = M.Label(b, 9, c.color or C.text, "CENTER", "OVERLAY");
        M.Place(tag, b, 1, CAT_SIZE - 12, CAT_SIZE - 2, 11);
        tag:SetText(getglobal("UMM_M_MS_TAG"..id));
        b.ummTag = tag;
      end
    end
    catButtons[id] = b;
  end
end

-- The price list: a line for each kind of marked stack, one price box each, and a price for all.
local function buildPrices()
  local w = GRID_W;
  M.Hit(Prices, Page.frame, GRID_X, GRID_Y, w, BOTTOM_Y - 6 - GRID_Y);
  M.Panel(Prices, 0, 0, w, BOTTOM_Y - 6 - GRID_Y, C.panel, M.STYLES.quiet.edge, 0.95);
  local function text(x, y, width, h, size, rgb, how, value)
    local fs = M.Label(Prices, size, rgb, how);
    M.Place(fs, Prices, x, y, width, h);
    fs:SetText(value);
    return fs;
  end
  text(10, 5, 200, 22, 13, C.head, "LEFT", UMM_M_MS_COD_TITLE);
  local assignW = M.FitWidth(UMM_M_MS_COD_ASSIGN, 0, 12);
  M.Button(UMMModernMassPriceAssign, Prices, w - 8 - assignW, 5, assignW, 22, { text = UMM_M_MS_COD_ASSIGN, size = 12,
    tip = { UMM_M_MS_COD_ASSIGN, UMM_M_MS_COD_ASSIGN_TIP }, click = function()
      if (running) then return; end
      if (M.focus) then M.focus:ClearFocus(); end
      local amount = M.GoldOf(UMMModernMassPriceAll);
      for _, row in ipairs(priceRows) do prices[row.key] = amount; end
      drawPrices();
      drawControls();
    end });
  M.Edit(UMMModernMassPriceAll, Prices, w - 13 - assignW - 124, 5, 124, 22, { gold = true, hint = UMM_M_MS_COD_ALL_HINT,
    tip = { UMM_M_MS_COD_ASSIGN, UMM_M_MS_COD_ASSIGN_TIP } });
  UMMModernMassPriceAll.ummEnterKey = function() UMMModernMassPriceAssign.ummClick(); end;
  text(32, 31, 280, 13, 10, C.dim, "LEFT", UMM_M_MS_COD_ITEM);
  text(326, 31, 80, 13, 10, C.dim, "RIGHT", UMM_M_MS_COD_MAILS);
  text(427, 31, 120, 13, 10, C.dim, "LEFT", UMM_M_MS_COD_PRICE);

  local function wheel(_, delta)
    priceOffset = priceOffset + (delta > 0 and -2 or 2);
    drawPrices();
  end
  Prices.ummWheel = wheel;
  ui.prices = {};
  for i = 1, PRICE_ROWS do
    local row, box = getglobal("UMMModernMassPriceRow"..i), getglobal("UMMModernMassPrice"..i);
    local y = PRICE_Y + (i - 1) * PRICE_ROW;
    M.Button(row, Prices, 6, y, 404, PRICE_ROW - 2, { style = "row" });
    row.ummWheel = wheel;
    row.ummEnter = function(b)
      if (not b.ummItem or not GameTooltip) then return; end
      GameTooltip:SetOwner(b, "ANCHOR_RIGHT", 0, 0);
      if (b.ummItem.Link and GameTooltip.SetHyperLink) then
        GameTooltip:SetHyperLink(b.ummItem.Link);
      else
        GameTooltip:SetText(b.ummItem.Name or "?");
      end
      GameTooltip:Show();
      M.tipOwner = b;
    end;
    local line = { row = row, box = box, icon = M.Icon(row, "ARTWORK", 16), name = M.Label(row, 12, C.text, "LEFT"),
                   mails = M.Label(row, 12, C.dim, "RIGHT") };
    M.Place(line.icon, row, 4, 2, 16, 16);
    M.Place(line.name, row, 26, 0, 300, PRICE_ROW - 2);
    M.Place(line.mails, row, 340, 0, 60, PRICE_ROW - 2);
    M.Edit(box, Prices, 420, y, 116, PRICE_ROW - 2, { gold = true, hint = UMM_M_MS_COD_ROW_HINT, text = function(b)
      if (b.ummRowKey) then prices[b.ummRowKey] = M.GoldOf(b); end
      drawControls();
    end, nextBox = function()
      if (i == PRICE_ROWS and priceOffset + i < table.getn(priceRows)) then
        priceOffset = priceOffset + 1;
        drawPrices();
        return box;
      end
      local below = ui.prices[i + 1];
      return below and below.box.ummRowKey and below.box or nil;
    end });
    box.ummEnterKey = M.EDIT.tab;
    box.ummFocus = function(b)
      if ((b:GetText() or "") ~= "") then M.SelectAll(b); end
    end;
    ui.prices[i] = line;
  end
  ui.pricesMark = M.ScrollMark(Prices, w - 8, PRICE_Y, PRICE_ROWS * PRICE_ROW - 2);
  ui.pricesEmpty = text(20, 150, w - 40, 30, 12, C.dim, "CENTER", "");
  Prices:Hide();
end

local function buildBottom()
  local f = Page.frame;
  local y, h, gap = BOTTOM_Y, 24, 4;
  local x = GRID_X;
  local w = M.FitWidth(UMM_M_MS_CLEAR, 0, 12, 14);
  M.Button(UMMModernMassClear, f, x, y, w, h, { text = UMM_M_MS_CLEAR, icon = "Broom", iconSize = 14, size = 12,
    style = "quiet", click = clearMarks });
  x = x + w + gap;
  w = M.FitWidth(UMM_M_MS_COD, 80, 12, 14);
  M.Check(UMMModernMassCOD, f, x, y, w, h, { text = UMM_M_MS_COD, tip = { UMM_M_MS_COD, UMM_M_MS_COD_TIP }, click = function()
    if (running) then return; end
    setCOD(not codOn);
    drawControls();
  end });
  x = x + w + gap;
  w = math.max(M.FitWidth(UMM_M_MS_COD_BACK, 0, 12), M.FitWidth(UMM_M_MS_COD_PRICES, 0, 12));
  M.Button(UMMModernMassView, f, x, y, w, h, { text = UMM_M_MS_COD_PRICES, size = 12, style = "choice",
    tip = function()
      if (priceView) then return { UMM_M_MS_COD_BACK, UMM_M_MS_COD_BACK_TIP }; end
      return { UMM_M_MS_COD_PRICES, UMM_M_MS_COD_PRICES_TIP };
    end, click = function() showView(not priceView); end });
  UMMModernMassView:Hide();
  -- the two Send buttons end where the bags do
  x = GRID_X + GRID_W;
  w = M.FitWidth(string.format(UMM_M_MS_SAFE, 180), 0, 12, 16);
  M.Button(UMMModernMassSend, f, x - w, y, w, h, { text = string.format(UMM_M_MS_SAFE, 0), icon = "Mail", iconSize = 16, size = 12, style = "save",
    tip = TIP_SAFE, click = function() send("safe"); end });
  x = x - w - gap;
  w = M.FitWidth(UMM_M_MS_FAST, 0, 12, 14);
  M.Button(UMMModernMassFast, f, x - w, y, w, h, { text = UMM_M_MS_FAST, icon = "Run", iconSize = 14, size = 12, style = "action",
    tip = { UMM_MSI_BUTTON_SENDFAST, UMM_MSI_TIP_SENDFAST }, click = function() send("fast"); end });
end

function Page.Build()
  local g = UMMModernMassGrid;
  M.Hit(g, Page.frame, GRID_X, GRID_Y, GRID_W, GRID_H);
  g.ummDown = gridDown;
  g.ummUp = function() if (M.Dragging()) then M.StopDrag(); end end;
  g.ummEnter = function() hoverIndex, hoverTime = nil, 1; UMMModernMassHover:Show(); end;
  g.ummLeave = function()
    UMMModernMassHover:Hide();
    hoverIndex = nil;
    M.HideTip(UMMModernMassGrid);
  end;
  UMMModernMassHover.ummOn = { update = hoverUpdate };
  buildTop();
  buildSide();
  buildCats();
  buildPrices();
  buildBottom();
end

-- ### Page hooks ###

function Page.Show()
  buildGrid();   -- the 180 slots are made the first time the page opens
  drawShortcuts();
  drawGrid();
  drawWho();
  marksChanged();
end

function Page.Hide()
  UMMModernMassHover:Hide();
end

function Page.BagsChanged()
  dirty = true;
end

function Page.Tick()
  -- bag changes come in bursts (one per mail sent): the grid is drawn again at most 4 times a second
  if (dirty and built and Page.frame:IsVisible() and not M.Dragging()) then
    drawGrid();
    marksChanged();
  end
end

function Page.UseName(name)
  K.Close();
  K.Put(UMMModernMassTo, name);
  return true;
end

function Page.Closed()
  running = false;
  UMMModernMassHover:Hide();
  for key in pairs(prices) do prices[key] = nil; end
  M.SetEditText(UMMModernMassPriceAll, "");
  if (codOn) then setCOD(false); end
end

function Page.ShortcutsChanged()
  drawShortcuts();
end
