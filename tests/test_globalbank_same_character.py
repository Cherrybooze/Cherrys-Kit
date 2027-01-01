"""Who is who after a server transfer: the page's comparison of old copies with the characters on other servers.

transfers.js alone, on made-up characters. What the page does with the answer is tested in test_globalbank_ghosts.py, and
the game's own comparison in test_globalbank_arrivals.py.
"""
import unittest

import test_globalbank_transfers as base

PRELUDE = r"""
// Registered on a Tuesday, moved in the maintenance on Thursday at 09:00 German time, looked at on Sunday
const due = Date.parse('2026-12-31T08:00:00Z'), t0 = due - 2 * D, now = due + 3 * D;
const iso = ms => new Date(ms).toISOString();
let made = 0;
const record = (name, from, to, more = {}) => ({id: 'rec' + String(++made).padStart(5, '0'), name, from, to, state: 'planned', at: iso(t0), seen: iso(t0), here: true, account: [], events: [], ...more});
// Things that hardly anybody else has: seed says whose
const things = (seed, many = 12) => Array.from({length: many}, (_, k) => ({slot: k + 1, count: 6 + (seed * 37 + k * 11) % 90, id: `${200000 + (seed * 101 + k * 7) % 9000}`, name: `Thing ${k}`, icon: 'x'}));
const scout = [{name: 'Scout', level: 100}, {name: 'Rogue', level: 90}];
const person = (name, server, seed, at, more = {}) => ({name, server, roster: [name], saved: saved(at), level: 100, class: 'Scout', classes: scout, gold: 1000003 + seed * 7919,
  bag: things(seed), bank: [], bankSeen: true, equip: [], currencies: [], ...more});
// The same one on another server, where Global Bank saw it for the first time an hour before it saved
const came = (was, name, server, at = due + 5 * H, more = {}) => ({...was, name, server, roster: [name], saved: saved(at), since: Math.floor((at - H) / 1000), before: false, former: undefined, ...more});
const tell = (records, characters, more = {}) => plain(GBT.evidence(records, characters, {now, ...more}));
// [what, its name there, where when nobody saw it being registered]
const told = changes => changes.map(({id, state, name, from, to, renamed}) => (state === 'found' ? [state, `${name} (${from})`, `${renamed || name} (${to})`] : name ? [state, name] : [state]));
"""


class SameCharacterTests(base.TransferTests):
    def run_js(self, source, zone='Europe/Helsinki'):
        return super().run_js(PRELUDE + source, zone)

    # The other file's own tests run there
    for name in [name for name in dir(base.TransferTests) if name.startswith('test_')]:
        locals()[name] = None
    del name

    def test_the_games_own_word_comes_first(self):
        self.run_js(r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), plan = record('Zuzu', 'Gaia', 'Kadmos');
const at = due + 4 * H, word = [{name: 'Zuzu', server: 'Gaia', at: at / 1000}];
// Nothing is alike, and the game says it all the same
const zizi = person('Zizi', 'Kadmos', 2, at + H, {since: at / 1000, before: false, former: word});
let changes = tell([plan], [zuzu, zizi]);
assert.deepEqual(told(changes), [['renamed', 'Zizi'], ['done']]);
assert.deepEqual([changes[0].guess, changes[1].guess, changes[0].at, changes[1].at], [undefined, undefined, at, at]);
assert.match(changes[0].text, /^The game knew it again on Kadmos by what it carries: it is Zizi there$/);
assert.match(changes[1].text, /^Logged in on Kadmos as Zizi: transfer confirmed$/);
// Under its own name
changes = tell([plan], [zuzu, {...zizi, name: 'zuzu'}]);
assert.deepEqual(told(changes), [['done']]);
// Before the transfer was registered: an older one of it
assert.deepEqual(told(tell([plan], [zuzu, {...zizi, former: [{...word[0], at: (t0 - D) / 1000}], saved: saved(t0 - D)}])).filter(one => one[0] !== 'found'), []);
// On another server than the site said: it didn't go there, and where it is now is written down as well
changes = tell([plan], [zuzu, {...zizi, server: 'Kerub'}]);
assert.deepEqual(told(changes), [['stayed'], ['found', 'Zuzu (Gaia)', 'Zizi (Kerub)']]);
assert.match(changes[0].text, /^It is on Kerub as Zizi, not on Kadmos$/);
// A name you said it doesn't have there stays refused
assert.deepEqual(told(tell([{...plan, notRenamed: ['zizi']}], [zuzu, zizi])), []);
// Nobody saw it being registered
changes = tell([], [zuzu, zizi]);
assert.deepEqual(told(changes), [['found', 'Zuzu (Gaia)', 'Zizi (Kadmos)']]);
assert.equal(changes[0].guess, undefined);
// Its old name still logged in on its old server after that: two characters after all. Not when that is a new one there
const later = {...zuzu, saved: saved(at + 2 * H)};
assert.deepEqual(told(tell([], [later, zizi])), []);
assert.deepEqual(told(tell([], [{...later, since: at / 1000 + 3600, before: false}, zizi])), [['found', 'Zuzu (Gaia)', 'Zizi (Kadmos)']]);
assert.deepEqual(told(tell([], [{...later, since: at / 1000 + 3600, before: true}, zizi])), []);
""")

    def test_one_that_moved_twice(self):
        self.run_js(r"""
// Gaia, then Kadmos, then Kerub, with another name each time
const first = due + 4 * H, second = due + 7 * D + 4 * H;
const last = person('Cee', 'Kerub', 9, second + H, {since: second / 1000, before: false, former: [{name: 'Bee', server: 'Kadmos', at: second / 1000}, {name: 'Ace', server: 'Gaia', at: first / 1000}]});
const old = [person('Ace', 'Gaia', 9, t0 - H), person('Bee', 'Kadmos', 9, first + H)];
const one = record('Ace', 'Gaia', 'Kadmos'), two = record('Bee', 'Kadmos', 'Kerub', {at: iso(due + 4 * D), seen: iso(due + 4 * D)});
const later = {now: second + D};
// Both are known by the one that is left, whichever copies are still there
for (const all of [[...old, last], [old[0], last], [last]]) {
  const changes = tell([two, one], all, later), of = id => changes.filter(change => change.id === id);
  assert.deepEqual(told(of(one.id)), [['renamed', 'Bee'], ['done']]);
  assert.deepEqual(told(of(two.id)), [['renamed', 'Cee'], ['done']]);
  assert.equal(changes.length, 4);
}
// And without either transfer
assert.deepEqual(told(tell([], [...old, last], later)).sort(), [['found', 'Ace (Gaia)', 'Bee (Kadmos)'], ['found', 'Bee (Kadmos)', 'Cee (Kerub)']]);
// Kept, and looked at again: nothing new
let state = GBT.applyChanges(null, GBT.cleanChanges(tell([], [...old, last], later)), second + D).state;
assert.deepEqual(tell(state.list, [...old, last], later), []);
assert.deepEqual(plain(GBT.overlay([...old, last].map(plain), state.list).map(one => `${one.name} ${one.server} ${one.formerKey}`)), ['Cee Kerub kadmos|bee']);
""")

    def test_by_what_it_carries_under_a_new_name(self):
        self.run_js(r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), plan = record('Zuzu', 'Gaia', 'Kadmos');
const zizi = came(zuzu, 'Zizi', 'Kadmos'), others = [person('Ann', 'Kadmos', 5, due + 9 * H), came(person('Bob', 'Gaia', 6, t0), 'Bab', 'Kadmos'), came(zuzu, 'Kiki', 'Kerub')];
let changes = tell([plan], [zuzu, ...others, zizi]);
assert.deepEqual(told(changes), [['renamed', 'Zizi'], ['done']]);
assert.ok(changes.every(change => change.guess));
assert.match(changes[0].text, /^Saved on Kadmos as Zizi, with 100% of what it carried: renamed in the transfer$/);
// It sold some things, and got others
const used = (most, more = {}) => ({...zizi, gold: 5, bag: [...zizi.bag.slice(0, most), ...things(77, 12 - most)], ...more});
assert.deepEqual(told(tell([plan], [zuzu, ...others, used(9)])), [['renamed', 'Zizi'], ['done']]);
// Too little is left to say
assert.deepEqual(told(tell([plan], [zuzu, ...others, used(1)])), []);
// Two that are both much like it: neither
assert.deepEqual(told(tell([plan], [zuzu, zizi, came(zuzu, 'Twin', 'Kadmos')])), []);
// Unless one has clearly more of it
assert.deepEqual(told(tell([plan], [zuzu, zizi, {...came(zuzu, 'Twin', 'Kadmos'), gold: 77, bag: [...zuzu.bag.slice(0, 7), ...things(78, 5)]}])), [['renamed', 'Zizi'], ['done']]);
// Two that left and one that came, which is as much like both: neither
const twin = {...zuzu, name: 'Toto', roster: ['Toto']};
assert.deepEqual(told(tell([plan, record('Toto', 'Gaia', 'Kadmos')], [zuzu, twin, zizi])), []);
// A class it had can't be gone, and a level can't sink
assert.deepEqual(told(tell([plan], [zuzu, {...zizi, classes: [scout[0]]}])), []);
assert.deepEqual(told(tell([plan], [zuzu, {...zizi, classes: [{name: 'Scout', level: 99}, scout[1]]}])), []);
assert.deepEqual(told(tell([plan], [zuzu, {...zizi, classes: [...scout, {name: 'Mage', level: 12}]}])), [['renamed', 'Zizi'], ['done']]);
// The game moves nobody below level 85
const young = [{name: 'Scout', level: 84}];
assert.deepEqual(told(tell([plan], [{...zuzu, level: 84, classes: young}, {...zizi, level: 84, classes: young}])), []);
// A name you said isn't it
assert.deepEqual(told(tell([{...plan, notRenamed: ['zizi']}], [zuzu, zizi])), []);
// Before its maintenance it can't have moved
assert.deepEqual(told(tell([plan], [zuzu, came(zuzu, 'Zizi', 'Kadmos', t0 + D)], {now: t0 + D + H})), []);
// A bank that was never opened isn't missing anything
const banked = {...zuzu, bag: zuzu.bag.slice(0, 6), bank: things(1).slice(6)};
assert.deepEqual(told(tell([plan], [banked, {...came(banked, 'Zizi', 'Kadmos'), bank: [], bankSeen: false}])), [['renamed', 'Zizi'], ['done']]);
// Things may lie in another bag, or in the bank
assert.deepEqual(told(tell([plan], [banked, {...came(banked, 'Zizi', 'Kadmos'), bag: things(1).reverse(), bank: []}])), [['renamed', 'Zizi'], ['done']]);
""")

    def test_under_its_own_name(self):
        self.run_js(r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), plan = record('Zuzu', 'Gaia', 'Kadmos');
let changes = tell([plan], [zuzu, came(zuzu, 'Zuzu', 'Kadmos')]);
assert.deepEqual(told(changes), [['done']]);
// It may have been played for days: half of it is enough with the same name, when nobody by that name was there before
assert.deepEqual(told(tell([plan], [zuzu, {...came(zuzu, 'Zuzu', 'Kadmos'), gold: 5, bag: [...zuzu.bag.slice(0, 5), ...things(77, 7)]}])), [['done']]);
// All of it is gone, and its classes are the same: names are one to a server, and nobody had that one there before
assert.deepEqual(told(tell([plan], [zuzu, came(person('Zuzu', 'Gaia', 2, t0), 'Zuzu', 'Kadmos')])), [['done']]);
// The name alone is not enough: somebody else can have it there
assert.deepEqual(told(tell([plan], [zuzu, came(person('Zuzu', 'Gaia', 2, t0, {classes: [{name: 'Mage', level: 100}]}), 'Zuzu', 'Kadmos')])).filter(one => one[0] === 'done'), []);
// It was there already: Global Bank saw it there before, the site listed it with this one, or the old one logged in since it was first seen there
const other = person('Zuzu', 'Kadmos', 2, due + 5 * H);
assert.deepEqual(told(tell([plan], [zuzu, {...other, since: (t0 - 30 * D) / 1000, before: false}])), []);
assert.deepEqual(told(tell([plan], [zuzu, {...other, since: (t0 - 30 * D) / 1000, before: true}])), []);
assert.deepEqual(told(tell([{...plan, account: ['kadmos|zuzu']}], [zuzu, came(zuzu, 'Zuzu', 'Kadmos')])), []);
assert.deepEqual(told(tell([plan], [{...zuzu, saved: saved(due + 8 * H)}, came(zuzu, 'Zuzu', 'Kadmos')])).filter(one => one[0] === 'done'), []);
// Nothing to compare it with: no old copy, or one with hardly anything. Then its name says it, once it can have moved
assert.deepEqual(told(tell([plan], [came(zuzu, 'Zuzu', 'Kadmos')])), [['done']]);
assert.deepEqual(told(tell([plan], [came(zuzu, 'Zizi', 'Kadmos')])), []);
const bare = {...zuzu, bag: [], gold: 0};
assert.deepEqual(told(tell([plan], [bare, came(bare, 'Zuzu', 'Kadmos')])), [['done']]);
assert.deepEqual(told(tell([plan], [bare, came(bare, 'Zizi', 'Kadmos')])), []);
assert.deepEqual(told(tell([plan], [came(zuzu, 'Zuzu', 'Kadmos', t0 + D)], {now: t0 + D + H})), []);
// Seen to be gone sooner than its maintenance was due
assert.deepEqual(told(tell([{...plan, state: 'moved', ended: iso(t0 + 2 * H)}], [came(zuzu, 'Zuzu', 'Kadmos', t0 + D)], {now: t0 + D + H})), [['done']]);
""")

    def test_saved_by_an_older_global_bank(self):
        self.run_js(r"""
// Nothing says since when a character is on its server, so it can have been there all along
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), plan = record('Zuzu', 'Gaia', 'Kadmos');
const before = (was, name, server, at = due + 5 * H) => ({...came(was, name, server, at), since: undefined, before: undefined});
// It needs things that hardly anybody else has
assert.deepEqual(told(tell([plan], [zuzu, before(zuzu, 'Zizi', 'Kadmos')])), [['renamed', 'Zizi'], ['done']]);
const full = who => ({...who, gold: 1000000, bag: who.bag.map((item, k) => ({...item, id: String(k), count: 99}))}), same = full(zuzu);
assert.deepEqual(told(tell([plan], [same, before(same, 'Zizi', 'Kadmos')])), []);
assert.deepEqual(told(tell([plan], [same, before(same, 'Zuzu', 'Kadmos')])), []);
// Seen to come, the same are enough
assert.deepEqual(told(tell([plan], [same, came(same, 'Zizi', 'Kadmos')])), [['renamed', 'Zizi'], ['done']]);
// Saved there in the days before its maintenance: it was there already
assert.deepEqual(told(tell([plan], [zuzu, before(zuzu, 'Zizi', 'Kadmos', t0 + D)])), []);
// Global Bank was new on that character, so it can have been there before too, or not
assert.deepEqual(told(tell([plan], [zuzu, {...came(zuzu, 'Zizi', 'Kadmos'), before: true}])), [['renamed', 'Zizi'], ['done']]);
assert.deepEqual(told(tell([plan], [zuzu, {...came(zuzu, 'Zizi', 'Kadmos'), before: true, since: (t0 - D) / 1000}])), []);
""")

    def test_by_the_rom_account_and_its_login_screen(self):
        self.run_js(r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), plan = record('Zuzu', 'Gaia', 'Kadmos');
const site = users => key => (users[key] ? {user: users[key], email: ''} : null);
const zizi = came(zuzu, 'Zizi', 'Kadmos'), twin = came(zuzu, 'Twin', 'Kadmos');
// Two carry the same, and the site showed which one is on its account
let changes = tell([plan], [zuzu, zizi, twin], {siteOf: site({'gaia|zuzu': 'rom_1', 'kadmos|twin': 'ROM_1', 'kadmos|zizi': 'rom_2'})});
assert.deepEqual(told(changes), [['renamed', 'Twin'], ['done']]);
assert.match(changes[0].text, /on the same RoM account \(ROM_1\): renamed in the transfer$/);
// Another account's is never it, however much it is alike
assert.deepEqual(told(tell([plan], [zuzu, zizi], {siteOf: site({'gaia|zuzu': 'rom_1', 'kadmos|zizi': 'rom_2'})})), []);
// On its account and little is left of what it had, or nothing: still it
const played = (left, more = {}) => ({...zizi, gold: 7, bag: [...zuzu.bag.slice(0, left), ...things(77, 12 - left)], ...more}), mine = {siteOf: site({'gaia|zuzu': 'rom_1', 'kadmos|zizi': 'rom_1'})};
assert.deepEqual(told(tell([plan], [zuzu, played(3)])), [] );
assert.deepEqual(told(tell([plan], [zuzu, played(3)], mine)), [['renamed', 'Zizi'], ['done']]);
assert.deepEqual(told(tell([plan], [zuzu, {...played(0), classes: [...scout, {name: 'Mage', level: 1}]}], mine)), [['renamed', 'Zizi'], ['done']]);
assert.deepEqual(told(tell([plan], [zuzu, {...played(0), classes: [{name: 'Mage', level: 100}]}], mine)), []);
// Without an old copy the account alone says it, of one that is new there
assert.deepEqual(told(tell([plan], [zizi], mine)), [['renamed', 'Zizi'], ['done']]);
assert.deepEqual(told(tell([plan], [{...zizi, since: undefined, before: undefined}], mine)), []);
// Its account's login screen on the new server: the site had listed Ann there when it was registered
const ann = person('Ann', 'Kadmos', 8, due + D, {roster: ['Ann', 'Twin'], since: (t0 - 9 * D) / 1000, before: true});
const withAnn = {...plan, account: ['gaia|zuzu', 'kadmos|ann']};
assert.deepEqual(told(tell([withAnn], [zuzu, zizi, {...twin, roster: ['Ann', 'Twin']}, ann])), [['renamed', 'Twin'], ['done']]);
// One of its account that is known to have arrived: whoever is on a login screen with it
const mate = record('Mate', 'Gaia', 'Kadmos', {state: 'done', done: iso(due + 4 * H), renamed: 'Moto', account: ['gaia|zuzu', 'gaia|mate']}), moto = person('Moto', 'Kadmos', 30, due + 4 * H, {roster: ['Moto', 'Zizi']});
assert.deepEqual(told(tell([{...plan, account: ['gaia|zuzu', 'gaia|mate']}, mate], [zuzu, {...zizi, roster: ['Moto', 'Zizi']}, {...twin, roster: ['Twin', 'Else']}, moto])), [['renamed', 'Zizi'], ['done']]);
""")

    def test_alike_ones_of_one_account_once_all_of_them_are_there(self):
        self.run_js(r"""
// Three alts that carry the same to the last stack: which of the three is which makes no difference, but that they're of one account does
const names = ['Aaa', 'Bbb', 'Ccc'], roster = names, keys = names.map(name => 'gaia|' + name.toLowerCase());
const old = names.map(name => person(name, 'Gaia', 1, t0 - H, {roster})), plans = names.map(name => record(name, 'Gaia', 'Kadmos', {account: keys}));
const there = ['Dad', 'Mum', 'Son'].map(name => came(old[0], name, 'Kadmos', due + 5 * H, {roster: ['Dad', 'Mum', 'Son']}));
let changes = tell(plans, [...old, ...there]);
assert.deepEqual(changes.filter(change => change.state === 'done').map(change => change.id).sort(), plans.map(plan => plan.id).sort());
assert.deepEqual(changes.filter(change => change.state === 'renamed').map(change => change.name).sort(), ['Dad', 'Mum', 'Son']);
assert.match(changes[0].text, /^Saved on Kadmos as \w+\. 2 more of its account moved with it and carry much the same, so it can also be one of those$/);
// Kept, it is the same at the next look
const state = GBT.applyChanges({v: 1, list: plans}, GBT.cleanChanges(changes), now).state;
assert.deepEqual(tell(state.list, [...old, ...there]), []);
// Two of the three have logged in: then nobody says which
assert.deepEqual(told(tell(plans, [...old, ...there.slice(0, 2)])), []);
// Two accounts, each with one that carries the same: matching them would mix up the accounts
const apart = [record('Aaa', 'Gaia', 'Kadmos', {account: ['gaia|aaa']}), record('Bbb', 'Gaia', 'Kadmos', {account: ['gaia|bbb']})];
const lone = old.slice(0, 2).map(one => ({...one, roster: [one.name]}));
assert.deepEqual(told(tell(apart, [...lone, ...there.slice(0, 2).map(one => ({...one, roster: [one.name]}))])), []);
// One that differs is told apart, and the two others still are as many as came
const other = {...old[2], gold: 7000013, bag: things(3)}, third = {...there[2], gold: 7000013, bag: things(3)};
changes = tell(plans, [...old.slice(0, 2), other, ...there.slice(0, 2), third]);
assert.deepEqual(told(changes.filter(change => change.id === plans[2].id)), [['renamed', 'Son'], ['done']]);
assert.equal(changes.length, 6);
// A name that is nearly the same says which, where nothing else does
changes = tell(plans.slice(0, 2), [...old.slice(0, 2), came(old[0], 'Aaab', 'Kadmos', due + 5 * H, {roster: ['Aaab', 'Bbbb']}), came(old[0], 'Bbbb', 'Kadmos', due + 5 * H, {roster: ['Aaab', 'Bbbb']})]);
assert.deepEqual(changes.filter(change => change.state === 'renamed').map(change => [plans.findIndex(plan => plan.id === change.id), change.name]), [[0, 'Aaab'], [1, 'Bbbb']]);
""")

    def test_old_copies_whose_transfer_nobody_saw(self):
        self.run_js(r"""
const ghost = person('Ghost', 'Gaia', 1, t0 - 90 * D), moved = person('Casper', 'Kadmos', 1, t0 - 2 * D);
const crowd = Array.from({length: 20}, (_, k) => person('Other' + k, k % 2 ? 'Gaia' : 'Kerub', 100 + k, t0 - k * D));
let changes = tell([], [...crowd, ghost, moved]);
assert.deepEqual(told(changes), [['found', 'Ghost (Gaia)', 'Casper (Kadmos)']]);
assert.equal(changes[0].guess, true);
assert.match(changes[0].text, /^Casper on Kadmos saved later and has 100% of what it carried$/);
// Not the other way round, and not at the same minute
assert.deepEqual(told(tell([], [...crowd, {...ghost, saved: saved(t0 - D)}, {...moved, saved: saved(t0 - D)}])), []);
// The copy that is the newer one is who it is now: it came back
assert.deepEqual(told(tell([], [...crowd, {...ghost, saved: saved(t0 - D)}, {...moved, saved: saved(t0 - 12 * D)}])), [['found', 'Casper (Kadmos)', 'Ghost (Gaia)']]);
// Without a maintenance in between the game can't have moved it
assert.deepEqual(told(tell([], [...crowd, {...ghost, saved: saved(t0 - D)}, moved])), []);
assert.deepEqual(told(tell([], [...crowd, {...ghost, saved: saved(t0 - D)}, moved], {maintenance: {day: 1, hour: 9, minute: 0}})), [['found', 'Casper (Kadmos)', 'Ghost (Gaia)']]);
// On the same server they are two
assert.deepEqual(told(tell([], [...crowd, ghost, {...moved, server: 'Gaia (PvE)'}])), []);
// Full stacks and round gold are nothing of its own: a hundred farmers have the same
const full = who => ({...who, gold: 1000000, bag: who.bag.map((item, k) => ({...item, id: String(k), count: 99}))});
assert.deepEqual(told(tell([], [...crowd, full(ghost), full(moved)])), []);
// Nor is what many others have as well
const many = Array.from({length: 9}, (_, k) => person('Same' + k, 'Kerub', 1, t0 - 100 * D - k * D));
assert.deepEqual(told(tell([], [...crowd, ...many, ghost, moved])), []);
// Two that saved later and have it all: neither
assert.deepEqual(told(tell([], [...crowd, ghost, moved, {...moved, name: 'Caspar'}])), []);
// Less than most of it: no
assert.deepEqual(told(tell([], [...crowd, ghost, {...moved, bag: [...moved.bag.slice(0, 5), ...things(55, 7)]}])), []);
// It was there while the other one still played on its server
assert.deepEqual(told(tell([], [...crowd, ghost, {...moved, since: (t0 - 200 * D) / 1000, before: true}])), []);
// Somebody the site showed on another account, below the level, or without a server
assert.deepEqual(told(tell([], [...crowd, ghost, moved], {siteOf: key => ({'gaia|ghost': {user: 'a'}, 'kadmos|casper': {user: 'b'}})[key] || null})), []);
const young = {level: 84, classes: [{name: 'Scout', level: 84}]};
assert.deepEqual(told(tell([], [...crowd, {...ghost, ...young}, {...moved, ...young}])), []);
assert.deepEqual(told(tell([], [...crowd, {...ghost, server: ''}, moved])), []);
// One whose transfer is known, or that you said it isn't
assert.deepEqual(told(tell([record('Ghost', 'Gaia', 'Kerub', {state: 'moved', ended: iso(t0 + H)})], [...crowd, ghost, moved])), []);
assert.deepEqual(told(tell([record('Ghost', 'Gaia', 'Kadmos', {state: 'stayed', ended: iso(t0), found: true, notRenamed: ['casper']})], [...crowd, ghost, moved])), []);
// Written down, it is settled, and a login under the old name takes it back
const kept = GBT.applyChanges(null, GBT.cleanChanges(changes), now).state;
assert.deepEqual(tell(kept.list, [...crowd, ghost, moved]), []);
const again = tell(kept.list, [...crowd, {...ghost, saved: saved(now - H)}, moved]);
assert.deepEqual(told(again), [['unrename']]);
const back = GBT.applyChanges(kept, GBT.cleanChanges(again), now).state;
assert.deepEqual([back.list[0].state, plain(back.list[0].notRenamed), back.list[0].renamed], ['stayed', ['casper'], undefined]);
// They go on carrying the same, and aren't taken for one again, whichever of them saved last
assert.deepEqual(tell(back.list, [...crowd, ghost, moved]), []);
assert.deepEqual(tell(back.list, [...crowd, {...ghost, saved: saved(now - H)}, moved]), []);
assert.deepEqual(tell(back.list, [...crowd, {...ghost, saved: saved(now - 9 * D)}, {...moved, saved: saved(now)}]), []);
""")

    def test_a_copy_without_a_time_of_its_own(self):
        self.run_js(r"""
// A name has one save file for all servers. What it had on another one is in there too, and the time is its namesake's.
const plan = record('Zuzu', 'Gaia', 'Kadmos'), at = due + 2 * D;
const old = person('Zuzu', 'Gaia', 1, at, {undated: true}), zuzu = came(old, 'Zuzu', 'Kadmos', at, {undated: undefined});
assert.deepEqual(told(tell([plan], [old, zuzu])), [['done']]);
// Its time never says that it still logs in on its old server, even where nothing else is alike
const other = {...zuzu, gold: 5, bag: things(40), since: undefined, before: undefined};
assert.deepEqual(told(tell([plan], [old, other])), []);
assert.deepEqual(told(tell([plan], [{...old, undated: undefined}, other])), [['stayed']]);
// Nor does it undo one that has arrived
const done = {...plan, state: 'done', done: iso(due + 4 * H), ended: iso(due + 4 * H), guess: true};
assert.deepEqual(tell([done], [old, zuzu]), []);
assert.deepEqual(told(tell([done], [{...old, undated: undefined}, zuzu])), [['unrename']]);
let gone = [];
assert.deepEqual(plain(GBT.overlay([plain(old), plain(zuzu)], [done], gone).map(one => one.server)), ['Kadmos']);
assert.deepEqual(plain(gone.map(one => one.origin.server)), ['Gaia']);
// Nobody saw it: its namesake saved at the very time of that copy, so later
assert.deepEqual(told(tell([], [old, {...zuzu, since: undefined, before: undefined}])), [['found', 'Zuzu (Gaia)', 'Zuzu (Kadmos)']]);
// One that saved before that time can have saved before the copy as well
assert.deepEqual(told(tell([], [old, {...zuzu, name: 'Zizi', saved: saved(at - D)}])), []);
""")

    def test_a_new_character_that_took_the_old_name(self):
        self.run_js(r"""
const plan = record('Zuzu', 'Gaia', 'Kadmos'), zuzu = person('Zuzu', 'Gaia', 1, t0 - H), zizi = came(zuzu, 'Zizi', 'Kadmos');
// Made on Gaia after the maintenance, and saved there
const fresh = person('Zuzu', 'Gaia', 60, due + D, {since: (due + 20 * H) / 1000, before: false, level: 90, classes: [{name: 'Mage', level: 90}]});
// No old copy is left to compare with, so nothing says who Zizi is, and nothing says that Zuzu stayed
assert.deepEqual(told(tell([plan], [fresh, zizi])), []);
assert.deepEqual(told(tell([plan], [{...fresh, before: true}, zizi])), [['stayed']]);
// The one that moved is done; a login of the new one doesn't undo it, and it shows beside it
const done = {...plan, state: 'done', done: iso(due + 5 * H), ended: iso(due + 5 * H), renamed: 'Zizi', guess: true};
assert.deepEqual(tell([done], [fresh, zizi]), []);
assert.deepEqual(told(tell([done], [{...fresh, before: true}, zizi])), [['unrename']]);
const shown = GBT.overlay([plain(fresh), plain(zizi)], [done]);
assert.deepEqual(plain(shown.map(one => [one.name, one.server, one.transfer?.state || ''])), [['Zuzu', 'Gaia', ''], ['Zizi', 'Kadmos', 'done']]);
// Nor does it wait for a transfer that is another one's
for (const state of ['planned', 'moved']) {
  const all = GBT.overlay([plain(fresh)], [{...plan, state, ended: state === 'moved' ? iso(due + H) : undefined}]);
  assert.deepEqual(plain([all[0].server, all[0].transfer]), ['Gaia', null]);
}
""")

    def test_wrong_ones_are_put_right(self):
        self.run_js(r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), zizi = came(zuzu, 'Zizi', 'Kadmos'), plan = record('Zuzu', 'Gaia', 'Kadmos');
let state = GBT.applyChanges({v: 1, list: [plan]}, GBT.cleanChanges(tell([plan], [zuzu, zizi])), now).state;
const id = plan.id;
assert.deepEqual(plain([state.list[0].state, state.list[0].renamed, state.list[0].guess]), ['done', 'Zizi', true]);
// The game says later that it is another one
const kiki = person('Kiki', 'Kadmos', 4, now, {since: now / 1000, before: false, former: [{name: 'Zuzu', server: 'Gaia', at: now / 1000}]});
let changes = tell(state.list, [zuzu, zizi, kiki]);
assert.deepEqual(told(changes), [['renamed', 'Kiki'], ['done']]);
let next = GBT.applyChanges(state, GBT.cleanChanges(changes), now).state;
assert.deepEqual(plain([next.list[0].state, next.list[0].renamed, next.list[0].guess]), ['done', 'Kiki', null]);
assert.deepEqual(tell(next.list, [zuzu, zizi, kiki]), []);
// Or on another server: then the site's transfer didn't happen like that, and the page waits for it again
changes = tell(state.list, [zuzu, zizi, {...kiki, server: 'Kerub'}]);
assert.deepEqual(told(changes), [['unrename'], ['found', 'Zuzu (Gaia)', 'Kiki (Kerub)']]);
next = GBT.applyChanges(state, GBT.cleanChanges(changes), now).state;
assert.deepEqual(plain(next.list.map(one => [one.to, one.state, one.renamed || ''])), [['Kerub', 'done', 'Kiki'], ['Kadmos', 'moved', '']]);
// What you said by hand stands until you say something else, and a login of its old name on its old server says nothing about it
state = GBT.applyChanges({v: 1, list: [plan]}, GBT.cleanChanges([{id, state: 'renamed', name: 'Zizi', at: now}, {id, state: 'done', at: now}]), now).state;
assert.equal(state.list[0].guess, undefined);
assert.deepEqual(tell(state.list, [{...zuzu, saved: saved(now + H)}, zizi], {now: now + 2 * H}), []);
// It isn't that one: waits again, and isn't taken for it again, whatever the two carry
state = GBT.applyChanges(state, GBT.cleanChanges([{id, state: 'unrename', at: now}]), now).state;
assert.deepEqual(plain([state.list[0].state, state.list[0].renamed, state.list[0].notRenamed]), ['moved', null, ['zizi']]);
assert.deepEqual(tell(state.list, [zuzu, zizi]), []);
// Picked by hand all the same, it is it
state = GBT.applyChanges(state, GBT.cleanChanges([{id, state: 'renamed', name: 'Zizi', at: now}, {id, state: 'done', at: now}]), now).state;
assert.deepEqual(plain([state.list[0].state, state.list[0].renamed, state.list[0].notRenamed]), ['done', 'Zizi', null]);
// A cancelled transfer that the game shows to have happened
const off = {...plan, state: 'cancelled', ended: iso(t0 + H), events: [{at: iso(t0 + H), what: 'cancelled', text: 'Cancelled on the transfer page'}]}, knew = {...zizi, former: [{name: 'Zuzu', server: 'Gaia', at: (due + 5 * H) / 1000}]};
changes = tell([off], [zuzu, knew]);
assert.deepEqual(told(changes), [['done'], ['renamed', 'Zizi']]);
state = GBT.applyChanges({v: 1, list: [off]}, GBT.cleanChanges(changes), now).state;
assert.deepEqual(plain([state.list[0].state, state.list[0].renamed]), ['done', 'Zizi']);
// And taken back, it is cancelled again
assert.equal(GBT.applyChanges(state, GBT.cleanChanges([{id, state: 'unrename', at: now}]), now).state.list[0].state, 'cancelled');
""")

    def test_what_two_sources_say_about_one_transfer_becomes_one_record(self):
        self.run_js(r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), zizi = person('Zizi', 'Kadmos', 1, now - H);
const found = GBT.cleanChanges(tell([], [zuzu, zizi]));
let state = GBT.applyChanges(null, found, now).state;
assert.deepEqual(plain([state.list.length, state.list[0].found, state.list[0].guess, state.list[0].state, state.list[0].name, state.list[0].renamed]), [1, true, true, 'done', 'Zuzu', 'Zizi']);
// Two pages of the same Chrome send it at the same time
assert.equal(GBT.applyChanges(state, found, now).state.list.length, 1);
// Then the site lists the old name as planned: it is still there, so that was another one
const listed = GBT.applyRead(state, {planned: [{name: 'Zuzu', from: 'Gaia', to: 'Kadmos'}], offered: [], listed: [], form: true}, {now: now + H}).state;
assert.deepEqual(plain(listed.list.map(one => [one.state, one.found || false, one.renamed || ''])), [['planned', false, ''], ['stayed', true, '']]);
// A transfer that is done and that a slow page still lists stays done, for two weeks
const done = {v: 1, list: [record('Zuzu', 'Gaia', 'Kadmos', {state: 'done', done: iso(now), ended: iso(now), renamed: 'Zizi'})]}, late = {planned: [{name: 'zuzu', from: 'Gaia', to: 'Kadmos'}], offered: [], listed: [], form: true};
assert.deepEqual(plain(GBT.applyRead(done, late, {now: now + D}).state.list.map(one => one.state)), ['done']);
assert.deepEqual(plain(GBT.applyRead(done, late, {now: now + 15 * D}).state.list.map(one => one.state)), ['planned', 'done']);
// What isn't a name, a server or two different servers is no transfer
for (const wrong of [{name: 'a b'}, {from: 'Kadmos (PvE)'}, {to: ''}, {renamed: '<b>'}, {from: 5}]) assert.equal(GBT.cleanChanges([{state: 'found', name: 'Zuzu', from: 'Gaia', to: 'Kadmos', at: now, ...wrong}]), null);
// Two that were taken for one and aren't stay in the log, or they would be again
const apart = GBT.applyChanges(state, GBT.cleanChanges([{id: state.list[0].id, state: 'unrename', at: now}]), now).state;
assert.equal(GBT.locked(apart.list[0], now + 30 * D), true);
assert.equal(GBT.applyChanges(apart, GBT.cleanChanges([{id: state.list[0].id, state: 'forget', at: now}]), now).state.list.length, 1);
assert.equal(GBT.applyChanges(apart, found, now).state.list.length, 1);
// Connected by hand again
const hand = GBT.applyChanges(apart, GBT.cleanChanges([{...found[0], guess: undefined}]), now).state;
assert.deepEqual(plain(hand.list.map(one => [one.state, one.renamed || '', one.guess || false])), [['done', 'Zizi', false], ['stayed', '', false]]);
assert.deepEqual(tell(hand.list, [zuzu, zizi]), []);
""")

    def test_who_it_could_be_for_one_connected_by_hand(self):
        self.run_js(r"""
const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), plan = record('Zuzu', 'Gaia', 'Kadmos');
const all = [zuzu, {...came(zuzu, 'Half', 'Kadmos'), gold: 7, bag: [...zuzu.bag.slice(0, 7), ...things(50, 5)]}, came(zuzu, 'Whole', 'Kadmos'), came(zuzu, 'Grown', 'Kadmos', now, {classes: [{name: 'Mage', level: 100}]}),
  person('None', 'Kadmos', 3, now), person('Early', 'Kadmos', 1, t0 - D), person('Else', 'Kerub', 1, now), person('Home', 'Gaia', 1, now)];
const list = GBT.likest(all, zuzu, plan);
assert.deepEqual(plain(list.map(one => one.name)), ['Whole', 'Half', 'None', 'Grown']);
assert.deepEqual(plain(list.map(one => one.fits)), [true, true, true, false]);
assert.ok(list[0].like === 1 && list[1].like > 0.5 && list[1].like < 0.8 && list[2].like < 0.4);
// Without a transfer: everyone on any other server that saved later
assert.deepEqual(plain(GBT.likest(all, zuzu).map(one => `${one.name} ${one.server}`)), ['Else Kerub', 'Whole Kadmos', 'Half Kadmos', 'None Kadmos', 'Grown Kadmos']);
// Nothing saved by it at all: only its transfer says where it went
assert.deepEqual(plain(GBT.likest(all.slice(1), null, plan).map(one => one.name)), ['Grown', 'Half', 'None', 'Whole']);
assert.deepEqual(plain(GBT.likest(all, {name: 'Nobody'})), []);
""")

    def test_connecting_and_taking_back_by_hand(self):
        self.run_js(r"""
(async () => {
  const Real = context.Date;
  context.Date = class extends Real { constructor(...values) { if (values.length) super(...values); else super(now); } static now() { return now; } };
  const zuzu = person('Zuzu', 'Gaia', 1, t0 - H), zizi = came(zuzu, 'Zizi', 'Kadmos'), twin = came(zuzu, 'Twin', 'Kadmos'), all = [zuzu, zizi, twin];
  const store = {gbTransfers: {v: 1, list: [record('Zuzu', 'Gaia', 'Kadmos', {state: 'moved', ended: iso(due + H)})]}}, sent = [];
  // The background, as it keeps what a page tells it
  const send = async message => {
    sent.push(message);
    const clean = GBT.cleanChanges(JSON.parse(JSON.stringify(message.changes)));
    assert.ok(clean, JSON.stringify(message));
    store.gbTransfers = plain(GBT.applyChanges(store.gbTransfers, clean, now).state);
    api.stored({gbTransfers: {newValue: store.gbTransfers}});
  };
  const api = GBT.create({storage: {get: async () => store, set: async () => {}}, send});
  await api.load();
  const plan = () => api.records()[0];
  assert.equal(await api.check(all), 0);
  assert.deepEqual(plain(api.likest(all, zuzu, plan()).map(one => one.name)), ['Twin', 'Zizi']);
  await api.connect(zuzu, plan(), api.likest(all, zuzu, plan())[1]);
  assert.deepEqual(plain([plan().state, plan().renamed, plan().guess]), ['done', 'Zizi', null]);
  assert.match(plan().events.at(-2).text, /^It is Zizi on Kadmos: set by hand$/);
  let shown = api.overlay(all.map(plain));
  assert.deepEqual(plain(shown.map(one => [one.name, one.formerName])), [['Zizi', 'Zuzu'], ['Twin', null]]);
  assert.deepEqual(plain(api.gone().map(one => one.name)), ['Zuzu']);
  assert.equal(await api.check(all), 0);
  // Nobody else is offered who is somebody's already
  assert.deepEqual(plain(api.likest(all, zuzu).map(one => one.name)), ['Twin']);
  await api.disconnect(plan().id);
  assert.deepEqual(plain([plan().state, plan().renamed, plan().notRenamed]), ['moved', null, ['zizi']]);
  // Now only the other one is left that it can be
  assert.equal(await api.check(all), 2);
  assert.deepEqual(plain([plan().state, plan().renamed, plan().guess]), ['done', 'Twin', true]);
  await api.disconnect(plan().id);
  assert.equal(await api.check(all), 0);
  // A new name by hand, before it logs in there
  await api.rename(plan().id, 'Newzu');
  assert.deepEqual(plain(api.overlay(all.map(plain)).map(one => [one.name, one.server, one.transfer?.state || ''])), [['Newzu', 'Kadmos', 'moved'], ['Zizi', 'Kadmos', ''], ['Twin', 'Kadmos', '']]);
  assert.equal(api.gone().length, 0);
  // An old copy whose transfer nobody saw: one that the game can have moved
  store.gbTransfers = {v: 1, list: []};
  api.stored({gbTransfers: {newValue: store.gbTransfers}});
  assert.deepEqual([zuzu, {...zuzu, server: ''}, {...zuzu, notSaved: true}, {...zuzu, level: 84, classes: []}].map(one => api.canMove(one)), [true, false, false, false]);
  api.overlay(all);
  await api.connect(zuzu, null, api.likest(all, zuzu)[0]);
  assert.deepEqual(plain([plan().state, plan().name, plan().from, plan().to, plan().renamed, plan().found, plan().guess]), ['done', 'Zuzu', 'Gaia', 'Kadmos', 'Twin', true, null]);
  assert.deepEqual(plain(api.overlay(all).map(one => one.name)), ['Zizi', 'Twin']);
  await api.disconnect(plan().id);
  assert.deepEqual(plain(api.overlay(all).map(one => [one.name, one.server])), [['Zuzu', 'Gaia'], ['Zizi', 'Kadmos'], ['Twin', 'Kadmos']]);
  assert.equal(api.locked(plan()), true);
  assert.ok(sent.every(message => message.type === 'transfers-change'));
})().catch(error => { console.error(error); process.exit(1); });
""")

    def test_made_up_accounts_are_never_mixed_up(self):
        self.run_js(r"""
// Small accounts that do the same things every day: many of them move, and some arrive. Whoever is taken for somebody has to
// be of the same account at least, and nearly all of them are found.
function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function round(seed, {own, seen = true, listed = true, arrived = 1}) {
  const r = rng(seed), int = most => Math.floor(r() * most), all = [], plans = [], truth = new Map();
  let names = 0;
  for (let account = 0; account < 8; account++) {
    const home = ['Gaia', 'Kerub'][int(2)], size = 1 + int(4), missed = int(4), roster = Array.from({length: size}, () => 'Old' + ++names), later = roster.map(() => 'New' + ++names);
    const moves = r() < 0.7, keys = roster.map(name => `${home.toLowerCase()}|${name.toLowerCase()}`);
    roster.forEach((name, k) => {
      const daily = Array.from({length: 15}, (_, item) => ({slot: item, id: String(item), count: item < 8 ? 99 : 40 + item - missed, name: 'Daily', icon: 'x'}));
      const mine = Array.from({length: int(own)}, (_, item) => ({slot: 20 + item, id: String(300 + int(400)), count: 1 + int(60), name: 'Own', icon: 'x'}));
      const was = person(name, home, 0, t0 - int(400) * H, {roster, gold: r() < 0.2 ? 0 : int(3e6), bag: [...daily, ...mine]});
      all.push(was);
      if (!moves) return;
      if (listed) plans.push(record(name, home, 'Kadmos', {account: keys}));
      truth.set(keys[k], {name: later[k], account, here: r() < arrived});
      if (!truth.get(keys[k]).here) return;
      const at = due + H + int(40) * H;
      all.push({...came(was, later[k], 'Kadmos', at, {roster: later, gold: was.gold + (r() < 0.5 ? int(9999) : 0), bag: was.bag.filter(() => r() > 0.1)}), ...(seen ? {} : {since: undefined, before: undefined})});
    });
  }
  const accountOf = new Map([...truth.values()].map(one => [one.name, one.account]));
  const changes = tell(plans, all), names2 = new Map();
  for (const change of changes) {
    if (change.state === 'renamed') { const plan = plans.find(one => one.id === change.id); names2.set(`${plan.from.toLowerCase()}|${plan.name.toLowerCase()}`, change.name); }
    if (change.state === 'found') names2.set(`${change.from.toLowerCase()}|${change.name.toLowerCase()}`, change.renamed);
  }
  let right = 0;
  for (const [key, name] of names2) {
    assert.ok(truth.has(key), `Seed ${seed}: ${key} never left`);
    assert.equal(accountOf.get(name), truth.get(key).account, `Seed ${seed}: ${key} is taken for ${name}`);
    if (truth.get(key).name === name) right++;
  }
  return {right, here: [...truth.values()].filter(one => one.here).length, found: names2.size};
}
const most = (kind, rounds = 25) => { let right = 0, here = 0, found = 0; for (let seed = 1; seed <= rounds; seed++) { const one = round(seed, kind); right += one.right; here += one.here; found += one.found; } assert.ok(here > 50); return {right: right / here, found: found / here}; };
const own = most({own: 20});
assert.ok(own.right > 0.97, JSON.stringify(own));
assert.ok(most({own: 20, arrived: 0.5}).right > 0.9);
// Nearly nothing of their own: which of an account's is which may be open, and nobody is taken for another account's
assert.ok(most({own: 2}).found > 0.6);
most({own: 1, arrived: 0.5});
// Saves of an older Global Bank, and transfers nobody saw
assert.ok(most({own: 20, seen: false}).right > 0.6);
assert.ok(most({own: 20, listed: false, seen: false}).right > 0.5);
most({own: 2, listed: false, seen: false});
""")

    def test_hundreds_are_compared_quickly(self):
        self.run_js(r"""
// Every load of the data asks, so it has to be quick even when 250 wait and 250 are there
const old = [], there = [], plans = [];
for (let k = 0; k < 250; k++) {
  const was = person('Old' + k, 'Gaia', k, t0 - H, {bag: things(k, 120), roster: ['Old' + k]});
  old.push(was);
  plans.push(record('Old' + k, 'Gaia', 'Kadmos'));
  there.push(came(was, 'New' + k, 'Kadmos'));
}
// Outside of this test's own context, where a script runs as in a browser
const quick = (0, eval)(fs.readFileSync(path.join(folder, 'transfers.js'), 'utf8').replace("'use strict';", '') + ';GBTransfers');
const start = process.hrtime.bigint(), changes = quick.evidence(plans, [...old, ...there], {now}), ms = Number(process.hrtime.bigint() - start) / 1e6;
assert.equal(changes.length, 500);
assert.ok(changes.filter(change => change.name).every(change => plans.find(plan => plan.id === change.id).name.slice(3) === change.name.slice(3)));
assert.ok(ms < 4000, `${Math.round(ms)} ms`);
""")


if __name__ == '__main__':
    unittest.main()
