# zBag

Version **5.07-ck23** · Kit release **0.11.121** · [All addons / hub](../README.md)

**Your bags your way: the game's own bags, one combined bag, or separate bags you place and shape yourself, with item search, slot numbers, sorting and an All bags window.**

zBag 5.07 by adisadicul, updated for Cherry's Kit.

<!-- requirements: tools/curseforge_pages.py writes this -->

> **Requires:** Cherry's Kit (hub 0.4.29 or later). The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\zBag`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** installed alone, with just the hub, everything on this page works except the parts below. Each needs the addon named, and is missing until you install that addon too, or the full kit:
> - **Global Bank:** a Global Bank button on the one-bag window
> - **Advanced AuctionHouse:** clicks in the bag work in the auction window
>
> **Original addon:** zBag 5.07 by adisadicul. If `Interface\AddOns\zBag` is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to).
>
> **Other addons:** AddonManager lists it when you have that addon. BagSearch 1.21, BagSort 1.05b, PocketMaid and Sol are built in, so delete any separate `BagSearch` or `BagSort` folder. The quick-sell filter is based on Lootomatic, which is a separate addon and can stay.

<!-- end of requirements -->

## Updated in 5.07-ck23

**The Always/Never Sell list stays.** The game kept the list only in sessions where the quick sell window was opened, so it was gone after most logouts. It is saved every time now, and each character has its own: after a character change, a character without a list no longer starts with the last one's. When an item matches both an *Always Sell* and a *Never Sell* entry, it is not sold, whichever stands first.

**Quick sell keeps what you told it to keep.** The *Don't sell if* options could miss an item with an extra line above its type, such as *Protected*, *Skill locked*, uses left or a time limit: its durability, level and type stayed unknown, so it was sold. zBag now reads tooltips with the game's own words, in every language. The *Legendary Rarity* box holds for everything rarer, too. *Ignore Don't Sell Options* no longer sells what is on your *Never Sell* list. Bags that the window doesn't show are left alone, and quick sell waits until a sort is done. Opening the quick sell window no longer changes the numbers in it, and names with a *%* work in the list.

**Quick delete stays off until you tick it.** With *Share bag settings across characters* turned off, a character without settings of its own had no value for some of them, and Alt + right click deleted items although its box was empty. Every setting has a value from the start now, and quick delete never takes what hung on your cursor before the click.

**Sorting leaves no gap.** In full bags, a sort could put two single pieces of the same item together on the way, which left an empty slot between the sorted items. Saving the sort options while a sort runs no longer starts a second one next to it, and the option lists show what you chose.

**Lighter in combat and while looting.** Every skill you used made up to 540 item slots look up their cooldown, even with all bags closed, and every looted item drew the open bags once or twice. Now only open bags follow cooldowns, and changes that come together are drawn once. The one bag's equipment slots no longer look at all your gear each time a buff comes or goes while the bag is closed.

**Text sizes show at once.** Slot numbers follow a new font size with the click, and so do stack counts and the letters on the buttons when you resize the window. They used to be drawn one step behind, and after each login the slot numbers had the wrong size until something changed them.

**Bags stay on the screen in a game window of another shape.** The game's screen is as wide as its window's shape makes it. In a narrower window than before, such as 4:3 after 16:9, bags that you had moved, the money box, *All bags* and the one-bag window could be out of sight. What was in the right half keeps its distance to the right edge now, so bags side by side stay side by side, and whatever would still be more than half out of sight goes to the edge, straight after you resize the game too. In the wide window everything is back in its place. *All bags* first opens left of the backpack where there is no room to its right.

**Nothing sticks out of the settings.** The word *Auto* behind the bank's pages in `/zb` ran over the edge of the window, and in the quick sell settings the German and Polish names of the *Always/Never Sell Config* button were longer than the button.

**The searches find *Ä*, *Ö*, *Ü* and *É*.** Typed in small letters, as in *öl*, a name that starts with one of these wasn't found, in the bags or in the bank.

**`/zb` opens the settings**, as this page says; it did nothing before. All three settings windows show the version.

**Polish, Russian and Traditional Chinese.** The Polish and Chinese texts didn't load at all because of misplaced quotation marks, and the Russian ones missed two stat lines of the game's tooltips. All eight languages load with all their texts.

All of this ran only in a simulated client so far. The in-game checks are SD3 to SD5, Z8 to Z19, TX4 and SH1 to SH3 in [TESTING.md](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/docs/TESTING.md).

## Updated in 5.07-ck22

**Stats on gear too, a colour per stat, an outline in the tooltip colour.** With the *Stats* tick on, a piece of gear (weapon, armour or jewellery) with stats gets the same label as a mana stone, and the bank's slots show the labels as the bags do. A single stat's short name has a colour per stat: strength and physical attack orange, dexterity and defense green, wisdom bright purple, intelligence and magical attack yellow, stamina and magical defense teal, every other stat white. Its icon also gets a 3 pixel outline, with a black pixel on each side, in the colour of the stat's tooltip line: bright orange for an orange stat, bright yellow for a yellow one, none for green. Stats of more than one kind (*2x* to *6x*) take the tooltip colours: the number in the rarer colour and the *x* in the other (an orange *2* and a yellow *x*). On gear only the tooltip lines in an orange, yellow or green stat colour count, so base attack, runes and set bonuses don't.

**Stat colours window.** **Stat colours...** in **/zb** (or **/zb colors**) opens a colour picker for each stat and a button back to these defaults; `/zb color str ff8800` sets one by hex.

**Stats counted from the item link.** A stone's or a piece of gear's stats are counted from its item link, so a single stat that adds two tooltip lines, such as *Furiousness of the Righteous*, counts as one stat and shows both names stacked (*Sta* over *Str*). The German client's stat names get short names too. Labels have a thick black outline and shrink to fit inside the outline at any window size.

## Updated in 5.07-ck21

**Item shop bank next to the bank.** With *Use one bank (classic zBag)*, tick *Item shop next to bank (zBag)* in **/zb** and the item shop bank's 100 slots open in their own box, attached to the right side of the bank window, with as many slots on a row as the bank. It moves with the bank, and the bank search box sits under it. It needs bank tab 6 ticked. *Lock resize* for Cherry's bags moved down to the *Hide default backpack* row to make room.

**Equipment next to the bag.** With one bag (classic zBag) and *Show equipment slots* on, tick *Next to bag (zBag)* beside it in **/zb**: the 21 equipment slots open in their own box attached to the right side of the bag, in one column when the bag has 21 rows or more, else in two (the first slots on the right). The box is a snug fit, level with the bag's slots. The bag then ends right after its last row of slots, without the equipment rows and padding at its bottom.

**Stats on bag icons.** Tick *Stats* beside the bag search box and a mana stone with one stat shows that stat's short name on its icon (*str*, *stam*, *dex*, *patt*), each main stat in its own colour (str red, stam orange, dex green, int blue, wis light blue, patt pink, matt purple, def grey, mdef teal), and one with more stats shows how many (*2x* to *6x*). It works in every bag layout and turns off again with the same tick. zBag reads each item's tooltip once, a few at a time, so items it hasn't seen yet show their stats a moment later.

**Steady slot numbers on mouseover.** With *Numbers on mouseover only*, a slot's number is now ready at its size before the mouse gets there, so it no longer shows big for a moment and then shrinks.

**Slot number font size works.** The *Slot number font size* - and + buttons now change the numbers' size in game. The game only takes a new font size after the text changes, so zBag now sets it the way its own settings button does.

## Updated in 5.07-ck20

**Slot number settings side by side.** In **/zb**, *Numbers on mouseover only* now sits right next to *Show bag slot numbers (1-180)*, and the row under it has *Slot number font size* with - and + buttons (6 to 20, default 8) for the bag and bank numbers. The font size buttons were in earlier versions too but never showed up in the window. *Reset bag positions* moved to the bottom row. Mouseover only stays on by default.

## Updated in 5.07-ck19

**Slot numbers on mouseover.** A new tick in **/zb**, *Numbers on mouseover only*, is on by default: a bag or bank slot shows its number only while the mouse is over it. Untick it to see every number all the time, as before. It works in every bag and bank layout. With the game's own bag and bank window, the number comes and goes with the game's item tooltip, checked 20 times a second while one is showing, so a slot the game shows no tooltip for (it may be an empty one) shows no number there.

**Clean and dirty mana stones.** Type *#clean* in the search box, the whole text, to light up only mana and fusion stones with no stats on them, or *#dirty* for the ones that have stats. zBag reads this from the item link, so it shows straight away.

## Updated in 5.07-ck18

**Search by stat.** The search box in every layout, and the bank's, also finds items by the stats on their tooltip. Type a stat name such as *stamina*, *dexterity* or *physical attack* and every item with a line like "Stamina +12" lights up; numbers aren't part of the search. Item names still match straight away. zBag reads each item's tooltip once, a few per moment after you stop typing, and remembers it, so the stat matches appear a moment later and searching again costs nothing. It counts lines with a + or - number, so a plain "Requires level 50" isn't a stat. `/zb probe` shows how many items it knows.

## Updated in 5.07-ck17

**A smaller file to read at login.** The slot numbers on the 220 bag and bank buttons share one template, so `zBagKit.xml` went from 229 KB to 123 KB with the same buttons.

## Updated in 5.07-ck16

One bag and one bank keep the game's own backpack and bank window out of view. If another addon or the game puts them back on screen while zBag is open, zBag moves them away again instead of showing both windows side by side.

## Updated in 5.07-ck15

Lighter while you play. Item slots no longer run an empty script on every frame (each open slot did), the bag sorter's timer runs only while a sort is in progress, and the checks that keep the bag and bank windows in step run 20 times a second instead of on every frame. Resizing a bag still follows the mouse every frame, and sorting still moves an item every frame.

## Updated in 5.07-ck14

Unrelated backpack/bank refreshes no longer dismiss the shared stack-split number dialog. Hiding zBank does not cancel a split in the still-open backpack. Confirmation validates the original slot/index/link, lock state and current amount, so a replaced/remapped stack is not split accidentally. Shift-drag/receive-drag follows the existing pickup path rather than reopening a split prompt.

Slot numbers default to **8 points**, about **40% smaller** than the old 13-point labels. The **Font size −/+** controls beside the slot-number options in **/zb** choose **6–20** for bag and bank labels; classic item scaling also applies. Stock, classic, Cherry's and All-bags labels share this setting, which follows the existing shared/per-character profile. Stack counts retain their normal size. Native split interaction and label readability still need an in-game check.

## Updated in 5.07-ck13

The bank XML now passes actual elapsed time to its **0.2-second** refresh timer, targeting about **five refreshes per second** independently of FPS. Frame overshoot is retained; a stall causes one refresh rather than a catch-up burst. Showing the bank still refreshes immediately.

Sorting retains the earlier pass-level rebuild reduction, the necessary rebuilds after swaps, and the exit when a pass makes no changes. Attribute lists are sorted once at build time. The lookup tables are not assumed valid after a swap; live bank sorting still needs an in-game check.

## Features

- **Three layouts, switch any time** (applies straight away):
  - *Individual bags (stock+search)*: the game's own bag window, one page per bag, with search added.
  - *One bag (classic zBag)*: all bags in one frame.
  - *One bag (Cherry's)*: each bag opens as its own plain box. Drag a bag anywhere and drag its corner to reshape it (narrower = more rows). Bag I has the search box under it, and B opens and closes them all. *Lock resize* keeps the shapes.
- **Choose the bank separately**: tick **Use one bank (classic zBag)** for zBag's bank, or leave it unticked for the game's bank. It works with any bag layout.
- **Share bag settings across characters** is on by default. Turn it off for separate settings per character. Your existing shared and separate settings are kept when you switch. On the first upgrade, the settings loaded on that character become the initial shared setup. The quick-sell item filter remains separate for each character.
- **Auto bag and bank pages** (optional): rented pages show while their rent is running and hide once it runs out.
- **Item search** in every layout (BagSearch), by item name or by stat name (*stamina* finds every item with a stamina line), and *#clean* or *#dirty* for mana stones without or with stats.
- **Slot numbers**: an optional see-through number (1 to 180) in the upper-left corner of the bag or bank slot under the mouse, or of every slot.
- **All bags window**: all six bags in one window that you can drag anywhere. "Reset bag positions" puts it, the Cherry's bags and the money box back.
- **Hide default backpack** (optional, individual bags): B opens All bags instead.
- **Money box** (optional): gold, diamonds and rubies in a small box of its own that stays on screen and can be dragged anywhere.
- **Bag sorting** by up to five rules (BagSort) and **quick sell** at a merchant, with *Always Sell* and *Never Sell* lists (based on Lootomatic): two buttons on the one-bag window (classic zBag). Shift + click on either opens its options.
- Fixes zBag's old bug that left an empty row above the equipment when the last bag row was full.
- Hover help on every option. Safe with Reload UI.
- Works with **Global Bank**: its button sits just above the top right of zBag's one-bag window.

## Chat commands

- `/zb`: zBag settings window
- `/zb all`: open or close the All bags window (works in macros)
- `/zb help`: list of commands
- `/zb probe`: checks for bug reports (open your bag, and the bank if you can, first)

## Install

Requires the [Cherry's Kit hub](../README.md). Download ZIPs from [Releases](https://github.com/Cherrybooze/Cherrys-Kit/releases).

1. Install the full kit, or install the hub ZIP and this addon's ZIP.
2. Extract into your game's `Interface/AddOns/` folder, merging the `CherrysKit` folders. This addon must end up at `Interface/AddOns/CherrysKit/zBag/`.
3. Remove any old separate copy from `Interface/AddOns/`, as described below.
4. Start the game or Reload UI. Open `/ck` to find this addon, then use `/zb` for its own controls.

### Addon-specific notes

- **Delete the old `Interface\AddOns\zBag` folder** (and any separate `BagSearch` or `BagSort` folders). While an old copy is there, Cherry's Kit keeps this version turned off.

## Bug reports

Write to **cherry** on the Runes of Magic Discord. Add the output of `/zb probe` if you can.

## Credits and licence

- **zBag 5.07 by adisadicul** (also credited as jrmstuff), from rom.curseforge.com/projects/zbag. The zBag code has no licence statement, so its copyright stays with its authors and is not covered by the GPL.
- **BagSearch 1.21 by Doc Saintly**, under **Creative Commons Attribution-NonCommercial-NoDerivs 3.0**. Included unchanged.
- **Quick-sell item filter**, based on **Lootomatic by PetraAreon**, under **Creative Commons Attribution-NonCommercial-ShareAlike 3.0**. Cherry's changes to it are under the same licence.
- **BagSort 1.05b and the Sol 1.34 library by Alleris** (no licence statement; copyright Alleris). **PocketMaid** (author not named in the files).
- Cherry's additions (layouts, Cherry's bags, Auto pages, slot numbers, All bags window, money box, kit integration) are offered under the **GNU GPL v2**.
- **Because of the NonCommercial licences above, zBag and Cherry's Kit must never be sold.**
- Full licence texts: [LICENSE.txt](LICENSE.txt) (the complete kit notices, also installed with the hub).

## Support and contributions

This is a personal hobby project. Support and PR reviews are best effort, with no promised response time or release schedule. Feel free to modify it for your own setup. If you fix something that was broken, a focused pull request is welcome; ideally DM **cherry** on the Runes of Magic Discord about it too. Include what changed and what you tested in game. See the [contribution guide](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/CONTRIBUTING.md).
