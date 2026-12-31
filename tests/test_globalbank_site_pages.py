"""The extension's scripts on the site's own pages, the item depot and the transfer page, with its real background
script behind them, and its popup, in the small browser of page_dom.js."""
import unittest

from test_globalbank_page import PageCase


class SitePageCase(PageCase):
    prelude = r"""
const fs = require('node:fs'), vm = require('node:vm');
const {FOLDER} = require(path.join(process.argv[1], 'page_dom.js'));
// The extension's background script, answering the pages and keeping things in the browser's storage
function background(browser) {
  let listener;
  const session = {};
  const area = store => ({
    get: async names => Object.fromEntries([].concat(names).filter(name => name in store()).map(name => [name, plain(store()[name])])),
    set: async values => { if (browser.storageFull) throw new Error(browser.storageFull); Object.assign(store(), plain(values)); },
    remove: async names => { for (const name of [].concat(names)) delete store()[name]; }, setAccessLevel: async () => {}});
  const chrome = {runtime: {id: 'test', getURL: file => 'chrome-extension://test/' + file, onMessage: {addListener: run => { listener = run; }}, onStartup: {addListener() {}}, onInstalled: {addListener() {}},
    sendNativeMessage: (host, message, reply) => reply({ok: true})}, storage: {local: area(() => browser.stored), session: area(() => session), onChanged: {addListener() {}}}, alarms: {create() {}, onAlarm: {addListener() {}}}};
  class PageDate extends Date { constructor(...values) { if (values.length) super(...values); else super(browser.now); } static now() { return browser.now; } }
  const sandbox = {chrome, URL, console, setTimeout, clearTimeout, Date: PageDate, Intl, crypto: globalThis.crypto, importScripts: file => vm.runInContext(fs.readFileSync(path.join(FOLDER, file), 'utf8'), sandbox)};
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(FOLDER, 'background.js'), 'utf8'), sandbox);
  return (message, page) => new Promise((resolve, reject) => {
    if (listener(message, {id: 'test', tab: {id: 3}, url: page.site?.url || `chrome-extension://test/${page.file}`}, resolve) !== true) reject(new Error('The message port closed before a response was received.'));
  });
}
function start(stored = {}) {
  const browser = new Browser({stored});
  const ask = background(browser);
  // fails: an error's text while the background answers nothing else
  browser.fails = '';
  for (const type of ['depot-items', 'transfer-page']) browser.answers[type] = async (message, page) => { if (browser.fails) throw new Error(browser.fails); return ask(message, page); };
  return browser;
}
"""


class DepotTests(SitePageCase):
    # Made up like the shop's pages; nobody's real depot
    prelude = SitePageCase.prelude + r"""
const SITE = 'https://en-shop-runesofmagic.gameforge.com';
const LOGIN = '<div class="welcome"><span>Welcome <a class="text-link">Ann</a></span><span>Aynara (PvE)</span></div>';
const line = (name, count, index, more = '') => `<li class="depot-item ${index % 2 ? 'odd' : 'even'}"><img src="https://cdn.example/${index}.png?token=1" alt="${name}"><span>${name}</span><span>x${count}</span>${more}</li>`;
const list = items => items.map(([name, count, more], index) => line(name, count, index, more)).join('');
const depotPage = (items, login = LOGIN) => `<body>${login}<ul class="menu"><li><a>Shop</a></li></ul><ul class="depot">${list(items)}</ul><p class="note"></p></body>`;
const visit = (browser, items, login) => browser.visit(SITE + '/depotitems/display/abc', depotPage(items, login), ['depot.js']);
const kept = browser => browser.stored.depot?.items.map(item => `${item.name} ${item.count}`);
const reports = browser => browser.sent.length;
const fill = (page, items) => page.mutate(document => { document.querySelector('.depot').innerHTML = list(items); });
"""

    def test_a_striped_list_is_read_whole(self):
        self.run_page(r"""
  const browser = start();
  await visit(browser, [['Potion', 12], ['Mount', 1], ['Scroll', 3]]);
  assert.deepEqual(plain(browser.stored.depot.items), [{name: 'Potion', count: 12, picture: 'https://cdn.example/0.png'}, {name: 'Mount', count: 1, picture: 'https://cdn.example/1.png'},
    {name: 'Scroll', count: 3, picture: 'https://cdn.example/2.png'}]);
  assert.deepEqual([browser.stored.depot.server, browser.stored.depot.read], ['Aynara (PvE)', '2026-12-26T12:00:00.000Z']);
  // The page's layout: no names, no links, no address
  assert.match(browser.stored.depot.outline, /li\.depot-item\.even/);
  assert.doesNotMatch(browser.stored.depot.outline, /Potion|token|abc|Ann/);
""")

    def test_a_list_that_fills_in_late_never_empties_the_depot_seen_last(self):
        self.run_page(r"""
  const browser = start({depot: {items: [{name: 'Potion', count: 12, picture: ''}], outline: '', server: 'Aynara (PvE)', read: 'before'}});
  const page = await visit(browser, []);
  await page.tick(1500);
  assert.deepEqual([reports(browser), kept(browser)], [0, ['Potion 12']]);
  await fill(page, [['Mount', 1]]);
  await page.tick(500);
  assert.deepEqual([reports(browser), kept(browser)], [1, ['Mount 1']]);
  // Everything taken out: once the list stayed empty, that's how it is
  await fill(page, []);
  await page.tick(3000);
  assert.deepEqual([reports(browser), kept(browser)], [1, ['Mount 1']]);
  await page.tick(500);
  assert.deepEqual([reports(browser), kept(browser)], [2, []]);
  // The same again is no news
  await page.mutate(document => { document.querySelector('.note').textContent = 'Hello'; });
  await page.tick(10000);
  assert.equal(reports(browser), 2);
""")

    def test_a_page_that_never_rests_is_read_too(self):
        self.run_page(r"""
  const browser = start();
  const page = await visit(browser, [['Potion', 12]]);
  assert.deepEqual(kept(browser), ['Potion 12']);
  await fill(page, [['Potion', 11]]);
  for (let i = 0; i < 8; i++) { await page.tick(100); await page.mutate(document => { document.querySelector('.note').textContent = String(i); }); }
  assert.deepEqual(kept(browser), ['Potion 11']);
  assert.ok([...page.timers.values()].length <= 1);
  // An empty one with something always changing as well
  await fill(page, []);
  for (let i = 0; i < 40; i++) { await page.tick(100); await page.mutate(document => { document.querySelector('.note').textContent = 'b' + i; }); }
  assert.deepEqual(kept(browser), []);
""")

    def test_an_expired_link_keeps_the_depot_seen_last(self):
        self.run_page(r"""
  const seen = {items: [{name: 'Potion', count: 12, picture: ''}], outline: 'old', server: 'Aynara (PvE)', read: 'before'};
  const browser = start({depot: seen});
  const page = await visit(browser, [], '<div class="error">Your session has expired</div>');
  await page.tick(4000);
  assert.equal(reports(browser), 1);
  // Only the layout is another one: that's what helps when a page can't be read
  const {outline, ...rest} = browser.stored.depot;
  assert.deepEqual(rest, {items: seen.items, server: seen.server, read: 'before'});
  assert.match(outline, /div\.error/);
  // With nothing seen before, an empty list is kept with its layout
  const fresh = start();
  const other = await visit(fresh, [], '');
  await other.tick(4000);
  assert.deepEqual([kept(fresh), /ul\.depot/.test(fresh.stored.depot.outline)], [[], true]);
""")

    def test_one_odd_item_or_a_long_layout_does_not_lose_the_list(self):
        self.run_page(r"""
  const browser = start();
  const long = 'x'.repeat(600);
  await browser.visit(SITE + '/depotitems/display/abc', `<body>${LOGIN}<ul class="depot">` + line('Empty', 0, 0) + line('Many', '9'.repeat(20), 1)
    + `<li class="depot-item"><img src="https://cdn.example/${long}.png" alt="Far"><span>Far</span></li>`
    + Array.from({length: 600}, (_, i) => `<li class="depot-item"><img src="http://cdn.example/a.png" alt="N${i}"><span class="${'long-class-name-'.repeat(20)}">N${i}</span></li>`).join('') + '</ul></body>', ['depot.js']);
  assert.equal(browser.stored.depot.items.length, 603);
  assert.deepEqual(plain(browser.stored.depot.items.slice(0, 4)), [{name: 'Empty', count: 1, picture: 'https://cdn.example/0.png'}, {name: 'Many', count: 1e9, picture: 'https://cdn.example/1.png'},
    {name: 'Far', count: 1, picture: ''}, {name: 'N0', count: 1, picture: ''}]);
  assert.equal(browser.stored.depot.outline.length, 40000);
""")

    def test_a_report_nobody_took_is_sent_with_the_next_change(self):
        self.run_page(r"""
  const browser = start();
  browser.storageFull = 'QUOTA_BYTES quota exceeded';
  const page = await visit(browser, [['Potion', 12]]);
  assert.deepEqual([reports(browser), kept(browser)], [1, undefined]);
  browser.storageFull = '';
  await page.mutate(document => { document.querySelector('.note').textContent = 'Hello'; });
  await page.tick(500);
  assert.deepEqual([reports(browser), kept(browser)], [2, ['Potion 12']]);
  // Once the extension was reloaded, the old script leaves the page alone: at once, and with a look already due
  for (const due of [true, false]) {
    const old = await visit(browser, [['Potion', 12]]);
    const before = reports(browser);
    if (due) await fill(old, [['Mount', 1]]);
    old.window.chrome.runtime.id = undefined;
    if (!due) await fill(old, [['Mount', 1]]);
    await old.tick(60000);
    assert.deepEqual([reports(browser), old.observers.size, old.timers.size], [before, 0, 0]);
  }
""")

    def test_only_the_shops_depot_page_is_read(self):
        self.run_page(r"""
  for (const url of ['https://en-shop-runesofmagic.gameforge.com/dailies/display/5', 'https://evil.example/depotitems/x', 'https://en-shop-runesofmagic.gameforge.com.evil.example/depotitems/x']) {
    const browser = start();
    const page = await browser.visit(url, depotPage([['Potion', 12]]), ['depot.js']);
    await page.tick(10000);
    assert.deepEqual([reports(browser), page.observers.size], [0, 0], url);
  }
  // The background asks for the address again, whatever a page's script says
  const browser = start();
  const page = await browser.visit('https://evil.example/depotitems/x', '<body></body>', []);
  const asked = page.message({type: 'depot-items', items: [], outline: '', server: ''});
  await page.settle();
  assert.equal((await asked).ok, false);
  assert.equal(browser.stored.depot, undefined);
""")


class TransferPageTests(SitePageCase):
    prelude = SitePageCase.prelude + r"""
const URL_OF = 'https://en.runesofmagic.gameforge.com/charactertransfer';
const option = text => `<option>${text}</option>`;
const planned = name => `<p>${name} (Gaia (PvE))</p><p>»</p><p>Kadmos (PvE)</p><p>Cancel Character Transfer</p>`;
const transferPage = names => `<body><h2>PLANNED CHARACTER TRANSFERS</h2><div class="planned">${names.map(planned).join('')}</div><form><select>${option('Anna (Gaia (PvE))')}${option('Bert (Gaia (PvE))')}</select>
  <select>${option('Gaia (PvE)')}${option('Kadmos (PvE)')}</select></form></body>`;
const visit = (browser, names) => browser.visit(URL_OF, transferPage(names), ['transfers.js', 'transfer-page.js']);
const note = page => page.document.getElementById('globalbank-transfer-notice')?.textContent || '';
const recorded = browser => (browser.stored.gbTransfers?.list || []).map(item => `${item.name} ${item.to} ${item.state}`);
"""

    def test_a_transfer_nobody_took_is_said_again(self):
        self.run_page(r"""
  const browser = start();
  browser.fails = 'Could not establish connection. Receiving end does not exist.';
  const page = await visit(browser, ['Anna']);
  await page.tick(1200);
  assert.deepEqual([browser.sent.length, recorded(browser), note(page)], [1, [], '']);
  await page.tick(4900);
  assert.equal(browser.sent.length, 1);
  browser.fails = '';
  await page.tick(200);
  assert.deepEqual([browser.sent.length, recorded(browser)], [2, ['Anna Kadmos planned']]);
  assert.match(note(page), /^Global BankRecorded Anna's transfer to Kadmos\. The game moves it in the maintenance on /);
  // Taken: not said again, the note goes by itself
  await page.tick(60000);
  assert.deepEqual([browser.sent.length, note(page)], [2, '']);
  // Also when Chrome itself has nobody to give it to; the first word about a page is still the first
  const other = start();
  const empty = await visit(other, []);
  const {sendMessage} = empty.window.chrome.runtime;
  empty.window.chrome.runtime.sendMessage = async () => { throw new Error('Could not establish connection. Receiving end does not exist.'); };
  await empty.tick(1200);
  empty.window.chrome.runtime.sendMessage = sendMessage;
  assert.equal(note(empty), '');
  await empty.tick(5000);
  assert.deepEqual([other.sent.length, note(empty)], [1, 'Global BankNo transfer is planned on this page yet.×']);
""")

    def test_it_gives_up_after_a_few_times_until_the_page_changes(self):
        self.run_page(r"""
  const browser = start();
  browser.storageFull = 'QUOTA_BYTES quota exceeded';
  const page = await visit(browser, ['Anna']);
  await page.tick(3600000);
  assert.deepEqual([browser.sent.length, page.timers.size], [4, 0]);
  browser.storageFull = '';
  await page.mutate(document => { document.querySelector('.planned').innerHTML = planned('Anna') + planned('Bert'); });
  await page.tick(700);
  assert.deepEqual([browser.sent.length, recorded(browser).sort()], [5, ['Anna Kadmos planned', 'Bert Kadmos planned']]);
""")

    def test_it_stops_once_the_extension_was_reloaded(self):
        self.run_page(r"""
  const browser = start();
  const page = await visit(browser, ['Anna']);
  await page.tick(1200);
  await page.tick(12000);
  page.window.chrome.runtime.sendMessage = async () => { page.window.chrome.runtime.id = undefined; throw new Error('Extension context invalidated.'); };
  await page.mutate(document => { document.querySelector('.planned').innerHTML = planned('Bert'); });
  await page.tick(700);
  assert.deepEqual([page.observers.size, page.timers.size], [0, 0]);
""")


class PopupTests(SitePageCase):
    def test_one_look_every_half_minute_also_after_start(self):
        self.run_page(r"""
  const browser = start();
  let release;
  const state = {running: false, bridge: 7};
  browser.answers['helper-status'] = async () => { const now = {...state}; if (release) await new Promise(resolve => { const free = release; release = null; free.run = resolve; }); return now; };
  browser.answers['helper-start'] = () => { state.running = true; return {}; };
  const looks = () => browser.sent.filter(message => message.type === 'helper-status').length;
  const page = await browser.open({file: 'popup.html'});
  assert.equal(looks(), 1);
  // Start pressed while the next look is still on its way
  const free = release = {};
  await page.tick(30000);
  await page.click('start');
  free.run();
  await page.settle();
  let before = looks();
  await page.tick(300000);
  assert.equal(looks() - before, 10);
  // Nor does it stop looking after a start
  state.running = false;
  const other = await browser.open({file: 'popup.html'});
  await page.close();
  await other.click('start');
  assert.equal(other.text('start'), 'Helper is running');
  before = looks();
  await other.tick(300000);
  assert.equal(looks() - before, 10);
""")


del PageCase

if __name__ == '__main__':
    unittest.main()
