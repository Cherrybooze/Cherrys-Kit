local Pay = {
    AuctionType = {
        Browse = 0,
        Bid = 1,
    },
    Current = {},
}
AAH.Pay = Pay

-- A broad quote's key and an old native generation are never auction IDs.
-- Check again when a confirmation popup is accepted: another search may have
-- replaced the native result table while the popup was open.
local function canPayBrowse(item)
    local browse = AAH.Browse
    if AAH.Main and AAH.Main.sessionOpen == false then return false end
    if item.readonly or item.cacheEntry or item.auctionid == nil then return false end
    if browse.Scan.broad or browse.Scan.byId[item.auctionid] ~= item then return false end
    return item._nativeGeneration == browse.NativeGeneration
end

-- The game takes an auction that is over out of its lists without a word: paying for a search
-- result would then do nothing, paying for an own bid would hit the auction that moved up.
local function canPay(item, typeAuction)
    if typeAuction == Pay.AuctionType.Browse then
        if not canPayBrowse(item) then return false end
        if AAH.Browse.IsLive(item) then return true end
        AAH.Browse.RemoveAuction(item.auctionid)
    else
        AAH.Bid.ReadList()
        if item.auctionid then return true end
    end
    AAH.Tools.AuctionOver()
    return false
end

-- A question keeps its own payment: another one can be asked, or a small bid sent, before it is
-- answered.
local function keepPayment(this)
    this.payment = Pay.Current
end

function Pay.InitPopups()
    StaticPopupDialogs["AAH_BID_NORMAL"] = {
        text = TEXT("BUYOUT_CONFIRMATION"),
        button1 = TEXT("AUCTION_BID"),
        button2 = TEXT("CANCEL"),
        OnShow = function(this)
            keepPayment(this)
            MoneyFrame_Update(this:GetName().."MoneyFrame", Pay.Current.Bid, Pay.Current.Currency)
        end,
        OnAccept = function(this)
            Pay.Send(this.payment)
        end,
	    hasMoneyFrame = 1,
        hideOnEscape = 1,
    }
    StaticPopupDialogs["AAH_BID_PASSWORD"] = {
        text = TEXT("BID_PASSWORD"),
        button1 = TEXT("ACCEPT"),
        button2 = TEXT("CANCEL"),
        OnShow = keepPayment,
        OnAccept = function(this)
            local Pass = getglobal(this:GetName().."EditBox")
            Pay.Send(this.payment, Pass:GetText())
            Pass:SetText("")
        end,
        OnHide = function(this)
		    getglobal(this:GetName().."EditBox"):SetText("")
	    end,
        hasEditBox = 1,
        passwordMode = 1,
        hideOnEscape = 1,
    }
    StaticPopupDialogs["AAH_BUYOUT_NORMAL"] = {
        text = TEXT("BUYOUT_CONFIRMATION"),
        button1 = TEXT("ACCEPT"),
        button2 = TEXT("CANCEL"),
        OnShow = function(this)
            keepPayment(this)
            MoneyFrame_Update(this:GetName().."MoneyFrame", Pay.Current.Buy, Pay.Current.Currency)
        end,
        OnAccept = function(this)
            Pay.Send(this.payment)
        end,
        hasMoneyFrame = 1,
        hideOnEscape = 1,
    }
    StaticPopupDialogs["AAH_BUYOUT_PASSWORD"] = {
        text = TEXT("BUYOUT_CONFIRMATION_PASSWORD"),
        button1 = TEXT("ACCEPT"),
        button2 = TEXT("CANCEL"),
        OnShow = function(this)
            keepPayment(this)
            MoneyFrame_Update(this:GetName().."MoneyFrame", Pay.Current.Buy, Pay.Current.Currency)
        end,
        OnAccept = function(this)
            local Pass = getglobal(this:GetName().."EditBox");
            Pay.Send(this.payment, Pass:GetText())
            Pass:SetText("")
        end,
        OnHide = function(this)
		    getglobal(this:GetName().."EditBox"):SetText("")
	    end,
        hasEditBox = 1,
        passwordMode = 1,
        hasMoneyFrame = 1,
        hideOnEscape = 1,
    }
end

-- A question of the same kind that is still open makes way first, so that this one is set up anew.
local function ask(question, name)
    if StaticPopup_Hide then StaticPopup_Hide(question) end
    StaticPopup_Show(question, name)
end

function Pay.PayAuction(item, moneyBid, moneyIsBuyout, typeAuction)
    if item == nil or moneyBid == nil or moneyIsBuyout == nil or typeAuction == nil then return end
    if not canPay(item, typeAuction) then return end

    Pay.Current = {
        Item = item,
        Type = typeAuction,
        Bid = not moneyIsBuyout and moneyBid or nil,
        Buy = item.buyoutPrice,
        Currency = item.moneyMode,
    }

    if moneyIsBuyout then
        if item.buyoutPrice > GetPlayerMoney(item.moneyMode) then
            StaticPopup_Show("BUYOUT_ALERT")
        else
            if item.moneyMode == "account" then
                ask("AAH_BUYOUT_PASSWORD", item.name)
            else
                ask("AAH_BUYOUT_NORMAL", item.name)
            end
        end
    else
        if moneyBid > GetPlayerMoney(item.moneyMode) then
            StaticPopup_Show("BUYOUT_ALERT")
        else
            if item.moneyMode == "account" then
                ask("AAH_BID_PASSWORD", item.name)
            else
                if moneyBid >= AAH_SavedSettings.BidAlertLimit then
                    ask("AAH_BID_NORMAL", item.name)
                else
                    Pay.Send(Pay.Current)
                end
            end
        end
    end
end

-- Bid nil = the buyout price.
function Pay.Send(payment, pass)
    local item, bid = payment.Item, payment.Bid
    if not canPay(item, payment.Type) then return end
    if payment.Type == Pay.AuctionType.Browse then
        if not bid or payment.Buy > 0 and bid >= payment.Buy then -- the game makes a purchase of it
            AAH.Browse.ExpectBuyout(item)
        end
        AuctionBrowseBuyItem(item.auctionid, bid, pass)
    else
        AuctionBidBuyItem(item.auctionid, bid, pass)
    end
end

Pay.InitPopups()
