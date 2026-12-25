-- Cherry's Kit: the modern mail window of Ultimate Mail Mod: the window itself, its tabs, title bar,
-- status line and the question it can ask. Loaded the first time a mailbox opens (Modern/Loader.lua),
-- after Modern/Skin.lua, which holds the colours, buttons and text boxes every page is made of.

local M = UMMModern;
local C = M.C;
local STYLES = M.STYLES;

M.Default("UMM_M_TAB_INBOX", "Inbox");
M.Default("UMM_M_TAB_COMPOSE", "Compose");
M.Default("UMM_M_TAB_GOLD", "Gold mail");
M.Default("UMM_M_TAB_MASS", "Mass send");
M.Default("UMM_M_TAB_ACTIVITY", "Activity");
M.Default("UMM_M_ONHAND", "Gold on this character");
M.Default("UMM_M_SETTINGS", "Settings (/umm)");
M.Default("UMM_M_SETTINGS_TIP", "Pacing, sounds, gold presets, and the switch back to the classic mail window.");
M.Default("UMM_M_CLOSE", "Close the mailbox");
M.Default("UMM_M_STOP", "Stop");
M.Default("UMM_M_STOP_TIP", "Stops after the mail that is on its way. What was not sent stays as it is.");
M.Default("UMM_M_READY", "Ready.");
M.Default("UMM_M_INBOX_TIP", "Click to load the inbox again: mail that came while the mailbox was open shows up.");
M.Default("UMM_M_INBOX_WALK", "New mail came while the mailbox was open. Close the mailbox and click it again to see it.");
M.Default("UMM_M_INBOX_NEWMAIL", "New mail came in. Click Inbox to load it.");
M.Default("UMM_M_INBOX_BUSY", "New mail loads once the mail on its way is done: click Inbox then.");
M.Default("UMM_M_DRAG_TIP", "Drag to move the window.");
M.Default("UMM_M_NO", "No");
M.Default("UMM_MODERN_FAILED", "the modern mail window could not load (%s). The classic window opens instead; /umm ui classic keeps it.");

M.W, M.H = 760, 500;

-- ### The window ###

M.pages = {};
M.order = { "inbox", "compose", "gold", "mass", "activity" };
local TAB_ICONS = { inbox = "inbox", compose = "compose", gold = "caps", mass = "mass", activity = "activity" };
local TAB_TEXT = { inbox = "UMM_M_TAB_INBOX", compose = "UMM_M_TAB_COMPOSE", gold = "UMM_M_TAB_GOLD",
  mass = "UMM_M_TAB_MASS", activity = "UMM_M_TAB_ACTIVITY" };
local TAB_X, TAB_GAP = 8, 4;

local function savedPos()
  local pos = UMMSettings:Get("ModernPos");
  if (type(pos) == "table" and type(pos.x) == "number" and type(pos.y) == "number") then return pos.x, pos.y; end
end

-- The window's scale: the setting times M.BASE_SCALE.
function M.Scale()
  return M.BASE_SCALE * ((UMMWindowScale and UMMWindowScale()) or 1);
end

-- Puts the window's top left corner at x, y of the screen (nil: where it was saved, else centred near
-- the top), at the scale of the setting.
function M.PlaceWindow(x, y)
  local scale = M.Scale();
  if (not x) then x, y = savedPos(); end
  if (not x) then y = math.min(90, math.floor(((UIParent:GetHeight() or 768) - M.H * scale) / 2)); end
  M.x, M.y = M.PutWindow(UMMModernFrame, x, y, M.W, M.H, scale);
end

-- The scale setting changed: the window keeps its top left corner.
function M.ApplyScale()
  if (UMMModernFrame:IsVisible()) then
    M.PlaceWindow(M.x, M.y);
    M.HideTip();
  end
end

function M.Status(text, rgb)
  M.status:SetText(text or "");
  M.SetColor(M.status, rgb or C.dim);
end

-- done of total as a bar in the status line; total 0 hides it.
function M.Progress(done, total)
  local bar = M.progress;
  if (not total or total <= 0) then
    bar.back:Hide(); bar.fill:Hide();
    return;
  end
  bar.back:Show(); bar.fill:Show();
  local w = math.max(1, math.floor(bar.width * math.min(1, done / total)));
  bar.fill:SetWidth(w);
end

function M.Busy()
  return (UMMQueue and UMMQueue:Busy()) or UMMMailManager:IsAutomating() or UMMMailComposer:Busy();
end

-- Stop is shown while mail goes out or the inbox is being taken from.
function M.RefreshStop()
  local busy = (UMMQueue and UMMQueue:Busy()) or UMMMailManager:IsAutomating();
  if (busy) then UMMModernStop:Show(); else UMMModernStop:Hide(); end
end

-- ### A question over the window ###

local asking = nil;

-- Asks before something that can't be taken back: what it is, what it means, the yes button's text and
-- what yes does. Another page, another question and closing the window mean no.
function M.Ask(title, text, yes, onYes)
  if (M.focus) then M.focus:ClearFocus(); end
  M.Picker.Close();
  M.HideTip();
  asking = onYes;
  M.ask.title:SetText(title);
  M.ask.text:SetText(text or "");
  M.ButtonText(UMMModernAskYes, yes);
  UMMModernAsk:Show();
end

function M.EndAsk(yes)
  local fn = asking;
  asking = nil;
  UMMModernAsk:Hide();
  if (yes == true and fn) then fn(); end
end

local function buildAsk()
  local a = UMMModernAsk;
  local w, h = M.W - 2, M.H - 28 - 38;
  M.Hit(a, UMMModernFrame, 1, 38, w, h);
  M.Panel(a, 0, 0, w, h, C.bg, false, 0.8);
  local bw, bh = 420, 148;
  local x, y = math.floor((w - bw) / 2), 120;
  M.Panel(a, x, y, bw, bh, C.bar, STYLES.action.edge, 1);
  M.ask = { title = M.Label(a, 14, C.head, "LEFT"), text = M.Label(a, 12, C.text, "LEFT") };
  M.Place(M.ask.title, a, x + 14, y + 10, bw - 28, 22);
  M.Place(M.ask.text, a, x + 14, y + 36, bw - 28, 62);
  M.Button(UMMModernAskNo, a, x + 14, y + bh - 36, 110, 24, { text = UMM_M_NO, size = 12, style = "quiet",
    click = function() M.EndAsk(false); end });
  M.Button(UMMModernAskYes, a, x + bw - 194, y + bh - 36, 180, 24, { text = "?", size = 13, style = "danger",
    click = function() M.EndAsk(true); end });
  a:Hide();
end

function M.ShowPage(name)
  if (not M.pages[name]) then name = "inbox"; end
  M.Picker.Close();
  M.EndAsk(false);
  M.Review.CloseCheck();
  -- typing must not go on into a box of a page that is no longer shown
  if (M.focus and M.page ~= name) then M.focus:ClearFocus(); end
  M.page = name;
  for i, key in ipairs(M.order) do
    local page = M.pages[key];
    M.Select(getglobal("UMMModernTab"..i), key == name);
    if (key ~= name and page.frame:IsVisible()) then
      page.frame:Hide();
      if (page.Hide) then page.Hide(); end
    end
  end
  local page = M.pages[name];
  page.frame:Show();
  if (page.Show) then page.Show(); end
end

function M.TabText(name, text)
  for i, key in ipairs(M.order) do
    if (key == name) then M.ButtonText(getglobal("UMMModernTab"..i), text); end
  end
end

function M.MoneyChanged()
  if (not M.gold) then return; end
  M.gold:SetText(M.Gold(M.OnHand()));
  for _, key in ipairs(M.order) do
    local page = M.pages[key];
    if (page.MoneyChanged) then page.MoneyChanged(); end
  end
end

local function buildFrame()
  local f = UMMModernFrame;
  M.Size(f, M.W, M.H);
  f.ummOn = { show = function() M.Shown(); end, hide = function() M.Hidden(); end,
    down = function() if (M.OnDown) then M.OnDown(f); end end };
  -- body, title bar, status line (opaque: name plates in the world must not show through)
  M.Panel(f, 0, 0, M.W, M.H, C.bg, STYLES.quiet.edge, 1);
  M.Panel(f, 1, 1, M.W - 2, 36, C.bar, false);
  M.Line(f, 1, 37, M.W - 2, 1, C.line, 0.8);
  M.Panel(f, 1, M.H - 27, M.W - 2, 26, C.bar, false);
  M.Line(f, 1, M.H - 28, M.W - 2, 1, C.line, 0.5);

  M.Hit(UMMModernTitle, f, 0, 0, M.W - 64, 37);
  M.DragBar(UMMModernTitle, function() return M.x or 0, M.y or 0; end, M.PlaceWindow, function(cancelled)
    if (not cancelled) then UMMSettings:Set("ModernPos", { x = M.x, y = M.y }); end
  end);
  UMMModernMover.ummOn = { update = M.UpdateDrag };
  M.AddLater(UMMModernLater);

  -- the tabs from the left edge, each as wide as its text (the inbox says how many mails it holds),
  -- then the gold on hand; the drag area is what the bar has left
  local x = TAB_X;
  for i, key in ipairs(M.order) do
    local text = getglobal(TAB_TEXT[key]);
    local w = M.FitWidth(key == "inbox" and text.."  000" or text, 84, 13, 16);
    M.Button(getglobal("UMMModernTab"..i), f, x, 6, w, 26, {
      text = text, icon = TAB_ICONS[key], iconSize = 16, size = 13,
      click = function()
        if (key == "inbox") then M.ReloadInbox(); end
        M.ShowPage(key);
      end,
      tip = key == "inbox" and { UMM_M_TAB_INBOX, UMM_M_INBOX_TIP } or nil,
    });
    x = x + w + TAB_GAP;
  end

  local goldX = x + 8;
  local coin = M.Texture(f, "ARTWORK", "Gold");
  M.Place(coin, f, goldX, 10, 18, 18);
  M.gold = M.Label(f, 13, C.gold, "LEFT");
  M.Place(M.gold, f, goldX + 22, 2, math.max(80, M.W - 66 - goldX - 22), 34);
  UMMModernTitle.ummTip = { UMM_M_ONHAND, UMM_M_DRAG_TIP };

  M.Button(UMMModernGear, f, M.W - 60, 8, 24, 22, { icon = "gear", iconSize = 16, style = "quiet",
    tip = { UMM_M_SETTINGS, UMM_M_SETTINGS_TIP }, click = function() UMMSettingsUI_Toggle(); end });
  M.Button(UMMModernClose, f, M.W - 32, 8, 24, 22, { icon = "Close", iconSize = 14, style = "danger",
    tip = { UMM_M_CLOSE }, click = function() UMMModernFrame:Hide(); end });

  M.status = M.Label(f, 12, C.dim, "LEFT");
  M.Place(M.status, f, 12, M.H - 26, 520, 24);
  M.progress = { width = 120 };
  M.progress.back = M.Texture(f, "ARTWORK", "white", C.panel, 1);
  M.Place(M.progress.back, f, 540, M.H - 17, 120, 6);
  M.progress.fill = M.Texture(f, "OVERLAY", "white", C.good, 0.9);
  M.Place(M.progress.fill, f, 540, M.H - 17, 1, 6);
  M.Progress(0, 0);
  M.Button(UMMModernStop, f, M.W - 86, M.H - 24, 76, 20, { text = UMM_M_STOP, style = "danger", icon = "Close",
    iconSize = 12, size = 12, tip = { UMM_M_STOP, UMM_M_STOP_TIP }, click = function() M.StopAll(); end });
  UMMModernStop:Hide();
  buildAsk();
end

-- The content area of every page: below the title bar, above the status line.
M.TOP, M.BOTTOM = 44, M.H - 32;

function M.Build()
  buildFrame();
  for i, key in ipairs(M.order) do
    local page = M.pages[key];
    page.frame:ClearAllAnchors();
    page.frame:SetAnchor("TOPLEFT", "TOPLEFT", "UMMModernFrame", 0, M.TOP);
    M.Size(page.frame, M.W, M.BOTTOM - M.TOP);
    page.frame:Hide();
    page.Build();
  end
  M.Review.Build();
  M.Picker.Build();
end

function M.Open()
  UMMMailView = M.View;
  if (UMMModernFrame:IsVisible()) then
    -- the mailbox opened again under the open window (the Inbox tab loading the list anew):
    -- the game's own mail frame stays off screen
    MailFrame:ClearAllAnchors();
    MailFrame:SetAnchor("TOPRIGHT", "TOPLEFT", "UIParent", 0, 110);
    return true;
  end
  M.PlaceWindow();
  UMMModernFrame:Show();
  return true;
end

-- The Inbox tab: load the list again where the game allows it (UltimateMailMod.lua UMMInboxReload).
function M.ReloadInbox()
  if (type(UMMInboxReload) ~= "function") then return; end
  local result = UMMInboxReload();
  if (result == "reloaded") then
    M.Status(UMM_INBOX_LOADING, C.dim);
  elseif (result == "walk") then
    M.Status(UMM_M_INBOX_WALK, C.warn);
  elseif (result == "busy") then
    if (UMMInboxNewMailWaiting()) then M.Status(UMM_M_INBOX_BUSY, C.warn); end
  elseif (M.pages.inbox.Refresh) then
    M.pages.inbox.Refresh();
  end
end

-- "You have new mail" with the window open: say how to see it.
function M.NewMailWaiting()
  if (not UMMModernFrame:IsVisible() or M.Busy() or UMMMailManager:IsAutomating()) then return; end
  if (UMMInboxRemote()) then
    M.Status(UMM_M_INBOX_NEWMAIL, C.good);
  else
    M.Status(UMM_M_INBOX_WALK, C.warn);
  end
end

function M.StopAll()
  if (UMMQueue and UMMQueue:Busy()) then
    UMMQueue:Stop();
  elseif (UMMMailManager:IsAutomating()) then
    UMMMailManager:StopAutomation(true);
    M.Status(UMM_M_READY);
  end
  M.RefreshStop();
end

-- The window opened (MAIL_SHOW): like the classic window, the game's own mail frame moves off
-- screen and stays open underneath, because closing it ends the mailbox.
function M.Shown()
  UMMFriends:Load();
  UMMBagManager:Load();
  UMMMailManager:ShowInbox();
  UMMGlobalInboxLoadTimeout = 2.3;
  MailFrame:ClearAllAnchors();
  MailFrame:SetAnchor("TOPRIGHT", "TOPLEFT", "UIParent", 0, 110);
  M.Status(UMM_INBOX_LOADING, C.dim);
  M.MoneyChanged();
  M.RefreshStop();
  M.ShowPage(M.page or "inbox");
end

function M.Hidden()
  if (M.Dragging()) then M.StopDrag(true); end
  M.Picker.Close();
  M.EndAsk(false);
  M.Review.CloseCheck();
  M.HideTip();
  -- mailbox closed in the middle of a mail: stop and hand the item back
  if (UMMQueue and UMMQueue:Busy()) then UMMQueue:Stop("mailbox closed"); end
  if (UMMMailComposer:Busy()) then UMMMailComposer:Finish("failed", "mailbox closed"); end
  HideUIPanel(MailFrame);
  UMMMailManager:StopAutomation();
  UMMMailManager:Clear();
  UMMFriends:Clear();
  MailFrame:ClearAllAnchors();
  MailFrame:SetAnchor("TOPLEFT", "TOPLEFT", "UIParent", 0, 110);
  if (M.focus) then M.focus:ClearFocus(); end
  for _, key in ipairs(M.order) do
    local page = M.pages[key];
    if (page.Closed) then page.Closed(); end
  end
end

-- ### Called by UltimateMailMod.lua ###

function M.InboxUpdated()
  for _, key in ipairs(M.order) do
    local page = M.pages[key];
    if (page.InboxUpdated) then page.InboxUpdated(); end
  end
end

function M.BagsChanged()
  for _, key in ipairs(M.order) do
    local page = M.pages[key];
    if (page.BagsChanged) then page.BagsChanged(); end
  end
end

function M.HistoryChanged()
  for _, key in ipairs(M.order) do
    local page = M.pages[key];
    if (page.HistoryChanged) then page.HistoryChanged(); end
  end
end

-- The "Mail shortcuts" setting or a gold preset changed (UMMRefreshMailShortcuts).
function M.ShortcutsChanged()
  for _, key in ipairs(M.order) do
    local page = M.pages[key];
    if (page.ShortcutsChanged) then page.ShortcutsChanged(); end
  end
end

-- A name clicked in chat (Ctrl or Shift): the name box of the page shown, else Compose's To.
function M.UseName(name)
  if (M.Busy()) then UMMPrompt(UMM_ERROR_STILLSENDING); return true; end
  if (not M.pages[M.page].UseName) then M.ShowPage("compose"); end
  return M.pages[M.page].UseName(name);
end

-- Every frame while the window is open (the master frame's update): pages get it 4 times a second.
local tickTime = 0;
function M.Tick(elapsed)
  tickTime = tickTime + elapsed;
  if (tickTime < 0.25) then return; end
  local dt = tickTime;
  tickTime = 0;
  for _, key in ipairs(M.order) do
    local page = M.pages[key];
    if (page.Tick) then page.Tick(dt); end
  end
end
