# Cherry's Bar

Version **1.1.12** · Kit release **0.11.121** · [All addons / hub](../README.md)

**Full-width information bars at the top of the screen, the bottom, or both. A fork of XBar III, with bars and settings in the spirit of Titan Panel.**

<!-- requirements: tools/curseforge_pages.py writes this -->

> **Requires:** Cherry's Kit (hub 0.4.23 or later). The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\CherrysBar`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** installed alone, with just the hub, everything on this page works except the parts below. Each needs the addon named, and is missing until you install that addon too, or the full kit:
> - **Cherry's KittyCombo:** the Kitty mode display
> - **Global Bank:** the Clock shows the real time, from Global Bank's Chrome extension
>
> **Original addon:** XBar III by matif and Bussdee. If `Interface\AddOns\XBar` is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to).
>
> **Other addons:** Its Performance display times the update loops of other addons it finds, kit or not, including Lootomatic. It only reads their names, so none of them are needed.

<!-- end of requirements -->

## Updated in 1.1.12

**The bottom bar keeps the whole interface lifted.** After every loading screen, at login too, Cherry's Bar mistook its own lift for one that hadn't worked. It let the interface down again and moved only the game's own frames, so other addons' frames along the bottom ended up under the bar. It now compares the interface with the screen before it changes anything. Frames that it moves one by one, on the top bar for example, no longer creep a little further each time.

**A press counts where it ends.** Press on *Log out*, slide off and let go, and nothing happens. Until now that logged you out, and the same went for every display, menu row, pin and lock. A menu stays where it opened while **Move left**, **Move right** or the other bar moves its display, so you can click them again and again, and it never runs off the screen's edge. A menu that the mouse never visits closes when you leave the bar.

**Auto-hide lets go and holds on.** A bar that came out because the mouse brushed the screen's edge tucks away again; it used to stay until you touched it. Turning auto-hide on with the pin keeps the bar out while the mouse is on it.

**Session figures of this character.** A level-up counts towards the XP of this session, and a class swap doesn't. Gold, XP and mail start over when you log in with another character, instead of counting the difference between the two as earned or spent. *Kills* no longer counts friends who die in front of you.

**Mail from before you logged in.** The Mail display starts with the number of unread mails that the game reports at login. It keeps that number and the list of sold items over a Reload UI.

**Guild, reputation and currencies.** With groups turned on in the guild window, each group counted as a member. Now only members count, and when a closed group hides some, the number gets a **+** and the tooltip says why. Reputation, Phirius Shells, Proofs of Myth and the other point currencies follow as soon as they change.

**Also fixed**

- A new **Text size** shows at once, not only after a display's text has changed.
- A text you typed in `/cbar` but haven't applied stays there when you tick something else.
- **Reset** and `/cbar reset` keep your time played and kills, which are counts and not settings.
- The Damage tooltip lists only what is being counted, and says so.
- `/cbar perf` times the parts of every current kit addon.

All of this ran only in a simulated client so far. The in-game checks are BA1 to BA14 in [TESTING.md](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/docs/TESTING.md).

## Features

- **Top bar, bottom bar or both.** Only the top bar shows at first. Each bar has its own style, opacity and auto-hide. `/cbar top`, `/cbar bottom` and `/cbar both` switch quickly.
- **Nineteen displays**, each on the top bar, the bottom bar or hidden, and on the left or right: Kitty mode (with Cherry's KittyCombo), Menu (the game's windows and settings), Experience, Bags, Gold, Currencies, Mail, Performance, Clock, Location, Friends, Guild, Ammo, Durability, Damage, Daily quests, Class, Gathering and Volume. The first few show at first; the rest are one click away.
- **Coordinates on the bar.** Tick **Show coordinates on the bar** in Location's right-click menu, or in `/cbar` with Location picked. The position updates once a second while you move.
- **Server name with the clock.** Tick **Show server name with clock** in the Clock's right-click menu, or in `/cbar` with Clock picked. The Clock widens to fit the name.
- **Your own text.** Every display's text can be rewritten with tokens, such as `[FREE]` for free bag slots, `[GPH]` for gold per hour or `[TTL]` for time to level. `/cbar` lists the tokens of the display you pick.
- **Seven styles:** Ironstone, Blacksteel, Froststeel, Darkwood, Verdant, Arcane and plain Slate, with a matching set of icons.
- **Auto-hide** per bar: it tucks away and comes back when the mouse reaches the screen's edge.
- **Drawn under the game.** The portrait, housing controls, target, buffs and minimap stay on top and stay where they are. Each bar has a **Clear left** and **Clear right** distance, so the top bar's displays start past the portrait and housing controls and stop short of the buffs and minimap.
- **The bottom bar lifts the whole interface** by its height and fits underneath: the action bars, chat, cast bar, bags and other addons' frames along the bottom all rise together.
- **Move frames**, per bar, controls that lift. It is on for the bottom bar. On the top bar it is off, and turning it on moves the portrait, target, buffs and minimap below the bar. The addon can also hide the game's menu bar, XP bar and damaged-gear figure.
- **Light:** displays read the game only on its events or slow timers, and only when something they show can have changed. Bursts of events become one redraw, ticks are four times rarer in combat, and displays you hid do nothing at all.

## With Cherry's KittyCombo

The **Kitty mode** display takes over Kitty's "Mode:" plate, showing the mode's picture and name on the bar. Click it to pick a mode. While the display is on a bar the plate stays hidden. Hide the display, turn off its bar or turn Cherry's Bar off, and the plate comes back if "Show current mode" is ticked in Kitty.

## Moving displays

There are three ways, and they all do the same thing:

1. **In `/cbar`:** the window shows a map of both bars and the displays not shown. Drag a display to another place or row, or click it and use **< Left**, **Right >**, **To top bar**, **To bottom bar** and **Hide**. Sending a display to a bar that is off turns that bar on.
2. **On the bars:** click **Unlock to drag on the bars** in `/cbar`, or type `/cbar unlock`. Displays get a grip and can be dragged along a bar or to the other bar. Click the lock at the bar's right end when you are done. A click without dragging still does the display's job.
3. **With right-click:** right-click a display for Move left, Move right, the other bar and Hide. Right-click an empty part of a bar for a tick list of every display.

## Chat commands

- `/cbar`: options window
- `/cbar top`, `/cbar bottom`, `/cbar both`: which bars show
- `/cbar unlock`, `/cbar lock`: drag displays on the bars, or stop
- `/cbar reset`: every setting back to its default; time played and kills stay
- `/cbar perf`, `/cbar perf 120`, `/cbar perf stop`: records frame times, Lua memory and addons' per-frame cost, for 60 seconds unless you say otherwise, then prints them to chat. Reload UI saves the result in `CherrysBar_DB.perf`.
- `/cbar probe`: checks what this game client offers
- `/cbar help`

## Limits

The game gives addons no real time. The Clock shows your time online until the hub's clock knows the time, which takes the Global Bank for RoM Chrome extension: start Chrome or open the daily reward page once, and it lasts until Windows restarts.

The tests use a simulated client. These may need changes after the [in-game checks](../../../../docs/TESTING.md):

- The clear distances come from the installed client's layout at the default size. On a small screen or with frames you have moved, the displays may need other values. The target frame sits in the middle of the clear stretch, over any display there.
- The lift works by raising the bottom edge of the frame the whole interface hangs from. If the client ignores it, the addon notices and moves the game's own bottom frames one by one instead, which leaves other addons' frames where they are. `/cbar probe` says which is in use. Frames anchored to the middle of the screen rise by half the bar's height.
- Moving the game's frames relies on the client reporting where a frame is anchored. `/cbar probe` shows how many it could move.
- Text widths use the same measuring trick as Cherry's Chat. If displays overlap or gap, send the probe's width list.
- Several game calls come from XBar III's 2010 client. A call the client has dropped shows up as an error in the probe, and that display keeps its old text. Map coordinates use the same call as the game's minimap but have not been seen on the bar yet. Volume's call has not been seen working in every case.
- Mail starts with the unread mails that the game reports at login, adds one for each new mail, and goes back to 0 when you open the mailbox, whether you read them or not. It counts nothing while the display is on neither bar.
- Guild counts what the game's list holds. Members of a group that is closed in the guild window are not in it.

If you still have XBar installed, Cherry's Bar stays off until you delete `Interface\AddOns\XBar`, because the two would draw over each other.

## Credits and licence

- Forked from **XBar III** by **matif** and **Bussdee**, based on **XBar** by **nigr(A)ngelus**, with thanks to aveng3r, Havorn, Slayblaze, ArcticXWolf, Caelin and Mavoc.
- The bars and settings follow the ideas of **Titan Panel** for World of Warcraft by the **Titan Panel Development Team**. Its licence does not allow modified copies, so Cherry's Bar contains none of its code or pictures, and Titan Panel has not endorsed it.
- Bar styles and icons are Cherry's **Studio Panel Assets**, made for this addon with Titan Panel's art as a style reference only.
- Offered under **CC BY-NC-SA 3.0**, like XBar, not the GPL. See [LICENSE-CherrysBar.txt](LICENSE-CherrysBar.txt). The kit's combined notices are in [LICENSE.txt](LICENSE.txt). Free, never to be sold.
