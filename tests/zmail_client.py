"""zMail with its own windows in a stand-in for the game: a mailbox, bags and other players.

What the client does with mails: `Answer` is the server's reply to a mail that was sent, `Taken` the one to a mail that is
taken. A mail to a name that isn't in `people` fails. The client keeps the gold or C.O.D. set for a mail until one has
gone, over closing the mailbox too. Paying a C.O.D. mail is asked for nowhere: TakeInboxItem pays."""
import re

from rom_client import FRAMES, LAYOUT, ROOT, Game, xml_as_lua

CLIENT = FRAMES + LAYOUT + r'''
chat, warned, sent, taken, deleted, returned = {}, {}, {}, {}, {}, {}
SlashCmdList = {}
TEXTS = { SYS_SEND_BACK = "Returned", SYS_SENDMAIL_TARGET_MAILFULL = "Mailbox full", SYS_SENDMAIL_TARGET_ERROR = "No such player" }
function TEXT(key) return TEXTS[key] or key end
for _, name in ipairs({ "KDF_CLEAR", "MAIL_MAILSENT", "MAIL_ADDRESSEE_COLON", "MAIL_SUBJECT_COLON", "MAIL_SENTITEM_COLON",
  "MONEY_GOLD", "MAIL_COD", "MAIL_SENDER_COLON", "MAIL_REPLY", "MAIL_RETURN", "C_DEL", "C_CLOSE", "BILLBOARD_001", "OBJ_RESET",
  "AUCTION", "MAIL_REPLY_PREFIX", "GIF_ICON_DESC22", "MAIL_INPUT_ADDRESSEE_NAME", "FST_TRADE_NO_MONEY", "CSTRING_ADD", "MAIL",
  "C_CANCEL", "C_SURE", "LOGIN_LOAD_OFFLINE" }) do _G[name] = name end
for _, name in ipairs({ "UIMultiEditBox_UpdateRangeChanged", "UIPanelBackdropFrame_SetTexture", "PanelTemplates_SetNumTabs",
  "PanelTemplates_TabResize", "PanelTemplates_SetTab", "SetItemButtonTexture", "SetItemButtonCount", "SetItemButtonLuminance",
  "StaticPopup_Show", "UIPanelScrollBar_OnValueChanged", "UnitIsUnit", "IsInGuild", "GetItemQueueInfo" }) do _G[name] = function() end end
for _, name in ipairs({ "GetFriendCount", "GetNumGuildMembers", "GetNumRaidMembers", "GetNumPartyMembers", "GetBagItemCount" }) do
  _G[name] = function() return 0 end
end
function GetLanguage() return "ENEU" end
function GetServerName() return "Aynara" end
function UnitName(unit) return unit == "player" and "Cherry" or nil end
function MoneyNormalization(n) return tostring(n) end
function GetReplaceSystemKeyword(text) return text end
function GetQualityByGUID() return 1 end
function GetItemQualityColor() return 1, 1, 1 end
function GetBagPageLetTime() return false, 0 end
function GetObjName(id) return "Item" .. id end
function TimeLet_GetLetTime() return 1000 end
function SendWarningMsg(text) warned[#warned + 1] = text; SendEvent("WARNING_MESSAGE", text) end
ctrl, shift, alt = false, false, false
function IsCtrlKeyDown() return ctrl end
function IsShiftKeyDown() return shift end
function IsAltKeyDown() return alt end

-- The bags: bag[slot] = { item, count }; a slot's number in the game is 60 more
gold, bag, cursor, slot = 5000000, {}, nil, nil
function GetPlayerMoney() return gold end
function GetBagCount() local n = 0; for _ in pairs(bag) do n = n + 1 end return n, 180, 180 end
function GetBagItemInfo(at)
  if at < 1 then return nil end
  local item = bag[at]
  return 60 + at, "icon", item and "Item" .. item[1] or "", item and item[2] or 0, false, 1
end
function GetGoodsItemInfo(real)
  local item = bag[real - 60]
  if item then return "icon", "Item" .. item[1], item[2], true end
  return "", "", 0, false
end
function GetBagItemLink(real)
  local item = bag[real - 60]
  return item and string.format("|Hitem:%x 1 0 0 0 0 0 0 0 0 0 1234|h[x]|h", item[1]) or nil
end
function ParseHyperlink(link) return string.match(link, "|H(%a+):([^|]*)|h") end
function CursorHasItem() return cursor ~= nil end
function CursorItemType() return "bag" end
function GetCursorItemInfo() return cursor end
function ItemClipboard_Clear() cursor = nil end
function PickupBagItem(real)
  if cursor then cursor = nil elseif bag[real - 60] and slot ~= real then cursor = real end
end

-- Sending
amount, isCOD, locked, waiting, people = 0, false, false, {}, { Alt = true, Bank = true }
function ClickSendMailItemButton() cursor, slot = slot, cursor; SendEvent("MAIL_SEND_INFO_UPDATE") end
function GetSendMailItem()
  local item = slot and bag[slot - 60]
  if item then return "Item" .. item[1], "icon", item[2] end
  return nil, "", 0
end
function SetSendMailMoney(n) amount, isCOD = n, false end
function SetSendMailCOD(n) amount, isCOD = n, true end
function SendMail(to, subject)
  if locked then return end
  locked = true
  local item = slot and bag[slot - 60]
  waiting[#waiting + 1] = { to = to, gold = isCOD and 0 or amount, cod = isCOD and amount or 0, slot = slot, item = item and item[1] }
end
function Answer()
  local mail = table.remove(waiting, 1)
  if not mail then return false end
  locked = false
  if not people[mail.to] then
    SendWarningMsg(TEXT("SYS_SENDMAIL_TARGET_ERROR"))
    SendEvent("MAIL_FAILED")
    return true
  end
  sent[#sent + 1], gold, amount, isCOD = mail, gold - mail.gold, 0, false
  if mail.slot then bag[mail.slot - 60], slot = nil, nil; SendEvent("BAG_ITEM_UPDATE", mail.slot) end
  SendEvent("MAIL_SEND_SUCCESS")
  return true
end

-- The inbox: { from, cod = price, money = gold, item = { id, count } }
inbox, shown, taking = {}, false, {}
function GetInboxNumItems() return shown and #inbox or 0 end
function GetInboxHeaderInfo(i)
  local m = inbox[i]
  return m.item and "icon" or "", m.from, "Hello", m.cod ~= nil, "copper", m.cod or m.money or 0, 20, 1, m.item and 1 or 0,
    false, false, true
end
function GetInboxText() return "" end
function GetInboxItem(i)
  local m = inbox[i]
  if m and m.item then return "Item" .. m.item[1], "icon", m.item[2] end
end
function InboxItemCanDelete(i) local m = inbox[i]; return not m.item and (m.cod or m.money or 0) == 0 end
function DeleteInboxItem(i) if InboxItemCanDelete(i) then deleted[#deleted + 1] = table.remove(inbox, i) end end
function ReturnInboxItem(i) returned[#returned + 1] = table.remove(inbox, i) end
function TakeInboxItem(i)
  local m = inbox[i]
  if m and (m.item or (m.money or 0) > 0) and (m.cod or 0) <= gold then taking[#taking + 1] = m end
end
function Taken()
  local m = table.remove(taking, 1)
  if not m then return false end
  if m.item or (m.money or 0) > 0 then
    taken[#taken + 1] = { from = m.from, paid = m.cod or 0, got = m.cod and 0 or m.money or 0 }
    gold = gold - (m.cod or 0) + (m.cod and 0 or m.money or 0)
    m.cod, m.money, m.item = nil, 0, nil
    SendEvent("MAIL_INBOX_UPDATE")
  end
  return true
end
function OpenMail() shown = false; SendEvent("MAIL_SHOW"); shown = true; SendEvent("MAIL_INBOX_UPDATE") end
function CloseMail() shown, slot = false, nil end

WorldFrame = Frame("WorldFrame", nil, nil, true)
Place(WorldFrame, "Frame", 1366, 768, "BACKGROUND", 0, true, 12)
UIParent = Frame("UIParent", nil, WorldFrame, true)
Place(UIParent, "Frame", 1366, 768, "MEDIUM", 0, false, 12)
for _, name in ipairs({ "MinimapViewFrame", "MailFrame", "GameTooltip" }) do Frame(name, nil, UIParent, name == "MinimapViewFrame") end
ChatFrame1 = { AddMessage = function(_, text) chat[#chat + 1] = text end }
'''


def frames_first(chunk):
    """zMail's OnLoads read frames that come later in the same file, so they run after all of it is made, as in the
    client."""
    lines = chunk.split("\n")
    loads = [line for line in lines if re.match(r"S\[\d+\]\(_G\[", line)]
    return "\n".join([line for line in lines if line not in loads] + loads)


class ZMail(Game):
    """The mailbox is open. mails: Lua code that fills the inbox or the bags first; files: other contents for zMail's
    own data files, by their name."""
    folder, client, layout = "zmail", CLIENT, True

    def __init__(self, mails="", files=None):
        self.files = files or {}
        super().__init__()
        self.run(mails + " SendEvent('BAG_ITEM_UPDATE') OpenMail()")
        self.pictures(3)
        assert not self.chat, self.chat  # zMail catches its errors and writes them there

    def load(self):
        base = ROOT / "Interface/AddOns/zmail"
        files = [line.strip() for line in (base / "core.toc").read_text(encoding="utf-8-sig").splitlines()]
        files = [file for file in files if file and (base / file).is_file()]
        xml = tuple(f"../zmail/{file}" for file in files if file.endswith(".xml"))
        chunks = dict(zip(xml, map(frames_first, xml_as_lua(xml, True))))
        for file in files:
            self.lua.execute(chunks.get(f"../zmail/{file}") or (base / file).read_bytes().decode("utf-8-sig"), name=file)

    def _read(self, path):
        name = path.replace("\\", "/").split("/")[-1]
        if name in self.files:
            return self.files[name]
        found = [file for file in (ROOT / "Interface/AddOns/zmail").rglob("*.lua") if file.name.lower() == name.lower()
                 and file.parent.name.lower() == path.replace("\\", "/").split("/")[-2].lower()]
        return found[0].read_bytes().decode("utf-8-sig", "replace") if found else None

    def press(self, name, key="LBUTTON", to=None):
        """The mouse button goes down on a frame and up again there, or on another one."""
        self.g.MouseTo(*self.g.Middle(self.g[name]))
        self.g.MouseDown(key)
        if to:
            self.g.MouseTo(*self.g.Middle(self.g[to]))
        self.g.MouseUp(key)
        self.server()

    def server(self, rounds=40):
        """Everything that is waiting is answered, one thing after the other."""
        quiet = 0
        for _ in range(rounds):
            busy = self.g.Taken() or self.g.Answer()
            quiet = 0 if busy else quiet + 1
            self.pictures(15)
            if quiet > 4:
                return
        raise AssertionError("zMail never stops")

    @property
    def paid(self):
        return [mail["paid"] for mail in self.g.taken.values()]

    @property
    def mails(self):
        """(to, gold, C.O.D., item) of every mail that has gone."""
        return [(mail["to"], mail["gold"], mail["cod"], mail["item"]) for mail in self.g.sent.values()]
