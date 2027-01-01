# Cherry's Chat

Version **0.11.7** · Kit release **0.11.122** · [All addons / hub](../README.md)

**Your normal chat, but you can select and copy it, see emoji as pictures, and talk in encrypted channels. Nothing to set up.**

Cherry's Chat draws the text of every chat window itself, on top of the game's own chat. Tabs, typing box, moving and resizing stay the game's, so it works like before, with a few extras.

<!-- requirements: tools/curseforge_pages.py writes this -->

> **Requires:** Cherry's Kit. The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\CherrysChat`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** installed alone, with just the hub, everything on this page works except the parts below. Each needs the addon named, and is missing until you install that addon too, or the full kit:
> - **Cherry's Info:** class colours for names, from Cherry's Info's player list
> - **Ultimate Mail Mod:** Ctrl+click a name in chat to fill the mail's To
> - **Cherry's KittyCombo:** KittyCombo's code boxes use the same copy-box size
>
> **Older copy:** this addon has no original to give way to, but if `Interface\AddOns\CherrysChat` from an earlier release is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to).

<!-- end of requirements -->

## Updated in 0.11.7

**Timestamps no longer pile up under the chat.** With Cherry's Info's **Show timestamps in chat** on, a column of times could show through under the chat text, and the real lines had no time. Cherry's Info had hooked the chat window first, so the blank lines Cherry's Chat pushes into the game's own window got a time each, and the lines Cherry's Chat draws never reached Cherry's Info. Now every line Cherry's Chat draws gets Cherry's Info's time and filters (hidden XP/TP lines stay hidden), also in the copied text, and the blank lines stay blank. This has simulated-client coverage and still needs an in-game check.

## Updated in 0.11.6

**Encrypted channels.** A message to a numbered channel with a key could go out as normal text, because Cherry's Chat read the language as the channel's number. It now uses the channel's own number for sending and reading, so a line is opened only with the key of the channel it came in on. While you have a key set, a lock that someone types in a normal message shows as `(lock)`, so only decrypted lines carry the lock.

**Font size changes the chat you see.** Until now the setting only changed the game's own chat underneath. Rows, line breaks, emoji pictures and clicks follow the size of each window, and the lines that are already there change with it. A size you chose earlier shows after this update; `/cchat reset` goes back to 14.

**Also fixed.** An emoji at the start of a row is drawn there, not about 87 units further right. With Cherry's Chat switched off in `/ck`, its saved window sizes are no longer put on the game's chat at the second and later loading screens. An emoji that arrives in two halves shows as its picture in every channel. All of this has simulated-client coverage and still needs an in-game check.

## Updated in 0.11.5

**Item links react again.** Right-clicking an item in chat gives the game's own right-click again, with **Preview** for skins; right-clicking a name or plain text still opens the copy menu. Item links no longer stop answering clicks after a Reload UI or a character change, when other addons that also watch link clicks could end up calling each other in a circle, and a saved click layout that never carried the link (one that had been learned from another addon's call) is thrown away instead of breaking every click from then on. `/cchat linkprobe` now also shows where your last click in the chat landed and where each link of that row sits, for lines where a link still won't click.

**Moving the game window to another monitor.** When the screen size or UI scale changes, the chat text is measured and laid out again and stays on the game's chat window. This has simulated-client coverage and still needs an in-game check.

## Updated in 0.11.4

Party adverts from addons such as ComeOnIn no longer show a wide gap after the sender's name and run off the window as `...`. Their tabs measured as nothing but drew wide; tabs and line breaks in a chat line now show as one space each, and `/cchat linkprobe` lists them as `\009` so any other odd line can be checked. This has simulated-client coverage and still needs an in-game check.

## Updated in 0.11.3

The colour-wrapped chat lines (an empty link around the text, common in trade macros) no longer show stray `|` and `h` or break when they wrap, a lone `|` at the end of a line no longer shows as `|r`, and copied text leaves those codes out. This has simulated-client coverage and still needs an in-game check.

## Updated in 0.11.2

**Say bubbles, second try.** Emoji still reached the bubble as empty boxes in the game. Emoji typed with the Windows emoji panel (Windows key + .) can arrive in two halves that Cherry's Chat did not recognise; it now joins them, and any emoji it still has no name for goes out as `?` instead of boxes. `/cchat bubbletest` shows what your last message looked like when you typed it and when it was sent, so the next fix needs no guessing.

## Updated in 0.11.1

**A smaller file to read at login.** The ten chat windows share one template, so `CherrysChat.xml` went from 401 KB to 70 KB with the same windows, and drawing a line without emoji makes no new table.

## Updated in 0.11.0

**Emoji in Say bubbles.** The bubble over your head is drawn by the game itself, and no addon can put pictures in it or change its font, so an emoji in it showed as two empty boxes. Cherry's Chat now sends emoji in **Say** as text the bubble can show. Pick how with **Say bubbles** in the `/cchat` settings:

- **Symbols (^_^)**, the default: hearts, stars, suns and faces like (^_^) that the game font can draw, and text such as `:carrot:` for every emoji with no symbol. Others see the symbol instead of the picture.
- **Text (:fire:)**: every emoji goes out as text like `:fire:`, and everyone with Cherry's Chat still sees the picture in chat.
- **Emoji (boxes)**: sends the emoji itself, as before.

Other channels have no bubbles and stay as they were. Bubbles over other players show what they sent.

## Updated in 0.10.12

With the **Ultimate Mail Mod** mail window open, **Ctrl+click** or **Shift+click** a name in chat to put it in the mail's **To** field instead of the chat box. With the mail window closed these clicks work as before.

## Updated in 0.10.11

The **right-click menu** (Copy line, Copy name, Whisper, Add friend, Ignore) now opens just right of the chat window's scroll bar, level with the middle of the window, wherever you click in it. At the mouse it could hang below the bottom of the screen when the chat sits low. If the window touches the right edge of the screen, the menu opens on its left side instead, and it always stays on the screen.

## Updated in 0.10.10

- **No more freeze when many lines arrive at once**, for example after raising a skill to its maximum and confirming: the window draws new lines together at most ten times a second instead of once per line, and a long log is trimmed in batches.
- **A working scroll bar** at the right edge of each chat window, made from the game's own scroll track, knob and arrows. Drag the knob, click the track or the arrows, or use the mouse wheel; it follows new lines and the window's height. The game's own chat scroll bar stays hidden while Cherry's Chat draws the window and comes back if Cherry's Chat stops drawing it.

## Updated in 0.10.9

Releasing the pressed button over another chat overlay clears the originating press/painting state and keeps its painted selection. An unrelated button release does not end the drag. Only a plain click released in its original window activates a hyperlink. Normal selection and native/modified link clicks retain regression coverage; cross-window input still needs an in-game check.

## Updated in 0.10.7

The default native click dispatch now sends the complete original hyperlink, including its encoded item data and localized label. Previously learned click signatures remain in use. This change has simulated-client coverage and still needs an in-game check.

Item links retain supplied native colours across wrapped lines; uncoloured links in the known native format use the client quality APIs.

## Updated in 0.10.6

The long-text copy box keeps its payload when focus moves elsewhere and no longer disappears after twenty seconds. Click the text, hint or border to select the complete payload again, then press Ctrl+C. Escape or Enter still closes the box.

## Features

- **Copy chat**: hold the left mouse button and drag over lines (they turn blue; drag past the edge to scroll), then right-click and pick **Copy to clipboard**. Paste anywhere with Ctrl+V.
- **Right-click menu** on a line: Copy line(s), Copy name, Whisper, Add friend, Ignore.
- **Chat links**: click a name to whisper, or Ctrl+click or Shift+click it to insert the name when chat is open, or request player information when it is closed. With Ultimate Mail Mod's mail window open, Ctrl+click or Shift+click puts the name in the mail's To field. Click an item link for its tooltip, or Shift+click it to put it into the chat box.
- **Emoji pictures**: 415 emoji drawn as small colour pictures in the chat, both real emoji and typed codes like `:skull` or `:cat:` (the closing colon is optional, except for one- or two-letter codes like `:x:`). Copying gives back what was typed. `/cchat emojis` lists them all.
- **Emoji in the game's own chat** (where Cherry's Chat is off): they become hearts, stars, suns, notes and faces like (^_^) that the chat font can show, or `:shortcode:`. Optional: turn `:) <3` into emoji, and send `:heart:` as a real emoji.
- **Encrypted chat**: pick a channel (guild, party, raid, whisper, say, yell, zone or a numbered channel) in the settings and type a key. What you send there goes out scrambled, and players with the same key read it as normal text, marked with a lock. An empty key means normal chat. This keeps casual readers out; it is not strong security (keys are stored as plain text).
- **Class-coloured player names**, on by default, use the same RoM palette as Cherry's Grid. It uses the sender class supplied with chat messages, with your current units, guild roster, and pbInfo as fallbacks. Names whose class is unavailable keep their normal colour. Toggle it in `/cchat`.
- **Font size and window size** per chat window, kept after login and Reload UI ("All windows" applies a change to every tab).
- **Select mode** (the C button) and a **copy window** with the last 200 lines, as a fallback.
- **Safe**: if anything goes wrong it switches itself off and the game draws the chat again until the next Reload UI. Safe with Reload UI.

**Still being tested in game:** item-link dispatch, encrypted chat, the exact place of emoji pictures in a line (they show, and their position is being fine-tuned), Shift+click into the chat box, Add friend / Ignore from the menu, and copying straight to the clipboard (there is a copy box fallback). If item link clicks do nothing, use `/cchat linktest` to learn the client callback, `/cchat linkprobe` to capture the original message and recognized targets, and `/cchat window` to compare with native chat. A label without an encoded target cannot be turned back into an item link.

## Chat commands

- `/cchat`: settings window
- `/cchat window`: switch Cherry's own chat drawing off (the game draws again) or back on
- `/cchat select`: select mode (same as the C button)
- `/cchat copy`: copy window for the tab you are looking at
- `/cchat font 18`: text size of the chat (6 to 40; 14 to start with)
- `/cchat size 600 300`: chat window width and height
- `/cchat resize`: drag corner on the chat window
- `/cchat linktest`: teach it how your client clicks item links
- `/cchat linkprobe`: select a raw-link report for the last five tagged/bracketed messages in this tab; use it after an affected item message
- `/cchat emojis`: list every emoji picture and its code
- `/cchat key guild <key>`: set the encryption key for a channel; `/cchat key guild` clears it
- `/cchat symbols`: numbered test of the emoji symbols
- `/cchat probe`: what this client supports (send it with bug reports)
- `/cchat reset`: forget saved window sizes

## Install

Requires the [Cherry's Kit hub](../README.md). Download ZIPs from [Releases](https://github.com/Cherrybooze/Cherrys-Kit/releases).

1. Install the full kit, or install the hub ZIP and this addon's ZIP.
2. Extract into your game's `Interface/AddOns/` folder, merging the `CherrysKit` folders. This addon must end up at `Interface/AddOns/CherrysKit/CherrysChat/`.
3. Remove any old separate copy from `Interface/AddOns/`, as described below.
4. Start the game or Reload UI. Open `/ck` to find this addon, then use `/cchat` for its own controls.

### Addon-specific notes

- **Delete any old `Interface\AddOns\CherrysChat` folder.** While it is there, Cherry's Kit keeps this version turned off.

## Bug reports

Write to **cherry** on the Runes of Magic Discord. Add the output of `/cchat probe` if you can.

## Credits and licence

- Written by Cherry, under the **GNU GPL v2**.
- Emoji pictures rendered from **Noto Color Emoji**, Copyright 2013-2017 Google Inc. and Arjen Nienhuis: font under the SIL Open Font License 1.1, images under the Apache License 2.0.
- Full licence texts: [LICENSE.txt](LICENSE.txt) (the complete kit notices, also installed with the hub). Free, never to be sold.

## Support and contributions

This is a personal hobby project. Support and PR reviews are best effort, with no promised response time or release schedule. Feel free to modify it for your own setup. If you fix something that was broken, a focused pull request is welcome; ideally DM **cherry** on the Runes of Magic Discord about it too. Include what changed and what you tested in game. See the [contribution guide](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/CONTRIBUTING.md).

## Reference notes

Earlier documentation is preserved below. It may describe older versions, archive layouts, or development tools absent from this release; use this README for installation.

- [Original README.txt](docs/original-README.txt)
