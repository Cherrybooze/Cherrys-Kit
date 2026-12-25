-- Cherry's Kit additions shared by the mail code: send pacing settings, the send trace that
-- "/umm trace" prints, and the strings the kit version added (English; a locale file may
-- define its own before this file runs).

-- ### Strings ###

local function default(name, text)
  if (_G[name] == nil) then
    _G[name] = text;
  end
end

-- string.format with the text of that name; for one of them, with the text named name.."1", which takes
-- the same values ("%d mails" and "%d mail").
function UMMCount(count, name, ...)
  return string.format(count == 1 and getglobal(name.."1") or getglobal(name), ...);
end

default("UMM_ERROR_STILLSENDING", "Still sending the previous mail - please wait.");
default("UMM_MSI_BOUNDSKIPPED", " (%d bound, not sent)");
default("UMM_MSI_BUTTON_STOP", "Stop");
default("UMM_MSI_BUTTON_SENDFAST", "Send fast");
default("UMM_MSI_TIP_SEND", "Sends the marked items, one mail each. With 40 or more marked you get a choice between sending fast and sending safely.");
UMM_MSI_SPLIT_AT = 40;  -- from this many mails on, Send splits into "Send fast" and "Send safely"
default("UMM_MSI_BUTTON_SENDSAFE", "Send safely");
default("UMM_MSI_TIP_SENDFAST", "Sends the mails as quickly as the game accepts them, like the original Send button. Fine for small batches, but past about 60 mails the connection to the server breaks and you have to relog.");
default("UMM_MSI_TIP_SENDSAFE", "Paces the mails, with a short break every 20 and another try for any that fail, so you can send well over 60 in one go without relogging. A bit slower. Change the pace with /umm.");
default("UMM_MSI_STOPPING", "Stopping after this mail ...");
default("UMM_MSI_PAUSE", "Sent %d of %d - short pause so the server keeps up ...");
default("UMM_MSI_RETRY", "Mail %d of %d failed (%s) - trying again in %d s ...");
default("UMM_MSI_DONE", "Mass send finished: %d of %d mails sent.");
default("UMM_MSI_STOPPED", "Mass send stopped: %d of %d mails sent. The items not sent are still marked.");
default("UMM_MSI_GAVEUP", "%s: this mail failed %d times (%s). Stopped so nothing gets stuck.");
default("UMM_MSI_SKIPPED", "Skipped %s: it is no longer in that bag slot.");
default("UMM_COMPOSER_USELAST", "Use last");
default("UMM_COMPOSER_TIP_USELAST", "Fill To with the last successfully mailed recipient on this server. Shared by your characters there.");
default("UMM_COMPOSER_TIP_GOLDPRESET", "Fill Send Gold with %s gold. Change the amounts in /umm. This button only fills the form.");
default("UMM_SETTINGS_MAILSHORTCUTS", "Mail shortcuts");
default("UMM_SETTINGS_TIP_MAILSHORTCUTS", "Show Use last beside To and the gold presets: all ten in the modern window, the first two below Send Gold in the classic one. On by default; settings are shared across characters, recipient history by the characters on each server.");
default("UMM_SETTINGS_GOLDPRESET", "Gold preset %d");
default("UMM_SETTINGS_SAVEPRESETS", "Save presets");
default("UMM_SETTINGS_PRESETHELP", "Shared across your characters. The classic window shows the first two.");
default("UMM_SETTINGS_PRESETERROR", "Enter whole gold amounts from 1 to 999,999,999.");
default("UMM_SETTINGS_PRESETSAVED", "Gold presets saved.");
default("UMM_MENU_HISTORY", "History");
default("UMM_HISTORY_TITLE", "Recipient history");
default("UMM_RECIPIENT_HISTORY", "History");  -- first column of the Mass Send recipient picker
default("UMM_HISTORY_HELP", "Your last 20 distinct recipients on this server, newest first. Shared by your characters there. Click a name to compose mail.");
default("UMM_HISTORY_EMPTY", "No successfully sent mail yet.");
default("UMM_HISTORY_COUNT", "%d / 20 recipients");
default("UMM_MSI_RECENT_TITLE", "Recently sent");
default("UMM_MSI_RECENT_HELP", "Use this recipient for Mass Send Items. Selected items stay selected; sending still uses Send or C.O.D.");
default("UMM_MSI_SELECT_TITLE", "Item selection");
default("UMM_MSI_SELECT_HELP", "Drag a box to select items. Ctrl/Shift-drag adds; Esc cancels. Ctrl-click toggles matching stacks.");
default("UMM_SETTINGS_CLASSICUI", "Classic mail window");
default("UMM_SETTINGS_TIP_CLASSICUI", "Off (the default): the modern mail window opens at a mailbox. On: the classic Ultimate Mail Mod window. The change shows the next time you open a mailbox; no Reload UI needed. Also /umm ui modern|classic.");
default("UMM_UI_NOW", "Mail window: %s. It shows the next time you open a mailbox.");
default("UMM_UI_MODERN", "modern");
default("UMM_UI_CLASSIC", "classic");
default("UMM_SETTINGS_SCALE", "Mail window scale");
default("UMM_SETTINGS_TIP_SCALE", "Size of the modern mail window. 1 is the default size; 0.7 to 1.5. The window changes at once. Also /umm scale <0.7 - 1.5>.");
default("UMM_SETTINGS_AUTOLIST", "Open name list by itself");
default("UMM_SETTINGS_TIP_AUTOLIST", "On (the default): the list of names opens when you click into a To field of the modern mail window or type in it. Off: it opens only from the button beside To. Also /umm namelist on|off.");
default("UMM_SETTINGS_USEINBOX", "Use gold from the inbox");
default("UMM_SETTINGS_TIP_USEINBOX", "On (the default): when this character does not carry enough gold, Send takes it out of the gold mails in the inbox, one mail at a time, and the list of steps says so before anything goes out. Off: only the gold on this character is sent. Also /umm inboxgold on|off.");
default("UMM_SETTINGS_ASKRETURN", "Ask before returning mail");
default("UMM_SETTINGS_TIP_ASKRETURN", "On (the default): both mail windows ask before they send mail back to its sender, because that can't be undone. Also /umm askreturn on|off.");

-- ### Which mail window ###
-- Both windows' frames exist (the game builds every XML frame while loading, before saved
-- settings are read); only the chosen one is ever shown or updated. The modern window's Lua is
-- read the first time it opens (Modern/Loader.lua).

function UMMUIStyle()
  local style = UMMSettings and UMMSettings:Get("UIStyle");
  if (style == "classic") then return "classic"; end
  return "modern";
end

function UMMSetUIStyle(style)
  style = (style == "classic") and "classic" or "modern";
  UMMSettings:Set("UIStyle", style);
  return style;
end

-- The modern window's scale setting, 0.7 to 1.5 (1 is the default size).
UMM_WINDOW_SCALE_LOW, UMM_WINDOW_SCALE_HIGH = 0.7, 1.5;

function UMMWindowScale()
  local value = UMMSendSetting("WindowScale");
  if (type(value) ~= "number" or value ~= value) then return 1; end
  return math.max(UMM_WINDOW_SCALE_LOW, math.min(UMM_WINDOW_SCALE_HIGH, value));
end

-- Resizes the modern window at once when it is built (else it takes the scale when it opens).
function UMMApplyWindowScale()
  if (UMMModern and UMMModern.ready and UMMModern.ApplyScale) then UMMModern.ApplyScale(); end
end

-- Settings that are on unless switched off.
local function onUnlessOff(name)
  return not (UMMSettings and UMMSettings:Get(name) == false);
end

-- Does the name list of the modern window open with a click into a To field or typing in it? Off, it
-- opens from the button beside To only.
function UMMAutoNameList()
  return onUnlessOff("AutoNameList");
end

-- May a Send of the modern window take gold out of the inbox's gold mails?
function UMMUseInboxGold()
  return onUnlessOff("UseInboxGold");
end

-- Do both windows ask before mail goes back to its sender? (idea by pheenix)
function UMMAskReturn()
  return onUnlessOff("ConfirmReturn");
end

default("UMM_RETURN_CONFIRM_ONE", "Return this mail to its sender?");
default("UMM_RETURN_CONFIRM_MANY", "Return %d mails to their senders?");

function UMMReturnQuestion(count)
  return count == 1 and UMM_RETURN_CONFIRM_ONE or string.format(UMM_RETURN_CONFIRM_MANY, count);
end

-- The classic window's question. go() runs after Yes, or at once with the setting off; it has to look
-- at the mails again, since the list can change while the question stands there.
function UMMClassicReturn(count, go)
  UMMReturnConfirm:Clear();
  if (not UMMAskReturn()) then
    go();
    return;
  end
  UMMReturnConfirm:AddLine(UMMReturnQuestion(count));
  UMMReturnConfirm:AddButton(UMM_COMPOSER_CONFIRM_YES, go);
  UMMReturnConfirm:AddButton(UMM_COMPOSER_CONFIRM_NO);
  UMMReturnConfirm:Pop();
end

-- Is either mail window open?
function UMMMailWindowShown()
  if (UMMFrame and UMMFrame:IsVisible()) then return true; end
  return (UMMModernFrame ~= nil and UMMModernFrame:IsVisible()) and true or false;
end

-- ### /umm (UltimateMailMod.lua) ###
default("UMM_SLASH_OFF", "Ultimate Mail Mod is turned off in Cherry's Kit (/ck).");
default("UMM_SLASH_HELP_WINDOW", "/umm : settings window   /umm help : this list");
default("UMM_SLASH_HELP_FASTDELAY", "/umm fastdelay <seconds> : Send fast, wait between two mails (0.1 - 10)");
default("UMM_SLASH_HELP_DELAY", "/umm delay <seconds> : Send safely, wait between two mails (0.2 - 10)");
default("UMM_SLASH_HELP_BATCH", "/umm batch <mails> <seconds> : pause after that many mails (0 = never)");
default("UMM_SLASH_HELP_RETRIES", "/umm retries <n> : tries again this often before stopping (0 - 10)");
default("UMM_SLASH_HELP_STOP", "/umm stop : stop a mass send after the current mail");
default("UMM_SLASH_HELP_TRACE", "/umm trace [on|off|clear|all] : the last mail events, for finding problems");
default("UMM_SLASH_HELP_CHECK", "/umm x : check (probe) - mail slot, cursor and send state");
default("UMM_SLASH_HELP_SLOTCHECK", "/umm slotcheck on|off : wait for the item to show in the send slot (default on)");
default("UMM_SLASH_HELP_SHORTCUTS", "/umm shortcuts on|off : Use last and gold preset buttons (default on)");
default("UMM_SLASH_HELP_GOLD", "/umm gold <amount1> <amount2> ... : set the shared gold presets, up to ten (- for no button)");
default("UMM_SLASH_HELP_INBOXGOLD", "/umm inboxgold on|off : Send may take gold out of the inbox (default on)");
default("UMM_SLASH_HELP_ASKRETURN", "/umm askreturn on|off : ask before mail goes back to its sender (default on)");
default("UMM_SLASH_HELP_UI", "/umm ui modern|classic : which mail window a mailbox opens (default modern)");
default("UMM_SLASH_HELP_SCALE", "/umm scale <0.7 - 1.5> : size of the modern mail window (default 1)");
default("UMM_SLASH_HELP_NAMELIST", "/umm namelist on|off : the name list opens by itself in To fields (default on)");
default("UMM_SLASH_PACING", "Send fast: %.1f s between mails. Send safely: %.1f s between mails, %.0f s pause every %d mails, %d retries");
default("UMM_SLASH_NOTSENDING", "nothing is being sent");
default("UMM_SLASH_ON", "on");
default("UMM_SLASH_OFFWORD", "off");
default("UMM_SLASH_NOW", "%s: %s (/umm %s on|off)");
default("UMM_SLASH_GOLDNOW", "gold presets: %s");
default("UMM_SLASH_SCALENOW", "mail window scale: %.2f (/umm scale 0.7 - 1.5)");
default("UMM_SLASH_TRACEON", "trace: printing mail events live");
default("UMM_SLASH_TRACEOFF", "trace: live printing off (still recorded)");
default("UMM_SLASH_TRACECLEAR", "trace cleared");

-- ### To fields ###
-- Clicking into a To field that holds a name selects all of it, so typing replaces it; a second
-- click (the field already has focus) places the cursor as usual.
function UMMSelectAllOnFocus(box)
  if (box and box.HighlightText and (box:GetText() or "") ~= "") then
    box:HighlightText();
  end
end

-- ### Why a mail or a gold take did not work ###
default("UMM_REASON_STOPPED", "stopped");
default("UMM_REASON_ATTACH", "the item could not be attached");
default("UMM_REASON_TIMEOUT", "no answer from the game");
default("UMM_REASON_SERVER", "refused by the server");
default("UMM_REASON_MAILBOX", "the mailbox closed");
default("UMM_REASON_GOLD", "not enough gold");
default("UMM_REASON_MISSING", "that mail is gone");
default("UMM_REASON_CAP", "gold limit");
default("UMM_REASON_TAKE", "nothing arrived");

local REASON_TEXT = { stopped = "UMM_REASON_STOPPED", attach = "UMM_REASON_ATTACH", timeout = "UMM_REASON_TIMEOUT",
  server = "UMM_REASON_SERVER", ["mailbox closed"] = "UMM_REASON_MAILBOX", gold = "UMM_REASON_GOLD",
  missing = "UMM_REASON_MISSING", cap = "UMM_REASON_CAP", take = "UMM_REASON_TAKE" };

-- What the mail composer and the send queue give as a reason, in words.
function UMMReasonText(reason)
  local name = REASON_TEXT[reason];
  return name and getglobal(name) or tostring(reason or "?");
end

-- ### Send pacing ###
-- Defaults are deliberately gentle: the old 0.2 s spacing with no pauses is what ran into
-- trouble around 60 mails. Change them with /umm delay, /umm batch and /umm retries.

default("UMM_INBOX_SKIPPED_BAGFULL", "%d mails with items stay in the inbox: the bags have no room for them (the game gives neither their items nor their gold then).");
default("UMM_INBOX_SKIPPED_BAGFULL1", "%d mail with items stays in the inbox: the bags have no room for it (the game gives neither its items nor its gold then).");

-- Free bag slots the game counts when a mail is taken (GetBagCount: used, usable), nil if unknown.
function UMMFreeBagSlots()
  if (type(GetBagCount) ~= "function") then return nil; end
  local ok, used, total = pcall(GetBagCount);
  if (not ok or type(used) ~= "number" or type(total) ~= "number") then return nil; end
  return math.max(0, total - used);
end

UMM_SEND_DEFAULTS = {
  FastDelay   = 0.2,  -- Send fast: seconds between two mails (the original pace)
  SendDelay   = 0.6,  -- Send safely: seconds between two mails
  BatchSize   = 20,   -- pause after this many mails (0 = never)
  BatchPause  = 5,    -- seconds of that pause
  MaxRetries  = 3,    -- tries again this often before giving up on a mail
  WindowScale = 1,    -- the modern mail window's size (Modern/Core.lua draws 1 at 1.2 times its layout)
};

function UMMSendSetting(name)
  local value = UMMConfig and UMMConfig.Settings and UMMConfig.Settings[name];
  if (type(value) == "number") then
    return value;
  end
  return UMM_SEND_DEFAULTS[name];
end

-- ### Send trace ###
-- Keeps the last 200 mail events with a time stamp, so a run that goes wrong in game can be
-- read back with /umm trace (and shared) instead of guessed at.

local TRACE_MAX = 200;
UMMTrace = { lines = {}, first = 1, live = false };

function UMMTraceAdd(what, detail)
  local t = UMMTrace;
  local line = string.format("%7.2f %s %s", UMMClock or 0, tostring(what), tostring(detail or ""));
  table.insert(t.lines, line);
  if (table.getn(t.lines) > TRACE_MAX) then
    table.remove(t.lines, 1);
  end
  if (t.live and DEFAULT_CHAT_FRAME) then
    DEFAULT_CHAT_FRAME:AddMessage("|cff999999[UMM] "..line.."|r");
  end
end

function UMMTraceDump(count)
  local lines = UMMTrace.lines;
  local n = table.getn(lines);
  count = count or 30;
  if (n == 0) then
    UMMPrompt("trace is empty - send some mail first");
    return;
  end
  for i = math.max(1, n - count + 1), n do
    UMMPrint(lines[i]);
  end
end

function UMMTraceClear()
  UMMTrace.lines = {};
end
