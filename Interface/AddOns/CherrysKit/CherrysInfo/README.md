# Cherry's Info

Version **1.0.6** · Kit release **0.11.121** · [All addons / hub](../README.md)

<!-- requirements: tools/curseforge_pages.py writes this -->

> **Requires:** Cherry's Kit (hub 0.4.36 or later). The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\CherrysInfo`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** installed alone, with just the hub, everything on this page works except the parts below. Each needs the addon named, and is missing until you install that addon too, or the full kit:
> - **rom weakauras:** rom weakauras' fonts for the quest tracker; its triggers and icon picker can use the mob information and macro icon categories from here
> - **Cherry's Chat:** class colours in chat from its player list
> - **Global Bank:** the macro window's Import button lists its macro library, and chat timestamps and the clock tooltip get the real time from its Chrome extension
>
> **Original addons:** pbInfo v0.60 by p.b. a.k.a. novayuna, later odie2, PortraitHP v2019.07.14 by Nonante@Nuada, TooltipIds 1.0b3 by Rock5 and ExtendedMacroIcons 2.15 by Amurilon. If any of `Interface\AddOns\pbInfo`, `Interface\AddOns\PortraitHP`, `Interface\AddOns\TooltipIds`, `Interface\AddOns\ExtendedMacroIcons`, `Interface\AddOns\CherrysQuests` is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to).

<!-- end of requirements -->

**Quests, tooltips, ID numbers, target health and macro icons in one addon, with one settings window (`/cinfo` and `/cq`).**

Cherry's Info brings together five addons that used to be separate downloads: **Cherry's Quests**, **pbInfo**, **TooltipIds**, **PortraitHP** and **Extended Macro Icons**. They now share one folder (`CherrysKit/CherrysInfo/`), one switch in `/ck` and one window.

## Updated in 1.0.6

**Timestamps with Cherry's Chat.** Blank lines get no time, and Cherry's Chat can ask for the time and the chat filters of the lines it draws itself, so the time shows in front of each line and not as a column under the chat. This has simulated-client coverage and still needs an in-game check.

## Updated in 1.0.5

**Whisper windows show the whole talk.** Opening a whisper brings back what you both said since you logged in or last reloaded the UI, your own lines too, in order and each line once. Until now your side was missing, lines could come twice, and any change in the settings emptied the history.

**The time in chat and on the daylight icon works.** The game gives addons no clock, so **Show timestamps in chat** and the clock tooltip never showed anything. Both use the time that the Global Bank for RoM Chrome extension notes now: starting Chrome once after Windows starts is enough, and without it nothing is added. Timestamps start switched off; tick them on the **Chat & Macros** tab.

**Real health over heads.** **HP numbers on overhead health bars** shows `1234 / 5678` for every kind of monster you have hovered or targeted once at full health, with big numbers as `123k` or `1.23M`. The game writes its percentage into the bar in every frame, so the addon's number was never seen; it has a place of its own now. **Overhead numbers fade green to red** colours it by the health that is left.

**Tooltips do less and say more.** A unit's tooltip is put together again when something on it changes, not ten times a second. The quest lines on a monster are coloured for every quest, also for those marked (Group) or (Raid) and those with parentheses in their name. A player's guild and title stay, debuffs show their ID, and the names for **Show Unit IDs in tooltips** are read once per game start, only while that option is on.

**`/mobinfo` works.** A typing mistake in its file kept the whole command from loading. It prints your target's health and class, or sends them to `party`, `guild` or a name.

**Counts and pictures.** A material's count in tooltips is right after your bags change; before, the old count could stay. The quest tracker's map pin shows its picture, and the Portuguese texts load.

**Also fixed**

- In a narrower game window than before, such as 4:3 after 16:9, the quest list, the buffs, the cast bar and the fixed tooltip stay on the screen. From the right side of a wide window they were beyond its edge; they go to the edge now, and back to their place in the wide window.
- A right click in **Show all client buffs and debuffs** cancels the buff you clicked, also when another one ended a moment before, and the tooltip follows the icon under the mouse.
- `/cq track` finds an NPC whichever way you write its capitals, and a **Tracking list slot** above 5 works.
- The macro window shows the game's own icons from the first to the last one. **Delete** and **Import** name the macro they are about and act on that one, whatever you select in the meantime. The icon lists leave memory when the window closes.
- The macro window's **Import** list says what to do when there are no macros yet; that sentence was cut off. An option text each in Dutch, French and Swedish is short enough for its line now.
- A new font, size or outline for the quest tracker shows at once, and quests that you take later have it as well.
- **Font outline** for the quest tracker's extra fonts does what it says. *None* used to draw a thin outline and *Outline* none; your tracker keeps the look it has.
- pbInfo's own window keeps the old value when a number box is empty, and its **Reset** works.
- pbInfo's older quest tracker: a click on a quest that isn't read yet, and Ctrl+click on one without an NPC, no longer raise an error.

Simulated-client coverage only so far; it still needs an in-game check.

## Updated in 1.0.4

**Every buff and debuff on you, not just the ones the game has room for.** Tick **Show all client buffs and debuffs** on the **Target & World** tab. The game's own buff icons stop at a fixed number, but the game keeps every effect you have; this hides the game's icons and shows them all, up to 96: buffs first, then debuffs on their own row with a red border, each with its time left and stack count. Hover one for the game's tooltip, right-click a buff to cancel it, and Shift+drag any icon to move them. **Include hidden effects** also shows the effects the game never draws an icon for (grey border), and **Buff icon size** picks small (16 a row), medium (12) or large (10). `/cinfo buffs` prints how many effects the game holds on you next to how many icons its own buff frame has.

## Updated in 1.0.3

**Nothing extra in your saved settings.** It no longer saves the names of the game's macro icons, because the Global Bank page now works them out itself.

## Updated in 1.0.2

**Import macros from Global Bank.** The macro window has an **Import** button. It opens a list of every macro in Global Bank's library, with a search bar for names and groups and arrows to step through your groups. Pick one, choose a slot on the left and press **Import**. You put macros in groups and write new ones on the Global Bank page in Chrome. The macro window's Edit, Delete and Cancel buttons are a little narrower to make room.

## Updated in 1.0.1

**Lighter overhead health bars.** That option no longer builds about 100 frame names on every pass.

**A correct window file.** Three tab labels had a bare `&`, which XML doesn't allow. They're written the correct way now, and read the same.

## What's inside

- **One settings window** (`/cinfo`, or `/cq` for its Quests tab). Changes apply at once, except the Extended Macro Icons tick, which applies after Reload UI:
  - **Quests**: the quest tracker's font, outline, sizes, scale, width, background, sort order, progress bars, daily colour, and how Ctrl+click picks NPCs. Reset its position, or forget your NPC picks.
  - **Tooltips & IDs**: pbInfo's unit, player and material tooltips, with TooltipIds' choice of ID numbers and their colour.
  - **Target & World**: PortraitHP's health percent, every buff and debuff on you in place of the game's buff icons, cast bar options, health numbers over heads, auto repair and the clock tooltip. **Everything else pbInfo can do** opens pbInfo's own window for the rest: material counts per bag and bank, sticky tooltips everywhere, its older quest tracker and extra languages.
  - **Chat & Macros**: chat filters, class and level in chat, timestamps, chat history, and Extended Macro Icons (about 10,500 extra icons in 58 categories).
- **Your saved settings carry over**: `CherrysQuests_DB`, `pbInfoSettings`, `pbInfoCharData`, `pbInfoPlayers`, `PortraitHP_DB` and `TooltipIds_Settings` are read and kept as they are. Other addons still find `pbInfo`, `PortraitHP`, `TooltipIds`, `CherrysQuests` and `CherrysEMI` under their old names.
- **One switch**: if you had turned one of the five off in `/ck`, it's on again. Turn that part off on its tab instead.

**Still being tested in game:** the whole of 1.0. The window and its tabs have only run on a simulated client so far.

## Chat commands

| Command | Action |
| --- | --- |
| `/cinfo` | Opens the settings window (`/cinfo quests\|tooltips\|target\|chat` opens that tab) |
| `/cq` | Opens the window on the **Quests** tab |
| `/cq show \| hide` | Shows or hides the quest tracker |
| `/cq lock \| unlock` | Stops or allows dragging the quest tracker by its title |
| `/cq reset` | Puts the quest tracker back at the top right |
| `/cq npcs` | Lists the NPCs Ctrl+click cycles through for each tracked quest |
| `/cq track <name>` | Finds an NPC by name, in capitals or not, and tracks it (like the world map search) |
| `/cq text [n]` | Prints the raw summary text of tracked quest `n` (for bug reports) |
| `/cq forget` | Forgets every NPC you picked with Ctrl+click on this character |
| `/emi` | Opens or closes the macro window |
| `/emi import` | Opens the macro window with its Import list |
| `/pbinfo`, `/pbic`, `/ti` | Open the **Tooltips & IDs** tab |
| `/php` | Turns target health on or off |
| `/mobinfo [party\|guild\|name]` | Prints or sends your target's health and class |
| `/cinfo buffs` | Counts the buffs, debuffs and hidden effects the game holds on you, and the game's own buff icons |
| `/cinfo buffs on \| off` | Turns **Show all client buffs and debuffs** on or off |
| `/cinfo buffs reset` | Puts the buff display back at the top right |
| `/cinfo probe` | Prints what all five parts see in your client |

## Install

Requires the [Cherry's Kit hub](../README.md) (hub **0.4.36** or later). Download ZIPs from [Releases](https://github.com/Cherrybooze/Cherrys-Kit/releases).

1. Install the full kit, or the hub ZIP and this addon's ZIP (`CherrysKit-CherrysInfo-1.0.3.zip`), by extracting into your game's `Interface/AddOns/` folder and merging the `CherrysKit` folders. This addon must end up at `Interface/AddOns/CherrysKit/CherrysInfo/`.
2. Double-click `!setup_cherryskit.bat`. It moves old separate copies (`pbInfo`, `PortraitHP`, `TooltipIds`, `ExtendedMacroIcons`, `CherrysQuests`) and the old folders of those names inside `CherrysKit` to `Interface/offloaded_addons`.
3. Start the game or Reload UI, then type `/cinfo`.

## Bug reports

Write to **cherry** on the Runes of Magic Discord. Add the output of `/cinfo probe` if you can.

## Credits and licence

- **Quest tracker and settings window** by **Cherry**, under the **GNU GPL v2**. The quest tracker uses the same client calls as pbInfo's but contains none of its code.
- **pbInfo v0.60 by p.b. a.k.a. novayuna**, later versions by **odie2**, with locales by their credited translators (SilverWF and others) and code by tasquer, Bother and sanix as noted in the files. Released under **Creative Commons Attribution-NonCommercial-ShareAlike 3.0**; Cherry's changes to pbInfo are shared under the same licence. **Non-commercial: pbInfo and Cherry's Kit must never be sold.**
- **PortraitHP v2019.07.14 by Nonante@Nuada** and **TooltipIds 1.0b3 by Rock5**. Their originals have no licence statement, so their copyright stays with their authors and those parts are not covered by the GPL. Cherry's changes are under the **GNU GPL v2**.
- **ExtendedMacroIcons 2.15, (C) 2018 Amurilon** ([original README](docs/original-README.txt)). Its copyright stays with Amurilon; Cherry's changes are under the **GNU GPL v2**.
- Full licence texts: [LICENSE.txt](LICENSE.txt) (the complete kit notices, also installed with the hub). Free, never to be sold.
