-- Cherry's Kit additions to zBag: where the addon lives, the bag layout setting (the game's own
-- individual bags, or zBag's one combined bag) and slot numbers over the bag and bank slots.
-- Cherry's code here is GPL v2; see LICENSE.txt in the kit folder.
--
-- zBag_VAR["bagmode"]         "individual" (default), "onebag" (classic zBag) or "cherry" (separate
--                             bare bags you move and resize, zBagKitCB1-6 in zBagKit.xml)
-- zBag_VAR["slotnumbers"]     1 = numbers 1-180 over the bag slots
-- zBag_VAR["bankslotnumbers"] 1 = numbers over the bank slots
-- zBag_VAR["slothover"]       0 = numbers always shown; anything else (default) = only on the slot
--                             under the mouse
-- zBag_VAR["eqside"]          1 = the one bag's equipment slots sit in their own box attached to the
--                             right of the bag (one column, or two when the bag is shorter)
-- zBag_VAR["bankshopside"]    1 = the one bank's item shop slots (201-300) sit in their own box
--                             attached to the right of the bank, with the bank search under them

zBagKit = zBagKit or {}
local K = zBagKit

-- Reload UI runs the addon files again but keeps the old Lua state, so forget the old session's
-- decisions here or the old layout would stick.
K.onebag, K.unhooked, K.remembered, K.loadedMode, K.events = nil, nil, nil, nil, nil
K.cherryOpen, K.resizing, K.dragging = nil, nil, nil
K.storageInitialized, K.storageShared = nil, nil
K.hoverOwner, K.hoverButton, K.bagsDirty, K.cooldownsDirty = nil, nil, nil, nil

K.version = "5.07-ck23"
K.DEFAULT_SLOT_FONT_SIZE, K.MIN_SLOT_FONT_SIZE, K.MAX_SLOT_FONT_SIZE = 8, 6, 20
K.path = (CherrysKit_Paths and CherrysKit_Paths.zBag) or "Interface/AddOns/zBag/"
K.BAG_SLOTS = 180
K.BAG_PAGE = 30
K.BANK_PAGE = 40

-- Off in the Cherry's Kit hub: zBag stays loaded but leaves the game's bags alone.
function K.IsOn()
  return not (CherrysKit and CherrysKit.IsEnabled and not CherrysKit.IsEnabled("zBag"))
end

-- Different names prevent an old per-character zBag_VAR from overriding the shared copy.
-- Both settings copies remain in the game's normal SavedVariables files.
local function copySettings(value, seen)
  if type(value) ~= "table" then return value end
  seen = seen or {}
  if seen[value] then return seen[value] end
  local out = {}; seen[value] = out
  for key, item in pairs(value) do out[key] = copySettings(item, seen) end
  return out
end

function K.InitSettings()
  if K.storageInitialized then return end
  K.storageInitialized = true
  if zBag_SHARE ~= 0 then zBag_SHARE = 1 end
  if type(zBag_SHARED) ~= "table" then
    -- On the first upgrade, retain the settings the game loaded for this character.
    zBag_SHARED = copySettings(type(zBag_VAR) == "table" and zBag_VAR or {})
  end
  if type(zBag_LOCAL) ~= "table" then
    zBag_LOCAL = copySettings(type(zBag_VAR) == "table" and zBag_VAR or zBag_SHARED)
  end
  K.storageShared = zBag_SHARE == 1
  zBag_VAR = K.storageShared and zBag_SHARED or zBag_LOCAL
  K.SaveSettings()
end

-- Switching characters keeps the Lua state, and the game replaces only the tables the new character's own save
-- file has. A character without an Always/Never sell list so starts with the last one's, and quick sell would sell
-- by it: the list carries its owner's name, and another character's is not used.
function K.OwnSellList()
  local name = type(UnitName) == "function" and UnitName("player") or nil
  if type(name) ~= "string" or name == "" then return end
  if type(zBagQSItemFilter) ~= "table" or (zBagQSItemFilter.owner and zBagQSItemFilter.owner ~= name) then
    zBagQSItemFilter = {}
  end
  zBagQSItemFilter.owner = name
end

-- What each of zBag's settings is until the player changes it. Filled in whenever a copy comes into use: a character's
-- own copy can be empty, and without these Alt + right click deleted items although its tick was off.
K.DEFAULTS = {
  bag3 = 1, bag4 = 0, bag5 = 0, bag6 = 0, alwaysshow = 0, showeq = 1, showback = 1, scale = 1,
  highlighteven = 1, highlightitemquality = 1, bankreplace = 1, showitemshop = 1,
  bank2 = 1, bank3 = 1, bank4 = 1, bank5 = 1, bank6 = 1, -- 6 is the item shop bank
  bankrowitems = 10, bankshowback = 1, bankscale = 0.99, bankhighlighteven = 1, bankhighlightinspecting = 1,
  bankopenwithbag = 0, allowaltrightclickdelete = 0, usebagsearch = 1,
  quicksellstartslotnumber = 0, quicksellendslotnumber = 180, quickSellIgnoreOptions = 0,
  dontQuickSellDurability = 0, dontQuickSellLevel = 0,
  dontQuickSellRarity0 = 0, dontQuickSellRarity1 = 0, dontQuickSellRarity2 = 0,
  dontQuickSellRarity3 = 0, dontQuickSellRarity4 = 0, dontQuickSellRarity5 = 0,
  displayWackyBagIndex = 0, displayDebugMessages = 0,
}

function K.FillDefaults()
  for key, value in pairs(K.DEFAULTS) do
    if zBag_VAR[key] == nil then zBag_VAR[key] = value end
  end
end

function K.SaveSettings()
  SaveVariables("zBag_SHARE")
  SaveVariables("zBag_SHARED")
  SaveVariablesPerCharacter("zBag_LOCAL")
end

function K.SetSharing(enabled)
  zBag_SHARE = enabled and 1 or 0
  K.storageShared = enabled and true or false
  zBag_VAR = K.storageShared and zBag_SHARED or zBag_LOCAL
  K.Freeze("settings")
  ZBAG_SCALE = zBag_VAR["scale"] or 1
  ZBAG_ROW_ITEMS = zBag_VAR["rowitems"] or 10
  ZBAG_SHOWEQ = zBag_VAR["showeq"] or 1
  -- Refresh the open settings controls before they can save stale checkbox values.
  if zBagConfigFrame and zBagConfigFrame:IsVisible() and zBagConfig_Load and zBankConfig_Load then
    local sliders = { zBagRowSlider, zBagScaleSlider, zBagBRowSlider, zBagBScaleSlider }
    local previous = {}
    for i, slider in ipairs(sliders) do previous[i] = slider.loading; slider.loading = 1 end
    zBagConfig_Load()
    zBankConfig_Load()
    zBagBRowSlider:SetValue(zBag_VAR["bankrowitems"] or 10)
    zBagBScaleSlider:SetValue(zBag_VAR["bankscale"] or 0.99)
    for i, slider in ipairs(sliders) do slider.loading = previous[i] end
  end
  if zBagQuickSellConfigFrame and zBagQuickSellConfigFrame:IsVisible() then zBagQuickSellConfig_Load() end
  if zBagDeveloperConfigFrame and zBagDeveloperConfigFrame:IsVisible() then zBagDeveloperConfig_Load() end
  if K.ReloadStatColors then K.ReloadStatColors() end
  if zBag_SetItemShop then zBag_SetItemShop() end
  K.ApplyBankLayout()
  if K.ApplyMoney then K.ApplyMoney() end
  if zBag_Resize and zBag then zBag_Resize(zBag) end
  if zBagB_Resize and zBagB then zBagB_Resize(zBagB) end
  if K.UpdateCherry then K.UpdateCherry() end
  K.SaveSettings()
end

-- The layout is decided when saved settings load, and can also be switched any time from the
-- settings (Cherry's Kit): the game writes saved settings only on logout, so a Reload UI alone would
-- forget a change.
function K.Freeze(event)
  K.InitSettings()
  K.OwnSellList() -- on every event, for a client that can't name the player yet when saved settings load
  if type(zBag_VAR) ~= "table" then
    zBag_VAR = {}
  end
  K.FillDefaults()
  local var = zBag_VAR
  if K.onebag == nil then
    K.loadedMode = tostring(var["bagmode"]) .. " at " .. tostring(event or "load")
  end
  if var["bagmode"] ~= "onebag" and var["bagmode"] ~= "cherry" then
    var["bagmode"] = "individual"
  end
  if var["slotnumbers"] ~= 1 then
    var["slotnumbers"] = 0
  end
  if var["bankslotnumbers"] ~= 1 then
    var["bankslotnumbers"] = 0
  end
  if var["bankmode"] ~= "stock" and var["bankmode"] ~= "onebank" then
    var["bankmode"] = var["bagmode"] == "onebag" and "onebank" or "stock"
  end
  local want = K.IsOn() and var["bagmode"] == "onebag"
  if K.onebag == nil then
    K.onebag = want
    if not want then
      K.RestoreGameWindows() -- in case the session before a Reload UI used the one bag
    end
  elseif want and not K.onebag then
    K.onebag = true
    if K.OnSwitchedToOneBag then
      K.OnSwitchedToOneBag()
    end
  elseif K.onebag and not want and event == "settings" then
    K.onebag = false
    K.SwitchToIndividual()
  end
  if K.onebag and BagFrame and not K.unhooked then
    -- zBag's own window does the work, so the hidden game bag stops updating (a little fps boost).
    K.unhooked = true
    BagFrame:UnregisterEvent("BAG_ITEM_UPDATE")
    BagFrame:UnregisterEvent("BAG_UPDATE_COOLDOWN")
  end
end

-- Places are kept in the client's pixels. The screen is always 768 of them high and as wide as the window's shape makes
-- it, so a place from a wide window can be beyond the edge of a narrower one.
function K.ScreenWidth()
  return type(GetScreenWidth) == "function" and tonumber(GetScreenWidth()) or UIParent:GetWidth() * GetUIScale()
end

-- The x for a window `width` pixels wide: x itself, or with more than half of it out of sight the edge on that side.
function K.OnScreen(x, width)
  local screen = K.ScreenWidth()
  if x + width / 2 > screen then
    return math.max(0, screen - width)
  elseif x + width / 2 < 0 then
    return 0
  end
  return x
end

-- The one bag's and the one bank's windows go where they were left: from zBag, which hangs on the right edge of the
-- screen, and from zBagB on the left one.
local function placeWindow(window, home, x, y)
  if x and y then
    local scale, homeX = GetUIScale(), home:GetPos()
    x = K.OnScreen(homeX + x, window:GetWidth() * scale) - homeX
    window:ClearAllAnchors()
    window:SetAnchor("TOPLEFT", "TOPLEFT", home, x / scale, y / scale)
  end
end

function K.PlaceWindows()
  placeWindow(zBagBackground, zBag, zBag_VAR["bx"], zBag_VAR["by"])
  placeWindow(zBagBBackground, zBagB, zBag_VAR["bbx"], zBag_VAR["bby"])
end

-- Where the game's bag and bank windows were before the one bag moved them off screen.
function K.RememberPos(frame, key)
  if not frame or (K.remembered and K.remembered[key]) then
    return
  end
  local ok, x, y = pcall(function() return frame:GetPos() end)
  if ok and x and y and x >= 0 and y >= 0 and x < 4000 and y < 4000 then
    K.remembered = K.remembered or {}
    K.remembered[key] = true
    zBag_VAR[key] = { x, y }
  end
end

local function putBack(frame, key, point, relativePoint, x, y)
  if not frame then
    return
  end
  frame:ClearAllAnchors()
  local pos = zBag_VAR[key]
  if type(pos) == "table" and pos[1] then
    local scale = GetUIScale and GetUIScale() or 1
    frame:SetAnchor("TOPLEFT", "TOPLEFT", "UIParent", K.OnScreen(pos[1], frame:GetWidth() * scale) / scale, pos[2] / scale)
  else
    frame:SetAnchor(point, relativePoint, "UIParent", x, y)
  end
end

local function offScreen(frame)
  local ok, x = pcall(function() return frame:GetPos() end)
  local okW, width = pcall(function() return (GetScreenWidth and GetScreenWidth()) or UIParent:GetWidth() end)
  return ok and okW and x and width and x >= width - 10
end

-- One bag / one bank: the game's window stays out of view while it is open. Another addon or the game
-- itself can put it back on screen after zBag moved it, so the handler checks every time it runs.
local function anchoredOff(frame, x)
  if type(frame.GetAnchor) ~= "function" then
    return offScreen(frame)
  end
  local ok, point, relPoint, _, ax = pcall(frame.GetAnchor, frame)
  return ok and string.upper(tostring(point)) == "TOPLEFT" and string.upper(tostring(relPoint)) == "TOPRIGHT"
    and tonumber(ax) ~= nil and math.abs(ax - x) < 1
end

function K.KeepOffScreen(frame, key, x, y)
  if frame and frame:IsVisible() and not anchoredOff(frame, x) then
    K.RememberPos(frame, key)
    frame:ClearAllAnchors()
    frame:SetAnchor("TOPLEFT", "TOPRIGHT", "UIParent", x, y)
    return true
  end
  return false
end

-- Individual bags at load: make sure the game's windows listen and sit on screen.
function K.RestoreGameWindows()
  if BagFrame then
    BagFrame:RegisterEvent("BAG_ITEM_UPDATE")
    BagFrame:RegisterEvent("BAG_UPDATE_COOLDOWN")
    if offScreen(BagFrame) then
      putBack(BagFrame, "bagpos", "RIGHT", "RIGHT", -120, 0)
    end
  end
  if BagItemFrame then
    BagItemFrame:Show()
  end
  if BankFrame and not K.IsOneBank() and offScreen(BankFrame) then
    putBack(BankFrame, "bankpos", "LEFT", "LEFT", 120, 0)
  end
end

-- One bag -> individual bags without a reload: hand the game's windows back.
function K.SwitchToIndividual()
  if zBag and zBag:IsVisible() then
    zBag:Hide()
  end
  if BagFrame then
    if K.unhooked then
      BagFrame:RegisterEvent("BAG_ITEM_UPDATE")
      BagFrame:RegisterEvent("BAG_UPDATE_COOLDOWN")
      K.unhooked = false
    end
    putBack(BagFrame, "bagpos", "RIGHT", "RIGHT", -120, 0)
    if BagItemFrame then
      BagItemFrame:Show()
    end
    if BagFrame:IsVisible() then
      BagFrame:Hide() -- reopen the backpack to get the game's window
    end
  end
  if not K.IsOneBank() then
    putBack(BankFrame, "bankpos", "LEFT", "LEFT", 120, 0)
  end
  if K.OnSwitchedToIndividual then
    K.OnSwitchedToIndividual()
  end
end

-- zBag's "show backpack tab" / "show bank tab" ticks, plus Auto (zBag_VAR["bagauto"],
-- zBag_VAR["bankauto"]): a rented page shows while its rent hasn't run out. Pages I-II of the bag and
-- page 1 of the bank are always open; bank page 6 is the item shop bank and keeps its own tick.
function K.BagPageOpen(page)
  local okRent, _, rentTime = pcall(GetBagPageLetTime, page)
  if okRent and rentTime and rentTime < 0 then
    return false
  end
  local okInfo, index = pcall(GetBagItemInfo, (page - 1) * K.BAG_PAGE + 1)
  return not (okInfo and (index == nil or index < 0))
end

function K.BankPageOpen(page)
  local ok, rentTime = pcall(TimeLet_GetLetTime, "BankBag" .. page)
  return not (ok and rentTime and rentTime < 0)
end

function K.ShowBagTab(page)
  if page <= 2 then
    return true
  end
  local var = zBag_VAR or {}
  if var["bagauto"] == 1 then
    return K.BagPageOpen(page)
  end
  return var["bag" .. page] == 1
end

function K.ShowBankTab(page)
  if page <= 1 then
    return true
  end
  local var = zBag_VAR or {}
  if var["bankauto"] == 1 and page <= 5 then
    return K.BankPageOpen(page)
  end
  return var["bank" .. page] == 1
end

-- nil until saved settings load.
function K.IsOneBag()
  return K.onebag == true
end

function K.IsOneBank()
  return K.IsOn() and type(zBag_VAR) == "table" and zBag_VAR["bankmode"] == "onebank"
end

-- One bag: the equipment slots beside the bag ("Next to bag (zBag)", only while they are shown).
function K.EqSide()
  return type(zBag_VAR) == "table" and zBag_VAR["eqside"] == 1
end

-- One bank: the item shop bank beside the bank (only while its page is shown, bank tick 6).
function K.BankShopSide()
  return type(zBag_VAR) == "table" and zBag_VAR["bankshopside"] == 1 and zBag_VAR["bank6"] == 1
end

function K.ApplyBankLayout()
  if not K.IsOneBank() then
    if zBagB and zBagB:IsVisible() then zBagB:Hide() end
    putBack(BankFrame, "bankpos", "LEFT", "LEFT", 120, 0)
  end
  if K.PlaceSearchBoxes then K.PlaceSearchBoxes() end
end

-- One bag (cherry): the game's bank and windows stay as in individual bags; the backpack is replaced
-- by the cherry bags.
function K.IsCherry()
  return K.onebag == false and K.IsOn() and zBag_VAR and zBag_VAR["bagmode"] == "cherry"
end

-- A text in small letters, for the searches: also the ones that German, French and Spanish have besides those of
-- English, which are all that string.lower knows. A capital one is 195 and 128 to 158, the small one 32 further.
function K.Lower(text)
  text = string.gsub(text, "\195[\128-\158]", function(letter)
    return "\195" .. string.char(string.byte(letter, 2) + 32)
  end)
  return string.lower(text)
end

local function matches(name, text)
  return name and name ~= "" and string.find(K.Lower(name), text, 1, true) ~= nil
end

-- Bank slots whose item name (or a stat name, zBagKitStats.lua) contains the text; the one bank also has the item shop tab (201-300).
function K.FindBankItems(text, last)
  local list = {}
  if type(text) ~= "string" then
    return list
  end
  text = K.Lower(text)
  for i = 1, last do
    local _, name = GetBankItemInfo(i)
    if matches(name, text) or (name and name ~= "" and K.BankStatsMatch and K.BankStatsMatch(i, text)) then
      table.insert(list, i)
    end
  end
  return list
end

-- Shows a slot number on owner (a zBag item or one of the overlays in zBagKit.xml), which has the
-- children <name>KitSlot (number) and <name>KitSlotBack (see-through mark). slot nil hides it.
-- Only touches the frame when something changed, because zBag's bank updates every frame.
function K.SlotNumberFontSize()
  local size = tonumber(zBag_VAR and zBag_VAR["slotfontsize"])
  if not size or size ~= size or size < K.MIN_SLOT_FONT_SIZE or size > K.MAX_SLOT_FONT_SIZE then
    return K.DEFAULT_SLOT_FONT_SIZE
  end
  return math.floor(size)
end

-- Slot numbers only on mouseover (on unless the "slothover" setting is 0).
function K.HoverOnly()
  return not (zBag_VAR and zBag_VAR["slothover"] == 0)
end

function K.Label(owner, slot, size, showOwner)
  if not owner then
    return
  end
  size = size or K.SlotNumberFontSize()
  local shown = slot ~= nil and (owner == K.hoverOwner or not K.HoverOnly())
  if owner.kitSlot == slot and owner.kitSize == size and owner.kitShown == shown then
    return
  end
  local changed = owner.kitSlot ~= slot or owner.kitSize ~= size
  owner.kitSlot, owner.kitSize, owner.kitShown, owner.kitShowOwner = slot, size, shown, showOwner
  local name = owner:GetName()
  local text, back = _G[name .. "KitSlot"], _G[name .. "KitSlotBack"]
  if not owner.kitSlotPositioned then
    if text then
      text:ClearAllAnchors()
      text:SetAnchor("TOPLEFT", "TOPLEFT", owner, 1, 1)
    end
    if back then
      back:ClearAllAnchors()
      back:SetAnchor("TOPLEFT", "TOPLEFT", owner, 0, 0)
    end
    owner.kitSlotPositioned = true
  end
  -- The number is laid out whenever the slot or size changes, also while hidden, so a mouseover only
  -- shows it. The client goes on drawing a text in the size it was set with and passes over a text the
  -- label already has: so the label is emptied, takes the size and then the number.
  if changed then
    if text then
      text:SetText("")
      text:SetFontSize(size)
      text:SetText(slot ~= nil and tostring(slot) or "")
    end
    if back then back:SetSize(math.max(12, math.ceil(size * 2)), math.max(9, math.ceil(size + 2))) end
  end
  if shown then
    if text then text:Show() end
    if back then back:Show() end
    if showOwner then owner:Show() end
  else
    if text then text:Hide() end
    if back then back:Hide() end
    if showOwner then owner:Hide() end
  end
end

-- The label owner under the mouse shows its number; the one before hides it again.
function K.SetHoverOwner(owner)
  local old = K.hoverOwner
  if old == owner then
    return
  end
  K.hoverOwner = owner
  if old and old.kitSlot ~= nil then
    K.Label(old, old.kitSlot, old.kitSize, old.kitShowOwner)
  end
  if owner and owner.kitSlot ~= nil then
    K.Label(owner, owner.kitSlot, owner.kitSize, owner.kitShowOwner)
  end
end

-- zBag's own item buttons (zTBagItem, zTBankItem in zBagTmpl.xml) call this from OnEnter/OnLeave.
function K.HoverLabel(item, entered)
  if entered then
    K.SetHoverOwner(item)
  elseif K.hoverOwner == item then
    K.SetHoverOwner(nil)
  end
end

-- The game's own bag and bank buttons can't get scripts from an addon, so with individual bags the
-- slot under the mouse is the one GameTooltip belongs to. Checked 20 times a second from
-- zBagKit.OnUpdate, only while numbers are on and a tooltip is showing; the button lists are made once.
local hoverBag, hoverBank, overlayOf
local function hoverLists()
  hoverBag, hoverBank, overlayOf = {}, {}, {}
  for n = 1, K.BAG_SLOTS do
    local button, overlay = _G["BagItemButton" .. n], _G["zBagKitBag" .. n]
    if button and overlay then
      hoverBag[#hoverBag + 1] = button
      overlayOf[button] = overlay
    end
  end
  for n = 1, K.BANK_PAGE do
    local button, overlay = _G["BankItemButton" .. n], _G["zBagKitBank" .. n]
    if button and overlay then
      hoverBank[#hoverBank + 1] = button
      overlayOf[button] = overlay
    end
  end
end

local function ownedButton(list)
  for i = 1, #list do
    local button = list[i]
    if button:IsVisible() and GameTooltip:IsOwned(button) then
      return button
    end
  end
  return nil
end

function K.WatchHover()
  local tip = GameTooltip
  local current = K.hoverButton
  if current then
    if K.HoverOnly() and tip and tip:IsVisible() and tip:IsOwned(current) and current:IsVisible() then
      return
    end
    K.hoverButton = nil
    if overlayOf and K.hoverOwner == overlayOf[current] then
      K.SetHoverOwner(nil)
    end
  end
  if not K.HoverOnly() or not tip or not tip:IsVisible() or not (K.bagNumbers or K.bankNumbers) then
    return
  end
  if not overlayOf then
    hoverLists()
  end
  local button = (K.bagNumbers and ownedButton(hoverBag)) or (K.bankNumbers and ownedButton(hoverBank)) or nil
  if button then
    K.hoverButton = button
    K.SetHoverOwner(overlayOf[button])
  end
end

-- Which bag slot the game's bag button n shows: all 180 in the all-bags view, else the open page.
function K.GameBagSlot(n)
  if BagItemFrame3 and BagItemFrame3:IsVisible() then
    return n
  end
  if n > K.BAG_PAGE then
    return nil
  end
  local page = (PanelTemplates_GetSelectedTab and PanelTemplates_GetSelectedTab(BagFrame)) or 1
  return (page - 1) * K.BAG_PAGE + n
end

function K.GameBankSlot(n)
  local page = (BankFrame and BankFrame.PageIndex) or 1
  return (page - 1) * K.BANK_PAGE + n
end
