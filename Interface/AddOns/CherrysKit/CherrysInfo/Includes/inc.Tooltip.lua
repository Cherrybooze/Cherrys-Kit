--[[
pbInfo - Includes/inc.Mouseover.lua
	v0.55-fix
	by p.b. a.k.a. novayuna
	released under the Creative Commons License By-Nc-Sa: http://creativecommons.org/licenses/by-nc-sa/3.0/
	
	contains changes by Fliewatuet: https://forum.runesofmagic.com/showthread.php?t=180013
]]
-- Cherry's Kit: true when something a unit's tooltip shows has changed since the last call, or pbInfo.Tooltip.dirty was set.
-- pbInfo.Kit.TooltipTick asks ten times a second, so this makes no strings or tables.
local shown, changed = {}, false;
local function look(what, value)
	if (shown[what] ~= value) then
		shown[what], changed = value, true;
	end;
end;
function pbInfo.Tooltip.Changed()
	changed = pbInfo.Tooltip.dirty == true;
	pbInfo.Tooltip.dirty = nil;
	look("name", UnitName("mouseover"));
	if (shown["name"]) then
		look("level", UnitLevel("mouseover"));
		look("health", UnitHealth("mouseover"));
		look("healthMax", UnitMaxHealth("mouseover"));
		look("mana", UnitMana("mouseover"));
		look("skill", UnitSkill("mouseover"));
		look("target", pbInfoSettings["SHOWMOUSEOVERTARGET"] and UnitName("mouseovertarget") or nil);
	end;
	return changed;
end;

-- Cherry's Kit: the fixed position in pixels, on the screen in a window of any shape, after the interface's scale
local BOX_WIDTH = 250; -- pbInfoTooltipBorder, which shows the place
function pbInfo.Tooltip.FixedPlace()
	local scale, x, y = GetUIScale(), unpack(pbInfoSettings["GameTooltipPosition"]);
	return scale, CherrysQuests.OnScreen(x, BOX_WIDTH * scale), y;
end;

-- Cherry's Kit: puts the tooltip at its fixed position, if there is one. The game moves it, so this is done again and again.
function pbInfo.Tooltip.Stick(mouseExists, level)
	if (pbInfoSettings["STICKYTOOLTIP"] == true) then
		if ((mouseExists and (level or 0) > 0) or pbInfoSettings["STICKYALLTOOLTIPS"]) then
			if (mouseExists) then
				GameTooltip["cursor"] = false;
			elseif (GameTooltip["cursor"] == false) then
				GameTooltip:Hide();
				GameTooltip["cursor"] = nil;
			end;
			local scale, x, y = pbInfo.Tooltip.FixedPlace();
			GameTooltip:ClearAllAnchors();
			GameTooltip:SetAnchor("TOPLEFT", "TOPLEFT", "UIParent", x / scale, y / scale);
		end;
	end;
end;

function pbInfo.Tooltip.Scripts.OnUpdate() -- thx to dr00gz for the idea and some hints!
	-- A fresh per-update snapshot; never retain facts across mouseover changes.
	local mouseExists = UnitExists("mouseover");
	local isPlayer = UnitIsPlayer("mouseover");
	local mC, sC = UnitClass("mouseover");
	local mL, sL = UnitLevel("mouseover");
	local mouseName = UnitName("mouseover");
	local isMine, canAttack, questMsg;
	if (mouseExists and pbInfoSettings["MODIFYTOOLTIP"]) then
		isMine = UnitIsMine("mouseover");
		canAttack = UnitCanAttack("player", "mouseover");
		questMsg = UnitQuestMsg("mouseover");
	end;
	-- update player information
	if (isPlayer and pbInfoSettings["PLAYERINFO"]) then
		pbInfo.PlayerDB.Learn(mouseName, mC, mL, sC, sL);
	end;
	-- real tooltip stuff
	pbInfo.Tooltip.Stick(mouseExists, mL);
	-- show detailed information if target is a mob that can attack the player, or if it's a player
	local detailed = mouseExists and (mL or 0) > 0 and pbInfoSettings["MODIFYTOOLTIP"]
		and (isPlayer or canAttack or (pbInfoSettings["ALLNPC"] and type(pbInfo.MatDB[mouseName]) ~= "table"));
    -------- <add source="fliewatuet" date="25.10.2009">
    -- (re-)adding quest information to GameTooltip, if available (the detailed information has it at its end)
    if (pbInfoSettings["MODIFYTOOLTIP"] and mouseExists and not isPlayer and not isMine and not detailed) then
        local name = mouseName;
        GameTooltip:ClearLines();
        GameTooltip:SetText(name, 1, 1, 0);
        local QuestMsg = questMsg;
        if (QuestMsg) then
			local newQuestMsg = pbInfo.Tooltip.cleanUpQuestMsg(QuestMsg);
			GameTooltip:AddLine(newQuestMsg, 1, 1, 1);    
        end;
    end;
    -------- </add>
	if ((pbInfoSettings["MODIFYTOOLTIP"] or pbInfoSettings["SHOWMATERIALINFO"]) and mouseExists and (mL or 0) > 0) then
		local name = mouseName;
		if (detailed) then
			local nameText = name;
			local masterName = UnitMaster("mouseover");
			if (masterName) then
				nameText = string.format(TEXT("TOOLTIP_PET_NAME"), masterName, nameText);
			end;
			local sex = UnitSex("mouseover");
			local race = UnitRace("mouseover");
			local health, healthMax, healthRatio = UnitHealth("mouseover"), 0, 0;
			local mana, manaMax, manaType = UnitMana("mouseover"), UnitMaxMana("mouseover"), UnitManaType("mouseover");
			local skill, skillMax, skillType = UnitSkill("mouseover"), UnitMaxSkill("mouseover"), UnitSkillType("mouseover");
			local healthText, manaText, skillText, distColor, healthColor = "", "", "", "FFFFFF", "FFFFFF";
			local mouseoverTarget = UnitName("mouseovertarget"); -- local distance = math.ceil(UnitDistance("mouseover")) - 1;
			local difficulty, rgb = mL - UnitLevel("player"), {1.0, 1.0, 0.0};
			-- clears GameTooltip, adds elite/boss info and colors name in difficulty colors
			if (sex == 2) then
				nameText = nameText .. "|cffFFFFFF - |cffAAAA00Elite|r";
			elseif (sex > 2) then
				nameText = nameText .. "|cffFFFFFF - |cffFF0000Boss|r";
			end;
			if (canAttack) then
				local i = 6;
				if (difficulty >= 7) then
					i = 1;
				elseif (difficulty >= 4) then
					i = 2;
				elseif (difficulty >= -3) then
					i = 3;
				elseif (difficulty >= -6) then
					i = 4;
				elseif (difficulty >= -9) then
					i = 5;
				end;
				rgb = {UnitDifficultyColor[i]["r"], UnitDifficultyColor[i]["g"], UnitDifficultyColor[i]["b"]}
			end;
			GameTooltip:ClearLines();
			GameTooltip:SetText(nameText, unpack(rgb));
--[[ Some stuff testing. May be available in upcoming versions.
if (pbInfoSettings["SHOWRELATION"]) then
	local relColor = 4;
	if (UnitCanAttack("mouseover", "player")) then
		if (UnitCanAttack("player","mouseover")) then
			relColor = 1;
		else
			relColor = 2;
		end;
	elseif (UnitCanAttack("player", "mouseover")) then
		relColor = 3;
	elseif (UnitInParty("mouseover")) then
		relColor = 5;
	end;
	GameTooltip:AddLine("... testing relation ...", UnitRelationColor[i]["r"], UnitRelationColor[i]["g"], UnitRelationColor[i]["b"]);
end; ]]

			-- adding class information to GameTooltip
			local mColor = (type(pbInfo.Classes[mC]) == "table" and pbInfo.Classes[mC]["color"]) or ""; -- color the following output for the primary class
			GameTooltip:AddLine(pbColor(mC, mColor) .. " (" .. pbInfo.Locale["Tooltip"]["LVL"] .. " " .. pbColor(mL, mColor) ..  ")", 1.0, 1.0, 1.0);
			if (sL > 0 and sC ~= "") then -- do the same for the secondary class, if available
				local sColor = (type(pbInfo.Classes[sC]) == "table" and pbInfo.Classes[sC]["color"]) or "";
				GameTooltip:AddLine(pbColor(sC, sColor) .. " (" .. pbInfo.Locale["Tooltip"]["LVL"] .. " " .. pbColor(sL, sColor) .. ")", 1.0, 1.0, 1.0);
			end;
			-- adding race information to GameTooltip
			if (race ~= "" and pbInfoSettings["TOOLTIPSHOWRACE"]) then
				GameTooltip:AddLine(race, 1.0, 1.0, 1.0);
			end
			-- adding healthpoint information to GameTooltip
			if (not isPlayer) then -- calculate or get the current healthpoints for mobs and NPCs
				pbInfo.MobDB.Update("mouseover", {unit="mouseover",exists=mouseExists,isPlayer=isPlayer,
					name=name,level=mL,class=mC,health=health});
				healthMax = (type(pbInfo.MobDB.Mobs[name]) == "table" and type(pbInfo.MobDB.Mobs[name][mL]) == "table" and type(pbInfo.MobDB.Mobs[name][mL][mC]) == "table" and pbInfo.MobDB.Mobs[name][mL][mC]["healthpoints"]) or 0;
				healthRatio = health;
				healthText = ((healthMax > 0) and pbAddThousandsSeparator(math.ceil(healthMax * healthRatio / 100)) .. " / " .. pbAddThousandsSeparator(healthMax) .. " (" .. healthRatio .. "%)") or healthRatio .. "%";
				manaText = mana .. "%";
				skillText = skill .. "%";
			else -- players? That's easy .. .
				healthMax = UnitMaxHealth("mouseover");
				healthRatio = healthMax > 0 and math.ceil(100 * health / healthMax) or 0;
				healthText = pbAddThousandsSeparator(health) .. " / " .. pbAddThousandsSeparator(healthMax) .. " (" .. healthRatio .. "%)";
				manaText = pbAddThousandsSeparator(mana) .. " / " .. pbAddThousandsSeparator(manaMax);
				if (manaType == 1 and manaMax > 0) then
					manaText = manaText .. " (" .. math.ceil(100 * mana / manaMax) .. "%)";
				end;
				skillText = skill .. " / " .. skillMax;
				if (skillType == 1 and skillMax > 0) then
					skillText = skillText .. " (" .. math.ceil(100 * skill / skillMax) .. "%)";
				end;
				-- playerinfo like guild and title
				if (pbInfoSettings["TOOLTIPSHOWPLAYERINFO"]) then
					pbInfo.Tooltip.getPlayerInfo(name, mC, mL, sC, sL);
					local player = pbInfo.PlayerDB.Get(name);
					if (not pbIsEmpty(player["guild"])) then
						GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["GUILD"] .. ": " .. player["guild"], 1.0, 1.0, 1.0);
					end;
					if (not pbIsEmpty(player["title"])) then
						GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["TITLE"] .. ": " .. player["title"], 1.0, 1.0, 1.0);
					end;
				end;
			end;
			if (pbInfoSettings["HEALTHCOLORFADE"] == true) then
				healthColor = HSBtoHEX(math.ceil((healthRatio / 100) * 127.5), 100, 100); -- FYI: local hueBase, saturation, brightness = 127.5, 100, 100;
			else
				if (healthRatio <= 20) then
					healthColor = "FF0000";
				elseif (healthRatio <= 40) then
					healthColor = "FF9900";
				elseif (healthRatio <= 60) then
					healthColor = "FFFF00";
				elseif (healthRatio <= 80) then
					healthColor = "99FF00";
				else
					healthColor = "00FF00";
				end;
			end;
			GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["HP"] .. ": " .. pbColor(healthText, healthColor), 1.0, 1.0, 1.0);
			-- adding mana and skill information to GameTooltip, if available - unfortunately, UnitChangeMana() and UnitChangeSkill() don't work/exist
			if (pbInfoSettings["SHOWMANA"] == true) then
				if (manaMax > 0 and manaType > 0) then
					GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["MANATYPE" .. manaType] .. ": " .. manaText, 1.0, 1.0, 1.0);
				end;
				if (skillMax > 0 and skillType > 0) then
					GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["MANATYPE" .. skillType] .. ": " .. skillText, 1.0, 1.0, 1.0);
				end;
			end;
--[[ UnitDistance always returns 0 since RoM ver. 2.0.0.1811.en
			-- shows the distance to the target in different colors
			if (pbInfoSettings["SHOWDISTANCE"] == true) then
				if (distance > 217) then
					distColor = "FF0000";
				elseif (distance > 200) then
					distColor = "FFFF00";
				elseif (distance > 180) then
					distColor = "00FF00";
				elseif (distance > 150) then
					distColor = "00FFFF";
				end;
				GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["DISTANCE"] .. ": " .. pbColor(distance, distColor), 1.0, 1.0, 1.0);
			end;
]]
            -- crit chance
            local critChanceMsg = nil
            if canAttack then
                local class = UnitClass("player");
                local abi = 'MELEE_CRITICAL'
                if class == C_RANGER then
                    abi = 'RANGE_CRITICAL'
                elseif class == C_MAGE or class == C_DRUID or class == C_AUGUR then
                    abi = 'MAGIC_CRITICAL'
                end
                local k1,k2 = GetPlayerAbility(abi)
                local k = k1+k2
                local c = 30*mL+300 -- calculated chance depend of level
                local max = math.max(k,c)
                local chance = ((k-c)/max + 1.0) / 2
                local critChance = chance*100
                critChanceMsg = string.format(C_CRITICAL_PERCENTAGE, critChance)
                GameTooltip:AddLine(critChanceMsg, 1.0, 1.0, 1.0);
            end
			-- shows the target's target
			if (pbInfoSettings["SHOWMOUSEOVERTARGET"] == true and not pbIsEmpty(mouseoverTarget)) then
				GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["TARGET"] .. ": " .. pbColor(mouseoverTarget, "FFFF00"), 1.0, 1.0, 1.0);
			end;
			-- ???
			if (isMine) then
				local MineMsg, iMineType, iSkillNow, iReqSkill = UnitMineMsg("mouseover");
				if (iSkillNow == 0) then
					GameTooltip:AddLine(MineMsg, 1, 0, 0);	
				else
					GameTooltip:AddLine(MineMsg, 1, 1, 1);	
				end;
				if (iReqSkill > iSkillNow) then
					GameTooltip:AddLine(string.gsub(LUA_GATHER_TIPS_LOWLV, "<POINT>", iReqSkill), 1, 0, 0);
				end;
			end;
			-- vyCardToolTip support
			if (not pbIsEmpty(_G["vyCardToolTip"])) then
				 GameTooltip:AddLine(_G["vyCardToolTip"]);
			end;
            -------- <add source="fliewatuet" date="20.10.2009">
            -- (re-)adding quest information to GameTooltip, if available
            if (not pbIsEmpty(questMsg)) then
				local newQuestMsg = pbInfo.Tooltip.cleanUpQuestMsg(questMsg);
				GameTooltip:AddLine("\n");
				GameTooltip:AddLine(newQuestMsg, 1, 1, 1);    
				--DEFAULT_CHAT_FRAME:AddMessage(questMsg);
            end;
            -------- </add>
		elseif (pbInfoSettings["SHOWMATERIALINFO"] and type(pbInfo.MatDB[name]) == "table") then
			-- show information about the material
			local matLevel, matType, skill = pbInfo.MatDB[name][1], pbInfo.MatDB[name][2], "";
			local playerLevel = GetPlayerCurrentSkillValue(matType);
			if (matType == "LUMBERING") then 
				skill = LIFESKILL_WOOD;
			elseif (matType == "MINING") then
				skill = LIFESKILL_MINING or LIFESKILL_MINE;
			elseif (matType == "HERBLISM") then
				skill = LIFESKILL_HERB;
			end;
			local skillLevel = math.floor(playerLevel);
			local skillProgress = math.floor((playerLevel - skillLevel) * 10000) / 100;
			GameTooltip:ClearLines();
			GameTooltip:SetText(name, 1.0, 1.0, 0.0);
			GameTooltip:AddLine(skill .. ": " .. pbColor(matLevel, ((playerLevel >= matLevel) and "00FF00") or "FF0000"), 1.0, 1.0, 1.0);
			GameTooltip:AddLine(pbInfo.Locale["Tooltip"]["LVL"] .. ": " .. skillLevel .. " - " .. pbInfo.Locale["Tooltip"]["PROGRESS"] .. ": " .. string.format("%0.2f", skillProgress) .. "%", 1.0, 1.0, 1.0);	
			if (pbInfoSettings["MATINFOITEMCOUNT"]) then
				GameTooltip:AddLine("\n", 1.0, 1.0, 1.0);
				local items = pbInfo.MatDB[name][3];
				for i, v in pairs(items) do
					if (not pbIsEmpty(v)) then
						if (type(pbInfo.MatDBitemCount[v]) ~= "table") then
							pbInfo.MatDBitemCount[v] = pbInfo.Tooltip.getItemCount(v);
						end;
						local color = "FFFFFF";
						if (i == 2) then
							color ="00FF00"; -- lime green
						elseif (i == 3) then
							color ="0072BC"; -- dark blue
						elseif (i == 4) then
							color ="C805F8"; -- purple
						end;
						GameTooltip:AddDoubleLine(pbColor(v, color) .. ": ",
							pbInfo.MatDBitemCount[v][1]
							.. ((pbInfoSettings["MATINFOITEMCOUNTBANK"] and " | " .. pbInfo.MatDBitemCount[v][2]) or "")
							.. ((type(pbInfo.MatDBitemCount[v][3]) == "string" and pbInfoSettings["MATINFOITEMCOUNTIV"] and " | " .. pbInfo.MatDBitemCount[v][3]) or "")
						, 1.0, 1.0, 1.0);
--[[						GameTooltip:AddLine(pbColor(v, color) .. ": "
							.. pbInfo.MatDBitemCount[v][1] .. " | " .. pbInfo.MatDBitemCount[v][2]
							.. ((type(pbInfo.MatDBitemCount[v][3]) == "string" and " | " .. pbInfo.MatDBitemCount[v][3]) or "")
						, 1.0, 1.0, 1.0);
]]
					end;
				end;
			end;
		end;
	end;
end;

-- Cherry's Kit: a bag slot changed, so every material is counted again when it is next shown. The
-- slot alone can't say which count is old: an emptied one has no name left, and what was in it may
-- be in the bank now.
function pbInfo.Tooltip.forgetItemCounts()
	for name in pairs(pbInfo.MatDBitemCount) do
		pbInfo.MatDBitemCount[name] = nil;
		pbInfo.Tooltip.dirty = true;
	end;
end;

function pbInfo.Tooltip.getItemCount(name)
	local count = {0, 0, false};
	local itemLink = false;
	if (not pbIsEmpty(name) and type(name) == "string") then
		for	i = 1, 240 do
			local _, itemName, itemCount = GetGoodsItemInfo(i);
			if (itemName == name and itemCount > 0) then
				count[1] = count[1] + itemCount;
				if (not itemLink) then
					itemLink = GetBagItemLink(i);
				end;
			end;
		end;
		for	i = 1, 160 do
			local _, itemName, itemCount = GetBankItemInfo(i);
			if (itemName == name and itemCount > 0) then
				count[2] = count[2] + itemCount;
				if (not itemLink) then
					itemLink = GetBankItemLink(i);
				end;
			end;
		end;
		if (itemLink and type(IV_GetListOfItems) == "function") then
			count[3] = string.match(IV_GetListOfItems(itemLink), "|c%w%w%w%w%w%w%w%w(%d-) total|r") or 0;
		elseif (type(IV_GetListOfItemsByName) == "function") then
			count[3] = string.match(IV_GetListOfItemsByName(name), "|c%w%w%w%w%w%w%w%w(%d-) total|r") or 0;
		end;
--[[		if (type(g_InventoryViewerTable) == "table"
			and type(g_InventoryViewerTable[pbInfo.Account]) == "table"
			and type(g_InventoryViewerTable[pbInfo.Account][pbInfo.RealmName]) == "table"
		) then
			count[3] = 0;
			for character, tables in pairs(g_InventoryViewerTable[pbInfo.Account][pbInfo.RealmName]) do
				if (type(tables) == "table") then
					for inventory, content in pairs(tables) do
						if (inventory == "Backpack" or inventory == "Bank") then
							for i, item in pairs(content) do
								if (string.match(item.itemLink, "%[(.-)%]") == name) then
									count[3] = count[3] + item.itemCount;
								end;
							end;
						end;
					end;
				end;
			end;
		end; ]]
	end;
	return count;
end;

-- Cherry's Kit: asks the server for a player's guild and title, which a unit under the mouse doesn't show. Once a minute
-- per player (a search doesn't find everyone), and never more than one search a second.
function pbInfo.Tooltip.getPlayerInfo(name, mC, mL, sC, sL)
	local now, tip = GetTime(), pbInfo.Tooltip;
	local found = pbInfo.PlayerDB.Get(name)["_time"];
	if (found and now - found < 60) then return; end;
	if (tip.searchedAt and now - tip.searchedAt < ((tip.searchedFor == name and 60) or 1)) then return; end;
	tip.searchedAt, tip.searchedFor = now, name;
	mC = (pbInfo.Classes[mC] and pbInfo.Classes[mC]["index"]) or -1;
	sC = (pbInfo.Classes[sC] and pbInfo.Classes[sC]["index"]) or -1;
	-- will be parsed in pbInfo.PlayerDB.ParseGroupSearch()
	SearchGroupPeople(mC, mL, mL, sC, sL, sL); -- SearchGroupPeople(mC, mLmin, mLmax, sC, sLmin, sLmax);
end;

function pbInfo.Tooltip.Scripts.OnLoad()
	if ((pbInfoSettings["MODIFYTOOLTIP"] == false and pbInfoSettings["SHOWMATERIALINFO"] == false) or pbInfoSettings["ENABLE"] == false) then
		pbInfoTooltipTimer:Hide();
	else
		pbInfoTooltipTimer:Show();
	end;
	local scale, x, y = pbInfo.Tooltip.FixedPlace();
	pbInfoTooltipBorder:Hide();	
	pbInfoTooltipBorder:ClearAllAnchors();
	pbInfoTooltipBorder:SetAnchor("TOPLEFT", "TOPLEFT", "UIParent", x / scale, y / scale);
	pbInfoTooltipBorder_Title:SetText(		pbInfo.Locale["Config"]["TooltipBorderTitle"]);
	pbInfoTooltipBorder_Text:SetText(		pbInfo.Locale["Config"]["TooltipBorderText"]);
	pbInfoTooltipBorder_CloseButton:SetText(pbInfo.Locale["Config"]["CloseButton"]);
end;

pbInfo.Hooked.OnEnter_MinimapTimeIcon = pbInfo.Original("OnEnter_MinimapTimeIcon", OnEnter_MinimapTimeIcon);
function OnEnter_MinimapTimeIcon(icon)
	local now = pbInfoSettings["ENABLE"] ~= false and pbInfoSettings["SHOWCLOCKTOOLTIP"] and pbDate(pbInfoSettings["TimeStampFormat"]);
	if (now) then
		GameTooltip:ClearLines();
		GameTooltip:SetOwner(icon, "ANCHOR_LEFT", 4, 0);
		GameTooltip:SetText(now:lower());
		-- a copy of the original code:  0-29=morning, 30-119=day, 120-149=dusk, 150-239=night
		local gametime = GetCurrentGameTime();
		local candaratime = UI_MINIMAP_TIME_NIGHT; 
		if (gametime < 30) then
			candaratime = UI_MINIMAP_TIME_MORNING;
		elseif (gametime < 120) then
			candaratime = UI_MINIMAP_TIME_DAYTIME;
		elseif (gametime < 150) then
			candaratime = UI_MINIMAP_TIME_DUSK;
		end;
		GameTooltip:AddLine(pbInfo.Locale["ClockTooltip"]["CNDTIME"] .. ": " .. candaratime);
		local minutes = math.floor((GetTime() - pbInfo.startedAt) / 60);
		GameTooltip:AddLine(pbInfo.Locale["ClockTooltip"]["ONLINE"] .. ": " .. string.format("%d:%02d", math.floor(minutes / 60), minutes % 60));
		GameTooltip:Show();
	else
		pbInfo.Hooked.OnEnter_MinimapTimeIcon(icon);
	end;
end;

-------- <add source="fliewatuet" date="20.10.2009">
--[[ here we will beautify a given QuestMsg, some examples of how they look before:

-- Mob-Tooltips:
    - "Damned Pirates Shabby Fishing Net( 1 / 1 ) Motley Fishing Pole( 0 / 1 ) Rusty Harpoon( 1 / 1 ) Fishy Smelling Rope( 1 / 1 )"
    - "Hidden in the Forest( 0 / 25 )"
    - "Time is Short Part Two Essence of Ice( 28 / 30 ) Essence of Ice( 28 / 30 )" <-- the repeated quest objective is frogsters fault

-- Thingie-Tooltips:
    - "The Blessing of the Wind God Complete the blessing of the God of Wind( 0 / 1 )"
]]
-- Cherry's Kit: put together once, as long as the game says the same about the same unit.
local questMsgWas, questUnitWas, questText;
function pbInfo.Tooltip.cleanUpQuestMsg(questMsg)
	local unit = UnitName("mouseover");
	if (questMsg ~= questMsgWas or unit ~= questUnitWas) then
		questMsgWas, questUnitWas = questMsg, unit;
		local lines = {};
		-- split up multiple quests (we get them from the game seperated with \n)
		for line in string.gmatch(questMsg, "[^\n]+") do
			table.insert(lines, pbInfo.Tooltip.cleanUpSingleQuestMsg(line, unit));
		end;
		questText = table.concat(lines, "\n");
	end;
	return questText;
end;

-- One quest is "<QuestTitle>( x / y )" for something to kill, "<QuestTitle> <Item> ( x / y )" for things to collect, several
-- of them in a row, or only the title when nothing is counted. A title can have parentheses of its own.
function pbInfo.Tooltip.cleanUpSingleQuestMsg(questMsg, unit)
	-- That means that we first have to find out, where exactly the QuestTitle ends: it is the
	-- longest title in the quest book that our questMsg starts with.
	local titleEnd = 0;
	for i = 1, GetNumQuestBookButton_QuestBook() do
		local name = GetQuestRequest(i, -2); -- GetQuestInfo writes the kind of quest behind some names, a unit's text doesn't
		if (not pbIsEmpty(name) and string.len(name) > titleEnd and string.find(questMsg, name, 1, true) == 1) then
			titleEnd = string.len(name);
		end;
	end;
	-- not in the quest book: use what we got, only a bit shorter
	if (titleEnd == 0) then
		return (string.gsub(questMsg, "%(%s*(%d+)%s*/%s*(%d+)%s*%)", "(%1/%2)"));
	end;
	local newQuestMsg = string.sub(questMsg, 1, titleEnd);
	for text, count, goal in string.gmatch(string.sub(questMsg, titleEnd + 1), "%s*(.-)%s*%(%s*(%d+)%s*/%s*(%d+)%s*%)") do
		newQuestMsg = newQuestMsg .. "\n" .. pbInfo.Tooltip.colorQuestRequest((text ~= "" and text) or unit or "", tonumber(count), tonumber(goal));
	end;
	return newQuestMsg;
end;

-- One request of a quest: green when it is done, else its count in yellow, or in red at 0.
function pbInfo.Tooltip.colorQuestRequest(text, count, goal)
	local RED, GREEN, YELLOW, GRAY = "FF0000", "00FF00", "FFFF00", "DDDDDD";
	local done = count >= goal;
	return pbColor(" - ", GRAY) .. pbColor(text .. ": ", (done and GREEN) or GRAY)
		.. pbColor(count .. "/" .. goal, (done and GREEN) or (count > 0 and YELLOW) or RED);
end;
-------- </add>

-- Cherry's Kit: mark the wrappers above as ours, so Reload UI does not wrap them again.
pbInfo.MarkOurs(OnEnter_MinimapTimeIcon);
