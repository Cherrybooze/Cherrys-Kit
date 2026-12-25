local me = {   -- Create local namespace

	Strings ={
		AddonName = "TooltipIds",
		Version = "1.0b3-ck4",
		Author = "Rock5",
		IconPath = "Interface\ItemMall\IM_Help-Normal",
	},

	DefaultSettings = {
		Options = {
			[1] = true,
			[2] = true,
			[3] = true,
			[4] = true,
			[5] = true,
			[6] = true,
			[7] = true,
			[8] = true,
			[9] = true,
		},
		TextColor ={r=.33,g=0.86,b=0.6},
	},

	Constants = {
		OptionSpacing =30,
		OptionTopSpace = 48,
		Options = {
			[1] = "Unit",
			[2] = "Item",
			[3] = "Skill",
			[4] = "Buff",
			[5] = "Title",
			[6] = "Mall",
			[7] = "Store",
			[8] = "Guild",
			[9] = "Quest",
		},
	},
}
local previous = _G[me.Strings.AddonName] -- this addon before Reload UI
_G[me.Strings.AddonName] = me  -- Expose to global namespace

-- Cherry's Kit: true when the /ck hub has this addon switched off (applies after Reload UI).
function me.IsOffInKit()
	return CherrysKit ~= nil and CherrysKit.IsEnabled ~= nil and not CherrysKit.IsEnabled("CherrysInfo")
end
local settings -- local pointer to saved settings

function me.GetSettings()
	if _G[me.Strings.AddonName.."_Settings"] == nil then
		_G[me.Strings.AddonName.."_Settings"] = {}
	end
	settings = _G[me.Strings.AddonName.."_Settings"]
	local function checksettings(_settings, _defaults)
		for k, v in pairs(_defaults) do
			if _settings[k] == nil then
				if type(v) == "table" then
					_settings[k] = {}
					checksettings(_settings[k], v)
				else
					_settings[k] = v
				end
			elseif type(v) == "table" and type(_settings[k]) == "table" then
				checksettings(_settings[k], v)
			end
		end
	end
	checksettings(settings, me.DefaultSettings)
	return settings
end

--=====  HELPER FUNCTIONS  =====--

-- [unit name] = its Id, or the list of its Ids when several units share the name. The game only tells an addon the name
-- of the unit under the mouse, so all names are read once. Reload UI runs this file again in the same Lua state: names
-- that are already there are kept.
local NameTable = type(previous) == "table" and previous.UnitNames or nil
me.UnitNames = NameTable -- only set once the scan is done

local scanId, scanRange -- The Id the scan is up to and the range it is in; nil while no scan runs.
local ranges = {
	-- {from = 100000, to = 899999}, -- Full range
	{from = 100000, to = 130000}, -- Regular NPCs
	{from = 560000, to = 561000}, -- Resource nodes
}
local numberUpdatedAtATime = 500 -- How many Ids are collected per update tick.
local StartTime = 0 -- Holds the start time for the update timer

-- Starts reading the names, unless that is running or done.
function me.StartScan()
	if NameTable or not me.UpdateFrame then return end
	StartTime = GetTime()
	scanRange, scanId = 1, ranges[1].from
	NameTable = {}
	me.UpdateFrame:Show() -- Starts the updates for scanning.
end

-- Gets the id from a link, if in a link
local function getLinkId(link)
	if link == nil then return end

	local _type, _id = string.match(link,"|H(%a*):(%x*)")
	if _id then
		if _type == "item" then
			_id = tonumber("0x".._id)
		end
	else
		_id = link
	end

	return _id
end

-- Adds a line to the tooltip as is.
local function addLine(line)
	-- See if alreaddy added
	local firstLine = string.match(line,"^%C*")
	local lineobj, text
	local lineAlreadyAdded = false
	for i=1,40,1 do
		lineobj = _G["GameTooltipTextLeft"..i];
		if (not lineobj) or (not lineobj:IsVisible()) then
			break
		else
			text = lineobj:GetText();
			if text and string.find(text, firstLine, 1, true) then
				lineAlreadyAdded = true
				break
			end
		end
	end

	-- Add if not already added
	if not lineAlreadyAdded then
		local color = string.format("%02x%02x%02x",settings.TextColor.r*0xff, settings.TextColor.g*0xff, settings.TextColor.b*0xff)
		GameTooltip:AddLine("|cff"..color..tostring(line))
	end
end

-- Adds an id or gets the id from a link and adds that, to the tooltip with a prefix of 'ID:'
local function addId(id)
	local _id = getLinkId(id)
	if _id == nil then return end

	addLine("ID: "..tostring(_id))
end

-- Set up Slash commands
local function setupSlashCommands()
	SLASH_TI1 = "/ti"
	SLASH_TI2 = "/TI"
	SLASH_TI3 = "/tooltipids"
	SlashCmdList["TI"] = function(editBox, msg)
		me.ToggleVisible()
	end
end

-- Set up AddonManager button
local function setupAddonManagerMiniButton()
	if AddonManager then
		local addon = {
			name = me.Strings.AddonName,
			description = "Shows the Id numbers of certain elements in the game",
			category = "Inventory",
			version = me.Strings.Version,
			author = me.Strings.Author,
			slashCommands = "/ti",
			miniButton = _G[me.Strings.AddonName.."MiniButton"],
			icon = me.Strings.IconPath,
			onClickScript = me.ToggleVisible,
		}

		if AddonManager.RegisterAddonTable then
			AddonManager.RegisterAddonTable(addon)
		else
			AddonManager.RegisterAddon(addon.name, addon.description, addon.icon, addon.category,
				addon.configFrame, addon.slashCommands, addon.miniButton, addon.onClickScript)
		end
	else
		DEFAULT_CHAT_FRAME:AddMessage(me.Strings.AddonName.. " " .. me.Strings.Version .. " loaded",
			settings.TextColor.r, settings.TextColor.g, settings.TextColor.b);
	end
end

-- Reload UI re-runs this file in the same Lua state, so the game functions are still wrapped by
-- last session's hooks. Originals and wrappers live in a global that survives the reload, and a
-- function that is still our old wrapper gets its stored original back instead of a second wrap.
TooltipIds_Hooks = TooltipIds_Hooks or {}
local function original(tbl, key, id)
	local entry = TooltipIds_Hooks[id]
	if entry and entry.wrap ~= nil and tbl[key] == entry.wrap then
		return entry.orig
	end
	TooltipIds_Hooks[id] = { orig = tbl[key], tbl = tbl, key = key }
	return tbl[key]
end

local function remember(tbl, key, id)
	TooltipIds_Hooks[id].wrap = tbl[key]
end

-- Puts the originals back when the kit keeps this addon off: Reload UI re-runs this file in
-- the same Lua state, so last session's wrappers would otherwise stay installed.
local function restoreHooks()
	for id, entry in pairs(TooltipIds_Hooks) do
		if entry.tbl and entry.key and entry.orig ~= nil and entry.tbl[entry.key] == entry.wrap then
			entry.tbl[entry.key] = entry.orig
		end
		entry.wrap = nil
	end
end

-- Sets up the hooks
local function setHooks()
	local Orig_GameTooltipSetBagItem = original(GameTooltip, "SetBagItem", "GameTooltip.SetBagItem");
	local Orig_GameTooltipSetBankItem = original(GameTooltip, "SetBankItem", "GameTooltip.SetBankItem");
	local Orig_GameTooltipSetUnitBuff = original(GameTooltip, "SetUnitBuff", "GameTooltip.SetUnitBuff");
	local Orig_GameTooltipSetUnitDebuff = original(GameTooltip, "SetUnitDebuff", "GameTooltip.SetUnitDebuff");
	local Orig_GameTooltipSetSkillItem = original(GameTooltip, "SetSkillItem", "GameTooltip.SetSkillItem");
	local Orig_GameTooltipSetTitle = original(GameTooltip, "SetTitle", "GameTooltip.SetTitle");
	local Orig_GameTooltipSetItemMall = original(GameTooltip, "SetItemMall", "GameTooltip.SetItemMall");
	local Orig_GameTooltipSetStoreItem = original(GameTooltip, "SetStoreItem", "GameTooltip.SetStoreItem");
	local Orig_GameTooltipSetHyperLink = original(GameTooltip, "SetHyperLink", "GameTooltip.SetHyperLink");

	-- SetBagItem hook
	function GameTooltip:SetBagItem( BagId )
		Orig_GameTooltipSetBagItem( self, BagId );

		if settings.Options[2] then
			local link = GetBagItemLink(BagId)
			addId(link)
		end
	end

	-- SetBankItem hook
	function GameTooltip:SetBankItem( BankId )
		Orig_GameTooltipSetBankItem( self, BankId );

		if settings.Options[2] then
			local link = GetBankItemLink(BankId)
			addId(link)
		end
	end

	-- SetUnitBuff hook
	function GameTooltip:SetUnitBuff( unit, num )
		Orig_GameTooltipSetUnitBuff( self, unit, num );

		if settings.Options[4] then
			local name, icon, count, ID = UnitBuff(unit , num )
			addId(ID)
		end
	end

	-- SetUnitDebuff hook
	function GameTooltip:SetUnitDebuff( unit, num )
		Orig_GameTooltipSetUnitDebuff( self, unit, num );

		if settings.Options[4] then
			local name, icon, count, ID = UnitDebuff(unit , num )
			addId(ID)
		end
	end

	-- SetSkillItem hook
	function GameTooltip:SetSkillItem( gtype, index )
		Orig_GameTooltipSetSkillItem( self, gtype, index )

		if settings.Options[3] then
			local link = GetSkillHyperLink(gtype, index)
			addId(link)
		end
	end

	-- SetTitle hook
	function GameTooltip:SetTitle(titleid)
		Orig_GameTooltipSetTitle(self, titleid)

		if settings.Options[5] then
			addId(titleid)
		end
	end

	-- SetItemMall hook
	function GameTooltip:SetItemMall(id)
		Orig_GameTooltipSetItemMall(self, id)

		if settings.Options[6] then
			local item = getLinkId(GetItemMallLink(id))
			addLine((item and "ID: "..item.."  " or "").."GUID: "..tostring(id))
		end
	end

	-- QuestBookItem_OnEnter replacment
	function QuestBookItem_OnEnter( this )
		local textObj = getglobal( this:GetName() .. "_QuestName" );

		if( textObj:IsDrawDot() or settings.Options[9])then
			local text = textObj:GetText();
			GameTooltip:SetOwner( this, "ANCHOR_TOPRIGHT", -5, 0 );
			GameTooltip:SetText( text,1,1,1 );
			GameTooltip:Show();
		end
		if settings.Options[9] then
			addId(GetQuestId(this.QuestID))
		end

	end


	-- SetStoreItem hook
	function GameTooltip:SetStoreItem(tab,index)
		Orig_GameTooltipSetStoreItem(self, tab,index)

		if settings.Options[7] then
			local link
			if tab == "SELL" then
				link = GetStoreSellItemLink(index)
			elseif tab == "BUYBACK" then
				link = GetStoreBuyBackItemLink(index)
			end
			addId(link)
		end
	end

	function GameTooltip:SetHyperLink(itemlink)
		Orig_GameTooltipSetHyperLink(self,itemlink)

		if settings.Options[8] then
			addId(itemlink)
		end
	end

	for _, key in ipairs({ "SetBagItem", "SetBankItem", "SetUnitBuff", "SetUnitDebuff", "SetSkillItem",
			"SetTitle", "SetItemMall", "SetStoreItem", "SetHyperLink" }) do
		remember(GameTooltip, key, "GameTooltip." .. key)
	end
end

--=====  FUNCTIONS AVAILABLE TO USER  =====--

-- Returns a table of ids that match a given name
function GetNameIds(_name)
	me.StartScan() -- "Unit" Ids can be switched off
	local ids = NameTable and NameTable[_name]
	if type(ids) == "number" then
		ids = {ids}
		NameTable[_name] = ids
	end
	if not ids and scanId then
		ids = {"Still scanning..."}
	end
	return ids
end

-- Returns the name of a given id
local function idName(_id)
	local key = "Sys"..tostring(_id).."_name"
	local name = TEXT(key)
	if name ~= key then
		return name
	end
end
GetIdName = idName

--=====  'ME' TRIGGERED FUNCTIONS  =====--

-- Toogle the config frame
function me.ToggleVisible()
	if me.IsOffInKit() then
		DEFAULT_CHAT_FRAME:AddMessage("Cherry's Info is turned off in Cherry's Kit (/ck).")
		return
	end
	if CherrysQuests and CherrysQuests.Options and CQ_Options then
		CherrysQuests.Options.OpenTab("tooltips")
		return
	end
	local frame = _G[me.Strings.AddonName.."Frame"]
	if frame:IsVisible() then
		frame:Hide()
	else
		frame:Show()
	end
end

-- Unit mouseover function. Called by pbinfo or local mouseover event handler.
local lastName, lastLines -- the unit shown last and its lines, so they aren't put together again for every refresh
function me:MouseOverUnit()
	if settings.Options[1] then
		local name = UnitName("mouseover");
		if name and (name ~= lastName or scanId) then
			lastName, lastLines = name, nil
			local ids = GetNameIds(name)
			if ids then
				local cols = math.min(4,math.ceil(#ids/20))
				local tmpIds = {}
				for k= 1,#ids,cols do
					table.insert(tmpIds,table.concat(ids," ",k,math.min(k+cols-1,#ids)))
				end
				lastLines = "ID: "..table.concat(tmpIds,"\n")
			end
		end
		if name and lastLines then
			addLine(lastLines)
		end
	end
end

-- OnLoad Handler
function me:OnLoad(this)
	UIPanelBackdropFrame_SetTexture( this, "Interface/Common/PanelCommonFrame", 256, 256 );
	this:RegisterEvent("VARIABLES_LOADED");
end

-- OnUpdate handler, only while a scan runs
function me.OnUpdate(this)
	-- Scans 'numberUpdatedAtATime' ids at a time so it doesn't freeze the screen.
	for _ = 1, numberUpdatedAtATime do
		local name = idName(scanId)
		if name then
			local known = NameTable[name]
			if known == nil then
				NameTable[name] = scanId
			elseif type(known) == "table" then
				table.insert(known,scanId)
			else
				NameTable[name] = {known,scanId}
			end
		end
		if scanId < ranges[scanRange].to then
			scanId = scanId + 1
		else
			if name then -- The last id of a range isn't expected to be in use
				local msg = string.format("TooltipIds: Id range ending in %d needs to be updated.",scanId)
				SendSystemChat(msg)
			end
			scanRange = scanRange + 1
			scanId = ranges[scanRange] and ranges[scanRange].from
			if not scanId then -- Scan finished
				local msg = string.format("TooltipIds Id update complete in %.1fs",GetTime() - StartTime)
				SendSystemChat(msg)
				me.UnitNames = NameTable
				lastName = nil -- "Still scanning..." may be shown for it
				me.UpdateFrame:Hide() -- Stops the scanning
				return
			end
		end
	end
end

-- Event handler
function me:OnEvent(frame, event, arg1, arg2)
	if event == "VARIABLES_LOADED" then
		me.GetSettings()
		SaveVariables(me.Strings.AddonName.."_Settings")

		-- Turned off in Cherry's Kit: no hooks, no scanning.
		if me.IsOffInKit() then
			restoreHooks()
			return
		end
		if not me.hooked then
			me.hooked = true
			setHooks()
		end

		-- Set up frame
		me.UpdateFrame = _G[me.Strings.AddonName.."UpdateFrame"]
		me.Frame = _G[me.Strings.AddonName.."Frame"]
		me.Frame:SetSize(220,me.Constants.OptionTopSpace*2+#settings.Options*me.Constants.OptionSpacing)
		_G[me.Frame:GetName().."Title"]:SetText("|cffffaa50"..me.Strings.AddonName.." "..me.Strings.Version)

		-- Position colorpicker button
		me.ColorPicker = _G[me.Frame:GetName().."ColorPicker"]
		me.ColorPicker:ClearAllAnchors()
		me.ColorPicker:SetAnchor("TOPLEFT","TOPLEFT",me.Strings.AddonName.."Frame",70,me.Constants.OptionTopSpace)
		_G[me.Frame:GetName().. "ColorPickerButtonBlock"]:SetColor(settings.TextColor.r, settings.TextColor.g, settings.TextColor.b)
		_G[me.Frame:GetName().. "ColorPickerText"]:SetText("|cfffffd66Id Color")


		-- Set up Options
		me.Option={}
		for i = 1, #me.Constants.Options do
			me.Option[i]=_G[me.Frame:GetName().."Option"..i]
			me.Option[i]:ClearAllAnchors()
			me.Option[i]:SetAnchor("TOPLEFT","TOPLEFT",me.Strings.AddonName.."Frame",50,me.Constants.OptionTopSpace+me.Option[i]:GetID()*me.Constants.OptionSpacing)
			me.Option[i]:SetChecked(settings.Options[i])
			local text = "|cffbbbbffShow |cfffffd66"..me.Constants.Options[i].." |cffbbbbffIds"
			_G[me.Option[i]:GetName().."Name"]:SetText(text)
		end
		if pbInfo then
			local Orig_TooltipAddonUpdate_orig = original(pbInfo.Tooltip.Scripts, "OnUpdate", "pbInfo.OnUpdate");
			pbInfo.Tooltip.Scripts.OnUpdate = function()
				Orig_TooltipAddonUpdate_orig()
				me.MouseOverUnit();
			end
			remember(pbInfo.Tooltip.Scripts, "OnUpdate", "pbInfo.OnUpdate")
		end
		frame:RegisterEvent("UPDATE_MOUSEOVER_UNIT");

		setupAddonManagerMiniButton()

		if settings.Options[1] then
			me.StartScan()
		end

	elseif event == "UPDATE_MOUSEOVER_UNIT" then
		-- pbInfo rebuilds the tooltip on the same event and then calls MouseOverUnit itself, unless it is switched off.
		if not (pbInfo and type(pbInfoSettings) == "table" and pbInfoSettings["ENABLE"]) then
			me.MouseOverUnit()
		end
	end
end

-- Option OnClick handler
function me:Checkbox_OnClick(this)
	settings.Options[this:GetID()]=this:IsChecked()
end

-- Color picker for displayed Id.
function me:OpenColorPicker(this)
	--CallBack data
	ColorPickerFrame.call=this;

	local r,g,b=getglobal(this:GetName().."Block"):GetColor();

	if (r==0 and g==0 and b==0) then
		r=1;
		g=1;
		b=1;
	end

	local function ColorOkay()
		settings.TextColor.r = ColorPickerFrame.r
		settings.TextColor.g = ColorPickerFrame.g
		settings.TextColor.b = ColorPickerFrame.b
	end

	local function ColorUpdate()
		local r, g, b = ColorPickerFrame.r, ColorPickerFrame.g, ColorPickerFrame.b;
		_G[this:GetName() .. "Block"]:SetColor(r, g, b);
	end

	local info = {};
	info.parent    = this;
	info.titleText = _G[this:GetParent():GetName().."Text"]:GetText();
	info.alphaMode = nil;
	info.r         = r;
	info.g         = g;
	info.b         = b;
	info.a         = 1;
	info.brightnessUp   = 1;
	info.brightnessDown = 0.2;
	info.callbackFuncOkay   = ColorOkay;
	info.callbackFuncUpdate = ColorUpdate;
	info.callbackFuncCancel = ColorUpdate;

	OpenColorPickerFrameEx(info);
end

-- Chat commands at load time, so the Cherry's Kit hub sees /ti as taken and wraps it.
setupSlashCommands()
