"""What the page does with characters in a server transfer, and with the old copies of those that moved: the whole page,
in the small browser of page_dom.js. Who is who is worked out in transfers.js (test_globalbank_same_character.py).
"""
import unittest

from test_globalbank_page import PageCase


class GhostCase(PageCase):
    prelude = r"""
// Registered on a Tuesday, moved in the maintenance on Thursday at 09:00 German time, looked at from then on
const H = 3600000, D = 24 * H, due = Date.parse('2026-12-31T08:00:00Z'), t0 = due - 2 * D;
const iso = ms => new Date(ms).toISOString(), two = number => String(number).padStart(2, '0');
// The way the helper writes a save file's time
const saved = ms => { const at = new Date(ms); return `${at.getFullYear()}-${two(at.getMonth() + 1)}-${two(at.getDate())} ${two(at.getHours())}:${two(at.getMinutes())}`; };
const thing = (slot, name, count) => ({slot, count, id: '2' + String(1000 + [...name].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) % 8999, 7)).padStart(5, '0'), name, icon: 'x'});
// Everybody has an Ore, and things of their own. seed: whose
const things = (seed, many = 12) => Array.from({length: many}, (_, k) => thing(k + 1, k ? `Thing ${seed}-${k}` : 'Ore', 6 + (seed * 37 + k * 11) % 90)).map(item => ({...item, count: item.count % 5 ? item.count : item.count + 1}));
const person = (name, server, seed, at, more = {}) => character(name, server, {saved: saved(at), roster: [name], class: 'Scout', classes: [{name: 'Scout', level: 100}, {name: 'Rogue', level: 90}],
  gold: 1000003 + seed * 7919, bag: things(seed), equip: [], currencies: [{key: '12', amount: 100 + seed, name: 'Phirius Token'}], note: '', mail: null, ...more});
// The same one on another server, seen there for the first time an hour before it saved
const came = (was, name, server, at = due + 5 * H, more = {}) => ({...was, name, server, roster: [name], saved: saved(at), since: Math.floor((at - H) / 1000), before: false, note: '', mail: null, ...more});
const record = (name, from, to, more = {}) => ({id: 'rec' + name.toLowerCase().padEnd(9, '0'), name, from, to, state: 'planned', at: iso(t0), seen: iso(t0), here: true, account: [], events: [{at: iso(t0), what: 'planned', text: 'Listed on the transfer page'}], ...more});
const show = (...characters) => { folder.bank = {made: 'now', characters}; };
// The background keeps what the page tells it, with the same functions
answers['transfers-change'] = async (message, page) => {
  const gb = page.name('GBTransfers'), changes = gb.cleanChanges(message.changes), {stored} = page.browser;
  if (!changes) throw new Error('Not a change');
  const {state, changed} = gb.applyChanges(stored.gbTransfers, changes, page.browser.now, stored.gbMaintenance);
  if (changed) await page.window.chrome.storage.local.set({gbTransfers: state});
  return {changed};
};
const start = (records, {now = t0 + H, hash = '', stored = {}} = {}) => {
  const browser = new Browser({answers, now, stored: {...(records ? {gbTransfers: {v: 1, list: records}} : {}), ...stored}});
  return browser.open({hash, sizes: {'bank-grid': [1600, 2000]}}).then(page => [browser, page]);
};
// The page looks for new data when somebody comes back to it, once a minute at most
const cameBack = async page => { await page.tick(61000); await page.fire('document', 'visibilitychange'); };
const tab = (page, name) => page.click(page.document.querySelector(`[data-tab="${name}"]`));
const text = node => node.textContent.replace(/\s+/g, ' ').trim();
// Who a table lists: [name, server]
const listed = (page, root) => page.id(root).querySelectorAll('tr[data-char]').map(row => row.dataset.char);
const row = (page, key, root = 'roster-view') => page.id(root).querySelectorAll('tr[data-char]').find(item => item.dataset.char === key);
const log = (page, root = 'transfers-rows') => page.id(root).children.map(item => [0, 1, 4].map(at => text(item.children[at])).join(' | '));
const logRow = (page, name) => page.id('transfers-rows').children.find(item => text(item.children[0]).startsWith(name));
const kept = browser => browser.stored.gbTransfers.list.map(({name, from, to, state, renamed = '', notRenamed = []}) => [name, from, to, state, renamed, ...notRenamed]);
// How many of an item the Bank shows in all, in the slots it has
const slots = page => page.id('bank-grid').querySelectorAll('.bank-slot').filter(slot => !slot.hidden);
const has = (page, name) => slots(page).map(slot => slot.getAttribute('aria-label')).filter(label => label.startsWith(name + ','));
const menu = page => page.id('gf-menu').querySelectorAll('button').map(button => button.textContent.trim());
async function open(page, key) {
  await page.fire(row(page, key), 'contextmenu', {clientX: 5, clientY: 5});
  return menu(page);
}
"""


class LeftOutTests(GhostCase):
    def test_everywhere_items_or_gold_are_listed(self):
        self.run_page(r"""
  const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), ann = person('Ann', 'Gaia', 2, t0 - H);
  const ore = zuzu.bag[0].count + ann.bag[0].count;
  show(zuzu, ann);
  const [browser, page] = await start([]);
  assert.deepEqual(has(page, 'Ore'), [`Ore, ${ore}`]);
  assert.ok(page.id('view-transfers').hidden);
  const chars = () => page.id('status-data').parentElement.title;
  assert.match(chars(), /^2 characters · /);
  // The site lists it: it's out at once, without new data
  const planned = {v: 1, list: [record('Zuzu', 'Gaia', 'Kadmos')]};
  await page.window.chrome.storage.local.set({gbTransfers: planned});
  await page.settle();
  const only = async () => {
    assert.deepEqual(has(page, 'Ore'), [`Ore, ${ann.bag[0].count}`]);
    assert.deepEqual(has(page, 'Thing 1-3'), []);
    assert.equal(page.text('view-transfers-text'), '1 in transfer left out');
    assert.match(chars(), /^1 characters · .*, without 1 in transfer\. /);
    await page.type('bank-search', 'thing 1-');
    await page.tick(1000);
    assert.equal(slots(page).length, 0);
    await page.type('bank-search', '');
    await page.tick(1000);
    await tab(page, 'currencies');
    assert.deepEqual(listed(page, 'currency-view'), ['gaia|ann']);
    assert.ok(!page.id('view-transfers').hidden);
    await tab(page, 'stats');
    assert.doesNotMatch(text(page.id('tab-stats')), /Zuzu/);
    await tab(page, 'heatmap');
    assert.match(text(page.id('tab-heatmap')), /Not linked1 character1\.01MGaia1\.01MAnn/);
    await tab(page, 'favourites');
    assert.ok(!page.id('view-transfers').hidden);
    // The pages about the characters themselves still have it, with its plate
    await tab(page, 'characters');
    assert.ok(page.id('view-transfers').hidden);
    assert.deepEqual(listed(page, 'roster-view').sort(), ['gaia|ann', 'gaia|zuzu'].sort());
    await tab(page, 'bank');
  };
  await only();
  assert.match(text(row(page, 'gaia|zuzu')), /Xfer ?›Kadmos/);
  // It still is after the maintenance, until it logged in
  browser.now = due + D;
  await cameBack(page);
  await only();
  // The button opens the log of those
  await page.click('view-transfers');
  assert.equal(page.window.location.hash, '#transferlog');
  assert.deepEqual(log(page, 'transferlog-rows'), ['Zuzu | Gaia › Kadmos | Due: log in to check']);
  await tab(page, 'bank');
  // Called off on the site: it's back at once
  await page.window.chrome.storage.local.set({gbTransfers: {v: 1, list: [{...planned.list[0], state: 'cancelled', ended: iso(t0 + H)}]}});
  await page.settle();
  assert.deepEqual(has(page, 'Ore'), [`Ore, ${ore}`]);
  assert.ok(page.id('view-transfers').hidden);
""")

    def test_favourites_count_what_is_at_hand(self):
        self.run_page(r"""
  const zuzu = person('Zuzu', 'Gaia', 1, t0 - H, {bag: [thing(1, 'Relic', 7)]}), ann = person('Ann', 'Gaia', 2, t0 - H, {bag: [thing(1, 'Relic', 2), thing(2, 'Herb', 3)]});
  show(zuzu, ann);
  const [browser, page] = await start([], {hash: 'bank'});
  for (const label of ['Relic, 9', 'Herb, 3']) {
    await page.fire(slots(page).find(slot => slot.getAttribute('aria-label') === label), 'contextmenu', {clientX: 5, clientY: 5});
    await page.click('Add to favourites', 'gf-menu');
  }
  await tab(page, 'favourites');
  const favourites = () => page.id('favourite-grid').children.map(slot => slot.textContent);
  assert.deepEqual(favourites(), ['He3', 'Re9']);
  await page.window.chrome.storage.local.set({gbTransfers: {v: 1, list: [record('Zuzu', 'Gaia', 'Kadmos')]}});
  await page.settle();
  assert.deepEqual(favourites(), ['He3', 'Re2']);
""")

    def test_the_terminal_without_a_helper_counts_the_same_gold(self):
        self.run_page(r"""
  show(person('Zuzu', 'Gaia', 1, t0 - H, {gold: 500}), person('Ann', 'Gaia', 2, t0 - H, {gold: 30}));
  const [browser, page] = await start([record('Zuzu', 'Gaia', 'Kadmos'), record('Nobody', 'Gaia', 'Kadmos')]);
  await tab(page, 'terminal');
  assert.deepEqual([page.text('term-characters'), page.id('term-gold').title], ['2', '30 gold']);
""")


class ArrivedTests(GhostCase):
    prelude = GhostCase.prelude + r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H, {roster: ['Zuzu', 'Zora']}), zora = person('Zora', 'Gaia', 3, t0 - H, {roster: ['Zuzu', 'Zora']}), ann = person('Ann', 'Gaia', 2, t0 - H);
const plan = record('Zuzu', 'Gaia', 'Kadmos'), zizi = came(zuzu, 'Zizi', 'Kadmos');
const ore = (...list) => [`Ore, ${list.reduce((sum, one) => sum + one.bag[0].count, 0)}`];
// An account for some of them, with a password this test doesn't need again
async function link(page, names) {
  await tab(page, 'accounts');
  for (const [box, what] of [['gf-create-password', 'correct horse'], ['gf-create-again', 'correct horse']]) await page.type(box, what);
  await page.click('Create', 'gf-create');
  await page.type('gf-new-name', 'one@example.com');
  await page.type('gf-new-password', 'x');
  await page.click('Add account', 'gf-add');
  await page.type('gf-paste', names);
  await page.click('gf-link-pasted');
}
"""

    def test_it_is_back_once_it_logged_in_on_its_new_server(self):
        self.run_page(r"""
  show(zuzu, zora, ann);
  const [browser, page] = await start([plan]);
  await link(page, 'Zuzu');
  await tab(page, 'bank');
  assert.deepEqual(has(page, 'Ore'), ore(zora, ann));
  // The maintenance went by, and somebody else logs in on its new server first
  browser.now = due + 4 * H;
  const pia = person('Pia', 'Kadmos', 7, due + 3 * H, {since: (due + 2 * H) / 1000, before: false});
  show(zuzu, zora, ann, pia);
  await cameBack(page);
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'planned', '']]);
  assert.deepEqual(has(page, 'Ore'), ore(zora, ann, pia));
  // Now itself, under another name: it's there once, and its old copy is gone
  browser.now = due + 6 * H;
  show(zuzu, zora, ann, pia, zizi);
  await cameBack(page);
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
  assert.deepEqual(has(page, 'Ore'), ore(zora, ann, pia, zizi));
  assert.ok(page.id('view-transfers').hidden && page.id('view-maybe').hidden);
  await tab(page, 'characters');
  assert.deepEqual(listed(page, 'roster-view').sort(), ['gaia|ann', 'gaia|zora', 'kadmos|pia', 'kadmos|zizi']);
  assert.match(text(row(page, 'kadmos|zizi')), /^SZizi ?was Zuzu/);
  // Its Gameforge account went along
  assert.match(text(page.id('roster-view')), /one@example\.com.*1 character/);
  await page.type('roster-search', 'zuzu');
  await page.tick(1000);
  assert.deepEqual(listed(page, 'roster-view'), ['kadmos|zizi']);
  await page.type('roster-search', '');
  await page.tick(1000);
  // Its old mates' login screen doesn't name it any more
  assert.doesNotMatch(text(row(page, 'gaia|zora')), /Zuzu/);
  // Opened again, and with the old save file still there: the same
  await page.close();
  const again = await browser.open({sizes: {'bank-grid': [1600, 2000]}});
  assert.deepEqual(has(again, 'Ore'), ore(zora, ann, pia, zizi));
  assert.equal(browser.sent.filter(message => message.type === 'transfers-change').length, 1);
""")

    def test_ticks_and_names_go_along(self):
        self.run_page(r"""
  // Pia was on Kadmos already, on another RoM account
  const pia = person('Pia', 'Kadmos', 7, t0 - H);
  // Straight to its new name, or seen to be gone from its old server first
  for (const first of [false, true]) {
    show(zuzu, zora, ann, pia);
    const [browser, page] = await start([plan], {hash: 'characters'});
    for (const key of ['gaia|zuzu', 'gaia|ann']) await page.click(row(page, key).querySelector('.char-check'));
    for (const key of ['gaia|zuzu', 'kadmos|pia']) {
      await open(page, key);
      await page.click('Rename RoM account…', 'gf-menu');
      await page.type('edit-value', key === 'kadmos|pia' ? 'hers' : 'seventh');
      await page.click('edit-save');
    }
    await page.click('selection-use');
    await page.tick(1000);
    assert.deepEqual(has(page, 'Ore'), ore(ann));
    browser.now = due + 3 * H;
    if (first) {
      show(zuzu, {...zora, roster: ['Zora'], saved: saved(due + 2 * H)}, ann, pia);
      await cameBack(page);
      assert.equal(kept(browser)[0][3], 'moved');
      await tab(page, 'characters');
      assert.ok(row(page, 'kadmos|zuzu').querySelector('.char-check').checked);
      await tab(page, 'bank');
      assert.deepEqual(has(page, 'Ore'), ore(ann));
    }
    browser.now = due + 6 * H;
    show(zuzu, {...zora, roster: ['Zora'], saved: saved(due + 2 * H)}, ann, pia, zizi);
    await cameBack(page);
    assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
    assert.deepEqual(has(page, 'Ore'), ore(ann, zizi), 'the Bank still lists the two that were picked');
    await tab(page, 'characters');
    assert.equal(page.text('selection-count'), '2 selected');
    assert.deepEqual(['gaia|ann', 'kadmos|zizi'].map(key => row(page, key).querySelector('.char-check').checked), [true, true]);
    for (const [key, name] of [['kadmos|zizi', /seventh/], ['gaia|zora', /seventh/], ['kadmos|pia', /hers/]]) assert.match(text(row(page, key)), name);
    await page.tick(1000);
    assert.deepEqual([browser.stored.gbSelection.sort(), browser.stored.gbScope.sort()], [['gaia|ann', 'kadmos|zizi'], ['gaia|ann', 'kadmos|zizi']]);
    // The name cleared there doesn't come back from the old server
    await open(page, 'kadmos|zizi');
    await page.click('Rename RoM account…', 'gf-menu');
    await page.click('edit-clear');
    assert.match(text(row(page, 'kadmos|zizi')), /Zizi's account/);
    await page.close();
  }
  // While the page was closed, and the helper left the old copy out already
  folder.bank = null;
  show(ann, pia, {...zizi, former: [{name: 'Zuzu', server: 'Gaia', at: due / 1000 + 4 * 3600}]});
  const [browser, page] = await start([plan], {now: due + 6 * H, stored: {gbSelection: ['gaia|zuzu', 'gaia|ann'], gbScope: ['gaia|zuzu']}});
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
  assert.equal(page.text('selection-count'), '2 selected');
  assert.deepEqual(has(page, 'Ore'), ore(zizi));
""")

    def test_it_was_not_the_same_one(self):
        self.run_page(r"""
  browserAt = due + 6 * H;
  show(zuzu, zora, ann, zizi);
  const [browser, page] = await start([plan], {now: browserAt});
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
  await tab(page, 'characters');
  assert.ok((await open(page, 'kadmos|zizi')).includes('Isn’t Zuzu from Gaia…'));
  await page.click('Isn’t Zuzu from Gaia…', 'gf-menu');
  assert.equal(page.text('edit-title'), 'Zizi isn’t Zuzu from Gaia?');
  assert.equal(page.text('edit-hint'), 'Zuzu’s transfer to Kadmos then waits for a login there again, and Zizi isn’t taken for it again.');
  // Called off
  await page.click('edit-cancel');
  assert.equal(kept(browser)[0][3], 'done');
  await open(page, 'kadmos|zizi');
  await page.click('Isn’t Zuzu from Gaia…', 'gf-menu');
  await page.click('edit-save');
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'moved', '', 'zizi']]);
  // Both are there, the one that moved with its plate, and it waits for a login again
  assert.match(text(row(page, 'kadmos|zuzu')), /Xfer ?›Kadmos/);
  assert.ok(row(page, 'kadmos|zizi'));
  await tab(page, 'bank');
  assert.deepEqual(has(page, 'Ore'), ore(zora, ann, zizi));
  assert.equal(page.text('view-transfers-text'), '1 in transfer left out');
  // New data says the same as before, and doesn't change that
  show(zuzu, zora, ann, {...zizi, gold: 5});
  browser.now += H;
  await cameBack(page);
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'moved', '', 'zizi']]);
""".replace("browserAt = ", "const browserAt = "))

    def test_one_picked_by_hand(self):
        self.run_page(r"""
  // So much of it changed that nobody can tell
  const other = person('Xeno', 'Kadmos', 9, due + 3 * H, {classes: [{name: 'Mage', level: 90}], since: (t0 - 9 * D) / 1000, before: false});
  const changed = {...zizi, gold: 77, bag: [...zizi.bag.slice(0, 2), ...things(50)]};
  show(zuzu, zora, ann, other, changed);
  const [browser, page] = await start([plan], {now: due + 6 * H});
  assert.equal(kept(browser)[0][3], 'planned');
  await tab(page, 'characters');
  const words = await open(page, 'gaia|zuzu');
  assert.ok(words.includes('Pick who it is on Kadmos…') && !words.includes('Moved to another server…'), words.join());
  await page.click('Pick who it is on Kadmos…', 'gf-menu');
  assert.equal(page.text('edit-title'), 'Who Zuzu is on Kadmos');
  const choices = () => page.id('edit-choice').querySelectorAll('option').map(option => option.textContent);
  assert.deepEqual(choices(), ['Zizi · 35% the same', 'Xeno · 0% the same · other classes or levels', 'Another name…']);
  await page.choose('edit-choice', 'Zizi · 35% the same');
  await page.click('edit-save');
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
  assert.equal(browser.stored.gbTransfers.list[0].guess, undefined);
  assert.equal(page.text('toast'), 'Zuzu from Gaia is Zizi on Kadmos now.');
  assert.deepEqual(listed(page, 'roster-view').sort(), ['gaia|ann', 'gaia|zora', 'kadmos|xeno', 'kadmos|zizi']);
""")

    def test_a_name_typed_before_it_logged_in(self):
        self.run_page(r"""
  show(zuzu, zora, ann);
  const [browser, page] = await start([plan], {now: due + H});
  await tab(page, 'characters');
  await open(page, 'gaia|zuzu');
  await page.click('Pick who it is on Kadmos…', 'gf-menu');
  // Nobody is there yet: it asks for the name at once
  assert.equal(page.text('edit-title'), 'Renamed in its transfer: Zuzu');
  for (const [name, problem] of [['a b', /^Type the character’s new name/], ['zuzu', /^That is its old name\.$/]]) {
    await page.type('edit-value', name);
    await page.click('edit-save');
    assert.match(page.text('edit-error'), problem);
  }
  await page.type('edit-value', 'Zizi');
  await page.click('edit-save');
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'planned', 'Zizi']]);
  // That name logs in there, with whatever it carries: it's that one
  browser.now = due + 6 * H;
  show(zuzu, zora, ann, {...person('Zizi', 'Kadmos', 8, due + 5 * H), since: (due + 4 * H) / 1000, before: false});
  await cameBack(page);
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
  // Typed wrong, and taken back before anybody logged in there
  browser.stored.gbTransfers = {v: 1, list: [{...plan, renamed: 'Zozo'}]};
  show(zuzu, zora, ann);
  await page.close();
  const second = await browser.open({hash: 'characters'});
  assert.ok((await open(second, 'gaia|zuzu')).includes('Not renamed to Zozo…'));
  await second.click('Not renamed to Zozo…', 'gf-menu');
  await second.click('edit-save');
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'planned', '', 'zozo']]);
""")

    def test_nobody_saw_it_being_registered(self):
        self.run_page(r"""
  const low = person('Low', 'Gaia', 5, t0 - H, {level: 84, classes: [{name: 'Scout', level: 84}]}), late = person('Late', 'Gaia', 6, due + 7 * H);
  const changed = {...zizi, gold: 77, bag: [...zizi.bag.slice(0, 2), ...things(50)]};
  show(zuzu, low, late, changed);
  const [browser, page] = await start(null, {now: due + 8 * H, hash: 'characters'});
  assert.ok(!(await open(page, 'gaia|low')).includes('Moved to another server…'), 'the game moves no one below level 85');
  await open(page, 'gaia|late');
  await page.click('Moved to another server…', 'gf-menu');
  assert.equal(page.text('toast'), 'No character on another server has saved since Late did.');
  await open(page, 'gaia|zuzu');
  await page.click('Moved to another server…', 'gf-menu');
  assert.equal(page.text('edit-title'), 'Zuzu moved to another server');
  assert.match(page.text('edit-hint'), /a login as Zuzu on Gaia brings it back\.$/);
  await page.choose('edit-choice', 'Zizi · Kadmos · 35% the same');
  await page.click('edit-save');
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
  assert.deepEqual(listed(page, 'roster-view').sort(), ['gaia|late', 'gaia|low', 'kadmos|zizi']);
  // In the log, without a date nobody knows, and it can be taken back there
  await page.click(page.document.querySelector('[data-roster-filter="transfers"]'));
  assert.deepEqual(log(page), ['Zuzu → Zizi | Gaia › Kadmos | Done']);
  assert.deepEqual([2, 3, 6].map(at => text(logRow(page, 'Zuzu').children[at])), ['–', '–', 'Not the same…']);
  await page.click('Not the same…', 'transfers-rows');
  assert.equal(page.text('edit-hint'), 'Zuzu on Gaia shows again, and Zizi isn’t taken for it again.');
  await page.click('edit-save');
  assert.deepEqual(kept(browser), [['Zuzu', 'Gaia', 'Kadmos', 'stayed', '', 'zizi']]);
  assert.equal(text(logRow(page, 'Zuzu').children[6]), 'Kept');
  await page.click(page.document.querySelector('[data-roster-filter="all"]'));
  assert.deepEqual(listed(page, 'roster-view').sort(), ['gaia|late', 'gaia|low', 'gaia|zuzu', 'kadmos|zizi']);
""")


class QuestionTests(GhostCase):
    # Old copies of transfers that nobody saw being registered, some of them with a doubt left
    prelude = GhostCase.prelude + r"""
const crowd = Array.from({length: 12}, (_, k) => person(`Crowd${String.fromCharCode(97 + k)}`, 'Gaia', 20 + k, t0 - H));
const old = (name, seed) => person(name, 'Gaia', seed, t0 - 30 * D);
// Four of its twelve stacks are others since, and its gold
const since = (was, name, seed, at = t0 - 20 * D) => came(was, name, 'Kadmos', at, {gold: 5 + seed, bag: [...was.bag.slice(0, 8), ...things(seed, 5).slice(1).map(item => ({...item, slot: item.slot + 8}))]});
const casper = old('Casper', 1), geist = since(casper, 'Geist', 51);
const wisp = old('Wisp', 2), gust = since(wisp, 'Gust', 52);
const shade = old('Shade', 3), gloom = since(shade, 'Gloom', 53);
// Nothing of this one changed, which leaves none
const phantom = old('Phantom', 4), fantom = came(phantom, 'Fantom', 'Kadmos', t0 - 20 * D);
const both = ['gaia|casper', 'kadmos|geist'];
const there = (page, ...keys) => { const all = listed(page, 'roster-view'); return keys.map(key => all.includes(key)); };
"""

    def test_who_is_certain_goes_and_the_others_are_asked_about(self):
        self.run_page(r"""
  show(...crowd, casper, geist, wisp, gust, phantom, fantom);
  const [browser, page] = await start(null);
  assert.deepEqual(kept(browser), [['Phantom', 'Gaia', 'Kadmos', 'done', 'Fantom']]);
  assert.equal(page.text('view-maybe-text'), '2 may be old copies');
  assert.ok(page.id('view-transfers').hidden);
  assert.ok(page.id('roster-count-transfers').classList.contains('is-attention'));
  await page.click('view-maybe');
  assert.equal(page.window.location.hash, '#characters');
  assert.ok(page.id('transfers-view').shown && page.id('view-maybe').hidden);
  assert.match(page.text('transfers-maybe-text'), /^2 old copies look like a character on another server, but it isn’t certain\. Say Yes /);
  assert.deepEqual(log(page).sort(), ['Casper → Geist | Gaia › Kadmos | Same character?', 'Phantom → Fantom | Gaia › Kadmos | Done', 'Wisp → Gust | Gaia › Kadmos | Same character?']);
  assert.match(text(logRow(page, 'Casper').children[5]), /^Geist saved later and has \d\d% of what it carried$/);
  // A search finds them by either name, and by what they are
  for (const [words, count] of [['gust', 1], ['same character', 2], ['phantom', 1], ['nobody', 0]]) {
    await page.type('roster-search', words);
    await page.tick(1000);
    assert.equal(log(page).length, count, words);
  }
  await page.type('roster-search', '');
  await page.tick(1000);
  // Yes: its old copy goes
  await page.click('Yes', logRow(page, 'Casper'));
  assert.deepEqual(kept(browser).filter(one => one[0] === 'Casper'), [['Casper', 'Gaia', 'Kadmos', 'done', 'Geist']]);
  assert.equal(browser.stored.gbTransfers.list.find(one => one.name === 'Casper').guess, undefined);
  assert.equal(page.text('toast'), 'Geist on Kadmos is Casper from Gaia now.');
  assert.match(page.text('transfers-maybe-text'), /^One old copy looks like/);
  assert.ok(page.id('transfers-maybe-all').hidden, 'one alone has its own buttons');
  // No: both stay, and nobody asks again
  await page.click('No', logRow(page, 'Wisp'));
  assert.equal(page.text('toast'), 'Wisp and Gust stay two characters.');
  assert.ok(page.id('transfers-maybe').hidden);
  assert.deepEqual(kept(browser).find(one => one[0] === 'Wisp'), ['Wisp', 'Gaia', 'Kadmos', 'stayed', '', 'gust']);
  assert.equal(text(logRow(page, 'Wisp').children[6]), 'Kept');
  await page.click(page.document.querySelector('[data-roster-filter="all"]'));
  assert.deepEqual(there(page, 'gaia|casper', 'kadmos|geist', 'gaia|wisp', 'kadmos|gust', 'gaia|phantom', 'kadmos|fantom'), [false, true, true, true, false, true]);
  await page.close();
  const again = await browser.open({hash: 'bank'});
  assert.ok(again.id('view-maybe').hidden);
  assert.deepEqual(kept(browser).map(one => one[3]).sort(), ['done', 'done', 'stayed']);
""")

    def test_all_of_them_at_once(self):
        self.run_page(r"""
  show(...crowd, casper, geist, wisp, gust, shade, gloom);
  const [browser, page] = await start(null);
  await page.click('view-maybe');
  const sent = () => browser.sent.filter(message => message.type === 'transfers-change');
  await page.click('transfers-maybe-all');
  assert.equal(page.text('edit-title'), 'All 3 are the same characters?');
  for (const words of ['Casper is Geist on Kadmos', 'Wisp is Gust on Kadmos', 'Shade is Gloom on Kadmos']) assert.ok(page.text('edit-hint').includes(words), words);
  await page.click('edit-cancel');
  assert.deepEqual(sent(), []);
  await page.click('transfers-maybe-all');
  await page.click('edit-save');
  assert.equal(sent().length, 1);
  assert.deepEqual(kept(browser).sort(), [['Casper', 'Gaia', 'Kadmos', 'done', 'Geist'], ['Shade', 'Gaia', 'Kadmos', 'done', 'Gloom'], ['Wisp', 'Gaia', 'Kadmos', 'done', 'Gust']]);
  assert.equal(page.text('toast'), '3 old copies are out of the lists now.');
  assert.ok(page.id('transfers-maybe').hidden);
  // One of them was wrong
  await page.click('Not the same…', logRow(page, 'Wisp'));
  await page.click('edit-save');
  assert.deepEqual(kept(browser).find(one => one[0] === 'Wisp'), ['Wisp', 'Gaia', 'Kadmos', 'stayed', '', 'gust']);
  await tab(page, 'bank');
  assert.ok(page.id('view-maybe').hidden);
  // What could not be kept is said
  browser.answers = {...answers, 'transfers-change': () => { throw new Error('Chrome is full.'); }};
  await tab(page, 'characters');
  await page.click('Not the same…', logRow(page, 'Casper'));
  await page.click('edit-save');
  assert.equal(page.text('toast'), 'Could not change it: Chrome is full.');
""")

    def test_questions_follow_new_data(self):
        self.run_page(r"""
  show(...crowd, casper);
  const [browser, page] = await start(null);
  assert.ok(page.id('view-maybe').hidden);
  show(...crowd, casper, geist);
  await cameBack(page);
  assert.equal(page.text('view-maybe-text'), '1 may be an old copy');
  assert.ok(!page.id('view-maybe').hidden);
  // Who it was is out of the data: nothing to ask
  show(...crowd, geist);
  await cameBack(page);
  assert.ok(page.id('view-maybe').hidden);
  assert.equal(browser.stored.gbTransfers, undefined);
""")


class MailTests(GhostCase):
    prelude = GhostCase.prelude + r"""
const sec = ms => Math.floor(ms / 1000);
const mail = (read, inbox, sent) => ({read: sec(read), inbox, sent});
const letter = (to, subject, gold, at, send = '') => ({at: sec(at), to, subject, gold, diamonds: 0, cod: 0, items: '', details: '', send});
const cells = row => row.children.map(cell => text(cell));
// Whose mailbox waits for what, from whom; and the Sent list: who a name leads to stands after it
const waiting = page => page.document.querySelector('#mail-waiting tbody').children.map(cells).map(([who, from, subject]) => `${who} < ${from}: ${subject}`);
const leads = (row, at) => `${text(row.children[at])} (${row.children[at].querySelector('[data-char]')?.dataset.char || ''})`;
const sent = page => page.document.querySelector('#mail-sent tbody').children.map(row => `${leads(row, 1)} > ${leads(row, 2)}: ${text(row.children[3])}`);
"""

    def test_what_it_sent_still_arrives(self):
        self.run_page(r"""
  const zuzu = person('Zuzu', 'Gaia', 1, t0 - H, {roster: ['Ann', 'Zuzu'], mail: mail(t0 - 5 * H, [{from: 'Ann', subject: 'Left behind', gold: 70, diamonds: 0, cod: 0, items: 0, minutes: 20000}], [letter('Ann', 'Before it moved', 500, t0 - 2 * H)])});
  let ann = person('Ann', 'Gaia', 2, t0 - 3 * H, {roster: ['Ann', 'Zuzu'], mail: mail(t0 - 4 * H, [], [])});
  const zizi = came(zuzu, 'Zizi', 'Kadmos', due + 5 * H, {mail: mail(due + 5 * H, [], [letter('Eve', 'From over there', 9, due + 5 * H)])});
  const eve = person('Eve', 'Kadmos', 3, t0 - 3 * H, {mail: mail(t0 - 4 * H, [], [])});
  show(zuzu, ann, eve);
  const [browser, page] = await start([record('Zuzu', 'Gaia', 'Kadmos')]);
  await tab(page, 'mail');
  // Its own mailbox can still be emptied before it goes
  assert.deepEqual(waiting(page), ['Zuzu < Ann: Left behind', 'Ann < Zuzu: Before it moved']);
  assert.deepEqual(sent(page), ['Zuzu (gaia|zuzu) > Ann (gaia|ann): Before it moved']);
  // Gone, as Ann's login screen said, and not seen on its new server yet: so is the mailbox it left, and its letter still waits
  ann = {...ann, roster: ['Ann'], saved: saved(due + 3 * H)};
  show(zuzu, ann, eve);
  browser.now = due + 4 * H;
  await cameBack(page);
  assert.equal(kept(browser)[0][3], 'moved');
  assert.deepEqual(waiting(page), ['Ann < Zuzu: Before it moved']);
  assert.deepEqual(sent(page), ['Zuzu (kadmos|zuzu) > Ann (gaia|ann): Before it moved']);
  // Back under another name: the letter of its old copy leads to who it is now
  browser.now = due + 6 * H;
  show(zuzu, ann, eve, zizi);
  await cameBack(page);
  assert.equal(kept(browser)[0][3], 'done');
  const all = () => {
    assert.deepEqual(waiting(page), ['Ann < Zuzu: Before it moved', 'Eve < Zizi: From over there']);
    assert.deepEqual(sent(page), ['Zizi (kadmos|zizi) > Eve (kadmos|eve): From over there', 'Zuzu (kadmos|zizi) > Ann (gaia|ann): Before it moved']);
    assert.equal(page.text('nav-count-mail'), '2');
  };
  all();
  // The same when the helper left its old copy out, with only its mail
  show(ann, eve, {...zizi, former: [{name: 'Zuzu', server: 'Gaia', at: sec(due + 4 * H)}]});
  folder.bank.gone = [{name: 'Zuzu', server: 'Gaia', mail: zuzu.mail}];
  await cameBack(page);
  all();
""")

    def test_what_it_sent_from_both_servers_stays_apart(self):
        self.run_page(r"""
  // It kept its name. What it sent from its old server and from the new one are two lists, and both begin at the first
  const ben = person('Ben', 'Gaia', 1, t0 - H, {mail: mail(t0 - 5 * H, [], [letter('Ann', 'One', 1, t0 - 3 * H), letter('Ann', 'Two', 2, t0 - 3 * H), letter('Ann', 'Last', 4, t0 - 2 * H)])});
  const now = came(ben, 'Ben', 'Kadmos', due + 5 * H, {mail: mail(due + 5 * H, [], [letter('Eve', 'Red', 10, due + 4.5 * H), letter('Eve', 'Blue', 20, due + 4.5 * H)])});
  show(ben, person('Ann', 'Gaia', 2, t0 - 3 * H), person('Eve', 'Kadmos', 3, t0 - 3 * H), now);
  const [browser, page] = await start([record('Ben', 'Gaia', 'Kadmos')], {now: due + 6 * H, stored: {mailSentCompact: true}});
  await cameBack(page);
  assert.equal(kept(browser)[0][3], 'done');
  await tab(page, 'mail');
  assert.ok(page.id('mail-sent-compact').checked);
  const table = () => sent(page).map(line => line.replace(/^ \(\)/, ''));
  assert.deepEqual(table(), ['Ben (kadmos|ben) > Eve (kadmos|eve): ▸ 2 mails', 'Ben (kadmos|ben) > Ann (gaia|ann): Last', 'Ben (kadmos|ben) > Ann (gaia|ann): ▸ 2 mails']);
  // Opening one send doesn't open the other list's second one
  await page.click(page.id('mail-sent').querySelectorAll('.mail-send-toggle')[0]);
  assert.deepEqual(table(), ['Ben (kadmos|ben) > Eve (kadmos|eve): ▾ 2 mails', ' > Eve (kadmos|eve): Blue', ' > Eve (kadmos|eve): Red', 'Ben (kadmos|ben) > Ann (gaia|ann): Last',
    'Ben (kadmos|ben) > Ann (gaia|ann): ▸ 2 mails']);
""")

    def test_a_letter_counts_once(self):
        self.run_page(r"""
  const fs = require('node:fs'), vm = require('node:vm'), {FOLDER} = require(path.join(process.argv[1], 'page_dom.js')), gb = vm.createContext({console, Intl});
  for (const [file, name] of [['roster.js', 'GBRoster'], ['mail.js', 'GBMail']]) vm.runInContext(fs.readFileSync(path.join(FOLDER, file), 'utf8') + `;this.${name} = ${name};`, gb);
  const people = [person('Ann', 'Gaia', 2, t0, {mail: mail(t0 - 5 * H, [], [letter('ann', 'To herself', 7, t0 - H)])})];
  gb.GBRoster.prepare(people, null, null);
  const old = {name: 'Zuzu', server: 'Gaia', mail: mail(t0 - 5 * H, [], [letter('Ann', 'Once', 500, t0 - 2 * H)])};
  // An old copy that both the helper and the page left out, and a name on the list it was sent to that is the sender's own
  const box = gb.GBMail.mailboxes(people, sec(t0), [old, {...old}]).get('gaia|ann');
  assert.deepEqual([box.count, box.gold], [1, 500]);
  assert.deepEqual(plain(gb.GBMail.sentLog(people, 9, [old, {...old}]).map(item => item.subject)), ['To herself', 'Once']);
""")


class FolderModeTests(GhostCase):
    def test_without_the_helper(self):
        self.run_page(r"""
  const {Folder} = require(path.join(process.argv[1], 'page_dom.js'));
  const disk = new Folder('Runes of Magic'), sec = ms => Math.floor(ms / 1000);
  // As the game writes them: one string a character, and in others those of the same name on other servers
  const line = (name, server, seed, more = '') => `GB1~${name}~Scout~100~${1000003 + seed * 7919}~60~40~1~\`S~${server}\`R~${name}\`C~Scout~100\`C~Rogue~90`
    + things(seed).map(item => `\`B~${item.slot}~${item.count}~${item.id}~${item.name}~x`).join('') + more;
  const put = (name, text, at, others = '') => disk.put(`${name}/SaveVariables.lua`, `GlobalBank_Char = "${text}"\r\n${others ? `GlobalBank_Others = "${others}"\r\n` : ''}`, at);
  const at = due + 4 * H;
  const notes = text => `"\r\nGlobalBank_Notes = "${text}`;
  put('Zuzu', line('Zuzu', 'Gaia', 1) + notes('Zuzu~1~healer'), iso(t0 - H));
  put('Ann', line('Ann', 'Gaia', 2), iso(t0 - H));
  const browser = new Browser({answers: {'transfers-change': answers['transfers-change']}, now: due + 8 * H, stored: {gbTransfers: {v: 1, list: [record('Ann', 'Gaia', 'Kadmos')]}}});
  const page = await browser.open({sizes: {'bank-grid': [1600, 2000]}});
  page.window.showDirectoryPicker = async () => disk;
  await page.click('choose-saves');
  const ore = (...seeds) => [`Ore, ${seeds.reduce((sum, seed) => sum + things(seed)[0].count, 0)}`];
  assert.deepEqual(has(page, 'Ore'), ore(1), 'Ann waits for her transfer');
  // The game knew Zuzu again as Zizi, and wrote it down
  put('Zizi', line('Zizi', 'Kadmos', 1, `\`A~${sec(at)}~\`F~Zuzu~Gaia~${sec(at)}`), iso(at + H));
  await cameBack(page);
  assert.deepEqual(has(page, 'Ore'), ore(1), 'once, not twice');
  assert.deepEqual(kept(browser).filter(one => one[0] === 'Zuzu'), [['Zuzu', 'Gaia', 'Kadmos', 'done', 'Zizi']]);
  const noteOf = async key => {
    const coming = page.name('GBFolders').answer({type: 'bank-data'});
    await page.settle();
    return JSON.parse((await coming).json).characters.find(one => `${one.server}|${one.name}` === key).note;
  };
  assert.equal(await noteOf('Kadmos|Zizi'), 'healer');
  // The same when a namesake on another server has logged in since: the copy in that save file has no time of its own
  put('Zuzu', line('Zuzu', 'Kerub', 8) + notes('Zuzu~1~healer'), iso(at + 2 * H), line('Zuzu', 'Gaia', 1));
  await cameBack(page);
  assert.equal(await noteOf('Kadmos|Zizi'), 'healer');
  put('Zuzu', line('Zuzu', 'Gaia', 1) + notes('Zuzu~1~healer'), iso(t0 - H));
  await cameBack(page);
  // Another Ann, on another server, logs in after the maintenance. Ann's own copy rides along in that save file without a
  // time of its own, and that is no login on her old server
  put('Ann', line('Ann', 'Kerub', 9, `\`A~${sec(t0 - 40 * D)}~o`), iso(due + 7 * H), line('Ann', 'Gaia', 2, `\`A~${sec(t0 - 40 * D)}~o`));
  await cameBack(page);
  assert.deepEqual(kept(browser).find(one => one[0] === 'Ann'), ['Ann', 'Gaia', 'Kadmos', 'planned', '']);
  assert.deepEqual(has(page, 'Ore'), ore(1, 9));
  // The namesake that logs in on the old server itself is a login there: it didn't move
  put('Ann', line('Ann', 'Gaia', 2, `\`A~${sec(t0 - 40 * D)}~o`), iso(due + 7.5 * H), line('Ann', 'Kerub', 9, `\`A~${sec(t0 - 40 * D)}~o`));
  await cameBack(page);
  assert.equal(kept(browser).find(one => one[0] === 'Ann')[3], 'stayed');
  assert.deepEqual(has(page, 'Ore'), ore(1, 2, 9));
""")


if __name__ == '__main__':
    unittest.main()
