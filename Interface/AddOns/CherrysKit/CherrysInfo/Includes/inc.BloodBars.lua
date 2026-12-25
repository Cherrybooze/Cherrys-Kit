--[[
pbInfo - Includes/inc.BloodBars.lua
	v0.55-fix
	by p.b. a.k.a. novayuna
	released under the Creative Commons License By-Nc-Sa: http://creativecommons.org/licenses/by-nc-sa/3.0/
]]
-- Cherry's Kit: the health numbers on the bars over units' heads. The game writes a bar's name, level, number and colour
-- again in every frame after all addons have run, so nothing an addon writes into them is ever seen. Each bar gets a
-- label of its own instead, in the place of the game's number, which is hidden as long as ours is there.
local BARS = 40; -- the game takes the highest free one first
local FONT, FONT_SIZE = "Fonts/DFHEIMDU.TTF", 11;
local WHITE = {1, 1, 1};
local bars = {}; -- [number] = a bar's frames and what was last read from it, or false when the game has no such bar
local colors = {}; -- [percent] = its colour, from red to green
pbInfo.BloodBars.Timer = 0;

local function findBar(id)
	local name = "OBloodBar" .. id;
	local bar = {
		["id"]		= id,
		["frame"]	= _G[name],
		["title"]	= _G[name .. "Title"],		-- the unit's name; below it guild and title, if the game shows them
		["fill"]	= _G[name .. "Bar"],		-- its value is the health in percent
		["level"]	= _G[name .. "BarLevel"],
		["value"]	= _G[name .. "BarValue"]	-- the game's number: the health in percent
	};
	return bar["frame"] and bar["title"] and bar["fill"] and bar["level"] and bar["value"] and bar or false;
end;

local function makeLabel(bar)
	local label = CreateUIComponent("FontString", "pbInfoBloodBarText" .. bar["id"], bar["fill"]:GetName());
	if (not label or label:SetFont(FONT, FONT_SIZE, "NORMAL", "NORMAL") == false) then
		return false; -- the game's number stays
	end;
	bar["fill"]:SetLayers(4, label);
	label:SetSize(140, 16);
	label:ClearAllAnchors();
	label:SetAnchor("CENTER", "CENTER", bar["value"]:GetName(), 0, 0);
	bar["valueShown"] = bar["value"]:IsVisible();
	return label;
end;

-- Shows text on a bar, or the game's own number again when there is none.
local function setText(bar, text, color)
	if (text and bar["label"] == nil) then
		bar["label"] = makeLabel(bar);
	end;
	if (not bar["label"]) then
		return;
	elseif (text) then
		bar["label"]:SetText(text);
		bar["label"]:SetColor(color[1], color[2], color[3]);
		bar["label"]:Show();
		bar["value"]:Hide();
	else
		bar["label"]:Hide();
		if (bar["valueShown"]) then bar["value"]:Show(); end;
	end;
end;

local function short(number)
	if (number >= 1000000) then
		return string.format("%.2fM", number / 1000000);
	elseif (number >= 100000) then
		return string.format("%dk", number / 1000);
	end;
	return tostring(number);
end;

local function colorOf(percent)
	if (not colors[percent]) then
		colors[percent] = {HSBtoRGB(math.ceil((percent / 100) * 127.5), 100, 100)};
	end;
	return colors[percent];
end;

local function update(bar, numbers, fade)
	local title, percent = bar["title"]:GetText(), bar["fill"]:GetValue();
	if (title ~= bar["titleWas"]) then
		bar["titleWas"], bar["name"] = title, string.match(title or "", "^[^\n]*");
	end;
	local mob = numbers and pbInfo.MobDB.Mobs[bar["name"]];
	mob = mob and mob[tonumber(bar["level"]:GetText())];
	local maximum = mob and mob["healthpoints"] or nil; -- known once a unit of that name and level was seen unhurt
	if (percent == bar["percent"] and maximum == bar["maximum"] and fade == bar["fade"]) then
		return;
	end;
	bar["percent"], bar["maximum"], bar["fade"] = percent, maximum, fade;
	local text;
	if (maximum) then
		text = short(math.ceil(maximum * percent / 100)) .. " / " .. short(maximum);
	elseif (fade) then
		text = percent .. "%";
	end;
	setText(bar, text, (fade and colorOf(percent)) or WHITE);
end;

function pbInfo.BloodBars.Scripts.OnUpdate()
	local currentTime = GetTime();
	if (currentTime < (pbInfo.BloodBars.Timer + pbInfoSettings["BloodBarsDelay"])) then
		return;
	end;
	pbInfo.BloodBars.Timer = currentTime;
	local numbers, fade = pbInfoSettings["MODIFYBLOODBARS"] == true, pbInfoSettings["BLOODBARSCOLORFADE"] == true;
	for id = 1, BARS do
		if (bars[id] == nil) then
			bars[id] = findBar(id);
		end;
		if (bars[id] and bars[id]["frame"]:IsVisible()) then
			update(bars[id], numbers, fade);
		end;
	end;
end;

function pbInfo.BloodBars.Scripts.OnLoad()
	if (pbInfoSettings["ENABLE"] ~= false and (pbInfoSettings["MODIFYBLOODBARS"] or pbInfoSettings["BLOODBARSCOLORFADE"])) then
		pbInfoBloodBarsTimer:Show();
	else
		pbInfoBloodBarsTimer:Hide();
		for id = 1, BARS do
			if (bars[id]) then
				bars[id]["percent"] = nil; -- to be written again when this is switched back on
				setText(bars[id], nil);
			end;
		end;
	end;
end;
