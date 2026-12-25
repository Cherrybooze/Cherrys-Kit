-- Cherry's KittyCombo, based on KittyCombo (C) 2012-2013 Miranda
-- ComboManager:check(): walks a kitty top to bottom and returns the first command
-- that can fire. Also the constructor, which reads skills and buffs lazily, the
-- "Press early" rows (pressEarlyWindow / pressEarlyGate), the imaginary
-- cooldowns rows can have (Kitty.ImaginaryCooldown) and the priority override
-- rows that go before all others (tryOverride).
--------------------------------------------------------------------------------
-- Namespace
if(_G and not _G.Kitty) then
	_G.Kitty = {};
end

--------------------------------------------------------------------------------
Kitty.ComboManager.debugSkillList = {};
-- A row runs a kitty that was deleted or renamed: the row is skipped, and chat says so at most every 30 s.
Kitty.ComboManager.missingProc = function(self, name)
	local now = Kitty.getTime and Kitty.getTime() or 0;
	local last = Kitty.ComboManager.missingProcTime;
	if(last == nil or Kitty.ComboManager.missingProcName ~= name or now - last >= 30) then
		Kitty.ComboManager.missingProcName, Kitty.ComboManager.missingProcTime = name, now;
		Kitty.sendMessage("KittyCombo: a row runs the kitty \"" .. tostring(name) .. "\", which doesn't exist. The row is skipped.", "DEFAULT", 1, 0.6, 0.2);
	end
end;
Kitty.ComboManager.check = function(self, targetList, path)
    path = path or {};
    if(path[targetList]) then
        local now = Kitty.getTime and Kitty.getTime() or 0;
        if(not Kitty.ComboManager.cycleWarning or now - Kitty.ComboManager.cycleWarning >= 5) then
            Kitty.ComboManager.cycleWarning = now;
            Kitty.sendMessage("KittyCombo: cyclic proc skipped: " .. tostring(targetList.info and targetList.info.name or "unknown"), "DEFAULT", 1, 0, 0);
        end
        return nil;
    end
    path[targetList] = true;
    local function walk()
	-- Priority override rows go first, in their own order, whatever is above
	-- them (see ComboManager.tryOverride)
	for _, command in ipairs(targetList) do
		if(command.override == true and command.enable ~= false and Kitty.ComboManager.isOverride(command)) then
			local commandType, commandName = self:tryOverride(command);
			if(commandType ~= nil) then
				return commandType, commandName, nil;
			end
		end
	end
	-- Skill check
	-- Each command, in priority order
	for _, command in ipairs(targetList) do
		-- Enabled commands (override rows had their turn above)
		if(command.enable ~= false and not Kitty.ComboManager.isOverride(command)) then	-- nil counts as enabled
			local result = false;
			-- A "Press early" row: its own ready window, and the cooldown the client shows
			local early, remaining = nil, nil;
			-- A row with an imaginary cooldown that has not run out is skipped
			-- before anything else is read
			local imaginary = Kitty.ComboManager.imaginaryCooldownSeconds(command);

			if(imaginary ~= nil and not self:imaginaryCooldownReady(command, imaginary)) then
				result = false;
			elseif(command.commandType == "skill" or command.commandType == "suitskill") then
				-- Can the skill be cast? A press uses the execution tolerance (or the
				-- row's "Press early" seconds) instead of an early wider window, so
				-- candidates that are not close enough to ready fall through.
				early = Kitty.ComboManager.pressEarlyWindow(command);
				result, remaining = self.skillManager:canCast(command.commandName, early or Kitty.SkillManager.EXECUTION_TOLERANCE);
				-- Debug.
				if(Kitty.ComboManager.debugSkillList[command.commandName] == true) then
					Kitty.print("canCast Result:[" .. tostring(result) .. "], Command:[" .. tostring(command.commandName) .. "]");
				end
			elseif(command.commandType == "action") then
				-- Can the action slot be used right now? Dispatch additionally
				-- requires the slot to hold a usable action; see SlotManager.
				result = self.slotManager:canDispatch(command.commandName);
				-- Debug.
				if(Kitty.ComboManager.debugSkillList[command.commandName] == true) then
					Kitty.print("canDispatch Result:[" .. tostring(result) .. "], Command:[" .. tostring(command.commandName) .. "]");
				end
			elseif(command.commandType == "changemode") then
				-- Ready unless the mode is already on by itself, or a kitty switched
				-- modes less than ModeUI.SWITCH_HOLD seconds ago
				local modeUI = Kitty.ModeUI;
				result = modeUI and type(modeUI.set) == "function"
					and modeUI.validModeName(command.commandName)
					and not modeUI.switchHeld(self) and modeUI.wouldChange(command.commandName, self);
			elseif(command.commandType == "extra") then
				-- Can the extra action be used?
				local extraActionIndex = tonumber(command.commandName);
				if(extraActionIndex == nil) then
					-- By skill name
					local extraActionManager = Kitty.ExtraActionManager();
					result = extraActionManager:canUse(command.commandName);
				else
					-- By index
					result = Kitty.ExtraActionManager.canUseByIndex(extraActionIndex);
				end
			elseif(command.commandType == "macro") then
				-- Macro
				result = self.macroManager:canExecute(command.commandName);
				if(result) then
					-- Cooldown check
					result = self.cooldownManager:canCast(command.commandName);
				end
			elseif(command.commandType == "emote") then
				-- Emote
				local emotionManager = Kitty.EmotionManager();
				result = emotionManager:canEmote(command.commandName);
				if(result) then
					-- Cooldown check
					result = self.cooldownManager:canCast(command.commandName);
				end
			elseif(command.commandType == "proc") then
				-- Proc (another command list)
				local commandLists = self:findProc(command.commandName);
				if(#commandLists > 0) then
					-- Check the command's conditions
					result = self:checkCondition(command);
					if(result) then
						local commandType, commandName = self:check(commandLists[1], path);	-- Recursive call
						if(commandType ~= nil) then
							-- The proc row fired too (a waiting "hold" is not a fire)
							if(imaginary ~= nil and commandType ~= "hold") then
								self:imaginaryCooldownFired(command, imaginary);
							end
							if(Kitty.isDebugFlag) then
								Kitty.debugPrint("Check result. CommandType:[" .. commandType .. "], CommandName:[" .. commandName .. "], ProcName:[" .. command.commandName .. "]");
							end
							return commandType, commandName, command.commandName;
						else
							-- Nothing in the proc is ready
							result = false;
						end
					end
				else
					self:missingProc(command.commandName);
				end
			elseif(command.commandType == "break") then
				-- Stop here (break)
				result = true;
			elseif(command.commandType == "debug") then
				-- Debug message
				result = true;
			else
--				error("Invalid CommandType:[" .. tostring(command.commandType) .. "]");
			end

			if(result) then
				-- Check the command's conditions
				result = self:checkCondition(command);
			end

			if(result) then
				-- A "Press early" row whose skill is this close waits for it: a press
				-- too soon to send it again sends nothing rather than a lower row.
				if(early ~= nil and not self:pressEarlyGate(command.commandName, remaining, early)) then
					if(Kitty.isDebugFlag) then
						Kitty.debugPrint("Check result. CommandType:[hold], CommandName:[" .. command.commandName .. "]");
					end
					return "hold", command.commandName, nil;
				end
				if(imaginary ~= nil) then
					self:imaginaryCooldownFired(command, imaginary);
				end
				if(Kitty.isDebugFlag) then
					Kitty.debugPrint("Check result. CommandType:[" .. command.commandType .. "], CommandName:[" .. command.commandName .. "]");
				end
				return command.commandType, command.commandName, nil;
			end
		end
	end

	-- Debug.
	if(Kitty.isDebugFlag) then
		Kitty.debugPrint("SelectedCommand:[nil], CommandName:[" .. tostring(targetList.info and targetList.info.name) .. "]");
	end
	return nil;
    end
    local commandType, commandName, procName = walk();
    path[targetList] = nil;
    return commandType, commandName, procName;
end;
-- Command lists used by "proc" commands, looked up once per key press
Kitty.ComboManager.findProc = function(self, name)
	local found = self.procCache[name];
	if(found == nil) then
		found = Kitty.ComboManager.selectCommandListByName({name});
		self.procCache[name] = found;
	end
	return found;
end;
-- Check a command's conditions
Kitty.ComboManager.checkCondition = function(self, command)
	local result = true;

	-- Each condition
	for _, condition in ipairs(command) do
		-- Run the condition
		local func = self[condition.conditionType];
		assert(func, "Error: Function:[" .. tostring(condition.conditionType) .. "] is nothing.");
		local ok, value = pcall(func, self, Kitty.ComboManager.getArgument(condition));
		if(ok) then
			result = value;
		else
			Kitty.sendMessage(value, "DEFAULT", 1, 0, 0);
			result = nil;
		end

		-- Debug.
		if(Kitty.ComboManager.debugSkillList[command.commandName] == true) then
			Kitty.print("checkCondition Result:[" .. tostring(result) .. "], Command:[" .. tostring(command.commandName) .. "], ConditionType:[" .. tostring(condition.conditionType) .. "]", Kitty.ComboManager.getArgument(condition));
		end

		if(result ~= true) then
			break;
		end
	end
	return result;
end;

--------------------------------------------------------------------------------
-- "Press early" rows (condition pressEarly, value = seconds)
-- The server counts cooldowns in whole seconds and lowers them on each
-- character's own one-second tick, while the client starts its countdown only
-- when the cast report arrives. So the game often takes a skill again while
-- its icon still shows a few tenths of a second. A press-early row may fire up
-- to its seconds before the client shows the skill ready, and while the skill
-- is that close the kitty waits for it instead of casting a lower row, whose
-- global cooldown would push the skill back.
-- The client stops sending casts for about a second once five requests went
-- out without a finished spell (CGameMain::SetBeginSpell), so the skill is sent
-- at most every PRESS_EARLY_GAP seconds (window / PRESS_EARLY_SENDS when that
-- is longer) and at most PRESS_EARLY_SENDS times before it shows ready.
Kitty.ComboManager.PRESS_EARLY_DEFAULT = 0.75;	-- when the value is blank
Kitty.ComboManager.PRESS_EARLY_MAX = 2;
Kitty.ComboManager.PRESS_EARLY_GAP = 0.15;
Kitty.ComboManager.PRESS_EARLY_SENDS = 4;
-- skill name -> {sent = last send, early = early sends in this cooldown, remaining = cooldown last seen, seen = when}
Kitty.ComboManager.pressEarlyState = Kitty.ComboManager.pressEarlyState or {};
-- Seconds from a "Press early" value: blank or unreadable = the default, 0 to PRESS_EARLY_MAX
Kitty.ComboManager.pressEarlySeconds = function(value)
	local seconds = tonumber(value);
	if(seconds == nil and type(value) == "string") then
		seconds = tonumber((string.gsub(value, ",", ".")));	-- 0,75
	end
	if(seconds == nil) then
		return Kitty.ComboManager.PRESS_EARLY_DEFAULT;
	end
	return math.min(math.max(seconds, 0), Kitty.ComboManager.PRESS_EARLY_MAX);
end;
-- The row's own ready window, or nil when the row has no "Press early" condition
Kitty.ComboManager.pressEarlyWindow = function(command)
	for _, condition in ipairs(command) do
		if(condition.conditionType == "pressEarly") then
			return Kitty.ComboManager.pressEarlySeconds(condition.value);
		end
	end
	return nil;
end;
-- May this press send a press-early row's skill? remaining: the cooldown the
-- client shows (0 or less once it shows ready). Prediction replaces this.
Kitty.ComboManager.pressEarlyGate = function(self, skillName, remaining, window)
	local now = Kitty.getTime();
	local state = Kitty.ComboManager.pressEarlyState[skillName];
	if(state == nil) then
		state = {sent = -100, early = 0, remaining = 0, seen = -100};
		Kitty.ComboManager.pressEarlyState[skillName] = state;
	end
	remaining = tonumber(remaining) or 0;
	-- The cooldown went up again (the skill went off), or the row was not
	-- reached for a while: count again
	if(remaining > state.remaining + 0.05 or now - state.seen > window + 1) then
		state.early = 0;
	end
	state.remaining = remaining;
	state.seen = now;
	if(now - state.sent < math.max(Kitty.ComboManager.PRESS_EARLY_GAP, window / Kitty.ComboManager.PRESS_EARLY_SENDS)) then
		return false;
	end
	if(remaining > 0) then
		if(state.early >= Kitty.ComboManager.PRESS_EARLY_SENDS) then
			return false;
		end
		state.early = state.early + 1;
	end
	state.sent = now;
	return true;
end;

--------------------------------------------------------------------------------
-- Imaginary cooldowns (condition imaginaryCooldown, value = seconds)
-- A cooldown Kitty keeps itself, apart from the game's: a row with one fires
-- at most once every N seconds, counted from when Kitty fired it. A row can
-- only fire on a key press, so it fires on the first press at or after each
-- mark. A fire up to CATCH_UP late (and at most half of N) keeps the marks
-- N apart, so while the presses keep coming the row fires exactly once every
-- N seconds on average instead of drifting later by each wait for a press.
-- A later fire (no presses, or the row's other conditions failed for a while)
-- starts the marks again from that fire. Kitty.Predict reads the marks but
-- never moves them. Other addons can keep their own by any key (a string):
--   Kitty.ImaginaryCooldown.ready(key, seconds[, now])  -> may it fire now?
--   Kitty.ImaginaryCooldown.fired(key, seconds[, now])  it fired: start the wait
--   Kitty.ImaginaryCooldown.remaining(key, seconds[, now]) -> seconds left
--   Kitty.ImaginaryCooldown.reset(key)                  forget it
--   Kitty.ImaginaryCooldown.seconds(value)              seconds from a typed value
-- Kitty rows are keyed by their command table (weak keys: a kitty saved in
-- the editor is a new copy and starts again).
Kitty.ImaginaryCooldown = Kitty.ImaginaryCooldown or {};
Kitty.ImaginaryCooldown.DEFAULT = 1;	-- when the value is blank or unreadable
Kitty.ImaginaryCooldown.MIN = 0.1;
Kitty.ImaginaryCooldown.MAX = 3600;
Kitty.ImaginaryCooldown.CATCH_UP = 0.25;
-- A press this close before a mark counts as on it (rounding of GetTime)
Kitty.ImaginaryCooldown.EPSILON = 0.001;
-- key -> {mark = the time the last fire counts from, at = when it really fired}
Kitty.ImaginaryCooldown.state = Kitty.ImaginaryCooldown.state or setmetatable({}, {__mode = "k"});
Kitty.ImaginaryCooldown.now = function()
	if(Kitty.getTime) then
		return Kitty.getTime();
	end
	return GetTime();
end;
-- Seconds from a typed value: blank or unreadable = DEFAULT, then MIN to MAX
Kitty.ImaginaryCooldown.seconds = function(value)
	local seconds = tonumber(value);
	if(seconds == nil and type(value) == "string") then
		seconds = tonumber((string.gsub(value, ",", ".")));	-- 0,5
	end
	if(seconds == nil) then
		return Kitty.ImaginaryCooldown.DEFAULT;
	end
	return math.min(math.max(seconds, Kitty.ImaginaryCooldown.MIN), Kitty.ImaginaryCooldown.MAX);
end;
Kitty.ImaginaryCooldown.remaining = function(key, seconds, now)
	local state = Kitty.ImaginaryCooldown.state[key];
	if(state == nil) then
		return 0;
	end
	now = now or Kitty.ImaginaryCooldown.now();
	seconds = tonumber(seconds) or Kitty.ImaginaryCooldown.DEFAULT;
	return math.max(state.mark + seconds - now, 0);
end;
Kitty.ImaginaryCooldown.ready = function(key, seconds, now)
	local state = Kitty.ImaginaryCooldown.state[key];
	if(state == nil) then
		return true;
	end
	now = now or Kitty.ImaginaryCooldown.now();
	seconds = tonumber(seconds) or Kitty.ImaginaryCooldown.DEFAULT;
	return now >= state.mark + seconds - Kitty.ImaginaryCooldown.EPSILON;
end;
Kitty.ImaginaryCooldown.fired = function(key, seconds, now)
	if(key == nil) then
		return;
	end
	now = now or Kitty.ImaginaryCooldown.now();
	seconds = tonumber(seconds) or Kitty.ImaginaryCooldown.DEFAULT;
	local state = Kitty.ImaginaryCooldown.state[key];
	if(state == nil) then
		state = {};
		Kitty.ImaginaryCooldown.state[key] = state;
		state.mark = now;
	else
		local due = state.mark + seconds;
		local late = now - due;
		if(late >= -Kitty.ImaginaryCooldown.EPSILON and late <= math.min(Kitty.ImaginaryCooldown.CATCH_UP, seconds * 0.5)) then
			state.mark = due;	-- on time: keep the marks N apart
		else
			state.mark = now;	-- long after the mark (or before it): count from now
		end
	end
	state.at = now;
end;
Kitty.ImaginaryCooldown.reset = function(key)
	if(key ~= nil) then
		Kitty.ImaginaryCooldown.state[key] = nil;
	end
end;
-- The row's imaginary cooldown in seconds, or nil when it has none
Kitty.ComboManager.imaginaryCooldownSeconds = function(command)
	for _, condition in ipairs(command) do
		if(type(condition) == "table" and condition.conditionType == "imaginaryCooldown") then
			return Kitty.ImaginaryCooldown.seconds(condition.value);
		end
	end
	return nil;
end;
-- Instance methods, so prediction can read the marks without moving them
Kitty.ComboManager.imaginaryCooldownReady = function(self, command, seconds)
	return Kitty.ImaginaryCooldown.ready(command, seconds);
end;
Kitty.ComboManager.imaginaryCooldownFired = function(self, command, seconds)
	Kitty.ImaginaryCooldown.fired(command, seconds);
end;

--------------------------------------------------------------------------------
-- Priority override rows (row type "override" in the kitty editor: a skill or
-- suit skill row saved with override = true)
-- Checked before every other row of their kitty, whatever their place in it,
-- and fired on their imaginary cooldown (blank or no condition = 1 s) instead
-- of the cooldown the client shows, which lags the game by up to its
-- one-second beat plus the ping: "Charged Chop every second" goes out on the
-- first press after each mark. The skill must be in the skill book and
-- usable now; range, rage or mana and the game's cooldown count only through
-- the row's own conditions ("Skill in range", "Skill is ready"). Inside a
-- proc kitty they go first in that kitty. Older versions read the row as a
-- plain skill row.
-- The game refuses a cast while the skill's own cooldown (lowered only on
-- each character's one-second beat) or another skill's global cooldown runs,
-- and drops one that comes in while a spell is going off. So after a fire the
-- row waits for the game to take the skill (its cooldown goes up on the
-- client, or a cast starts): for up to OVERRIDE_HOLD seconds (one beat; the
-- period when that is shorter) it sends the skill again every quarter of that
-- (at least OVERRIDE_GAP apart), OVERRIDE_SENDS times in all (the client stops
-- sending for a second after five sends without an answer), and the rows
-- below wait meanwhile. The marks stay where the first send put them. A skill
-- whose cooldown the client never showed is sent once, and so is the next
-- turn after one the game did not take (out of range, say), until the client
-- shows the skill's cooldown going up again: a skill the game keeps refusing
-- does not hold the kitty.
Kitty.ComboManager.OVERRIDE_GAP = 0.15;
Kitty.ComboManager.OVERRIDE_SENDS = 4;
Kitty.ComboManager.OVERRIDE_HOLD = 1;
-- command -> {first = first send of this turn, sent = last send, sends = sends
-- this turn, seen = cooldown last seen, waiting = the game has not shown that
-- it took the skill yet, shows = the client has shown a cooldown for it,
-- missed = the last turn ended without the game taking it}
Kitty.ComboManager.overrideState = Kitty.ComboManager.overrideState or setmetatable({}, {__mode = "k"});
Kitty.ComboManager.isOverride = function(command)
	return command.override == true and (command.commandType == "skill" or command.commandType == "suitskill");
end;
-- The override row's command type and skill when it fires on this press,
-- "hold" while the rows below wait for the game to take its last send, or nil
Kitty.ComboManager.tryOverride = function(self, command)
	local skillName = command.commandName;
	if(type(skillName) ~= "string" or skillName == "") then
		return nil;
	end
	local seconds = Kitty.ComboManager.imaginaryCooldownSeconds(command) or Kitty.ImaginaryCooldown.DEFAULT;
	local debug = (Kitty.ComboManager.debugSkillList[skillName] == true);
	if(not self.skillManager:isAvailable(skillName)) then
		if(debug) then
			Kitty.print("override: not in the skill book or not usable, Command:[" .. skillName .. "]");
		end
		return nil;
	end
	local detail = self.skillManager.skillTable[skillName];
	local remaining = tonumber(detail and detail.remaining) or 0;
	-- The last send of this turn has not been taken yet: send again, or wait
	local wait = self:overrideWait(command, remaining, seconds);
	if(wait ~= nil) then
		if(self:checkCondition(command) ~= true) then
			return nil;
		end
		if(wait == "hold") then
			return "hold", skillName;
		end
		self:overrideSent(command, remaining, false);
		if(debug) then
			Kitty.print("override sends again (not taken yet), Command:[" .. skillName .. "]");
		end
		return command.commandType, skillName;
	end
	if(not self:imaginaryCooldownReady(command, seconds)) then
		return nil;
	end
	if(self:checkCondition(command) ~= true) then
		return nil;
	end
	self:imaginaryCooldownFired(command, seconds);
	self:overrideSent(command, remaining, true);
	if(debug) then
		Kitty.print("override fires, Command:[" .. skillName .. "], every " .. tostring(seconds) .. " s");
	end
	if(Kitty.isDebugFlag) then
		Kitty.debugPrint("Check result. CommandType:[" .. command.commandType .. " override], CommandName:[" .. skillName .. "]");
	end
	return command.commandType, skillName;
end;
-- While a turn's sends wait for the game: "send" (again now), "hold" (the
-- rows below wait), or nil when the game took it, the wait is over or nothing
-- was sent. observeOnly (prediction) changes nothing and reads "hold" as "send".
Kitty.ComboManager.overrideWait = function(self, command, remaining, seconds, observeOnly)
	local state = Kitty.ComboManager.overrideState[command];
	if(state == nil) then
		return nil;
	end
	local now = Kitty.getTime();
	local hold = math.min(Kitty.ComboManager.OVERRIDE_HOLD, seconds);
	local gap = math.max(Kitty.ComboManager.OVERRIDE_GAP, hold / Kitty.ComboManager.OVERRIDE_SENDS);
	-- Taken: its cooldown went up, or a cast started
	local taken = (remaining > state.seen + 0.05)
		or (type(UnitCastingTime) == "function" and UnitCastingTime("player") ~= nil);
	local over = (now - state.first >= hold)
		or (state.sends >= Kitty.ComboManager.OVERRIDE_SENDS and now - state.sent >= gap);
	if(observeOnly) then
		return (state.waiting and not taken and not over) and "send" or nil;
	end
	if(remaining > 0.05) then
		state.shows = true;
	end
	state.seen = remaining;
	if(taken) then
		state.missed = false;
	end
	if(not state.waiting) then
		return nil;
	end
	if(taken or over) then
		state.waiting = false;
		state.missed = not taken;
		return nil;
	end
	if(state.sends >= Kitty.ComboManager.OVERRIDE_SENDS or now - state.sent < gap) then
		return "hold";
	end
	return "send";
end;
-- The row sent its skill: first = the turn's first send (at a mark)
Kitty.ComboManager.overrideSent = function(self, command, remaining, first)
	local state = Kitty.ComboManager.overrideState[command];
	if(state == nil) then
		state = {["first"] = 0, ["sent"] = 0, ["sends"] = 0, ["seen"] = 0,
			["waiting"] = false, ["shows"] = false, ["missed"] = false};
		Kitty.ComboManager.overrideState[command] = state;
	end
	local now = Kitty.getTime();
	if(remaining > 0.05) then
		state.shows = true;
	end
	if(first) then
		state.first = now;
		state.sends = 0;
		state.waiting = state.shows and not state.missed;
	end
	state.sends = state.sends + 1;
	state.sent = now;
	state.seen = remaining;
end;

Kitty.ComboManager.cast = function(self, commandType, command)
	if(commandType == "skill") or (commandType == "suitskill") then
		-- Cast a skill
		self.skillManager:cast(command);

	elseif(commandType == "hold") then
		-- A "Press early" row is waiting for its skill: nothing is sent
	elseif(commandType == "action") then
		-- Use an action slot
		self.slotManager:use(command);
	elseif(commandType == "changemode") then
		if(Kitty.ModeUI) then
			Kitty.ModeUI.kittySwitch(command);
		end
	elseif(commandType == "extra") then
		-- Can the extra action be used?
		local extraActionIndex = tonumber(command);
		if(extraActionIndex == nil) then
			local extraActionManager = Kitty.ExtraActionManager();
			-- By skill name
			extraActionManager:use(command);
		else
			-- By index
			Kitty.ExtraActionManager.useByIndex(extraActionIndex);
		end
	elseif(commandType == "macro") then
		-- Macro
		local totalEstimatedPeriod = self.macroManager:execute(command);
		if(totalEstimatedPeriod == nil) then
			Kitty.sendMessage(Kitty.format("This macro cannot be executed. MacroName:[<<1>>]", tostring(command)), "DEFAULT", 1, 0, 0);
		else
			-- Start our own cooldown
			self.cooldownManager:onCast(command, totalEstimatedPeriod + 0.5);
		end
	elseif(commandType == "emote") then
		-- Emote
		local emotionManager = Kitty.EmotionManager();
		emotionManager:doEmote(command);
		-- Start our own cooldown
		self.cooldownManager:onCast(command, 0.5);
	elseif(commandType == "proc") then
		-- Proc (another command list)
		-- A proc is never cast directly
		error("Error. Invalid argument. CommandType:[" .. tostring(commandType) .. "], Proc:[" .. tostring(command) .. "]");
	elseif(commandType == "break") then
		-- Stop here (break)
		if(command ~= nil and command ~= "") then
			SendSystemMsg(Kitty.ComboManager.formatMessage(command));
		end
	elseif(commandType == "debug") then
		-- Debug message
		if(command ~= nil and command ~= "") then
			SendSystemMsg(Kitty.ComboManager.formatMessage(command));
		end
	end
end;

-- Constructor
Kitty.ComboManager.constructor = function(self, slotManager, cooldownManager, macroManager)
	-- Fields
	local obj = {};
	-- Action bar slots
	obj.slotManager = slotManager;
	-- Cooldown tracker
	obj.cooldownManager = cooldownManager;
	-- Buff readers
	-- targetBuffManager / playerBuffManager are read on first use (see lazyMembers),
	-- so a key press that never checks a buff does not scan any.
	-- Skill reader
	-- Only the skills the command list asks about are read from the client.
	obj.skillManager = Kitty.SkillManager(cooldownManager);
	obj.skillManager:updateLazy();
	-- Macro runner
	obj.macroManager = macroManager;
	-- proc name -> command list
	obj.procCache = {};

	return setmetatable(obj, {__index=Kitty.ComboManager.lazyIndex});
end;
Kitty.ComboManager.lazyMembers = {
	["targetBuffManager"] = function()
		local buffManager = Kitty.BuffManager();
		buffManager:update("target");
		return buffManager;
	end,
	["playerBuffManager"] = function()
		local buffManager = Kitty.BuffManager();
		buffManager:update("player");
		return buffManager;
	end,
};
Kitty.ComboManager.lazyIndex = function(obj, key)
	local builder = Kitty.ComboManager.lazyMembers[key];
	if(builder ~= nil) then
		local value = builder();
		rawset(obj, key, value);
		return value;
	end
	return Kitty.ComboManager[key];
end;
setmetatable(Kitty.ComboManager, {__call=Kitty.ComboManager.constructor});	-- Calling the class makes an instance
