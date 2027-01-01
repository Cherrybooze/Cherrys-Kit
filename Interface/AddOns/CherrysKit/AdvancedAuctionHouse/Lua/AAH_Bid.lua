local Bid = {
	DisplayedItems = 8,
	SortMode = 0,
	SortItem = {
		[1] = "name",
		[2] = "level",
		[3] = "leftTime",
		[4] = "seller",
		[5] = "status",
	},
	SortFunc = {
		["60"] = "SortBidLess",
		["61"] = "SortBidMore",
		["62"] = "SortBuyoutLess",
		["63"] = "SortBuyoutMore",
		["70"] = "SortBidPPULess",
		["71"] = "SortBidPPUMore",
		["72"] = "SortBuyoutPPULess",
		["73"] = "SortBuyoutPPUMore",
	},
	List = {},
}
AAH.Bid = Bid

function Bid.OnLoad(this)
	AAH.Tools.SetHeader(AAH_BidHeaderPPU, AAHLocale.Messages.GENERAL_PRICE_PER_UNIT_HEADER)
    AAH.MoneyFrame.ResetMoney(AAH_BidListBidMoneyInput)
end

Bid.MAX_ROWS = 17 -- rows in the XML

-- Headers are anchored to the list's top centre; all but Item Name move right by half the extra width.
local MOVING_HEADERS = { Level = -165, LeftTime = -93, Seller = -6, Status = 97, PPU = 205, Price = 309 }

-- num = extra rows, value = extra height, extra = extra width (Cherry's Kit, AAH_Layout.lua)
function Bid.Resize(num, value, extra)
	value = value or 44 * num
	extra = extra or 0
	AAH_BidList:SetSize(803 + extra, 380 + value)
	Bid.DisplayedItems = math.min(8 + num, Bid.MAX_ROWS)
	for i = 1, Bid.MAX_ROWS do
		getglobal("AAH_BidListItem"..i):SetWidth(773 + extra)
		getglobal("AAH_BidListItem"..i.."Name"):SetWidth(150 + extra)
		if i > Bid.DisplayedItems then
			getglobal("AAH_BidListItem"..i):Hide()
		end
	end
	for name, x in pairs(MOVING_HEADERS) do
		local h = getglobal("AAH_BidHeader"..name)
		h:ClearAllAnchors()
		h:SetAnchor("TOP", "TOP", "AAH_BidList", x + extra / 2, 6)
	end
	Bid.ReadList()
end

function Bid.ChangeSortMode(this)
	local id = this:GetID()
	Bid.ClearSortIcons()
	if Bid.List.sortIndex == id or Bid.List.sortIndex == -id then
		Bid.SortMode = (Bid.SortMode + 1) % 4
	else
		Bid.SortMode = 0
	end
	if id == 6 or id == 7 then
        AAH.Tools.SetSortIcon(_G[this:GetName().."SortIcon"], Bid.SortMode)
	else
		if Bid.List.sortIndex == id then
			id = -id
            AAH.Tools.SetSortIcon(_G[this:GetName().."SortIcon"], 1)
		else
            AAH.Tools.SetSortIcon(_G[this:GetName().."SortIcon"], 0)
		end
	end
	Bid.SortList(id)
end

function Bid.ClearSortIcons()
	for _, name in ipairs({"Name", "Level", "LeftTime", "Seller", "Status", "PPU", "Price"}) do
		getglobal("AAH_BidHeader"..name.."SortIcon"):SetFile("")
	end
end

function Bid.SortList(index)
	Bid.List.sortIndex = index
	local i = math.abs(index)
	if i == 6 or i == 7 then
		table.sort(Bid.List.Items, AAH.Tools[Bid.SortFunc[i..Bid.SortMode]])
	else
		AAH.Tools.SortList(Bid.List.Items, Bid.SortItem[i], index < 0)
	end
	Bid.DrawList()
end

function Bid.BidSelection(this)
	if Bid.Selection then
		AAH.Pay.PayAuction(Bid.Selection, AAH.MoneyFrame.GetMoney(AAH_BidListBidMoneyInput), false, AAH.Pay.AuctionType.Bid)
	end
end

function Bid.BuySelection(this)
	if Bid.Selection then
		AAH.Pay.PayAuction(Bid.Selection, 0, true, AAH.Pay.AuctionType.Bid)
	end
end

function AAH.Events.AUCTION_BUY_UPDATE(this)
	AAH.Bid.ReadList()
end

local function readBid(i)
	local row = {}
	row.name, row.count, row.rarity, row.texture, row.level, row.leftTime, row.seller, row.status, row.moneyMode,
		row.bidPrice, row.buyoutPrice = GetAuctionBidItemInfo(i)
	if not row.name then
		return nil
	end
	local itemid, amount = AAH.Tools.MoneyAuction(row.name)
	if itemid then
		row.itemid, row.count = itemid, amount
	end
	AAH.Browse.Cache_CalculatePPU(row)
	return row
end

function Bid.ReadList()
	Bid.Rows = AAH.Tools.UpdateRows(Bid.Rows or {}, GetAuctionNumBidItems(), readBid) -- in the game's order
	Bid.List.Items = {}
	for i, row in ipairs(Bid.Rows) do
		Bid.List.Items[i] = row
	end
	local maxValue = #Bid.List.Items - Bid.DisplayedItems
	if maxValue > 0 then
		AAH_BidListScrollBar:SetMinMaxValues(0, maxValue)
		AAH_BidListScrollBar:Show()
	else
		AAH_BidListScrollBar:SetMinMaxValues(0, 0)
		AAH_BidListScrollBar:Hide()
	end
	if Bid.List.sortIndex then
		Bid.SortList(Bid.List.sortIndex)
	else
		Bid.DrawList()
	end
end

function Bid.DrawList()
	local value = AAH_BidListScrollBar:GetValue()
	local button, buttonName, info

	for i = 1, Bid.DisplayedItems do
		button = getglobal("AAH_BidListItem"..i)
		info = Bid.List.Items[value + i]
		button.index = value + i
		if info then
			buttonName = button:GetName()

			getglobal(buttonName.."Name"):SetText(info.name)
			getglobal(buttonName.."Name"):SetColor(GetItemQualityColor(info.rarity))
			SetItemButtonCount(getglobal(buttonName.."Icon"), info.itemid and 0 or info.count) -- a money auction's count is its amount
			SetItemButtonTexture(getglobal(buttonName.."Icon"), info.texture)

			getglobal(buttonName.."Level"):SetText(info.level)
			getglobal(buttonName.."LeftTime"):SetText(AAH.Tools.LocalTimeString(info.leftTime))
			getglobal(buttonName.."Seller"):SetText(info.seller)

			local priced = info.count > 0 and info.bidPrice > 0
			getglobal(buttonName.."PPUBid"):SetText(priced and AAH.Tools.FormatThousands(math.floor(info.bidppu)) or "")
			getglobal(buttonName.."PPUBuy"):SetText(priced and info.buyoutPrice > 0 and AAH.Tools.FormatThousands(math.floor(info.buyppu)) or "")

			if info.status then
				getglobal(buttonName.."Status"):SetText(AUCTION_HIGHEST_PRICE, 0, 1, 0)
			else
				getglobal(buttonName.."Status"):SetText(AUCTION_BID_EXCEED, 1, 0, 0)
			end

			MoneyFrame_Update(buttonName.."BidMoney", info.bidPrice, info.moneyMode or "copper")
			if info.buyoutPrice > 0 then
				getglobal(buttonName.."BuyoutMoney"):Show()
				MoneyFrame_Update(buttonName.."BuyoutMoney", info.buyoutPrice, info.moneyMode or "copper")
			else
				getglobal(buttonName.."BuyoutMoney"):Hide()
			end

			button:Show()
		else
			button:Hide()
		end
	end
	Bid.Select(Bid.Selection)
end

function Bid.List_IconClick(this,key)
	local info = Bid.List.Items[this:GetParent().index]
	if not info then return end
    if IsShiftKeyDown() and key == "LBUTTON" then
        GameTooltip:SetAuctionBidItem(info.auctionid)
        local item = AAH.ItemLink.GetItemDataFromTooltip()
        if item then
            local itemLink = AAH.ItemLink.GenerateLink(item)
            AAH.Tools.ChatEdit_AddItemLink(itemLink)
        end
    end

    Bid.Select(info)
end

function Bid.ListItem_OnClick(this)
	AAH_BidListBidMoneyInput.suggestFor = nil
	Bid.Select(Bid.List.Items[this.index])
end

-- info is a row of Bid.List.Items; it stays selected until its auction is over. The buttons work
-- only while the row can be seen.
function Bid.Select(info)
	if info and not info.auctionid then
		info = nil
	end
	Bid.Selection = info
	local visible
	for i = 1, Bid.DisplayedItems do
		local button = getglobal("AAH_BidListItem"..i)
		if info and Bid.List.Items[button.index] == info then
			button:LockHighlight()
			visible = true
		else
			button:UnlockHighlight()
		end
	end

	AAH_BidListBidButton:Disable()
	AAH_BidListBuyoutButton:Disable()
	if visible then
		AAH.MoneyFrame.SetMode(AAH_BidListBidMoneyInput, info.moneyMode)
		AAH.MoneyFrame.Suggest(AAH_BidListBidMoneyInput, info, AAH.Tools.CalcBidPrice(info.bidPrice))

		if not info.status then
			AAH_BidListBidButton:Enable()
		end
		if info.buyoutPrice > 0 then
			AAH_BidListBuyoutButton:Enable()
		end
	end
end
