local Sol = LibStub("Sol")

local VERSION = "v1.05b"
local MAX_TIME = 30
local NUM_SORTS = 5
local DEFAULT_BAGREFRESH_TIPS

local locale = string.sub(GetLanguage(), 1, 2)
local func, err = loadfile(zBagKit.path.."Locales/"..locale..".lua")
if err then
	dofile(zBagKit.path.."Locales/EN.lua")
else
	func()
end

BagSort = {}

BagSort.DefaultSettings = {
    SortMode = {1}
}

BagSort.SortModeDisplayNames = zBLocale.BagSortSortModeDisplayNames;

BagSort.SortModes = {
    "Default",
    "name",
    "type",
    "totalDur",
    "level",
    "worth",
    "patk",
    "matk",
    "pdef",
    "mdef",
    "attributes",
	"runesTotal",
	"itemQuality",
}

local hookedZBag = false

-- Cherry's Kit: the lines the game can put between an item's name and its type. It takes the words from its own text
-- table and TEXT gives the same words, so these lines are known in every language of the game.
local HEAD_TEXTS = {
    "SYS_ITEM_PROTECT", "TOOLTIP_LOCKED_ITEM", "TOOLTIP_SOULBOUND_ALREADY", "TOOLTIP_SOULBOUND_EQ",
    "SYS_SUITSKILL_LOCKED", "SYS_ACCOUNT_ITEM", "SYS_PKPROTECT", "SYS_NOTDROP", "GAMETOOLTIP_DISABLEREFINE",
    "GAMETOOLTIP_DISABLEPOWERQUALITY", "GAMETOOLTIP_DISABLEMAGICBOX", "GAMETOOLTIP_DISABLEDIGHODE", "SYS_UNIQUE",
    "SYS_SPECIALSUIT",
}
-- These go on with a number or a time.
local HEAD_STARTS = { "SYS_ITEM_USE_COUNT", "SYS_STACK", "SYS_ITEM_LIVETIME" }

function BagSort.OnLoad(frame)
    frame:RegisterEvent("VARIABLES_LOADED")
end

function BagSort.OnEvent(frame, _event, _arg1)
	if ( _event == "VARIABLES_LOADED" ) then
		BagSort.RegisterWithAddonManager()
        Sol.config.CheckSettings("BagSort", BagSort.DefaultSettings)
        BagSortConfigFrameTitle:SetText(zBLocale.BagSortConfigFrame.BagSortUsageTitle);
        for i = 1, NUM_SORTS do
            Sol.config.SetupDropdown(
                _G["BagSortConfigFrameSortType" .. i], 
                BagSort.SortModeDisplayNames, 
                BagSort_Settings.SortMode[i], 
                100, BagSort.DropdownSelected
            )
        end
        
        BagSort.Enable()
    end
end

function BagSort.RegisterWithAddonManager()
    if AddonManager then
        local addon = {
            name = "BagSort", 
            description = "Adds sort options to bag", 
            category = "Inventory",
            version = VERSION,
            author = "Alleris",
            enableScript = BagSort.Enable,
            disableScript = BagSort.Disable,
            icon = "Interface/BagFrame/BagRefresh-Normal",
            onClickScript = function() 
                if not BagFrame:IsVisible() then
                    BagFrame:Show()
                    BagSortConfigFrame:Show()
                else
                    ToggleUIFrame(BagSortConfigFrame)
                end
            end,
        }
        
        if AddonManager.RegisterAddonTable then
            AddonManager.RegisterAddonTable(addon)
        else
            AddonManager.RegisterAddon(addon.name, addon.description, addon.icon, addon.category, 
                addon.configFrame, addon.slashCommands, addon.miniButton, addon.onClickScript)
        end
    else
        Sol.io.Print("BagSort loaded")
    end
end

function BagSort.Enable()
    -- Cherry's Kit: Reload UI keeps the old text, so only add the line once
    local extra = "\n\nHold shift and click to show sort options"
    if string.find(BAGREFRESH_TIPS or "", extra, 1, true) then
        BAGREFRESH_TIPS = string.gsub(BAGREFRESH_TIPS, "\n\nHold shift and click to show sort options", "")
    end
    DEFAULT_BAGREFRESH_TIPS = BAGREFRESH_TIPS
    if zBag_SortFull and type(zBag_SortFull) == "function" then
        Sol.hooks.Hook("BagSort", "zBag_SortFull", BagSort.RefreshBag)
        BagSortConfigFrame:ClearAllAnchors()
        BagSortConfigFrame:SetAnchor("TOPRIGHT", "TOPLEFT", zBagBackground, 0, 0)
        hookedZBag = true
    else
        -- Cherry's Kit: only here does the game's own refresh button open the options
        BAGREFRESH_TIPS = (BAGREFRESH_TIPS or "") .. extra
        Sol.hooks.Hook("BagSort", "RefreshBag", BagSort.RefreshBag)
        hookedZBag = false
    end
end

function BagSort.Disable()
    BAGREFRESH_TIPS = DEFAULT_BAGREFRESH_TIPS
    Sol.hooks.UnHook("BagSort", "zBag_SortFull")
    Sol.hooks.UnHook("BagSort", "RefreshBag")
end

function BagSort.OnShow(frame)
    local foundDefault = false
    for i = 1, NUM_SORTS do
        if BagSort_Settings.SortMode[i] then
            local dd = _G["BagSortConfigFrameSortType" .. i]
            UIDropDownMenu_SetSelectedID(dd, BagSort_Settings.SortMode[i])
            
            local value = BagSort.SortModeDisplayNames[BagSort_Settings.SortMode[i]]
            if not foundDefault then
                BagSort.DropdownSelected(dd, BagSort_Settings.SortMode[i], value)
            end
            if value == BagSort.SortModeDisplayNames[1] then
                foundDefault = true
            end
        end
    end
end

-- Workaround to keep the game from setting incorrect text for a dropdown: its text is set on the next frame.
function BagSort.SetTextLater(dropdown)
    BagSort.Schedule(0.01, function()
        local label = _G[dropdown:GetName() .. "Text"]
        local text = BagSort.SortModeDisplayNames[UIDropDownMenu_GetSelectedID(dropdown) or 0]
        if label and text then label:SetText(text) end
    end)
end

function BagSort.DropdownSelected(dropdown, id, value)
    if value == BagSort.SortModeDisplayNames[1] then
        for i = dropdown:GetID() + 1, NUM_SORTS do 
            _G["BagSortConfigFrameSortType" .. i]:Hide()
        end
    elseif dropdown:GetID() < NUM_SORTS then
        _G["BagSortConfigFrameSortType" .. dropdown:GetID() + 1]:Show()
    end
end

-- Save config settings
function BagSort.Save()
    BagSort_Settings.SortMode = {}
    local defaultFound = false
    for i = 1, NUM_SORTS do
        local dd = _G["BagSortConfigFrameSortType" .. i]
        if not defaultFound then
            BagSort_Settings.SortMode[i] = UIDropDownMenu_GetSelectedID(dd)
            if BagSort_Settings.SortMode[i] == 1 then
                defaultFound = true
            end
        else
            UIDropDownMenu_SetSelectedID(dd, 1)
            BagSort_Settings.SortMode[i] = 1
        end
    end
    BagSort.RefreshBag(PanelTemplates_GetSelectedTab(BagFrame))
    BagSortConfigFrame:Hide()
end

function BagSort.RefreshBag()
	--yecho("RefreshBag called");
	if IsShiftKeyDown() then
        --yecho("RefreshBag shift called");
		ToggleUIFrame(BagSortConfigFrame);
        
    elseif BagSort_Settings.SortMode[1] == 1 then
        --yecho("RefreshBag default called");
		-- Default only
        if hookedZBag then
            Sol.hooks.GetOriginalFn("BagSort", "zBag_SortFull")()
        else
            Sol.hooks.GetOriginalFn("BagSort", "RefreshBag")()
        end
        
    else
        --yecho("RefreshBag else called");
		if (not zBag_VAR["displayDebugMessages"]) then 
			zBag_VAR["displayDebugMessages"]=0;
		end
		debugEcho("Debug on, hold down alt+ctrl+shift and click on the zB config icon to enter the debug interface");
		local sortedData = BagSort.GetAllBagData()
        BagSort.RearrangeItems(sortedData)
    end
end

function BagSort.GetAllBagData()
    --yecho("GetAllBagData called");
	-- if no tab specified, must be a zbag sort
    --yecho("BAG_MAX_ITEMS:" .. BAG_MAX_ITEMS);
	local maxItems = Sol.util.TernaryOp(hookedZBag, ZBAG_MAXBAG, BAG_MAX_ITEMS)
    --yecho("maxItems:" .. maxItems);
	local offset = (hookedZBag and 0)
	--yecho("offset:" .. offset);
    -- Gather data from tooltips
    local bagData = {}
    for i = 1, maxItems do
        local index = offset + i;
         --yecho("past offset index:" .. index);
		 --Sol.io.Print("RightBefore bagData[i] = Sol.data.items.GetBagItemData(1)");
		 --here is what I need to fix
		bagData[i] = BagSort.GetBagItemData(index)
		
		--yecho("past sol:" .. index);
        --bagData[i].currentLoc = i;
		if bagData[i] then bagData[i].currentLoc = i end
		
		if bagData[i] and ( not bagData[i].name or bagData[i].name == "" ) then
			bagData[i] = nil;
		else
			--yecho("Next line prints out the data for each bag item");
			--Sol.io.PrintTable(bagData[i]);
       end
   end
	--yecho("postBagData");
	Sol.table.Compact(bagData)
    
    -- Sort the data
    table.sort(bagData, BagSort.CompareFn)
    
    -- Determine where to move based on the sorted data indeces
	local buttontable = {}
	for i=1,6 do
		local a,b = GetBagPageLetTime(i)
		if not (a and b == -1) then
			for j=1,30 do
				table.insert(buttontable,(i-1)*30+j)
			end
		end
	end

    for i = 1, maxItems do
        local item = bagData[i] 
		if item and buttontable[offset + i] then
			item.moveToIndex = GetBagItemInfo(buttontable[offset + i])
        end
    end
    
    return bagData
end


function BagSort.GetBagItemData(index, tooltip)
    --yecho("BagSort.GetBagItemData");
	local bagIndex, icon, name, itemCount, locked, itemQuality = GetBagItemInfo(index);
    if not icon or not zBag_CheckBagButtonLet(index) then 
        return nil;
    end
	--yecho("BagSort.GetBagItemData2");
    if not tooltip then
        tooltip = GameTooltip;
    end
    Sol.tooltip.ClearAllText(tooltip)
    tooltip:SetBagItem(bagIndex)
    tooltip:Hide()
    --yecho("BagSort.GetBagItemData3");
    local lines = Sol.tooltip.ReadTooltip(tooltip);
	--yecho("BagSort.GetBagItemData3a");
    local data = BagSort.ParseItemDataFromLines(lines);
    --yecho("BagSort.GetBagItemData4");
	data.icon = icon
    data.name = name
    data.itemCount = itemCount
    data.locked = locked
    data.invalid = invalid
    data.link = GetBagItemLink(bagIndex)
    data.bagIndex = bagIndex
	data.itemQuality = itemQuality
	if (zBag_VAR["displayDebugMessages"] == 1) then
		if (data.name ~= "") then
			Sol.io.PrintTable(data);
		end
	end			
    --yecho("Returning from BagSort.GetBagItemData");
    return data
end

-- Cherry's Kit: one of the game's own texts, nil when this client has none by that name.
local function GameText(key)
    local text = type(TEXT) == "function" and TEXT(key)
    if type(text) == "string" and text ~= key and string.find(text, "%S") then
        return text
    end
end

local function Plain(text)
    text = string.gsub(text, "|c%x%x%x%x%x%x%x%x", "")
    return (string.gsub(text, "|r", ""))
end

local function Trim(text)
    return string.match(text, "^%s*(.-)%s*$")
end

local function Escape(text)
    return (string.gsub(text, "%W", "%%%0"))
end

local function StartsWith(text, start)
    return start ~= nil and string.find(text, start, 1, true) == 1
end

-- A pattern for one of the game's words and the number that follows it: "Level 62", "Durability 96/110".
local function WordAnd(key, number)
    local text = GameText(key)
    return text and Escape(Trim(text)) .. "%s*" .. number
end

-- The game's words for the lines that matter here, looked up once.
local words
local function Words()
    if words then
        return words
    end
    words = { head = {}, starts = {} }
    for _, key in ipairs(HEAD_TEXTS) do
        local text = GameText(key)
        if text then words.head[Trim(text)] = true end
    end
    for _, key in ipairs(HEAD_STARTS) do
        local text = GameText(key)
        if text then table.insert(words.starts, Trim(text)) end
    end
    words.limit = GameText("TOOLTIP_LIMIT_TEXT")   -- "Requires", before the level and the classes
    local tier = GameText("SYS_TOOLTIP_RUNE_LEVEL")
    words.tier = tier and "^" .. string.gsub(Escape(tier), "%%%%d", "(%%d+)")
    words.level = WordAnd("SYS_LEVEL", "(%d+)")
    words.durability = WordAnd("SYS_ITEM_DURABLE", "(%d+)/(%d+)")
    words.pdef, words.mdef = WordAnd("SYS_ARMOR_DEF", "(%d+)"), WordAnd("SYS_ARMOR_MDEF", "(%d+)")
    words.patk, words.speed = WordAnd("SYS_WEAPON_DMG", "(%d+)"), WordAnd("SYS_WEAPON_ATKSPEED", "(%d+)")
    words.matk = WordAnd("SYS_WEAPON_MDMG", "(%d+)")
    words.runes = WordAnd("SYS_ITEM_RUNE", "%((%d+)/(%d+)%)")
    local worth, cantSell = GameText("SYS_ITEM_COST"), GameText("SYS_CANT_SELL")
    words.worth = worth and Trim(worth)
    words.cantSell = cantSell and Trim(cantSell)
    return words
end

-- The numbers of a line, by the game's words or, when it has none, by the pattern in the language file.
local function Numbers(text, own, pattern)
    if own and string.find(text, own) then
        return string.match(text, own)
    end
    return string.match(text, pattern)
end

-- The number of a line such as "Physical Damage 812".
local function Value(line, own, pattern)
    if line then
        return tonumber((Numbers((string.gsub(Plain(line.text), ",", "")), own, pattern)))
    end
end

-- The price of one piece and the number of its line. An item that can't be sold gives nil and that line.
local function ReadWorth(lines, numLines)
    local own, pattern = Words(), zBLocale.BagSortMatchStrings.Worth
    for i = 2, numLines do
        local text = Trim(Plain(lines.left[i].text))
        local worth
        if StartsWith(text, own.worth) then
            -- only the price and the word for gold follow: "3,655 Gold"
            worth = tonumber((string.gsub(string.sub(text, string.len(own.worth) + 1), "%D", "")))
        end
        worth = worth or tonumber((string.match((string.gsub(text, "[" .. (COMMA or ",") .. "]", "")), pattern)))
        if worth then
            return worth, i
        elseif text == own.cantSell then
            return nil, i
        end
    end
end

-- One of the lines that only say something about the item (Protected, Bound, uses left ...).
local function IsNote(text, data)
    local own, strings = Words(), zBLocale.BagSortMatchStrings
    if string.match(text, strings.BindsWhenEquipped) then
        data.isBindable = true
    elseif string.match(text, strings.Bound) then
        data.isBound = true
    elseif string.match(text, strings.ItemShopItem) then
        data.isItemShopItem = true
    elseif string.match(text, strings.NotDroppedOnPKDeath) then
        data.isNotDropOnPKDeath = true
    elseif string.match(text, strings.StackedNumber) then
        data.stackCount = string.match(text, strings.StackedNumber)
    elseif string.match(text, strings.TimeTillExpiration) then
        data.liveTime = string.match(text, strings.TimeTillExpiration)
    elseif not own.head[Trim(text)] then
        for _, start in ipairs(own.starts) do
            if StartsWith(text, start) and string.find(text, "%d", string.len(start) + 1) then
                return true
            end
        end
        return false
    end
    return true
end

-- Cherry's Kit: reads the lines between the name and the type and returns the number of the type line. The game puts up
-- to a dozen lines there, each only when it applies. A line that wasn't expected at its place used to end the reading:
-- durability, level and type stayed unknown, and quick sell's "Don't sell" options didn't hold for the item.
local function ReadHead(lines, index, numLines, data)
    local own, strings = Words(), zBLocale.BagSortMatchStrings
    -- gear has its durability beside the tier: whatever stands above that line belongs to the head
    local tierLine
    for i = index, numLines do
        local current, total
        if lines.right[i] then
            current, total = Numbers(Plain(lines.right[i].text), own.durability, strings.Durability)
        end
        if total then
            tierLine, data.currentDur, data.totalDur = i, tonumber(current), tonumber(total)
            break
        end
    end
    while index <= numLines do
        local line = lines.left[index]
        local text = Plain(line.text)
        local ownTier = own.tier and string.match(text, own.tier)
        if index == tierLine or ownTier then
            data.tier = tonumber(ownTier or string.match(text, strings.Tier))
        elseif tierLine and index < tierLine then
            IsNote(text, data)
        elseif string.len(text) < 2 and (not lines.right[index] or string.find(lines.right[index].text, "%", 1, true)) then
            -- an empty line, or the one with the power modifier ("+20%") on its right
        elseif Sol.color.GetTextColor(line.text, line.color) == Sol.constants.FLAVOR_TEXT_COLOR then
            data.flavorText = line.text
            if string.match(text, strings.DailyQuest) then
                data.type = "Quest Item"
                data.isDaily = true
            end
        elseif StartsWith(text, own.limit) or string.match(text, strings.Level) then
            data.level = tonumber((Numbers(text, own.level, strings.Level)))
        elseif string.match(text, strings.Tier) then
            data.tier = tonumber((string.match(text, strings.Tier))) -- ammunition has no durability
        elseif not IsNote(text, data) then
            break
        end
        data.marks[line.text] = true
        index = index + 1
    end
    return index
end

function BagSort.ParseItemDataFromLines(lines)
    --yecho("BS.PIDFromLines1");
	local data = {}
    local index = 1
    data.attributes = {}
    -- Cherry's Kit: every line above the type, for Never Sell entries of the kind "Item Type"
    data.marks = {}

    if not lines.left[index] then
        return data
    end
    -- a line can have text on its right side only
    local numLines = 1
    while lines.left[numLines + 1] or lines.right[numLines + 1] do
        numLines = numLines + 1
        lines.left[numLines] = lines.left[numLines] or { text = "" }
    end
    --yecho(lines.left[index].text);
    if lines.left[index].text == zBLocale.BagSortMatchStrings.CurrentEquipment and numLines > 1 then
        index = index + 1
    end
    --yecho("BS.PIDFromLines2 ItemQual");
    if not Sol._help.qualityColors then
        Sol._help.qualityColors = {}
        for i = 1, 5 do
            local hexColor = Sol.color.ColorValuesToHexColor(GetItemQualityColor(i))
            Sol._help.qualityColors[hexColor] = _G["ITEM_QUALITY" .. i .. "_DESC"]
        end
    end

    -- Item Name is the first thing in the tooltip
    data.name = lines.left[index].text
	if (zBag_VAR["displayDebugMessages"] == 1) then
		debugEcho("1:ItemName:" .. data.name);
		for i = 1, numLines  do
			debugEcho(" L" .. i .. ":" .. lines.left[i].text);
			if lines.right[i] then
				debugEcho(" R" .. i .. ":" .. lines.right[i].text);
			end
		end
	end
    local color = (data.name:sub(1,2) == "|c") and data.name:sub(5, 10)
    if color then
        --yecho(data.name .. " color:" .. color);
		data.quality = Sol._help.qualityColors[color:upper()]
	else
		--yecho(data.name .. " no color defined");
    end

    local worthLine
    data.worth, worthLine = ReadWorth(lines, numLines)
    data.cantSell = worthLine ~= nil and data.worth == nil
    index = ReadHead(lines, index + 1, numLines, data)
    if index > numLines then
        return data
    end

    --yecho("BS.PIDFromLines14");
    -- For most things, the type is next
    color = Sol.color.GetTextColor(lines.left[index].text, lines.left[index].color)
    if index == worthLine then
        data.marks[lines.left[index].text] = true
    elseif not data.type and 
        (not color or 
            color == Sol.constants.NORMAL_TEXT_COLOR or 
            color == Sol.constants.ERROR_TEXT_COLOR) then
        
        data.type = lines.left[index].text
        if color == Sol.constants.ERROR_TEXT_COLOR then
            data.unequipable = true
        end
        if lines.right[index] then
            data.position = lines.right[index].text
            if data.type == "" then data.type = data.position end
        end
        index = index + 1
        if index > numLines then
            return data
        end
    end
    local own, strings = Words(), zBLocale.BagSortMatchStrings
    -- armor has its defenses here
    data.pdef = Value(lines.left[index], own.pdef, strings.PhysicalDefense)
    if data.pdef then
        data.mdef = Value(lines.right[index], own.mdef, strings.MagicalDefense)
        index = index + 1
        if index > numLines then
            return data
        end
    end
    -- a weapon has its damage and speed, then its magical damage
    data.patk = Value(lines.left[index], own.patk, strings.PhysicalDamage)
    if data.patk then
        data.speed = Value(lines.right[index], own.speed, strings.AttackSpeed)
        index = index + 1
        if index > numLines then
            return data
        end
    end
    data.matk = Value(lines.left[index], own.matk, strings.MagicalDamage)
    if data.matk then
        index = index + 1
        if index > numLines then
            return data
        end
    end
    -- Cherry's Kit: the price was read above; what comes after it is the item's description and stats
    if worthLine and worthLine >= index then
        index = worthLine + 1
        if index > numLines then
            return data
        end
    end
    --yecho("BS.PIDFromLines19");
	debugEcho(" 19 blue text");	
    -- Blue text is 'flavor' text; sometimes it appears on equipment, after the worth
    -- note that there's another part that checks for flavor text above
    color = Sol.color.GetTextColor(lines.left[index].text, lines.left[index].color)
    if not data.flavorText and color == Sol.constants.FLAVOR_TEXT_COLOR then
        data.flavorText = lines.left[index].text
        if data.flavorText:match(zBLocale.BagSortMatchStrings.DailyQuest) then
            data.type = "Quest Item"
            data.isDaily = true
        end
        index = index + 1
        if index > numLines then
            return data
        end
    end
    --yecho("BS.PIDFromLines20");
	debugEcho(" 20 attributes & runes");	
    for i = index, #lines.left do
        local line = lines.left[i]
        local color = Sol.color.GetTextColor(line.text, line.color)
        if color == Sol.constants.GREEN_STAT_TEXT_COLOR or color == Sol.constants.YELLOW_STAT_TEXT_COLOR then
            table.insert(data.attributes, line.text)
            
        elseif color == Sol.constants.RUNE_TEXT_COLOR then
            local runesUsed, runesTotal = Numbers(Plain(line.text), own.runes, strings.Rune)
            if runesUsed then
                data.runesUsed = tonumber(runesUsed)
                data.runesTotal = tonumber(runesTotal)
            end
        end
    end
    table.sort(data.attributes)
    return data
end

-- If a should come before b in the list, returns true; else false
function BagSort.CompareFn(a, b)
    --yecho("CompareFn called");
	-- For each sort mode selected, in order, try one, then the next, ...
    for i = 1, #BagSort_Settings.SortMode do
        local sortType = BagSort.SortModes[BagSort_Settings.SortMode[i]]
        if sortType == "Default" then
            -- Default's always last
            return a.currentLoc < b.currentLoc
        elseif sortType == "attributes" then
            -- Attribs are a bit special because it's a table.
            -- The list is sorted once where the item data is built.
            for attrIndex = 1, #a.attributes do
                if not b.attributes[attrIndex] then
                    return false
                elseif a.attributes[attrIndex] < b.attributes[attrIndex] 
                    or a.attributes[attrIndex] > b.attributes[attrIndex] then
                    
                    return a.attributes[attrIndex] < b.attributes[attrIndex]
                end
            end
            if #b.attributes > #a.attributes then
                return true
            end
        else
            -- Everything else is just simple values
            if not a[sortType] and b[sortType] then
                return true
            elseif not b[sortType] and a[sortType] then
                return false
            elseif not a[sortType] and not b[sortType] then
                -- go to the next sort type
            elseif a[sortType] < b[sortType] or a[sortType] > b[sortType] then
                return a[sortType] < b[sortType]
            end
        end
    end
    
    -- If all sort orders are used, this acts like a Default
    return a.currentLoc < b.currentLoc
end


function BagSort.FindItemBzBagIndex(data, bagIndex)
    for i = 1, #data do
        if data[i].bagIndex == bagIndex then
            return data[i]
        end
    end
end

-- Check if the bag looks like BagSort.SortedData
function BagSort.AreAllItemsInPlace() 
    return #BagSort.SortedData == 0
end

function BagSort.DebugSortedData()    
    local indeces = {}
    for i = 1, 30 do 
        indeces[i] = GetBagItemInfo(i)
    end
    
    local moveFromSlot, moveToSlot
    for k,v in pairs(BagSort.SortedData) do 
        for i, index in ipairs(indeces) do 
            if index == v.bagIndex then 
                moveFromSlot = i
            elseif index == v.moveToIndex then
                moveToSlot = i
            end
        end
        Sol.io.Printf("%s [%2s] to %s [%2s] - %s (%s)", nil, 
            tostring(v.bagIndex), 
            tostring(moveFromSlot), 
            tostring(v.moveToIndex), 
            tostring(moveToSlot), 
            tostring(v.name), 
            tostring(v.worth)
        )
    end
end

-- Cherry's Kit: the update frame is shown only while a timer waits (a sort, a dropdown's text), so it costs nothing per
-- frame otherwise. BagSort.AfterUpdate puts it away again.
function BagSort.Schedule(delay, fn, repeatDelay)
    local id = Sol.timers.ScheduleTimer("BagSort", delay, fn, repeatDelay)
    if BagSortUpdateFrame then BagSortUpdateFrame:Show() end
    return id
end

function BagSort.AfterUpdate(frame)
    local waiting = SolTimers and SolTimers["BagSort"]
    if not waiting or #waiting.timers == 0 then
        frame:Hide()
    end
end

-- Cherry's Kit: true while items are still being moved.
function BagSort.IsRunning()
    return BagSort.timer ~= nil and GetTime() - (BagSort.SortStartTime or 0) <= MAX_TIME
end

function BagSort.RearrangeItems(sortedData)
    if BagSort.timer then
        -- Cherry's Kit: Save in the options starts a sort while one runs; the old one's timer would go on for ever
        Sol.timers.RemoveTimer("BagSort", BagSort.timer)
        BagSort.timer = nil
    end
    BagSort.SortedData = sortedData
    BagSort.SortStartTime = GetTime()
    
    --BagSort.DebugSortedData()
    BagSort.timer = BagSort.Schedule(0, BagSort.DoMove, 1)
    
    if hookedZBag then
        zBagSortFull:Disable()
    else
        BagRefreshButton:Disable()
    end
end

-- finds a bag slot (e.g., 1-30 for bag i) from a bag index (e.g., 60-90 for bag i)
function BagSort.GetBagItemSlot(index)
    for i = 1, 6 * BAG_MAX_ITEMS do
        if GetBagItemInfo(i) == index then
            return i
        end
    end
end

function BagSort.DoMove()
	-- zBgab_TestSortmsg : set true if want to spam sort msg
	-- zBgab_TestInnerSortmsg : set true if want ot spam presort msg
	-- zBgab_TestInnerSortloop : max time to presort for each DoMove
	-- zBgab_TestInnerSortLayer : 0~100, max Layer to presort
    if not BagSort.timer then return end
    
    local visited = {}
    
	-- Try to place cursor item back
	local function ClearCursor()
		if CursorHasItem() then
			if CursorItemType() == "bag" then
				PickupBagItem(GetCursorItemInfo())
			elseif CursorItemType() == "bank" then
				PickupBankItem(GetCursorItemInfo())
			elseif CursorItemType() == "action" then
				DeleteCursorItem()
			elseif CursorItemType() == "macro" then
				DeleteCursorItem()
			elseif CursorItemType() == "skill" then
				DeleteCursorItem()
			elseif CursorItemType() == "house" then --don't checke how to do yet.
			end
		end
	end
	ClearCursor()
	
	local movetable ={}
	local movetotable = {}
	local indextable = {}
	local toindextable = {}
	local emptytable = {}
	local function RebuildTable()
		for i = #BagSort.SortedData, 1, -1 do
			local item = BagSort.SortedData[i]
			if item.bagIndex == item.moveToIndex then
				table.remove(BagSort.SortedData, i)
			end
		end
		movetable ={}
		movetotable = {}
		indextable = {}
		toindextable = {}
		emptytable = {}
		for index, item in pairs(BagSort.SortedData) do
			movetable[item.bagIndex] = item.moveToIndex
			movetotable[item.moveToIndex] = item.bagIndex
			indextable[item.bagIndex] = index
			toindextable[item.moveToIndex] = index
		end
	end
	
	--inner move (just drop those same item's switch)
	zBgab_TestInnerSortloop = zBgab_TestInnerSortloop or 10
	if not zBgab_TestInnerSortLayer or type(zBgab_TestInnerSortLayer)~="number" then
		zBgab_TestInnerSortLayer = 2
	else
		zBgab_TestInnerSortLayer = math.floor(math.min(math.max(zBgab_TestInnerSortLayer,0),100)) -- mostly call 1-3 times. 
	end
	
	-- return true if they are the same thing (don't need real move)
	local function CheckSameItems(item1,item2)
		if item1.name == item2.name then
			if ( item1.itemCount > 1 or item2.itemCount > 1 ) then
				return true
			end
			if item1.link and item2.link then
				local _type1, _data1, _name1 = ParseHyperlink(item1.link)
				local _,_,nonehash1 =string.find(_data1, "(%x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+)")
				local _type2, _data2, _name2 = ParseHyperlink(item2.link)
				local _,_,nonehash2 =string.find(_data2, "(%x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+ %x+)")
				if nonehash1 == nonehash2 then
					return true
				end
				-- Cherry's Kit: things that are no gear can differ in the time they were made (3rd number) or in being
				-- bound (2nd). The server puts two single ones together, which would leave a gap in the sorted bags.
				if not item1.totalDur and not item2.totalDur then
					local id1, rest1 = string.match(_data1, "^(%x+) %x+ %x+ (.+) %x+$")
					local id2, rest2 = string.match(_data2, "^(%x+) %x+ %x+ (.+) %x+$")
					return id1 ~= nil and id1 == id2 and rest1 == rest2
				end
			end
		end
	end
	
	--recursive
	local function CheckNextLayer(item,toitem,lvl)
		if indextable[toitem.moveToIndex] and BagSort.SortedData[indextable[toitem.moveToIndex]] and zBgab_TestInnerSortLayer >=lvl then
			local tonextitem = BagSort.SortedData[indextable[toitem.moveToIndex]]
			if CheckSameItems( item,tonextitem ) then
				if zBgab_TestInnerSortmsg and item.bagIndex ~= tonextitem.bagIndex then ChatFrame1:AddMessage("inner"..(lvl).." :"..item.bagIndex.."->"..tonextitem.bagIndex..item.name) end
				local bag = tonextitem.bagIndex
				tonextitem.bagIndex = item.bagIndex
				item.bagIndex = bag
				return 1
			else
				return CheckNextLayer(item,tonextitem,lvl+1)
			end
		end
	end
	
	--InnerSort
	if zBgab_TestInnerSortLayer >=1 then
		for i=1,zBgab_TestInnerSortloop do
			local z=nil
			RebuildTable()
			for index, item in pairs(BagSort.SortedData) do
				if  item.bagIndex ~= item.moveToIndex  then
					if CheckNextLayer(item,item,1) then	--recursive
						z = 1
						RebuildTable()
					end
				end
			end
			if not z then break end
		end
	end
	
	-- basic loop
	-- if zBgab_TestInnerSortLayer >=1 then
		-- for i=1,zBgab_TestInnerSortloop do
			-- local z=nil
			-- for index, item in pairs(BagSort.SortedData) do
				-- for i = #BagSort.SortedData, 1, -1 do
					-- local item = BagSort.SortedData[i]
					-- if item.bagIndex == item.moveToIndex then
						-- table.remove(BagSort.SortedData, i)
					-- end
				-- end
				-- movetable ={}
				-- movetotable = {}
				-- indextable = {}
				-- toindextable = {}
				-- emptytable = {}
				-- for index, item in pairs(BagSort.SortedData) do
					-- movetable[item.bagIndex] = item.moveToIndex
					-- movetotable[item.moveToIndex] = item.bagIndex
					-- indextable[item.bagIndex] = index
					-- toindextable[item.moveToIndex] = index
				-- end
				-- if  item.bagIndex ~= item.moveToIndex  then
					-- if indextable[item.moveToIndex] and BagSort.SortedData[indextable[item.moveToIndex]] then
						-- local toL1item = BagSort.SortedData[indextable[item.moveToIndex]]
						-- if item.name == toL1item.name and ( item.itemCount > 1 or toL1item.itemCount > 1 ) then
							-- if zBgab_TestInnerSortmsg and item.bagIndex ~= toL1item.bagIndex then ChatFrame1:AddMessage("inner1 :"..item.bagIndex.."->"..toL1item.bagIndex..item.name) end
							-- local bag = toL1item.bagIndex
							-- toL1item.bagIndex = item.bagIndex
							-- item.bagIndex = bag
							-- z=1
						-- else
							-- if indextable[toL1item.moveToIndex] and BagSort.SortedData[indextable[toL1item.moveToIndex]] and zBgab_TestInnerSortLayer >=2 then
								-- local toL2item = BagSort.SortedData[indextable[toL1item.moveToIndex]]
								-- if item.name == toL2item.name and ( item.itemCount > 1 or toL2item.itemCount > 1 ) then
									-- if zBgab_TestInnerSortmsg and item.bagIndex ~= toL2item.bagIndex then ChatFrame1:AddMessage("inner2 :"..item.bagIndex.."->"..toL2item.bagIndex..item.name) end
									-- local bag = toL2item.bagIndex
									-- toL2item.bagIndex = item.bagIndex
									-- item.bagIndex = bag
									-- z=1
								-- else
									-- if indextable[toL2item.moveToIndex] and BagSort.SortedData[indextable[toL2item.moveToIndex]] and zBgab_TestInnerSortLayer >=3 then
										-- local toL3item = BagSort.SortedData[indextable[toL2item.moveToIndex]]
										-- if item.name == toL3item.name and ( item.itemCount > 1 or toL3item.itemCount > 1 ) then
											-- if zBgab_TestInnerSortmsg and item.bagIndex ~= toL3item.bagIndex then ChatFrame1:AddMessage("inner3 :"..item.bagIndex.."->"..toL3item.bagIndex..item.name) end
											-- local bag = toL3item.bagIndex
											-- toL3item.bagIndex = item.bagIndex
											-- item.bagIndex = bag
											-- z=1
										-- else
											-- if indextable[toL3item.moveToIndex] and BagSort.SortedData[indextable[toL3item.moveToIndex]] and zBgab_TestInnerSortLayer >=4 then
												-- local toL4item = BagSort.SortedData[indextable[toL3item.moveToIndex]]
												-- if item.name == toL4item.name and ( item.itemCount > 1 or toL4item.itemCount > 1 ) then
													-- if zBgab_TestInnerSortmsg and item.bagIndex ~= toL4item.bagIndex then ChatFrame1:AddMessage("inner4 :"..item.bagIndex.."->"..toL4item.bagIndex..item.name) end
													-- local bag = toL4item.bagIndex
													-- toL4item.bagIndex = item.bagIndex
													-- item.bagIndex = bag
													-- z=1
												-- else
													-- if indextable[toL4item.moveToIndex] and BagSort.SortedData[indextable[toL4item.moveToIndex]] and zBgab_TestInnerSortLayer >=5 then
														-- local toL5item = BagSort.SortedData[indextable[toL4item.moveToIndex]]
														-- if item.name == toL5item.name and ( item.itemCount > 1 or toL5item.itemCount > 1 ) then
															-- if zBgab_TestInnerSortmsg and item.bagIndex ~= toL5item.bagIndex then ChatFrame1:AddMessage("inner5 :"..item.bagIndex.."->"..toL5item.bagIndex..item.name) end
															-- local bag = toL5item.bagIndex
															-- toL5item.bagIndex = item.bagIndex
															-- item.bagIndex = bag
															-- z=1
														-- else
														-- --next layer if needed
														-- end
													-- end
												-- end
											-- end
										-- end
									-- end
								-- end
							-- end
						-- end
					-- end
				-- end
			-- end
			-- if not z then i=zBgab_TestInnerSortloop+1 end
		-- end
	-- end

	RebuildTable()
	
	-- spam new table (after presort)
	if zBgab_TestSortmsg then
		for i = #BagSort.SortedData, 1, -1 do
			local item = BagSort.SortedData[i]
			if item and item.bagInex then
				local msg = ""
				if indextable[item.moveToIndex] and BagSort.SortedData[indextable[item.moveToIndex]] then
					local toitem = BagSort.SortedData[indextable[item.moveToIndex]]
					msg = "->"..toitem.name .. "x" .. toitem.itemCount
				else
					msg = "->empty"
				end
				ChatFrame1:AddMessage("0:"..item.bagInex.."->"..item.moveToIndex.."("..item.name.."x"..item.itemCount..msg..")")
			end
		end
	end

	--items that only need move once
	for i,v in pairs(movetable) do
		if v and not Sol.table.Contains(visited, i) and 
			not Sol.table.Contains(visited, v) then
			if not movetable[v] or movetable[v] == i then
				if not CursorHasItem() then
					PickupBagItem(i)
					if CursorHasItem() then
						PickupBagItem(v)
						if not CursorHasItem() then
							table.insert(visited, v)
							table.insert(visited, i)
							if zBgab_TestSortmsg then
								ChatFrame1:AddMessage("1:"..i .."->".. v .."("..BagSort.SortedData[indextable[i]].name.."x"..BagSort.SortedData[indextable[i]].itemCount..")")
							end
							BagSort.SortedData[indextable[i]].bagIndex = v
							if movetable[v] then BagSort.SortedData[indextable[v]].bagIndex = i end
						else
							ClearCursor()
						end
					end
				else
					ClearCursor()
				end
			end
		end
	end

	--move to empty
	local letstat = {1,1}
	for i=1,6 do
		local a,b = GetBagPageLetTime(i)
		if not (a and b == -1) then
			letstat[i] = 1
		end
	end
	for i=1,6 do --findempty
		if letstat[i] then
			for j=1,30 do
				local idx,icon = GetBagItemInfo((i-1)*30+j)
				if idx and not movetable[idx] and not movetotable[idx] and icon == "" then
					table.insert(emptytable,idx)
				end
			end
		end
	end
	for index, item in pairs(BagSort.SortedData) do --move
		if  not Sol.table.Contains(visited, item.bagIndex) and #emptytable > 0 then
			if not CursorHasItem() then
				PickupBagItem(item.bagIndex)
				if CursorHasItem() then
					PickupBagItem(emptytable[1])
					if not CursorHasItem() then
						table.insert(visited, item.bagIndex)
						if zBgab_TestSortmsg then
							ChatFrame1:AddMessage("2:"..item.bagIndex.."->"..emptytable[1].."("..item.name.."x"..item.itemCount..")")
						end
						item.bagIndex = emptytable[1]
						table.remove(emptytable, 1)
					else
						ClearCursor()
					end
				end
			else
				ClearCursor()
			end
		end
	end
	
	-- then origin sort, plus cursor check
	for index, item in pairs(BagSort.SortedData) do
		if  not Sol.table.Contains(visited, item.moveToIndex) and 
			not Sol.table.Contains(visited, item.bagIndex) then
			if not CursorHasItem() then            
				PickupBagItem(item.bagIndex)
				if CursorHasItem() then   
					PickupBagItem(item.moveToIndex)
					if not CursorHasItem() then
						local displacedItem = BagSort.FindItemBzBagIndex(BagSort.SortedData, item.moveToIndex)
						
						table.insert(visited, item.moveToIndex)
						table.insert(visited, item.bagIndex)
						
						if zBgab_TestSortmsg then
							ChatFrame1:AddMessage("3:"..item.bagIndex.."->"..item.moveToIndex.."("..item.name.."x"..item.itemCount..")")
						end
					  
						if displacedItem then
							displacedItem.bagIndex = item.bagIndex
						end
						item.bagIndex = item.moveToIndex
					else
						ClearCursor()
					end
				end
			else
				ClearCursor()
			end
		end
	end

	
    if BagSort.AreAllItemsInPlace() then
        Sol.io.Print("Sorting finished")
        Sol.timers.RemoveTimer("BagSort", BagSort.timer)
        BagSort.timer = nil
        if hookedZBag then
            zBagSortFull:Enable()
        else
            BagRefreshButton:Enable()
        end

    elseif GetTime() - BagSort.SortStartTime > MAX_TIME then
        -- Timeout. Took too long
        Sol.io.Print("Could not complete bag sort")
        Sol.timers.RemoveTimer("BagSort", BagSort.timer)
        BagSort.timer = nil
        if hookedZBag then
            zBagSortFull:Enable()
        else
            BagRefreshButton:Enable()
        end
    end
end

function BagSort_OnUpdate() 
    -- Used by Sol timers
end

