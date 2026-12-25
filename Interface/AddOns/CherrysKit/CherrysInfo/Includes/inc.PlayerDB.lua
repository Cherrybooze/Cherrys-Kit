--[[
pbInfo - Includes/inc.PlayerDB.lua
	v0.51-fix
	by p.b. a.k.a. novayuna
	released under the Creative Commons License By-Nc-Sa: http://creativecommons.org/licenses/by-nc-sa/3.0/
]]
-- Cherry's Kit: Players[realm][name] = { mC, mL, sC, sL: classes and levels, title, guild, _time: when the search last
-- found them }. A known player keeps the same table, and at MAX_PLAYERS the list starts over.
local MAX_PLAYERS = 1000;

-- The table of one player, new for one not seen before.
function pbInfo.PlayerDB.Get(name)
	local db = pbInfo.PlayerDB;
	local players = db.Players[pbInfo.RealmName];
	if (type(players) ~= "table") then
		players, db.count = {}, 0;
		db.Players[pbInfo.RealmName] = players;
	end;
	if (type(players[name]) ~= "table") then
		if (not db.count) then
			db.count = 0;
			for _ in pairs(players) do db.count = db.count + 1; end;
		end;
		if (db.count >= MAX_PLAYERS) then
			players, db.count = {}, 0;
			db.Players[pbInfo.RealmName] = players;
		end;
		players[name], db.count = {}, db.count + 1;
	end;
	return players[name];
end;

-- The list saved last time. _time counts from the start of the game, so an old one says nothing now.
function pbInfo.PlayerDB.Load(saved)
	pbInfo.PlayerDB.Players = type(saved) == "table" and saved or {};
	pbInfo.PlayerDB.count = nil;
	for realm, players in pairs(pbInfo.PlayerDB.Players) do
		for name, player in pairs(type(players) == "table" and players or {}) do
			if (type(player) == "table" and player["mL"] and player["sL"]) then
				player["_time"], player["name"], player["zone"], player["channel"] = nil, nil, nil, nil;
			else
				players[name] = nil;
			end;
		end;
	end;
end;

-- What a unit under the mouse shows of itself.
function pbInfo.PlayerDB.Learn(name, mC, mL, sC, sL)
	if (pbIsEmpty(name) or not mL or not sL) then return; end;
	local player = pbInfo.PlayerDB.Get(name);
	player["mC"], player["mL"], player["sC"], player["sL"] = mC, mL, sC, sL;
end;

function pbInfo.PlayerDB.ParseGroupSearch()
	for i = 1, GetSearchGroupResult(-1) do
		local name, mC, mL, sC, sL, title, guild = GetSearchGroupResult(i);
		if (not pbIsEmpty(name)) then
			pbInfo.PlayerDB.Learn(name, mC, mL, sC, sL);
			local player = pbInfo.PlayerDB.Get(name);
			player["title"], player["guild"], player["_time"] = title, guild, GetTime();
		end;
	end;
	pbInfo.Tooltip.dirty = true; -- the tooltip may be waiting for a guild or title

	pbInfoPlayers = nil;
	if (pbInfoSettings["PLAYERINFOSAVEDATA"]) then
		pbInfoPlayers = pbInfo.PlayerDB.Players;
	end;
	return false;
end;