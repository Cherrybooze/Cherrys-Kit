# Cherry's Addon LoadTimes

Version **1.3.2** · Kit release **0.11.121** · [All addons / hub](../README.md)

**Find out which addons make your loading screen slow.**

A small report of how long each addon took while the loading screen was up, and how much memory it added. It is a troubleshooting tool, so it comes switched off and then uses no memory at all.

<!-- requirements: tools/curseforge_pages.py writes this -->

> **Requires:** Cherry's Kit (hub 0.4.22 or later). The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\LoadTimes`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** the same. Installed alone, with just the hub, it does everything the full kit's copy does, and nothing on this page needs another addon.
>
> **Older copy:** this addon has no original to give way to, but if `Interface\AddOns\!CherrysLoadTimes` from an earlier release is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to).
>
> **Other addons:** It also measures the addons that load after the kit, as one total and with their slowest spots by name, and needs none of them.

<!-- end of requirements -->

## Turning it on and off

Addons cannot change their own files, so the switch is a small text file you edit yourself:

1. Open `Interface\AddOns\CherrysKit\LoadTimes\Switch.txt` in Notepad.
2. Change `LoadTimes = false` to `LoadTimes = true` and save the file.
3. Restart the game (times measured after a Reload UI are not comparable), wait for the loading screen to finish and type `/ckload`.
4. Set it back to `false` when you are done.

While it is off, nothing of it loads except the switch check, and `/ckload` tells you how to turn it on.

## Updated in 1.3.2

- **The slow spots are back.** With Cherry's KittyCombo installed, or any other addon that runs its files itself, the report took the kit for the only addon folder there was and left out the list of slow spots after it.
- **The game's own part has its own lines:** waiting for the server, and reading the saved settings of every addon. Both used to count as time of the other addons.
- **Memory is what an addon keeps.** The figures used to include garbage, so an addon could show thousands of KB too many, or less than nothing.
- **Fewer wrong hints:** kit addons you don't have get no line with 0 ms, a frame is named instead of its handler, and a report after a Reload UI or a change of character always says so.
- **Drawing the loading screen:** the game draws it after every two to four files, and the report says how much of the kit's time that is at most.

## Updated in 1.3.1

The hub dependency, standalone-addon compatibility and installation guidance are refreshed for this kit release. The package gets a new patch version to preserve the exact contents of the already published 1.3.0 download.

## Updated in 1.3.0

Now a troubleshooting addon that stays off until `Switch.txt` turns it on, as described above. Switched off, the kit only reads that small file and keeps nothing of LoadTimes in memory. The hub no longer bundles it: it is its own optional download, and it needs hub 0.4.22 or later.

## Updated in 1.2.1

Both probe frames stop after the loading screen is gone, so a tiny hidden frame no longer keeps processing every frame for the rest of the session.

## Features

- **Per-addon times for Cherry's Kit addons**: load time and memory for every kit addon you have installed.
- **Other addons**: the time of the addons that load after the kit as one total, plus their 10 slowest spots (waits of 40 ms or more), each named by the first thing the addon created after the wait (usually its name).
- **The game's own part**: waiting for the server, and reading the saved settings of every addon.
- Total loading time from the kit's first file to the end of the loading screen, and the kit's own work once the settings are there.
- Notices when you used Reload UI or changed the character: memory and slow spots only show after a restart of the game.
- Does nothing after loading; it only reports when you ask. While it is switched on, loading can take up to about a second longer, because it clears out unused memory before each figure. That time is in none of the figures.

**Why not a time for every addon?** The Runes of Magic client runs every addon file without a name, so there is no way to tell which non-kit addon a piece of loading belongs to. The slow spots list is the best the game allows. Addons whose folder comes before `CherrysKit` in the alphabet, such as the original `AdvancedAuctionHouse`, load before the timer starts and are in no figure.

## Chat commands

- `/ckload` (also `/loadtimes`): show the report (type it after the loading screen). While it is switched off, it says how to turn it on.
- `/ckload probe`: what this client allows (send it with bug reports)

## Install

Requires the [Cherry's Kit hub](../README.md). Download ZIPs from [Releases](https://github.com/Cherrybooze/Cherrys-Kit/releases).

1. Install the full kit, or install the hub ZIP and this addon's ZIP.
2. Extract into your game's `Interface/AddOns/` folder, merging the `CherrysKit` folders. This addon must end up at `Interface/AddOns/CherrysKit/LoadTimes/`.
3. Remove any old separate copy from `Interface/AddOns/`, as described below.
4. Turn it on in `LoadTimes\Switch.txt` when you want to measure (see above), then start the game. Open `/ck` to find this addon, then use `/ckload` for its own controls.

### Addon-specific notes

- **Delete the old `Interface\AddOns\!CherrysLoadTimes` folder** if you have it from an older kit.

Since kit 0.11.87 the hub no longer includes LoadTimes: install its own ZIP (or the full kit) when you need it. The full kit installs it switched off.

## Bug reports

Write to **cherry** on the Runes of Magic Discord. Add the output of `/ckload probe` if you can.

## Credits and licence

- Written by Cherry for Cherry's Kit, under the **GNU GPL v2**.
- Full licence text: [LICENSE.txt](LICENSE.txt) (the complete kit notices, also installed with the hub). Free, never to be sold.

## Support and contributions

This is a personal hobby project. Support and PR reviews are best effort, with no promised response time or release schedule. Feel free to modify it for your own setup. If you fix something that was broken, a focused pull request is welcome; ideally DM **cherry** on the Runes of Magic Discord about it too. Include what changed and what you tested in game. See the [contribution guide](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/CONTRIBUTING.md).
