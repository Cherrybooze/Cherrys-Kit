--[[
pbInfo - Includes/inc.ChatLog.lua
	v0.51-fix
	by p.b. a.k.a. novayuna
	released under the Creative Commons License By-Nc-Sa: http://creativecommons.org/licenses/by-nc-sa/3.0/
]]
-- Cherry's Kit: what is said in the game's whisper and channel windows, kept until the game closes or the UI reloads.
--   Data[target]   the lines of one chat, oldest first: { writer, text, stamp }; stamp is nil while the time is unknown
--   Timer[id]      chat window id was just opened and gets its history in a moment: { when, window }
--   DB[id]         ["historyapplied"]: true while window id is open and shows new lines at once, false while it is closed
--                  or waits for its history

function pbInfo.ChatLog.GetTarget(this)
	local _, _, chatType, _, _, _, target = Chat_GetMsnInfo(this:GetID());
	if (chatType == 5) then -- private channel
		target = target..CRG_GetChannelName(this:GetID()); -- e.g. "Channel".."foo"
	end
	return target;
end;

local function logging()
	return type(pbInfoSettings) == "table" and pbInfoSettings["ENABLE"] ~= false and pbInfoSettings["CHATLOG"] and true or false;
end;

local function windowState(this)
	local id = this:GetID();
	if (type(pbInfo.ChatLog.DB[id]) ~= "table") then
		pbInfo.ChatLog.DB[id] = {};
	end;
	return pbInfo.ChatLog.DB[id], id;
end;

local function timeStamp()
	return pbDate("%Y-%m-%d " .. pbInfoSettings["TimeStampFormat"]);
end;

function pbInfo.ChatLog.Scripts.OnEvent(this, event, arg1, arg2)
	local target = type(arg2) == "string" and arg2:match("%[(.-)%]"); -- arg1: text, arg2: the other player's link
	if (not target) then return; end;
	if (event == "CHAT_MSG_WHISPER") then
		pbInfo.ChatLog.SaveMessage(target, target, arg1, true);
	elseif (event == "CHAT_MSG_WHISPER_INFORM") then
		pbInfo.ChatLog.SaveMessage(target, UnitName("player"), arg1, true);
	end;
end;

function pbInfo.ChatLog.Scripts.OnUpdate()
	local waiting = false;
	for id, entry in pairs(pbInfo.ChatLog.Timer) do
		if (GetTime() >= entry[1]) then
			pbInfo.ChatLog.Timer[id] = nil;
			pbInfo.ChatLog.ShowHistory(entry[2]);
		else
			waiting = true;
		end;
	end;
	if (not waiting) then
		pbInfoChatLogTimer:Hide(); -- hiding frames disables their OnUpdate :).
	end;
end;

-- fromEvent: the line came with the chat event. While whisper windows are on, the game hands the same line to the window
-- right after it, and that second copy is left out.
function pbInfo.ChatLog.SaveMessage(target, writer, text, fromEvent)
	if (pbIsEmpty(target) or pbIsEmpty(writer) or pbIsEmpty(text)) then return; end;
	local lines = pbInfo.ChatLog.Data[target];
	if (type(lines) ~= "table") then
		lines = {};
		pbInfo.ChatLog.Data[target] = lines;
	end;
	local last = lines[#lines];
	if (not fromEvent and last and last["fromEvent"] and last["text"] == text) then
		last["fromEvent"] = nil;
		return;
	end;
	lines[#lines + 1] = { ["writer"] = writer, ["text"] = text, ["stamp"] = timeStamp(), ["fromEvent"] = fromEvent };
	for _ = 1, #lines - ((tonumber(pbInfoSettings["ChatLogMaxLinesPerChat"]) or 99) + 1) do
		table.remove(lines, 1);
	end;
end;

-- Writes what was said before into a chat window that was just opened. One that was only made small still has its lines.
function pbInfo.ChatLog.ShowHistory(this)
	local lines = pbInfo.ChatLog.Data[pbInfo.ChatLog.GetTarget(this)] or {};
	windowState(this)["historyapplied"] = true;
	if (type(Chat_ClearAllMsg) == "function") then
		Chat_ClearAllMsg(this:GetID());
	end;
	for k, line in ipairs(lines) do
		pbInfo.ChatLog.AddMessage(this, line["stamp"], line["writer"], line["text"], (k < #lines));
	end;
end;

-- AddMessage to TalkFrame with formatting.
function pbInfo.ChatLog.AddMessage(this, stamp, writer, message, history)
	if (pbIsEmpty(this) or pbIsEmpty(writer) or pbIsEmpty(message)) then return; end;
	local header = writer ..":";
	if (stamp) then
		header = "[" .. stamp:lower() .. "] " .. header;
	end;
	local hr, hg, hb = 0x00, 0xDD, 0xFF; -- for header
	local mr, mg, mb = 0xFF, 0xFF, 0xFF; -- for message
	local alpha = 0xFF;
	if (writer == UnitName("player")) then
		hr, hg, hb = 0xDD, 0xFF, 0x00;
		if (this.info ~= nil) then -- user color setting; change message color
			mr, mg, mb = this.info.r, this.info.g, this.info.b;
		end;
	end;
	if (history) then
		alpha = 0xAA;
	end;
	CRF_MsnWnd_AddMessage(this, header, BSF_RGBA2number(hr, hg, hb, alpha));
	CRF_MsnWnd_AddMessage(this, message, BSF_RGBA2number(mr, mg, mb, alpha));
end;

-- hook for AddMessage and/or SaveMessage
pbInfo.Hooked.CRF_TalkFrame_AddMessage = pbInfo.Original("CRF_TalkFrame_AddMessage", CRF_TalkFrame_AddMessage);
function CRF_TalkFrame_AddMessage(this, who, msg)
	if (logging()) then
		local open = windowState(this)["historyapplied"];
		if (open == nil) then
			open = this:IsVisible(); -- already open when this addon was loaded
		end;
		if (open) then
			pbInfo.ChatLog.AddMessage(this, timeStamp(), who, msg);
		end;
		pbInfo.ChatLog.SaveMessage(pbInfo.ChatLog.GetTarget(this), who, msg);
		return;
	end;
	pbInfo.Hooked.CRF_TalkFrame_AddMessage(this, who, msg);
end;

-- hook for show history flag to false
pbInfo.Hooked.CRF_MsnWnd_OnHide = pbInfo.Original("CRF_MsnWnd_OnHide", CRF_MsnWnd_OnHide);
function CRF_MsnWnd_OnHide(this)
	local state, id = windowState(this);
	state["historyapplied"] = false;
	pbInfo.ChatLog.Timer[id] = nil;
	return pbInfo.Hooked.CRF_MsnWnd_OnHide(this);
end;

-- hook for show history
pbInfo.Hooked.CRF_MsnWnd_OnShow = pbInfo.Original("CRF_MsnWnd_OnShow", CRF_MsnWnd_OnShow);
function CRF_MsnWnd_OnShow(this)
	pbInfo.Hooked.CRF_MsnWnd_OnShow(this);
	local state, id = windowState(this);
	local target = pbInfo.ChatLog.GetTarget(this);
	if (logging() and target and pbInfo.ChatLog.Data[target]) then
		state["historyapplied"] = false;
		pbInfo.ChatLog.Timer[id] = { GetTime() + 0.2, this }; -- once the game has set the window up
		pbInfoChatLogTimer:Show();
	else
		state["historyapplied"] = true;
	end;
end;

-- Cherry's Kit: mark the wrappers above as ours, so Reload UI does not wrap them again.
pbInfo.MarkOurs(CRF_TalkFrame_AddMessage);
pbInfo.MarkOurs(CRF_MsnWnd_OnHide);
pbInfo.MarkOurs(CRF_MsnWnd_OnShow);
