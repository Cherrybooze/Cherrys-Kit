# Advanced AuctionHouse

Version **6.2.7** · Kit release **0.11.121** · [All addons / hub](../README.md)

**A bigger, smarter auction house: resizable window, an added-stats column, six filter dropdowns and stat ranges.**

Advanced AuctionHouse 6.0.2 by Mavoc, TellTod, Noguai and Graves, updated to 6.2.7 for Cherry's Kit. Saved searches, price history and settings carry over from 6.0.2.

<!-- requirements: tools/curseforge_pages.py writes this -->

> **Requires:** Cherry's Kit. The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\AdvancedAuctionHouse`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** installed alone, with just the hub, everything on this page works except the parts below. Each needs the addon named, and is missing until you install that addon too, or the full kit:
> - **Global Bank:** Global Bank's helper keeps a searchable cache of your auction searches
> - **zBag:** clicks in the bag work in the auction window
>
> **Original addon:** Advanced AuctionHouse 6.0.2 by Mavoc, TellTod, Noguai and Graves. If `Interface\AddOns\AdvancedAuctionHouse` is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to). Its saved searches, price history and settings carry over to this version.
>
> **Other addons:** AddonManager lists it when you have that addon.

<!-- end of requirements -->

## Updated in 6.2.7

**Every search gets its own answer.** The game makes a pause after each request, 4 seconds after a search and 6 after a next page, and the server one of 2 seconds after each answer. A search sent during either was dropped without a message, and the list of the search before came up as the new result. Searches and pages now wait for both, for the answer to a search you stopped, and for a purchase or a price history still on its way, and go out as soon as the game takes them. A minimum level alone finds items from that level on; the game itself takes it for a maximum. Auctions that are sold while the pages load no longer hold a search up.

**You buy what the question names.** A question pays for the auction it was opened for, also when another one was selected or another search was made in the meantime. If that auction is over, a message says so, its row goes and nothing is paid. After a buyout exactly that row leaves the list and the next one is selected. The suggested bid is always high enough for the game, and a bid you typed stays when the price changes.

**The Bids and Auctions tabs keep your selection.** Both lists move up when an auction ends. Bid, buyout and cancel go to the auction you clicked, or to none if it is gone. The last price you sold an item for comes back only in the currency it was in.

**Price histories** can't end up under another item any more, and their window opens only when you ask for it.

**Sorting and filters.** Sorting by a column the other way round is its exact reverse, equal rows keep their order, and auctions without a buyout come after the others. A keyword is found the way you type it, also with `+`, `(` or `.` in it. *Vendor profit* goes by the price of one item of a stack and leaves out auctions for diamonds. *Below average price* also works with **price per white** on, and for auctions of gold. A saved search starts while another one is still running.

**Titles, menus and messages fit.** The arrow of a sorted column stood on the letters of *Time Left*, *Last seen*, *Last price* and of longer titles in other languages; it stands beside them now. A closed filter menu shows a short name, such as *Below avg.* or *Dex min*, and its tooltip the whole one. On the Auctions tab, the two autofill menus show *Durchschnitt* and the Russian *Последняя* whole. A long message, such as the one about Global Bank's helper, wraps inside the list instead of running out of the window on both sides.

**Switched off in the hub, it keeps its data.** At logout the game writes only the saved tables an addon registered in that session and drops the others from the save file. This addon registered its tables once it had started, so one session with it switched off in `/ck` lost its settings, price history, last prices and saved searches. They are registered as the files load now. Simulated-client coverage only so far; it still needs an in-game check.

## Updated in 6.2.6

The hub dependency, standalone-addon compatibility and installation guidance are refreshed for this kit release. This package has a new patch version so the updated documentation never replaces different contents under the published 6.2.5 version.

## Updated in 6.2.5

The auction cache now removes an item when its auction ends, not only after two days.

## Updated in 6.2.4

Item-link parsing uses its own hidden, transparent `AAH_ItemLinkTooltip`. It no longer overwrites or hides `GameTooltip_SkillLevelUp`, which belongs to the game's TP-upgrade preview. The parser-isolation regression passes; the reported brief black flash when raising a skill from 0 to max has not been reproduced in this simulated environment and still needs an in-game retest.

## Updated in 6.2.3

Bid and sell list clicks select the row you actually clicked after scrolling; the green, yellow and orange stat filters no longer error on ordinary items; the bargain filter accepts a missing percentage; a stale buyout message no longer throws; and price-history queuing compares against a name set instead of rescanning the whole queue.

## Features

New in 6.2.2:

- Keep the clicked cached offer selected/highlighted through redraws, refiltering and scan completion so Target search remains usable.

- Fix cached-row rendering when native level-colour metadata is absent; show the Browse panel before binding tab data.

- **Search** and **Broad data** keep separate result lists. Search uses one native query with the original parameters and live bid/buyout controls. Broad data is a saved read-only quote browser with last-seen prices and minutes since observation.
- **Target search for this item** restores the quote's keyword/category/level scope as a fresh normal search. Native IDs from broad snapshots are never used for purchases; cached tooltips use the captured item link.
- **Broad search needs the Global Bank helper running.** Start it from the Global Bank Helper folder and leave its window open. The button may take about 30 seconds to become available. If it stays grey, update the helper, close its window and start it again.
- Only a temporary **per-character** `AAH_BroadOutbox` is registered. The shared root UI SaveVariables file never receives broad data. When the game writes the character file, the helper merges the ASCII outbox into `Interface/GlobalBankHelper/AAHBroadCache.json` and a game-readable `.lua` mirror, then removes the acknowledged outbox assignment with guarded atomic cleanup and a recoverable backup. The addon clears its acknowledged memory outbox too. Busy, changed and read-only files wait for retry; unrelated UI bytes remain intact.
- A helper clock expires quotes at two days. A completed repeat of the same scope removes unseen quotes from that scope; an unfiltered complete scan can remove all unseen quotes. Interrupted/capped scans preserve unseen entries. Helper-owned cleanup backups expire after two days. Identical item-link/seller/count/currency/price quotes share one fixture row; different prices remain separate.

- Broad-search progress is displayed below the footer status text, outside the item list.

- The separate Broad search button subdivides capped or stalled queries within your selected keyword/category scope. Normal Search leaves the parameters unchanged. Broad search fetches the initial result first (up to two 500-item batches), then accumulates unique auctions from the queued parts. A part whose answer does not come is asked for again until it is complete or you stop. Stat, price and rarity filters can narrow the cache while it fills. Stop or closing the auction window cancels scanning.
- Names view keeps two complete stat names per line, native stat colours and the original item-row height. Values view remains compact. No artificial name abbreviation.
- A native auction-session close leaves the cached browser open instead of hiding it. If the server closes the connection, network scanning pauses and resumes after talking to the auctioneer again. Explicit X/Escape still closes the window.


- All six added-stat slots remain visible without cutting colour codes; row text uses separate native lines.

- Left-click the Stats header to switch between named slots and values; right-click it to sort. The selection is saved. Hover for complete localized names and the native tooltip colours, with normalized values.

Also in 6.1.2:

- **Resizable window**: drag the corner grip; taller windows show more rows (Browse up to 16), wider ones give room to item names, stats and filters. The size is remembered.
- **Stats column**: each item's *added* stats by slot (the named stats that come off when it is sharded, up to 6), short and readable, like `1:Dex472+Patt1178`. Hover for full names and totals, right-click the header to sort by added Str+Dex+Sta+Int+Wis. Values are shown without the +20% power modifier bonus of items over 101 durability, so items compare fairly.
- **Dura column**: maximum durability, green over 101. Sortable.
- **Six filters as dropdowns** (two columns): Keyword, 1-6 stats, green/yellow/orange stats, Tier/Plus/Durability at least, pet eggs, vendor profit, below average price, **Stat at least** and **Stat at most** for every stat (together they make a range). Each filter has a red X to clear it. Typed filters like `$str/30` or `$maxstr/425` still work.
- **Rarity range**: two dropdowns, from Uncommon to Mythic and Item Shop (for example Epic to Legendary).
- **Alt+click** an auction to search for every auction of that item.
- **Kinder to the server**: never asks for two things at once, and waits for the game's and the server's own pauses before the next search or page, so none gets lost. Each tooltip is read once, so filter changes are about five times faster. Searches can now go past the server's first 20 pages when it reports more.
- **Settings window** anywhere, no auctioneer needed: Stats column, filter speed, pause between pages, price per white, average price suggestion, bid confirmation limit, price history tooltip, reset window size, defaults.
- Turn it off in Cherry's Kit to get the game's own auction window back. Safe with Reload UI.

From the original: browse with saved searches, bidding, selling with price suggestions, price history and more.

**Server limits:** Broad search narrows capped queries and keeps their results together. A visible progress bar shows overall progress through the known queries, alongside current native pages and queued counts; the total can grow as more parts are discovered. An identical-item group can still be capped by the server; it remains marked unresolved and is polled again every minute after its previous pages finish. A search or page that is not answered within 15 seconds is asked for again. Completion time depends on the server; closing the window stops scanning. `/aah probe` reports the current native query and combined scan separately.

## Chat commands

- `/aah`: settings window (the auction window itself opens at an auctioneer)
- `/aah help`: list of commands
- `/aah size reset`, `/aah size 1150 600`: window size
- `/aah stats off`: hide the Stats column
- `/aah pagedelay 8`: a longer pause between pages (0 = automatic, 6 seconds)
- `/aah probe`: what the addon sees in your client (send it with bug reports)

## Install

Requires the [Cherry's Kit hub](../README.md). Download ZIPs from [Releases](https://github.com/Cherrybooze/Cherrys-Kit/releases).

1. Install the full kit, or install the hub ZIP and this addon's ZIP.
2. Extract into your game's `Interface/AddOns/` folder, merging the `CherrysKit` folders. This addon must end up at `Interface/AddOns/CherrysKit/AdvancedAuctionHouse/`.
3. Remove any old separate copy from `Interface/AddOns/`, as described below.
4. Start the game or Reload UI. Open `/ck` to find this addon, then use `/aah` for its own controls.

### Addon-specific notes

- **Delete the old `Interface\AddOns\AdvancedAuctionHouse` folder.** While it is there, Cherry's Kit keeps this version turned off. Your saved searches and price history are kept.

## Bug reports

Write to **cherry** on the Runes of Magic Discord. Add the output of `/aah probe` if you can.

## Credits and licence

- **Advanced AuctionHouse 6.0.2 by Mavoc, TellTod, Noguai and Graves**, licensed under the **GNU General Public License v3**. Translations by Darwen, Ex Tempus, TBDjp, SilverWF, user313, adamich, Venice and others.
- Cherry's changes for the kit (resizable window, Stats and Dura columns, filter dropdowns and stat filters, rarity range, alt+click search, paging, settings window, kit switch, /aah commands) are offered under the same **GPL v3**, as that licence requires.
- Full GPL v3 text: [LICENSE.txt](LICENSE.txt) (the complete kit notices, also installed with the hub). Free, never to be sold.

## Support and contributions

This is a personal hobby project. Support and PR reviews are best effort, with no promised response time or release schedule. Feel free to modify it for your own setup. If you fix something that was broken, a focused pull request is welcome; ideally DM **cherry** on the Runes of Magic Discord about it too. Include what changed and what you tested in game. See the [contribution guide](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/CONTRIBUTING.md).
