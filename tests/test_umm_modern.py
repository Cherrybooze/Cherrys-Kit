"""Ultimate Mail Mod's modern mail window against a simulated mailbox.

The real UMM Lua (master frame, mail manager, composer, bag manager), the real Modern.xml frames and
the modern window's own Lua run. Only the game's side is simulated: the inbox and the server's
answers, bags, cursor, send slot, gold, and the frame clock.
"""
import importlib.util
from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

from font_widths import FontWidths
import test_umm_mail_shortcuts as support
from zbag_client import KEYS, WORDS

UMM = support.UMM
ROOT = support.ROOT
CAP = 999_999_999
MODERN_FILES = ["Skin.lua", "Core.lua", "Plan.lua", "Queue.lua", "Picker.lua", "Review.lua", "Inbox.lua",
                "Compose.lua", "Gold.lua", "Mass.lua", "Activity.lua"]

GAME = r'''
-- ### The game's side: clock, gold, bags, cursor, send slot, inbox and the server's answers ###
ummNow, ummMoney, ummMaxMoney = 0, 0, 0
ummInbox, ummReads, ummTakes, ummDeletes, ummReturns, ummTips, ummDofiles = {}, {}, {}, {}, {}, {}, {}
ummSent, ummDelivered, ummShownPanels = {}, {}, {}
ummServer = {}
ummCursor, ummSlot = nil, nil
ummAttachMoney, ummAttachCOD = 0, 0
ummFailSends = 0
ummReply, ummTakeLag, ummMoneyLag = 0.05, 0.05, 0
ummBagSlots, ummCategories = {}, {}
cursorX, cursorY, ctrl, shift = 0, 0, false, false

local function later(delay, fn) table.insert(ummServer, { at = ummNow + delay, fn = fn }) end
local function event(name, ...) UMMMasterFrame_OnEvent(name, ...) end
local function setMoney(value)
  ummMoney = value
  if value > ummMaxMoney then ummMaxMoney = value end
end
function ummSetMoney(value) ummMoney, ummMaxMoney = value, value end

function GetTime() return ummNow end
function GetPlayerMoney() return ummMoney end
function GetCursorPos() return cursorX, cursorY end
function IsCtrlKeyDown() return ctrl end
function IsShiftKeyDown() return shift end
-- the classic window's own OnShow needs its inbox frames, which these tests do not build
function ShowUIPanel(frame) table.insert(ummShownPanels, frame:GetName()); frame.visible = true end
function HideUIPanel(frame) if frame then frame:Hide() end end

-- bags: slot 1-180, inventory index = slot + 1000; two stacks of one item share its id
local ids, nextId = {}, 0x10000
function ummItem(slot, name, count)
  if not ids[name] then nextId = nextId + 1; ids[name] = nextId end
  local item = { name = name, count = count or 1, icon = "Icons/"..name,
    link = "|cffffffff|Hitem:"..string.format("%x", ids[name]).."|h["..name.."]|h|r" }
  ummBagSlots[slot] = item
  return item
end
function GetBagItemInfo(slot)
  local item = ummBagSlots[slot]
  if item then return slot + 1000, item.icon, item.name, item.count end
  return slot + 1000, nil, nil, 0
end
-- the arcane transmutor: body slots 51-60 (ummBox[51..60]), read with GetGoodsItemInfo, outside the bag list
ummBox = {}
function ummBoxItem(slot, name, count)
  local item = ummItem(0, name, count)
  ummBagSlots[0], ummBox[slot] = nil, item
  return item
end
function ummBody(index)
  if index and index >= 51 and index <= 60 then return ummBox[index] end
  return index and ummBagSlots[index - 1000]
end
local function takeBody(index)
  if index >= 51 and index <= 60 then ummBox[index] = nil else ummBagSlots[index - 1000] = nil end
end
function GetGoodsItemInfo(index)
  local item = ummBox[index]
  if item then return item.icon, item.name, item.count, false end
  return "", "", 0, false
end
function GetBagItemLink(index) local item = ummBody(index); return item and item.link end

-- cursor and the game's send slot
function CursorHasItem() return ummCursor ~= nil end
function GetCursorItemInfo() return ummCursor end
function PickupBagItem(index)
  if ummCursor then ummCursor = nil            -- put back where it came from
  elseif ummBody(index) then ummCursor = index end
end
function ItemClipboard_Clear() ummCursor = nil end
function ClickSendMailItemButton()
  if ummCursor then ummSlot, ummCursor = ummCursor, nil
  elseif ummSlot then ummCursor, ummSlot = ummSlot, nil end
  later(ummReply, function() event("MAIL_SEND_INFO_UPDATE") end)
end
function GetSendMailItem()
  local item = ummSlot and ummBody(ummSlot)
  if item then return item.name, item.icon, item.count end
end
-- one amount, for gold or for cash on delivery; it stays until a mail has gone
function SetSendMailMoney(gold) ummAttachMoney, ummAttachCOD = gold, 0 end
function SetSendMailCOD(gold) ummAttachMoney, ummAttachCOD = 0, gold end
function SendMail(to, subject, body)
  local item = ummSlot and ummBody(ummSlot)
  local mail = { recipient = to, subject = subject, body = body, money = ummAttachMoney or 0,
    cod = ummAttachCOD or 0, slot = ummSlot, item = item and item.name }
  table.insert(ummSent, mail)
  later(ummReply, function()
    if ummFailSends > 0 then
      ummFailSends = ummFailSends - 1
      event("MAIL_FAILED")
      return
    end
    if mail.slot then takeBody(mail.slot); ummSlot = nil end
    ummAttachMoney, ummAttachCOD = 0, 0
    table.insert(ummDelivered, mail)
    event("MAIL_SEND_SUCCESS")
    if mail.slot then event("PLAYER_BAG_CHANGED") end
    if mail.money > 0 then
      -- the gold leaving is its own message from the server, and can come late
      later(ummMoneyLag, function() setMoney(ummMoney - mail.money); event("PLAYER_MONEY") end)
    end
  end)
end

-- the inbox: { sender, subject, body, money, mode, cod, items = {{ name, icon, count }}, read, returned, system, days }
function ummMail(sender, money, fields)
  local m = fields or {}
  m.sender, m.money = sender, money or 0
  m.subject = m.subject or ("Mail "..(#ummInbox + 1))
  m.days = m.days or 29.5
  table.insert(ummInbox, m)
  return m
end
function GetInboxNumItems() return #ummInbox end
function GetInboxHeaderInfo(i)
  local m = ummInbox[i]
  if not m then return nil end
  local items = m.items and #m.items or 0
  local icon = (m.items and m.items[1] and m.items[1].icon) or ""
  return icon, m.sender, m.subject, m.cod ~= nil, m.mode or "copper", m.cod or m.money, m.days, 1, items,
    m.read == true, m.returned == true, m.system ~= true
end
-- reading a mail marks it read and cuts its time to 3 days (the game's rule)
local function readMail(i)
  local m = ummInbox[i]
  if not m then return nil end
  table.insert(ummReads, m.subject)
  if not m.read then
    m.read = true
    if m.days > 4319 / 1440 then m.days = 4319 / 1440 end
  end
  return m
end
function GetInboxText(i) local m = readMail(i); if m then return m.body or "", "", true, false end end
function GetInboxItem(i, pos)
  local m = readMail(i)
  local item = m and m.items and m.items[pos or 1]
  if item then return item.name, item.icon, item.count or 1 end
end
function InboxItemCanDelete(i)
  local m = ummInbox[i]
  return m ~= nil and (m.money or 0) == 0 and m.cod == nil and not (m.items and #m.items > 0)
end
function DeleteInboxItem(i) local m = table.remove(ummInbox, i); table.insert(ummDeletes, m and m.subject or "?") end
function ReturnInboxItem(i) local m = table.remove(ummInbox, i); table.insert(ummReturns, m and m.subject or "?") end
function TakeInboxItem(i)
  local m = ummInbox[i]
  table.insert(ummTakes, m and m.subject or "?")
  if not m then return end
  later(ummTakeLag, function()
    local money, items = m.money or 0, m.items or {}
    if m.cod and ummMoney < m.cod then return end
    if money > 0 and ummMoney + money > 999999999 then return end   -- nothing arrives, and nothing says so
    local free = {}
    for slot = 1, 60 do
      if #free >= #items then break end
      if not ummBagSlots[slot] then table.insert(free, slot) end
    end
    if #free < #items then return end
    local paid = m.cod
    if paid then setMoney(ummMoney - paid); m.cod = nil end
    for k, item in ipairs(items) do ummItem(free[k], item.name, item.count) end
    m.items, m.money = nil, 0
    if #items > 0 then event("PLAYER_BAG_CHANGED") end
    if money > 0 then setMoney(ummMoney + money) end
    if money > 0 or paid then event("PLAYER_MONEY") end
    event("MAIL_INBOX_UPDATE")
  end)
end

-- ### Frames the game makes and the frame clock ###
local W = getmetatable(UIParent)
function W:SetLayers(level, obj) obj.layer = level end
function W:SetTexture(path) self.texture = path end
function W:SetFont(path, size) self.font, self.fontSize = path, size end
function W:SetJustifyHType(how) self.justify = how end
function W:SetVertexColor(r, g, b) self.color = { r, g, b } end
function W:SetTextColor(r, g, b) self.textColor = { r, g, b } end
local focused = nil
function W:SetFocus()
  if focused == self then return end
  if focused then focused:ClearFocus() end
  focused, self.focus = self, true
  UMMFixtureDispatch(self.name, "OnEditFocusGained")
end
function W:ClearFocus()
  self.focus = false
  if focused ~= self then return end
  focused = nil
  UMMFixtureDispatch(self.name, "OnEditFocusLost")
end
function ummFocused() return focused and focused.name end

-- ### Typing, as the client's EditBox does it (ui/core/uieditbox.cpp) ###
-- The caret counts UTF-16 units (a 4-byte UTF-8 character takes 2); only one-line boxes have
-- OnCursorChanged (Modern.xml), with the caret as arg1.
local function chars(text)
  local out = {}
  for ch in string.gmatch(text, "[%z\1-\127\194-\244][\128-\191]*") do out[#out + 1] = ch end
  return out
end
local function unitsOf(ch) return #ch == 4 and 2 or 1 end
local function textUnits(text)
  local n = 0
  for _, ch in ipairs(chars(text)) do n = n + unitsOf(ch) end
  return n
end
local function byteAt(text, caret)
  local n, b = 0, 0
  for _, ch in ipairs(chars(text)) do
    if n >= caret then break end
    n, b = n + unitsOf(ch), b + #ch
  end
  return b
end
local function placeCaret(box, caret)
  if caret < 0 or caret > textUnits(box.text) then return end
  box.caret = caret
  arg1, arg2 = caret, 0
  UMMFixtureDispatch(box.name, "OnCursorChanged")
end
function W:HighlightText(first, last)
  first, last = first or 0, last or -1
  if first >= 0 and first <= textUnits(self.text) then self.selStart = first end
  if last == -1 then last = textUnits(self.text) end
  placeCaret(self, last)
end
local function deleteSelection(box)
  local caret, sel = box.caret or 0, box.selStart or 0
  if caret == sel then return false end
  local a, b = math.min(caret, sel), math.max(caret, sel)
  box.text = string.sub(box.text, 1, byteAt(box.text, a))..string.sub(box.text, byteAt(box.text, b) + 1)
  UMMFixtureDispatch(box.name, "OnTextChanged")
  placeCaret(box, a)
  box.selStart = box.caret
  return true
end
-- WM_CHAR (CUiEditBox::OnChar): Backspace, or a character typed at the caret
function ummChar(name, ch)
  local box = _G[name]
  if ch == "\8" then
    if not deleteSelection(box) and (box.caret or 0) > 0 then
      local at = byteAt(box.text, box.caret - 1)
      local gone = string.sub(box.text, at + 1, byteAt(box.text, box.caret))
      box.text = string.sub(box.text, 1, at)..string.sub(box.text, at + #gone + 1)
      UMMFixtureDispatch(name, "OnTextChanged")
      placeCaret(box, box.caret - unitsOf(gone))
      box.selStart = box.caret
    end
    return
  end
  if ch < " " and not (ch == "\n" and box.multiLine) then return end
  if box.numeric and not string.find(ch, "^%d$") then return end
  deleteSelection(box)
  if textUnits(box.text) + unitsOf(ch) > (box.letters or 255) then return end
  local caret = box.caret or 0
  local b = byteAt(box.text, caret)
  box.text = string.sub(box.text, 1, b)..ch..string.sub(box.text, b + 1)
  UMMFixtureDispatch(name, "OnTextChanged")
  placeCaret(box, caret + unitsOf(ch))
  box.selStart = box.caret
end
-- a key pressed in a box: WM_KEYDOWN (OnKeyDown gets the key's name), then the WM_CHAR made of it
function ummKey(name, keyName, ch)
  key = keyName
  UMMFixtureDispatch(name, "OnKeyDown")
  if ch then ummChar(name, ch) end
end
function ummTypeKeys(name, text)
  for _, ch in ipairs(chars(text)) do ummKey(name, ch == "\n" and "ENTER" or "A", ch) end
end
-- Ctrl+Backspace: Windows makes a DEL (0x7F) of it
function ummCtrlBack(name)
  ctrl = true
  ummKey(name, "BACKSPACE", "\127")
  ctrl = false
end
-- Ctrl+V (CUiEditBox::PasteFromClipboard): the selection goes first, then the clipboard text goes in
-- at the caret (a one-line box takes it up to its first control character; a full box stops it),
-- the text handler runs, and only then does the caret move past what came in
function ummPaste(name, text)
  local box = _G[name]
  ctrl, key = true, "V"
  UMMFixtureDispatch(name, "OnKeyDown")
  ctrl = false
  deleteSelection(box)
  local put = {}
  for _, ch in ipairs(chars(text)) do
    if ch < " " and not box.multiLine then break end
    if textUnits(box.text) + textUnits(table.concat(put)) + unitsOf(ch) > (box.letters or 255) then break end
    put[#put + 1] = ch
  end
  local piece = table.concat(put)
  if piece == "" then return end
  local caret = box.caret or 0
  local b = byteAt(box.text, caret)
  box.text = string.sub(box.text, 1, b)..piece..string.sub(box.text, b + 1)
  UMMFixtureDispatch(name, "OnTextChanged")
  placeCaret(box, caret + textUnits(piece))
  box.selStart = box.caret
end
function ummCaret(name) return _G[name].caret or 0, _G[name].selStart or 0 end
function CreateUIComponent(kind, name, parent) return UMMFixtureWidget(kind, name, parent) end
GameTooltip.SetInboxItem = function(self, index, pos) table.insert(ummTips, { index = index, pos = pos }) end

local realDofile = dofile
ummBreak = nil
function dofile(path)
  table.insert(ummDofiles, path)
  if ummBreak and string.find(path, ummBreak, 1, true) then error("broken on purpose") end
  return realDofile(path)
end

local updaters = { "UMMModernLater", "UMMModernMover", "UMMModernMassHover", "UMMSettingsFrameLater", "UMMSettingsFrameMover" }
function ummStep(dt)
  dt = dt or 0.05
  ummNow = ummNow + dt
  local i = 1
  while i <= #ummServer do
    local job = ummServer[i]
    if job.at <= ummNow + 1e-9 then table.remove(ummServer, i); job.fn() else i = i + 1 end
  end
  elapsedTime = dt
  UMMMasterFrame_OnUpdate(nil, dt)
  for _, name in ipairs(updaters) do
    local f = _G[name]
    if f and f:IsVisible() then UMMFixtureDispatch(name, "OnUpdate") end
  end
end
function ummRun(seconds)
  for i = 1, math.floor(seconds / 0.05 + 0.5) do ummStep(0.05) end
end
function ummRunUntil(cond, limit)
  local t = 0
  while not cond() do
    if t > limit then return false end
    ummStep(0.05)
    t = t + 0.05
  end
  return true
end

-- visible label texts under a frame, for checking what the window says
function ummTexts(root)
  local out = {}
  for _, w in pairs(ummWidgets) do
    if w.kind == "FontString" and w.text ~= "" and w:IsVisible() then
      local p = w
      while p do
        if p.name == root then table.insert(out, w.text); break end
        p = p.parent and _G[p.parent] or nil
      end
    end
  end
  table.sort(out)
  return out
end
-- the lines of a list under a frame, from the top, each with its parts from left to right
function ummLines(root)
  local rows, order = {}, {}
  for _, w in pairs(ummWidgets) do
    if w.kind == "FontString" and w.parent == root and w.text ~= "" and w:IsVisible() then
      local x, y = w:GetPos()
      y = math.floor(y * 10 + 0.5)
      if not rows[y] then rows[y] = {}; table.insert(order, y) end
      table.insert(rows[y], { x = x, text = w.text })
    end
  end
  table.sort(order)
  local out = {}
  for i, y in ipairs(order) do
    table.sort(rows[y], function(a, b) return a.x < b.x end)
    local parts = {}
    for k, part in ipairs(rows[y]) do parts[k] = part.text end
    out[i] = table.concat(parts, " | ")
  end
  return out
end
function ummWidgetCount() local n = 0; for _ in pairs(ummWidgets) do n = n + 1 end; return n end

-- the rest of the UMM window that these tests do not build
UMMNewMailButton = { CheckStatus = function() end }
UIPanelBackdropFrame_SetTexture = function() end
UMMNormalBar = { Hide = function() end, Show = function() end, SetStatus = function() end, Init = function() end }
UMMTooltip = { SetHyperLink = function() end, Hide = function() end }
-- Library/ItemDB.lua (550 KB) is read the first time anything is asked of UMMItemDB: what was asked
ummItemDBReads = {}
local itemDB = { GetTypeByID = function(_, id) return "Type"..id end,
  IsItem = function(_, kind, link) return ummCategories[kind] ~= nil and ummCategories[kind][link] == true end }
UMMItemDB = setmetatable({}, { __index = function(_, key) table.insert(ummItemDBReads, key); return itemDB[key] end })
UMMFixtureWidget("Frame", "MailFrame", "UIParent").visible = false
UMMFixtureWidget("Frame", "UMMFrameTab1Tools", "UMMFrameTab1")
local toc = UMMFixtureWidget("Frame", "UMMFrameTab1TOC", "UMMFrameTab1")
for _, name in ipairs({ "HideTOC", "RefreshTOC", "ShowInboxStatus", "Lock", "UnLock" }) do toc[name] = function() end end
'''


FONT = FontWidths(UMM / "Fonts/FiraSans-Medium.ttf")


class ModernWindowFixture:
    PAGES = ["inbox", "compose", "gold", "mass", "activity"]
    locale = None   # a file of Locales/ to start with, over the English

    def setUp(self):
        self.h = support.MailShortcutsTests()
        self.h.recipient_lists = True
        self.h.locale = self.locale
        self.h.setUp()
        self.lua, self.g = self.h.lua, self.h.g
        self.lua.execute(GAME)
        self.h.load("Library/BagManager.lua")
        self.h.load("Library/MailManager.lua")
        self.h.load("MassSendItems/MassSendItems.lua")
        self.h.load_xml("MassSendItems/MassSendItems.xml")
        self.h.instantiate(ET.fromstring(
            '<Frame xmlns="http://www.runewaker.com/" name="UMMFrameTab3" parent="UMMFrameBody" '
            'inherits="UMMMassSendItemsTemplate" hidden="true"/>'), "UMMFrameBody")
        self.g.UMMPath = str(UMM) + "/"
        # the order of the hub's CherrysKit.toc
        self.h.load_xml("Menu/Settings.xml")
        self.h.load("Modern/Loader.lua")
        self.h.load_xml("Modern/Modern.xml")
        # both windows' frames follow the client's layout and mouse rules (tests/rom_layout.lua)
        self.lua.execute(Path(__file__).with_name("rom_layout.lua").read_text(encoding="utf-8"), name="rom_layout.lua")
        self.lua.execute('RomLayout.Adopt("UMMModernFrame"); RomLayout.Adopt("UMMSettingsFrame"); local create = CreateUIComponent; '
                         'function CreateUIComponent(kind, name, parent) '
                         'local w = create(kind, name, parent); RomLayout.Created(w); return w end')
        # the label that measures texts takes the width of its text, as the client sizes it
        self.g.ummTextWidth = FONT.width
        self.lua.execute('UMMModernRuler.GetWidth = function(self) return ummTextWidth(self.text, self.fontSize or 12) end')
        self.g.UMMFrame.visible = False
        self.lua.execute('UMMConfig.Characters = { "Alt1", "Alt2", "Alt3" }; UMMMasterFrame_OnEvent("VARIABLES_LOADED")')

    # ### driving the game ###

    def step(self, seconds=0.05):
        self.g.ummRun(seconds)

    def until(self, condition, limit=120):
        done = self.lua.eval(f"ummRunUntil(function() return {condition} end, {limit})")
        self.assertTrue(done, f"still waiting for: {condition}")

    def open(self):
        self.lua.execute('MailFrame:Show(); UMMMasterFrame_OnEvent("MAIL_SHOW"); UMMMasterFrame_OnEvent("MAIL_INBOX_UPDATE")')
        self.step(0.1)

    def close(self):
        self.lua.execute("MailFrame:Hide()")
        self.step(0.1)

    def click(self, name, key="LBUTTON"):
        self.g.key = key
        self.h.script(name, "OnClick")
        self.step()

    def event(self, name, event):
        self.h.script(name, event)

    def type(self, name, text):
        box = self.g[name]
        box.SetFocus(box)
        box.SetText(box, text)
        self.step()

    def right(self, name):
        """A right click. The game has no OnClick for it: only the button going down and coming up."""
        self.g.key = "RBUTTON"
        for event in ("OnMouseDown", "OnMouseUp"):
            self.event(name, event)
        self.g.key = "LBUTTON"
        self.step()

    def click_box(self, name):
        """A click into a text box: it gets the cursor, then its OnMouseDown runs."""
        box = self.g[name]
        box.SetFocus(box)
        self.g.key = "LBUTTON"
        self.event(name, "OnMouseDown")
        self.step()

    def page(self, name):
        self.click(f"UMMModernTab{self.PAGES.index(name) + 1}")

    def mark_an_item(self):
        """Mass send with one item in the bags, marked by its name."""
        self.lua.execute('ummItem(1, "Herb", 5); UMMMasterFrame_OnEvent("PLAYER_BAG_CHANGED")')
        self.page("mass")
        self.type("UMMModernMassSearch", "herb")
        self.h.script("UMMModernMassSearch", "OnEnterPressed")
        self.type("UMMModernMassSearch", "")

    def settings(self):
        """The settings window, opened."""
        self.g.UMMSettingsFrame.Show(self.g.UMMSettingsFrame)
        self.step()

    def command(self, words):
        """/umm words; returns what it says in chat, without colours and the addon's name in front."""
        before = len(self.chat())
        self.g.SlashCmdList["UMM"](None, words)
        self.step()
        plain = [re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", text) for text in self.chat()[before:]]
        return [text.removeprefix("[UltimateMailMod] ") for text in plain]

    def shown(self, name):
        frame = self.g[name]
        return bool(frame.IsVisible(frame))

    def label(self, button):
        return self.g[button].umm.label.text

    def texts(self, root):
        return list(self.g.ummTexts(root).values())

    def lines(self, root):
        """The lines of a list as drawn, each with its parts from left to right: "1. | Gold | 500"."""
        return list(self.g.ummLines(root).values())

    def steps(self):
        """What the panel beside Compose and Gold mail says Send does."""
        return self.lines("UMMModernSideList")

    def review_lines(self):
        """The list over the window ("Check before sending")."""
        return self.lines("UMMModernReviewList")

    def ticked(self, name):
        return self.g[name].umm.icon.texture.endswith("CheckboxOn.tga")

    def enabled(self, name):
        return bool(self.g[name].umm.enabled)

    def setting(self, name):
        return self.g.UMMConfig.Settings[name]

    def status(self):
        return self.g.UMMModern.status.text

    def lua_list(self, name):
        return list(self.lua.eval(name).values())

    def delivered(self, *fields):
        return [tuple(mail[f] for f in fields) for mail in self.lua_list("ummDelivered")]

    def chat(self):
        return self.lua_list("ummMessages")

    def load_errors(self):
        return [text for text in self.chat() if "Ultimate Mail Mod:" in text]

    def inbox(self):
        return [mail.subject for mail in self.lua_list("ummInbox")]


class OpeningTests(ModernWindowFixture, unittest.TestCase):
    def test_mailbox_opens_the_modern_window_and_reads_its_lua_only_once(self):
        self.assertIsNone(self.g.UMMModern)
        self.assertEqual(self.lua_list("ummDofiles"), [])
        self.open()
        self.assertTrue(self.shown("UMMModernFrame"))
        self.assertTrue(self.shown("UMMModernInbox"))
        self.assertFalse(self.shown("UMMFrame"))
        self.assertTrue(self.lua.eval("UMMMailView == UMMModern.View"))
        self.assertEqual(self.files_read(), MODERN_FILES)
        self.assertEqual(self.load_errors(), [])
        self.assertEqual(self.g.UMMModern_Status(), "open")
        widgets = self.g.ummWidgetCount()

        self.close()
        self.assertFalse(self.shown("UMMModernFrame"))
        self.assertEqual(self.g.UMMModern_Status(), "loaded")
        self.open()
        self.assertEqual(len(self.lua_list("ummDofiles")), len(MODERN_FILES))
        self.assertEqual(self.g.ummWidgetCount(), widgets, "opening again makes nothing new")
        self.assertEqual(self.load_errors(), [])

    def test_the_bag_grid_and_the_gold_lines_are_made_the_first_time_their_page_opens(self):
        self.open()
        for page, count, what in (
                ("mass", 180 * 5 + 1 + 6, "5 textures and labels per bag slot, the selection box and a panel per bag"),
                ("gold", 30 * 8 + 4, "a number, two boxes and a button per line, and the heads of both columns")):
            before = self.g.ummWidgetCount()
            self.page(page)
            self.assertEqual(self.g.ummWidgetCount() - before, count, what)
            self.page("inbox")
            self.page(page)
            self.assertEqual(self.g.ummWidgetCount() - before, count, "opening the page again makes nothing new")

    def test_classic_choice_opens_the_classic_window_without_reading_the_modern_lua(self):
        self.g.SlashCmdList["UMM"](None, "ui classic")
        self.assertEqual(self.g.UMMUIStyle(), "classic")
        self.open()
        self.assertEqual(self.lua_list("ummShownPanels"), ["UMMFrame"])
        self.assertFalse(self.shown("UMMModernFrame"))
        self.assertEqual(self.lua_list("ummDofiles"), [])
        self.assertIsNone(self.g.UMMMailView)

        # the settings window's tick box switches back
        self.settings()
        self.assertTrue(self.ticked("UMMSettingsFrameCheck5"))
        self.click("UMMSettingsFrameCheck5")
        self.assertEqual(self.g.UMMUIStyle(), "modern")
        self.assertIn("Mail window: modern. It shows the next time you open a mailbox.", self.chat()[-1])
        self.assertEqual(self.files_read(), ["Skin.lua"], "all the settings window needs of the modern one")

    def files_read(self):
        return [Path(path).name for path in self.lua_list("ummDofiles")]

    def test_the_settings_window_reads_only_the_look_and_the_mail_window_goes_on_from_there(self):
        self.settings()
        self.assertTrue(self.shown("UMMSettingsFrame"))
        self.assertEqual(self.files_read(), ["Skin.lua"])
        self.assertIsNone(self.g.UMMModern, "that is not the mail window yet")
        self.assertEqual(self.g.UMMModern_Status(), "not loaded yet")
        self.open()
        self.assertTrue(self.shown("UMMModernFrame"))
        self.assertEqual(self.files_read(), MODERN_FILES)
        self.assertEqual(self.load_errors(), [])

    def test_without_the_look_the_settings_window_says_so_and_the_classic_window_opens(self):
        self.g.ummBreak = "Skin.lua"
        said = self.command("")
        self.assertFalse(self.shown("UMMSettingsFrame"))
        self.assertIn("the settings window could not load (", said[-1])
        self.assertIn("/umm help lists every setting as a command.", said[-1])
        self.settings()   # the hub's button and the game's Esc list show the frame itself
        self.assertFalse(self.shown("UMMSettingsFrame"))
        self.open()
        self.assertEqual(self.lua_list("ummShownPanels"), ["UMMFrame"])
        self.assertIn("the modern mail window could not load (Skin.lua:", self.load_errors()[0])

    def test_a_window_that_fails_to_load_falls_back_to_classic_and_says_so_once(self):
        self.g.ummBreak = "Mass.lua"
        self.open()
        self.assertEqual(self.lua_list("ummShownPanels"), ["UMMFrame"])
        self.assertFalse(self.shown("UMMModernFrame"))
        self.assertIsNone(self.g.UMMModern)
        self.assertIsNone(self.g.UMMMailView)
        errors = self.load_errors()
        self.assertEqual(len(errors), 1)
        self.assertIn("could not load (Mass.lua:", errors[0])
        self.assertTrue(self.g.UMMModern_Status().startswith("failed (Mass.lua"))

        self.g.UMMFrame.visible = False
        self.open()
        self.assertEqual(self.lua_list("ummShownPanels"), ["UMMFrame", "UMMFrame"])
        self.assertEqual(len(self.load_errors()), 1, "said once, not at every mailbox")
        self.assertEqual(self.files_read(), MODERN_FILES[:MODERN_FILES.index("Mass.lua") + 1], "not read again")

        # the settings window still works, so the classic window can be kept from there
        self.settings()
        self.assertTrue(self.shown("UMMSettingsFrame"))
        self.click("UMMSettingsFrameCheck5")
        self.assertEqual(self.g.UMMUIStyle(), "classic")
        self.assertEqual(len(self.load_errors()), 1)

    def test_reload_ui_builds_both_windows_again_on_the_new_frames(self):
        self.settings()
        self.open()
        self.close()
        # Reload UI runs every addon file again in the same Lua state, and the game makes new frames
        self.h.load("Menu/Settings.lua")
        self.h.load_xml("Menu/Settings.xml")
        self.h.load("Modern/Loader.lua")
        self.assertIsNone(self.g.UMMModern)
        self.assertIsNone(self.g.UMMQueue)
        self.h.load_xml("Modern/Modern.xml")
        self.assertIsNone(self.g.UMMModernInboxTake.umm)
        self.assertFalse(self.shown("UMMSettingsFrame"))
        self.open()
        self.assertTrue(self.shown("UMMModernFrame"))
        self.settings()
        self.assertTrue(self.shown("UMMSettingsFrame"))
        self.assertIsNotNone(self.g.UMMSettingsFrameSavePresets.umm)
        self.assertEqual(self.files_read(), 2 * MODERN_FILES)
        self.assertIsNotNone(self.g.UMMModernInboxTake.umm)
        self.assertEqual(self.load_errors(), [])

    def test_a_name_clicked_in_chat_goes_to_the_page_that_is_open(self):
        self.open()
        self.assertTrue(self.g.UMMUseClickedName("Pal"))
        self.assertTrue(self.shown("UMMModernCompose"))
        self.assertEqual(self.g.UMMModernComposeTo.text, "Pal")
        self.page("mass")
        self.assertTrue(self.g.UMMUseClickedName("Buddy"))
        self.assertTrue(self.shown("UMMModernMass"))
        self.assertEqual(self.g.UMMModernMassTo.text, "Buddy")
        self.assertEqual(self.g.UMMModernComposeTo.text, "Pal")
        # Gold mail: the first line without a name, or the line the cursor is in while it has none
        self.page("gold")
        self.assertTrue(self.g.UMMUseClickedName("Alt1"))
        self.assertTrue(self.g.UMMUseClickedName("Alt2"))
        box = self.g.UMMModernGoldLine5Amount
        box.SetFocus(box)
        self.assertTrue(self.g.UMMUseClickedName("Alt3"))
        self.assertTrue(self.shown("UMMModernGoldMail"))
        self.assertEqual([self.g[f"UMMModernGoldLine{i}To"].text for i in range(1, 7)], ["Alt1", "Alt2", "", "", "Alt3", ""])
        # with every line taken nothing is written over
        for i in range(1, 31):
            self.g[f"UMMModernGoldLine{i}To"].text = f"Name{i}"
        self.assertTrue(self.g.UMMUseClickedName("Late"))
        self.assertNotIn("Late", [self.g[f"UMMModernGoldLine{i}To"].text for i in range(1, 31)])


class InboxTests(ModernWindowFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          ummMail("Alt1", 5000000, { subject = "Gold for you" })
          ummMail("Pal", 0, { subject = "Stuff", body = "Here you go",
            items = { { name = "Herb", icon = "Icons/Herb", count = 5 }, { name = "Ore", icon = "Icons/Ore", count = 2 } } })
          ummMail("Stranger", 0, { subject = "Hello", body = "Hi there", read = true })
        ''')

    def row(self, i):
        row = self.g[f"UMMModernInboxRow{i}"]
        if not row.IsVisible(row):
            return None
        return row.ummFrom.text, row.ummSubject.text, row.ummMoney.text, row.ummCount.text

    def test_the_list_shows_headers_and_reads_no_mail(self):
        self.open()
        self.assertEqual(self.row(1), ("Alt1", "Gold for you", "5,000,000", ""))
        self.assertEqual(self.row(2), ("Pal", "Stuff", "", "2"))
        self.assertEqual(self.row(3), ("Stranger", "Hello", "", ""))
        self.assertIsNone(self.row(4))
        self.assertIn("3 mails  ·  2 unread  ·  5,000,000 gold", self.texts("UMMModernInbox"))
        self.assertEqual([self.label(f"UMMModernInboxFilter{i}") for i in range(1, 5)],
                         ["All  3", "Gold  1", "Items  1", "Unread  2"])
        self.assertIsNone(self.g.UMMModernInboxFilter5, "diamonds can't be sent by mail: no filter for them")
        self.assertEqual(self.label("UMMModernTab1"), "Inbox  3")
        self.assertEqual(self.status(), "Ready.")

        # an item's tooltip comes from the header: still nothing read
        self.event("UMMModernInboxRow2", "OnEnter")
        self.assertEqual([(tip.index, tip.pos) for tip in self.lua_list("ummTips")], [(2, None)])
        self.assertEqual(self.lua_list("ummReads"), [])

    def test_the_reader_reads_a_mail_only_when_asked(self):
        self.open()
        self.click("UMMModernInboxRow2")
        self.assertTrue(self.shown("UMMModernReaderShow"))
        self.assertFalse(self.shown("UMMModernReaderBody"))
        reader = self.texts("UMMModernReader")
        self.assertIn("Not read yet. The text shows once you read it.", reader)
        self.assertIn("2 items", reader)
        self.assertEqual(self.g.UMMModernReaderItem1.ummIcon.texture, "Icons/Herb")
        self.assertEqual(self.lua_list("ummReads"), [])
        self.assertEqual(self.g.ummInbox[2].days, 29.5)

        self.click("UMMModernReaderShow")
        self.assertIn("Stuff", self.lua_list("ummReads"))
        self.assertLessEqual(self.g.ummInbox[2].days, 3)
        self.assertFalse(self.shown("UMMModernReaderShow"))
        self.assertTrue(self.shown("UMMModernReaderBody"))
        self.assertEqual(self.g.UMMModernReaderBody.text, "Here you go")
        self.assertTrue(self.shown("UMMModernReaderItem2"))
        self.assertEqual(self.g.UMMModernReaderItem2.ummCount.text, "2")
        self.assertEqual(self.g.UMMModernInboxRow2.ummDays.text, "3d")
        self.assertEqual(self.label("UMMModernInboxFilter4"), "Unread  1")

    def test_search_and_who_from_narrow_the_list(self):
        self.open()
        self.type("UMMModernInboxSearch", "pal")
        self.assertEqual(self.row(1)[0], "Pal")
        self.assertIsNone(self.row(2))
        self.type("UMMModernInboxSearch", "")
        self.assertEqual(self.label("UMMModernInboxFrom"), "From: anyone")
        self.click("UMMModernInboxFrom")
        self.assertEqual(self.label("UMMModernInboxFrom"), "From: mine")
        self.assertEqual(self.row(1)[0], "Alt1")
        self.assertIsNone(self.row(2))
        self.click("UMMModernInboxFrom")
        self.assertEqual(self.label("UMMModernInboxFrom"), "From: friends")
        self.assertEqual(self.row(1)[0], "Pal")
        self.assertIsNone(self.row(2))

    def test_reader_take_brings_the_gold_and_keeps_the_emptied_mail_in_view(self):
        self.open()
        self.click("UMMModernInboxRow1")
        self.click("UMMModernReaderTake")
        self.step(0.3)
        self.assertEqual(self.g.ummMoney, 5_000_000)
        self.assertEqual(self.g.UMMModern.gold.text, "5,000,000")
        self.assertIn("Gold for you", self.texts("UMMModernReader"))
        self.assertIn("Nothing attached.", self.texts("UMMModernReader"))
        self.assertTrue(self.g.UMMModernReaderDelete.umm.enabled)
        self.click("UMMModernReaderDelete")
        self.assertEqual(self.inbox(), ["Stuff", "Hello"])
        self.assertIn("Stuff", self.texts("UMMModernReader"), "the next mail moves into the reader")

    def test_reader_take_refuses_gold_past_the_carry_limit(self):
        self.g.ummSetMoney(CAP - 1_000_000)
        self.open()
        self.click("UMMModernInboxRow1")
        self.click("UMMModernReaderTake")
        self.step(0.3)
        self.assertEqual(self.lua_list("ummTakes"), [])
        self.assertEqual(self.status(), "Taking 5,000,000 gold would take this character past 999,999,999.")

    def test_ticked_mails_go_back_after_a_yes_and_empty_read_ones_go_away(self):
        self.lua.execute('ummMail("Old", 0, { subject = "Empty", read = true }); ummMail("New", 0, { subject = "Unread empty" })')
        self.open()
        self.assertEqual(self.label("UMMModernInboxDelete"), "Delete 2")
        self.assertEqual(self.label("UMMModernInboxReturn"), "Return 0")
        self.assertFalse(self.enabled("UMMModernInboxReturn"))
        self.click("UMMModernInboxDelete")
        self.until("not UMMMailManager:IsAutomating()")
        self.assertEqual(self.lua_list("ummDeletes"), ["Hello", "Empty"])
        self.assertEqual(self.status(), "Done.")

        self.click("UMMModernInboxRow2Check")
        self.assertEqual(self.label("UMMModernInboxSelect"), "Untick 1")
        self.assertEqual(self.label("UMMModernInboxReturn"), "Return 1")
        self.click("UMMModernInboxReturn")
        self.assertEqual(self.asked(), ["Return this mail to its sender?", "Everything attached goes back to: Pal"])
        self.step(2)
        self.assertEqual(self.lua_list("ummReturns"), [], "nothing goes back before the yes")
        self.click("UMMModernAskYes")
        self.assertFalse(self.shown("UMMModernAsk"))
        self.until("not UMMMailManager:IsAutomating()")
        self.assertEqual(self.lua_list("ummReturns"), ["Stuff"])
        self.assertEqual(self.inbox(), ["Gold for you", "Unread empty"])

    def asked(self):
        """The question over the window: its two lines."""
        self.assertTrue(self.shown("UMMModernAsk"))
        return self.lines("UMMModernAsk")

    def test_the_return_question_names_the_senders_and_anything_but_yes_keeps_the_mails(self):
        self.lua.execute('for i = 1, 9 do ummMail("Sender"..i, i) end; ummMail("Pal", 5)')
        self.open()
        self.click("UMMModernInboxSelect")
        self.assertEqual(self.label("UMMModernInboxReturn"), "Return 12")
        for leave in (lambda: self.click("UMMModernAskNo"), lambda: self.page("compose"), self.close):
            self.page("inbox")
            self.click("UMMModernInboxReturn")
            # each sender once, the first eight of them
            self.assertEqual(self.asked(), ["Return 12 mails to their senders?", "Everything attached goes back to: "
                                            "Alt1, Pal, Sender1, Sender2, Sender3, Sender4, Sender5, Sender6, ..."])
            leave()
            self.assertFalse(self.shown("UMMModernAsk"))
        self.open()
        self.assertFalse(self.shown("UMMModernAsk"))
        self.step(2)
        self.assertEqual(self.lua_list("ummReturns"), [])

    def test_a_list_that_changed_while_the_question_stood_there_is_looked_at_again(self):
        self.open()
        self.click("UMMModernInboxSelect")
        self.click("UMMModernInboxReturn")
        self.assertEqual(self.asked()[0], "Return 2 mails to their senders?")
        # Alt1's mail is gone, and one nobody ticked came in at its place
        self.lua.execute('ummInbox[1] = { sender = "New", money = 77, subject = "Just in", days = 29.5 }; '
                         'UMMMasterFrame_OnEvent("MAIL_INBOX_UPDATE")')
        self.step()
        self.click("UMMModernAskYes")
        self.until("not UMMMailManager:IsAutomating()")
        self.assertEqual(self.lua_list("ummReturns"), ["Stuff"])
        self.assertEqual(self.inbox(), ["Just in", "Hello"])

    def test_the_reader_asks_too_and_returns_only_the_mail_it_asked_about(self):
        self.open()
        self.click("UMMModernInboxRow2")
        self.click("UMMModernReaderReturn")
        self.assertEqual(self.asked(), ["Return this mail to its sender?", "Everything attached goes back to: Pal"])
        # another mail stands in the reader by the time of the yes
        self.lua.execute('ummInbox[2] = { sender = "New", money = 77, subject = "Just in", days = 29.5 }; '
                         'UMMMasterFrame_OnEvent("MAIL_INBOX_UPDATE")')
        self.step()
        self.click("UMMModernAskYes")
        self.assertEqual(self.lua_list("ummReturns"), [])
        self.click("UMMModernInboxRow1")
        self.click("UMMModernReaderReturn")
        self.click("UMMModernAskYes")
        self.assertEqual(self.lua_list("ummReturns"), ["Gold for you"])

    def test_with_the_question_switched_off_mail_goes_back_at_once(self):
        self.assertEqual(self.command("askreturn off"), ["Ask before returning mail: off (/umm askreturn on|off)"])
        self.open()
        self.click("UMMModernInboxRow1")
        self.click("UMMModernReaderReturn")
        self.assertFalse(self.shown("UMMModernAsk"))
        self.assertEqual(self.lua_list("ummReturns"), ["Gold for you"])
        self.click("UMMModernInboxSelect")
        self.click("UMMModernInboxReturn")
        self.assertFalse(self.shown("UMMModernAsk"))
        self.until("not UMMMailManager:IsAutomating()")
        self.assertEqual(self.lua_list("ummReturns"), ["Gold for you", "Stuff"])

    def test_take_all_leaves_cod_mails_and_gold_past_the_carry_limit(self):
        self.lua.execute('''
          ummInbox = {}
          ummSetMoney(900000000)
          ummMail("Alt1", 50000000, { subject = "A" })
          ummMail("Alt2", 80000000, { subject = "B" })
          ummMail("Pal", 0, { subject = "C", cod = 1000, items = { { name = "Sword", icon = "Icons/Sword" } } })
          ummMail("Pal", 0, { subject = "D", items = { { name = "Herb", icon = "Icons/Herb", count = 3 } } })
          ummMail("Alt3", 30000000, { subject = "E" })
        ''')
        self.open()
        self.assertEqual(self.label("UMMModernInboxTake"), "Take all 3")
        self.click("UMMModernInboxTake")
        self.assertTrue(self.shown("UMMModernStop"))
        self.until("not UMMMailManager:IsAutomating()")
        self.assertEqual(self.lua_list("ummTakes"), ["A", "D", "E"])
        self.assertEqual(self.g.ummMoney, 980_000_000)
        self.assertLessEqual(self.g.ummMaxMoney, CAP)
        self.assertEqual(self.inbox(), ["B", "C"], "the emptied mails were deleted")
        chat = " ".join(self.chat())
        self.assertIn("1 gold mail stays in the inbox: taking it would take this character past 999,999,999 gold.", chat)
        self.assertIn("1 C.O.D. mail stays in the inbox", chat)
        self.assertEqual(self.status(), "Done.")
        self.assertFalse(self.shown("UMMModernStop"))
        self.assertEqual(self.label("UMMModernInboxTake"), "Take all 0")


class FullBagTakeTests(ModernWindowFixture, unittest.TestCase):
    """With the bags full the game takes no mail with items (not even its gold): Take all goes on
    with the gold mails behind it."""

    def setUp(self):
        super().setUp()
        self.lua.execute('''
          for slot = 1, 60 do ummItem(slot, "Stone", 1) end
          ummInbox = {}
          ummMail("Pal", 1000, { subject = "Item first", items = { { name = "Herb", icon = "Icons/Herb" } } })
          ummMail("Alt1", 5000, { subject = "Gold A" })
          ummMail("Alt2", 7000, { subject = "Gold B" })
          -- the client: refuses a mail with items at once when the bags have no room, and says so
          local take = TakeInboxItem
          function TakeInboxItem(i)
            local m = ummInbox[i]
            local used = 0
            for slot = 1, 60 do if ummBagSlots[slot] then used = used + 1 end end
            if m and m.items and #m.items > 60 - used then
              table.insert(ummTakes, "refused "..m.subject)
              UMMMasterFrame_OnEvent("WARNING_MESSAGE", "SYS_GAMEMSGEVENT_750")
              return
            end
            return take(i)
          end
        ''')
        self.money = self.g.ummMoney

    def take_all(self):
        self.open()
        self.click("UMMModernInboxTake")
        self.until("not UMMMailManager:IsAutomating()")

    def check_result(self, takes):
        self.assertEqual(self.lua_list("ummTakes"), takes)
        self.assertEqual(self.g.ummMoney - self.money, 12000)
        self.assertEqual(self.inbox(), ["Item first"])
        self.assertIn("1 mail with items stays in the inbox: the bags have no room for it",
                      " ".join(self.chat()))

    def test_mails_with_items_are_left_when_the_bags_are_counted_full(self):
        self.lua.execute('''
          function GetBagCount()
            local used = 0
            for slot = 1, 60 do if ummBagSlots[slot] then used = used + 1 end end
            return used, 60
          end
        ''')
        self.take_all()
        self.check_result(["Gold A", "Gold B"])

    def test_the_backpack_full_warning_skips_that_mail_and_goes_on(self):
        self.lua.execute("GetBagCount = nil")   # nothing counted ahead: the game's warning decides
        self.take_all()
        self.check_result(["refused Item first", "Gold A", "Gold B"])


class InboxReloadTests(ModernWindowFixture, unittest.TestCase):
    """The game loads the inbox list only when a mailbox opens; the Inbox tab opens it again."""

    def setUp(self):
        super().setUp()
        self.lua.execute('''
          ummMailCalls = {}
          function CloseMail() table.insert(ummMailCalls, "close") end
          function OpenMail() table.insert(ummMailCalls, "open") end
          UMMInboxHookOpenMail()
          ummMail("Alt1", 5000000, { subject = "Gold for you" })
        ''')

    def calls(self):
        return self.lua_list("ummMailCalls")

    def new_mail(self):
        self.lua.execute('ummMail("Pal", 0, { subject = "Late one" }); '
                         'UMMMasterFrame_OnEvent("CHAT_MSG_SYSTEM", "SYS_NEW_MAIL")')
        self.step()

    def test_a_mailbox_opened_from_anywhere_loads_the_list_again_on_the_inbox_tab(self):
        self.lua.execute("OpenMail()")   # the item shop's portable mailbox
        self.open()
        self.assertTrue(self.g.UMMInboxRemote())
        self.assertEqual(self.calls(), ["open"])
        self.new_mail()
        self.assertEqual(self.status(), "New mail came in. Click Inbox to load it.")
        self.step(2.5)
        self.page("inbox")
        self.assertEqual(self.calls(), ["open", "close", "open"])
        self.assertEqual(self.status(), "Loading inbox - please wait ...")
        self.assertTrue(self.shown("UMMModernFrame"), "the window stays open while the list comes in again")
        self.open()   # the game answers with MAIL_SHOW and the new list
        self.assertTrue(self.g.UMMInboxRemote(), "opened again from anywhere")
        self.assertIn("Late one", self.texts("UMMModernInbox"))
        self.assertEqual(self.status(), "Ready.")
        # not twice in a row within two seconds
        self.page("inbox")
        self.assertEqual(self.calls(), ["open", "close", "open"])

    def test_at_a_mailbox_in_the_world_the_tab_says_how_to_see_new_mail(self):
        self.open()
        self.assertFalse(self.g.UMMInboxRemote())
        self.new_mail()
        walk = "New mail came while the mailbox was open. Close the mailbox and click it again to see it."
        self.assertEqual(self.status(), walk)
        self.step(2.5)
        self.page("compose")
        self.page("inbox")
        self.assertEqual(self.calls(), [], "CloseMail would end a mailbox in the world")
        self.assertEqual(self.status(), walk)

    def test_nothing_is_reopened_while_mail_goes_out(self):
        self.lua.execute("OpenMail()")
        self.open()
        self.step(2.5)
        self.lua.execute("UMMQueue.Busy = function() return true end")
        self.assertEqual(self.g.UMMInboxReload(), "busy")
        self.assertEqual(self.calls(), ["open"])

    def test_after_reload_ui_an_unanswered_open_mail_does_not_make_a_mailbox_in_the_world_remote(self):
        # an hour in, OpenMail() gets no mailbox (no portable mailbox time left)
        self.lua.execute("UMMClock = 3600; OpenMail()")
        # Reload UI runs the files again in the same Lua state: UMMClock starts again at 0
        self.h.load("Compose/Compose.lua")
        self.h.load("UltimateMailMod.lua")
        self.lua.execute('UMMMasterFrame_OnEvent("VARIABLES_LOADED")')
        self.step(30)
        self.open()   # a mailbox in the world
        self.assertFalse(self.g.UMMInboxRemote())
        self.new_mail()
        self.step(2.5)
        self.page("compose")
        self.page("inbox")
        self.assertEqual(self.calls(), ["open"], "CloseMail would end a mailbox in the world")


class SettingsWindowTests(ModernWindowFixture, unittest.TestCase):
    TOOLS = ("Check", "Trace", "Defaults", "Reset")
    QUESTION = ("ConfirmText", "ConfirmNo", "ConfirmYes")

    def setUp(self):
        super().setUp()
        self.settings()

    def value(self, row):
        return self.g[f"UMMSettingsFrameRow{row}Value"].text

    def tip(self, name):
        self.g.GameTooltip.text = None
        self.event(name, "OnEnter")
        lines = self.g.GameTooltip.lines
        return self.g.GameTooltip.text, list(lines.values()) if lines else []

    def visible(self, names):
        return [self.shown(f"UMMSettingsFrame{name}") for name in names]

    def presets(self):
        return [self.g[f"UMMSettingsFramePreset{i}"].text for i in range(1, 11)]

    def note(self):
        return self.g.UMMSettingsFramePresetStatus.text

    def test_sections_units_and_default_speeds(self):
        heads = [self.g[f"UMMSettingsFrameHead{n}"].text for n in ("Speed", "Window", "Tools", "Gold", "Options")]
        self.assertEqual(heads, ["Sending speed", "Mail window", "Tools", "Gold presets", "Options"])
        self.assertEqual(self.g.UMMSettingsFrameName.text, "Ultimate Mail Mod  ·  Settings")
        self.assertEqual([self.value(i) for i in range(1, 7)], ["0.2 s", "0.6 s", "20 mails", "5 s", "3x", "1.00"])
        for row in (1, 2, 3, 5, 6):
            self.click(f"UMMSettingsFrameRow{row}Plus")
        for _ in range(5):
            self.click("UMMSettingsFrameRow4Minus")
        self.assertEqual([self.value(i) for i in range(1, 7)], ["0.3 s", "0.7 s", "25 mails", "0 s", "4x", "1.05"])
        self.click("UMMSettingsFrameSpeedDefaults")
        self.assertEqual([self.value(i) for i in range(1, 7)], ["0.2 s", "0.6 s", "20 mails", "5 s", "3x", "1.05"],
                         "Default speeds leaves the window scale alone")
        for _ in range(4):
            self.click("UMMSettingsFrameRow3Minus")
        self.assertEqual(self.value(3), "never")
        # a number stops at the ends of its range
        for _ in range(20):
            self.click("UMMSettingsFrameRow5Plus")
        self.assertEqual(self.value(5), "10x")

    def test_every_row_box_and_button_has_a_tooltip(self):
        names = [f"Row{i}" for i in range(1, 7)] + [f"Check{i}" for i in range(1, 9)] + [f"Preset{i}" for i in range(1, 11)]
        names += ["SpeedDefaults", "SavePresets", *self.TOOLS]
        for name in names:
            title, lines = self.tip(f"UMMSettingsFrame{name}")
            self.assertTrue(title and lines and len(lines[0]) > 20, name)
        title, lines = self.tip("UMMSettingsFrameRow2")
        self.assertEqual(title, "Send safely: wait between mails")
        self.assertEqual(lines[1], "Default: 0.6 s. Now: 0.6 s.")
        # the - and + buttons show their row's tooltip, with the number as it is now
        self.click("UMMSettingsFrameRow2Plus")
        title, lines = self.tip("UMMSettingsFrameRow2Plus")
        self.assertEqual((title, lines[1]), ("Send safely: wait between mails", "Default: 0.6 s. Now: 0.7 s."))

    # tick box: its text, ticked at first, the setting, and the command that changes it too
    CHECKS = {
        1: ("Wait for item in send slot", True, "UMMSettings:Get('NoSlotCheck') ~= true", "slotcheck {}"),
        3: ("Mail events in chat", False, "UMMTrace.live == true", "trace {}"),
        4: ("Mail shortcuts", True, "UMMSettings:ShortcutsEnabled()", "shortcuts {}"),
        5: ("Classic mail window", False, "UMMUIStyle() == 'classic'", None),
        6: ("Open name list by itself", True, "UMMAutoNameList()", "namelist {}"),
        7: ("Use gold from the inbox", True, "UMMUseInboxGold()", "inboxgold {}"),
        8: ("Ask before returning mail", True, "UMMAskReturn()", "askreturn {}"),
    }

    def test_every_tick_box_shows_its_setting_and_changes_it_like_its_command(self):
        for i, (text, start, now, command) in self.CHECKS.items():
            box = f"UMMSettingsFrameCheck{i}"
            with self.subTest(text):
                self.assertEqual(self.label(box), text)
                self.assertEqual((self.ticked(box), self.lua.eval(now)), (start, start))
                self.click(box)
                self.assertEqual((self.ticked(box), self.lua.eval(now)), (not start, not start))
                if command:
                    self.command(command.format("on" if start else "off"))
                else:
                    self.command("ui modern")
                self.assertEqual((self.ticked(box), self.lua.eval(now)), (start, start), "the open window follows the command")
        # sound: on once the new-mail setting says so
        self.assertEqual(self.label("UMMSettingsFrameCheck2"), "Sound on new mail")
        was = self.setting("AudioWarning")
        self.click("UMMSettingsFrameCheck2")
        self.assertEqual((self.setting("AudioWarning"), self.ticked("UMMSettingsFrameCheck2")), (not was, not was))

    def test_commands_and_other_clicks_show_at_once_and_leave_an_edited_preset_alone(self):
        self.command("delay 1.5")
        self.assertEqual(self.value(2), "1.5 s")
        self.type("UMMSettingsFramePreset3", "77000000")
        self.assertEqual(self.note(), "Not saved yet: press Enter or click Save presets.")
        self.command("batch 10 9")
        self.click("UMMSettingsFrameCheck4")
        self.assertEqual((self.value(3), self.value(4), self.presets()[2]), ("10 mails", "9 s", "77,000,000"))
        self.assertEqual(self.lua.eval("UMMSettings:GoldPreset(3)"), 10_000_000, "nothing is saved yet")
        # closed without saving: what is saved stands there the next time
        self.g.UMMSettingsFrame.Hide(self.g.UMMSettingsFrame)
        self.settings()
        self.assertEqual(self.presets()[2], "10,000,000")
        self.assertIn("Shared across your characters.", self.note())

    def test_ten_gold_presets_are_edited_with_commas_and_saved_together(self):
        self.assertEqual(self.presets(), ["100,000", "1,000,000", "10,000,000", "50,000,000", "100,000,000", "200,000,000",
                                          "250,000,000", "500,000,000", "750,000,000", "999,999,999"])
        self.open()
        self.page("compose")
        first = "UMMSettingsFramePreset1"
        self.click_box(first)
        self.g[first].HighlightText(self.g[first], 7, 7)
        self.g.ummTypeKeys(first, "000")
        self.step()
        self.assertEqual(self.presets()[0], "100,000,000")
        self.type(first, "")
        self.g.ummTypeKeys(first, "2500000")
        self.step()
        self.assertEqual(self.presets()[0], "2,500,000", "commas come while typing")
        self.type("UMMSettingsFramePreset2", "")
        self.assertEqual(self.g.UMMSettingsFramePreset2.ummHint.text, "no button")
        self.assertEqual(self.label("UMMModernComposePreset1"), "+100,000", "the page changes with Save")
        self.click("UMMSettingsFrameSavePresets")
        self.assertEqual(self.note(), "Gold presets saved.")
        self.assertEqual((self.setting("GoldPreset1"), self.setting("GoldPreset2"), self.setting("GoldPreset3")),
                         (2_500_000, False, None), "only what differs from the defaults is saved")
        self.assertEqual(self.label("UMMModernComposePreset1"), "+2,500,000")
        self.assertEqual(self.label("UMMModernComposePreset2"), "+10,000,000", "an empty preset has no button")
        self.assertFalse(self.shown("UMMModernComposePreset10"))

        # 0 is no amount: nothing is saved, and the line says which one
        self.type("UMMSettingsFramePreset4", "0")
        self.type("UMMSettingsFramePreset5", "5")
        self.h.script("UMMSettingsFramePreset5", "OnEnterPressed")
        self.assertEqual(self.note(), "Gold preset 4: Enter whole gold amounts from 1 to 999,999,999.")
        self.assertEqual(self.lua.eval("UMMSettings:GoldPreset(5)"), 100_000_000)
        self.type("UMMSettingsFramePreset4", "4")
        self.h.script("UMMSettingsFramePreset4", "OnEnterPressed")
        self.assertEqual(self.note(), "Gold presets saved.")
        self.assertIsNone(self.g.ummFocused(), "Enter saves and leaves the box")
        self.assertEqual((self.lua.eval("UMMSettings:GoldPreset(4)"), self.lua.eval("UMMSettings:GoldPreset(5)")), (4, 5))

        # Escape takes the typing back
        self.type("UMMSettingsFramePreset6", "123")
        self.h.script("UMMSettingsFramePreset6", "OnEscapePressed")
        self.assertEqual(self.presets()[5], "200,000,000")
        # Tab goes round the ten boxes
        self.click_box("UMMSettingsFramePreset10")
        self.h.script("UMMSettingsFramePreset10", "OnTabPressed")
        self.assertEqual(self.g.ummFocused(), first)

    def test_a_pasted_amount_gets_its_commas_and_stops_at_what_a_mail_holds(self):
        name = "UMMSettingsFramePreset3"
        self.click_box(name)
        self.g.UMMModern_Skin().SelectAll(self.g[name])
        self.g.ummPaste(name, "25000000")
        self.step()
        self.assertEqual(self.presets()[2], "25,000,000")
        self.g.UMMModern_Skin().SelectAll(self.g[name])
        self.g.ummPaste(name, "12345678901")
        self.step()
        self.assertEqual(self.presets()[2], "999,999,999")

    def test_forgetting_the_own_characters_asks_first(self):
        self.lua.execute('UMMConfig.Characters = { "SenderOne", "AltOne", "AltTwo" }')
        characters = lambda: list(self.g.UMMConfig.Characters.values())
        self.assertEqual((self.visible(self.TOOLS), self.visible(self.QUESTION)), ([True] * 4, [False] * 3))
        reset = self.g.UMMSettingsFrameReset
        place = tuple(reset.GetPos(reset)), tuple(reset.GetRealSize(reset))
        self.click("UMMSettingsFrameReset")
        self.assertEqual((self.visible(self.TOOLS), self.visible(self.QUESTION)), ([False] * 4, [True] * 3))
        self.assertEqual(self.g.UMMSettingsFrameConfirmText.text, "Forget the list of your characters on this server?")
        self.assertEqual((self.label("UMMSettingsFrameConfirmYes"), self.label("UMMSettingsFrameConfirmNo")), ("Yes", "No"))
        # No takes the clicked button's place, so a double click cannot say yes
        no = self.g.UMMSettingsFrameConfirmNo
        self.assertEqual((tuple(no.GetPos(no)), tuple(no.GetRealSize(no))), place)
        self.click("UMMSettingsFrameConfirmNo")
        self.assertEqual((self.visible(self.TOOLS), self.visible(self.QUESTION)), ([True] * 4, [False] * 3))
        self.assertEqual(characters(), ["SenderOne", "AltOne", "AltTwo"])
        self.click("UMMSettingsFrameReset")
        self.g.UMMSettingsFrame.Hide(self.g.UMMSettingsFrame)   # closing the window answers no
        self.settings()
        self.assertEqual((self.visible(self.TOOLS), self.visible(self.QUESTION)), ([True] * 4, [False] * 3))
        self.assertEqual(characters(), ["SenderOne", "AltOne", "AltTwo"])
        self.click("UMMSettingsFrameReset")
        self.click("UMMSettingsFrameConfirmYes")
        self.assertEqual(characters(), ["SenderOne"])
        self.assertIn("List of own characters has been reset.", self.chat()[-1])
        self.assertEqual(self.visible(self.TOOLS), [True] * 4)

    def test_all_defaults_asks_first_and_puts_every_setting_of_the_window_back(self):
        self.lua.execute('UMMConfig.RecentByServer = { Testserver = { "Pal", "Buddy" } }')
        self.command("gold 1 2 -")
        self.command("scale 1.3")
        for row in range(1, 6):
            self.click(f"UMMSettingsFrameRow{row}Plus")
        if self.setting("AudioWarning") is not False:
            self.click("UMMSettingsFrameCheck2")
        for i in self.CHECKS:
            self.click(f"UMMSettingsFrameCheck{i}")
        self.click("UMMSettingsFrameDefaults")
        self.assertEqual(self.g.UMMSettingsFrameConfirmText.text, "Put every setting in this window back to its default?")
        defaults = self.g.UMMSettingsFrameDefaults
        no = self.g.UMMSettingsFrameConfirmNo
        self.assertEqual(tuple(no.GetPos(no)), tuple(defaults.GetPos(defaults)))
        self.assertEqual(self.setting("GoldPreset1"), 1, "nothing before the yes")
        self.click("UMMSettingsFrameConfirmYes")
        self.assertEqual([self.value(i) for i in range(1, 7)], ["0.2 s", "0.6 s", "20 mails", "5 s", "3x", "1.00"])
        self.assertEqual(self.presets()[:3], ["100,000", "1,000,000", "10,000,000"])
        for i, (text, start, now, _) in self.CHECKS.items():
            self.assertEqual((self.ticked(f"UMMSettingsFrameCheck{i}"), self.lua.eval(now)), (start, start), text)
        self.assertTrue(self.setting("AudioWarning"))
        self.assertTrue(self.ticked("UMMSettingsFrameCheck2"))
        self.assertIn("every setting is back to its default", self.chat()[-1])
        # names are no setting: they stay
        self.assertEqual(list(self.lua.eval("UMMSettings:History()").values()), ["Pal", "Buddy"])

    def test_umm_and_the_gear_open_and_close_it(self):
        self.command("")
        self.assertFalse(self.shown("UMMSettingsFrame"))
        self.command("")
        self.assertTrue(self.shown("UMMSettingsFrame"))
        self.open()
        self.click("UMMModernGear")
        self.assertFalse(self.shown("UMMSettingsFrame"))
        self.click("UMMModernGear")
        self.assertTrue(self.shown("UMMSettingsFrame"))
        self.click("UMMSettingsFrameClose")
        self.assertFalse(self.shown("UMMSettingsFrame"))


class ComposeTests(ModernWindowFixture, unittest.TestCase):
    def test_gold_typed_beside_cod_goes_to_the_to_name(self):
        """In game, gold typed in the box beside C.O.D. was taken as a C.O.D. price and ticked C.O.D.
        by itself, so "Done: 1 of 1 mails sent" went without the gold. That box is the gold for To."""
        self.g.ummSetMoney(600_000_000)
        self.open()
        self.page("compose")
        self.g.ummTypeKeys("UMMModernComposeTo", "Alt1")
        self.h.script("UMMModernComposeTo", "OnEnterPressed")
        self.step()
        self.assertEqual(self.g.ummFocused(), "UMMModernComposeMoney", "a name chosen: the gold comes next")
        self.g.ummTypeKeys("UMMModernComposeMoney", "500000000")
        self.step(0.1)   # the commas, then the plan
        money = self.g.UMMModernComposeMoney
        self.assertEqual(money.text, "500,000,000")
        self.assertFalse(self.ticked("UMMModernComposeCOD"), "typing gold never ticks C.O.D.")
        self.assertEqual(self.g.UMMModernComposeSubject.text, "Money: 500,000,000")
        self.assertIn("1 mail to Alt1 (500,000,000 gold)", self.texts("UMMModernCompose"))
        side = self.texts("UMMModernSide")
        self.assertIn("600,000,000", side)
        self.assertIn("no gold mails", side)
        self.assertEqual(self.steps(), ["1. | Gold | 500,000,000"])
        self.assertEqual(self.label("UMMModernComposeSend"), "Send")

        self.click("UMMModernComposeSend")
        self.assertTrue(self.shown("UMMModernReview"), "gold always shows the list first")
        self.assertEqual(self.review_lines(), ["1. | Gold to Alt1 | 500,000,000"])
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "subject", "money", "cod"),
                         [("Alt1", "Money: 500,000,000", 500_000_000, 0)])
        self.assertEqual(self.status(), "Done: the mail is sent.")
        self.assertEqual(money.text, "", "sent: the gold box empties")
        self.assertEqual(self.g.ummMoney, 100_000_000)

    def test_gold_in_the_box_rides_with_the_text(self):
        self.g.ummSetMoney(10_000_000)
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        self.type("UMMModernComposeSubject", "Rent")
        self.type("UMMModernComposeBody", "For the house")
        self.type("UMMModernComposeMoney", "2000000")
        self.step()
        self.assertIn("1 mail to Alt1 (2,000,000 gold)", self.texts("UMMModernCompose"))
        self.assertEqual(self.steps(), ["1. | Gold + the text | 2,000,000"])
        self.click("UMMModernComposeSend")
        self.assertEqual(self.review_lines(), ["1. | Gold to Alt1 + the text | 2,000,000"])
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "subject", "body", "money"),
                         [("Alt1", "Rent", "For the house", 2_000_000)])

    def test_more_gold_than_one_mail_holds_goes_out_in_several_from_the_inbox_too(self):
        self.lua.execute('ummSetMoney(400000000); for i = 1, 3 do ummMail("Bank", 999999999, { subject = "Cap "..i }) end')
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        self.type("UMMModernComposeMoney", "2500000000")
        self.step()
        self.assertEqual(self.g.UMMModernComposeMoney.text, "2,500,000,000")
        compose = self.texts("UMMModernCompose")
        self.assertIn("4 mails to Alt1 (2,500,000,000 gold)", compose)
        self.assertIn("Takes the gold out of 3 inbox mails, one at a time.", compose)
        self.assertEqual(self.steps(), [
            "1. | Gold | 400,000,000", "2. | Take from Bank's mail | +999,999,999", "3. | Gold | 999,999,999",
            "4. | Take from Bank's mail | +999,999,999", "5. | Gold | 999,999,999",
            "6. | Take from Bank's mail | +999,999,999", "7. | Gold | 100,000,002"])
        self.assertEqual(self.label("UMMModernComposeSend"), "Send 4 mails")
        self.click("UMMModernComposeSend")
        self.assertIn("Mails: 4. Times gold is taken from the inbox: 3. All in this order; "
                      "Stop (bottom right) ends after the mail on its way.", self.texts("UMMModernReview"))
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "money"),
                         [("Alt1", 400_000_000), ("Alt1", CAP), ("Alt1", CAP), ("Alt1", 100_000_002)])
        self.assertEqual(sum(money for (money,) in self.delivered("money")), 2_500_000_000)
        self.assertLessEqual(self.g.ummMaxMoney, CAP)
        self.assertEqual(self.g.UMMModernComposeMoney.text, "")

    def test_gold_left_after_a_stop_and_gold_typed_meanwhile(self):
        def send(typed=None):
            """A gold cap in two mails (the 400 on hand block the inbox's one), stopped after the first."""
            self.lua.execute('ummDelivered = {}; ummInbox = {}; ummSetMoney(400); ummMail("Bank", 999999999, { subject = "Cap" })')
            self.open()
            self.page("compose")
            self.type("UMMModernComposeTo", "Alt1")
            self.type("UMMModernComposeMoney", str(CAP))
            self.step()
            self.click("UMMModernComposeSend")
            self.assertEqual(self.review_lines()[0], "1. | Gold to Alt1 | 400")
            self.click("UMMModernReviewGo")
            if typed:
                self.type("UMMModernComposeMoney", typed)
            self.until("#ummDelivered == 1")
            self.click("UMMModernStop")
            self.until("not UMMQueue:Busy()")
            self.step(1)
            self.assertEqual(self.delivered("money"), [(400,)])
            left = self.g.UMMModernComposeMoney.text
            self.close()
            return left
        self.assertEqual(send(), "999,999,599")
        self.assertEqual(send("5000"), "5,000", "typed while it ran: not touched")

    def test_the_tick_on_the_right_keeps_the_inbox_gold_out_of_it(self):
        self.lua.execute('ummSetMoney(1000); ummMail("Bank", 5000, { subject = "Savings" })')
        self.open()
        self.page("compose")
        self.assertTrue(self.ticked("UMMModernSideInbox"))
        self.assertIn("5,000 in 1 mail", self.texts("UMMModernSide"))
        self.type("UMMModernComposeTo", "Alt1")
        self.type("UMMModernComposeMoney", "4000")
        self.step()
        self.assertIn("Takes the gold out of 1 inbox mail.", self.texts("UMMModernCompose"))
        self.assertTrue(self.enabled("UMMModernComposeSend"))
        self.click("UMMModernSideInbox")
        self.step()
        self.assertFalse(self.ticked("UMMModernSideInbox"))
        self.assertIs(self.setting("UseInboxGold"), False)
        compose = self.texts("UMMModernCompose")
        self.assertIn("Not enough gold on this character: 3,000 short.", compose)
        self.assertIn("The tick on the right lets Send use the inbox's gold too.", compose)
        self.assertFalse(self.enabled("UMMModernComposeSend"))
        self.command("inboxgold on")   # the settings window's tick box and this one are one setting
        self.assertTrue(self.ticked("UMMModernSideInbox"))
        self.assertTrue(self.enabled("UMMModernComposeSend"))

    def test_cod_starts_off_never_ticks_itself_and_switching_empties_the_box(self):
        self.lua.execute('ummItem(1, "Herb", 5)')
        self.open()
        self.page("compose")
        money = self.g.UMMModernComposeMoney
        self.assertFalse(self.ticked("UMMModernComposeCOD"))
        self.assertEqual(money.ummHint.text, "gold to send")
        self.type("UMMModernComposeTo", "Alt1")
        self.g.ummCursor = 1001
        self.click("UMMModernComposeAdd")
        self.type("UMMModernComposeMoney", "1000")
        self.click("UMMModernComposeCOD")
        self.assertTrue(self.ticked("UMMModernComposeCOD"))
        self.assertEqual(money.text, "", "the gold to send is not a price: switching empties the box")
        self.assertEqual(money.ummHint.text, "price per item")
        self.assertEqual(self.g.ummFocused(), "UMMModernComposeMoney")
        self.assertIn("Enter the C.O.D. price.", self.texts("UMMModernCompose"))
        self.type("UMMModernComposeMoney", "2500")
        self.step()
        self.assertIn("C.O.D. 2,500 on each item mail.", self.texts("UMMModernCompose"))
        self.assertEqual(self.steps(), ["1. | Herb (5) | C.O.D. 2,500"])
        self.type("UMMModernComposeMoney", "12345678901")   # no mail asks for more than this
        self.step()
        self.assertEqual(money.text, "999,999,999")
        self.click("UMMModernComposeCOD")
        self.assertFalse(self.ticked("UMMModernComposeCOD"))
        self.assertEqual(money.text, "")
        self.type("UMMModernComposeMoney", "700")
        self.step()
        self.assertFalse(self.ticked("UMMModernComposeCOD"), "and it stays off while gold is typed")
        self.assertEqual(money.text, "700")

        self.click("UMMModernComposeCOD")
        self.type("UMMModernComposeMoney", "2500")
        self.step()
        self.click("UMMModernComposeSend")
        self.assertFalse(self.shown("UMMModernReview"), "one item mail goes at once")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "item", "money", "cod"), [("Alt1", "Herb", 0, 2500)])
        self.assertFalse(self.ticked("UMMModernComposeCOD"), "sent: C.O.D. is off again")

        # closing the mailbox turns it off too
        self.click("UMMModernComposeCOD")
        self.assertTrue(self.ticked("UMMModernComposeCOD"))
        self.assertIn("C.O.D. needs an item.", self.texts("UMMModernCompose"))
        self.close()
        self.open()
        self.page("compose")
        self.assertFalse(self.ticked("UMMModernComposeCOD"))
        self.assertEqual(money.ummHint.text, "gold to send")

    def presets_shown(self):
        return [self.label(f"UMMModernComposePreset{i}") for i in range(1, 11) if self.shown(f"UMMModernComposePreset{i}")]

    def sum_line(self):
        return [text for text in self.texts("UMMModernCompose") if text.startswith("Added up")]

    def test_presets_add_to_the_gold_box_and_a_right_click_takes_them_off(self):
        self.open()
        self.page("compose")
        money = self.g.UMMModernComposeMoney
        self.assertEqual(self.presets_shown(), ["+100,000", "+1,000,000", "+10,000,000", "+50,000,000", "+100,000,000",
                                                "+200,000,000", "+250,000,000", "+500,000,000", "+750,000,000", "+999,999,999"])
        self.click("UMMModernComposePreset2")
        self.assertEqual((money.text, self.sum_line()), ("1,000,000", []))
        self.assertEqual(self.g.UMMModernComposeSubject.text, "Money: 1,000,000")
        self.click("UMMModernComposePreset2")
        self.click("UMMModernComposePreset3")
        self.click("UMMModernComposePreset1")
        self.assertEqual((money.text, self.sum_line()), ("12,100,000", ["Added up: 10,000,000 + 2 × 1,000,000 + 100,000"]))
        self.right("UMMModernComposePreset2")
        self.assertEqual((money.text, self.sum_line()), ("11,100,000", ["Added up: 10,000,000 + 1,000,000 + 100,000"]))
        self.right("UMMModernComposePreset4")
        self.assertEqual(money.text, "11,100,000")
        self.assertEqual(self.status(), "The box holds less than 50,000,000.")
        # an amount typed by hand counts too, and a preset goes on top of it
        self.type("UMMModernComposeMoney", "2500")
        self.assertEqual(self.sum_line(), [])
        self.click("UMMModernComposePreset1")
        self.assertEqual((money.text, self.sum_line()), ("102,500", ["Added up: 100,000 + 2,500"]))
        self.right("UMMModernComposePreset1")
        self.assertEqual((money.text, self.sum_line()), ("2,500", []))
        self.click("UMMModernComposeClear")
        self.assertEqual((money.text, money.ummHint.text), ("", "gold to send"))
        # one box: at most 99,999,999,999
        self.type("UMMModernComposeMoney", "99999999999")
        self.click("UMMModernComposePreset1")
        self.assertEqual(money.text, "99,999,999,999")
        self.assertEqual(self.status(), "99,999,999,999 is the most the box takes.")
        tip = self.g.UMMModernComposePreset1.ummTip
        self.assertEqual(list(tip(self.g.UMMModernComposePreset1).values()),
                         ["Click: adds 100,000 to the gold box. Right click: takes it off again."])

    def sums_shown(self):
        return [self.label(f"UMMModernComposeSum{k}") for k in range(1, 9) if self.shown(f"UMMModernComposeSum{k}")]

    def test_plus_keeps_an_amount_as_a_tab_of_its_own_mail_and_its_minus_takes_it_off(self):
        self.lua.execute('ummSetMoney(100000000)')
        self.open()
        self.page("compose")
        money = self.g.UMMModernComposeMoney
        body = lambda: self.g.UMMModernComposeBody.height
        full = body()
        self.type("UMMModernComposeTo", "Alt1")
        self.click("UMMModernComposeAddSum")
        self.assertEqual(self.status(), "Enter an amount first, then + keeps it as its own mail.")
        self.assertEqual(self.sums_shown(), [])
        self.type("UMMModernComposeMoney", "1000000")
        self.click("UMMModernComposeAddSum")
        self.assertEqual((money.text, self.sums_shown()), ("", ["1,000,000"]))
        self.assertEqual(self.g.ummFocused(), "UMMModernComposeMoney", "ready for the next amount")
        self.assertEqual(body(), full - 24, "the row of tabs takes its room from the text")
        self.assertEqual(self.g.UMMModernComposeSubject.text, "Money: 1,000,000")
        self.type("UMMModernComposeMoney", "2000000")
        self.click("UMMModernComposeAddSum")
        self.click("UMMModernComposePreset1")
        self.click("UMMModernComposeAddSum")
        self.type("UMMModernComposeMoney", "500")
        self.step()
        self.assertEqual(self.sums_shown(), ["1,000,000", "2,000,000", "100,000"])
        # the tabs stand in one row under the gold box, the presets under them
        _, tab_y = self.g.UMMModernComposeSum1.GetPos(self.g.UMMModernComposeSum1)
        _, box_y = money.GetPos(money)
        _, preset_y = self.g.UMMModernComposePreset1.GetPos(self.g.UMMModernComposePreset1)
        self.assertLess(box_y, tab_y)
        self.assertLess(tab_y, preset_y)
        tip = self.g.UMMModernComposeSum2.ummTip
        self.assertEqual(list(tip(self.g.UMMModernComposeSum2).values()),
                         ["2,000,000 gold in a mail of its own. Click: takes this sum off again."])
        # the - of a tab takes that sum off
        self.click("UMMModernComposeSum2")
        self.assertEqual(self.sums_shown(), ["1,000,000", "100,000"])
        self.assertEqual(self.steps(), ["1. | Gold | 1,000,000", "2. | Gold | 100,000", "3. | Gold | 500"])
        self.click("UMMModernComposeSend")
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "money"), [("Alt1", 1_000_000), ("Alt1", 100_000), ("Alt1", 500)])
        self.assertEqual((money.text, self.sums_shown()), ("", []))
        self.assertEqual(body(), full, "no tabs, no row")

    def test_a_sum_of_its_own_keeps_the_text_out_of_its_mail_only_when_there_is_more(self):
        self.lua.execute('ummSetMoney(100000000)')
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        self.type("UMMModernComposeSubject", "Rent")
        self.type("UMMModernComposeBody", "For the house")
        self.type("UMMModernComposeMoney", "2000000")
        self.click("UMMModernComposeAddSum")
        self.type("UMMModernComposeMoney", "300")
        self.step()
        self.assertEqual(self.steps(), ["1. | Gold + the text | 2,000,000", "2. | Gold | 300"])
        # C.O.D. makes the box a price: the + has nothing to keep, the sums stay gold
        self.click("UMMModernComposeCOD")
        self.assertFalse(self.enabled("UMMModernComposeAddSum"))
        self.assertEqual(self.sums_shown(), ["2,000,000"])
        self.click("UMMModernComposeCOD")
        self.assertTrue(self.enabled("UMMModernComposeAddSum"))
        # Clear empties the sums with the rest
        self.click("UMMModernComposeReset")
        self.assertEqual(self.sums_shown(), [])

    def test_with_cod_ticked_the_presets_make_the_price(self):
        self.open()
        self.page("compose")
        self.click("UMMModernComposeCOD")
        self.click("UMMModernComposePreset1")
        self.click("UMMModernComposePreset1")
        self.assertTrue(self.ticked("UMMModernComposeCOD"))
        self.assertEqual(self.g.UMMModernComposeMoney.text, "200,000")
        self.click("UMMModernComposePreset10")
        self.assertEqual(self.g.UMMModernComposeMoney.text, "200,000", "a price is at most 999,999,999")
        self.assertEqual(self.status(), "999,999,999 is the most the box takes.")
        self.assertEqual(list(self.g.UMMModernComposePreset1.ummTip(self.g.UMMModernComposePreset1).values()),
                         ["Click: adds 100,000 to the C.O.D. price. Right click: takes it off again."])

    def test_the_preset_buttons_follow_the_settings(self):
        self.open()
        self.page("compose")
        self.command("gold 250000 - 2000000")
        self.assertEqual(self.presets_shown()[:3], ["+250,000", "+2,000,000", "+50,000,000"], "changed ones show at once, an empty one goes")
        self.assertEqual(len(self.presets_shown()), 9)
        self.click("UMMModernComposePreset2")
        self.assertEqual(self.g.UMMModernComposeMoney.text, "2,000,000", "each button adds what it shows")
        body = lambda: self.g.UMMModernComposeBody.height
        full = body()
        self.command("gold 1 2 3 - - - - - - -")
        self.assertEqual(self.presets_shown(), ["+1", "+2", "+3"])
        self.assertEqual(body(), full + 24, "one row less: the text gets its room")
        self.command("shortcuts off")
        for name in [f"UMMModernComposePreset{i}" for i in range(1, 11)] + ["UMMModernComposeLast", "UMMModernComposePresets"]:
            self.assertFalse(self.shown(name), f"{name} follows Mail shortcuts")
        self.assertEqual(body(), full + 48)
        self.page("mass")
        self.assertFalse(self.shown("UMMModernMassLast"))
        self.command("shortcuts on")
        self.assertTrue(self.shown("UMMModernMassLast"))
        self.page("compose")
        self.assertEqual(self.presets_shown(), ["+1", "+2", "+3"])
        self.click("UMMModernComposePresets")
        self.assertTrue(self.shown("UMMSettingsFrame"), "the gear beside them opens their amounts")

    def test_items_and_long_text_go_as_numbered_mails_to_one_name(self):
        self.lua.execute('ummItem(1, "Herb", 5); ummItem(2, "Ore", 1)')
        text = " ".join(f"line{i:04d}" for i in range(500))
        self.open()
        self.page("compose")
        self.g.ummCursor = 1001
        self.click("UMMModernComposeAdd")
        self.assertIsNone(self.g.ummCursor, "the item goes back into its bag slot")
        self.g.ummCursor = 1002
        self.event("UMMModernComposeAdd", "OnReceiveDrag")
        self.step()
        self.assertTrue(self.shown("UMMModernComposeSlot2"))
        self.assertEqual(self.g.UMMModernComposeSlot1.ummCount.text, "5")

        self.type("UMMModernComposeTo", "Alt1")
        self.type("UMMModernComposeSubject", "Hello")
        self.type("UMMModernComposeBody", text)
        compose = self.texts("UMMModernCompose")
        self.assertIn("4,499 letters: 3 mails, numbered in the subject", compose)
        self.assertIn("3 mails to Alt1 (2 with an item, text in 3 parts)", compose)
        self.assertIn("your character", compose)

        self.click("UMMModernComposeSend")
        self.assertEqual(self.review_lines(), ["1. | Herb (5) to Alt1 + text 1/3", "2. | Ore to Alt1 + text 2/3",
                                               "3. | Text 3/3 to Alt1"])
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        sent = self.delivered("recipient", "subject", "item")
        self.assertEqual(sent, [("Alt1", "Hello (1/3)", "Herb"), ("Alt1", "Hello (2/3)", "Ore"), ("Alt1", "Hello (3/3)", None)])
        bodies = [body for (body,) in self.delivered("body")]
        self.assertTrue(all(len(body.encode()) <= 2000 for body in bodies))
        self.assertEqual(" ".join(bodies), text)
        self.assertEqual(self.g.UMMModernComposeTo.text, "Alt1", "To stays for the next mail")
        self.assertEqual(self.g.UMMModernComposeBody.text, "")
        self.assertFalse(self.shown("UMMModernComposeSlot1"))
        self.assertEqual(self.g.UMMSettings.LastRecipient(self.g.UMMSettings), "Alt1")

    def test_a_click_that_drops_an_item_adds_it_once_and_a_plain_click_takes_it_out(self):
        self.lua.execute('ummItem(1, "Herb", 5); ummItem(2, "Ore", 1)')
        self.open()
        self.page("compose")

        def press(name):
            self.g.key = "LBUTTON"
            for event in ("OnMouseDown", "OnMouseUp", "OnClick"):
                self.event(name, event)
            self.step()

        self.g.ummCursor = 1001
        press("UMMModernComposeAdd")
        self.assertTrue(self.shown("UMMModernComposeSlot1"))
        self.assertFalse(self.shown("UMMModernComposeSlot2"))
        self.assertIsNone(self.g.ummCursor)
        self.g.ummCursor = 1002
        press("UMMModernComposeSlot1")   # a carried item clicked onto an item takes its place
        self.assertEqual(self.g.UMMModernComposeSlot1.ummIcon.texture, "Icons/Ore")
        self.assertFalse(self.shown("UMMModernComposeSlot2"))
        self.assertIsNone(self.g.ummCursor)
        press("UMMModernComposeSlot1")
        self.assertFalse(self.shown("UMMModernComposeSlot1"))
        self.assertIn("Write a mail, drop items on +, or enter gold.", self.texts("UMMModernCompose"))

    def test_an_item_in_the_arcane_transmutor_can_be_dropped_in_and_sent(self):
        # the transmutor keeps its items in body slots 51-60, outside the 180 bag slots
        self.lua.execute('ummItem(1, "Herb", 5); ummBoxItem(53, "Mana Stone", 1)')
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        self.g.ummCursor = 53
        self.click("UMMModernComposeAdd")
        self.assertTrue(self.shown("UMMModernComposeSlot1"))
        self.assertEqual(self.g.UMMModernComposeSlot1.ummIcon.texture, "Icons/Mana Stone")
        self.assertIsNone(self.g.ummCursor, "the item went back into the transmutor")
        self.assertEqual(self.g.UMMModernComposeSubject.text, "Mana Stone")
        self.click("UMMModernComposeSend")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "slot", "item"), [("Alt1", 53, "Mana Stone")])
        self.assertIsNone(self.lua.eval("ummBox[53]"))

    def test_a_transmutor_item_taken_back_to_the_bag_is_sent_from_its_bag_slot(self):
        self.lua.execute('ummBoxItem(51, "Mana Stone", 1)')
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        self.g.ummCursor = 51
        self.click("UMMModernComposeAdd")
        self.assertTrue(self.shown("UMMModernComposeSlot1"))
        # out of the transmutor into bag slot 7
        self.lua.execute('ummBagSlots[7], ummBox[51] = ummBox[51], nil; UMMMasterFrame_OnEvent("PLAYER_BAG_CHANGED")')
        self.step(0.2)
        self.assertTrue(self.shown("UMMModernComposeSlot1"), "the mail followed the item")
        self.click("UMMModernComposeSend")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("slot", "item"), [(1007, "Mana Stone")])

    def test_a_planned_transmutor_item_moved_to_the_bag_before_its_turn_still_goes(self):
        self.lua.execute('ummItem(1, "Herb", 5); ummBoxItem(52, "Mana Stone", 1)')
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        for slot in (1001, 52):
            self.g.ummCursor = slot
            self.click("UMMModernComposeAdd")
        self.click("UMMModernComposeSend")
        self.click("UMMModernReviewGo")
        self.until("#ummDelivered == 1")
        self.lua.execute('ummBagSlots[9], ummBox[52] = ummBox[52], nil')
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("slot", "item"), [(1001, "Herb"), (1009, "Mana Stone")])

    def test_the_subject_takes_the_first_item_or_gold_until_one_is_typed(self):
        self.lua.execute('ummItem(1, "Herb", 5); ummItem(2, "Ore", 1); ummSetMoney(1000000)')
        self.open()
        self.page("compose")
        subject = self.g.UMMModernComposeSubject
        self.type("UMMModernComposeTo", "Alt1")
        self.h.script("UMMModernComposeTo", "OnEnterPressed")
        self.step()
        self.assertEqual(self.g.ummFocused(), "UMMModernComposeMoney", "a name chosen: the gold comes next")
        # an item first: its name
        self.g.ummCursor = 1001
        self.click("UMMModernComposeAdd")
        self.step()
        self.assertEqual(subject.text, "Herb (5)")
        self.type("UMMModernComposeMoney", "400000")
        self.step()
        self.assertEqual(subject.text, "Herb (5)", "the item came first")
        # the item taken out: the gold names the mail now, and keeps doing so when an item comes back
        self.click("UMMModernComposeSlot1")
        self.step()
        self.assertEqual(subject.text, "Money: 400,000")
        self.g.ummCursor = 1002
        self.click("UMMModernComposeAdd")
        self.step()
        self.assertEqual(subject.text, "Money: 400,000")
        # clicking in selects it, so typing replaces it; a typed subject stays
        self.g.UMMModernComposeBody.SetFocus(self.g.UMMModernComposeBody)
        subject.SetFocus(subject)
        self.assertEqual((subject.selStart, subject.caret), (0, len("Money: 400,000")))
        self.type("UMMModernComposeSubject", "For the bank")
        self.type("UMMModernComposeMoney", "50000")
        self.step()
        self.assertEqual(subject.text, "For the bank")
        # emptied while typing, it stays empty until the cursor leaves it
        self.type("UMMModernComposeSubject", "")
        self.step()
        self.assertEqual(subject.text, "")
        self.g.UMMModernComposeBody.SetFocus(self.g.UMMModernComposeBody)
        self.step()
        self.assertEqual(subject.text, "Money: 50,000")
        self.click("UMMModernComposeReset")
        self.step()
        self.assertEqual(subject.text, "")

    def test_a_filled_in_subject_leaves_each_item_its_own_name_and_numbers_text_only_mails(self):
        self.lua.execute('ummItem(1, "Herb", 5); ummItem(2, "Ore", 1)')
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        for slot in (1001, 1002):
            self.g.ummCursor = slot
            self.click("UMMModernComposeAdd")
        self.step()
        self.assertEqual(self.g.UMMModernComposeSubject.text, "Herb (5)")
        self.type("UMMModernComposeBody", " ".join(f"line{i:04d}" for i in range(500)))
        self.step()
        self.click("UMMModernComposeSend")
        self.assertEqual(self.review_lines(), ["1. | Herb (5) to Alt1 + text 1/3", "2. | Ore to Alt1 + text 2/3",
                                               "3. | Text 3/3 to Alt1"])
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("subject", "item"),
                         [("Herb (5)", "Herb"), ("Ore", "Ore"), ("Herb (5) (3/3)", None)])

    def test_a_bound_item_is_known_by_the_games_own_line_in_every_language(self):
        self.lua.execute('''
          ummItem(1, "Ring", 1)
          tip, written, textTable = {}, {}, {}
          function TEXT(key) return textTable[key] or key end
          for i = 1, 4 do
            _G["UMMTooltipTextLeft"..i] = { IsVisible = function() return tip[i] ~= nil end, GetText = function() return written[i] end }
          end
          -- a line that a shorter tooltip leaves out is hidden and keeps its text
          function IsBound(...)
            tip = { ... }
            for i, text in ipairs(tip) do written[i] = text end
            return UMMMailComposer:ItemIsBound(1001) == true
          end
        ''')
        for language, words in WORDS.items():
            words = dict(zip(KEYS, words))
            self.g.textTable = self.lua.table_from(words)
            bound, when_equipped = words["TOOLTIP_SOULBOUND_ALREADY"], words["TOOLTIP_SOULBOUND_EQ"]
            with self.subTest(language=language):
                self.assertTrue(self.g.IsBound("Ring", bound, "Unique"))
                self.assertFalse(self.g.IsBound("Ring", when_equipped, "Unique"), "it can still be mailed")
                self.assertFalse(self.g.IsBound(f"{bound} by Fate", "Unique"), "only its name has the word")
                self.assertTrue(self.g.IsBound("Ring", "Unique", bound))
                self.assertFalse(self.g.IsBound("Ring", "Unique"), "the line of the item before it")
        self.g.textTable = self.lua.table()
        self.assertTrue(self.g.IsBound("Ring", "Bound"), "a client without that text: the word in Locales")
        self.assertFalse(self.g.IsBound("Ring", "Binds when equipped"))

    def test_a_good_item_clears_the_line_about_one_that_could_not_go(self):
        self.lua.execute('ummItem(1, "Bound Ring", 1); ummItem(2, "Herb", 5); '
                         'UMMMailComposer.ItemIsBound = function(_, index) return index == 1001 end')
        self.open()
        self.page("compose")
        self.g.ummCursor = 1001
        self.click("UMMModernComposeAdd")
        self.assertEqual(self.status(), "Bound Ring is bound and can't be mailed.")
        self.assertFalse(self.shown("UMMModernComposeSlot1"))
        self.g.ummCursor = 1002
        self.click("UMMModernComposeAdd")
        self.assertTrue(self.shown("UMMModernComposeSlot1"))
        self.assertEqual(self.status(), "")
        # a line that is about something else stays
        self.g.UMMModern.Status("Done: 3 of 3 mails sent.")
        self.g.ummCursor = 1001
        self.click("UMMModernComposeAdd")
        self.g.UMMModern.Status("Done: 3 of 3 mails sent.")
        self.lua.execute('ummItem(3, "Ore", 1)')
        self.g.ummCursor = 1003
        self.click("UMMModernComposeAdd")
        self.assertEqual(self.status(), "Done: 3 of 3 mails sent.")

    def test_the_name_list_opens_with_a_click_or_typing_and_closes_with_a_click_elsewhere(self):
        self.open()
        self.page("compose")
        self.assertEqual(self.g.ummFocused(), "UMMModernComposeTo", "an empty To gets the cursor")
        self.assertFalse(self.shown("UMMModernPicker"), "but the list waits: it would cover the page")
        self.click_box("UMMModernComposeTo")
        self.assertTrue(self.shown("UMMModernPicker"))
        self.click_box("UMMModernComposeSubject")
        self.assertFalse(self.shown("UMMModernPicker"))
        self.click_box("UMMModernComposeTo")
        self.assertTrue(self.shown("UMMModernPicker"))
        # a click on the page or the window around it, on a button, on another tab
        for name in ("UMMModernFrame", "UMMModernComposeCOD", "UMMModernSideList", "UMMModernTitle"):
            self.click_box("UMMModernComposeTo")
            self.assertTrue(self.shown("UMMModernPicker"), name)
            self.g.key = "LBUTTON"
            self.event(name, "OnMouseDown")
            self.assertFalse(self.shown("UMMModernPicker"), name)
        # clicks in the list itself, on its box and on its button do not count as elsewhere
        self.click_box("UMMModernComposeTo")
        for name in ("UMMModernPicker", "UMMModernPickerChip2", "UMMModernPickerRow1", "UMMModernComposeTo", "UMMModernComposePick"):
            self.event(name, "OnMouseDown")
            self.assertTrue(self.shown("UMMModernPicker"), name)
        self.click("UMMModernPickerChip3")
        self.assertTrue(self.shown("UMMModernPicker"))
        self.assertEqual([self.g[f"UMMModernPickerRow{i}"].ummName.text for i in (1, 2, 3)], ["Alt1", "Alt2", "Alt3"])
        self.click("UMMModernPickerChip1")
        self.h.script("UMMModernComposeTo", "OnEscapePressed")
        self.assertFalse(self.shown("UMMModernPicker"))
        # typing opens it again, and a click into the game world closes it
        self.g.UMMModernComposeTo.SetFocus(self.g.UMMModernComposeTo)
        self.g.ummTypeKeys("UMMModernComposeTo", "al")
        self.assertTrue(self.shown("UMMModernPicker"))
        self.assertEqual(self.g.UMMModernPickerRow1.ummName.text, "Alt1")
        self.g.cursorX, self.g.cursorY = 5, 5
        self.g.UMMModernComposeTo.ClearFocus(self.g.UMMModernComposeTo)
        self.step()
        self.assertFalse(self.shown("UMMModernPicker"))

    def test_the_name_list_can_wait_for_its_button(self):
        self.settings()
        self.assertTrue(self.ticked("UMMSettingsFrameCheck6"))
        self.click("UMMSettingsFrameCheck6")
        self.assertFalse(self.g.UMMAutoNameList())
        self.open()
        self.page("compose")
        self.click_box("UMMModernComposeTo")
        self.assertFalse(self.shown("UMMModernPicker"))
        self.g.ummTypeKeys("UMMModernComposeTo", "Pa")
        self.assertFalse(self.shown("UMMModernPicker"))
        self.click("UMMModernComposePick")
        self.assertTrue(self.shown("UMMModernPicker"))
        self.click("UMMModernComposePick")
        self.assertFalse(self.shown("UMMModernPicker"))
        for page, name in (("mass", "UMMModernMassTo"), ("gold", "UMMModernGoldLine4To")):
            self.page(page)
            self.click_box(name)
            self.assertFalse(self.shown("UMMModernPicker"), name)
        self.command("namelist on")
        self.assertTrue(self.g.UMMAutoNameList())
        self.assertTrue(self.ticked("UMMSettingsFrameCheck6"))
        for page, name in (("mass", "UMMModernMassTo"), ("gold", "UMMModernGoldLine4To"), ("compose", "UMMModernComposeTo")):
            self.page(page)
            self.click_box(name)
            self.assertTrue(self.shown("UMMModernPicker"), name)

    def test_one_plain_mail_goes_without_the_list(self):
        self.open()
        self.page("compose")
        self.g.ummTypeKeys("UMMModernComposeTo", "Pa")
        self.assertEqual(self.g.UMMModernPickerRow1.ummName.text, "Pal")
        self.h.script("UMMModernComposeTo", "OnEnterPressed")
        self.step()
        self.assertEqual(self.g.UMMModernComposeTo.text, "Pal")
        self.assertFalse(self.shown("UMMModernPicker"))
        self.assertEqual(self.g.ummFocused(), "UMMModernComposeMoney", "a name chosen: the gold comes next")
        self.type("UMMModernComposeSubject", "Hi")
        self.type("UMMModernComposeBody", "See you tonight")
        self.assertEqual(self.label("UMMModernComposeSend"), "Send")
        self.assertEqual(self.steps(), ['1. | "Hi"'])
        self.click("UMMModernComposeSend")
        self.assertFalse(self.shown("UMMModernReview"))
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "subject", "body"), [("Pal", "Hi", "See you tonight")])

    def test_enter_takes_the_name_typed_in_full_before_a_longer_one(self):
        self.lua.execute('ummFriends = { { "Pal", true }, { "Palermo", true } }; UMMConfig.RecentByServer = { Testserver = { "Palermo" } }')
        self.open()
        self.page("compose")
        self.g.ummTypeKeys("UMMModernComposeTo", "pal")
        self.assertEqual(self.g.UMMModernPickerRow1.ummName.text, "Palermo", "mailed last: on top")
        self.h.script("UMMModernComposeTo", "OnEnterPressed")
        self.step()
        self.assertEqual(self.g.UMMModernComposeTo.text, "Pal")

    def test_sending_to_this_character_is_stopped_before_it_starts(self):
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "SenderOne")
        self.type("UMMModernComposeSubject", "Me")
        self.assertIn("that is you", self.texts("UMMModernCompose"))
        self.assertIn("You can't send mail to yourself (SenderOne).", self.texts("UMMModernCompose"))
        self.assertFalse(self.g.UMMModernComposeSend.umm.enabled)

    def test_closing_the_mailbox_mid_run_gives_the_item_back_and_keeps_what_was_not_sent(self):
        self.lua.execute('ummItem(1, "Herb", 5); ummItem(2, "Ore", 1); ummItem(3, "Gem", 1)')
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        for slot in (1001, 1002, 1003):
            self.g.ummCursor = slot
            self.click("UMMModernComposeAdd")
        self.click("UMMModernComposeSend")
        self.click("UMMModernReviewGo")
        self.until("#ummDelivered == 1")
        self.until("ummSlot ~= nil")   # the second item sits in the game's send slot
        self.close()
        self.assertFalse(self.g.UMMQueue.Busy(self.g.UMMQueue))
        self.assertIsNone(self.g.ummSlot)
        self.assertIsNone(self.g.ummCursor)
        self.step(1)
        self.assertEqual(len(self.lua_list("ummDelivered")), 1)
        self.open()
        self.page("compose")
        self.assertTrue(self.shown("UMMModernComposeSlot2"))
        self.assertFalse(self.shown("UMMModernComposeSlot3"))
        self.assertEqual(self.g.UMMModernComposeTo.text, "Alt1")



class GoldMailTests(ModernWindowFixture, unittest.TestCase):
    """The Gold mail page: a line per mail, each with a name and an amount."""

    def fill(self, *lines):
        for i, (name, amount) in enumerate(lines, 1):
            if name:
                self.type(f"UMMModernGoldLine{i}To", name)
            if amount:
                self.type(f"UMMModernGoldLine{i}Amount", str(amount))
        self.step()

    def filled(self):
        """The lines with something in them."""
        lines = [(self.g[f"UMMModernGoldLine{i}To"].text, self.g[f"UMMModernGoldLine{i}Amount"].text) for i in range(1, 31)]
        return [line for line in lines if line != ("", "")]

    def open_page(self):
        self.open()
        self.page("gold")

    def page_texts(self):
        return self.texts("UMMModernGoldMail")

    def test_seven_inbox_gold_caps_go_to_seven_characters_without_passing_the_limit(self):
        self.lua.execute('ummSetMoney(50000000); for i = 1, 7 do ummMail("Bank", 999999999, { subject = "Cap "..i }) end')
        self.open_page()
        side = self.texts("UMMModernSide")
        self.assertIn("50,000,000", side)
        self.assertIn("6,999,999,993 in 7 mails", side)
        self.assertIn("999,999,999 ×7", side)

        self.click("UMMModernGoldFill")
        self.assertEqual(self.filled(), [("", "999,999,999")] * 7)
        self.assertIn("Line 1 has gold but no name.", self.page_texts())
        self.assertFalse(self.enabled("UMMModernGoldSend"))
        for i in range(1, 8):
            self.type(f"UMMModernGoldLine{i}To", f"Alt{i}")
        self.assertEqual(self.label("UMMModernGoldSend"), "Send 8 mails")
        self.assertIn("8 gold mails, 6,999,999,993 gold", self.page_texts())
        self.assertEqual(self.steps()[:4], ["1. | Alt7 | 50,000,000", "2. | Take from Bank's mail | +999,999,999",
                                            "3. | Alt1 | 999,999,999", "4. | Take from Bank's mail | +999,999,999"])

        self.click("UMMModernGoldSend")
        self.assertTrue(self.shown("UMMModernReview"))
        self.assertEqual(self.review_lines()[:3], ["1. | Gold to Alt7 | 50,000,000", "2. | Take from Bank's mail | +999,999,999",
                                                   "3. | Gold to Alt1 | 999,999,999"])
        self.assertEqual(len(self.review_lines()), 14, "14 of the 15 steps; the mouse wheel shows the rest")
        self.lua.execute("UMMModernReviewList.ummWheel(nil, -1)")
        self.assertEqual(self.review_lines()[-1], "15. | Gold to Alt7 | 949,999,999")
        self.assertEqual(self.label("UMMModernReviewGo"), "Send 8 mails")
        self.assertEqual(self.lua_list("ummSent"), [], "nothing goes before Send in the list")

        self.click("UMMModernReviewGo")
        self.assertFalse(self.shown("UMMModernReview"))
        self.until("not UMMQueue:Busy()", 120)
        self.assertEqual(self.delivered("recipient", "money"),
                         [("Alt7", 50_000_000)] + [(f"Alt{i}", CAP) for i in range(1, 7)] + [("Alt7", 949_999_999)])
        self.assertEqual(len(self.lua_list("ummTakes")), 7)
        self.assertEqual(self.g.ummMoney, 50_000_000)
        self.assertLessEqual(self.g.ummMaxMoney, CAP)
        self.assertEqual(self.inbox(), [], "the emptied gold mails were deleted")
        self.assertEqual(self.status(), "Done: 8 of 8 mails sent.")
        self.assertEqual(self.filled(), [(f"Alt{i}", "") for i in range(1, 8)], "the gold is out, the names stay for the next time")

        self.page("activity")
        self.assertIn("This session: 8 sent  ·  6,999,999,993 gold sent  ·  gold taken from 7 mails",
                      self.texts("UMMModernActivity"))

    def test_the_lines_group_digits_and_the_one_that_is_short_turns_red(self):
        self.g.ummSetMoney(1_000_000)
        self.open_page()
        self.assertIn("Enter a name and an amount, one line per gold mail.", self.page_texts())
        self.assertIn("Every gold mail shows up here, in the order it goes out, with the gold taken from the inbox "
                      "where this character's does not reach.", self.texts("UMMModernSide"))
        self.fill(("Alt1", 400000), ("Alt2", 2500000))
        self.assertEqual(self.filled(), [("Alt1", "400,000"), ("Alt2", "2,500,000")])
        self.assertIn("Not enough gold: 1,900,000 short, even with the inbox.", self.page_texts())
        self.assertFalse(self.enabled("UMMModernGoldSend"))
        color = self.lua.eval("""function(line)
          for _, w in pairs(ummWidgets) do
            if w.kind == "FontString" and w.parent == "UMMModernGoldMail" and w.text == tostring(line) then return w.color[1] end
          end
        end""")
        self.assertEqual((color(1), color(2)), (self.g.UMMModern.C.dim[1], self.g.UMMModern.C.bad[1]))

        self.type("UMMModernGoldLine2Amount", "600000")
        self.step()
        self.assertEqual(color(2), self.g.UMMModern.C.dim[1])
        self.assertIn("2 gold mails, 1,000,000 gold", self.page_texts())
        self.click("UMMModernGoldSend")
        self.assertTrue(self.shown("UMMModernReview"), "gold always shows the list first")
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "subject", "money"),
                         [("Alt1", "Money: 400,000", 400_000), ("Alt2", "Money: 600,000", 600_000)])
        self.type("UMMModernGoldLine1Amount", "12345678901")   # one line is one mail
        self.step()
        self.assertEqual(self.filled()[0], ("Alt1", "999,999,999"))

    def test_the_same_amount_for_every_name(self):
        self.g.ummSetMoney(10_000_000)
        self.open_page()
        self.click("UMMModernGoldAssign")
        self.assertEqual(self.status(), "Enter the amount for all first.")
        self.assertEqual(self.g.ummFocused(), "UMMModernGoldAll")
        self.g.ummTypeKeys("UMMModernGoldAll", "250000")
        self.step()
        self.click("UMMModernGoldAssign")
        self.assertEqual(self.status(), "Enter at least one name first.")
        self.assertEqual(self.filled(), [])
        self.fill(("Alt1", None), ("", None), ("Alt3", 7))
        self.click_box("UMMModernGoldAll")
        self.h.script("UMMModernGoldAll", "OnEnterPressed")   # Enter in the amount does it too
        self.step()
        self.assertEqual(self.filled(), [("Alt1", "250,000"), ("Alt3", "250,000")])
        self.type("UMMModernGoldLine3Amount", "100")
        self.click("UMMModernGoldSend")
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "money"), [("Alt1", 250_000), ("Alt3", 100)])

    def test_names_without_gold_are_left_out_and_gold_without_a_name_stops_it(self):
        self.g.ummSetMoney(1_000_000)
        self.open_page()
        self.fill(("Alt1", None), ("Alt2", 500), ("Alt3", None))
        texts = self.page_texts()
        self.assertIn("1 gold mail, 500 gold", texts)
        self.assertIn("2 names without gold are left out.", texts)
        self.assertEqual(self.label("UMMModernGoldSend"), "Send")
        self.type("UMMModernGoldLine9Amount", "700")
        self.step()
        self.assertIn("Line 9 has gold but no name.", self.page_texts())
        self.assertFalse(self.enabled("UMMModernGoldSend"))
        self.assertEqual(self.steps(), ["1. | Alt2 | 500"], "what is clear already is listed")
        self.type("UMMModernGoldLine9To", "SenderOne")
        self.step()
        self.assertIn("You can't send mail to yourself (SenderOne).", self.page_texts())

    def test_clear_takes_the_amounts_first_and_each_line_has_its_own_button(self):
        self.open_page()
        self.assertFalse(self.shown("UMMModernGoldLine1Clear"), "nothing to clear in an empty line")
        self.fill(("Alt1", 5), ("Alt2", 6), ("", 7))
        self.assertEqual([self.shown(f"UMMModernGoldLine{i}Clear") for i in (1, 2, 3, 4)], [True, True, True, False])
        self.click("UMMModernGoldLine2Clear")
        self.assertEqual(self.filled(), [("Alt1", "5"), ("", "7")])
        self.assertFalse(self.shown("UMMModernGoldLine2Clear"))
        self.click("UMMModernGoldClear")
        self.assertEqual(self.filled(), [("Alt1", "")])
        self.click("UMMModernGoldClear")
        self.assertEqual(self.filled(), [])

    def test_tab_enter_and_a_chosen_name_go_on_to_the_next_box(self):
        self.open_page()
        self.click_box("UMMModernGoldLine1To")
        self.g.ummTypeKeys("UMMModernGoldLine1To", "Alt1")
        self.h.script("UMMModernGoldLine1To", "OnEnterPressed")
        self.step()
        self.assertEqual(self.g.ummFocused(), "UMMModernGoldLine1Amount")
        self.h.script("UMMModernGoldLine1Amount", "OnEnterPressed")
        self.assertEqual(self.g.ummFocused(), "UMMModernGoldLine2To")
        self.h.script("UMMModernGoldLine2To", "OnTabPressed")
        self.assertEqual(self.g.ummFocused(), "UMMModernGoldLine2Amount")
        self.h.script("UMMModernGoldLine2Amount", "OnTabPressed")
        self.assertEqual(self.g.ummFocused(), "UMMModernGoldLine3To")
        self.click_box("UMMModernGoldLine3To")
        self.click("UMMModernPickerRow2")
        self.assertEqual(self.g.UMMModernGoldLine3To.text, "Alt2")
        self.assertEqual(self.g.ummFocused(), "UMMModernGoldLine3Amount")
        last = self.g.UMMModernGoldLine30Amount
        last.SetFocus(last)
        self.h.script("UMMModernGoldLine30Amount", "OnEnterPressed")
        self.assertIsNone(self.g.ummFocused())

    def test_passing_on_the_inbox_gold_takes_the_biggest_mails_first_and_30_at_most(self):
        self.lua.execute('ummSetMoney(0); for i = 1, 32 do ummMail("Bank", i * 1000, { subject = "Part "..i }) end; '
                         'ummMail("Pal", 5000, { cod = 5000 })')
        self.command("inboxgold off")
        self.open_page()
        self.type("UMMModernGoldLine1To", "Alt1")
        self.click("UMMModernGoldFill")
        self.assertEqual(self.status(), "2 more gold mails in the inbox: 30 lines at most, send again for the rest.")
        filled = self.filled()
        self.assertEqual((filled[0], filled[1], filled[29]), (("Alt1", "32,000"), ("", "31,000"), ("", "3,000")))
        self.assertTrue(self.g.UMMUseInboxGold(), "passing that gold on needs it")
        self.close()
        self.lua.execute("ummInbox = {}")
        self.open_page()
        self.assertFalse(self.enabled("UMMModernGoldFill"), "nothing in the inbox to pass on")

    def test_stop_leaves_what_did_not_go_out_in_its_line(self):
        self.g.ummSetMoney(10_000)
        self.open_page()
        self.fill(("Alt1", 1000), ("Alt2", 2000), ("Alt3", 3000))
        self.click("UMMModernGoldSend")
        self.click("UMMModernReviewGo")
        for name in ("UMMModernGoldSend", "UMMModernGoldClear", "UMMModernGoldAssign", "UMMModernGoldLine2Clear"):
            self.assertFalse(self.enabled(name), name)
        self.until("#ummDelivered == 1")
        self.click("UMMModernStop")
        self.until("not UMMQueue:Busy()")
        self.step(1)
        sent = len(self.lua_list("ummDelivered"))
        self.assertLess(sent, 3)
        self.assertEqual(self.filled(), [(f"Alt{i}", "" if i <= sent else f"{i},000") for i in (1, 2, 3)])
        self.assertTrue(self.enabled("UMMModernGoldSend"))
        self.click("UMMModernGoldSend")
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "money"), [("Alt1", 1000), ("Alt2", 2000), ("Alt3", 3000)])

    def test_an_amount_typed_while_mails_go_out_is_for_the_next_time(self):
        self.g.ummSetMoney(10_000)
        self.open_page()
        self.fill(("Alt1", 1000), ("Alt2", 2000), ("Alt3", 3000))
        self.click("UMMModernGoldSend")
        self.click("UMMModernReviewGo")
        self.type("UMMModernGoldLine2Amount", "2500")   # its mail is still to go, with 2,000
        self.until("#ummDelivered == 1")
        self.type("UMMModernGoldLine1Amount", "700")    # its mail is gone
        self.until("not UMMQueue:Busy()")
        self.step(1)
        self.assertEqual(self.delivered("recipient", "money"), [("Alt1", 1000), ("Alt2", 2000), ("Alt3", 3000)])
        self.assertEqual(self.filled(), [("Alt1", "700"), ("Alt2", "2,500"), ("Alt3", "")])
        self.assertIn("2 gold mails, 3,200 gold", self.page_texts())

    def test_a_line_sent_in_two_mails_keeps_what_the_first_one_left(self):
        # 400 on hand blocks the inbox's biggest mail, so it goes ahead to the line that needs more
        self.lua.execute('ummSetMoney(400); ummMail("Bank", 999999999, { subject = "Cap" })')
        self.open_page()
        self.fill(("Alt1", CAP))
        self.assertEqual(self.steps(), ["1. | Alt1 | 400", "2. | Take from Bank's mail | +999,999,999", "3. | Alt1 | 999,999,599"])
        self.click("UMMModernGoldSend")
        self.click("UMMModernReviewGo")
        self.until("#ummDelivered == 1")
        self.step()
        self.assertEqual(self.filled(), [("Alt1", "999,999,599")])
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.filled(), [("Alt1", "")])

    def test_takes_wait_for_gold_the_game_reports_late(self):
        # the gold of a sent mail leaves this character a second after the server said "sent"
        self.lua.execute('ummMoneyLag = 1.0; ummSetMoney(50000000); for i = 1, 3 do ummMail("Bank", 999999999, { subject = "Cap "..i }) end')
        self.open_page()
        self.click("UMMModernGoldFill")
        self.fill(("Alt1", None), ("Alt2", None), ("Alt3", None))
        self.click("UMMModernGoldSend")
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()", 120)
        self.step(2)
        self.assertEqual(self.status(), "Done: 4 of 4 mails sent.")
        self.assertEqual(self.g.ummMoney, 50_000_000)
        self.assertLessEqual(self.g.ummMaxMoney, CAP)

    def test_a_take_counts_from_gold_that_left_while_it_was_on_its_way(self):
        # the gold of the mail before the take leaves after the take started, before its gold came
        self.lua.execute('ummMoneyLag = 0.8; ummTakeLag = 0.5; ummSetMoney(100000000); ummMail("Bank", 500000000, { subject = "Big" })')
        self.open_page()
        self.fill(("Alt1", 100000000), ("Alt2", 500000000))
        self.click("UMMModernGoldSend")
        self.assertIn("2. | Take from Bank's mail | +500,000,000", self.review_lines())
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()", 60)
        self.assertEqual(self.status(), "Done: 2 of 2 mails sent.")
        self.assertEqual(self.delivered("recipient", "money"), [("Alt1", 100_000_000), ("Alt2", 500_000_000)])


class MassSendTests(ModernWindowFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.lua.execute('''
          ummItem(1, "Herb", 5); ummItem(2, "Herb", 3); ummItem(3, "Ore", 1); ummItem(4, "Gem", 1)
          ummItem(7, "Herb", 2); ummItem(8, "Ring", 1)
        ''')
        self.open()
        self.page("mass")
        self.grid = self.g.UMMModernMassGrid

    def point(self, slot, dx=14, dy=14):
        """Where a cell is on the screen: the window is drawn at its scale (UMMModern.Scale)."""
        x, y = self.g.UMMModern.pages.mass.CellPos(slot)
        left, top = self.grid.GetPos(self.grid)
        scale = self.grid.GetRealScale(self.grid)
        return left + (x + dx) * scale, top + (y + dy) * scale

    def press(self, slot, *, ctrl=False, to=None, dx=14, dy=14):
        self.g.ctrl = ctrl
        self.g.cursorX, self.g.cursorY = self.point(slot, dx, dy)
        self.g.key = "LBUTTON"
        self.event("UMMModernMassGrid", "OnMouseDown")
        self.step()
        if to is not None:
            self.g.cursorX, self.g.cursorY = self.point(*to)
            self.step()
        self.event("UMMModernMassGrid", "OnMouseUp")
        self.g.ctrl = False
        self.step()

    def marked(self):
        return {i for i, item in self.g.UMMBagManager.ItemList.items() if item.Marked}

    def test_click_ctrl_click_and_send_one_mail_per_item(self):
        self.press(3)
        self.assertEqual(self.marked(), {3})
        self.press(1, ctrl=True)
        self.assertEqual(self.marked(), {1, 2, 3, 7})
        self.assertEqual(self.g.UMMModernMassMarkedRow1.ummName.text, "Herb")
        self.assertEqual(self.g.UMMModernMassMarkedRow1.ummCount.text, "×3  10")
        self.assertIn("4 marked: enter a name in To.", self.texts("UMMModernMass"))
        self.assertFalse(self.enabled("UMMModernMassSend"))
        self.type("UMMModernMassTo", "Alt1")
        self.assertIn("4 marked: 4 mails to Alt1", self.texts("UMMModernMass"))
        self.assertIn("your character", self.texts("UMMModernMass"))
        # Send safely and Send fast are both up, whatever the number of mails
        self.assertEqual(self.label("UMMModernMassSend"), "Send safely 4")
        self.assertTrue(self.shown("UMMModernMassFast"))

        self.click("UMMModernMassSend")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "subject", "item"),
                         [("Alt1", "Herb (5)", "Herb"), ("Alt1", "Herb (3)", "Herb"), ("Alt1", "Ore", "Ore"),
                          ("Alt1", "Herb (2)", "Herb")])
        self.step(0.5)
        self.assertEqual(self.marked(), set())
        self.assertEqual(self.status(), "Done: 4 of 4 mails sent.")
        self.assertIn("Nothing marked. Click items, drag a box, or click a category under the bags.", self.texts("UMMModernMass"))

    def test_a_box_marks_what_it_covers_and_leaves_the_rest(self):
        self.press(4)
        self.press(1, dx=-1, dy=-1, to=(8, 4, 4))   # from the gap beside slot 1
        self.assertEqual(self.marked(), {1, 2, 4, 7, 8}, "slot 4 is outside: it stays marked")
        self.assertFalse(self.g.UMMModern.Dragging())
        self.press(2)
        self.assertEqual(self.marked(), {1, 4, 7, 8})
        # a box started on a marked item unmarks what it covers, marked or not
        self.press(1, dx=4, dy=4, to=(2, 4, 4))
        self.assertEqual(self.marked(), {4, 7, 8})
        self.click("UMMModernMassMarkedRow2")   # the Herb group under Marked: unmarks every Herb
        self.assertEqual(self.marked(), {4, 8})

    def test_a_box_that_shrinks_again_or_is_cut_off_leaves_no_marks_behind(self):
        self.press(3)
        self.g.key = "LBUTTON"
        self.g.cursorX, self.g.cursorY = self.point(1, -1, -1)
        self.event("UMMModernMassGrid", "OnMouseDown")
        for slot, marked in ((8, {1, 2, 3, 7, 8}), (2, {1, 2, 3}), (1, {1, 3})):
            self.g.cursorX, self.g.cursorY = self.point(slot, 4, 4)
            self.step()
            self.assertEqual(self.marked(), marked)
        self.close()   # the mailbox closes with the button still down
        self.assertFalse(self.g.UMMModern.Dragging())
        self.open()
        self.page("mass")
        self.assertEqual(self.marked(), {3})

    def test_a_category_marks_its_items_and_search_with_enter_marks_by_name(self):
        self.lua.execute('ummCategories.Type5 = { [ummBagSlots[4].link] = true }')
        self.click("UMMModernMassCat5")
        self.assertEqual(self.marked(), {4})
        self.type("UMMModernMassSearch", "her")
        self.assertEqual(self.g.UMMModernMassMarkedRow1.ummName.text, "Gem")
        self.h.script("UMMModernMassSearch", "OnEnterPressed")
        self.step()
        self.assertEqual(self.marked(), {1, 2, 4, 7})

    def box(self, i):
        return self.g[f"UMMModernMassCat{i}"]

    def test_category_boxes_sit_in_two_rows_of_18_under_the_bag_columns(self):
        gx, gy = self.grid.GetPos(self.grid)
        _, grid_h = self.grid.GetRealSize(self.grid)
        send_top = self.g.UMMModernMassSend.GetPos(self.g.UMMModernMassSend)[1]
        rows = set()
        for i in range(1, 37):
            box = self.box(i)
            self.assertTrue(self.shown(f"UMMModernMassCat{i}"))
            x, y = box.GetPos(box)
            w, h = box.GetRealSize(box)
            col = (i - 1) % 18
            slot = (3 + col // 6) * 30 + 24 + col % 6 + 1      # the bottom slot of the bag column above
            self.assertAlmostEqual(x + w / 2, self.point(slot)[0], places=4, msg=f"box {i}")
            self.assertGreater(y, gy + grid_h)
            self.assertLessEqual(y + h, send_top)
            rows.add(round(y, 3))
        self.assertEqual(len(rows), 2)
        # the summary moved to the side column, under the marked list and beside the Send button
        self.assertIn("Nothing marked. Click items, drag a box, or click a category under the bags.",
                      self.texts("UMMModernMass"))
        sx, sy = self.lua.eval('''(function()
          for _, w in pairs(ummWidgets) do
            if w.kind == "FontString" and w.text == UMM_M_MS_NONE then return { w:GetPos() } end
          end
        end)()''').values()
        last = self.g.UMMModernMassMarkedRow14
        lx, ly = last.GetPos(last)
        _, lh = last.GetRealSize(last)
        self.assertGreaterEqual(sx, lx)
        self.assertGreaterEqual(sy, ly + lh)

    def test_boxes_show_pictures_and_tags_and_the_item_list_is_read_only_on_a_click(self):
        icon = lambda i: self.box(i).umm.icon.texture
        # this client has no GetObjImage: pictures from Interface/icons
        self.assertEqual(icon(1), "Interface/icons/runes_stone01_01")
        self.assertEqual(icon(10), "Interface/icons/icon-default")
        self.assertIsNone(self.box(1).ummTag)
        self.assertEqual(self.box(27).ummTag.text, "Fi")
        self.assertEqual(self.box(13).ummTag.text, "Alc")
        self.assertNotEqual(tuple(self.box(27).ummTag.color.values()), tuple(self.box(29).ummTag.color.values()))
        self.assertEqual(self.label("UMMModernMassCat36"), "All")
        self.assertIsNone(self.box(36).umm.icon)
        tip = lambda i: list(self.box(i).ummTip(self.box(i)).values())
        self.assertEqual(tip(3), ["Fusion Stones", "Click to mark every item of this kind in your bags."])
        self.assertEqual(tip(36), ["All categories", "Click to mark every item of all the kinds here."])
        self.g.UMM_MSI_RECIPE_SEND_TO14 = "Cook"
        self.assertEqual(tip(14)[2], "Fills an empty To with Cook (Recipient/Characters.lua).")
        # opening the page read nothing from the 550 KB item list; a click does
        self.assertEqual(self.lua_list("ummItemDBReads"), [])
        self.lua.execute('ummCategories.Type27 = { [ummBagSlots[8].link] = true }')
        self.click("UMMModernMassCat27")
        self.assertEqual(self.marked(), {8})
        self.assertIn("GetTypeByID", self.lua_list("ummItemDBReads"))

    def test_all_marks_every_kind_and_the_boxes_rest_while_a_send_runs(self):
        self.lua.execute('ummCategories.Type3 = { [ummBagSlots[4].link] = true }; '
                         'ummCategories.Type20 = { [ummBagSlots[3].link] = true }')
        self.click("UMMModernMassCat36")
        self.assertEqual(self.marked(), {3, 4})
        self.type("UMMModernMassTo", "Alt1")
        self.click("UMMModernMassSend")
        self.assertTrue(self.lua.eval("UMMQueue:Busy()"))
        self.assertFalse(self.box(1).umm.enabled)
        self.assertFalse(self.box(36).umm.enabled)
        self.until("not UMMQueue:Busy()")
        self.step(0.5)
        self.assertTrue(self.box(1).umm.enabled)
        self.assertTrue(self.box(36).umm.enabled)

    def test_cod_asks_a_price_for_each_kind_of_marked_item(self):
        prices, grid = "UMMModernMassPrices", "UMMModernMassGrid"
        mass = lambda: self.texts("UMMModernMass")
        self.assertFalse(self.ticked("UMMModernMassCOD"))
        self.assertFalse(self.shown("UMMModernMassView"))
        self.click("UMMModernMassCOD")
        self.assertTrue(self.shown(grid), "nothing marked: the bags stay, to mark something")
        self.click("UMMModernMassCOD")
        self.press(1, ctrl=True)   # Herb 5, 3 and 2: three mails with different things in them
        self.press(3)
        self.type("UMMModernMassTo", "Alt1")
        self.click("UMMModernMassCOD")
        self.assertEqual((self.shown(prices), self.shown(grid), self.shown("UMMModernMassCat1")), (True, False, False))
        self.assertEqual(self.label("UMMModernMassView"), "Bags")
        rows = lambda: [(self.g[f"UMMModernMassPriceRow{i}"].ummItem.Name, self.g[f"UMMModernMassPrice{i}"].text)
                        for i in range(1, 15) if self.shown(f"UMMModernMassPriceRow{i}")]
        self.assertEqual(rows(), [("Herb", "")] * 3 + [("Ore", "")])
        self.assertIn("Herb (5)", mass())
        self.assertEqual(self.g.UMMModernMassPrice1.ummHint.text, "no C.O.D.")
        self.assertIn("4 marked: 4 mails to Alt1\nC.O.D. is ticked: enter at least one price.", mass())
        self.assertFalse(self.enabled("UMMModernMassSend"))

        self.type("UMMModernMassPrice1", "5000")   # Herb (2): by name
        self.step()
        self.assertEqual(self.g.UMMModernMassPrice1.text, "5,000")
        self.assertIn("4 marked: 4 mails to Alt1\nC.O.D. on 1 of them, 5,000 gold in all.", mass())
        self.assertTrue(self.enabled("UMMModernMassSend"))
        self.type("UMMModernMassPrice4", "700")
        self.step()

        # back to the bags to mark one more: the prices stay
        self.click("UMMModernMassView")
        self.assertEqual((self.shown(prices), self.shown(grid), self.shown("UMMModernMassCat1")), (False, True, True))
        self.assertEqual(self.label("UMMModernMassView"), "Prices")
        self.press(4)
        self.click("UMMModernMassView")
        self.assertEqual(rows(), [("Gem", ""), ("Herb", "5,000"), ("Herb", ""), ("Herb", ""), ("Ore", "700")])

        # what has no price is asked about: it would go out for nothing
        self.click("UMMModernMassSend")
        self.assertEqual(self.lines("UMMModernAsk"), ["Without a price: 3", "These go out without C.O.D., so the receiver gets them "
                                                      "for nothing: Gem, Herb (3), Herb (5)"])
        self.assertEqual(self.label("UMMModernAskYes"), "Send anyway")
        self.click("UMMModernAskNo")
        self.assertEqual(self.lua_list("ummSent"), [])
        self.click("UMMModernMassSend")
        self.click("UMMModernAskYes")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(sorted(self.delivered("subject", "cod")),
                         [("Gem", 0), ("Herb (2)", 5000), ("Herb (3)", 0), ("Herb (5)", 0), ("Ore", 700)])
        self.step(0.5)
        self.assertEqual((self.shown(prices), self.shown(grid)), (False, True), "all gone: the bags again")
        self.assertTrue(self.ticked("UMMModernMassCOD"))

        self.close()
        self.open()
        self.page("mass")
        self.assertFalse(self.ticked("UMMModernMassCOD"), "closing the mailbox turns C.O.D. off")
        self.assertFalse(self.shown("UMMModernMassView"))

    def test_a_stack_that_changed_in_the_bags_is_asked_about_before_it_goes_out_for_nothing(self):
        asked = lambda: self.lines("UMMModernAsk")
        text = "These go out without C.O.D., so the receiver gets them for nothing: "
        for slot in (3, 7, 8):
            self.press(slot)
        self.type("UMMModernMassTo", "Alt1")
        self.click("UMMModernMassCOD")
        for i, price in enumerate((5000, 700, 80), 1):   # Herb (2), Ore, Ring
            self.type(f"UMMModernMassPrice{i}", str(price))
        self.step()
        # all have their price when a stack grows, and Send is clicked before the page drew it
        self.lua.execute('ummItem(7, "Herb", 4)')
        self.click("UMMModernMassSend")
        self.assertEqual(asked(), ["Without a price: 1", text + "Herb (4)"])
        # while the question is open another one changes: asked again, with both
        self.lua.execute('ummItem(3, "Ore", 9); UMMMasterFrame_OnEvent("PLAYER_BAG_CHANGED")')
        self.step(0.5)
        self.click("UMMModernAskYes")
        self.assertTrue(self.shown("UMMModernAsk"))
        self.assertEqual(asked(), ["Without a price: 2", text + "Herb (4), Ore (9)"])
        self.assertEqual(self.lua_list("ummSent"), [])
        self.click("UMMModernAskNo")
        self.type("UMMModernMassPrice1", "9000")   # the grown stack's own price
        self.step()
        self.click("UMMModernMassSend")
        self.assertEqual(asked(), ["Without a price: 1", text + "Ore (9)"])
        self.click("UMMModernAskYes")
        self.assertFalse(self.shown("UMMModernAsk"), "all of it was in the question")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("subject", "cod"), [("Ore (9)", 0), ("Herb (4)", 9000), ("Ring", 80)])

    def test_what_changed_in_the_bags_since_the_page_was_drawn_can_leave_nothing_to_send(self):
        self.press(3)
        self.type("UMMModernMassTo", "Alt1")
        self.click("UMMModernMassCOD")
        self.type("UMMModernMassPrice1", "700")
        self.step()
        self.lua.execute('ummItem(3, "Ore", 2)')
        self.click("UMMModernMassSend")
        self.assertEqual(self.status(), "C.O.D. is ticked: enter at least one price.")
        self.click("UMMModernMassCOD")
        self.lua.execute("ummBagSlots[3] = nil")
        self.click("UMMModernMassSend")
        self.assertEqual(self.status(), "Nothing marked. Click items, drag a box, or click a category under the bags.")
        self.step(1)
        self.assertEqual(self.lua_list("ummSent"), [])

    def test_one_price_for_all_and_its_way_off_again(self):
        self.press(1, ctrl=True)
        self.press(3)
        self.type("UMMModernMassTo", "Alt1")
        self.click("UMMModernMassCOD")
        self.click_box("UMMModernMassPriceAll")
        self.g.ummTypeKeys("UMMModernMassPriceAll", "1500")
        self.h.script("UMMModernMassPriceAll", "OnEnterPressed")
        self.step()
        self.assertEqual([self.g[f"UMMModernMassPrice{i}"].text for i in range(1, 5)], ["1,500"] * 4)
        self.assertIn("4 marked: 4 mails to Alt1\nC.O.D. on 4 of them, 6,000 gold in all.", self.texts("UMMModernMass"))
        self.type("UMMModernMassPriceAll", "")
        self.click("UMMModernMassPriceAssign")
        self.assertEqual([self.g[f"UMMModernMassPrice{i}"].text for i in range(1, 5)], [""] * 4)
        self.type("UMMModernMassPriceAll", "20")
        self.click("UMMModernMassPriceAssign")
        self.click("UMMModernMassFast")
        self.assertFalse(self.shown("UMMModernAsk"), "every item has its price")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("item", "cod"), [("Herb", 20), ("Herb", 20), ("Ore", 20), ("Herb", 20)])

    def test_unticked_prices_do_not_go_out_and_a_new_mailbox_forgets_them(self):
        self.press(3)
        self.type("UMMModernMassTo", "Alt1")
        self.click("UMMModernMassCOD")
        self.type("UMMModernMassPrice1", "900")
        self.step()
        self.click("UMMModernMassCOD")
        self.assertTrue(self.shown("UMMModernMassGrid"))
        self.click("UMMModernMassCOD")
        self.assertEqual(self.g.UMMModernMassPrice1.text, "900", "ticked again: still there")
        self.click("UMMModernMassCOD")
        self.click("UMMModernMassSend")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("item", "cod"), [("Ore", 0)])
        self.lua.execute('ummItem(3, "Ore", 1)')
        self.close()
        self.open()
        self.page("mass")
        self.press(3)
        self.click("UMMModernMassCOD")
        self.assertEqual(self.g.UMMModernMassPrice1.text, "")

    def test_a_long_price_list_scrolls_and_keeps_every_price_with_its_item(self):
        self.lua.execute('for i = 1, 20 do ummItem(30 + i, string.format("Thing %02d", i), 1) end; '
                         'UMMMasterFrame_OnEvent("PLAYER_BAG_CHANGED")')
        self.step(0.3)
        self.type("UMMModernMassSearch", "thing")
        self.h.script("UMMModernMassSearch", "OnEnterPressed")
        self.step()
        self.click("UMMModernMassCOD")
        names = lambda: [self.g[f"UMMModernMassPriceRow{i}"].ummItem.Name for i in (1, 14)]
        self.assertEqual(names(), ["Thing 01", "Thing 14"])
        self.click_box("UMMModernMassPrice14")
        self.g.ummTypeKeys("UMMModernMassPrice14", "14")
        self.step()
        self.h.script("UMMModernMassPrice14", "OnTabPressed")   # past the last line shown: the list moves up by one
        self.step()
        self.assertEqual(names(), ["Thing 02", "Thing 15"])
        self.assertEqual(self.g.ummFocused(), "UMMModernMassPrice14")
        self.assertEqual((self.g.UMMModernMassPrice13.text, self.g.UMMModernMassPrice14.text), ("14", ""))
        self.g.ummTypeKeys("UMMModernMassPrice14", "15")
        self.step()
        self.lua.execute("UMMModernMassPrices.ummWheel(nil, -1)")
        self.step()
        self.assertEqual(names(), ["Thing 04", "Thing 17"])
        self.assertIsNone(self.g.ummFocused(), "typing does not go on in another item's line")
        self.assertEqual((self.g.UMMModernMassPrice11.text, self.g.UMMModernMassPrice12.text), ("14", "15"))
        self.assertEqual(self.g.UMMModernMassPrice14.text, "")

    def test_forty_or_more_offers_safe_and_fast(self):
        self.lua.execute('for slot = 10, 54 do ummItem(slot, "Arrow", 99) end; UMMMasterFrame_OnEvent("PLAYER_BAG_CHANGED")')
        self.step(0.3)
        self.assertEqual(self.g.UMMBagManager.ItemList[54].Name, "Arrow")
        self.press(10, ctrl=True)
        self.type("UMMModernMassTo", "Alt2")
        self.assertEqual(self.label("UMMModernMassSend"), "Send safely 45")
        self.assertTrue(self.shown("UMMModernMassFast"))
        self.assertTrue(self.g.UMMModernMassFast.umm.enabled)


class MassCategoryIconTests(ModernWindowFixture, unittest.TestCase):
    def test_boxes_use_the_game_icon_of_their_item_and_fall_back_when_it_has_none(self):
        self.lua.execute('''
          ummObjImages = {}
          function GetObjImage(id)
            table.insert(ummObjImages, id)
            if id == 520021 then return "interface/icons/rune_power_01" end
            if id == 202882 then error("no such object") end
            return ""
          end''')
        self.open()
        self.page("mass")
        icon = lambda i: self.g[f"UMMModernMassCat{i}"].umm.icon.texture
        self.assertEqual(icon(1), "interface/icons/rune_power_01")
        self.assertEqual(icon(3), "Interface/icons/fusion_stone001")     # GetObjImage failed
        self.assertEqual(icon(4), "Interface/icons/mana stone10")        # GetObjImage had no picture
        self.assertEqual(len(self.lua.eval("ummObjImages")), 35)

class CtrlBackspaceTests(ModernWindowFixture, unittest.TestCase):
    """Ctrl+Backspace, which the client lacks: gold goes back to the last comma, a name goes whole,
    text a word at a time. For it the client types a DEL (0x7F) in a text box and nothing in a
    number box, and places the caret only after the text handler (tests: ummCtrlBack, ummChar)."""

    def setUp(self):
        super().setUp()
        self.open()
        self.page("compose")

    def back(self, name):
        self.g.ummCtrlBack(name)
        self.step(0.2)
        text = self.g[name].text
        self.assertNotIn("\x7f", text)
        return text

    def caret(self, name):
        return tuple(self.g.ummCaret(name))

    def focus(self, name):
        box = self.g[name]
        box.SetFocus(box)

    def test_gold_goes_back_a_comma_group_at_a_time(self):
        self.g.ummSetMoney(600_000_000)
        self.g.ummTypeKeys("UMMModernComposeTo", "Alt1")
        name = "UMMModernComposeMoney"
        self.focus(name)
        self.g.ummTypeKeys(name, "500000000")
        self.step()
        self.assertEqual(self.g[name].text, "500,000,000")
        self.assertEqual(self.back(name), "500,000")
        self.assertEqual(self.caret(name), (7, 7))
        self.assertIn("1 mail to Alt1 (500,000 gold)", self.texts("UMMModernCompose"), "the plan follows")
        self.assertEqual(self.g.UMMModernComposeSubject.text, "Money: 500,000")
        self.assertEqual(self.back(name), "500")
        self.assertEqual(self.back(name), "")
        self.assertEqual(self.back(name), "", "nothing left: nothing happens")
        self.assertEqual(self.g[name].ummHint.text, "gold to send")
        # typing goes on where the caret is
        self.g.ummTypeKeys(name, "12345")
        self.step()
        self.assertEqual(self.g[name].text, "12,345")
        # plain Backspace is still one digit
        self.g.ummKey(name, "BACKSPACE", "\b")
        self.step()
        self.assertEqual(self.g[name].text, "1,234")

    def test_gold_with_the_caret_inside_takes_the_digits_back_to_the_comma_before_it(self):
        name = "UMMModernComposeMoney"
        self.focus(name)
        self.g.ummTypeKeys(name, "1234567")
        self.step()
        box = self.g[name]
        box.HighlightText(box, 7, 7)                   # 1,234,5|67
        self.assertEqual(self.back(name), "123,467")
        self.assertEqual(self.caret(name), (5, 5))     # 123,4|67
        box.HighlightText(box, 4, 4)                   # 123,|467: the comma and the group before it
        self.assertEqual(self.back(name), "467")
        self.assertEqual(self.caret(name), (0, 0))
        self.g.ummTypeKeys(name, "1000")
        self.step()
        self.assertEqual(box.text, "1,000,467")
        box.HighlightText(box, 1, 1)                   # 1|,000,467: no zeros left in front
        self.assertEqual(self.back(name), "467")

    def test_gold_selected_on_the_way_in_empties_at_once(self):
        name = "UMMModernComposeMoney"
        self.type(name, "2500000")
        self.step()
        self.focus("UMMModernComposeSubject")
        self.focus(name)                               # selected on the way in
        self.assertEqual(self.caret(name), (9, 0))
        self.assertEqual(self.back(name), "")
        # a line of Gold mail and a C.O.D. price of Mass send work the same way
        self.page("gold")
        line = "UMMModernGoldLine1Amount"
        self.focus(line)
        self.g.ummTypeKeys(line, "75000")
        self.step()
        self.assertEqual(self.back(line), "75")
        self.mark_an_item()
        self.click("UMMModernMassCOD")
        self.focus("UMMModernMassPrice1")
        self.g.ummTypeKeys("UMMModernMassPrice1", "1500")
        self.step()
        self.assertEqual(self.back("UMMModernMassPrice1"), "1")

    def test_a_name_goes_whole_wherever_the_caret_is(self):
        name = "UMMModernComposeTo"
        self.assertEqual(self.g.ummFocused(), name)
        self.g.ummTypeKeys(name, "Alt1")
        self.assertEqual(self.g.UMMModernPickerRow1.ummName.text, "Alt1")
        box = self.g[name]
        box.HighlightText(box, 2, 2)
        self.assertEqual(self.back(name), "")
        self.assertEqual(box.ummHint.text, "Name")
        self.assertTrue(self.shown("UMMModernPicker"), "the list shows every name again")
        self.page("gold")
        self.focus("UMMModernGoldLine1To")
        self.g.ummTypeKeys("UMMModernGoldLine1To", "Alt2")
        self.assertEqual(self.back("UMMModernGoldLine1To"), "")
        self.page("mass")
        self.focus("UMMModernMassTo")
        self.g.ummTypeKeys("UMMModernMassTo", "Pal")
        self.assertEqual(self.back("UMMModernMassTo"), "")

    def test_text_goes_a_word_at_a_time(self):
        name = "UMMModernComposeSubject"
        self.focus(name)
        self.g.ummTypeKeys(name, "Grüße an alle  ")
        self.assertEqual(self.back(name), "Grüße an ")
        self.assertEqual(self.caret(name), (9, 9), "the caret counts letters, not bytes")
        self.assertEqual(self.back(name), "Grüße ")
        self.assertEqual(self.back(name), "")
        self.g.ummTypeKeys(name, "one two three")
        box = self.g[name]
        box.HighlightText(box, 7, 7)                   # one two| three
        self.assertEqual(self.back(name), "one  three")
        self.assertEqual(self.caret(name), (4, 4))
        box.HighlightText(box, 0, 3)                   # a selection goes, and only the selection
        self.assertEqual(self.back(name), "  three")
        self.assertEqual(self.caret(name), (0, 0))

    def test_the_text_box_goes_back_a_line_break_or_a_word(self):
        name = "UMMModernComposeBody"
        self.focus(name)
        self.g.ummTypeKeys(name, "first line\nsecond")
        self.assertEqual(self.back(name), "first line\n")
        self.assertEqual(self.back(name), "first line")
        self.assertEqual(self.back(name), "first ")
        self.assertIn("6 / 2,000", self.texts("UMMModernCompose"), "the counter follows")

    def test_a_late_del_or_a_full_box_still_takes_one_word(self):
        name = "UMMModernComposeSubject"
        self.focus(name)
        self.g.ummTypeKeys(name, "one two")
        # the DEL a frame after the key: one word, not two
        self.g.ctrl = True
        self.g.ummKey(name, "BACKSPACE")
        self.g.ctrl = False
        self.step()
        self.g.ummChar(name, "\x7f")
        self.step(0.2)
        self.assertEqual(self.g[name].text, "one ")
        # a full box has no room for the DEL: the caret it was given says where
        self.lua.execute(f"{name}.letters = 7")
        self.g.ummTypeKeys(name, "two")
        self.assertEqual(self.g[name].text, "one two")
        self.assertEqual(self.back(name), "one ")

    def test_the_rules(self):
        back = self.g.UMMModern.CtrlBack
        self.assertEqual(tuple(back("gold", "999,999,999", 11)), ("999,999", 7))
        self.assertEqual(tuple(back("gold", "999,999,999", 0)), ("999,999,999", 0))
        self.assertEqual(tuple(back("gold", "5", 1)), ("", 0))
        self.assertEqual(tuple(back("name", "Somebody", 3)), ("", 0))
        self.assertEqual(tuple(back("text", "a  b\t", 6)), ("a  ", 3))
        self.assertEqual(tuple(back("text", "x\n\n", 3)), ("x\n", 2))
        self.assertEqual(tuple(back("text", "line\n  ", 7)), ("line\n", 5))
        units, nbytes = self.g.UMMModern.TextUnits, self.g.UMMModern.TextBytes
        self.assertEqual(units("añ😀b", 7), 4, "ñ is one unit, the emoji two")
        self.assertEqual(units("añ😀b", 8), 5)
        self.assertEqual(nbytes("añ😀b", 4), 7)
        self.assertEqual(nbytes("añ😀b", 99), 8)


class CopyPasteTests(ModernWindowFixture, unittest.TestCase):
    """Ctrl+V and Ctrl+A in the window's text boxes. The client pastes and copies by itself (it
    types the characters 22, 3 and 24 into the box); the tests paste the way it does: the selection
    goes, the text goes in, the text handler runs, then the caret moves (tests: ummPaste)."""

    def setUp(self):
        super().setUp()
        self.open()
        self.page("compose")

    def focus(self, name):
        box = self.g[name]
        box.SetFocus(box)

    def paste(self, name, text):
        self.focus(name)
        self.g.ummPaste(name, text)
        self.step(0.3)
        return self.g[name].text

    def ctrl_key(self, name, key):
        self.g.ctrl = True
        self.g.ummKey(name, key)
        self.g.ctrl = False
        self.step()

    def selection(self, name):
        caret, start = self.g.ummCaret(name)
        return (start, caret)

    def test_every_compose_box_takes_a_paste_and_follows_it(self):
        self.g.ummSetMoney(10_000_000)
        self.assertEqual(self.paste("UMMModernComposeTo", "Alt1"), "Alt1")
        self.assertEqual(self.g.UMMModernComposeTo.ummHint.text, "")
        self.assertEqual(self.g.UMMModernPickerRow1.ummName.text, "Alt1", "the name list narrows to what came in")
        self.assertEqual(self.paste("UMMModernComposeSubject", "Hello there"), "Hello there")
        self.assertEqual(self.paste("UMMModernComposeMoney", "1234567"), "1,234,567")
        self.assertEqual(self.g.UMMModernComposeMoney.ummHint.text, "")
        self.focus("UMMModernComposeSubject")
        self.assertEqual(self.paste("UMMModernComposeMoney", "1,000,001"), "1,000,001", "the amount was selected on the way in: replaced")
        self.assertIn("1 mail to Alt1 (1,000,001 gold)", self.texts("UMMModernCompose"))

    def test_text_pasted_from_windows_loses_its_carriage_returns_on_the_way_out(self):
        body = "UMMModernComposeBody"
        self.assertEqual(self.paste(body, "first\r\nsecond\r\nthird"), "first\r\nsecond\r\nthird", "the box keeps what the client put in")
        self.assertEqual(self.g.UMMModernComposeBody.ummHint.text, "")
        self.assertIn("18 / 2,000", self.texts("UMMModernCompose"), "the counter counts the letters that go out")
        self.paste("UMMModernComposeTo", "Alt1")
        self.paste("UMMModernComposeSubject", "Note")
        self.click("UMMModernComposeSend")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "subject", "body"), [("Alt1", "Note", "first\nsecond\nthird")])

    def test_every_box_of_gold_mail_and_mass_send_takes_a_paste(self):
        self.g.ummSetMoney(10_000_000)
        self.page("gold")
        self.assertEqual(self.paste("UMMModernGoldAll", "1250000"), "1,250,000")
        self.assertEqual(self.paste("UMMModernGoldLine1To", "Alt2"), "Alt2")
        self.assertEqual(self.paste("UMMModernGoldLine1Amount", "75000"), "75,000")
        self.assertIn("1 gold mail, 75,000 gold", self.texts("UMMModernGoldMail"))
        self.mark_an_item()
        self.assertEqual(self.paste("UMMModernMassTo", "Alt3"), "Alt3")
        self.assertEqual(self.paste("UMMModernMassSearch", "potion"), "potion")
        self.assertEqual(self.g.UMMModernMassSearch.ummHint.text, "")
        self.click("UMMModernMassCOD")
        self.assertEqual(self.paste("UMMModernMassPrice1", "2500"), "2,500")
        self.assertEqual(self.paste("UMMModernMassPriceAll", "900"), "900")

    def test_a_paste_goes_in_at_the_caret_and_over_a_selection(self):
        name = "UMMModernComposeSubject"
        self.paste(name, "one two")
        box = self.g[name]
        box.HighlightText(box, 3, 3)
        self.g.ummPaste(name, " and")
        self.step(0.3)
        self.assertEqual(box.text, "one and two")
        self.assertEqual(tuple(self.g.ummCaret(name)), (7, 7), "the caret ends after what came in")
        box.HighlightText(box, 4, 7)
        self.g.ummPaste(name, "or")
        self.step(0.3)
        self.assertEqual(box.text, "one or two")

    def test_ctrl_a_selects_everything_so_a_paste_or_ctrl_backspace_takes_it_all(self):
        for name, text in (("UMMModernComposeTo", "Alt1"), ("UMMModernComposeSubject", "Some words here"),
                           ("UMMModernComposeBody", "first line\nsecond line"), ("UMMModernComposeMoney", "2500000")):
            self.paste(name, text)
            self.ctrl_key(name, "A")
            self.assertEqual(self.selection(name), (0, len(self.g[name].text)), name)
        name = "UMMModernComposeSubject"
        self.ctrl_key(name, "A")
        self.assertEqual(self.paste(name, "Fresh"), "Fresh", "a paste replaces the selected text")
        self.ctrl_key(name, "A")
        self.assertEqual(self.back(name), "", "so does Ctrl+Backspace")
        # a plain A, Ctrl alone and Ctrl+other keys select nothing
        self.g.ummTypeKeys(name, "abc")
        self.assertEqual(self.selection(name), (3, 3))
        self.g.ummKey(name, "B")
        self.assertEqual(self.selection(name), (3, 3))

    def back(self, name):
        self.g.ummCtrlBack(name)
        self.step(0.2)
        return self.g[name].text

    def test_a_filled_to_box_is_selected_when_it_gets_the_cursor_and_an_empty_one_is_not(self):
        to = "UMMModernComposeTo"
        self.paste(to, "Alt1")
        self.focus("UMMModernComposeSubject")
        self.focus(to)
        self.assertEqual(self.selection(to), (0, 4), "typing replaces the name, Ctrl+C takes it")
        self.g.ummTypeKeys(to, "Alt2")
        self.assertEqual(self.g[to].text, "Alt2")
        self.page("gold")
        line = "UMMModernGoldLine1To"
        self.focus(line)
        self.assertEqual(self.selection(line), (0, 0), "an empty box has nothing to select")
        self.page("mass")
        mass = "UMMModernMassTo"
        self.paste(mass, "Alt3")
        self.focus("UMMModernMassSearch")
        self.focus(mass)
        self.assertEqual(self.selection(mass), (0, 4))

    def test_a_paste_that_changes_nothing_says_so_and_a_real_one_does_not(self):
        subject = "UMMModernComposeSubject"
        self.paste(subject, "Hello")
        self.lua.execute('UMMModern.Status("")')
        self.assertEqual(self.paste(subject, "\nHello"), "Hello", "a one-line box stops at a line break: nothing came in")
        self.assertEqual(self.status(), self.g.UMM_M_PASTE_NONE)
        self.lua.execute('UMMModern.Status("")')
        self.g.ummPaste(subject, " you")
        self.step(0.3)
        self.assertEqual(self.g[subject].text, "Hello you")
        self.assertEqual(self.status(), "", "a paste that worked is not commented")
        # the message belongs to the box that has the cursor
        self.lua.execute('UMMModern.Status("")')
        self.g.ummPaste(subject, "")
        self.focus("UMMModernComposeTo")
        self.step(0.3)
        self.assertEqual(self.status(), "")


class LayoutTests(ModernWindowFixture, unittest.TestCase):
    """The window under the client's own layout and mouse rules (tests/rom_layout.lua).

    In game, frames declared without a size kept snapping back to their parent's size, and a clicked
    frame is lifted above its siblings: after one click a tab the size of the screen took every click,
    and the edit boxes' borders showed as bars across the bottom of the screen.
    """

    def frames(self, start):
        return self.lua.eval('''function(start)
          local out = {}
          for name, w in pairs(ummWidgets) do
            if w.rl and w.kind ~= "Texture" and w.kind ~= "FontString" and string.find(name, "^"..start) then
              out[name] = w
            end
          end
          return out end''')(start)

    def window_rect(self, name="UMMModernFrame"):
        f = self.g[name]
        x, y = f.GetPos(f)
        w, h = f.GetRealSize(f)
        return x, y, x + w, y + h

    def scale(self):
        f = self.g.UMMModernFrame
        return f.GetRealScale(f)

    def center(self, name):
        return self.g.RomLayout.Center(self.g[name])

    def click_at(self, x, y):
        name = self.g.RomLayout.Click(x, y)
        self.step()
        return name

    def click_on(self, name):
        x, y = self.center(name)
        return self.click_at(x, y)

    def drag_title(self, dx, dy):
        left, top, _, _ = self.window_rect()
        x, y = left + 660 * self.scale(), top + 18 * self.scale()   # the title bar, past the gold
        self.assertEqual(self.g.RomLayout.Down(x, y), "UMMModernTitle")
        self.step()
        self.g.cursorX, self.g.cursorY = x + dx, y + dy
        self.step()
        self.g.RomLayout.Up(x + dx, y + dy)
        self.step()

    def assert_sizes_hold(self, window="UMMModernFrame"):
        """Every frame is the size Lua last gave it, and nothing visible reaches past the window."""
        left, top, right, bottom = self.window_rect(window)
        for name, w in self.frames(window.removesuffix("Frame")).items():
            if name == "UMMModernMeasure":   # the ruler for texts: 1 x 1, beside the window
                continue
            if w.rl.luaW is not None:
                self.assertEqual((w.width, w.height), (w.rl.luaW, w.rl.luaH), f"{name} lost its size")
            else:
                self.assertLessEqual(w.width * w.height, 1, f"{name} took a size nobody gave it")
            if w.IsVisible(w) and name != window:
                x, y = w.GetPos(w)
                rw, rh = w.GetRealSize(w)
                self.assertTrue(left <= x + 1e-6 and y + 1e-6 >= top and x + rw <= right + 1e-6 and y + rh <= bottom + 1e-6,
                                f"{name} reaches past the window: {(x, y, rw, rh)}")

    def test_frames_keep_their_sizes_when_the_window_moves_and_the_screen_lays_out_again(self):
        self.open()
        self.assert_sizes_hold()
        self.drag_title(-120, 40)
        self.assert_sizes_hold()
        for page in self.PAGES:
            self.g.UMMModern.ShowPage(page)
            self.step()
            self.g.RomLayout.Relayout()      # what Cherry's Bar's lift or a resolution change does
            self.assert_sizes_hold()

    def test_tabs_take_every_click_whatever_was_clicked_before(self):
        self.open()
        for order in ([2, 3, 4, 5, 1], [1, 5, 2, 4, 3, 1]):
            for i in order:
                self.assertEqual(self.click_on(f"UMMModernTab{i}"), f"UMMModernTab{i}")
                self.assertEqual(self.g.UMMModern.page, self.PAGES[i - 1])
        # the title bar's drag area lies under the tabs; a click on it must not lift it over them
        self.drag_title(0, 0)
        self.drag_title(30, 10)
        for i in (4, 1, 3, 2):
            self.assertEqual(self.click_on(f"UMMModernTab{i}"), f"UMMModernTab{i}")
            self.assertEqual(self.g.UMMModern.page, self.PAGES[i - 1])
        # clicks inside a page lift that page's frames, never above the tabs
        for name in ("UMMModernComposeTo", "UMMModernSideInbox", "UMMModernTab3", "UMMModernGoldLine1Amount",
                     "UMMModernGoldFill", "UMMModernTab1", "UMMModernInboxFilter2", "UMMModernInboxSearch", "UMMModernTab5"):
            if name == "UMMModernGoldFill":
                self.lua.execute("UMMModern.Enable(UMMModernGoldFill, true)")
            self.assertEqual(self.click_on(name), name)
        self.assertEqual(self.g.UMMModern.page, "activity")
        self.assertEqual(self.click_on("UMMModernGear"), "UMMModernGear")
        self.assertTrue(self.shown("UMMSettingsFrame"))
        self.g.UMMSettingsFrame.Hide(self.g.UMMSettingsFrame)
        self.assertEqual(self.click_on("UMMModernClose"), "UMMModernClose")
        self.assertFalse(self.shown("UMMModernFrame"))

    def test_nothing_outside_the_window_takes_the_mouse(self):
        self.open()
        for i in (2, 3, 4, 5, 1):
            self.click_on(f"UMMModernTab{i}")
        self.drag_title(-50, 20)
        self.g.RomLayout.Relayout()
        left, top, right, bottom = self.window_rect()
        outside = [(x, bottom + 4) for x in range(int(left), int(right), 37)]
        outside += [(right + 4, y) for y in range(int(top), int(bottom), 31)]
        outside += [(right + 300, bottom + 200), (1900, 1060), (left - 4, top + 50), (left + 100, top - 4)]
        for x, y in outside:
            hit = self.g.RomLayout.FrameAt(x, y)
            self.assertTrue(hit is None or hit.name == "UIParent", f"{hit and hit.name} takes the mouse at {(x, y)}")

    def overlaps(self, window):
        """Pairs of visible frames of the window that both take the mouse where they lie over each other
        on the same strata and level."""
        return list(self.lua.eval('''function(window)
          local out = {}
          local function rect(w)
            local x, y = w:GetPos(); local rw, rh = w:GetRealSize()
            return x + 1e-6, y + 1e-6, x + rw - 1e-6, y + rh - 1e-6
          end
          local function walk(f)
            local live = {}
            for _, c in ipairs(f.rl.children) do
              if c.visible then
                if c.mouse and c.width * c.height > 1 then table.insert(live, c) end
                walk(c)
              end
            end
            for i = 1, #live do
              for j = i + 1, #live do
                local a, b = live[i], live[j]
                if a.rl.strata == b.rl.strata and a.rl.level == b.rl.level then
                  local ax, ay, ar, ab = rect(a)
                  local bx, by, br, bb = rect(b)
                  if ax < br and bx < ar and ay < bb and by < ab then
                    table.insert(out, a.name .. " / " .. b.name)
                  end
                end
              end
            end
          end
          walk(_G[window])
          return out end''')(window).values())

    def test_no_two_frames_that_take_the_mouse_overlap_on_any_page(self):
        """The client lifts a clicked frame over its siblings of the same strata and level, so two
        overlapping ones would swap places after a click. Only the title bar's drag area lies under
        other frames, at a lower frame level."""
        self.lua.execute('for i = 1, 20 do ummMail("Bank", i) end; ummSetMoney(5000)')
        self.open()
        for page in self.PAGES:
            self.page(page)
            self.assertEqual(self.overlaps("UMMModernFrame"), [], page)
        # C.O.D. prices in place of the bags
        self.mark_an_item()
        self.click("UMMModernMassCOD")
        self.assertTrue(self.shown("UMMModernMassPrices"))
        self.assertEqual(self.overlaps("UMMModernFrame"), [], "prices")
        self.assert_sizes_hold()
        # the ten presets, ten items, the buttons of every gold line
        self.lua.execute('for i = 1, 10 do ummItem(20 + i, "Ore "..i, 1) end; UMMMasterFrame_OnEvent("PLAYER_BAG_CHANGED")')
        self.page("compose")
        for i in range(1, 11):
            self.g.ummCursor = 1020 + i
            self.click("UMMModernComposeAdd")
        self.assertTrue(self.shown("UMMModernComposeSlot10"))
        self.assertEqual(self.overlaps("UMMModernFrame"), [], "ten items")
        self.page("gold")
        for i in range(1, 31):
            self.g[f"UMMModernGoldLine{i}To"].SetText(self.g[f"UMMModernGoldLine{i}To"], "Somebody")
        self.step()
        self.assertTrue(self.shown("UMMModernGoldLine30Clear"))
        self.assertEqual(self.overlaps("UMMModernFrame"), [], "gold lines")
        self.assert_sizes_hold()
        # the settings window, with and without its question
        self.settings()
        self.assertEqual(self.overlaps("UMMSettingsFrame"), [], "settings")
        self.click("UMMSettingsFrameDefaults")
        self.assertEqual(self.overlaps("UMMSettingsFrame"), [], "settings, asking")

    def scale_command(self, value):
        self.lua.execute(f'SlashCmdList.UMM(nil, "scale {value}")')
        self.step()

    def test_scale_one_draws_the_layout_at_one_point_two_and_the_setting_resizes_it_at_once(self):
        self.open()
        self.assertAlmostEqual(self.scale(), 1.2)
        left, top, right, bottom = self.window_rect()
        self.assertAlmostEqual(right - left, 912)
        self.assertAlmostEqual(bottom - top, 600)
        self.assertEqual((left, top), (504, 90), "centred, near the top of a 1920 x 1080 screen")
        self.drag_title(-100, 30)
        self.assertEqual(self.window_rect()[:2], (404, 120))

        # the settings window's scale row, one step up: bigger at once, same top left corner
        self.g.UMMSettingsFrame.Show(self.g.UMMSettingsFrame)
        self.assertEqual(self.g.UMMSettingsFrameRow6Label.text, "Mail window scale")
        self.assertEqual(self.g.UMMSettingsFrameRow6Value.text, "1.00")
        self.h.script("UMMSettingsFrameRow6Plus")
        self.step()
        self.assertEqual(self.g.UMMSettingsFrameRow6Value.text, "1.05")
        self.assertAlmostEqual(self.scale(), 1.26)
        left, top, right, bottom = self.window_rect()
        self.assertAlmostEqual(left, 404)
        self.assertAlmostEqual(top, 120)
        self.assertAlmostEqual(right - left, 957.6)
        self.assert_sizes_hold()

        # /umm scale, with a decimal comma too; out of range changes nothing
        self.scale_command("1,5")
        self.assertAlmostEqual(self.scale(), 1.8)
        self.assertEqual(self.g.UMMSettingsFrameRow6Value.text, "1.50")
        self.assertTrue(any("mail window scale: 1.50 (/umm scale 0.7 - 1.5)" in line for line in self.chat()))
        self.scale_command("2")
        self.assertAlmostEqual(self.scale(), 1.8)
        self.assertTrue(any("/umm scale <0.7 - 1.5>" in line for line in self.chat()))
        self.assertAlmostEqual(self.window_rect()[0], 404)

        # grown past the right edge of the screen, it moves back in whole
        self.scale_command("1")
        self.drag_title(700, 0)
        self.assertAlmostEqual(self.window_rect()[2], 1920, msg="dragged as far right as it goes")
        self.scale_command("1.5")
        left, _, right, _ = self.window_rect()
        self.assertAlmostEqual(right, 1920)
        self.assertAlmostEqual(left, 1920 - 760 * 1.8)

        # shut and opened again smaller: where it was dragged to, at the scale of the setting
        self.close()
        self.scale_command("0.7")
        self.open()
        self.assertAlmostEqual(self.scale(), 0.84)
        left, top, _, _ = self.window_rect()
        self.assertAlmostEqual(left, 1008)
        self.assertAlmostEqual(top, 120)
        self.assert_sizes_hold()

    def test_the_smallest_and_the_biggest_scale_keep_the_layout_and_every_click(self):
        for setting in ("0.7", "1.5"):
            with self.subTest(setting=setting):
                self.scale_command(setting)
                self.open()
                self.assertAlmostEqual(self.scale(), 1.2 * float(setting))
                self.assert_sizes_hold()
                for i in (2, 3, 4, 5, 1):
                    self.assertEqual(self.click_on(f"UMMModernTab{i}"), f"UMMModernTab{i}")
                    self.assert_sizes_hold()
                self.drag_title(-40, 25)
                self.g.RomLayout.Relayout()
                self.assert_sizes_hold()
                left, top, right, bottom = self.window_rect()
                for x, y in [(right + 3, top + 40), (left + 40, bottom + 3), (left - 3, top + 40)]:
                    hit = self.g.RomLayout.FrameAt(x, y)
                    self.assertTrue(hit is None or hit.name == "UIParent", f"{hit and hit.name} at {(x, y)}")
                self.close()

    def test_the_title_bar_starts_with_the_inbox_tab_and_the_gold_follows_the_tabs(self):
        self.g.ummSetMoney(CAP)
        self.open()
        left, top, right, _ = self.window_rect()
        s = self.scale()

        def x_in_window(widget):
            x, _ = widget.GetPos(widget)
            return round((x - left) / s, 6)

        tabs = [self.g[f"UMMModernTab{i}"] for i in range(1, 6)]
        self.assertEqual(x_in_window(tabs[0]), 8)
        for tab, following in zip(tabs, tabs[1:]):
            self.assertEqual(x_in_window(following) - (x_in_window(tab) + tab.width), 4, "side by side, 4 apart")
            self.assertGreaterEqual(tab.width, 84)
        self.assertTrue(self.label("UMMModernTab1").startswith("Inbox"))
        self.assertEqual([self.label(f"UMMModernTab{i}") for i in range(2, 6)], ["Compose", "Gold mail", "Mass send", "Activity"])
        self.assertNotIn("Mail", self.texts("UMMModernFrame"), "no window title")
        gold = self.g.UMMModern.gold
        self.assertEqual(gold.text, "999,999,999")
        self.assertGreater(x_in_window(gold), x_in_window(tabs[-1]) + tabs[-1].width)
        self.assertLessEqual(x_in_window(gold) + gold.width, x_in_window(self.g.UMMModernGear))
        self.assertGreaterEqual(gold.width, self.g.UMMModern.TextWidth("999,999,999", 13), "all of it fits")
        self.assertEqual(self.click_on("UMMModernTab1"), "UMMModernTab1")

    def box(self, name):
        """A frame's place and size in window units."""
        left, top, _, _ = self.window_rect()
        s = self.scale()
        w = self.g[name]
        x, y = w.GetPos(w)
        width, height = w.GetRealSize(w)
        return round((x - left) / s, 6), round((y - top) / s, 6), round(width / s, 6), round(height / s, 6)

    def test_tick_all_joins_the_filters_take_all_takes_its_place_and_the_bottom_row_moves_left(self):
        self.lua.execute('ummMail("Bank", 1000)')
        self.open()
        row = [self.box(f"UMMModernInboxFilter{i}") for i in range(1, 5)]
        row += [self.box("UMMModernInboxSelect"), self.box("UMMModernInboxFrom")]
        self.assertEqual(len({b[1] for b in row}), 1, "All, Gold, Items, Unread, Tick all, From: one row")
        for a, b in zip(row, row[1:]):
            self.assertEqual(b[0] - (a[0] + a[2]), 4, "left to right, 4 apart")
        search, take, who = self.box("UMMModernInboxSearch"), self.box("UMMModernInboxTake"), row[-1]
        self.assertEqual(take[1], search[1], "Take all is where Tick all was, beside the search")
        self.assertEqual(take[0] - (search[0] + search[2]), 4)
        self.assertEqual((take[0], take[2]), (who[0], who[2]), "right under From, as wide")
        bottom = [self.box(n) for n in ("UMMModernInboxClean", "UMMModernInboxDelete", "UMMModernInboxReturn")]
        self.assertEqual(bottom[0][0], search[0], "Delete emptied starts the bottom row now")
        for a, b in zip(bottom, bottom[1:]):
            self.assertEqual(b[0] - (a[0] + a[2]), 4, "Delete emptied, Delete, then Return last")
        self.assertEqual(bottom[-1][0] + bottom[-1][2], search[0] + search[2])
        for name in ("UMMModernInboxSelect", "UMMModernInboxFrom", "UMMModernInboxTake", "UMMModernInboxClean",
                     "UMMModernInboxDelete", "UMMModernInboxReturn"):
            self.assertEqual(self.g.RomLayout.FrameAt(*self.center(name)).name, name)
        # a click just past Delete emptied lands on nothing
        clean = self.g.UMMModernInboxClean
        x, y = clean.GetPos(clean)
        w, h = clean.GetRealSize(clean)
        self.assertNotIn(self.click_at(x + w + 2 * self.scale(), y + h / 2),
                         ("UMMModernInboxDelete", "UMMModernInboxReturn"))
        self.assertEqual(self.inbox(), ["Mail 1"], "nothing went")

    def list_rect(self):
        picker = self.g.UMMModernPicker
        x, y = picker.GetPos(picker)
        w, h = picker.GetRealSize(picker)
        return x, y, x + w, y + h

    def test_the_open_name_list_leaves_send_free_and_a_click_past_it_closes_it(self):
        self.lua.execute('ummItem(1, "Herb", 5)')
        self.open()
        self.page("compose")
        self.assertEqual(self.click_on("UMMModernComposeTo"), "UMMModernComposeTo")
        self.assertTrue(self.shown("UMMModernPicker"))
        left, top, right, bottom = self.list_rect()
        for name in ("UMMModernComposeSend", "UMMModernComposePreset6", "UMMModernComposeReset"):
            _, y = self.g[name].GetPos(self.g[name])
            self.assertGreaterEqual(y, bottom, f"{name} is under the name list")
        # a click on something beside it closes the list and still does what it is for
        self.assertEqual(self.click_on("UMMModernComposePreset5"), "UMMModernComposePreset5")
        self.assertFalse(self.shown("UMMModernPicker"))
        self.assertEqual(self.g.UMMModernComposeMoney.text, "100,000,000")
        # an item picked up in the bags closes it too: it covers the +
        self.assertEqual(self.click_on("UMMModernComposeTo"), "UMMModernComposeTo")
        self.assertTrue(self.shown("UMMModernPicker"))
        self.g.ummCursor = 1001
        self.step(0.3)
        self.assertFalse(self.shown("UMMModernPicker"))
        self.assertEqual(self.click_on("UMMModernComposeAdd"), "UMMModernComposeAdd")
        self.assertTrue(self.shown("UMMModernComposeSlot1"))
        self.assertEqual(self.click_on("UMMModernComposeCOD"), "UMMModernComposeCOD")
        self.assertEqual(self.g.ummFocused(), "UMMModernComposeMoney")

    def test_the_name_list_opens_left_of_the_window_beside_every_box(self):
        self.open()
        left, top, right, bottom = self.window_rect()
        boxes = [("compose", "UMMModernComposeTo"), ("mass", "UMMModernMassTo")]
        boxes += [("gold", f"UMMModernGoldLine{i}To") for i in range(1, 31)]
        for page, name in boxes:
            if self.g.UMMModern.page != page:
                self.page(page)
            self.assertEqual(self.click_on(name), name)
            self.assertTrue(self.shown("UMMModernPicker"), name)
            x, y, r, b = self.list_rect()
            self.assertAlmostEqual(r, left - 4 * self.scale(), msg=f"{name}: right beside the window")
            self.assertTrue(0 <= x and 0 <= y and b <= 1080, f"{name}: on the screen {(x, y, r, b)}")
            bx, by = self.g[name].GetPos(self.g[name])
            _, bh = self.g[name].GetRealSize(self.g[name])
            self.assertTrue(y <= by and by + bh <= b, f"the list stands level with {name}")
            self.assertEqual(self.click_on(name), name, "nothing of the page is covered")

    def test_at_the_screens_left_edge_the_name_list_stays_inside_the_window(self):
        self.open()
        self.drag_title(-1000, 0)
        left, top, right, bottom = self.window_rect()
        self.assertEqual(left, 0)
        boxes = [("compose", "UMMModernComposeTo"), ("mass", "UMMModernMassTo")]
        boxes += [("gold", f"UMMModernGoldLine{i}To") for i in range(1, 31)]
        for page, name in boxes:
            if self.g.UMMModern.page != page:
                self.page(page)
            self.assertEqual(self.click_on(name), name)
            self.assertTrue(self.shown("UMMModernPicker"), name)
            x, y, r, b = self.list_rect()
            self.assertTrue(left <= x and top <= y and r <= right and b <= bottom, f"{name}: {(x, y, r, b)}")
            bx, by = self.g[name].GetPos(self.g[name])
            _, bh = self.g[name].GetRealSize(self.g[name])
            self.assertTrue(b <= by + 4 or y >= by + bh - 4, f"the list covers {name}")
            self.h.script(name, "OnEscapePressed")

    def test_the_review_list_takes_its_clicks(self):
        self.g.ummSetMoney(1_000_000)
        self.open()
        self.page("compose")
        self.type("UMMModernComposeTo", "Alt1")
        self.type("UMMModernComposeMoney", "1000")
        self.step()
        self.click("UMMModernComposeSend")
        self.assertTrue(self.shown("UMMModernReview"))
        self.assert_sizes_hold()
        self.assertEqual(self.click_on("UMMModernReviewBack"), "UMMModernReviewBack")
        self.assertFalse(self.shown("UMMModernReview"))
        self.assertEqual(self.lua_list("ummSent"), [])
        self.click("UMMModernComposeSend")
        self.assertEqual(self.click_on("UMMModernReviewGo"), "UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.assertEqual(self.delivered("recipient", "money"), [("Alt1", 1000)])

    def test_the_question_covers_the_page_and_takes_its_clicks(self):
        self.lua.execute('ummMail("Pal", 500)')
        self.open()
        self.assertEqual(self.click_on("UMMModernInboxRow1Check"), "UMMModernInboxRow1Check")
        spot = self.center("UMMModernInboxReturn")
        self.assertEqual(self.click_at(*spot), "UMMModernInboxReturn")
        self.assertTrue(self.shown("UMMModernAsk"))
        self.assert_sizes_hold()
        self.assertEqual(self.click_at(*spot), "UMMModernAsk", "a second click there does nothing")
        self.assertTrue(self.shown("UMMModernAsk"))
        self.assertEqual(self.click_on("UMMModernAskNo"), "UMMModernAskNo")
        self.assertFalse(self.shown("UMMModernAsk"))
        self.click_at(*spot)
        self.assertEqual(self.click_on("UMMModernTab2"), "UMMModernTab2", "the tabs stay free; leaving means no")
        self.assertFalse(self.shown("UMMModernAsk"))
        self.click_on("UMMModernTab1")
        self.click_at(*spot)
        self.assertEqual(self.click_on("UMMModernAskYes"), "UMMModernAskYes")
        self.until("not UMMMailManager:IsAutomating()")
        self.assertEqual(self.lua_list("ummReturns"), ["Mail 1"])

    def test_the_settings_window_keeps_its_sizes_and_moves_by_its_title_bar(self):
        window = "UMMSettingsFrame"
        self.settings()
        self.assert_sizes_hold(window)
        left, top, right, bottom = self.window_rect(window)
        self.assertAlmostEqual(right - left, 620 * 1.2)
        self.assertAlmostEqual((left + right) / 2, 960, msg="centred on the 1920 wide screen")
        x, y = left + 300, top + 15
        self.assertEqual(self.g.RomLayout.Down(x, y), "UMMSettingsFrameTitle")
        self.step()
        self.g.cursorX, self.g.cursorY = x - 200, y + 40
        self.step()
        self.g.RomLayout.Up(x - 200, y + 40)
        self.step()
        self.assertAlmostEqual(self.window_rect(window)[0], left - 200)
        self.assertAlmostEqual(self.window_rect(window)[1], top + 40)
        self.g.RomLayout.Relayout()
        self.assert_sizes_hold(window)
        # it opens where it was left, and every part of it takes its click
        self.g.UMMSettingsFrame.Hide(self.g.UMMSettingsFrame)
        self.settings()
        self.assertAlmostEqual(self.window_rect(window)[0], left - 200)
        for name in ("Row1Plus", "Row6Minus", "Check8", "Preset10", "SavePresets", "Reset", "ConfirmNo", "SpeedDefaults", "Close"):
            self.assertEqual(self.click_on(window + name), window + name)
        self.assertFalse(self.shown(window))

    def test_mass_send_bags_are_rounded_like_the_game_bags(self):
        self.open()
        self.page("mass")
        textures = self.lua.eval('''(function()
          local out = {}
          for _, w in pairs(ummWidgets) do
            if w.kind == "Texture" and w.parent == "UMMModernMassGrid" and w.texture then
              local file = string.match(w.texture, "([^/\\\\]+)%.tga$") or w.texture
              out[file] = (out[file] or 0) + 1
            end
          end
          return out end)()''')
        counts = dict(textures.items())
        self.assertEqual(counts.get("bagpanel"), 6, "one rounded panel per bag")
        self.assertEqual(counts.get("slot"), 180, "a rounded slot under every cell")
        self.assertEqual(counts.get("round-32-32"), 180, "and a rounded mark over it")
        for name in ("bagpanel", "slot", "round-32-32"):
            self.assertTrue((UMM / "Textures" / "Modern" / f"{name}.tga").is_file())


class TextFitTests(ModernWindowFixture, unittest.TestCase):
    """Every text the window writes has the room it needs, measured with the font the addon ships: none ends in
    dots, and a button's text keeps to one line. Names, subjects and items are short here; in game a long one is cut."""

    def setUp(self):
        super().setUp()
        self.lua.execute('''
          ummSetMoney(48250000)
          ummMail("Alt1", 999999999, { subject = "gold" })
          ummMail("Alt2", 999999999, { subject = "gold" })
          ummMail("Pal", 0, { subject = "Stuff", body = "Here you go", items = { { name = "Herb", icon = "Icons/Herb", count = 5 } } })
          ummMail("Guildmate", 0, { subject = "Bow", cod = 25000000, items = { { name = "Bow", icon = "Icons/Bow", count = 1 } } })
          ummItem(1, "Herb", 5); ummItem(2, "Ore", 9); ummItem(3, "Herb", 2)
          function ummLabels(root)
            local out = {}
            for name, w in pairs(ummWidgets) do
              if w.kind == "FontString" and (w.text or "") ~= "" and (w.width or 0) > 1 then
                local up = w
                while up and up.visible and up.name ~= root do up = ummWidgets[up.parent] end
                if up and up.visible then
                  local on = ummWidgets[w.parent].kind
                  table.insert(out, { name = w.parent, text = string.gsub(string.gsub(w.text, "|c%x%x%x%x%x%x%x%x", ""), "|r", ""),
                    size = w.fontSize or 12,
                    width = w.width, height = w.height, button = on == "Button" or on == "CheckButton" })
                end
              end
            end
            return out
          end
        ''')

    def check(self, where, root="UMMModernFrame"):
        labels = list(self.g.ummLabels(root).values())
        self.assertGreater(len(labels), 10, where)
        for label in labels:
            room = 1 if label.button else max(1, int(label.height / label.size + 0.1))
            lines = FONT.lines(label.text, label.size, label.width)
            self.assertLessEqual(lines, room, f"{where}: {label.name} has {label.width} x {label.height} for {label.text!r}")

    def test_the_inbox(self):
        self.open()
        self.check("inbox")
        for i in (3, 4):
            self.click(f"UMMModernInboxRow{i}")
            self.check(f"mail {i}, not read")
            self.click("UMMModernReaderShow")
            self.step(0.5)
            self.check(f"mail {i}")
        for _ in range(5):
            self.click("UMMModernInboxFrom")
            self.check("the From button")
        self.click("UMMModernInboxSelect")
        self.check("all ticked")
        self.click("UMMModernInboxReturn")
        self.check("the question before mails go back")

    def test_compose(self):
        self.open()
        self.page("compose")
        self.check("compose")
        self.click_box("UMMModernComposeTo")
        self.check("the name list")
        self.type("UMMModernComposeTo", "Alt1")
        self.click("UMMModernComposePreset5")
        self.click("UMMModernComposePreset5")
        self.type("UMMModernComposeBody", "word " * 900)
        self.lua.execute("ummCursor = 1")
        self.click("UMMModernComposeAdd")
        self.check("compose with everything in it")
        self.click("UMMModernComposeSend")
        self.check("the check before sending")
        self.click("UMMModernReviewBack")
        self.click("UMMModernComposeCOD")
        self.check("C.O.D. without a price")
        self.type("UMMModernComposeMoney", "999,999,999")
        self.check("C.O.D.")

    def test_gold_mail(self):
        self.open()
        self.page("gold")
        self.check("gold mail")
        for i in range(1, 31):
            self.type(f"UMMModernGoldLine{i}To", f"Wolfsbane{i}")
            self.type(f"UMMModernGoldLine{i}Amount", "60,000,000")
        self.g.UMMModern.Picker.Close()
        self.step(0.5)
        self.check("30 gold mails")
        self.type("UMMModernGoldAll", "999,999,999")
        self.click("UMMModernGoldAssign")
        self.step(0.5)
        self.check("more gold than there is")
        self.click("UMMModernSideInbox")
        self.step(0.5)
        self.check("more gold than on hand")
        self.type("UMMModernGoldLine1To", "")
        self.step(0.5)
        self.check("gold without a name")

    def test_mass_send(self):
        self.open()
        self.page("mass")
        self.step(0.5)
        self.check("mass send")
        self.click("UMMModernMassCat36")
        self.lua.execute('for slot = 1, 3 do UMMBagManager.ItemList[slot].Marked = true end; UMMModern.pages.mass.BagsChanged()')
        self.step(0.5)
        self.check("marked, no name")
        self.type("UMMModernMassTo", "Alt2")
        self.g.UMMModern.Picker.Close()
        self.step(0.5)
        self.check("marked")
        self.click("UMMModernMassCOD")
        self.step(0.5)
        self.check("C.O.D. prices")
        self.type("UMMModernMassPrice1", "999,999,999")
        self.step(0.5)
        self.check("a C.O.D. price")
        self.click("UMMModernMassSend")
        self.check("the question about items without a price")

    def test_activity(self):
        self.open()
        self.lua.execute('''
          local item = { name = "Herb", count = 5 }
          for i = 1, 12 do UMMModern.Log({ kind = "mail", to = "Pal", item = item, src = {} }, "ok") end
          UMMModern.Log({ kind = "take", money = 999999999, sender = "Alt1" }, "ok")
          UMMModern.Log({ kind = "mail", to = "Pal", money = 999999999, src = { kind = "gold" } }, "ok")
          UMMModern.Log({ kind = "mail", to = "Pal", item = item, src = {} }, "skipped", "UMM_M_REASON_MOVED")
          for _, reason in ipairs({ "stopped", "attach", "timeout", "server", "mailbox closed", "gold" }) do
            UMMModern.Log({ kind = "mail", to = "Pal", item = item, src = {} }, "failed", reason)
          end
          for _, reason in ipairs({ "missing", "cap", "take" }) do
            UMMModern.Log({ kind = "take", money = 999999999, sender = "Alt1" }, "failed", reason)
          end
        ''')
        self.page("activity")
        self.check("activity")

    def test_the_settings_window(self):
        self.settings()
        self.check("settings", "UMMSettingsFrame")
        for i in range(1, 7):
            self.click(f"UMMSettingsFrameRow{i}Plus")
        self.type("UMMSettingsFramePreset3", "25000000")
        self.check("settings, edited", "UMMSettingsFrame")
        for button in ("Reset", "Defaults"):
            self.click("UMMSettingsFrame" + button)
            self.check(f"settings, the question of {button}", "UMMSettingsFrame")
            self.click("UMMSettingsFrameConfirmNo")

    def test_messages_fit_the_status_line(self):
        self.open()
        source = "".join((UMM / "Modern" / name).read_text(encoding="utf-8") for name in MODERN_FILES)
        shown = {name for line in source.split("\n") if "M.Status(" in line for name in re.findall(r"UMM_[A-Z0-9_]+", line)}
        shown |= set(re.findall(r"UMM_M_(?:Q|ERR)_[A-Z0-9_]+|UMM_M_CO_(?:BOUND|TWICE|FULL|GONE|BAGERR)|UMM_MSI_GAVEUP", source))
        self.assertGreater(len(shown), 40)
        for name in sorted(shown):
            text = self.g[name]
            self.assertIsNotNone(text, name)
            text = re.sub(r"%[-0-9.]*[df]", "100", text).replace("%s", "999,999,999")
            self.g.UMMModern.Status(text)
            self.check(name)


class GermanTextFitTests(TextFitTests):
    locale = "DE"

    def test_the_window_speaks_german(self):
        self.open()
        self.assertEqual([self.label(f"UMMModernTab{i}") for i in range(1, 6)],
                         ["Posteingang  4", "Senden", "Goldversand", "Massenversand", "Aktivität"])


class PlanTests(ModernWindowFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.assertTrue(self.g.UMMModern_Load())
        self.P = self.g.UMMModern.Plan

    def parts(self, text, limit=None):
        return list(self.P.SplitBody(text, limit).values())

    def test_long_text_splits_at_spaces_and_lines_and_never_inside_a_letter(self):
        text = " ".join(f"line{i:04d}" for i in range(500))
        parts = self.parts(text)
        self.assertEqual(len(parts), 3)
        self.assertTrue(all(len(part) <= 2000 for part in parts))
        self.assertEqual(" ".join(parts), text)

        lines = "\n".join("x" * 99 for _ in range(30))   # 2999 bytes in lines of 100
        parts = self.parts(lines)
        self.assertEqual("\n".join(parts), lines)
        self.assertTrue(all(not part.startswith("\n") and len(part) <= 2000 for part in parts))

        accents = "é" * 1500   # 3000 bytes, no space anywhere
        raw = self.P.SplitBody(accents)
        pieces = [raw[i] for i in range(1, len(raw) + 1)]
        self.assertTrue(all(len(piece.encode("utf-8")) <= 2000 for piece in pieces))
        self.assertEqual("".join(pieces), accents)
        self.assertEqual(self.parts(""), [""])

    def test_gold_rows_use_gold_on_hand_first_when_it_blocks_every_inbox_mail(self):
        steps, short, hand = self.lua.eval('''
          (function()
            local rows, pool = {}, {}
            for i = 1, 3 do rows[i] = { to = "Alt"..i, amount = 999999999 } end
            for i = 1, 3 do pool[i] = { sender = "Bank", money = 999999999, subject = "Cap "..i } end
            return UMMModern.Plan.Gold(rows, 50000000, pool)
          end)()''')
        kinds = [(s.kind, s.to or s.subject, s.money) for s in steps.values()]
        self.assertEqual(kinds, [("mail", "Alt3", 50_000_000), ("take", "Cap 1", CAP), ("mail", "Alt1", CAP),
                                 ("take", "Cap 2", CAP), ("mail", "Alt2", CAP), ("take", "Cap 3", CAP),
                                 ("mail", "Alt3", 949_999_999)])
        self.assertEqual(dict(short.items()), {})
        self.assertEqual(hand, 50_000_000)

    def test_a_row_that_can_not_be_paid_is_named(self):
        plan = self.lua.eval('''UMMModern.Plan.Compose({ to = "", gold = {
            { to = "Alt1", amount = 600000000, row = 1 }, { to = "Alt2", amount = 600000000, row = 2 } } },
          { hand = 100000000, pool = { { sender = "Bank", money = 500000000, subject = "Big" } }, player = "SenderOne" })''')
        self.assertEqual(dict(plan.shortRows.items()), {2: 600_000_000})
        self.assertEqual(list(plan.errors.values()),
                         ["Not enough gold: 600,000,000 short, even with the inbox."])
        # with the inbox's gold left out of it, the way to let it in comes second
        plan = self.lua.eval('''UMMModern.Plan.Compose({ to = "Alt1", gold = { { to = "", amount = 700 } } },
          { hand = 500, pool = {}, player = "SenderOne", inboxOff = true })''')
        self.assertEqual(list(plan.errors.values()), ["Not enough gold on this character: 200 short.",
                                                      "The tick on the right lets Send use the inbox's gold too."])

    def test_a_short_note_rides_in_the_gold_mail_and_missing_parts_are_named(self):
        plan = self.lua.eval('''UMMModern.Plan.Compose({ to = "Alt1", subject = "Rent", body = "for May",
          gold = { { to = "", amount = 1000, row = 1 } } }, { hand = 5000, player = "SenderOne" })''')
        steps = list(plan.steps.values())
        self.assertEqual([(s.to, s.subject, s.body, s.money) for s in steps], [("Alt1", "Rent", "for May", 1000)])
        self.assertEqual(plan.mails, 1)

        def errors(form):
            return list(self.lua.eval(f'UMMModern.Plan.Compose({form}, {{ hand = 0, player = "SenderOne" }})').errors.values())
        self.assertEqual(errors('{ to = "Alt1", subject = "", body = "text" }'), ["Enter a subject."])
        self.assertEqual(errors('{ to = "", subject = "Hi", body = "" }'), ["Enter a name in To."])
        self.assertEqual(errors('{ to = "senderone", subject = "Hi" }'), ["You can't send mail to yourself (senderone)."])
        self.assertEqual(errors('{ to = "Alt1" }'), ["Nothing to send yet: write a mail, add an item, or enter gold."])


class QueueTests(ModernWindowFixture, unittest.TestCase):
    """What a Send does around its mails (Modern/Queue.lua)."""

    def send_gold(self, name, amount):
        self.page("compose")
        self.type("UMMModernComposeTo", name)
        self.type("UMMModernComposeMoney", str(amount))
        self.step()
        self.click("UMMModernComposeSend")
        self.click("UMMModernReviewGo")
        self.until("not UMMQueue:Busy()")
        self.step(1)

    def test_only_the_mails_it_emptied_are_deleted(self):
        # an empty mail from the same sender with the same subject, before and behind the gold mail
        self.lua.execute('''
          ummMail("Bank", 0, { subject = "Gold", body = "first note" })
          ummMail("Bank", 500000, { subject = "Gold" })
          ummMail("Pal", 0, { subject = "Hello" })
          ummMail("Bank", 0, { subject = "Gold", body = "second note" })
        ''')
        self.open()
        self.send_gold("Alt1", 500_000)
        self.assertEqual(self.delivered("recipient", "money"), [("Alt1", 500_000)])
        self.assertEqual([mail.body for mail in self.lua_list("ummInbox")], ["first note", None, "second note"])
        self.assertEqual(self.lua_list("ummDeletes"), ["Gold"])

    def test_several_emptied_mails_are_deleted_from_the_last_up(self):
        self.lua.execute('''
          for i = 1, 3 do
            ummMail("Bank", i * 1000, { subject = "Part" })
            ummMail("Bank", 0, { subject = "Part", body = "note "..i })
          end
        ''')
        self.open()
        self.send_gold("Alt1", 6000)
        self.assertEqual(self.delivered("money"), [(6000,)])
        self.assertEqual([mail.body for mail in self.lua_list("ummInbox")], ["note 1", "note 2", "note 3"])

    def test_emptied_mails_stay_when_the_inbox_setting_says_so(self):
        self.lua.execute('ummMail("Bank", 500000, { subject = "Gold" })')
        self.g.UMMSettings.Set(self.g.UMMSettings, "CheckTakeDeleteEmpty", False)
        self.open()
        self.send_gold("Alt1", 500_000)
        self.assertEqual(self.inbox(), ["Gold"])

    def test_a_mail_the_game_refuses_is_named_with_the_reason_in_words(self):
        self.lua.execute("ummFailSends = 1")
        self.open()
        self.mark_an_item()
        self.type("UMMModernMassTo", "Alt1")
        self.click("UMMModernMassFast")   # fast: no second try
        self.until("not UMMQueue:Busy()")
        reason = self.g.UMM_REASON_SERVER
        self.assertEqual(reason, "refused by the server")
        said = f"Herb: this mail failed 1 times ({reason}). Stopped so nothing gets stuck."
        self.assertTrue(any(said in text for text in self.chat() + [self.status()]), self.chat()[-3:] + [self.status()])
        self.page("activity")
        self.assertTrue(any(reason in text for text in self.texts("UMMModernActivity")))

    def test_a_send_that_ends_with_the_mailbox_counts_one_mail_as_one(self):
        herbs = ("Herb", "Herb leaf", "Herb root")
        for marked, sent, said in ((1, 0, "Stopped: the mail was not sent."),
                                   (3, 1, "Stopped: 1 of 3 mails sent. What was not sent is still there.")):
            with self.subTest(marked=marked):
                self.setUp()
                for slot, name in enumerate(herbs[1:marked], 2):
                    self.g.ummItem(slot, name, 1)
                self.open()
                self.mark_an_item()
                self.type("UMMModernMassTo", "Alt1")
                self.click("UMMModernMassFast")
                self.until(f"#ummDelivered == {sent}")
                self.close()
                self.assertEqual(len(self.delivered("item")), sent)
                self.assertIn(said, self.chat()[-1])

    def test_gold_left_over_from_a_failed_mail_goes_with_no_other(self):
        # the game keeps it for the next mail, also when its own window or another addon had put it there
        for left in ("SetSendMailMoney(5000, 0)", "SetSendMailCOD(5000, 0)"):
            with self.subTest(left=left):
                self.setUp()
                self.lua.execute(left)
                self.open()
                self.mark_an_item()
                self.type("UMMModernMassTo", "Alt1")
                self.click("UMMModernMassFast")
                self.until("not UMMQueue:Busy()")
                self.assertEqual(self.delivered("item", "money", "cod"), [("Herb", 0, 0)])

    def test_every_reason_the_sender_gives_has_words(self):
        words = self.g.UMMReasonText
        self.assertEqual(words("stopped"), "stopped")
        for reason in ("attach", "timeout", "server", "mailbox closed", "gold", "missing", "cap", "take"):
            self.assertNotEqual(words(reason), reason)
            self.assertNotIn("UMM_", words(reason))
        self.assertEqual((words("something new"), words(None)), ("something new", "?"))


class CommandTests(ModernWindowFixture, unittest.TestCase):
    """/umm, without and with the settings window open."""

    def test_switches_say_how_they_stand_and_change_only_with_on_or_off(self):
        for word, text in (("shortcuts", "Mail shortcuts"), ("namelist", "Open name list by itself"),
                           ("inboxgold", "Use gold from the inbox"), ("askreturn", "Ask before returning mail"),
                           ("slotcheck", "Wait for item in send slot")):
            says = lambda state: [f"{text}: {state} (/umm {word} on|off)"]
            self.assertEqual(self.command(word), says("on"))
            self.assertEqual(self.command(word + " off"), says("off"))
            self.assertEqual(self.command(word), says("off"))
            self.assertEqual(self.command(word + " maybe"), says("off"))
            self.assertEqual(self.command(word.upper() + " ON"), says("on"))

    def test_gold_sets_up_to_ten_presets_and_a_dash_empties_one(self):
        default = "100,000 / 1,000,000 / 10,000,000 / 50,000,000 / 100,000,000 / 200,000,000 / 250,000,000 / 500,000,000 / " \
                  "750,000,000 / 999,999,999"
        self.assertEqual(self.command("gold"), [f"gold presets: {default}"])
        self.assertEqual(self.command("gold 5 - 7,500"), ["gold presets: 5 / - / 7,500" + default[len("100,000 / 1,000,000 / 10,000,000"):]])
        wrong = "Enter whole gold amounts from 1 to 999,999,999."
        for bad in ("gold 1 two", "gold 0", "gold " + "1 " * 11, "gold 1000000000"):
            self.assertEqual(self.command(bad)[0], wrong, bad)
            self.assertIn("5 / - / 7,500", self.command("gold")[0], "nothing changed")
        self.assertIn("5 / 2 / 7,500", self.command("gold 5 2")[0], "the ones not given stay")
        self.assertIn("5 / 2 / 12,345,678", self.command("gold 5 2 12.345.678")[0], "dots between the thousands")
        self.assertEqual(self.command("gold 1.5")[0], wrong)
        self.assertEqual(self.command("gold 1.0000")[0], wrong)

    def test_help_names_every_command(self):
        text = "\n".join(self.command("help"))
        for word in ("fastdelay", "delay", "batch", "retries", "stop", "trace", "x", "slotcheck", "shortcuts", "gold",
                     "inboxgold", "askreturn", "ui", "scale", "namelist"):
            self.assertRegex(text, rf"(?m)^/umm {word}\b")
        self.assertNotIn("nil", text)
        self.assertNotIn("UMM_", text)


class ModernXmlTests(unittest.TestCase):
    def test_the_xml_files_are_what_the_generator_writes(self):
        spec = importlib.util.spec_from_file_location("gen_umm_modern_xml", ROOT / "tools/gen_umm_modern_xml.py")
        generator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(generator)
        self.assertEqual((UMM / "Modern/Modern.xml").read_text(encoding="utf-8"), generator.build())
        self.assertEqual((UMM / "Menu/Settings.xml").read_text(encoding="utf-8"), generator.build_settings())

    def test_the_xml_holds_bare_frames_whose_handlers_all_go_through_the_loader(self):
        for path, least in (("Modern/Modern.xml", 3), ("Menu/Settings.xml", 30)):
            root = ET.parse(UMM / path).getroot()
            handlers = 0
            parents = {child: parent for parent in root.iter() for child in parent}
            name_of = lambda element: element.get("name")
            for element in root.iter():
                tag = element.tag.split("}")[-1]
                above = []
                node = element
                while node in parents:
                    node = parents[node]
                    above.append(name_of(node))
                # no art and no positions: the Lua draws and places everything. The one label is the ruler
                # that texts are measured with; the edit boxes' templates carry their font.
                if tag in {"Layers", "Layer", "Anchors", "Anchor"}:
                    self.assertIn("UMMModernMeasure", above, name_of(element))
                self.assertNotIn(tag, {"Texture", "Backdrop"})
                if tag == "FontString":
                    self.assertTrue(name_of(element) == "UMMModernRuler"
                                    or above[0] in ("UMMModernEditTemplate", "UMMModernGoldTemplate", "UMMModernBodyTemplate"), above)
                if tag.startswith("On"):
                    handlers += 1
                    self.assertTrue(element.text.startswith("UMMModern_On(")
                                    or element.text in ("UMMSettingsUI_Show();", "UMMSettingsUI_Hide();"), element.text)
            self.assertGreaterEqual(handlers, least)

    def test_every_frame_has_a_size_so_the_client_never_ties_it_to_its_parent(self):
        # Without a <Size> the client gives a frame anchor size 0 x 0, "as big as my parent", and
        # puts it back to its parent's size whenever what it hangs from moves (CUiLayout::ResetSize).
        modern, settings = (ET.parse(UMM / name).getroot() for name in ("Modern/Modern.xml", "Menu/Settings.xml"))
        templates = {e.get("name"): e for e in settings if e.get("virtual") == "true"}

        def sized(element):
            size = element.find("ui:Size/ui:AbsDimension", support.NS)
            if size is not None:
                return float(size.get("x")) > 0 and float(size.get("y")) > 0
            base = templates.get(element.get("inherits"))   # the game's own templates do not count
            return base is not None and sized(base)

        for root, least in ((modern, 300), (settings, 40)):
            frames = [e for e in root.iter() if e.tag.split("}")[-1] in ("Frame", "Button", "EditBox")]
            self.assertGreater(len(frames), least)
            for element in frames:
                self.assertTrue(sized(element), element.get("name"))

    def test_the_title_bar_buttons_sit_above_its_drag_area(self):
        root = ET.parse(UMM / "Modern/Modern.xml").getroot()
        level = {e.get("name"): int(e.get("frameLevel", 0)) for e in root.iter() if e.get("name")}
        for name in ("UMMModernTab1", "UMMModernTab2", "UMMModernTab3", "UMMModernTab4", "UMMModernTab5", "UMMModernGear",
                     "UMMModernClose", "UMMModernStop"):
            self.assertGreater(level[name], level["UMMModernTitle"], name)
        settings = ET.parse(UMM / "Menu/Settings.xml").getroot()
        level = {e.get("name"): int(e.get("frameLevel", 0)) for e in settings.iter() if e.get("name")}
        self.assertGreater(level["UMMSettingsFrameClose"], level["UMMSettingsFrameTitle"])
        # and every edit box takes the mouse itself: an XML frame does only when told to
        for template in ("UMMModernEditTemplate", "UMMModernGoldTemplate", "UMMModernBodyTemplate"):
            element = next(e for e in settings if e.get("name") == template)
            self.assertEqual(element.get("enableMouse"), "true", template)

    def test_the_toc_loads_only_the_loader_and_the_frames(self):
        toc = (ROOT / "Interface/AddOns/CherrysKit/CherrysKit.toc").read_text(encoding="utf-8")
        lines = [line.strip() for line in toc.splitlines()]
        modern = [line for line in lines if "UltimateMailMod/Modern/" in line]
        self.assertEqual(modern, ["UltimateMailMod/Modern/Loader.lua", "UltimateMailMod/Modern/Modern.xml"])
        # Modern.xml's frames use Settings.xml's templates, and that window's handlers are in Settings.lua. Hubs
        # since 0.4.34 load them in this order, and a player can update this addon without the hub.
        self.assertLess(lines.index("UltimateMailMod/Menu/Settings.xml"), lines.index("UltimateMailMod/Modern/Modern.xml"))
        self.assertLess(lines.index("UltimateMailMod/Menu/Settings.lua"), lines.index("UltimateMailMod/Menu/Settings.xml"))
        loader = (UMM / "Modern/Loader.lua").read_text(encoding="utf-8")
        for name in MODERN_FILES:
            self.assertIn("Modern/Skin.lua" if name == "Skin.lua" else f'"{name[:-4]}"', loader)
            self.assertTrue((UMM / "Modern" / name).exists())


if __name__ == "__main__":
    unittest.main()
