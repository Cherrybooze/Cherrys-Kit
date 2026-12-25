--[[
pbInfo - Libs/lib.pbTools.lua
	v0.51-fix
	by p.b. a.k.a. novayuna
	released under the Creative Commons License By-Nc-Sa: http://creativecommons.org/licenses/by-nc-sa/3.0/
]]
do
	--[[
	pbLoadFile
		param: 	string 	filename
		return: 	true
			or	false, error
	]]
	function pbLoadFile(filename)
		local func, err = loadfile(filename);
		if (err) then
			return false, err;
		end;
		dofile(filename);
		return true;
	end;
	--[[
	pbColor
		param:	string 	text
				string 	color
				string 	alpha
		return: 	string
	]]
	function pbColor(text, color, alpha)
		if (alpha == nil or alpha == "") then
			alpha = "FF";
		end;
		if (color == nil or color == "") then
			color = "FFFFFF";
		end;
		return "|c" .. alpha .. color .. text .. "|r";
	end;
	--[[
	pbIsEmpty
		param: 	string 	str
		return: 	boolean
	]]
	function pbIsEmpty(str, zero)
		if (type(str) == "nil" or str == "" or (zero == true and str == 0)) then
			return true;
		end;
		return false;
	end;
	--[[
	pbDate
		Cherry's Kit: the time as os.date would write it. The game gives addons no clock, so this is the kit's
		(CherrysClock), which knows the time once Global Bank's helper has written it down.
		param: 	string 	format 	(%H %I %M %S %p %Y %m %d)
		return: 	string
			or	nil 	while the time is unknown
	]]
	function pbDate(format)
		local hour, minute, second;
		if (type(CherrysClock) == "table" and type(CherrysClock.Time) == "function") then
			hour, minute, second = CherrysClock.Time();
		end;
		if (not hour) then
			return nil;
		end;
		local year, month, day = CherrysClock.Date();
		local parts = {H = hour, I = (hour + 11) % 12 + 1, M = minute, S = second, Y = year, m = month, d = day};
		return (string.gsub(format, "%%(%a)", function(key)
			if (key == "p") then
				return (hour < 12 and "AM") or "PM";
			end;
			return parts[key] and string.format("%02d", parts[key]);
		end));
	end;
	--[[
	pbCleanUpUnitNamePlayer
		param: 	string 	str
		return: 	string
	]]
	function pbCleanUpUnitNamePlayer(str)
		local name = str;
		local dash = string.find(name, "-", 1, true);
		if (dash) then
			name = string.sub(name, dash + 1);
		end;
		return name;
	end;
	--[[
	pbAddThousandsSeparator
		param: 	string 	str
		return: 	string
	]]
	function pbAddThousandsSeparator(str)
		local formatted, k = str, nil;
		while true do
			formatted, k = string.gsub(formatted, "^(-?%d+)(%d%d%d)", '%1' .. pbInfoSettings["ThousandsSeparatorFormat"] .. '%2');
			if (k == 0) then
				break;
			end;
		end;
		return formatted;
	end;
end;