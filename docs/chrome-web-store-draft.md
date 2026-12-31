# Global Bank for RoM — Chrome Web Store draft

This is a working draft, not a published listing or final privacy policy.

Current listing/version notes are kept in [CHROMEWEBSTORE.md](../CHROMEWEBSTORE.md). Version 1.3.3 adds original stat colours, inline effects, class-coloured holders and a locally saved excluded-stat list; permissions are unchanged. Version 1.3.4 also corrects hub-version comparison and explains published releases versus reloading installed files. Version 1.3.7 adds character transfer tracking from the Runes of Magic site's character transfer page: one more content script, no new permissions.

## Listing description

Global Bank for RoM helps Runes of Magic players collect an available Daily Loyalty Bonus on the Gameforge shop page. Once Gameforge confirms the collection, the extension can record the character, server, reward day and collection time in the local Global Bank helper data for a matching level 100 character.

The extension can show whether the Global Bank helper is running and offers a button to start it. The helper and its native messaging bridge must be installed separately with Cherry's Kit. The extension is an independent community tool and is not presented as an official Gameforge product.

## Data handling draft

On the Daily Loyalty Bonus page, the extension reads the displayed character name, server and reward state. It keeps the pending collection and last status in memory for the browser session. It clears temporary data left in Chrome local storage by earlier versions when the daily page is next opened. When the page confirms a collection, it sends the character name, server and reward day to the locally installed Global Bank bridge. The bridge checks local character data and saves a collection timestamp in the local GlobalBankHelper folder. It also checks whether the helper is running and can start it when requested. The extension does not intentionally send this data to the developer; collecting a reward interacts with Gameforge's page and service. The extension does not need the player's password.

The extension’s session data is cleared when the browser closes or the extension is disabled, reloaded or updated; the separately installed local helper data can be removed from the game's Interface\GlobalBankHelper folder. That folder may also contain other Global Bank data, so users should preserve anything they wish to keep.

The local bridge also writes Windows' time to `CherrysClockStamp.lua` in that same folder whenever Chrome starts or the extension contacts it, so the game's addons can show the real time. That file stays on the player's PC.

On the Runes of Magic site's character transfer page, while the player has it open, the extension reads the transfers listed as planned and the characters the transfer form offers, each with its server. It keeps those in Chrome's local storage as a transfer log for the Characters page. On that page and on the site's account page (`/user/administration`) it also reads the login's RoM username and Gameforge e-mail address and keeps them, unencrypted in Chrome's local storage, for the characters those pages list, to name their accounts on the Characters page; a character's right-click menu forgets them. Nothing else from those pages, no password and no link. It never clicks, fills in or submits anything there.

The page shows what the game saved for each character: its bags, bank, gold, currencies, what it wears, and its mail (what its mailbox held when last open, and the recipient, subject, gold and items of the mail it sent, the newest 2,400). All of it is read from the player's own save files through the local helper and stays on the player's PC.

When the player presses **Check for updates**, **Update from GitHub** or **Download and install** on the Addons page, the local helper downloads Cherry's Kit's release files from github.com/Cherrybooze/Cherrys-Kit. Nothing about the player is sent; this is the only time the extension or helper goes online, apart from the Gameforge shop and character transfer pages the player opens. The data-use declarations should say so.

## Before submission

- Register and configure the owner's Chrome Web Store developer account, including required verification.
- Add an in-extension, affirmative consent flow and disclosure before reading or recording user data; verify against current Google policy.
- Publish an accurate privacy policy at a publicly accessible URL and provide it in the dashboard.
- Add the required extension icon and capture a current, suitably sized screenshot of the actual extension experience.
- Upload a draft, then verify its store-assigned extension ID. Update and test the native host allowlist and installation instructions for the actual store ID; do not assume it matches the unpacked development ID.
- Complete permission and data-use declarations and submit for Google's review. Verify the Gameforge page and native bridge end to end using the store-installed extension.
