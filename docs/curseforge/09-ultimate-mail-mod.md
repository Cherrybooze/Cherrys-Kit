# Ultimate Mail Mod

> **Requires:** Cherry's Kit (hub 0.4.34 or later). The CurseForge app installs it for you; if you install by hand, install it first. This addon can't load without the hub.
>
> **Where it goes:** `Interface\AddOns\CherrysKit\UltimateMailMod`. The hub loads it from there, and it won't load from anywhere else, which keeps it apart from any version you manage yourself.
>
> **Alone or in the full kit:** installed alone, with just the hub, everything on this page works except the parts below. Each needs the addon named, and is missing until you install that addon too, or the full kit:
> - **Cherry's Chat:** Ctrl+click a name in chat to fill the mail's To
> - **LogNextChar:** LogNextChar closes the mail window before switching characters
>
> **Original addon:** Ultimate Mail Mod by Shardea of Siochain, later Maxeem of Muinin, mvoigt, Jagodragon and Raihir. If `Interface\AddOns\UltimateMailMod` is still there, it takes precedence: this version stays off, and the hub says so in chat and in its window. Keep only one of the two, because they get in each other's way. To use this one, close the game and move that folder out of AddOns (`!setup_cherryskit.bat` offers to).
>
> **Other addons:** AddonManager lists it when you have that addon. Its libraries, LibStub and Sol, come with it.

**A modern mail window for moving lots of mail between your characters and friends, with a mass send that no longer gets stuck after about 60 mails, shared recipient history and gold shortcuts. The classic window is one switch away.**

Ultimate Mail Mod 7.0.1 ("continued"), updated for Cherry's Kit with a rewritten send queue.

## Recent changes

- **7.0.1-ck20**: on **Compose**, a small **+** beside the gold box keeps the amount as a sum of its own, shown as a tab that goes out in its own mail (its **-** takes it off again); the name list opens beside the window, on its left, instead of over the page.
- **7.0.1-ck19**: the mail window redesigned, with ideas by pheenix. **Gold mail** is a page of its own: 30 lines with a name and an amount, sent in one go. **Compose** has ten gold presets (click adds, right click takes off) and a gold box that splits big amounts over several mails; a panel beside both lists every step before you press Send. **Mass send** asks a C.O.D. price per item. Both windows ask before mail goes back to its sender. The settings window has the same look, and the new texts are in German too. Also: only the mails a Send took gold from are deleted afterwards; a session with the addon switched off in `/ck`, or with zMail as the mailbox, no longer deletes its settings and name lists; the French texts for sending name the recipient again; a mail without gold no longer takes along the gold of one that failed before it; the addon starts without zBag, too.
- **7.0.1-ck18**: item links in chat answer clicks again after a Reload UI or a character change.
- **7.0.1-ck17**: clicking **Inbox** loads mail that came while a portable mailbox was open (at a mailbox in the world the window says to click it again); with full bags, Take all leaves the mails with items and still takes the gold mails; **Recent** and **Mine** keep to the server you play on; mass send always offers **Send safely** next to **Send fast**; the `/umm` settings window is laid out in sections with a tooltip on everything and a **Default speeds** button.
- **7.0.1-ck16**: items in the arcane transmutor can be mailed: drop one from the open transmutor on a mail and it is sent from there (or from the bag slot it is moved back to).
- **7.0.1-ck15**: copy and paste in the modern window's text boxes. **Ctrl+A** selects everything in the box, clicking into a filled **To** selects the name (as in the classic window), text pasted from Windows loses the extra carriage returns that come with its line breaks, and a Ctrl+V that puts nothing in the box says why in the line at the bottom.
- **7.0.1-ck14**: a new mail window, on by default, with its own scale setting; **Classic mail window** in `/umm` switches back, without Reload UI. The **Inbox** filters by gold, items, unread, sender and search, and never reads a mail on its own, so unread mails keep their time. **Compose** sends one mail or many to one name: pick the name, type the gold (or click a gold preset), long text in numbered parts, up to 10 items dropped on **+**, and extra gold mails filled from the gold mails in the inbox, so 7 gold caps can go to 7 characters in one Send. Ctrl+Backspace takes gold back to the last comma, a name whole, and text a word at a time. **Mass send** also marks by name, and by category with one click on two rows of icon boxes under the bags, and **Activity** lists what went out this session. Recently mailed names are kept per server.
- **7.0.1-ck13**: **Compose** shows your recently sent recipients as the first name column, before **Characters** and **Friends**. In a guild, the window widens a little on Compose so **Guildies** fit too. **Mass Send Items** gets **Use last** too, and marked items keep their marks when the game updates your bags. Compose keeps the name in **To** across tabs until **Reset**, and clicking into a filled **To** selects the whole name.

## Features

From the original:

- **Inbox**: up to 18 mails in a list, sender names colour-coded, read/unread icons, the mail shown on the right, total gold of all visible mails, automatic opening and taking of attachments (items, gold or all), mass return and mass delete.
- **Composer**: pick recipients from Characters, Friends and Guildies; automatic subject when you only send money. Remembers all the characters you play on this computer.
- **Mass send items**: your whole backpack (all 6 tabs), click slots to mark them, or tag whole categories (runes, herbs, wood ...) with one click; send right away or with C.O.D. values per slot.

New in the Cherry's Kit version:

- **Modern mail window** (the default since 7.0.1-ck14): **Inbox**, **Compose**, **Gold mail**, **Mass send** and **Activity** pages, in English and German. Compose turns one mail into as many as it takes, Gold mail sends gold to up to 30 names at once, and both send gold from the inbox on without hitting the gold limit, after showing you every step. Its code is only read the first time you open a mailbox, so loading the game stays quick. **Classic mail window** in `/umm` switches back.
- **Mass send fixed**: the old version could send the next mail before the item was attached, counted failed mails as sent, and never gave a stuck item back, so it broke after about 60 mails until you logged out. Now each mail waits until its item is really attached, timeouts give the item back, and failures are retried (3 times by default, with growing waits).
- **Send fast or Send safely**: *Send fast* has a quick pace and stops at the first failure; *Send safely* is paced, with a short pause every 20 mails, and tries a failed mail again. The modern window always shows both. In the classic one there is one Send button (fast) under 40 mails, and C.O.D. mails always go the safe way. A **Stop** button stops after the current mail; unsent items stay marked.
- **Drag a box to select items** across all six bag tabs. Ctrl+drag or Shift+drag adds to what you marked, and Escape or right-click cancels. **Ctrl+click** a marked item to unmark its whole group.
- **Bound items in red**, also when several are marked; they are skipped with "(N bound, not sent)".
- **History tab**: your last 20 recipients on this server, newest first, shared by your characters there. Click a name to start a mail to them. A **Recently sent** list beside Mass Send Items shows the same names: click one to fill the mass-send To and keep your marked items.
- **Mail shortcuts** (on by default): **Use last** beside To fills the last recipient you mailed successfully, and ten gold presets are buttons on Compose: a click adds the amount, a right click takes it off again (the classic window shows the first two under Send Gold). Change them in `/umm`.
- **Names from chat**: with the mail window open, **Ctrl+click** or **Shift+click** a player's name in chat to put it in **To** (Compose, or Mass Send Items while that tab is open).
- **Settings window**: send delay, fast delay, batch size and pause, retries, slot check, new-mail sound, live trace, mail shortcuts, ten gold presets, gold from the inbox and the question before returning mail, plus Run check, Show trace, All defaults and Forget own chars. Hover tooltips on everything.
- Faster bag handling (the bag list is no longer rebuilt on every bag change), a faster loading screen, and almost no work while the mailbox is closed.

History, the last recipient and the gold presets are kept in the shared `SaveVariables.lua` (as `UMMConfig`), so every character on this PC sees them (history and the last recipient for its own server).

**Please help test:** after a big mass send, `/umm trace` shows what happened. If sending waits forever, run `/umm x` with an item in the send slot and send the output; `/umm slotcheck off` is the workaround. The drag box, the History and Recently sent lists, the gold buttons next to the game's money confirmation, history across characters and the new mail window still need checking in game. If the new window misbehaves, `/umm ui classic` brings back the classic one.

## Chat commands

- `/umm`: settings window
- `/umm help`: list of commands
- `/umm delay <0.2-10>`: Send safely, seconds between two mails
- `/umm fastdelay <0.1-10>`: Send fast, seconds between two mails
- `/umm batch <mails> <seconds>`: pause after that many mails (0 = never)
- `/umm retries <0-10>`: how often to retry before stopping
- `/umm stop`: stop a mass send after the current mail
- `/umm trace [on|off|clear|all]`: the last mail events, for finding problems
- `/umm x`: check the send slot, cursor and send state
- `/umm slotcheck on|off`: wait for the item to show in the send slot (default on)
- `/umm shortcuts on|off`: Use last and the gold preset buttons (default on)
- `/umm gold <amount> <amount> …`: the shared gold presets, up to ten in order; `-` leaves one without a button
- `/umm inboxgold on|off`: Send may take gold out of the inbox's gold mails (default on)
- `/umm askreturn on|off`: ask before mail goes back to its sender (default on)
- `/umm ui modern|classic`: which mail window a mailbox opens (default modern)
- `/umm scale <0.7-1.5>`: size of the modern mail window (default 1)
- `/umm namelist on|off`: the name list opens with a click into To or typing in it (default on)
- `/umm sound`: new-mail sound on or off
- `/umm reset`: forget your saved characters

## Install

- **Requires Cherry's Kit** 0.4.34 or later (installed automatically by CurseForge); its manifest loads the modern mail window, and with an older hub the classic window opens. This addon goes in `Interface\AddOns\CherrysKit\UltimateMailMod\`.
- **Move the old `Interface\AddOns\UltimateMailMod` folder out of AddOns** (`!setup_cherryskit.bat` offers to). While it is there, Cherry's Kit keeps this version turned off.
- Turn it on or off in the Cherry's Kit window (`/ck`).

## Bug reports

Write to **cherry** on the Runes of Magic Discord. Add the output of `/umm x` if you can.

## Credits and licence

- **Ultimate Mail Mod** originally by **Shardea of Siochain**, later maintained by **Maxeem of Muinin, mvoigt and Jagodragon**, with 2019-2021 changes by **Raihir** and a French translation by **Claralouise**. It has no licence statement, so its copyright stays with its authors and those parts are not covered by the GPL.
- Bundles **LibStub** (public domain; Kaelten, Cladhaire, ckknight, Mikk, Ammo, Nevcairiel, joshborke) and **Sol by Alleris** (no licence statement).
- The Gold mail page, the ten gold presets with their right click, C.O.D. prices per item and the question before returning mail are ideas by **pheenix**, who also wrote the German texts of the modern window, its settings and `/umm`; they ship with pheenix's permission.
- Cherry's changes (send queue rewrite, drag-box selection, bag handling, ctrl+click toggle, bound items in red, shared history/recipient panes/mail shortcuts, settings window, kit switch, /umm commands) and the modern mail window are offered under the **GNU GPL v2**.
- The modern window's pictures come from **rom weakauras** (WeakAuras textures, GPL v2) and from **Cherry's Bar** (Cherry's Studio Panel Assets, CC BY-NC-SA 3.0, https://creativecommons.org/licenses/by-nc-sa/3.0/), or were drawn for it in rom weakauras' style. Its font is **Fira Sans** (SIL Open Font License 1.1). Details: `Interface\AddOns\CherrysKit\UltimateMailMod\LICENSE-ModernWindow.txt`.
- Full licence texts: `Interface\AddOns\CherrysKit\LICENSE.txt` (installed with Cherry's Kit). Free, never to be sold.
