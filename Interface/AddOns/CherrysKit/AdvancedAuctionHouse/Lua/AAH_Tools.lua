local Tools={}
AAH.Tools=Tools

function AAHDebug(msg)
--[===[@alpha@
	DEFAULT_CHAT_FRAME:AddMessage(msg)
--@end-alpha@]===]
end

function Tools.SortBidLess(item1, item2)
    if item1.bidPrice == item2.bidPrice then
        return item1.auctionid < item2.auctionid
    end
	return item1.bidPrice < item2.bidPrice
end

function Tools.SortBidMore(item1, item2)
	return Tools.SortBidLess(item2, item1)
end

function Tools.SortBuyoutLess(item1, item2)
	if item1.buyoutPrice == 0 then
        if item2.buyoutPrice == 0 then
            return Tools.SortBidLess(item1, item2)
        end
		return false
	elseif item2.buyoutPrice == 0 then
		return true
	else
        if item1.buyoutPrice == item2.buyoutPrice then
            return item1.auctionid < item2.auctionid
        end

        return item1.buyoutPrice < item2.buyoutPrice
	end
end

function Tools.SortBuyoutMore(item1, item2)
	return Tools.SortBuyoutLess(item2, item1)
end

function Tools.SortBidPPULess(item1, item2)
    local v1 = item1.bidppu or (item1.bidPrice / item1.count)
    local v2 = item2.bidppu or (item2.bidPrice / item2.count)
    if v1==v2 then
        return item1.auctionid < item2.auctionid
    end

	return v1 < v2
end

function Tools.SortBidPPUMore(item1, item2)
    return Tools.SortBidPPULess(item2, item1)
end

function Tools.SortBuyoutPPULess(item1, item2)
	if item1.buyoutPrice == 0 then
        if item2.buyoutPrice == 0 then
            return Tools.SortBidLess(item1, item2)
        end
		return false
	elseif item2.buyoutPrice == 0 then
		return true
	else
        local v1 = item1.buyppu or (item1.buyoutPrice / item1.count)
        local v2 = item2.buyppu or (item2.buyoutPrice / item2.count)
        if v1==v2 then
            return item1.auctionid < item2.auctionid
        end

        return v1 < v2
	end
end

function Tools.SortBuyoutPPUMore(item1, item2)
	return Tools.SortBuyoutPPULess(item2, item1)
end

-- Gold and diamond auctions are named after their amount ("1,500 gold"). Returns the item id
-- (200000 gold, 200003 diamonds), the amount and the currency's name; nil for any other auction.
local MONEY_NAMES = { -- item id, the game's text for these auctions, the item's own name
	{ 200000, "SYS_GOLD", "Sys200000_name_plural" },
	{ 200003, "SYS_MONEY_RUNE", "Sys200003_name_plural" },
}
function Tools.MoneyAuction(name)
	name = string.gsub(name or "", "%"..COMMA, "")
	for _, money in ipairs(MONEY_NAMES) do
		for i = 2, 3 do
			local currency = TEXT(money[i])
			local length = string.len(currency) + 1
			if string.sub(name, -length) == " "..currency then
				local amount = string.match(string.sub(name, 1, -length - 1), "(%d+)$")
				if amount then
					return money[1], tonumber(amount), currency
				end
			end
		end
	end
	return nil
end

-- The game's lists of the player's own bids and sales have no ids: an entry is its place. When one
-- is sold or cancelled the later ones move up, and new ones come last. So the list just read is
-- matched, in order, with the rows from before. Each auction keeps its row, and with that the
-- selection and a question still open about it; a row whose auction is gone loses its auctionid.
-- read(i) returns the i-th entry as a table (nil: nothing there).
local IDENTITY = { "name", "count", "rarity", "level", "seller", "moneyMode", "buyoutPrice" }
local function sameAuction(row1, row2)
	for _, field in ipairs(IDENTITY) do
		if row1[field] ~= row2[field] then
			return false
		end
	end
	return true
end
function Tools.UpdateRows(old, num, read)
	for _, row in ipairs(old) do
		row.auctionid = nil
	end
	local rows, from = {}, 1
	for i = 1, num do
		local row = read(i)
		if row then
			for k = from, #old do
				local kept = old[k]
				if sameAuction(kept, row) then
					for field in pairs(kept) do kept[field] = nil end
					for field, value in pairs(row) do kept[field] = value end
					row, from = kept, k + 1
					break
				end
			end
			row.auctionid = i
			table.insert(rows, row)
		end
	end
	return rows
end

-- An auction the player wanted to pay for, look at or cancel is no longer there.
function Tools.AuctionOver()
	SendWarningMsg("This auction is over: sold or cancelled.")
end

-- What a row is sorted by: a text, then a number. Money auctions sort by currency, then amount.
local function sortKey(row, field)
	local value = row[field]
	if type(value) == "string" then
		if field == "name" then
			local _, amount, currency = Tools.MoneyAuction(value)
			if amount then
				return Tools.StringLower(currency), amount
			end
			value = string.gsub(value, "%"..COMMA, "")
		end
		return Tools.StringLower(value), 0
	elseif type(value) == "boolean" then
		return "", value and 1 or 0
	end
	value = tonumber(value) or 0
	return "", value == value and value or 0
end

-- Sorts a list by one field of its rows (down = highest first). The value of each row is worked out
-- once, not once per comparison, and equal rows stay in the order they were in, so they do not
-- change places each time the list is sorted again.
function Tools.SortList(list, field, down)
	local text, number, place = {}, {}, {}
	for i, row in ipairs(list) do
		text[row], number[row] = sortKey(row, field)
		place[row] = i
	end
	table.sort(list, function(row1, row2)
		local a, b = row1, row2
		if down then a, b = row2, row1 end
		if text[a] ~= text[b] then
			return text[a] < text[b]
		elseif number[a] ~= number[b] then
			return number[a] < number[b]
		end
		return place[row1] < place[row2]
	end)
end

-- The lowest bid the game takes on top of a price: 5 % more. It works that limit out with less
-- precise numbers than Lua, so for large prices the limit can lie above the real 5 %; the part
-- added here covers the difference (at most 1 in 8 million).
function Tools.CalcBidPrice(money)
	local price = math.floor(money * 1.05)
	if price == money then
		price = price + 1
	end
	if price >= 100000 then
		price = price + math.ceil(price / 8388608)
	end
	return price
end

function Tools.LunaReceive(Name, Message)
--@non-alpha@
	if string.find(Message, "Build: [%d]+") then
		if AAH.Manifest.Build < tonumber(string.match(Message, "[%d]+")) and not AAH.Updated then
			DEFAULT_CHAT_FRAME:AddMessage(AAHLocale.Messages.LUNA_NEW_VERSION_FOUND)
			AAH.Updated = true
		end
	end
--@end-non-alpha@
end

function Tools.LocalTimeString(leftTime)
	local days, hours, minutes
	local temptime
	days = math.floor(leftTime / 1440)
	temptime = leftTime - (days * 1440)
	hours = string.format("%2s", math.floor(temptime / 60))
	temptime = temptime - (hours * 60)
	minutes = string.format("%02s", temptime)
	if days == 0 then
		days = "   "
	else
		hours = string.format("%02d", hours)
		days = days..AAHLocale.Messages.TOOLS_DAY_ABV
	end
	if days == "   " and hours == 0 then
		hours = "   "
	else
		hours = hours..AAHLocale.Messages.TOOLS_HOUR_ABV
	end
	return days.." "..hours.." "..minutes..AAHLocale.Messages.TOOLS_MIN_ABV
end

function Tools.EvaluateString(str)
	str = string.gsub(str, ",", ".")
	local func, _error = loadstring("return " .. str, str)
    if _error then return _error end

	local _,result = pcall( func, str )
	return result
end

function Tools.ChatEdit_AddItemLink(ItemLink, insert_in_self)
	if ItemLink == nil then
		return
	end
	if ITEMLINK_EDITBOX ~= nil then
		ITEMLINK_EDITBOX:InsertText(ItemLink)
		return true
	elseif insert_in_self and AAH_AuctionFrame:IsVisible() and AAH_BrowseFrame:IsVisible() then
		local _type, _data, _name = ParseHyperlink(ItemLink)
		AAH_BrowseNameEditBox:SetText(_name)
		return true
	else
		local editbox = GetKeyboardFocus()
		if editbox then
			local _type, _data, _name = ParseHyperlink(ItemLink)
			editbox:InsertText(_name)
			return true
        end
	end
	return false
end

function Tools.GetVendorPrice()
	local temp
	for i = 1, 40 do
		local label = getglobal("AAH_TooltipTextLeft"..i)
		if label:IsVisible() then
			temp = label:GetText()
			if temp and string.find(temp, TEXT("SYS_ITEM_COST")) then
				temp = string.gsub(temp, COMMA, "")
				return tonumber(string.match(temp, "%d+"))
			end
		end
	end
	return nil
end

function Tools.SetDropDown(frame, id, name, color)
	if name then
		getglobal(frame:GetName().."Text"):SetText(name)
		if color then
			getglobal(frame:GetName().."Text"):SetColor(color[1], color[2], color[3])
		end
	end
	if id then
		frame.selectedID = id
	end
end

-- A column title is as wide as its text, so that the sort arrow stands beside it, not on it.
function Tools.SetHeader(button, text)
	button:SetText(text)
	button:SetWidth(button:GetTextWidth() + 12)
end

function Tools.ParseLink(link)
	if link and link ~= "" then
		local _, data, name = ParseHyperlink(link)
		if data then
			return tonumber(string.sub(data, 1, 5), 16), name
		else
			AAHDebug("ToolsParseLink: Bad Link: link = "..link)
		end
	end
	return nil, nil
end

function Tools.ClickPlayerName(this, key)
	local Seller = this:GetText()
	if Seller == nil or Seller == "" then return end
	Hyperlink_Assign(string.format("|Hplayer:%s|h[%s]|h", Seller, Seller), key)
end

function Tools.FormatDynDecimals(number)
	if type(number) ~= "number" then
		AAHDebug("ToolsDynamicDecimalPlaces: Bad number")
		return 0
	elseif number < 0 then
		return 0
	elseif number < 0.001 then
		return tonumber(string.format("%.6f", number))
	elseif number < 0.01 then
		return tonumber(string.format("%.5f", number))
	elseif number < 0.1 then
		return tonumber(string.format("%.4f", number))
	elseif number < 1 then
		return tonumber(string.format("%.3f", number))
	elseif number < 10 then
		return tonumber(string.format("%.2f", number))
	elseif number < 100 then
		return tonumber(string.format("%.1f", number))
	else
		return tonumber(string.format("%.0f", number))
	end
end

function Tools.FormatNumber(num)
	if num < 1 and num > -1 and num ~= 0 then
        return string.format("%.15f",num):gsub("0+$",""):gsub("%.",AAHLocale.Messages.GENERAL_DECIMAL_POINT)
	end

	local n =  Tools.FormatDynDecimals(num)
    return Tools.FormatThousands(n)
end

function Tools.FormatForceDecimals(num)
	if num < 1 and num > -1 and num ~= 0 then
		return string.format("%.15f",num):gsub("0+$","")
	end
	return num
end

function Tools.FormatThousands(number)
    local left,num,right = string.match(tostring(number),'^([^%d]*%d)(%d*)(.-)$')
    num = num:reverse():gsub('(%d%d%d)','%1'..COMMA)
    right = right:gsub("^%.",AAHLocale.Messages.GENERAL_DECIMAL_POINT)
    return left..(num:reverse())..right
end

function Tools.ParseMoney(t)
    t = string.gsub(t,"%"..COMMA,"")
    t = string.gsub(t,"%"..AAHLocale.Messages.GENERAL_DECIMAL_POINT,".")

    if string.find(t,"e[%+%-%d]*$") then
        return tonumber(t)
    end

    local factor = 1
    local _,_,v,k = string.find(t,"^(.-)([kK]+)$")
    if k then
        t, factor = v, math.pow(10, k:len()*3)
    end

    local _,_,v,k = string.find(t,"^(.-)([mM]+)$")
    if k then
        t, factor = v, math.pow(10, k:len()*6)
    end

    local number = tonumber(t) -- nil for a lone "k", "1..5k" and the like
    return number and number * factor
end

function Tools.IsValidMoneyFormat(t)

    t = string.match(t,"^%s*(.*)%s*$")

    -- misplaced thousend point
    if string.find(t,"%"..COMMA.."%d[^%d]") or
        string.find(t,"%"..COMMA.."%d%d[^%d]") or
        string.find(t,"%"..COMMA.."%d$") or
        string.find(t,"%"..COMMA.."%d%d$") then return false end

    -- illegal ending
    if string.find(t,"[^%d^k^K^m^M]$") then return false end

    -- multiple decimal points
    if string.find(t,"%"..AAHLocale.Messages.GENERAL_DECIMAL_POINT..".*[%"..AAHLocale.Messages.GENERAL_DECIMAL_POINT.."%"..COMMA.."]") then return false end

    return Tools.ParseMoney(t)
end

function Tools.SetSortIcon(frame, icon)
    if icon == 0 then
        frame:SetFile(AAH.Manifest.Root.."/Textures/full_arrow_up")
    elseif icon== 1 then
        frame:SetFile(AAH.Manifest.Root.."/Textures/full_arrow_down")
    elseif icon == 2 then
        frame:SetFile(AAH.Manifest.Root.."/Textures/hollow_arrow_up")
    elseif icon == 3 then
        frame:SetFile(AAH.Manifest.Root.."/Textures/hollow_arrow_down")
    else
        frame:SetFile("")
    end
end

function Tools.GetWhiteValue(itemid)
	if AAH_SavedSettings.UseMatWhiteValue then
		return AAH.Data.MatWhiteValue[itemid] or 1
	else
		return 1
	end
end


local Gradient = {
--  value   r    g    b    a
    {0.50, 0.0, 1.0, 0.5, 1.0},
    {0.75, 0.0, 1.0, 0.0, 1.0},
    {1.00, 1.0, 1.0, 1.0, 1.0},
    {1.50, 1.0, 1.0, 0.0, 1.0},
    {2.00, 1.0, 0.0, 0.0, 1.0},
}
local InvGradient = {
--  value   r    g    b    a
    {2.00, 0.0, 1.0, 0.5, 1.0},
    {1.50, 0.0, 1.0, 0.0, 1.0},
    {1.00, 1.0, 1.0, 1.0, 1.0},
    {0.75, 1.0, 1.0, 0.0, 1.0},
    {0.50, 1.0, 0.0, 0.0, 1.0},
}
function Tools.GetAvgPriceColorNew(price, average, widget, inverse)
	if inverse then
		getglobal(widget):SetColor(Tools.ColFromGradient(price/average, InvGradient))
	else
		getglobal(widget):SetColor(Tools.ColFromGradient(price/average, Gradient))
	end
end
function Tools.GetAvgPriceColorOld(price, average, widget, inverse)
	local buyPPUColor = 0
	if inverse then
		if price / average < 1 then
			buyPPUColor = price / average
			getglobal(widget):SetColor(1,buyPPUColor,buyPPUColor)
		else
			buyPPUColor = 2 - math.min(price / average, 2)
			getglobal(widget):SetColor(buyPPUColor,1,buyPPUColor)
		end
	else
		if price / average < 1 then
			buyPPUColor = price / average
			getglobal(widget):SetColor(buyPPUColor,1,buyPPUColor)
		else
			buyPPUColor = 2 - math.min(price / average, 2)
			getglobal(widget):SetColor(1,buyPPUColor,buyPPUColor)
		end
	end
end
--Make new function the working one (A config option to activate the old one might follow if people don't like it)
Tools.GetAvgPriceColor = Tools.GetAvgPriceColorNew

function Tools.FindColorType(r, g, b)
	if r == 1 and g == 1 and b == 1 then
		return "white"
	elseif r == 0 and g == 1 and b == 0 then
		return "green"
	elseif r == 1 and g == 1 and b == 0 then
		return "yellow"
	elseif r == 1 and g == 0 and b == 0 then
		return "red"
	elseif string.format("%.2f", r) == "0.94" and string.format("%.2f", g) == "0.38" and string.format("%.2f", b) == "0.05" then
		return "orange"
	elseif string.format("%.2f", r) == "0.74" and string.format("%.2f", g) == "0.18" and string.format("%.2f", b) == "1.00" then
		return "rune"
	elseif string.format("%.2f", r) == "0.62" and string.format("%.2f", g) == "0.46" and string.format("%.2f", b) == "0.30" then
		return "set"
	else
		return "other"
	end
end

-- Copyright notice: This function has been copied BY NOGUAI! from ZZLibrary.
function Tools.ColFromGradient(val, gradient)
	--Return white on missing parameter
	if not val or not gradient then return 1, 1, 1, 1 end
	--Sort gradient table (once: this runs for every row each time the list is drawn)
	if not gradient.sorted then
		table.sort(gradient, function(a,b) return a[1] < b[1] end)
		gradient.sorted = true
	end
	--Return color on gradients border if value exceeds one
	if val <= gradient[1][1] then return gradient[1][2], gradient[1][3], gradient[1][4], gradient[1][5] end
	if val >= gradient[#gradient][1] then return gradient[#gradient][2], gradient[#gradient][3], gradient[#gradient][4], gradient[#gradient][5] end

	for i = 1, #gradient-1 do
		--find nearest gradient points
		local low, high = gradient[i], gradient[i+1]
		if val >= low[1] and val <= high[1] then
			--calculate relative position
			local pct = (val - low[1]) / (high[1] - low[1])
			--return color
			return low[2] + (high[2] - low[2]) * pct, low[3] + (high[3] - low[3]) * pct,
				low[4] + (high[4] - low[4]) * pct, low[5] + (high[5] - low[5]) * pct
		end
	end
end


local convert = {
	["Ä"] = "ä",
	["Ö"] = "ö",
	["Ü"] = "ü",
}
function Tools.StringLower(text)
	text = string.lower(text)
	for u, l in pairs(convert) do
		text = string.gsub(text, u, l)
	end
	return text
end