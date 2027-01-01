# Chrome Web Store listing — Global Bank for RoM

Last updated: 2026-12-31. Working metadata for extension **1.4.6**; this file does not publish a store listing.

## Store listing

- **Name:** Global Bank for RoM
- **Short description:** Browse your Runes of Magic characters' items, mail and gold locally, with stat searches and optional daily reward tracking.
- **Single purpose:** A local companion for reviewing and managing Runes of Magic character records.
- **Language:** English.
- **Category and visibility:** publisher to confirm at submission.

Browse saved bags, banks, equipped items, mail, currencies and gold across your characters. Search stats in their original game colours, see who holds them, and keep a local list of stats you want to hide. Use the local macro library, settings backups, auction cache and addon manager from the same page.

Install Cherry's Kit and Global Bank, run the bridge installer, then load the extension in Chrome. Open its button and choose Open Global Bank. The helper reads the game's saved character files; characters need to log out to refresh those files. Your own Steam and Gameforge clients can use the same local database.

Open the Runes of Magic site's character transfer page and the Characters page tracks the transfers it lists: a plate counts down to the weekly maintenance, and the bank's lists leave the character out until it has logged in on its new server. There it is recognised by what it carries, also under a new name, so no old copy stays behind.

Daily reward tracking and automatic collection are optional. Automatic collection is off by default. The extension records collection after the Gameforge page confirms it. Addon downloads run only when you request them.

## Graphics and assets

| Asset | File | Status |
| --- | --- | --- |
| Store icon | `extras/GlobalBankDailyRewards/GlobalBank/Helper/ChromeExtension/icon128.png` | Existing 128 × 128 PNG; check with each upload. |
| Smaller icons | `icon16.png`, `icon32.png`, `icon48.png` beside the store icon | Used by the manifest. |
| Screenshots | Publisher's listing assets | Refresh the Stats screenshot for inline coloured effects, class-coloured holders and Excluded stats. Use fixture characters only. |

## Permissions justification

| Permission or page access | Purpose |
| --- | --- |
| `storage` | Saves preferences, excluded stats, the depot list, the character transfer log and the encrypted account-vault copy locally in this Chrome profile. |
| `alarms` | Keeps the local helper informed that Chrome is open when automatic helper operation is enabled. |
| `nativeMessaging` | Reads local helper data and performs the local operations the player requests, such as backups, macro management and addon installation. |
| Gameforge daily and depot content scripts | Read the displayed daily reward state or depot items on the pages the player opens. Runtime URL checks restrict processing to the Runes of Magic shop. |
| Runes of Magic character transfer and account content script | Reads the planned transfers and the characters the transfer form offers on `*.runesofmagic.gameforge.com/charactertransfer`, and the login's RoM username and Gameforge e-mail address there and on `*.runesofmagic.gameforge.com/user/administration`, while the player has them open. It keeps no password or link, and never clicks or submits anything. |

Character transfer tracking adds a content script on the site's transfer page and no permissions. The manifest and the [privacy policy](docs/privacy.md) describe the current scope.

## Privacy and data use

| Data | Storage and use | Off-device behavior |
| --- | --- | --- |
| Character names, inventory, equipment, gold, currencies, tooltips and mail | Game saves and the private local `Interface/GlobalBankHelper` folder, for the bank and related views. | No upload by the extension or helper. |
| Macros, notes, settings and backups | Private helper files and game saves; changed only by the relevant user-requested operations. | No upload. |
| Gameforge accounts and passwords, when entered | An encrypted vault in local Chrome storage and the helper folder. The unlocking password is not retained. | No upload. |
| Excluded stat names and display preferences | Local Chrome storage; exclusions only filter the Stats page. | No Chrome Sync or upload. |
| Daily reward and depot page data | Local records after the player opens the supported Gameforge page. | Collecting a reward uses Gameforge's existing page/service. The helper does not upload its character database. |
| Site account details | Local Chrome storage, unencrypted: the RoM username and Gameforge e-mail address the site's transfer and account pages showed, for each character they listed. Shown as the RoM and Gameforge account names; **Forget the site's account details** in a character's right-click menu removes them. | No upload. |
| Character transfer log | Local Chrome storage: planned transfers read from the site's transfer page, the characters it offered with them, and what the characters' saves later showed. The helper folder gets each transfer's character, servers, dates and state, no account names, so that the window in the game leaves those characters out too. **Forget** removes one. | No upload. |
| Addon release files | Downloaded from this GitHub repository after a check/install request. | Requests do not contain character records, mail, macros or account-vault contents. |

Local sharing between a player's own game clients is intentional. Private helper folders, exports, backups and terminal records are excluded from Git and every release-package route. Release input links and junctions are rejected to prevent private files being pulled into a build.

Data is not sold, used for unrelated purposes, or used for credit decisions. See the privacy policy for retention, removal and contact details. Publisher must confirm the store's data-use form against this policy before submission.

## Distribution and publisher details

- **Publisher:** Cherry / Cherrybooze; publisher account details must be confirmed by the owner.
- **Contact email:** not provided in this repository; owner to supply for submission.
- **Support:** [repository issues](https://github.com/Cherrybooze/Cherrys-Kit/issues).
- **Homepage:** [Cherry's Kit](https://github.com/Cherrybooze/Cherrys-Kit).
- **Privacy policy:** [repository policy](https://github.com/Cherrybooze/Cherrys-Kit/blob/main/docs/privacy.md); confirm the listing's public policy URL before submission.
- **Upload:** use the generated `CherrysKit-GlobalBankDailyRewards-ChromeWebStore-1.4.6.zip`. The build removes the unpacked extension's `key`. Confirm the store-assigned ID in the native-host allowlist.

## Version history

| Version | Date | Changes | Status |
| --- | --- | --- | --- |
| 1.4.6 | 2027-01-01 | Characters in a server transfer are left out of the item and gold lists until they have logged in on their new server, where they are recognised by what they carry; old copies that leave some doubt are asked about in the transfer log. The transfers (character, servers, dates, state) are handed to the local helper over the existing native messaging host. Fixes: the page works after it is reloaded, the popup's Open Global Bank goes to the page already open, saved times with a dot are read. Big files come over one native messaging port in parts, instead of one host process for each part. The encrypted account list can't be replaced while the helper's folder can't be read. Macros and Addon settings name damaged files and files in use. The Addons page follows an install to its end. The depot list survives an expired shop link. No new permissions or content scripts; one random label for this Chrome's transfer list is kept in local storage. | Draft |
| 1.4.5 | 2026-11-05 | Characters page grouped by account: one heading per Gameforge account with its RoM accounts under it, a RoM account's only character on one line. Gameforge account names copy to the clipboard on a click (as the existing copy buttons do), and their hover says whether a password is saved. Characters with the same site e-mail address are linked to one Gameforge account, added to the encrypted account list with no password while it is open. Transfers that renamed a character are followed under the new name, kept with the transfer records already in local storage. Gold overview: each server's gold beside the total. No new permissions. | Draft |
| 1.4.4 | 2026-11-05 | Mail page, Sent list: mails sent together grouped on one line with item pictures and stats on hover, its own search and a Compact switch (stored locally). Item pictures come from the existing local icon reader; no permission changes. | Draft |
| 1.4.2 | 2026-11-05 | Transfer log page: lists the characters whose transfer is still under way, from the transfer records already kept in local storage. A transfer past its maintenance can no longer be forgotten. No new permissions or storage. | Draft |
| 1.4.1 | 2026-11-04 | Site account details: the RoM username and Gameforge e-mail address on the site's transfer and account pages are kept for the characters those pages list, name their RoM account (instead of "Name's account") and Gameforge account, and link them to a saved Gameforge account of that name. Content script now also on `/user/administration`; no new permissions. | Draft |
| 1.4.0 | 2026-11-04 | Connection panel and popup Advanced: "Cascade game windows" button (display, start corner, fit to screen, exact resolution and offset with suggested sizes, keep on top) and an option to show the button under Open Global Bank. The choice is stored locally and sent to the local helper over the existing native messaging host, which moves and sizes the game's own windows; no permission changes. | Draft |
| 1.3.10 | 2026-11-04 | Characters page, grouped by account: a switch gathers single-character accounts into one group, their account shown on hover. Stored locally; no permission changes. | Draft |
| 1.3.9 | 2026-11-04 | New saves reach every tab of the page within seconds while it is open (Stats included), not only the Terminal; a second save within the same minute is no longer skipped. No permission or storage changes. | Draft |
| 1.3.8 | 2026-11-04 | Automatic helper start: with the option on, a helper that is not running starts again within a minute; a helper window open when the option is turned on hands over to a background helper. No permission or storage changes. | Draft |
| 1.3.7 | 2026-11-04 | Character transfer tracking: reads the Runes of Magic site's character transfer page; plates, maintenance countdown and a transfer log on the Characters page, and a row for a transferred character with no save yet. New content script on that page; no new permissions. | Draft |
| 1.3.4 | 2026-11-02 | Correct hub-version comparison; clarify published releases versus reloading installed files. No permission/storage changes. | Draft |
| 1.3.3 | 2026-11-02 | Original stat colours, inline effects, class-coloured holders and local excluded-stat controls. Private-data packaging guards strengthened. | Draft |
| 1.3.2 | 2026-11-02 | Equipment/mail views and addon management; see the repository's release notes. | Prior build; publication status to confirm. |

## Review notes

The remaining native-client checks are in [TESTING.md](docs/TESTING.md). Current publishing notes are in the [store draft](docs/chrome-web-store-draft.md). No submission or store-review outcome is recorded here.
