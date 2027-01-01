# Cherry's Grid

Version **1.1.7** · Kit release **0.11.121** · [All addons / hub](../README.md)

**Compact party and raid frames in the look of WoW's Grid. Click a member to run a Cherry's KittyCombo kitty on them.**

<!-- requirements: tools/curseforge_pages.py writes this -->

> **Requires:** Cherry's Kit. The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\CherrysGrid`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** installed alone, with just the hub, everything on this page works except the parts below. Each needs the addon named, and is missing until you install that addon too, or the full kit:
> - **Cherry's KittyCombo:** run a kitty when you click a frame
>
> **Original addon:** GridCliqueIt by Skaryon, Jacobian and odie2. If `Interface\AddOns\GridCliqueIt` is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to). Cherry's Grid is new code that follows its design, and the two would draw the same raid frames.

<!-- end of requirements -->

## Updated in 1.1.7

**The frames stay where they are when you change "Grow from".** Picking another corner used to move them by their own width or height, sometimes off the screen. `/grid reset` and **Move to the middle of the screen** now put them in the middle, whichever corner they grow from.

**They stay on the screen in a game window of another shape.** In a narrower window than before, such as 4:3 after 16:9, frames from the right side were beyond its edge. Frames that would be more than half out of sight go to the edge now, straight after you resize the game too, and back to their place in the wide window.

**Options go where you see them.** With separate profiles for solo, party and raid, the Debuffs and Buffs pages could still write into the profile you had before your group changed; they follow the one in use now, and an open window shows it. On the Clicks page, **All classes** shows and changes the bindings for all classes, and says so when this class has its own on that button. **Create** takes a new profile's name without pressing Enter first.

**Members.** The mana bar for augurs and druids comes and goes when a member swaps classes. A raid slot that gets another player no longer flashes red for damage, and with two pets of the same name only the one you target is marked. The HoT timers line makes no new tables. All of this has simulated-client coverage and still needs an in-game check.

**Lines of text in the options are no longer cut off.** The explanations, the line that says what a click does and the credits ended in `...` after half the row; they use all of it now.

**Mouse 4 as a game keybind says where it works.** The game only passes Mouse 4 on over windows that react to a mouse press themselves, such as Grid's options. Over other windows, buttons and the 3D world no addon hears of it, although the option promised windows and buttons. To bind it, click a slot in Key Bindings and press Mouse 4 over Grid's options: every row reacts to it now, and you can drag the window by them. For a skill you use anywhere, map Mouse 4 to an unused key in your mouse's software and bind that key.

## Updated in 1.1.6

**Much less memory churn in fights.** Drawing a member no longer makes new tables, and the member list only rebuilds when someone or a setting changed. In a simulated 36-member raid with every member redrawn ten times a second, about 580 KB of new memory a second fell to almost nothing. `CherrysGrid.xml` went from 598 KB to 105 KB, so the game has less to read at login. The frames, clicks and colours are the same.

## Updated in 1.1.5

Mouse 4 is now one of the click buttons on your frames, with any mix of Shift, Ctrl and Alt. A new check box on the Clicks page, **Use Mouse 4 as a game keybind**, is off by default and changes nothing outside Grid until you tick it. Ticked, Mouse 4 shows in the game's Key Bindings window and runs what you bind there, or a slash command typed on the Clicks page, while the cursor is over a window that reacts to a mouse press, such as Grid's options. The game doesn't tell addons about it over other windows, buttons or the 3D world, and it acts as one press. Over Grid's own frames, Mouse 4 follows Grid's click bindings. Mouse 5 never reaches the game: map it to an unused key in your mouse's software and bind that key.

## Updated in 1.1.4

Less memory churn in fights: damage and heal flashes fade 20 times a second and reuse their tables, and marking members for a redraw or waiting 2nd click actions no longer make new lists on every frame. Members still redraw ten times a second.

## Updated in 1.1.3

Direct spells and ordinary macro lines preserve the old target through a verified player/party/raid/pet/focus unit ID, or a verified temporary stash in an empty focus slot. Existing focus slots are preserved. If neither path is available, the action is skipped before changing your target and a message explains why. Failed target switches skip the action; failed restoration is reported explicitly. No undocumented last-target API or name/GUID targeting is assumed.

The roster is scanned once for startup, a periodic roster refresh or an explicit layout refresh. Layout reuses that scan, and group-profile selection happens before it. Saved profiles and click bindings retain their format.

Target preservation still depends on the client's native calls and the old unit remaining available. Arbitrary delayed Lua/macro target changes after the synchronous click finishes are outside this restoration scope. Kitty actions retain KittyCombo's existing `attackOn` path; native input and restoration need an in-game check.

## Features

- **One square per member**, coloured by class, filling bottom to top (or left to right): up to 36 raid members plus pets. Group by raid group, class, raid role or not at all, and grow from any corner.
- **Default layout**: the name is centred, health percentage is at the upper left, missing health is at the top, tracked buffs are at the upper right, and debuffs run along the lower edge. The tracked-buff lists use English names by default; edit them for other client languages.
- **Indicators like Grid's**: coloured border, four corner squares, a centre icon, three text lines, bar colour, fading, and a flash on big hits and heals. Health percent shows by default.
- **Every status can go to any indicator**, with a priority: health deficit, dead, offline, low health or mana, target, leader, raid role, raid icon, debuffs, heals over time, shields, salves, casting, and your own buff and debuff watches.
- **Debuffs your way**: all, only listed, or all except listed (names or IDs), a hide list, an "important" list that also lights the border, a maximum time and a no-permanent switch, plus a small debuff row.
- **Click-casting with kitties**: every mouse button and wheel direction, with any mix of Shift, Ctrl and Alt, can target, assist, open the member menu, follow, run a kitty, run a macro or cast a spell. A binding can do two things in a row (for example "Target, then Kitty: heal"), with a delay. Bindings are kept per class pair. The kitty runs on the member you click and your own target comes back.
- **Profiles** chosen per character for solo, party and raid. Lock the frames to hide the tab.
- `/grid test` shows 36 made-up members so you can set everything up alone.

**Still being tested in game:** the game reports a distance of 0 for everyone so far, so range fading doesn't work yet. Mouse buttons and the wheel are confirmed working.

## Chat commands

- `/grid`: options window (also right click the tab above the frames)
- `/grid test`: show 36 made-up members; again to stop
- `/grid lock`, `/grid unlock`: lock or unlock the frames
- `/grid reset`: put the frames in the middle of the screen
- `/grid probe`: checks range, mouse buttons, menus and KittyCombo (send it with bug reports)

## Install

Requires the [Cherry's Kit hub](../README.md). Download ZIPs from [Releases](https://github.com/Cherrybooze/Cherrys-Kit/releases).

1. Install the full kit, or install the hub ZIP and this addon's ZIP.
2. Extract into your game's `Interface/AddOns/` folder, merging the `CherrysKit` folders. This addon must end up at `Interface/AddOns/CherrysKit/CherrysGrid/`.
3. Remove any old separate copy from `Interface/AddOns/`, as described below.
4. Start the game or Reload UI. Open `/ck` to find this addon, then use `/grid` for its own controls.

### Addon-specific notes

- **Delete the old `Interface\AddOns\GridCliqueIt` folder** if you have one. While it is there, Cherry's Kit keeps this version turned off.
- Needs **Cherry's KittyCombo** 1.7.5 or later to run kitties on a member (older versions work by swapping your target around the kitty). Everything else works without it.

## Bug reports

Write to **cherry** on the Runes of Magic Discord. Add the output of `/grid probe` if you can.

## Credits and licence

- Written by Cherry for Cherry's Kit, under the **GNU GPL v2**.
- Its design and feature set follow **Grid** for World of Warcraft by **Maia, Pastamancer and Phanx**, and **GridCliqueIt** for Runes of Magic by **Skaryon, Jacobian and odie2**. Cherry's Grid is a new implementation: it contains no code, pictures or other files of either addon.
- Full licence texts: [LICENSE.txt](LICENSE.txt) (the complete kit notices, also installed with the hub). Free, never to be sold.

## Support and contributions

This is a personal hobby project. Support and PR reviews are best effort, with no promised response time or release schedule. Feel free to modify it for your own setup. If you fix something that was broken, a focused pull request is welcome; ideally DM **cherry** on the Runes of Magic Discord about it too. Include what changed and what you tested in game. See the [contribution guide](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/CONTRIBUTING.md).

## Reference notes

Earlier documentation is preserved below. It may describe older versions, archive layouts, or development tools absent from this release; use this README for installation.

- [Original README.md](docs/original-README.md)
