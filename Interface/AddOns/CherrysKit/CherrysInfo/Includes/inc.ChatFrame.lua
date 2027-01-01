--[[
pbInfo - Includes/inc.ChatFrame.lua
	v0.51-fix
	by p.b. a.k.a. novayuna
	released under the Creative Commons License By-Nc-Sa: http://creativecommons.org/licenses/by-nc-sa/3.0/-
]]
-- Cherry's Kit: "[12:34:56] " for lines printed now, made once per second. nil while the time is unknown (pbDate).
local stamp, stampSecond, stampFormat;
function pbInfo.ChatFrame.TimeStamp()
	local utc = type(CherrysClock) == "table" and type(CherrysClock.UTC) == "function" and CherrysClock.UTC();
	if (not utc) then
		return nil;
	end;
	local second, format = math.floor(utc), pbInfoSettings["TimeStampFormat"];
	if (second ~= stampSecond or format ~= stampFormat) then
		stampSecond, stampFormat = second, format;
		stamp = pbDate("[|cffffffff" .. string.gsub(format, ":", "|r:|cffffffff") .. "|r] ");
		stamp = stamp and stamp:lower();
	end;
	return stamp;
end;

-- Cherry's Kit: what pbInfo does to a chat line, without printing it. Returns the line to print, or nil when a
-- filter hides it. Cherry's Chat calls this for the lines it draws itself, which never reach the game's AddMessage.
function pbInfo.ChatFrame.Filter(this, message)
-- Info: maybe use AskPlayerInfo() for player information
	if (pbInfoSettings["ENABLE"] == false) then
		return message;
	end;
	if (not pbIsEmpty(message) and type(message) ~= "nil") then
		message = tostring(message);
		if (pbInfoSettings["CHATFRAMEHIDEXPTP"] and
			(message:match(pbInfo.ChatFrame.XPTP[1]) ~= nil or
			 message:match(pbInfo.ChatFrame.XPTP[2]) ~= nil)) then
			return;
		end;
		if (pbInfoSettings["CHATFRAMEHIDEXPTPDEBT"] and
			(message:match(pbInfo.ChatFrame.XPTPDebt[1]) ~= nil or
			 message:match(pbInfo.ChatFrame.XPTPDebt[2]) ~= nil)) then
			return;
		end;
		if (pbInfoSettings["CHATFRAMEHIDEPROGRESS"]) then
			local ctype = message:match(pbInfo.ChatFrame.Progress[1]); -- match craftItemType
			if (ctype) then
				if (pbInfoSettings["CHATFRAMEHIDEPROGRESSGATHER"]) then
					local i = 1;
					-- suppress 21:Mining, 22:Woodcutting, 23:Herbalism progress message
					local _cid, _ctype = GetCraftItemType(i); -- return nil while loading
					while ((type(_cid) == "number") and (type(_ctype) == "string")) do
						if (21 <= _cid and _cid <= 23) then
							if (ctype:match(_ctype)) then
								return;
							end;
						end;
						i = i + 1;
						_cid, _ctype = GetCraftItemType(i);
					end;
				else
					return; -- hide all progress messages
				end;
			end;
		end;
		if (pbInfoSettings["CHATFRAMEFILTERTITLES"]) then
			-- first gsub() remove chat titles with chat hyperlink, you can tweak it.
			-- second gsub() clean up spaces if exist.
			message = message:gsub("^(|Hchat:.-|h).-|h", ""):gsub("^%s+", "");
		end;
		if (pbInfoSettings["CHATFRAMESHOWPLAYERINFO"]) then
			local main, sub = "|cffffffff--|r", "|cffffffff--|r";
			local name = message:match("|Hplayer:.-|h%[(.-)%]|h");
			if (not pbIsEmpty(name)) then
				if (type(pbInfo.PlayerDB.Players[pbInfo.RealmName][name]) == "table") then
					local player = pbInfo.PlayerDB.Players[pbInfo.RealmName][name];
					local mColor = (type(pbInfo.Classes[player.mC]) == "table" and pbInfo.Classes[player.mC]["color"]) or "";
					main = pbColor((player.mL < 10 and "0" .. player.mL) or player.mL, mColor);
					if (player.sL > 0 and player.sC ~= "") then
						local sColor = (type(pbInfo.Classes[player.sC]) == "table" and pbInfo.Classes[player.sC]["color"]) or "";
						sub = pbColor((player.sL < 10 and "0" .. player.sL) or player.sL, sColor);
					end;
					message = "[" .. main .. "/" .. sub .. "] " .. message;
				end;
			end;
		end;
		-- Cherry's Kit: a blank line gets no time (Cherry's Chat pushes blank lines into the game's window).
		if (pbInfoSettings["TIMESTAMP"]
			and message:find("%S")
			and not (pbInfoSettings["TIMESTAMPNOTINCOMBATLOG"]
				and this:GetID() == 2
			)
		) then
			message = (pbInfo.ChatFrame.TimeStamp() or "") .. message;
		end;
		return message;
	end;
end;

function pbInfo.ChatFrame.AddMessage(this, message, r, g, b)
	message = pbInfo.ChatFrame.Filter(this, message);
	if (message ~= nil) then
		this:pbInfoChatFrame_OriginalAddMessage(message, r, g, b);
	end;
end;

function pbInfo.ChatFrame.Scripts.OnLoad()
	-- thx to Alleris for the idea!
	-- thx to Kathanis for the fix!
	local newOptions = {{"EMOTE", "Emote"},{"GM", "GM"},{"RAID", "Raid"},{"YELL", "World"},{"LOOT", "Loot"}};
	if (#DEFAULT_CHAT_CHANNEL == 7) then
		for i = 1, #newOptions, 1  do
			DEFAULT_CHAT_CHANNEL[#DEFAULT_CHAT_CHANNEL + 1] = newOptions[i][1];
			_G["MESSAGE_" .. newOptions[i][1]] = newOptions[i][2];
		end;
	end;
end;

ITEM_QUALITY0_DESC = "White";
UnitPopupButtons["ITEM_QUALITY0_DESC"] = { text = ITEM_QUALITY0_DESC };
UnitPopupMenus["LOOT_THRESHOLD"][0] = "ITEM_QUALITY0_DESC";

pbInfo.Hooked.ChatFrame_OnEvent = pbInfo.Original("ChatFrame_OnEvent", ChatFrame_OnEvent);
function ChatFrame_OnEvent(this, event)
	if (not this.pbInfoChatFrame_OriginalAddMessage) then
		this.pbInfoChatFrame_OriginalAddMessage = this.AddMessage;
		this.AddMessage = pbInfo.ChatFrame.AddMessage;
	end;
	pbInfo.Hooked.ChatFrame_OnEvent(this, event);
end;

-- Cherry's Kit: mark the wrappers above as ours, so Reload UI does not wrap them again.
pbInfo.MarkOurs(ChatFrame_OnEvent);
