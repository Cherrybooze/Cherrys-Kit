"""The extension's whole page, control.html with all its scripts, in the small browser of page_dom.js."""
import pathlib
import shutil
import subprocess
import unittest

from node_script import to_the_end

ROOT = pathlib.Path(__file__).parents[1]
HELPER = ROOT / 'Interface/AddOns/CherrysKit/GlobalBank/Helper'

PRELUDE = r"""
const assert = require('node:assert/strict'), path = require('node:path');
const {Browser} = require(path.join(process.argv[1], 'page_dom.js'));
const plain = value => JSON.parse(JSON.stringify(value));
// Two nodes of a page are compared with assert.ok(a === b): assert.equal would write out the whole page when they differ
// What the helper's folder holds and how the local host answers for it. busy: an error's text while nothing there can be read
const folder = {accounts: null, busy: '', written: [], bank: null};
const inParts = (text, message) => ({json: text === null ? null : text.slice(message.offset || 0, (message.offset || 0) + 300000), total: text === null ? 0 : text.length});
const ready = run => message => { if (folder.busy) throw new Error(folder.busy); return run(message); };
const answers = {
  'gf-load': ready(message => inParts(folder.accounts, message)),
  'gf-save': ready(message => { folder.accounts = message.text; folder.written.push(message.text); }),
  'gf-delete': ready(() => { folder.accounts = null; }),
  'bank-data': message => inParts(folder.bank === null ? null : JSON.stringify(folder.bank), message),
};
const character = (name, server, more = {}) => ({name, server, class: 'Mage', level: 100, gold: 5, bagSlots: 60, bankSlots: 40, bankSeen: true, saved: '2026-12-26 11:00', roster: [name], bag: [], bank: [], ...more});
"""


class PageCase(unittest.TestCase):
    prelude = ''

    def run_page(self, body, folder=None):
        node = shutil.which('node')
        if not node:
            self.skipTest('needs node')
        code = PRELUDE + self.prelude + '\n(async () => {\n' + body + '\n})().catch(error => { console.error(error); process.exit(1); });'
        done = subprocess.run([node, '-e', to_the_end(code), str(ROOT / 'tests')], capture_output=True, text=True, encoding='utf-8', timeout=120)
        self.assertEqual(done.returncode, 0, (done.stdout + done.stderr)[-4000:])


class AccountTests(PageCase):
    # The saved Gameforge logins: nothing that was saved may ever get lost
    prelude = r"""
const PASSWORD = 'correct horse';
folder.bank = {made: '2026-12-26 12:00', characters: [character('Ann', 'Aynara', {roster: ['Ann', 'Bob', 'Cid']}), character('Bob', 'Aynara', {roster: ['Ann', 'Bob', 'Cid']}), character('Eve', 'Kadmos')]};
const names = page => page.id('gf-account-rows').children.map(row => row.children[0].textContent);
const row = (page, name) => page.id('gf-account-rows').children.find(item => item.children[0].textContent === name);
async function create(page, password = PASSWORD) {
  await page.type('gf-create-password', password);
  await page.type('gf-create-again', password);
  await page.click('Create', 'gf-create');
}
async function add(page, name, password = 'pw of ' + name) {
  await page.type('gf-new-name', name);
  await page.type('gf-new-password', password);
  await page.click('Add account', 'gf-add');
}
async function unlock(page, password = PASSWORD) {
  await page.click('gf-open-unlock');
  await page.type('gf-unlock-password', password);
  await page.click('Unlock', 'gf-unlock');
}
// A file opened with a password and a key, as the page would: the accounts' names, or null when they don't open it
async function opened(page, file, password, key) {
  try {
    const gb = page.name('GBAccounts'), made = typeof file === 'string' ? JSON.parse(file) : file;
    const salt = Uint8Array.from(atob(made.salt), letter => letter.charCodeAt(0));
    return plain((await gb.unseal(made, await gb.deriveKey(password, key, salt, made.iterations))).accounts).map(account => account.name);
  } catch { return null; }
}
// Another PC, or another Chrome on this one, with the same key: its page writes this accounts file into the same folder
async function elsewhere(browser, change, stored = browser.stored) {
  const other = new Browser({answers, stored, now: browser.now + 60000});
  const page = await other.open({hash: 'accounts'});
  await unlock(page);
  await change(page);
}
"""

    def test_they_are_kept_in_chrome_and_in_the_helpers_folder(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  let page = await browser.open({hash: 'accounts'});
  assert.equal(page.text('status-accounts-text'), 'No accounts saved');
  await page.type('gf-create-password', PASSWORD);
  await page.type('gf-create-again', PASSWORD + '!');
  await page.click('Create', 'gf-create');
  assert.equal(page.text('gf-setup-status'), 'Those two passwords are different.');
  await create(page);
  assert.equal(page.text('status-accounts-text'), 'Accounts open');
  await add(page, 'one@example.com');
  assert.deepEqual(names(page), ['one@example.com']);
  assert.equal(page.text('gf-status'), '');
  // The same encrypted file in both places, and nothing readable in either
  assert.equal(JSON.stringify(browser.stored.gfSealed), folder.accounts);
  assert.ok(!JSON.stringify(browser.stored).includes('example.com'));
  // Opened again on a new page, with the password only
  await page.close();
  page = await browser.open({hash: 'accounts'});
  assert.equal(page.text('status-accounts-text'), 'Accounts locked');
  await unlock(page, 'wrong');
  assert.match(page.text('gf-unlock-status'), /^That password doesn't open them\. If it's the right one, the encryption key may be another file's/);
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com']);
""")

    def test_a_change_made_right_before_the_lock_is_kept(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const page = await browser.open({hash: 'accounts'});
  await create(page);
  // Two changes and the lock, faster than one of them is written
  await page.type('gf-new-name', 'one@example.com');
  page.find('Add account', 'gf-add').click();
  page.id('gf-new-name').value = 'two@example.com';
  page.find('Add account', 'gf-add').click();
  page.id('gf-lock').click();
  await page.settle();
  assert.equal(page.text('status-accounts-text'), 'Accounts locked');
  assert.equal(page.text('gf-status'), '');
  assert.deepEqual(await opened(page, folder.accounts, PASSWORD, browser.stored.gfKey), ['one@example.com', 'two@example.com']);
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com']);
  // Locked and unlocked while the change is still on its way
  await page.type('gf-new-name', 'three@example.com');
  page.find('Add account', 'gf-add').click();
  page.id('gf-lock').click();
  page.id('gf-unlock-password').value = PASSWORD;
  page.find('Unlock', 'gf-unlock').click();
  await page.settle();
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com', 'three@example.com']);
""")

    def test_unlocking_waits_for_what_is_being_saved(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const page = await browser.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  let release = browser.hold('encrypt');
  await add(page, 'two@example.com');
  await page.click('gf-lock');
  await unlock(page);
  assert.equal(page.text('gf-unlock-status'), 'Unlocking…');
  await release();
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com']);
  // Another tab saves while this one works out its key
  const other = await browser.open({hash: 'accounts'});
  await unlock(other);
  await page.click('gf-lock');
  release = browser.hold('deriveKey');
  await unlock(page);
  await add(other, 'three@example.com');
  await release();
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com', 'three@example.com']);
""")

    def test_every_file_written_while_the_password_changes_opens_with_one_of_them(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const page = await browser.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  // The new password is asked for twice: a slip in a hidden box would lock everything for good
  await page.type('gf-change-password', 'another horse');
  await page.type('gf-change-again', 'another hrose');
  await page.click('Change password', 'gf-change');
  assert.equal(page.text('gf-move-status'), 'Those two passwords are different.');
  await page.type('gf-change-again', 'another horse');
  folder.written.length = 0;
  // An account added in the moment the new password is being worked out
  page.id('gf-new-name').value = 'two@example.com';
  page.find('Change password', 'gf-change').click();
  page.find('Add account', 'gf-add').click();
  await page.settle();
  assert.equal(page.text('gf-move-status'), 'Password changed.');
  assert.ok(folder.written.length >= 2);
  for (const file of folder.written) {
    const either = await opened(page, file, PASSWORD, browser.stored.gfKey) || await opened(page, file, 'another horse', browser.stored.gfKey);
    assert.deepEqual(either, ['one@example.com', 'two@example.com']);
  }
  assert.deepEqual(await opened(page, folder.accounts, 'another horse', browser.stored.gfKey), ['one@example.com', 'two@example.com']);
  assert.deepEqual([page.id('gf-change-password').value, page.id('gf-change-again').value], ['', '']);
  // Kept in one of the two places is a changed password too
  folder.busy = 'GameforgeAccounts.json is in use.';
  await page.type('gf-change-password', 'second horse');
  await page.type('gf-change-again', 'second horse');
  await page.click('Change password', 'gf-change');
  assert.equal(page.text('gf-move-status'), 'Password changed.');
  assert.match(page.text('gf-status'), /^Saved, but the helper's folder didn't take its copy/);
  assert.equal((await opened(page, browser.stored.gfSealed, 'second horse', browser.stored.gfKey)).length, 2);
  // Kept nowhere: that isn't
  browser.storageFull = 'Quota exceeded.';
  folder.busy = 'GameforgeAccounts.json is in use.';
  await page.type('gf-change-password', 'third horse');
  await page.type('gf-change-again', 'third horse');
  await page.click('Change password', 'gf-change');
  assert.equal(page.text('gf-move-status'), 'The new password could not be saved, so the old one still counts.');
  assert.match(page.text('gf-status'), /^Could not save: Chrome couldn't keep its copy \(Quota exceeded\.\)|^Could not save: the helper's folder didn't take its copy/);
  // And it does count: the next change, with room again, is saved with it
  browser.storageFull = '';
  folder.busy = '';
  await add(page, 'three@example.com');
  assert.equal(page.text('gf-status'), '');
  assert.deepEqual(await opened(page, folder.accounts, 'second horse', browser.stored.gfKey), ['one@example.com', 'two@example.com', 'three@example.com']);
""")

    def test_a_newer_file_in_a_folder_that_could_not_be_read_is_never_written_over(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  let page = await browser.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  await page.close();
  await elsewhere(browser, other => add(other, 'two@example.com'));
  // This Chrome's page opens while the helper's folder can't be read, so it only has its own older copy
  browser.now += 120000;
  folder.busy = 'GameforgeAccounts.json is in use. Try again in a moment.';
  page = await browser.open({hash: 'accounts'});
  assert.equal(page.text('status-accounts-text'), 'Accounts locked');
  // Free again when they're unlocked: the newer file is the one that opens
  folder.busy = '';
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com']);
  await page.close();
  // Still in use at the unlocking: the older copy opens, and the next change finds the newer file
  await elsewhere(browser, other => add(other, 'three@example.com'));
  browser.now += 120000;
  folder.busy = 'GameforgeAccounts.json is in use. Try again in a moment.';
  page = await browser.open({hash: 'accounts'});
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com']);
  await add(page, 'while busy');
  assert.match(page.text('gf-status'), /^Saved, but the helper's folder didn't take its copy \(GameforgeAccounts\.json is in use/);
  assert.deepEqual(await opened(page, folder.accounts, PASSWORD, browser.stored.gfKey), ['one@example.com', 'two@example.com', 'three@example.com']);
  // Chrome's copy is the newer one now, so the folder's doesn't take its place
  await page.click('gf-lock');
  folder.busy = '';
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com', 'while busy']);
""")

    def test_a_newer_file_found_with_a_change_is_shown_and_says_so(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  let page = await browser.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  await page.close();
  await elsewhere(browser, other => add(other, 'two@example.com'));
  folder.busy = 'in use';
  page = await browser.open({hash: 'accounts'});
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com']);
  folder.busy = '';
  folder.written.length = 0;
  // Two changes in a row: neither is written over the newer file
  await page.type('gf-new-name', 'three@example.com');
  page.find('Add account', 'gf-add').click();
  page.id('gf-new-name').value = 'four@example.com';
  page.find('Add account', 'gf-add').click();
  await page.settle();
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com']);
  assert.match(page.text('gf-status'), /^The helper's folder had newer accounts .* make it again\.$/);
  assert.deepEqual(folder.written, []);
  assert.deepEqual(await opened(page, browser.stored.gfSealed, PASSWORD, browser.stored.gfKey), ['one@example.com', 'two@example.com']);
  await add(page, 'three@example.com');
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com', 'three@example.com']);
  assert.deepEqual(await opened(page, folder.accounts, PASSWORD, browser.stored.gfKey), ['one@example.com', 'two@example.com', 'three@example.com']);
  await page.close();
  // Saved elsewhere with a new password: this page locks rather than write over it
  await elsewhere(browser, async other => {
    await other.type('gf-change-password', 'another horse');
    await other.type('gf-change-again', 'another horse');
    await other.click('Change password', 'gf-change');
  });
  folder.busy = 'in use';
  page = await browser.open({hash: 'accounts'});
  await unlock(page);
  folder.busy = '';
  folder.written.length = 0;
  await add(page, 'four@example.com');
  assert.equal(page.text('status-accounts-text'), 'Accounts locked');
  assert.match(page.text('gf-unlock-status'), /saved with another password since/);
  assert.deepEqual(folder.written, []);
  await unlock(page, 'another horse');
  assert.equal(names(page).length, 3);
""")

    def test_nothing_new_is_made_over_a_file_the_page_could_not_see(self):
        self.run_page(r"""
  const first = new Browser({answers});
  let page = await first.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  const before = folder.accounts;
  // A new Chrome, whose page opens while the folder can't be read: it knows of no accounts
  const browser = new Browser({answers, now: first.now + 60000});
  folder.busy = 'in use';
  page = await browser.open({hash: 'accounts'});
  assert.equal(page.text('status-accounts-text'), 'No accounts saved');
  folder.busy = '';
  await create(page, 'a new password');
  assert.equal(folder.accounts, before);
  assert.equal(page.text('status-accounts-text'), 'Accounts need their key');
  assert.match(page.text('gf-key-status'), /^The helper's folder has an accounts file already, so that one is used/);
  assert.equal(browser.stored.gfKey, undefined);
  // Without a local host at all, Chrome's copy alone is made
  const alone = new Browser({answers: {}});
  page = await alone.open({hash: 'accounts'});
  await create(page);
  assert.equal(page.text('status-accounts-text'), 'Accounts open');
  assert.match(page.text('gf-status'), /^Saved, but the helper's folder didn't take its copy/);
  await add(page, 'one@example.com');
  assert.deepEqual(await opened(page, alone.stored.gfSealed, PASSWORD, alone.stored.gfKey), ['one@example.com']);
  // Two clicks on Create make one file
  folder.accounts = null;
  folder.written.length = 0;
  const twice = new Browser({answers});
  page = await twice.open({hash: 'accounts'});
  await page.type('gf-create-password', PASSWORD);
  await page.type('gf-create-again', PASSWORD);
  page.find('Create', 'gf-create').click();
  page.find('Create', 'gf-create').click();
  await page.settle();
  assert.equal(folder.written.length, 1);
  assert.deepEqual(await opened(page, twice.stored.gfSealed, PASSWORD, twice.stored.gfKey), []);
""")

    def test_a_damaged_file_in_the_folder_is_replaced_by_chromes_copy(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  let page = await browser.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  await page.close();
  const good = folder.accounts;
  for (const damaged of [good.slice(0, 80), '', null, '{"schema":1}']) {
    folder.accounts = damaged;
    page = await browser.open({hash: 'accounts'});
    assert.equal(folder.accounts, good);
    await page.close();
  }
  // Read in the middle of a write it only looks damaged: a second look finds the newer file
  await elsewhere(browser, other => add(other, 'two@example.com'));
  const newer = folder.accounts;
  let looks = 0;
  browser.answers = {...answers, 'gf-load': message => inParts(looks++ ? newer : newer.slice(0, 90), message)};
  page = await browser.open({hash: 'accounts'});
  assert.equal(folder.accounts, newer);
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com']);
""")

    def test_a_wrong_key_can_be_entered_again_and_never_replaces_the_right_one(self):
        self.run_page(r"""
  const first = new Browser({answers});
  let page = await first.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  const right = first.stored.gfKey, wrong = 'ab'.repeat(32);
  const browser = new Browser({answers, now: first.now + 60000});
  page = await browser.open({hash: 'accounts'});
  assert.equal(page.text('status-accounts-text'), 'Accounts need their key');
  await page.type('gf-key-input', wrong);
  await page.click('Use this key', 'gf-key-form');
  assert.equal(page.text('status-accounts-text'), 'Accounts locked');
  await unlock(page);
  assert.match(page.text('gf-unlock-status'), /takes another key\.$/);
  await page.click('gf-other-key');
  assert.equal(page.document.activeElement.id, 'gf-key-input');
  await page.type('gf-key-input', right.toUpperCase());
  await page.click('Use this key', 'gf-key-form');
  assert.equal(page.id('gf-need-key').hidden, true);
  assert.equal(page.text('gf-unlock-status'), '');
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com']);
  assert.equal(browser.stored.gfKey, right);
  // Another key tried over the right one: the right one stays until the other has opened the file
  await page.click('gf-lock');
  await page.click('gf-other-key');
  await page.type('gf-key-input', wrong);
  await page.click('Use this key', 'gf-key-form');
  await unlock(page);
  assert.equal(page.text('status-accounts-text'), 'Accounts locked');
  assert.equal(browser.stored.gfKey, right);
  await page.close();
  page = await browser.open({hash: 'accounts'});
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com']);
""")

    def test_a_row_being_edited_stays_when_new_data_comes_in(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const page = await browser.open({hash: 'accounts'});
  await create(page);
  for (const name of ['one@example.com', 'two@example.com', 'three@example.com']) await add(page, name);
  const edited = row(page, 'two@example.com');
  await page.click('Edit', edited);
  const [name, password, secondary, notes] = edited.querySelectorAll('input');
  assert.ok(page.document.activeElement === name);
  await page.type(password, 'half a new passw');
  const second = row(page, 'three@example.com');
  await page.click('Edit', second);
  await page.type(second.querySelectorAll('input')[3], 'typed too');
  password.focus();
  // A character logs out: the page reads the new data and draws everything again
  folder.bank = {made: '2026-12-26 12:05', characters: [...folder.bank.characters, character('Dan', 'Aynara', {roster: ['Dan']})]};
  await page.tick(61000);
  await page.fire('document', 'visibilitychange');
  assert.match(page.text('gf-characters'), /Dan/);
  assert.ok(page.document.activeElement === password);
  await add(page, 'four@example.com');
  await page.click('Copy account', row(page, 'one@example.com'));
  await page.click('gf-reveal');
  assert.deepEqual(names(page), ['one@example.com', 'two@example.com', 'three@example.com', 'four@example.com']);
  assert.ok(row(page, 'two@example.com') === edited);
  assert.equal(password.value, 'half a new passw');
  assert.equal(password.type, 'text');
  assert.equal(second.querySelectorAll('input')[3].value, 'typed too');
  await page.type(password, 'a new password');
  await page.type(secondary, 'second');
  await page.click('Save', edited);
  // The other one still waits
  assert.ok(row(page, 'three@example.com') === second);
  assert.equal(second.querySelectorAll('input')[3].value, 'typed too');
  assert.deepEqual(row(page, 'two@example.com').children.slice(1, 4).map(cell => cell.textContent), ['a new password', 'second', '']);
  await page.click('Cancel', second);
  assert.equal(row(page, 'three@example.com').children[3].textContent, '');
  // Locking closes what's being edited
  await page.click('Edit', row(page, 'three@example.com'));
  await page.click('gf-lock');
  await unlock(page);
  assert.equal(page.id('gf-account-rows').querySelectorAll('input').length, 0);
  assert.equal(names(page).length, 4);
""")

    def test_two_tabs_of_the_page_show_the_same_accounts(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const one = await browser.open({hash: 'accounts'});
  await create(one);
  await add(one, 'one@example.com');
  const two = await browser.open({hash: 'accounts'});
  await unlock(two);
  // Its own change isn't another tab's: what is typed meanwhile and the last message stay
  await one.type('gf-new-name', 'half typed');
  await one.click('Edit', row(one, 'one@example.com'));
  const typed = row(one, 'one@example.com').querySelectorAll('input')[1];
  await one.type(typed, 'half a passw');
  await add(two, 'two@example.com');
  assert.deepEqual(names(one), ['one@example.com', 'two@example.com']);
  assert.equal(typed.value, 'half a passw');
  await one.click('Save', row(one, 'one@example.com'));
  await two.click('gf-reveal');
  assert.equal(row(two, 'one@example.com').children[1].textContent, 'half a passw');
  assert.equal(row(two, 'two@example.com').children[1].textContent, 'pw of two@example.com');
  // Chrome tells a page about its own changes too, and late: an older one of them doesn't undo a newer one
  const late = browser.hold('storage events');
  await add(one, 'three@example.com');
  const later = browser.hold('storage events');
  await add(one, 'four@example.com');
  await late();
  await one.click('Delete', row(one, 'one@example.com'));
  await later();
  assert.deepEqual(names(one), ['two@example.com', 'three@example.com', 'four@example.com']);
  assert.deepEqual(names(two), names(one));
  await add(one, 'one@example.com');
  await one.click('Delete', row(one, 'three@example.com'));
  await one.click('Delete', row(one, 'four@example.com'));
  assert.deepEqual(names(two), ['two@example.com', 'one@example.com']);
  // The password changed in one: the other can't open the new file, so it locks
  await two.type('gf-change-password', 'another horse');
  await two.type('gf-change-again', 'another horse');
  await two.click('Change password', 'gf-change');
  assert.equal(two.text('status-accounts-text'), 'Accounts open');
  assert.equal(one.text('status-accounts-text'), 'Accounts locked');
  await unlock(one, 'another horse');
  assert.deepEqual(names(one), ['two@example.com', 'one@example.com']);
  // Deleted in one: the other has no key any more, and must not make a file nobody could open
  await two.click('gf-forgot');
  assert.deepEqual([one.text('status-accounts-text'), two.text('status-accounts-text')], ['No accounts saved', 'No accounts saved']);
  assert.equal(one.id('gf-setup').hidden, false);
  assert.deepEqual([folder.accounts, browser.stored.gfSealed, browser.stored.gfKey], [null, undefined, undefined]);
  await create(one, 'a third horse');
  assert.equal(one.text('status-accounts-text'), 'Accounts open');
  assert.equal(two.text('status-accounts-text'), 'Accounts locked');
""")

    def test_deleting_everything_waits_for_a_change_on_its_way(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  let page = await browser.open({hash: 'accounts'});
  await create(page);
  page.id('gf-new-name').value = 'one@example.com';
  page.find('Add account', 'gf-add').click();
  page.id('gf-forgot').click();
  await page.settle();
  assert.equal(page.confirms.length, 1);
  assert.deepEqual([folder.accounts, browser.stored.gfSealed, browser.stored.gfKey], [null, undefined, undefined]);
  assert.equal(page.text('status-accounts-text'), 'No accounts saved');
  // The helper's copy can't be deleted: it's said, and a new file isn't made over it unasked
  await create(page);
  await add(page, 'one@example.com');
  folder.busy = 'in use';
  await page.click('gf-forgot');
  assert.equal(page.text('gf-setup-status'), "The helper's folder still has its copy (in use): delete GameforgeAccounts.json there.");
""")

    def test_a_backup_is_loaded_and_counts_as_the_newest(self):
        self.run_page(r"""
  const first = new Browser({answers});
  let page = await first.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  const backup = folder.accounts, key = first.stored.gfKey;
  await page.close();
  // The folder's file is newer and another one: the backup asked for replaces it
  const other = new Browser({answers: {}, now: first.now + 600000});
  page = await other.open({hash: 'accounts'});
  await create(page, 'someone else');
  folder.accounts = JSON.stringify(other.stored.gfSealed);
  await page.close();
  const browser = new Browser({answers, now: first.now + 1200000});
  page = await browser.open({hash: 'accounts'});
  assert.equal(page.text('status-accounts-text'), 'Accounts need their key');
  page.id('gf-restore-key').files = [{text: async () => backup}];
  await page.fire('gf-restore-key', 'change');
  assert.equal(JSON.parse(folder.accounts).data, JSON.parse(backup).data);
  await page.close();
  page = await browser.open({hash: 'accounts'});
  await page.type('gf-key-input', key);
  await page.click('Use this key', 'gf-key-form');
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com']);
  // The folder refuses its copy: at the next opening the backup still counts, not the folder's file
  await add(page, 'two@example.com');
  browser.now += 60000;
  folder.busy = 'in use';
  page.id('gf-restore-key').files = [{text: async () => backup}];
  await page.fire('gf-restore-key', 'change');
  assert.equal(page.text('gf-key-status'), "Loaded, but the helper's folder didn't take its copy (in use).");
  folder.busy = '';
  await page.close();
  page = await browser.open({hash: 'accounts'});
  await unlock(page);
  assert.deepEqual(names(page), ['one@example.com']);
  // Loaded into a new Chrome that couldn't see the folder's file before: that one shows first, and only a second time replaces it
  const kept = folder.accounts;
  const blind = new Browser({answers, now: browser.now + 60000});
  folder.busy = 'in use';
  page = await blind.open({hash: 'accounts'});
  folder.busy = '';
  folder.written.length = 0;
  page.id('gf-restore-new').files = [{text: async () => JSON.stringify(other.stored.gfSealed)}];
  await page.fire('gf-restore-new', 'change');
  assert.deepEqual([folder.accounts, folder.written.length], [kept, 0]);
  assert.equal(page.text('gf-key-status'), "The helper's folder has an accounts file already, so that one is used. Load the backup again to replace it.");
  page.id('gf-restore-key').files = [{text: async () => JSON.stringify(other.stored.gfSealed)}];
  await page.fire('gf-restore-key', 'change');
  assert.equal(JSON.parse(folder.accounts).data, other.stored.gfSealed.data);
  // No accounts file at all
  page.id('gf-restore-key').files = [{text: async () => '{"hello": 1}'}];
  await page.fire('gf-restore-key', 'change');
  assert.equal(page.text('gf-key-status'), "That isn't a Gameforge accounts file.");
""")

    def test_a_refused_clipboard_is_said(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const page = await browser.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  const [account, password] = row(page, 'one@example.com').querySelectorAll('.gf-copy');
  await page.click(account);
  assert.equal(browser.clipboard, 'one@example.com');
  assert.deepEqual([account.className, account.textContent], ['gf-copy is-copied', 'Copy account: copied']);
  browser.clipboardWorks = false;
  await page.click(password);
  assert.deepEqual([password.className, password.textContent], ['gf-copy is-refused', 'Copy password: not copied']);
  // What is on the clipboard is still marked
  assert.equal(account.className, 'gf-copy is-copied');
  await page.click(account);
  assert.deepEqual([account.className, account.textContent], ['gf-copy is-refused', 'Copy account: not copied']);
  await page.click('gf-copy-key');
  assert.match(page.text('gf-move-status'), /^Chrome refused the clipboard, so the key was not copied/);
  browser.clipboardWorks = true;
  await page.click(password);
  assert.deepEqual([password.className, password.textContent], ['gf-copy is-copied', 'Copy password: copied']);
  assert.equal(browser.clipboard, 'pw of one@example.com');
  await page.click('gf-copy-key');
  assert.equal(browser.clipboard, browser.stored.gfKey);
""")

    def test_links_follow_a_finished_transfer_and_pasted_names(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  let page = await browser.open({hash: 'accounts'});
  await create(page);
  await add(page, 'one@example.com');
  // Bob and Ann have saved, Cid is only on their login screen
  await page.type('gf-paste', 'ann, CID;bob\nNobody');
  await page.click('gf-link-pasted');
  assert.equal(page.id('gf-paste').value, 'Nobody');
  assert.match(page.text('gf-status'), /^3 characters linked\. 1 name isn't a saved character, so it's left in the box\.$/);
  assert.match(page.text('gf-characters'), /^one@example\.com · Aynara · 3 characters/);
  // Bob went to another server and has logged in there since: the link goes along, and stays when the record is gone
  const at = new Date(browser.now).toISOString();
  const done = new Date(browser.now + 3600000).toISOString();
  browser.now += 7200000;
  const moved = new Date(browser.now - 1800000), two = value => String(value).padStart(2, '0');
  folder.bank = {made: '2026-12-26 14:00', characters: [folder.bank.characters[0], character('Bob', 'Kadmos', {roster: ['Bob', 'Eve'],
    saved: `${moved.getFullYear()}-${two(moved.getMonth() + 1)}-${two(moved.getDate())} ${two(moved.getHours())}:${two(moved.getMinutes())}`}), folder.bank.characters[2]]};
  await page.close();
  browser.stored.gbTransfers = {v: 1, list: [{id: 'aaaaaaaa1111', name: 'Bob', from: 'Aynara', to: 'Kadmos', state: 'done', at, seen: at, ended: done, done, account: [], events: []}]};
  // Only moved, not seen there yet: the link stays with the old server, where the character may turn up again after all
  const everybody = folder.bank;
  folder.bank = {made: '2026-12-26 12:00', characters: [character('Ann', 'Aynara', {roster: ['Ann', 'Bob', 'Cid']}), character('Bob', 'Aynara', {roster: ['Ann', 'Bob', 'Cid']})]};
  const finished = browser.stored.gbTransfers;
  for (const records of [{v: 1, list: [{...finished.list[0], state: 'moved', done: undefined}]}, undefined]) {
    browser.stored.gbTransfers = records;
    page = await browser.open({hash: 'accounts'});
    await unlock(page);
    assert.match(page.text('gf-characters'), records ? /one@example\.com · Kadmos · 1 character(?!s)/ : /one@example\.com · Aynara · 3 characters/);
    await page.close();
  }
  folder.bank = everybody;
  for (const records of [finished, undefined]) {
    browser.stored.gbTransfers = records;
    page = await browser.open({hash: 'accounts'});
    await unlock(page);
    assert.match(page.text('gf-characters'), /one@example\.com · Kadmos · 1 character(?!s)/);
    await page.close();
  }
  page = await browser.open({hash: 'accounts'});
  await unlock(page);
  assert.equal(row(page, 'one@example.com').children[4].textContent, '3');
  // Deleting the account unlinks them, and the other tables that name it are drawn again
  const characters = page.document.querySelector('[data-tab="characters"]'), accounts = page.document.querySelector('[data-tab="accounts"]');
  await page.click(characters);
  assert.match(page.text('tab-characters'), /one@example\.com/);
  await page.click(accounts);
  await page.click('Delete', row(page, 'one@example.com'));
  assert.match(page.text('gf-characters'), /^Not linked · Aynara · \d characters/);
  assert.deepEqual(await opened(page, folder.accounts, PASSWORD, browser.stored.gfKey), []);
  await page.click(characters);
  assert.doesNotMatch(page.text('tab-characters'), /one@example\.com/);
""")


class BankTests(PageCase):
    # The Bank page over new data, and the pictures every page shows
    prelude = r"""
const gear = (stats, more = {}) => ({dura: 100, maxDura: 100, plus: 0, tier: 0, freeSlots: 0, stats, runes: [], color: 'ffffff', ...more});
const sword = (slot, stats, more = {}) => ({slot, count: 1, id: '210001', name: 'Sword', icon: 'interface/icons/sword', gear: gear(stats, more)});
const thing = (slot, name, count = 1, id = '20000' + name.length) => ({slot, count, id, name, icon: 'interface/icons/' + name.toLowerCase()});
const saved = (...characters) => { folder.bank = {made: '2026-12-26 12:00', characters}; };
// The game's pictures, one dot each, by the name in "interface/icons/<name>": the number is how red the dot is
const pictures = {};
const picture = red => Buffer.from([4, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, red, 255]).toString('base64');
const dot = red => `dot ${red},0,0,255`;
const found = names => ({icons: Object.fromEntries(names.filter(name => name.split('/').pop() in pictures).map(name => [name, picture(pictures[name.split('/').pop()])]))});
answers['bank-icons'] = message => found(message.names);
const start = async (options = {}) => {
  const browser = new Browser({answers, ...options});
  return [browser, await browser.open({sizes: {'bank-grid': [800, 600]}})];
};
// How often the helper was asked for a picture
const asked = (browser, name) => browser.sent.filter(message => message.type === 'bank-icons').flatMap(message => message.names).filter(icon => icon === 'interface/icons/' + name).length;
const slots = page => page.id('bank-grid').querySelectorAll('.bank-slot').filter(slot => !slot.hidden);
const slot = (page, label) => slots(page).find(item => item.getAttribute('aria-label') === label);
const shows = (page, label) => slot(page, label).querySelector('img').src;
// The page looks for new data when somebody comes back to it, once a minute at most
const cameBack = async page => { await page.tick(61000); await page.fire('document', 'visibilitychange'); };
const panel = page => page.id('item-panel').hidden ? '' : page.text('item-panel');
"""

    def test_a_picture_the_game_does_not_have_is_looked_for_once(self):
        self.run_page(r"""
  Object.assign(pictures, {herb: 7, gem: 9});
  const sent = [{to: 'Bob', subject: 'One', at: 1766700000, items: 'Scroll', details: 'Scroll*230001*1*interface/icons/scroll'}, {to: 'Bob', subject: 'Two', at: 1766700001, items: 'Gem', details: 'Gem*230002*1*interface/icons/gem'}];
  saved(character('Ann', 'Aynara', {bag: [thing(1, 'Herb', 5), thing(2, 'Relic')], mail: {read: 0, sent}}), character('Bob', 'Aynara'));
  const [browser, page] = await start();
  assert.deepEqual(slots(page).map(item => item.getAttribute('aria-label')), ['Herb, 5', 'Relic, 1']);
  assert.deepEqual([shows(page, 'Herb, 5'), shows(page, 'Relic, 1')], [dot(7), '']);
  assert.deepEqual(['herb', 'relic', 'gem', 'scroll'].map(name => asked(browser, name)), [1, 1, 0, 0]);
  // Drawn again: with new data, as a favourite, and at every letter of a search
  folder.bank.characters[0].bag.push(thing(3, 'Gem'));
  await cameBack(page);
  assert.equal(shows(page, 'Gem, 1'), dot(9));
  await page.fire(slot(page, 'Relic, 1'), 'contextmenu', {clientX: 5, clientY: 5});
  page.find('Add to favourites', page.document.body).click();
  await page.settle();
  for (const text of ['t', 'th', 'thi', '']) {
    await page.click(page.document.querySelector('[data-tab="favourites"]'));
    assert.equal(page.id('favourite-grid').children.length, 1);
    await page.click(page.document.querySelector('[data-tab="mail"]'));
    await page.type('mail-sent-search', text);
    await page.tick(200);
  }
  assert.deepEqual(page.id('mail-sent').querySelectorAll('img[data-icon]').map(image => image.src).sort(), ['', dot(9)]);
  assert.deepEqual(['herb', 'relic', 'gem', 'scroll'].map(name => asked(browser, name)), [1, 1, 1, 1]);
  // Kept in this Chrome: a page opened later has them at once, and looks again for the one that wasn't there
  await page.close();
  const later = await browser.open({sizes: {'bank-grid': [800, 600]}});
  assert.equal(shows(later, 'Herb, 5'), dot(7));
  assert.deepEqual(['herb', 'relic', 'gem', 'scroll'].map(name => asked(browser, name)), [1, 2, 1, 1]);
""")

    def test_two_pages_that_want_the_same_picture_wait_for_one_look(self):
        self.run_page(r"""
  Object.assign(pictures, {herb: 7, gem: 9});
  saved(character('Ann', 'Aynara', {bag: [thing(1, 'Herb', 5), thing(2, 'Gem')]}));
  const stored = {bankRules: {version: 2, types: [], stats: 'match', always: [], quality: true, favourites: [{key: '200004', name: 'Herb', icon: 'interface/icons/herb'}, {key: '200003', name: 'Gem', icon: 'interface/icons/gem'}]}};
  // The first time the game's archive can't be read
  let go, busy = true, out = new Promise(resolve => { go = resolve; });
  answers['bank-icons'] = async message => { await out; if (busy) throw new Error('The archive is busy.'); return found(message.names); };
  const [browser, page] = await start({stored});
  const favourites = page.document.querySelector('[data-tab="favourites"]'), pictured = () => page.id('favourite-grid').querySelectorAll('img').map(image => image.src);
  await page.click(favourites);
  assert.deepEqual(['herb', 'gem'].map(name => asked(browser, name)), [1, 1]);
  go();
  await page.settle();
  assert.equal(page.text('bank-status'), "Icons couldn't be read: The archive is busy.");
  assert.deepEqual(pictured(), ['', '']);
  // Asked again with new data, the other way round: the Favourites page first. Still busy, for both
  out = new Promise(resolve => { go = resolve; });
  folder.bank.characters[0].gold = 66;
  await cameBack(page);
  await page.click(page.document.querySelector('[data-tab="bank"]'));
  assert.deepEqual(['herb', 'gem'].map(name => asked(browser, name)), [2, 2]);
  page.id('bank-status').textContent = '';
  go();
  await page.settle();
  assert.deepEqual([page.text('bank-status'), shows(page, 'Herb, 5'), shows(page, 'Gem, 1')], ["Icons couldn't be read: The archive is busy.", '', '']);
  // New data asks again. Both pages get their pictures from the one look, the one drawn later too
  busy = false;
  out = new Promise(resolve => { go = resolve; });
  folder.bank.characters[0].gold = 77;
  await cameBack(page);
  await page.click(favourites);
  go();
  await page.settle();
  assert.deepEqual(pictured(), [dot(9), dot(7)]);
  await page.click(page.document.querySelector('[data-tab="bank"]'));
  assert.deepEqual([shows(page, 'Herb, 5'), shows(page, 'Gem, 1')], [dot(7), dot(9)]);
  assert.deepEqual(['herb', 'gem'].map(name => asked(browser, name)), [3, 3]);
""")

    def test_a_page_drawn_again_between_two_batches_has_the_pictures_that_came(self):
        self.run_page(r"""
  // 24 pictures come in two batches, and the second one takes its time
  const names = Array.from({length: 24}, (none, n) => 'item' + n);
  names.forEach((name, n) => { pictures[name] = n + 1; });
  const sent = names.map((name, n) => ({to: 'Bob', subject: 'Mail ' + n, at: 1766700000 + n, items: name, details: `${name}*2300${n}*1*interface/icons/${name}`}));
  saved(character('Ann', 'Aynara', {mail: {read: 0, sent}}), character('Bob', 'Aynara'));
  let go;
  const out = new Promise(resolve => { go = resolve; });
  answers['bank-icons'] = async message => { if (message.names.length < 20) await out; return found(message.names); };
  const [browser, page] = await start();
  await page.click(page.document.querySelector('[data-tab="mail"]'));
  const dots = () => page.id('mail-sent').querySelectorAll('img[data-icon]').map(image => image.src).filter(Boolean).length;
  assert.equal(dots(), 20);
  await page.type('mail-sent-search', 'mail');
  await page.tick(200);
  assert.equal(dots(), 20);
  go();
  await page.settle();
  assert.equal(dots(), 24);
  assert.deepEqual(names.map(name => asked(browser, name)), names.map(() => 1));
""")

    def test_pictures_that_did_not_fit_into_the_answer_are_asked_for_again(self):
        self.run_page(r"""
  const names = ['Ash', 'Bone', 'Clay', 'Dust', 'Elm'];
  names.forEach((name, n) => { pictures[name.toLowerCase()] = n + 1; });
  const mail = {read: 0, sent: names.map((name, n) => ({to: 'Bob', subject: name, at: 1766700000, items: name, details: `${name}*2001${n}*1*interface/icons/${name.toLowerCase()}`}))};
  saved(character('Ann', 'Aynara', {bag: names.map((name, n) => thing(n + 1, name, 1, String(200100 + n))), mail}), character('Bob', 'Aynara'));
  // Two fit into an answer. A picture that doesn't fit into an answer of its own stays out, and the look ends
  answers['bank-icons'] = message => {
    const fits = message.names.filter(name => !name.endsWith('clay')).slice(0, 2);
    return {...found(fits), later: message.names.filter(name => !fits.includes(name))};
  };
  const [browser, page] = await start();
  assert.deepEqual(names.map(name => shows(page, name + ', 1')), [dot(1), dot(2), '', dot(4), dot(5)]);
  assert.ok(asked(browser, 'clay') <= 3);
  const before = browser.sent.length;
  await cameBack(page);
  // Another page has them too, those that came later as well, without asking
  await page.click(page.document.querySelector('[data-tab="mail"]'));
  assert.deepEqual(page.id('mail-sent').querySelectorAll('img[data-icon]').map(image => image.src).sort(), ['', dot(1), dot(2), dot(4), dot(5)]);
  assert.deepEqual(browser.sent.slice(before).map(message => message.type).filter(type => type === 'bank-icons'), []);
""")

    def test_pictures_nobody_could_look_for_are_asked_for_with_the_next_data(self):
        self.run_page(r"""
  // Without the local host, before the game's folder is chosen
  let chosen = false;
  pictures.herb = 7;
  answers['bank-icons'] = message => chosen ? found(message.names) : {icons: {}, noArchive: true};
  saved(character('Ann', 'Aynara', {bag: [thing(1, 'Herb', 5), thing(2, 'Relic')]}));
  const [browser, page] = await start();
  assert.equal(shows(page, 'Herb, 5'), '');
  await page.fire('bank-grid', 'scroll');
  await page.tick(100);
  assert.equal(asked(browser, 'herb'), 1);
  chosen = true;
  folder.bank.characters[0].gold = 6;
  await cameBack(page);
  assert.equal(shows(page, 'Herb, 5'), dot(7));
  folder.bank.characters[0].gold = 7;
  await cameBack(page);
  assert.deepEqual([asked(browser, 'herb'), asked(browser, 'relic')], [2, 2]);
""")

    def test_a_picture_that_comes_late_goes_to_its_own_favourite(self):
        self.run_page(r"""
  Object.assign(pictures, {gem: 9, herb: 7});
  saved(character('Ann', 'Aynara'));
  const stored = {bankRules: {version: 2, types: [], stats: 'match', always: [], quality: true, favourites: [{key: '200003', name: 'Gem', icon: 'interface/icons/gem'}, {key: '200004', name: 'Herb', icon: 'interface/icons/herb'}]}};
  let go;
  const out = new Promise(resolve => { go = resolve; });
  answers['bank-icons'] = async message => { await out; return found([...message.names].reverse()); };
  const [browser, page] = await start({stored});
  await page.click(page.document.querySelector('[data-tab="favourites"]'));
  // The first one is taken off the list before its picture comes, and that comes last
  await page.fire(page.id('favourite-grid').children[0], 'contextmenu', {clientX: 5, clientY: 5});
  page.find('Remove from favourites', page.document.body).click();
  await page.settle();
  assert.equal(page.id('favourite-grid').children.length, 1);
  go();
  await page.settle();
  assert.deepEqual(page.id('favourite-grid').querySelectorAll('img').map(image => image.src), [dot(7)]);
""")

    def test_a_favourite_nobody_holds_has_its_menu_too(self):
        self.run_page(r"""
  saved(character('Ann', 'Aynara', {bag: [thing(1, 'Herb', 5)]}));
  const stored = {bankRules: {version: 2, types: [], stats: 'match', always: [], quality: true, favourites: [{key: '200003', name: 'Gem', icon: 'interface/icons/gem'}, {key: '200004', name: 'Herb', icon: 'interface/icons/herb'}]}};
  const [browser, page] = await start({stored});
  await page.click(page.document.querySelector('[data-tab="favourites"]'));
  const favourites = () => page.id('favourite-grid').querySelectorAll('.is-favourite').map(item => item.textContent);
  const open = async at => { await page.fire(page.id('favourite-grid').children[at], 'contextmenu', {clientX: 5, clientY: 5}); return page.id('gf-menu').querySelectorAll('button').map(button => button.textContent); };
  assert.deepEqual(favourites(), ['Ge0', 'He5']);
  assert.ok((await open(1)).some(text => text === 'Select the character who holds it'));
  const menu = await open(0);
  assert.deepEqual([menu[0], menu.some(text => text.startsWith('Select'))], ['Remove from favourites', false]);
  await page.click('Exclude this item', 'gf-menu');
  assert.deepEqual(plain(browser.stored.bankExclusions.excluded), ['200003']);
  await open(0);
  await page.click('Bring this item back', 'gf-menu');
  assert.deepEqual(plain(browser.stored.bankExclusions.excluded), []);
  await open(0);
  await page.click('Remove from favourites', 'gf-menu');
  assert.deepEqual(favourites(), ['He5']);
""")

    # The panel is opened on the sword in Bob's third slot, which isn't like Ann's; then new data comes
    OPEN_ITEM = r"""
const ann = (...bag) => character('Ann', 'Aynara', {bag}), bob = (...bag) => character('Bob', 'Aynara', {bag});
const strong = ['Strength IX'], tough = ['Stamina VIII'], wise = ['Wisdom VII'];
// Opens the item whose panel says this
async function openOn(page, text) {
  for (const item of slots(page)) {
    await page.click(item);
    if (text.test(panel(page))) return;
    await page.click(item);
  }
  throw new Error('No item says ' + text);
}
async function each(cases, before, where, stored = {}) {
  for (const [what, characters, text] of cases) {
    saved(...before);
    const [browser, page] = await start({stored});
    await openOn(page, where);
    saved(...characters);
    await cameBack(page);
    if (text) assert.match(panel(page), text, what);
    else assert.equal(panel(page), '', what);
    await page.close();
  }
}
"""

    def test_new_data_keeps_the_open_item(self):
        self.run_page(self.OPEN_ITEM + r"""
  const text = (stats, who, slot) => new RegExp(`Stats: ${stats}\\D*1In all.*${who}1Aynara · Bag ${slot} `);
  await each([
    ['nothing about it changed', [ann(sword(1, strong)), bob(sword(3, tough), thing(4, 'Herb'))], text(tough, 'Bob', 3)],
    ['in another slot', [ann(sword(1, strong)), bob(sword(9, tough))], text(tough, 'Bob', 9)],
    ['with another character', [ann(sword(1, strong), sword(2, tough)), bob()], text(tough, 'Ann', 2)],
    ['worked on in its place', [ann(sword(1, strong)), bob(sword(3, wise))], text(wise, 'Bob', 3)],
    ['worked on, and just like others now', [ann(sword(1, strong)), bob(sword(3, strong))], /Stats: Strength IX.*2In all.*Ann.*Bob/],
    ['gone, though others of its kind are there', [ann(sword(1, strong)), bob(sword(8, wise))], null],
    ['gone', [ann(), bob()], null],
  ], [ann(sword(1, strong)), bob(sword(3, tough))], text(tough, 'Bob', 3));
  // An item without stats isn't the same as another without any
  await each([['gone, with another item in its place', [bob(thing(3, 'Gem'))], null], ['fewer', [bob(thing(8, 'Herb', 2))], /2In all.*Bob2Aynara · Bag 8 /]],
    [bob(thing(3, 'Herb', 5))], /Herb.*5In all/);
  // Everything in one stack, whatever its stats: the first of it may be gone
  const all = {bankRules: {version: 2, types: ['Weapons'], stats: 'all', always: [], quality: true, favourites: []}};
  await each([['the first of the stack gone, the other moved', [ann(), bob(sword(9, tough))], text(tough, 'Bob', 9)]], [ann(sword(1, strong)), bob(sword(3, tough))], /2In all/, all);
""")

    def test_new_data_keeps_the_open_item_among_copies_that_are_not_stacked(self):
        self.run_page(self.OPEN_ITEM + r"""
  const text = (stats, who, slot) => new RegExp(`Stats: ${stats}\\D*1In all.*${who}1Aynara · Bag ${slot} `);
  // Every copy on its own: Ann and Cid have one just like Bob's
  const apart = {bankRules: {version: 2, types: [], stats: 'apart', always: [], quality: true, favourites: []}};
  const cid = character('Cid', 'Aynara', {bag: [sword(2, tough)]});
  await each([
    ['nothing changed but the gold', [ann(sword(1, tough)), {...bob(sword(3, tough)), gold: 9}, cid], text(tough, 'Bob', 3)],
    ['in another slot', [ann(sword(1, tough)), bob(sword(9, tough))], text(tough, 'Bob', 9)],
    ['worked on in its place', [ann(sword(1, tough)), bob(sword(3, wise))], text(wise, 'Bob', 3)],
    ['in another slot, with another one in its place', [ann(sword(1, tough)), bob(sword(3, wise), sword(9, tough))], text(tough, 'Bob', 9)],
    ['mailed to Ann', [ann(sword(1, strong), sword(2, tough)), bob(sword(8, wise))], text(tough, 'Ann', 2)],
    ['gone', [ann(sword(1, strong)), bob(sword(8, wise))], null],
    ['gone, with another in the same slot of another character', [ann(sword(3, wise)), bob()], null],
  ], [ann(sword(1, tough)), bob(sword(3, tough))], text(tough, 'Bob', 3), apart);
""")

    def test_the_open_item_follows_the_stacking(self):
        self.run_page(self.OPEN_ITEM + r"""
  saved(ann(sword(1, tough)), bob(sword(3, tough), sword(4, tough)));
  const [browser, page] = await start();
  await openOn(page, /3In all.*Each copy/);
  // Without stacking it's one of the copies; ticked again, the stack
  const stack = async on => { page.id('bank-stack').checked = on; await page.fire('bank-stack', 'change'); };
  await stack(false);
  assert.match(panel(page), /1In all.*Ann1Aynara · Bag 1 /);
  await stack(true);
  assert.match(panel(page), /3In all.*Each copy/);
  // Only stacks of plain things: each sword on its own, until this one is always to be stacked
  page.id('bank-stack-identical').checked = false;
  await page.fire('bank-stack-identical', 'change');
  assert.match(panel(page), /1In all.*Ann1Aynara · Bag 1 /);
  await page.click('Always stack every copy of this item', 'item-panel');
  assert.match(panel(page), /3In all.*Each copy.*Stop always stacking this item/);
  // An item taken off the page keeps its panel, with the way back in it
  await page.click('Exclude this item', 'item-panel');
  assert.equal(slots(page).length, 0);
  assert.match(panel(page), /3In all.*Bring this item back/);
  await page.click('Bring this item back', 'item-panel');
  assert.equal(slots(page).length, 1);
""")

    def test_the_open_item_follows_new_data_while_a_search_or_another_page_hides_it(self):
        self.run_page(self.OPEN_ITEM + r"""
  saved(ann(sword(1, strong)), bob(sword(3, tough), thing(4, 'Herb')));
  const [browser, page] = await start();
  await openOn(page, /Stamina VIII/);
  // A search that leaves it out leaves its panel open, also over new data
  await page.type('bank-search', 'Herb');
  await page.tick(300);
  assert.equal(slots(page).length, 1);
  saved(ann(sword(1, strong)), bob(sword(9, tough), thing(4, 'Herb')));
  await cameBack(page);
  assert.equal(slots(page).length, 1);
  assert.match(panel(page), /Stamina VIII.*Bob.*Bag 9 /);
  // So does another page, where new data comes twice
  await page.click(page.document.querySelector('[data-tab="mail"]'));
  saved(ann(sword(1, strong)), bob(sword(12, tough), thing(4, 'Herb')));
  await cameBack(page);
  saved(ann(sword(1, strong)), bob(sword(15, tough), thing(4, 'Herb')));
  await cameBack(page);
  await page.click(page.document.querySelector('[data-tab="bank"]'));
  assert.match(panel(page), /Stamina VIII.*Bob.*Bag 15 /);
  await page.click(page.document.querySelector('[data-tab="mail"]'));
  saved(ann(sword(1, strong)), bob(thing(4, 'Herb')));
  await cameBack(page);
  await page.click(page.document.querySelector('[data-tab="bank"]'));
  assert.equal(panel(page), '');
""")

    def test_new_data_of_the_same_length_and_start_is_noticed_by_its_time(self):
        self.run_page(r"""
  // Over 300,000 letters, so the page gets it in two parts. Only the second one changes, and not in its length
  const filler = Array.from({length: 40}, (none, n) => character('Filler' + n, 'Aynara', {note: 'x'.repeat(9000)}));
  let written = '1';
  answers['bank-data'] = message => ({...inParts(JSON.stringify(folder.bank), message), ...(written && {written})});
  const zoe = count => saved(...filler, character('Zoe', 'Aynara', {bag: [thing(1, 'Herb', count)]}));
  zoe(5);
  const [browser, page] = await start();
  const parts = () => browser.sent.filter(message => message.type === 'bank-data').length;
  assert.deepEqual([slots(page).map(item => item.getAttribute('aria-label')), parts()], [['Herb, 5'], 2]);
  // Nothing new: only the first part is asked for
  await cameBack(page);
  assert.equal(parts(), 3);
  zoe(8);
  written = '2';
  await cameBack(page);
  assert.deepEqual([slots(page).map(item => item.getAttribute('aria-label')), parts()], [['Herb, 8'], 5]);
  // A local host from before that says no time
  written = '';
  await cameBack(page);
  assert.equal(parts(), 7);
  await cameBack(page);
  assert.equal(parts(), 8);
""")


class DetailsTests(PageCase):
    # One character's details, from the arrow on its row
    def test_the_details_say_what_is_saved_and_lead_to_its_items(self):
        self.run_page(r"""
  const herb = (slot, count = 1) => ({slot, count, id: '200001', name: 'Herb', icon: 'interface/icons/herb'});
  folder.bank = {made: '2026-12-26 12:00', characters: [
    character('Ann', 'Aynara', {bag: [herb(1), herb(2, 5)], bank: [herb(1)], gold: 1234567, note: 'Main'}),
    character('Bob', 'Aynara', {bag: [herb(1)], bagSlots: 0, bank: [herb(4)], bankSlots: 0, note: ''})]};
  const browser = new Browser({answers}), page = await browser.open({});
  await page.click(page.document.querySelector('[data-tab="characters"]'));
  const panel = page.id('character-panel');
  const open = async name => {
    await page.click(page.document.querySelector(`[aria-label="Details for ${name}"]`));
    assert.ok(panel.open);
    const cells = panel.querySelector('.detail-list').children;
    return Object.fromEntries(cells.filter(cell => cell.localName === 'dt').map(cell => [cell.textContent, cells[cells.indexOf(cell) + 1].textContent]));
  };
  const ann = await open('Ann');
  assert.equal(page.text('character-panel-title'), 'Ann');
  assert.equal(panel.querySelector('.detail-metric').childNodes[0].textContent, '1,234,567');
  assert.deepEqual([ann.Bag, ann.Bank, ann['Last saved'], ann['Login status'], ann['RoM account'], ann.Note],
    ['2 of 60 slots used', '1 of 40 slots used', '2026-12-26 11:00', 'Current', "Ann's account", 'Main']);
  panel.close();
  const bob = await open('Bob');
  assert.deepEqual([bob.Bag, bob.Bank, bob.Note], ['1 slot used', '1 slot used', undefined], 'a save from before it told how many slots there are');
  await page.click('Show this character\u2019s items', panel);
  await browser.tick(20); // the grid is drawn with the next frame
  assert.ok(!panel.open);
  assert.equal(page.id('bank-total').shown && page.text('bank-total'), '2 items in these', 'the Bank page, with Bob alone');
""")


class OneOfAKindTests(PageCase):
    def test_no_page_says_1_characters(self):
        self.run_page(r"""
  // One character with one item, one mail that is gone soon, one currency and one macro, on no RoM account a login screen has shown
  const macro = {slot: 0, name: 'dps', text: '/cast dps', icon: 3, library: 'm1', latest: true};
  answers['backup-overview'] = message => inParts(JSON.stringify({folder: 'C:\\Backups', gameRunning: false, noMacros: [], libraryError: null,
    characters: [{name: 'Ann', time: '2026-12-26T11:00:00Z', macros: [macro], newest: null, earlier: null, undo: false}],
    library: {groups: ['Favourites', 'Raid'], macros: [{id: 'm1', name: 'dps', icon: 3, text: '/cast dps', groups: []}]}}), message);
  const browser = new Browser({answers});
  const read = Math.floor(browser.now / 1000) - 60;
  folder.bank = {made: '2026-12-26 12:00', characters: [character('Ann', 'Aynara', {roster: [], bag: [{slot: 1, count: 1, id: '200001', name: 'Herb', icon: 'interface/icons/herb'}],
    currencies: [{key: 'account', name: 'Diamonds', amount: 3}, {key: 'honor', name: 'Honor', amount: 2}], mail: {read, inbox: [{from: 'Bob', subject: 'Hi', gold: 5, minutes: 600}], sent: []}})]};
  const page = await browser.open({});
  const wrong = [], seen = [];
  // textContent alone runs one card's last word into the next card's first
  const apart = node => node.childNodes ? node.childNodes.map(apart).join('\n') : node.textContent;
  for (const tab of page.document.querySelectorAll('[data-tab]')) {
    await page.click(tab);
    const body = page.document.body;
    for (const text of [body.textContent, apart(body), ...body.querySelectorAll('[title]').map(node => node.getAttribute('title'))]) {
      for (const hit of text.matchAll(/(?<![\d,.])1 (?:more )?(character|item|stack|mail|account|server|mailbox|macro|slot|day)((?:e?s)?)\b/g)) (hit[2] ? wrong : seen).push(`${tab.getAttribute('data-tab')}: ${hit[0]}`);
    }
  }
  assert.deepEqual([...new Set(wrong)], []);
  // The pages that count the character, so that the look above is at something
  for (const tab of ['mail', 'servers', 'currencies', 'accounts']) assert.ok(seen.includes(`${tab}: 1 character`), `${tab}: ${[...new Set(seen)].join(', ')}`);
  assert.ok(seen.includes('macros: 1 macro'));
""")


class HelperStateTests(PageCase):
    # How the helper is, at the top of the page and in the Connection panel. The Terminal's feed says it over one open
    # line; every other question starts a hidden PowerShell on the player's PC
    prelude = r"""
folder.bank = {made: '2026-12-26 12:00', characters: [character('Ann', 'Aynara')]};
const helper = {running: true, stopping: false, auto: false, hidden: false, since: '2026-12-26T10:00:00Z', bridged: true, state: 'watching'};
let bridge = 7, noHost = '';
const host = run => message => { if (noHost) throw new Error(noHost); return {...run(message), ...(bridge && {bridge})}; };
Object.assign(answers, {
  'terminal-feed': host(() => ({session: 'a1', seq: 0, events: [], helper})),
  'terminal-catalogue': host(() => ({commands: [], characters: [], excluded: [], banner: []})),
  'helper-info': host(() => helper),
  'helper-auto-start': host(() => Object.assign(helper, {running: true, auto: true, hidden: true, since: null})),
  'helper-auto-stop': host(() => Object.assign(helper, {running: false})),
});
const asked = (browser, ...types) => browser.sent.filter(message => types.includes(message.type)).length;
const top = page => `${page.text('status-helper')} | ${page.id('status-helper-chip').dataset.state}`;
const panel = page => [page.text('helper-status'), page.id('start-helper').hidden ? '' : 'Start', page.id('start-helper').disabled ? 'off' : '', page.id('stop-helper').hidden ? '' : 'Stop'].filter(Boolean).join(' ');
"""

    def test_an_open_page_starts_no_process_to_know_it(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const page = await browser.open();
  assert.equal(top(page), 'Helper running · 2 h 0 min | running');
  assert.equal(page.id('status-helper-chip').title, 'Running in its own window.');
  await page.click('status-helper-chip');
  assert.equal(panel(page), 'Helper is running. off Stop');
  await page.tick(600000);
  assert.equal(top(page), 'Helper running · 2 h 10 min | running');
  assert.equal(asked(browser, 'helper-info', 'helper-status'), 0);
  // Another window stops it: the page says so within seconds, in the panel too
  helper.stopping = true;
  await page.tick(4000);
  assert.equal(top(page), 'Helper stopping… | busy');
  Object.assign(helper, {stopping: false, running: false});
  await page.tick(4000);
  assert.equal(top(page), 'Helper stopped | stopped');
  assert.equal(panel(page), 'Helper is not running. Start');
  Object.assign(helper, {running: true, auto: true, hidden: true});
  await page.tick(4000);
  assert.equal(page.id('status-helper-chip').title, 'Started automatically, in the background.');
  helper.hidden = false;
  await page.tick(4000);
  assert.equal(page.id('status-helper-chip').title, 'Started automatically, with its window.');
  assert.equal(asked(browser, 'helper-info', 'helper-status'), 0);
  // While another tab is in front nobody is asked anything, and coming back shows how it is at once
  page.document.hidden = true;
  await page.fire('document', 'visibilitychange');
  await page.tick(4000);
  const before = browser.sent.length;
  await page.tick(600000);
  assert.equal(browser.sent.length, before);
  helper.running = false;
  page.document.hidden = false;
  await page.fire('document', 'visibilitychange');
  assert.equal(top(page), 'Helper stopped | stopped');
""")

    def test_without_an_answer_it_says_why_and_looks_on(self):
        self.run_page(r"""
  noHost = 'Specified native messaging host not found.';
  const browser = new Browser({answers});
  const page = await browser.open();
  assert.equal(top(page), 'Helper not set up | error');
  await page.click('status-helper-chip');
  assert.match(panel(page), /^Cannot reach the local bridge\. .* Specified native messaging host not found\. Start off$/);
  await page.tick(600000);
  assert.equal(asked(browser, 'helper-info'), 1);
  // Installed while the page is open
  noHost = '';
  await page.tick(12000);
  assert.deepEqual([top(page), panel(page)], ['Helper running · 2 h 10 min | running', 'Helper is running. off Stop']);
  // Files older than the page asks for
  bridge = 5;
  await page.tick(4000);
  assert.equal(top(page), 'Helper files out of date | error');
  bridge = undefined;
  await page.tick(4000);
  assert.equal(top(page), 'Helper files out of date | error');
  assert.equal(asked(browser, 'helper-info'), 1);
  // The button asks at once
  bridge = 7;
  await page.click('check-helper');
  assert.deepEqual([top(page), asked(browser, 'helper-info')], ['Helper running · 2 h 10 min | running', 2]);
""")

    def test_a_helper_from_before_the_bridge_is_asked_about_once(self):
        self.run_page(r"""
  // The feed only knows that something runs
  helper.bridged = false;
  answers['terminal-feed'] = host(() => ({session: null, seq: 0, events: [], helper: {running: true, stopping: false, bridged: false, state: 'unknown', since: null, auto: false}}));
  const browser = new Browser({answers});
  const page = await browser.open();
  assert.equal(top(page), 'Helper running · 2 h 0 min | running');
  await page.tick(600000);
  assert.equal(top(page), 'Helper running · 2 h 10 min | running');
  assert.equal(asked(browser, 'helper-info', 'helper-status'), 1);
""")

    def test_a_button_says_itself_how_it_goes(self):
        self.run_page(r"""
  helper.running = false;
  const browser = new Browser({answers});
  const page = await browser.open();
  await page.click('status-helper-chip');
  assert.equal(top(page), 'Helper stopped | stopped');
  // Starting takes three seconds. What the feed says meanwhile, a second into it, is old news
  await page.tick(2000);
  answers['helper-auto-start'] = host(() => ({starting: true}));
  page.id('auto-helper').checked = true;
  await page.fire('auto-helper', 'change');
  assert.equal(top(page), 'Helper starting… | busy');
  await page.tick(2900);
  assert.equal(top(page), 'Helper starting… | busy');
  Object.assign(helper, {running: true, auto: true, hidden: true, since: '2026-12-26T12:00:01Z'});
  await page.tick(200);
  assert.match(top(page), /^Helper running · .* \| running$/);
  assert.equal(panel(page), 'Helper is running. off Stop');
  assert.equal(browser.stored.autoHelper, true);
  // From then on the feed counts again
  helper.running = false;
  await page.tick(4000);
  assert.equal(top(page), 'Helper stopped | stopped');
  // One that can't be started
  answers['helper-auto-start'] = host(() => { throw new Error('No permission.'); });
  await page.fire('auto-helper', 'change');
  assert.deepEqual([page.text('bank-status'), top(page)], ['The helper could not be changed: No permission.', 'Helper stopped | stopped']);
  assert.equal(page.id('auto-helper').disabled, false);
""")

    def test_three_copies_of_the_page_know_of_each_other(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  const twice = page => !page.id('page-twice').hidden;
  const one = await browser.open();
  assert.equal(twice(one), false);
  const two = await browser.open(), three = await browser.open();
  assert.deepEqual([one, two, three].map(twice), [true, true, true]);
  await two.close();
  assert.deepEqual([one, three].map(twice), [true, true]);
  await three.close();
  assert.equal(twice(one), false);
""")


class AddonsJobTests(PageCase):
    # An install runs in a window of its own, behind Windows' permission prompt; the page follows how it goes
    prelude = r"""
folder.bank = {made: '2026-12-26 12:00', characters: [character('Ann', 'Aynara')]};
// What the host says about the last install, or an error's text while Global Bank's own folder is away
let job = null, away = '';
const list = () => { if (away) throw new Error(away); return {hasKit: true, kitVersion: '0.11.120', hubVersion: '0.4.35', gameRunning: false, kit: [{folder: 'zBag', title: 'zBag', version: '5.07-ck22'}], others: [], offloaded: [], job}; };
Object.assign(answers, {
  'addons-list': list,
  'addons-check': () => ({latestKit: '0.11.121', localKit: '0.11.120', ahead: false, packages: [{package: 'zBag', folder: 'zBag', title: 'zBag', latest: '5.07-ck23', installed: '5.07-ck22', state: 'update', bytes: 4096}]}),
  'addons-install': () => ({started: true, pid: 4321}),
});
const looks = browser => browser.sent.filter(message => message.type === 'addons-list').length;
const says = page => [page.text('addons-status'), page.text('addons-job')].filter(Boolean).join(' | ');
const toast = page => page.id('toast').hidden ? '' : page.text('toast');
async function installing(browser) {
  const page = await browser.open({hash: 'addons'});
  await page.click('addons-check');
  await page.click('Update from GitHub', 'addons-kit-rows');
  assert.equal(browser.sent.filter(message => message.type === 'addons-install').length, 1);
  return page;
}
// The host gives a start that never went on this name after five minutes
const starting = browser => ({state: 'starting', startedAt: new Date(browser.now).toISOString(), text: 'Starting the install window...'});
const later = (value, more) => ({...value, ...more});
"""

    def test_a_permission_prompt_may_stay_open_for_minutes(self):
        self.run_page(r"""
  for (const minutes of [0, 3, 10]) {
    const browser = new Browser({answers});
    // The answer to the button comes when the prompt is answered; the job began before it opened
    answers['addons-install'] = () => { job = starting(browser); browser.now += minutes * 60000; if (minutes >= 5) job.state = 'stopped'; return {started: true, pid: 4321}; };
    const page = await installing(browser);
    assert.match(says(page), /^Installing in its own window…/);
    // Its window takes ten seconds to come up on a slow PC, and half a minute for the work
    await page.tick(10000);
    job = later(job, {state: 'running', pid: 4321});
    await page.tick(30000);
    assert.equal(says(page), 'Installing in its own window… | An install is running in its own window…');
    job = later(job, {state: 'done', text: 'Installed: zBag 5.07-ck23.', finishedAt: new Date(browser.now).toISOString()});
    await page.tick(3000);
    assert.equal(toast(page), 'Installed: zBag 5.07-ck23.');
    assert.match(page.text('addons-job'), /Installed: zBag 5\.07-ck23\.$/);
    const asked = looks(browser);
    await page.tick(300000);
    assert.equal(looks(browser), asked, `${minutes} minutes: nobody asks any more once it's done`);
  }
""")

    def test_nobody_answers_while_global_bank_itself_is_replaced(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  answers['addons-install'] = () => { job = starting(browser); return {started: true, pid: 4321}; };
  const page = await installing(browser);
  await page.tick(3000);
  job = later(job, {state: 'running', pid: 4321});
  await page.tick(90000);
  away = 'Specified native messaging host not found.';
  await page.tick(40000);
  assert.equal(says(page), 'Installing in its own window… | An install is running in its own window…');
  away = '';
  job = later(job, {state: 'running', pid: 4321});
  await page.tick(20000);
  // The look that finds it done is also the one after which the host starts the helper again
  job = later(job, {state: 'done', text: 'Installed: Global Bank 1.6.16.', finishedAt: new Date(browser.now).toISOString()});
  await page.tick(3000);
  assert.equal(toast(page), 'Installed: Global Bank 1.6.16.');
  // When nothing answers for more than a minute, it says so and stops
  answers['addons-install'] = () => { job = starting(browser); away = 'Specified native messaging host not found.'; return {started: true, pid: 4321}; };
  await page.click('Update from GitHub', 'addons-kit-rows');
  await page.tick(50000);
  assert.match(says(page), /^Installing in its own window…/);
  await page.tick(15000);
  assert.match(says(page), /^Specified native messaging host not found\./);
  const asked = looks(browser);
  await page.tick(300000);
  assert.equal(looks(browser), asked);
""")

    def test_an_install_that_failed_or_was_closed_is_said_at_once(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  answers['addons-install'] = () => { job = starting(browser); return {started: true, pid: 4321}; };
  const page = await installing(browser);
  await page.tick(3000);
  job = later(job, {state: 'failed', text: 'The game is running. Close it, then press the button again.', finishedAt: new Date(browser.now).toISOString()});
  await page.tick(3000);
  assert.match(says(page), /^Last install \(.*\): The game is running\. Close it, then press the button again\.$/);
  let asked = looks(browser);
  await page.tick(300000);
  assert.equal(looks(browser), asked);
  await page.click('Update from GitHub', 'addons-kit-rows');
  await page.tick(3000);
  job = later(job, {state: 'running', pid: 4321});
  await page.tick(5000);
  job = later(job, {state: 'stopped'});
  await page.tick(3000);
  assert.match(says(page), /^Last install \(.*\): its window was closed before it finished\.$/);
  asked = looks(browser);
  await page.tick(300000);
  assert.equal(looks(browser), asked);
  // One whose window never came up
  await page.click('Update from GitHub', 'addons-kit-rows');
  await page.tick(200000);
  asked = looks(browser);
  await page.tick(300000);
  assert.deepEqual([looks(browser), toast(page), page.text('addons-status')], [asked, '', '']);
""")

    def test_a_folder_moved_while_the_game_runs_asks_for_a_restart(self):
        # Reload UI keeps the old addon's functions and hooks, and the hub waits for a restart as well
        self.run_page(r"""
  let gameRunning = true;
  const before = list;
  answers['addons-list'] = () => ({...before(), gameRunning, others: [{folder: 'zBag', title: 'zBag', version: '5.07'}], replaced: {zBag: {owner: 'zBag', title: 'zBag'}}});
  answers['addons-offload'] = answers['addons-delete'] = () => ({gameRunning, recycled: true});
  const browser = new Browser({answers});
  const page = await browser.open({hash: 'addons'});
  assert.match(page.text('addons-game'), /offloading and deleting take effect once you restart it\.$/);
  await page.click('Switch with zBag', 'addons-other-rows');
  assert.equal(page.text('addons-status'), 'Switched zBag with zBag. The game is running: restart it for this to take effect.');
  await page.click('Offload', 'addons-kit-rows');
  assert.equal(page.text('addons-status'), 'Offloaded zBag. The game is running: restart it for this to take effect.');
  await page.click('Delete', 'addons-other-rows');
  assert.equal(page.text('addons-status'), 'Moved to the Recycle Bin: zBag. The game is running: restart it for this to take effect.');
  gameRunning = false;
  await page.click('Offload', 'addons-kit-rows');
  assert.equal(page.text('addons-status'), 'Offloaded zBag.');
  assert.equal(page.text('addons-game'), '');
""")

    def test_a_page_opened_during_an_install_follows_it_too(self):
        self.run_page(r"""
  const browser = new Browser({answers});
  job = later(starting(browser), {state: 'running', pid: 4321});
  const page = await browser.open({hash: 'addons'});
  await page.tick(200000);
  job = later(job, {state: 'done', text: 'Installed: zBag 5.07-ck23.', finishedAt: new Date(browser.now).toISOString()});
  await page.tick(3000);
  assert.equal(toast(page), 'Installed: zBag 5.07-ck23.');
""")


class FolderModeTests(PageCase):
    # A PC without the helper: the page reads the save folders the player picked. What it makes of them is compared with
    # the helper itself in test_globalbank_folders.py
    prelude = r"""
const {Folder} = require(path.join(process.argv[1], 'page_dom.js'));
const save = (name, gold, more = '') => `GlobalBank_Char = "GB1~${name}~Mage~100~${gold}~60~80~0~t\`S~Aynara${more}"\r\n`;
const disk = new Folder('Runes of Magic');
const put = (name, gold, at) => disk.put(`${name}/SaveVariables.lua`, save(name, gold), at);
put('Ann', 100, '2026-12-26T11:00:00Z');
put('Bob', 200, '2026-12-26T11:00:00Z');
disk.put('GuildLog/today.txt', 'no character', '2026-12-26T11:00:00Z');
const file = name => disk.find(name).inside[0];
const reads = () => ['Ann', 'Bob'].map(name => file(name).reads).join(' ');
const list = page => page.name('GBFolders') && page.id('status-data').textContent;
const answer = async (page, type = 'bank-data') => { const coming = page.name('GBFolders').answer({type}); coming.catch(() => {}); await page.settle(); return coming; };
const golds = async page => Object.fromEntries(JSON.parse((await answer(page)).json).characters.map(character => [character.name, character.gold]));
const cameBack = async page => { await page.tick(61000); await page.fire('document', 'visibilitychange'); };
// The page without a local host, after its save folder was picked
async function chosen(browser, folder = disk) {
  const page = await browser.open();
  page.window.showDirectoryPicker = async () => folder;
  await page.click('choose-saves');
  return page;
}
"""

    def test_picked_folders_are_read_and_only_what_changed_again(self):
        self.run_page(r"""
  const browser = new Browser();
  const page = await chosen(browser);
  assert.equal(page.text('saves-status'), 'Using Runes of Magic.');
  assert.equal(page.text('nav-count-characters'), '2');
  assert.match(page.id('status-data').parentElement.title, /^2 characters · .* Read from your chosen folders\.$/);
  assert.equal(page.text('status-helper'), 'Reading your folders');
  assert.equal(reads(), '1 1');
  await cameBack(page);
  assert.equal(reads(), '1 1');
  // Ann logs out, and a new character with her; Bob's file isn't read again
  put('Ann', 150, new Date(browser.now - 5000));
  put('Cid', 1, new Date(browser.now - 5000));
  await cameBack(page);
  assert.equal(page.text('nav-count-characters'), '3');
  assert.equal(reads(), '2 1');
  assert.deepEqual(plain(await golds(page)), {Ann: 150, Bob: 200, Cid: 1});
  // A folder that's gone
  disk.drop('Bob');
  await cameBack(page);
  assert.equal(page.text('nav-count-characters'), '2');
  // Nothing new: the page isn't told to draw everything again
  const {written} = await answer(page);
  assert.equal((await answer(page)).written, written);
""")

    def test_a_file_the_game_is_writing_waits_for_the_next_look(self):
        self.run_page(r"""
  const browser = new Browser();
  const page = await chosen(browser);
  // Locked, then only half written: what was read before stays
  file('Ann').locked = true;
  put('Bob', 250, new Date(browser.now - 5000));
  assert.deepEqual(plain(await golds(page)), {Ann: 100, Bob: 250});
  assert.equal((await answer(page, 'bank-refresh')).output, 'Read 2 characters from your save files. The game is still writing 1 file, so try again in a moment.');
  file('Ann').locked = false;
  disk.put('Ann/SaveVariables.lua', 'Something = 1\r\nGlobalBank_Ch', new Date(browser.now - 500));
  assert.deepEqual(plain(await golds(page)), {Ann: 100, Bob: 250});
  put('Ann', 175, new Date(browser.now - 100));
  await page.tick(3000);
  assert.deepEqual(plain(await golds(page)), {Ann: 175, Bob: 250});
  assert.equal((await answer(page, 'bank-refresh')).output, 'Read 2 characters from your save files.');
  // One that is new is read at once, busy or not
  put('Cid', 3, new Date(browser.now - 100));
  assert.deepEqual(plain(await golds(page)), {Ann: 175, Bob: 250, Cid: 3});
  // A clock that was put back doesn't keep a file waiting
  put('Ann', 180, new Date(browser.now + 3600000));
  assert.equal((await golds(page)).Ann, 180);
""")

    def test_who_is_not_tracked_comes_from_the_game_folder(self):
        self.run_page(r"""
  const game = new Folder('Runes of Magic');
  const browser = new Browser();
  const page = await chosen(browser);
  page.window.showDirectoryPicker = async () => game;
  await page.click('choose-game');
  assert.match(page.text('folders-status'), /^That isn't it: it has no fdb\\interface\.fdb\./);
  game.put('fdb/interface.fdb', '', '2026-01-01T00:00:00Z');
  await page.click('choose-game');
  assert.equal(page.text('game-status'), 'Using Runes of Magic.');
  // Nobody was taken off the list there yet
  assert.deepEqual(plain(await golds(page)), {Ann: 100, Bob: 200});
  const excluded = game.put('Interface/GlobalBankHelper/ExcludedCharacters.json', JSON.stringify({schemaVersion: 1, names: ['ANN']}), '2026-12-26T11:00:00Z');
  await cameBack(page);
  assert.equal(page.text('nav-count-characters'), '1');
  // One that can't be read isn't taken for an empty one
  const inside = game.find('interface').find('GlobalBankHelper');
  inside.inside[0].locked = true;
  put('Bob', 300, new Date(browser.now - 5000));
  await cameBack(page);
  assert.match(page.text('bank-status'), /^Could not read new data: .*ExcludedCharacters\.json/);
  assert.equal(page.text('nav-count-characters'), '1');
  inside.inside[0].locked = false;
  await cameBack(page);
  assert.deepEqual(plain(await golds(page)), {Bob: 300});
""")

    def test_chrome_asks_again_after_it_was_closed(self):
        self.run_page(r"""
  const browser = new Browser();
  let page = await chosen(browser);
  await page.close();
  disk.access = 'prompt';
  page = await browser.open();
  assert.equal(page.id('folders-allow').hidden, false);
  assert.equal(page.text('folders-status'), 'Chrome needs your OK to read these folders again.');
  assert.equal(page.text('nav-count-characters'), '');
  await assert.rejects(answer(page), /Chrome needs your OK to read your save folder/);
  await page.click('folders-allow');
  assert.equal(page.id('folders-allow').hidden, true);
  assert.equal(page.text('nav-count-characters'), '2');
""")
