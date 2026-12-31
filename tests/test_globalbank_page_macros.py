"""The Macros and Addon settings pages of the extension, in the small browser of page_dom.js."""
import unittest

from test_globalbank_page import PageCase


class MacroPageCase(PageCase):
    # The helper's side of these pages: what the characters' save files, their backups and the library hold. Its own
    # tests check that it reads and writes the game's files like this.
    prelude = r"""
const HOUR = 3600000, NOW = Date.UTC(2026, 11, 26, 12);
const stamp = hours => ({time: new Date(NOW - hours * HOUR).toISOString(), size: 72128});
const macro = (name, text = '/cast ' + name, icon = 3) => ({name, text, icon});
const same = (one, other) => one.name === other.name && one.text === other.text;
// macros, newest, earlier and before: {slot: macro}. A character without any of them has no macro file yet.
const saves = {
  Ann: {macros: {0: macro('dps'), 3: macro('heal new')}, newest: {0: macro('dps'), 3: macro('heal')}, earlier: {3: macro('heal')}},
  Bob: {macros: {0: macro('pull'), 1: macro('dps')}, newest: {0: macro('pull')}},
  Cid: {},
};
const library = {groups: ['Favourites', 'Raid'], macros: []};
// broken: an error's text while the save files can't be read. old: answers as before 1.6.16. fails: {request: text}, once each.
const helper = {libraryError: '', broken: '', old: false, gameRunning: false, unreadable: [], fails: {}, looks: 0, shown: ''};
let made = 0;
function look() {
  const characters = [], noMacros = [];
  for (const [name, save] of Object.entries(saves)) {
    const found = Object.entries(!save.problem && save.macros || {}).map(([slot, kept]) => ({slot: Number(slot), ...kept}));
    for (const one of found) {
      if (helper.libraryError) break;
      let entry = library.macros.find(other => same(one, other));
      if (!entry) library.macros.push(entry = {id: 'm' + ++made, name: one.name, icon: one.icon, text: one.text, groups: []});
      Object.assign(one, {library: entry.id, latest: true});
    }
    if (!found.length && !save.newest && !save.problem) { noMacros.push(name); continue; }
    characters.push({name, time: stamp(0), macros: found, newest: save.newest ? stamp(1) : null, earlier: save.earlier ? stamp(26) : null, undo: !!save.before, ...(save.problem && {problem: save.problem})});
  }
  return {folder: 'C:\\Backups', gameRunning: helper.gameRunning, characters, noMacros, library: helper.libraryError ? null : library, libraryError: helper.libraryError || null};
}
const changing = (name, change) => {
  const save = saves[name];
  if (save.problem) throw new Error(`The macro file of ${name} has a layout Global Bank does not know.`);
  save.before = {...save.macros};
  change(save.macros);
};
const requests = {
  'backup-overview': message => {
    if (!message.offset) { if (helper.broken) throw new Error(helper.broken); helper.looks++; helper.shown = JSON.stringify(look()); }
    return inParts(helper.shown, message);
  },
  'backup-macros': message => ({macros: Object.entries(saves[message.character][message.from]).map(([slot, kept]) => ({slot: Number(slot), ...kept}))}),
  'backup-restore-macros': ({character: name, slot, from}) => {
    const save = saves[name], source = save[from];
    if (slot < 0) { save.before = save.macros; save.macros = {...source}; delete save.problem; return {}; }
    changing(name, macros => { if (source[slot]) macros[slot] = source[slot]; else delete macros[slot]; });
    return {};
  },
  'backup-macro-set': ({characters, slot, firstFree, icon, name, text}) => {
    const full = [], had = [];
    for (const person of characters) {
      if (!saves[person].macros || saves[person].problem) {
        if (firstFree || helper.old) { full.push(person); continue; }
        throw new Error(`${person} has no macro file yet. Log this character in and out once, then try again.`);
      }
      if (firstFree && Object.values(saves[person].macros).some(one => same(one, {name, text}))) { had.push(person); continue; }
      changing(person, macros => {
        let at = slot;
        if (firstFree) for (at = 0; macros[at];) at++;
        if (icon === -1) delete macros[at]; else macros[at] = {name, text, icon};
      });
    }
    return helper.old ? {full} : {full, had};
  },
  'macro-save': ({id, name, icon, text, groups, apply}) => {
    if (helper.libraryError) throw new Error(helper.libraryError);
    let entry = library.macros.find(one => one.id === id);
    const before = {...entry};
    if (!entry) library.macros.push(entry = {id: 'm' + ++made});
    Object.assign(entry, {name, icon, text, groups});
    let changedCharacters = 0;
    if (apply) {
      for (const [person, save] of Object.entries(saves)) {
        const at = Object.keys(save.macros || {}).filter(slot => same(save.macros[slot], before));
        if (!at.length || helper.unreadable.includes(person)) continue;
        changing(person, macros => { for (const slot of at) macros[slot] = {name, text, icon}; });
        changedCharacters++;
      }
    }
    return {entry: {...entry}, changedCharacters, unreadable: apply ? helper.unreadable : []};
  },
  'macro-groups': ({id, groups}) => {
    const entry = library.macros.find(one => one.id === id);
    entry.groups = groups;
    library.groups = [...new Set([...library.groups, ...groups])];
    return {entry: {...entry}, groups: library.groups};
  },
  'macro-delete': ({id, deleted}) => {
    const entry = library.macros.find(one => one.id === id);
    if (deleted) entry.deleted = true; else delete entry.deleted;
    return {entry: {...entry}};
  },
  'macro-group-list': ({action, group, to}) => {
    const list = library.groups, renamed = [];
    if (action === 'add') list.push(group);
    if (action === 'remove') list.splice(list.indexOf(group), 1);
    if (action === 'rename') list[list.indexOf(group)] = to;
    for (const entry of library.macros) {
      if (!entry.groups.includes(group) || action === 'add') continue;
      entry.groups = action === 'rename' ? entry.groups.map(name => (name === group ? to : name)) : entry.groups.filter(name => name !== group);
      renamed.push({id: entry.id, groups: entry.groups});
    }
    return {groups: list, macros: renamed};
  },
  'macro-icons': () => ({categories: [{code: '10000', name: 'Extra'}], stock: ['interface\\icons\\one', 'interface\\icons\\two']}),
  'macro-icon-list': () => ({paths: ['icons/first', 'icons/second']}),
  'bank-icons': message => ({images: Object.fromEntries((message.names || []).map(name => [name, null]))}),
};
// Holds the answer to the next request of a kind, made when it was asked, until the function this gives is called
const waiting = {};
function hold(type) {
  let release;
  const free = new Promise(resolve => { release = resolve; });
  waiting[type] = free;
  return page => { release(); return page.settle(); };
}
for (const [type, run] of Object.entries(requests)) {
  answers[type] = async message => {
    const held = waiting[type];
    delete waiting[type];
    let answer, failed = helper.fails[type] && new Error(helper.fails[type]);
    delete helper.fails[type];
    if (!failed) { try { answer = run(message); } catch (error) { failed = error; } }
    if (held) await held;
    if (failed) throw failed;
    return answer;
  };
}
folder.bank = {made: '2026-12-26 12:00', characters: ['Ann', 'Bob', 'Cid'].map(name => character(name, 'Aynara'))};
const tab = (page, name) => page.click(page.document.querySelector(`[data-tab="${name}"]`));
const sentOf = (browser, type) => browser.sent.filter(message => message.type === type);
// The page on one of these two tabs, with these characters selected
async function start({hash = 'macros', selected = [], ...more} = {}) {
  const browser = new Browser({answers, stored: {gbSelection: selected.map(name => 'aynara|' + name.toLowerCase())}});
  return {browser, page: await browser.open({hash, ...more})};
}
const slot = (page, index) => page.id('macro-slots').children[index];
const isDifferent = node => node.classList.contains('different');
// The macros shown in the window, as "slot name"
const shownMacros = page => page.id('macro-slots').children.map((node, index) => [index, node.querySelector('.macro-slot-name')?.textContent]).filter(([, name]) => name !== undefined).map(([index, name]) => `${index} ${name}`);
const rows = page => page.id('macro-rows').querySelectorAll('.macro-row');
const rowNames = page => rows(page).map(row => row.querySelector('.macro-row-name').textContent);
const libraryRow = (page, name) => rows(page).find(row => row.querySelector('.macro-row-name').textContent === name);
const openRow = (page, name) => page.click(libraryRow(page, name).querySelector('.macro-row-head'));
// Typed into the box and Enter pressed, so the box still has the focus
const pickCharacter = (page, name) => { page.id('macro-character').focus(); return page.choose('macro-character', name); };
const status = page => page.text('macro-status');
"""


class MacrosTests(MacroPageCase):
    def test_damaged_and_busy_files_are_named_and_can_be_put_back(self):
        self.run_page(r"""
  saves.Bob.problem = 'damaged';
  Object.assign(saves, {Eve: {macros: {5: macro('eve')}, newest: {5: macro('eve')}, problem: 'busy'}, Fay: {macros: {}, problem: 'damaged'}});
  const {browser, page} = await start();
  assert.equal(page.text('macro-trouble'), 'Damaged macro files: Bob, FayMacro files in use by another program right now: Eve');
  assert.deepEqual(shownMacros(page), ['0 dps', '3 heal new']);
  await page.click('Bob', 'macro-trouble');
  assert.equal(page.id('macro-character').value, 'Bob');
  assert.equal(page.text('macro-slot-detail'), 'The macro file of Bob is damaged, so its macros can\u2019t be shown or changed here. Choose a backup below, then press Put all of them back. '
    + 'Do that before this character logs in: the game would save what it could still read.');
  // Nothing goes into such a file: no button, no double click, no macro dragged onto it
  await openRow(page, 'dps');
  assert.deepEqual([page.id('macro-slot-edit').disabled, page.id('macro-slot-clear').disabled, page.id('macro-slot-put').disabled], [true, true, true]);
  await page.fire(slot(page, 0), 'dblclick');
  assert.equal(page.id('macro-dialog').open, false);
  await page.fire(slot(page, 0), 'drop', {dataTransfer: {getData: () => library.macros[0].id}});
  assert.equal(sentOf(browser, 'backup-macro-set').length, 0);
  // Nor one macro of a backup, only all of them
  await page.choose('macro-compare', 'newest');
  await page.click(slot(page, 0));
  assert.match(page.text('macro-slot-detail'), /In the backup: pull, icon 3/);
  assert.equal(page.id('macro-slot-detail').querySelectorAll('button').length, 0);
  await page.click('macro-restore-all');
  assert.deepEqual(sentOf(browser, 'backup-restore-macros').map(({character: name, slot: at, from}) => [name, at, from]), [['Bob', -1, 'newest']]);
  assert.equal(status(page), 'Put the macros of Bob back from the newest backup.');
  assert.deepEqual(shownMacros(page), ['0 pull']);
  assert.equal(page.id('macro-slot-edit').disabled, false);
  assert.equal(page.text('macro-trouble'), 'Damaged macro files: FayMacro files in use by another program right now: Eve');
  // No backup to put back
  await page.click('Fay', 'macro-trouble');
  assert.match(page.text('macro-slot-detail'), /^The macro file of Fay is damaged, .* There is no backup of it\. The game keeps what it can still read, and writes a new file when this character logs out\.$/);
  await page.click('Eve', 'macro-trouble');
  assert.equal(page.text('macro-slot-detail'), 'The macro file of Eve is in use by another program right now. Press Read the save files again in a moment.');
  saves.Eve.problem = 'damaged';
  await page.click('macro-refresh');
  assert.equal(page.text('macro-trouble'), 'Damaged macro files: Eve, Fay');
  delete saves.Eve.problem;
  delete saves.Fay;
  await page.click('macro-refresh');
  assert.deepEqual([page.id('macro-character').value, ...shownMacros(page)], ['Eve', '5 eve']);
  // Nothing is left of the warning, so it takes no room either
  assert.equal(page.id('macro-trouble').childNodes.length, 0);
""")

    def test_many_damaged_files_are_counted(self):
        self.run_page(r"""
  for (let i = 1; i <= 33; i++) saves['D' + String(i).padStart(2, '0')] = {macros: {}, problem: 'damaged'};
  const {page} = await start();
  assert.match(page.text('macro-trouble'), /^Damaged macro files: D01, D02, .*, D30 and 3 more$/);
""")

    def test_a_library_that_cannot_be_read_stays_in_sight_and_stops_no_character(self):
        self.run_page(r"""
  const error = helper.libraryError = 'The macro library is damaged. To get it back, copy its backup A over B.';
  const {browser, page} = await start();
  assert.equal(page.text('macro-trouble'), error);
  assert.equal(page.text('macro-rows'), 'The library can\u2019t be read right now.');
  await page.click('macro-refresh');
  assert.deepEqual([page.text('macro-trouble'), status(page)], [error, '']);
  assert.deepEqual(shownMacros(page), ['0 dps', '3 heal new']);
  await page.fire(slot(page, 0), 'dblclick');
  await page.type('macro-edit-text', '/cast better');
  await page.click('Save', 'macro-edit-form');
  assert.equal(page.id('macro-dialog').open, false);
  assert.equal(saves.Ann.macros[0].text, '/cast better');
  assert.equal(status(page), `Saved macro 1 of Ann. Log in to see it. The library didn\u2019t take it: ${error}`);
  // A new one for the library itself is not saved, and stays in its window
  await page.click('macro-new');
  await page.type('macro-edit-name', 'fresh');
  await page.click('Save', 'macro-edit-form');
  assert.deepEqual([page.id('macro-dialog').open, page.text('macro-edit-error'), page.id('macro-edit-name').value], [true, error, 'fresh']);
  helper.libraryError = '';
  await page.click('Save', 'macro-edit-form');
  assert.equal(status(page), 'Saved "fresh" in the library. In game, press Import in the macro window to use it.');
  assert.equal(page.id('macro-trouble').childNodes.length, 0);
""")

    def test_a_character_without_a_macro_file_says_so(self):
        # A helper from before 1.6.16 answered with a list, and the page said it was saved
        for old in ('false', 'true'):
            with self.subTest(old=old):
                self.run_page(r"""
  helper.old = %s;
  const {browser, page} = await start();
  const WHY = 'Cid has no macro file yet. Log this character in and out once, then try again.';
  await openRow(page, 'dps');
  await pickCharacter(page, 'Cid');
  assert.deepEqual([shownMacros(page), page.text('macro-slot-detail'), page.text('macro-slot-edit')], [[], 'Macro 1 is empty.', 'Create\u2026']);
  await page.click('macro-slot-edit');
  await page.type('macro-edit-name', 'first');
  await page.click('Save', 'macro-edit-form');
  assert.deepEqual([page.id('macro-dialog').open, page.text('macro-edit-error'), page.id('macro-edit-name').value], [true, WHY, 'first']);
  assert.equal(sentOf(browser, 'macro-save').length, 0);
  await page.click('macro-edit-cancel');
  await page.click('macro-slot-put');
  assert.equal(status(page), WHY);
  // After one login and logout
  saves.Cid.macros = {};
  await page.click('macro-slot-put');
  assert.equal(status(page), 'Put "dps" in macro 1 of Cid. Log in to see it.');
  assert.deepEqual(shownMacros(page), ['0 dps']);
""" % old)

    def test_a_macro_goes_to_many_characters_in_parts(self):
        self.run_page(r"""
  const names = Array.from({length: 250}, (_, i) => 'C' + (i + 1));
  for (const name of names) saves[name] = {macros: {0: macro('own ' + name)}, newest: {}};
  folder.bank.characters.push(...names.map(name => character(name, 'Aynara')));
  saves.C2.macros[7] = macro('dps');
  saves.C120.macros[0] = macro('dps');
  saves.C7.problem = 'damaged';
  let agreed = false;
  const {browser, page} = await start({selected: names, confirm: () => agreed});
  await openRow(page, 'dps');
  await page.click('Put on selected characters', 'macro-rows');
  assert.deepEqual([page.confirms, sentOf(browser, 'backup-macro-set').length], [['Put "dps" in the first empty macro slot of 250 characters? A copy of each file is kept first.'], 0]);
  agreed = true;
  // The bridge goes away after the first part: what was done is said, and the page shows it
  const looks = helper.looks;
  let parts = 0;
  const run = answers['backup-macro-set'];
  answers['backup-macro-set'] = message => { if (++parts === 2) throw new Error('Native host has exited.'); return run(message); };
  await page.click('Put on selected characters', 'macro-rows');
  assert.equal(status(page), 'Native host has exited. Put on 98 characters. Log in to see it. 1 character already had it. No room, or no macro file that can be read: C7.');
  assert.equal(helper.looks, looks + 1);
  assert.equal(saves.C1.macros[1].name, 'dps');
  assert.equal(saves.C101.macros[1], undefined);
  assert.equal(libraryRow(page, 'dps').querySelector('.macro-row-count').textContent, 'On 102 characters');
  // Pressed again, nobody gets it twice
  await page.click('Put on selected characters', 'macro-rows');
  assert.deepEqual(sentOf(browser, 'backup-macro-set').map(message => message.characters.length), [100, 100, 100, 100, 50]);
  assert.equal(status(page), 'Put on 149 characters. Log in to see it. 100 characters already had it. No room, or no macro file that can be read: C7.');
  for (const name of names) if (name !== 'C7') assert.equal(Object.values(saves[name].macros).filter(one => one.name === 'dps').length, 1, name);
  await page.click('Put on selected characters', 'macro-rows');
  assert.equal(status(page), '249 characters already had it. No room, or no macro file that can be read: C7.');
  // Nothing was asked for yet: only the error, and nothing to read again
  answers['backup-macro-set'] = () => { throw new Error('Close the game first.'); };
  const before = helper.looks;
  await page.click('Put on selected characters', 'macro-rows');
  assert.deepEqual([status(page), helper.looks], ['Close the game first.', before]);
""")

    def test_nobody_selected_is_said_before_anything_is_asked(self):
        self.run_page(r"""
  const {browser, page} = await start();
  await openRow(page, 'dps');
  await page.click('Put on selected characters', 'macro-rows');
  assert.deepEqual([status(page), page.confirms, sentOf(browser, 'backup-macro-set').length], ['Select the characters first: click them on any tab.', [], 0]);
""")

    def test_a_backup_that_comes_late_never_shows_for_another_character(self):
        self.run_page(r"""
  const {page} = await start();
  const none = () => assert.deepEqual([page.id('macro-compare').value, page.id('macro-restore-all').hidden, page.id('macro-slots').children.filter(isDifferent).length], ['', true, 0]);
  let release = hold('backup-macros');
  await page.choose('macro-compare', 'newest');
  await pickCharacter(page, 'Bob');
  await release(page);
  none();
  // Nor over the backup chosen after it
  await pickCharacter(page, 'Ann');
  release = hold('backup-macros');
  await page.choose('macro-compare', 'newest');
  await page.choose('macro-compare', 'earlier');
  await release(page);
  assert.equal(page.id('macro-compare').value, 'earlier');
  assert.deepEqual(page.id('macro-slots').children.map((node, index) => (isDifferent(node) ? index : -1)).filter(index => index >= 0), [0, 3]);
  // None at all chosen while one was on its way
  release = hold('backup-macros');
  await page.choose('macro-compare', 'newest');
  await page.choose('macro-compare', '');
  await release(page);
  none();
  // An error that comes late isn't said either; one that comes in time is, and the comparison goes
  helper.fails['backup-macros'] = 'That backup is gone.';
  release = hold('backup-macros');
  await page.choose('macro-compare', 'newest');
  await pickCharacter(page, 'Bob');
  await release(page);
  assert.equal(status(page), '');
  helper.fails['backup-macros'] = 'That backup is gone.';
  await page.choose('macro-compare', 'newest');
  assert.equal(status(page), 'That backup is gone.');
  none();
""")

    def test_macros_go_back_one_after_another(self):
        self.run_page(r"""
  saves.Ann.newest[4] = macro('lost');
  const {browser, page} = await start();
  const different = () => page.id('macro-slots').children.map((node, index) => (isDifferent(node) ? index : -1)).filter(index => index >= 0);
  await page.choose('macro-compare', 'newest');
  assert.deepEqual(different(), [3, 4]);
  await page.click(slot(page, 0));
  assert.match(page.text('macro-slot-detail'), /The same in the backup\.$/);
  await page.click(slot(page, 3));
  await page.click('Put this one back', 'macro-slot-detail');
  assert.equal(status(page), 'Put macro 4 of Ann back from the newest backup.');
  // The comparison stays for the next one
  assert.deepEqual([page.id('macro-compare').value, different()], ['newest', [4]]);
  await page.click(slot(page, 4));
  await page.click('Put this one back', 'macro-slot-detail');
  assert.deepEqual([shownMacros(page), different()], [['0 dps', '3 heal', '4 lost'], []]);
  // Undone: the copy from before the last change is another one after that, so its comparison closes
  await page.choose('macro-compare', 'before');
  assert.deepEqual(different(), [4]);
  await page.click(slot(page, 4));
  assert.match(page.text('macro-slot-detail'), /This slot is empty in the backup\./);
  await page.click('Put this one back', 'macro-slot-detail');
  assert.equal(status(page), 'Put macro 5 of Ann back from the copy from before your last change.');
  assert.deepEqual([page.id('macro-compare').value, page.id('macro-restore-all').hidden, shownMacros(page)], ['', true, ['0 dps', '3 heal']]);
  assert.deepEqual(sentOf(browser, 'backup-restore-macros').map(({slot: at, from}) => [at, from]), [[3, 'newest'], [4, 'newest'], [4, 'before']]);
""")

    def test_the_library_list_follows_the_selection_and_the_servers(self):
        self.run_page(r"""
  folder.bank.characters[1].server = 'Kadmos';
  const {page} = await start({selected: ['Ann']});
  const names = () => page.id('macro-character-list').children.map(option => option.value);
  await page.click('macro-selected');
  assert.deepEqual(rowNames(page), ['dps', 'heal new']);
  // Selected on another page, then back here
  await tab(page, 'characters');
  await page.click(page.document.querySelector('#tab-characters [data-char="kadmos|bob"] .char-check'));
  await tab(page, 'macros');
  assert.deepEqual(rowNames(page), ['dps', 'heal new', 'pull']);
  // The bar above every page
  await page.click('selection-clear');
  assert.deepEqual([rowNames(page), page.text('macro-rows')], [[], 'No macro matches.']);
  await page.click('macro-selected');
  assert.deepEqual([rowNames(page), names()], [['dps', 'heal new', 'pull'], ['Ann', 'Bob', 'Cid']]);
  // A server switched off while this page is open takes its characters off the list
  page.id('servers-menu').open = true;
  await page.click(page.id('view-servers').querySelector('[data-server="kadmos"]'));
  assert.deepEqual(names(), ['Ann', 'Cid']);
""")

    def test_what_was_done_is_said_when_the_files_cannot_be_read_again(self):
        self.run_page(r"""
  const {page} = await start();
  const run = answers['backup-macro-set'];
  answers['backup-macro-set'] = async message => { const answer = await run(message); helper.broken = 'Native host has exited.'; return answer; };
  await page.click('macro-slot-clear');
  assert.deepEqual(page.confirms, ['Delete macro 1 (dps) of Ann? The library keeps its copy, and a copy of the file is kept first.']);
  assert.equal(status(page), 'Deleted macro 1 of Ann. The save files couldn\u2019t be read again: Native host has exited.');
  await page.click('macro-refresh');
  assert.equal(status(page), 'Native host has exited.');
  helper.broken = '';
  await page.click('macro-refresh');
  assert.deepEqual([status(page), shownMacros(page)], ['', ['3 heal new']]);
  // A change that was refused is only an error
  answers['backup-macro-set'] = run;
  helper.fails['backup-macro-set'] = 'Close the game first.';
  await page.click(slot(page, 3));
  const looks = helper.looks;
  await page.click('macro-slot-clear');
  assert.deepEqual([status(page), shownMacros(page), helper.looks], ['Close the game first.', ['3 heal new'], looks]);
""")

    def test_a_list_from_before_a_change_never_hides_it(self):
        self.run_page(r"""
  const {page} = await start();
  // Read the save files again, and a change before that answer came
  const release = hold('backup-overview');
  await page.click('macro-refresh');
  await page.click('macro-slot-clear');
  assert.equal(saves.Ann.macros[0], undefined);
  await release(page);
  assert.deepEqual([shownMacros(page), status(page)], [['3 heal new'], 'Deleted macro 1 of Ann.']);
""")

    def test_a_first_look_that_failed_can_be_tried_again(self):
        self.run_page(r"""
  helper.broken = 'Specified native messaging host not found.';
  const {page} = await start();
  assert.deepEqual([status(page), page.text('macro-rows')], ['Specified native messaging host not found.', '']);
  // Coming back to the page looks again too, and still says why not
  await tab(page, 'terminal');
  await tab(page, 'macros');
  assert.equal(status(page), 'Specified native messaging host not found.');
  helper.broken = '';
  await page.click('macro-refresh');
  assert.deepEqual([status(page), shownMacros(page), rowNames(page)], ['', ['0 dps', '3 heal new'], ['dps', 'heal new', 'pull']]);
  // And once it's in, coming back asks nobody
  const looks = helper.looks;
  await tab(page, 'terminal');
  await tab(page, 'macros');
  assert.equal(helper.looks, looks);
""")

    def test_who_still_has_the_old_macro_is_named(self):
        self.run_page(r"""
  helper.unreadable = ['Bob'];
  const {page} = await start();
  await openRow(page, 'dps');
  await page.click('Edit\u2026', 'macro-rows');
  assert.equal(page.text('macro-edit-apply-text'), 'Also change it on the 2 characters that have it (close the game first)');
  await page.type('macro-edit-text', '/cast better');
  await page.click('macro-edit-apply');
  await page.click('Save', 'macro-edit-form');
  assert.equal(status(page), 'Saved "dps" in the library. Changed on 1 character. These may still have the old one, because their macro files can\u2019t be read or written: Bob.');
  assert.deepEqual([saves.Ann.macros[0].text, saves.Bob.macros[1].text], ['/cast better', '/cast dps']);
""")

    def test_a_window_opened_while_another_macro_saves_stays(self):
        self.run_page(r"""
  const {browser, page} = await start();
  await page.click('macro-new');
  await page.type('macro-edit-name', 'one');
  const release = hold('macro-save');
  await page.click('Save', 'macro-edit-form');
  assert.equal(page.text('macro-edit-error'), 'Saving\u2026');
  await page.click('macro-edit-cancel');
  await page.fire(slot(page, 3), 'dblclick');
  await page.type('macro-edit-name', 'typed since');
  await release(page);
  assert.deepEqual([page.id('macro-dialog').open, page.text('macro-edit-title'), page.id('macro-edit-name').value, page.text('macro-edit-error')], [true, 'Macro 4 of Ann', 'typed since', '']);
  assert.equal(status(page), 'Saved "one" in the library. In game, press Import in the macro window to use it.');
  // An error of the one that was cancelled isn't this one's either
  await page.click('macro-edit-cancel');
  await page.click('macro-new');
  await page.type('macro-edit-name', 'two');
  helper.fails['macro-save'] = 'No.';
  const again = hold('macro-save');
  await page.click('Save', 'macro-edit-form');
  await page.click('macro-edit-cancel');
  await page.fire(slot(page, 3), 'dblclick');
  await again(page);
  assert.deepEqual([page.id('macro-dialog').open, page.text('macro-edit-error')], [true, '']);
""")

    def test_what_is_saved_is_what_the_window_held_then(self):
        self.run_page(r"""
  const {browser, page} = await start();
  await page.fire(slot(page, 3), 'dblclick');
  await page.click('Raid', 'macro-edit-groups');
  // Another character behind the window, and another group while it saves
  await pickCharacter(page, 'Bob');
  const release = hold('backup-macro-set');
  await page.click('Save', 'macro-edit-form');
  await page.click('Raid', 'macro-edit-groups');
  await release(page);
  const [set] = sentOf(browser, 'backup-macro-set'), [kept] = sentOf(browser, 'macro-save');
  assert.deepEqual([set.characters, set.slot, set.follow, kept.name, kept.groups], [['Ann'], 3, true, 'heal new', ['Raid']]);
  assert.equal(status(page), 'Saved macro 4 of Ann. Log in to see it.');
  assert.equal(page.id('macro-character').value, 'Bob');
""")

    def test_a_character_typed_by_hand(self):
        self.run_page(r"""
  const {page} = await start();
  await pickCharacter(page, ' bob ');
  assert.deepEqual([page.id('macro-character').value, shownMacros(page)], ['Bob', ['0 pull', '1 dps']]);
  await pickCharacter(page, 'Nobody');
  assert.deepEqual([page.id('macro-character').value, status(page)], ['Bob', 'There is no save folder for Nobody.']);
  await page.click('macro-refresh');
  await pickCharacter(page, '');
  assert.deepEqual([page.id('macro-character').value, status(page)], ['Bob', '']);
  // Two names that differ only in their capitals are two characters
  saves.bob = {macros: {2: macro('small')}, newest: {}};
  await page.click('macro-refresh');
  await pickCharacter(page, 'bob');
  assert.deepEqual([page.id('macro-character').value, shownMacros(page)], ['bob', ['2 small']]);
  await pickCharacter(page, 'Bob');
  assert.deepEqual([page.id('macro-character').value, shownMacros(page)], ['Bob', ['0 pull', '1 dps']]);
""")

    def test_the_list_of_the_chosen_character_stays_after_reading_again(self):
        self.run_page(r"""
  const {page} = await start();
  await pickCharacter(page, 'Bob');
  await page.click(slot(page, 1));
  await page.click('macro-refresh');
  assert.deepEqual([page.id('macro-character').value, page.text('macro-slot-detail').startsWith('2. dps')], ['Bob', true]);
  // The newest backup may be another one now, so its comparison closes
  await page.choose('macro-compare', 'newest');
  assert.deepEqual([page.id('macro-restore-all').hidden, isDifferent(slot(page, 1))], [false, true]);
  await page.click('macro-refresh');
  assert.deepEqual([page.id('macro-compare').value, page.id('macro-restore-all').hidden, isDifferent(slot(page, 1))], ['', true, false]);
  // Its save folder is gone: somebody who is there comes instead
  delete saves.Bob;
  await page.click('macro-refresh');
  assert.deepEqual([page.id('macro-character').value, page.text('macro-slot-detail').startsWith('1. dps')], ['Ann', true]);
""")

    def test_deleted_and_renamed_library_macros_show_everywhere(self):
        self.run_page(r"""
  library.macros.push({id: 'x', name: 'raid one', icon: 3, text: '/r', groups: ['Raid']});
  let typed = 'Dungeon';
  const {browser, page} = await start({prompt: () => typed});
  await openRow(page, 'dps');
  assert.deepEqual([page.id('macro-slot-put').disabled, page.text('macro-slot-put')], [false, 'Put "dps" here']);
  await page.click('Delete from the library', 'macro-rows');
  assert.deepEqual([page.id('macro-slot-put').disabled, page.text('macro-slot-put'), rowNames(page)], [true, 'Pick a library macro to put here', ['heal new', 'pull', 'raid one']]);
  assert.equal(status(page), 'Deleted "dps" from the library.');
  // The character's own macro says what the library has of it
  await page.click('macro-deleted');
  await openRow(page, 'dps');
  await page.click('Bring back', 'macro-rows');
  await page.click('macro-deleted');
  assert.deepEqual([status(page), rowNames(page)], ['Brought back "dps".', ['dps', 'heal new', 'pull', 'raid one']]);
  // Groups: a star, a new name, and none
  await page.click(libraryRow(page, 'pull').querySelector('.macro-star'));
  assert.deepEqual(rowNames(page), ['pull', 'dps', 'heal new', 'raid one']);
  await page.click('macro-groups-edit');
  const line = name => page.id('macro-groups-list').children.find(node => node.querySelector('.macro-group-name').textContent === name);
  await page.click('Rename\u2026', line('Raid'));
  assert.equal(libraryRow(page, 'raid one').querySelector('.macro-tag').textContent, 'Dungeon');
  await page.click('Remove', line('Dungeon'));
  assert.equal(libraryRow(page, 'raid one').querySelector('.macro-tag'), null);
  assert.deepEqual(sentOf(browser, 'macro-group-list').map(({action, group, to}) => [action, group, to]), [['rename', 'Raid', 'Dungeon'], ['remove', 'Dungeon', undefined]]);
  // Nothing typed, or the same name: nothing to change
  for (typed of ['', '  ', null, 'Favourites']) await page.click('Rename\u2026', line('Favourites'));
  assert.equal(sentOf(browser, 'macro-group-list').length, 2);
""")

    def test_a_macro_dropped_on_a_slot_goes_there(self):
        self.run_page(r"""
  let agreed = true;
  const {browser, page} = await start({confirm: () => agreed});
  const kept = {};
  const dataTransfer = {setData: (type, value) => { kept[type] = value; }, getData: type => kept[type] ?? ''};
  await page.fire(libraryRow(page, 'pull'), 'dragstart', {dataTransfer});
  await page.fire(slot(page, 9), 'drop', {dataTransfer});
  assert.deepEqual([page.confirms, shownMacros(page), status(page)], [[], ['0 dps', '3 heal new', '9 pull'], 'Put "pull" in macro 10 of Ann. Log in to see it.']);
  // Over another one only after a question
  agreed = false;
  await page.fire(slot(page, 0), 'drop', {dataTransfer});
  assert.deepEqual([page.confirms, shownMacros(page)[0]], [['Replace macro 1 of Ann with "pull"? A copy of the file is kept first.'], '0 dps']);
  // Something else dragged here, such as a link, is none of the library's
  await page.fire(slot(page, 1), 'drop', {dataTransfer: {getData: () => 'https://example.org/'}});
  assert.equal(sentOf(browser, 'backup-macro-set').length, 1);
""")

    def test_icons_that_could_not_be_looked_up_are_asked_for_again(self):
        self.run_page(r"""
  saves.Ann.macros[1] = macro('extra', '/x', 100001);
  const wanted = [];
  answers['bank-icons'] = message => { wanted.push(...message.names); return {images: {}}; };
  helper.fails['macro-icons'] = 'Native host has exited.';
  const {browser, page} = await start();
  const picture = index => slot(page, index).querySelector('img').dataset.icon;
  assert.deepEqual([picture(1), sentOf(browser, 'macro-icon-list').length], [undefined, 0]);
  helper.fails['macro-icon-list'] = 'Native host has exited.';
  await page.click(slot(page, 5));
  assert.equal(picture(1), undefined);
  await page.click(slot(page, 6));
  assert.equal(picture(1), 'interface/icons/first');
  // Known now: nobody is asked at the next redraw
  const asked = browser.sent.length;
  await page.click(slot(page, 7));
  assert.equal(browser.sent.filter(message => message.type.startsWith('macro-icon')).length, 4);
  assert.equal(picture(1), 'interface/icons/first');
""")


class AddonSettingsTests(MacroPageCase):
    prelude = MacroPageCase.prelude + r"""
// name => {rows, now, newest, earlier, before}, '' the shared file; values: "whose variable from" => text
const row = (name, more = {}) => ({name, size: 2048, newest: 'same', earlier: 'none', before: 'none', ...more});
const files = {
  '': {rows: [row('CherrysKit_Shared'), row('OtherAddon')], now: stamp(0), newest: stamp(1), earlier: null, before: null},
  Ann: {rows: [row('RWA_DB', {newest: 'changed'}), row('zBagSettings'), row('OtherAddon', {newest: 'absent'})], now: stamp(0), newest: stamp(1), earlier: null, before: null},
  Bob: {rows: [row('KittyCombo_Settings', {newest: 'changed'})], now: stamp(0), newest: stamp(1), earlier: stamp(26), before: stamp(0)},
};
const values = {'Ann RWA_DB now': 'RWA_DB = {}', 'Ann RWA_DB newest': 'RWA_DB = {\n\t["auras"] = {\n\t\t["Frost"] = {\n\t\t},\n\t},\n}\n', 'Ann zBagSettings now': 'zBagSettings = 1'};
Object.assign(requests, {
  'backup-settings': message => files[message.character || ''],
  'backup-value': message => ({text: values[[message.character || '', message.variable, message.from].join(' ')] ?? null, more: false}),
  'backup-restore-settings': ({character: name = '', variable, from}) => {
    if (variable) {
      files[name].rows.find(one => one.name === variable)[from] = 'same';
      values[`${name} ${variable} now`] = values[`${name} ${variable} ${from}`];
    }
    files[name].before = stamp(0);
    return {};
  },
});
for (const type of ['backup-settings', 'backup-value', 'backup-restore-settings']) {
  answers[type] = async message => {
    const held = waiting[type];
    delete waiting[type];
    const failed = helper.fails[type];
    delete helper.fails[type];
    const answer = failed ? null : JSON.parse(JSON.stringify(requests[type](message)));
    if (held) await held;
    if (failed) throw new Error(failed);
    return answer;
  };
}
const settingNames = page => page.id('settings-rows').children.map(line => line.querySelector('.link-button').textContent);
const line = (page, name) => page.id('settings-rows').children.find(node => node.querySelector('.link-button').textContent === name);
const wholeButtons = page => ['newest', 'earlier', 'before'].filter(from => !page.id('settings-whole-' + from).disabled);
const said = page => page.text('settings-status');
"""

    def test_quick_switching_shows_only_who_is_chosen(self):
        self.run_page(r"""
  const {browser, page} = await start({hash: 'settings'});
  assert.deepEqual([settingNames(page), wholeButtons(page), said(page)], [['CherrysKit_Shared'], ['newest'], 'Backups are in C:\\Backups']);
  const release = hold('backup-settings');
  await page.choose('settings-who', 'Ann');
  // Nothing of the shared file is left to be clicked meanwhile
  assert.deepEqual([settingNames(page), wholeButtons(page), page.text('settings-times'), said(page)], [[], [], '', 'Reading\u2026']);
  await page.choose('settings-who', 'Bob');
  assert.deepEqual([settingNames(page), wholeButtons(page)], [['KittyCombo_Settings'], ['newest', 'earlier', 'before']]);
  await release(page);
  assert.deepEqual([settingNames(page), page.id('settings-who').value, said(page)], [['KittyCombo_Settings'], 'Bob', 'Backups are in C:\\Backups']);
  await page.click('Put back', 'settings-rows');
  const [sent] = sentOf(browser, 'backup-restore-settings');
  assert.deepEqual([sent.character, sent.variable, sent.from], ['Bob', 'KittyCombo_Settings', 'newest']);
  assert.equal(said(page), 'Put KittyCombo_Settings back from the newest backup. Log in to see it.');
""")

    def test_a_value_that_comes_late_is_not_shown_under_another_name(self):
        self.run_page(r"""
  const {page} = await start({hash: 'settings'});
  await page.choose('settings-who', 'Ann');
  const release = hold('backup-value');
  await page.click('RWA_DB', 'settings-rows');
  assert.deepEqual([page.text('settings-value-title'), page.text('settings-value')], ['RWA_DB', 'Reading\u2026']);
  await page.click('zBagSettings', 'settings-rows');
  await release(page);
  assert.deepEqual([page.text('settings-value-title'), page.text('settings-value')], ['zBagSettings', 'zBagSettings = 1']);
  // Somebody else is chosen: the open value goes, also one still on its way
  const again = hold('backup-value');
  await page.click('RWA_DB', 'settings-rows');
  await page.choose('settings-who', 'Bob');
  await again(page);
  assert.equal(page.id('settings-value-box').hidden, true);
""")

    def test_an_open_value_follows_a_change(self):
        self.run_page(r"""
  const {page} = await start({hash: 'settings'});
  await page.choose('settings-who', 'Ann');
  await page.click('RWA_DB', 'settings-rows');
  assert.deepEqual([page.text('settings-value'), page.text('settings-auras')], ['RWA_DB = {}', '']);
  await page.click('Put back', line(page, 'RWA_DB'));
  assert.deepEqual([page.id('settings-value-from').value, page.text('settings-auras')], ['now', '1 auras: Frost']);
  assert.deepEqual([line(page, 'RWA_DB').querySelectorAll('button').length, wholeButtons(page)], [1, ['newest', 'before']]);
  // Another copy of it stays chosen too
  await page.choose('settings-value-from', 'earlier');
  assert.equal(page.text('settings-value'), 'This copy doesn\u2019t have it.');
  await page.click('settings-refresh');
  assert.deepEqual([page.id('settings-value-from').value, page.text('settings-value')], ['earlier', 'This copy doesn\u2019t have it.']);
""")

    def test_the_files_can_be_read_again(self):
        self.run_page(r"""
  helper.broken = 'Specified native messaging host not found.';
  const {browser, page} = await start({hash: 'settings'});
  assert.deepEqual([said(page), settingNames(page)], ['Specified native messaging host not found.', []]);
  helper.broken = '';
  await page.click('settings-refresh');
  assert.deepEqual([said(page), settingNames(page), page.id('settings-who').options.map(option => option.value)], ['Backups are in C:\\Backups', ['CherrysKit_Shared'], ['', 'Ann', 'Bob', 'Cid']]);
  await page.choose('settings-who', 'Ann');
  // Logged out since: another variable, and one more character
  files.Ann.rows.push(row('ZShop_Settings'));
  saves.Dan = {};
  await page.click('settings-refresh');
  assert.deepEqual([page.id('settings-who').value, settingNames(page), page.id('settings-who').options.length], ['Ann', ['RWA_DB', 'zBagSettings', 'ZShop_Settings'], 5]);
  // Coming back to the page, or an empty list, asks nobody again
  files.Cid = {rows: [], now: null, newest: null, earlier: null, before: null};
  await page.choose('settings-who', 'Cid');
  const asked = browser.sent.filter(message => message.type.startsWith('backup-')).length;
  await tab(page, 'terminal');
  await tab(page, 'settings');
  assert.deepEqual([settingNames(page), browser.sent.filter(message => message.type.startsWith('backup-')).length], [[], asked]);
""")

    def test_the_other_addons_rows_need_no_new_look(self):
        self.run_page(r"""
  const {browser, page} = await start({hash: 'settings'});
  await page.choose('settings-who', 'Ann');
  assert.deepEqual(settingNames(page), ['RWA_DB', 'zBagSettings']);
  const asked = browser.sent.length;
  await page.click('settings-kit');
  assert.deepEqual([settingNames(page), browser.sent.length], [['OtherAddon', 'RWA_DB', 'zBagSettings'], asked]);
  // A variable the backup doesn't have can go back to that too
  await page.click('Put back', line(page, 'OtherAddon'));
  assert.deepEqual(sentOf(browser, 'backup-restore-settings').map(message => message.variable), ['OtherAddon']);
""")

    def test_the_whole_file_goes_back_to_whom_the_list_is_of(self):
        self.run_page(r"""
  const {browser, page} = await start({hash: 'settings'});
  await page.click('settings-whole-newest');
  await page.choose('settings-who', 'Bob');
  assert.equal(page.text('settings-warning'), '');
  files.Bob.now = {...stamp(0), size: 1000};
  await page.click('settings-refresh');
  assert.match(page.text('settings-warning'), /^This file is less than half the size of the copy from about a day ago/);
  await page.click('settings-whole-before');
  assert.deepEqual(sentOf(browser, 'backup-restore-settings').map(({character: name, variable, from}) => [name, variable, from]), [[undefined, undefined, 'newest'], ['Bob', undefined, 'before']]);
  assert.deepEqual(page.confirms, ['Replace all of the shared file with the newest backup? A copy of the file is kept first.', 'Replace all of Bob with the copy from before your last change? A copy of the file is kept first.']);
  assert.equal(said(page), 'Put Bob back from the copy from before your last change. Log in to see it.');
  // Done, but the list can't be read again: both are said
  helper.broken = 'Native host has exited.';
  await page.click('settings-whole-before');
  assert.equal(said(page), 'Put Bob back from the copy from before your last change. Log in to see it. The save files couldn\u2019t be read again: Native host has exited.');
""")

    def test_a_list_of_somebody_who_is_gone_never_changes_the_shared_file(self):
        self.run_page(r"""
  const {Ann} = saves;
  for (const one of [true, false]) {
    saves.Ann = Ann;
    const {browser, page} = await start({hash: 'settings'});
    await page.choose('settings-who', 'Ann');
    // The save folder is gone, so the box goes back to the shared file, while Ann's rows are still there
    delete saves.Ann;
    const release = hold('backup-settings');
    await page.click('settings-refresh');
    await page.click('settings-kit');
    assert.deepEqual([page.id('settings-who').value, settingNames(page)], ['', ['OtherAddon', 'RWA_DB', 'zBagSettings']]);
    if (one) await page.click('Put back', line(page, 'RWA_DB'));
    else await page.click('settings-whole-newest');
    assert.deepEqual(sentOf(browser, 'backup-restore-settings').map(({character: name, variable}) => [name, variable]), [['Ann', one ? 'RWA_DB' : undefined]]);
    await release(page);
    assert.deepEqual(settingNames(page), ['OtherAddon', 'CherrysKit_Shared']);
  }
""")


del PageCase

if __name__ == '__main__':
    unittest.main()
