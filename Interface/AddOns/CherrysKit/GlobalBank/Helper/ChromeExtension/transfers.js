'use strict';
// Character transfers. The Runes of Magic site's character transfer page (the Gameforge client's gear icon, then
// Transfer your character) lists the transfers an account has planned. The game carries one out in the next server
// maintenance, which this takes to be on Thursdays, and the characters' own saves show afterwards where they are.
// The background reads the site's page with this; the Global Bank page draws the plates, the log and the moved
// characters with it. Nothing here leaves this PC: the records stay in this extension's own storage, and the Global Bank
// helper's folder gets the transfers themselves (forHelper), so that the game leaves out what isn't at hand as well.
const GBTransfers = (() => {
  const STORE = 'gbTransfers';
  const MAINTENANCE_STORE = 'gbMaintenance';
  // German time: Gameforge's European servers keep it
  const ZONE = 'Europe/Berlin';
  // Thursday at 09:00, until the page is told otherwise
  const MAINTENANCE = {day: 4, hour: 9, minute: 0};
  const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const MAX_RECORDS = 1000;
  const MAX_EVENTS = 12;
  const MAX_ACCOUNT = 60;
  const MAX_NOT_RENAMED = 10;
  const MINUTE = 60000, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
  // What a tab read this recently still tells about what that tab showed before
  const TAB_MEMORY = 30 * MINUTE;
  // A transfer taken for cancelled that the site lists again this soon never was, unless the site's form offered its
  // character again in between: then the player cancelled it and registered it once more
  const UNDO_CANCEL = 14 * DAY;
  // The servers the game lists, so that a server's name on the site's page can be told from a character's
  const SERVERS = ['Aynara', 'Kadmos', 'Kerub', 'Gaia', 'Svidur', 'Ayvenas'];
  const STATES = new Set(['planned', 'cancelled', 'moved', 'done', 'stayed']);
  // The site's account: its RoM account's username and its Gameforge account's e-mail address, as the transfer page
  // and the account page (/user/administration) show them, kept for the characters the same login lists
  const ACCOUNT_STORE = 'gbSiteAccounts';
  const MAX_LINKS = 2000;
  // What the site showed last, and when: a page that lists characters without the account's fields still counts as the
  // same login this soon after, unless it lists a character already kept for another account
  const ACCOUNT_MEMORY = 30 * MINUTE;
  const USER = /^[\p{L}\p{N}_.@-]{2,40}$/u;
  const EMAIL = /^[^\s@<>"'`(),;:]{1,64}@[^\s@<>"'`(),;:]{1,190}\.[^\s@<>"'`(),;:.]{2,24}$/u;
  // The labels in the site's languages, with the value after a colon or in the next piece of text
  const USER_LABEL = /^(?:user\s*name|account\s*name|login\s*name|benutzername|kontoname|nom\s+d['’]utilisateur|identifiant|nombre\s+de\s+usuario|nome\s+utente|nazwa\s+u\u017cytkownika|u\u017eivatelsk\u00e9\s+jm\u00e9no|kullan\u0131c\u0131\s+ad\u0131|\u0438\u043c\u044f\s+\u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044f|\u043b\u043e\u0433\u0438\u043d\s+\u0430\u043a\u043a\u0430\u0443\u043d\u0442\u0430)\s*:?\s*(.*)$/iu;
  const EMAIL_LABEL = /^(?:e-?mail(?:\s*address)?|e-?mail-adresse|adresse\s+(?:e-?mail|\u00e9lectronique)|courriel|correo(?:\s+electr\u00f3nico)?|adres\s+e-?mail|indirizzo\s+e-?mail|e-?posta|\u044d\u043b\.?\s*\u043f\u043e\u0447\u0442\u0430|\u043f\u043e\u0447\u0442\u0430)\s*:?\s*(.*)$/iu;

  const squash = text => String(text ?? '').replace(/\s+/g, ' ').trim();
  const lower = text => String(text ?? '').toLowerCase();
  // "Gaia (PvE)", as the site writes it, and "Gaia", as the game does, are the same server.
  const cleanServer = text => squash(text).replace(/\s*\(.*\)\s*$/, '').trim();
  const keyOf = (name, server) => `${lower(cleanServer(server))}|${lower(name)}`;
  const sameServer = (a, b) => lower(cleanServer(a)) === lower(cleanServer(b));
  const NAME = /^[^\s()<>"'`\\|~;,:#&]{2,32}$/u;
  const SERVER_NAME = /^[^()<>"'`\\|~;:#&]{2,40}$/u;
  const iso = ms => new Date(ms).toISOString();
  const timeOf = text => {
    const ms = Date.parse(text || '');
    return Number.isFinite(ms) ? ms : 0;
  };
  // "2026-11-04 08:12", the PC's own time when the game saved: the helper writes the save file's time like that. Before
  // Global Bank 1.6.16 it followed Windows' region, so a Finnish PC's saves can still say 08.12. For an undated character,
  // whose copy lies in a save file that its namesake on another server wrote later, that is only the latest it can be.
  function savedBy(character) {
    const found = /^(\d{4})-(\d\d)-(\d\d)[ T](\d\d)[:.](\d\d)/.exec(String(character?.saved || ''));
    return found ? new Date(+found[1], found[2] - 1, +found[3], +found[4], +found[5]).getTime() : 0;
  }
  // When it was saved for certain, or 0
  const savedTime = character => (character?.undated ? 0 : savedBy(character));
  // Whether Global Bank first saw it on its server after that: a new character that took the name of one that left
  const isNewThere = (character, at) => character.before !== true && (Number(character.since) || 0) * 1000 > at;

  // The clock. German wall-clock time for a moment, and the moment for a German wall-clock time.
  let zoneFormat = null;
  function zoneParts(ms) {
    zoneFormat = zoneFormat || new Intl.DateTimeFormat('en-US', {timeZone: ZONE, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric',
      hour: 'numeric', minute: 'numeric', second: 'numeric'});
    const parts = {};
    for (const part of zoneFormat.formatToParts(new Date(ms))) parts[part.type] = part.value;
    return {year: +parts.year, month: +parts.month, day: +parts.day, hour: +parts.hour % 24, minute: +parts.minute, second: +parts.second};
  }
  // Minutes German time is ahead of UTC at that moment
  function zoneOffset(ms) {
    const p = zoneParts(ms);
    return Math.round((Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - Math.floor(ms / 1000) * 1000) / MINUTE);
  }
  function zoned(year, month, day, hour, minute) {
    const wall = Date.UTC(year, month - 1, day, hour, minute);
    const first = wall - zoneOffset(wall) * MINUTE;
    return wall - zoneOffset(first) * MINUTE;
  }
  // The weekly maintenance as stored, or Thursday 09:00
  function maintenanceOf(value) {
    const whole = (number, low, high, fallback) => (Number.isInteger(number) && number >= low && number <= high ? number : fallback);
    return {day: whole(value?.day, 0, 6, MAINTENANCE.day), hour: whole(value?.hour, 0, 23, MAINTENANCE.hour), minute: whole(value?.minute, 0, 59, MAINTENANCE.minute)};
  }
  // The first maintenance to start after that moment
  function nextMaintenance(ms, maintenance) {
    const plan = maintenanceOf(maintenance);
    const today = zoneParts(ms);
    for (let add = 0; add <= 8; add++) {
      const date = new Date(Date.UTC(today.year, today.month - 1, today.day + add));
      if (date.getUTCDay() !== plan.day) continue;
      const at = zoned(date.getUTCFullYear(), date.getUTCMonth() + 1, date.getUTCDate(), plan.hour, plan.minute);
      if (at > ms) return at;
    }
    return ms + 7 * DAY;
  }
  // When a planned transfer is due: the first maintenance after the site last listed it, which moves on by a week each
  // time the site still lists it after one
  const dueOf = (record, maintenance) => nextMaintenance(Math.max(timeOf(record.at), timeOf(record.seen)), maintenance);

  // The site's page. A server's name and what follows it in brackets: "Kadmos (PvE)". null when it can't be one.
  function serverName(text) {
    const found = /^([^()]+?)\s*(?:\(\s*([^()]*?)\s*\))?$/.exec(squash(text));
    if (!found) return null;
    const name = found[1].trim();
    return SERVER_NAME.test(name) && name.split(' ').length <= 3 ? {name, tag: found[2] || ''} : null;
  }
  // A server the page names: one the game or the page's own server list has, or a single word with (PvE) or (PvP)
  // after it, as the site writes servers. '' when it isn't one: "to Kadmos (PvE)" in a sentence is no server.
  function serverLabel(text, known) {
    const found = serverName(text);
    if (!found) return '';
    if (known.has(lower(found.name))) return found.name;
    return /^\p{Lu}[\p{L}\p{N}'-]{1,24}$/u.test(found.name) && /^Pv[EP]$/i.test(found.tag) ? found.name : '';
  }
  // A character as it writes one: "Zuuzuuhehtne (Gaia (PvE))". null when it isn't one.
  function characterLabel(text, known) {
    const found = /^([^\s()]+)\s*\(\s*(.+?)\s*\)$/.exec(squash(text));
    if (!found || !NAME.test(found[1]) || !/^\p{L}/u.test(found[1])) return null;
    const server = serverLabel(found[2], known);
    return server ? {name: found[1], server} : null;
  }
  const decorative = text => !/[\p{L}\p{N}]/u.test(text);
  // A label the page split over a few pieces of text: the shortest run that reads as one
  function labelAt(texts, at, read, most) {
    for (let take = 1; take <= most && at + take <= texts.length; take++) {
      const found = read(texts.slice(at, at + take).join(' '));
      if (found) return {found, next: at + take};
    }
    return null;
  }
  // page: {selects: the options of each list on the page, texts: the page's text outside those lists, in order}.
  // planned: the transfers it lists, a character then the server it goes to; offered: the characters its form offers,
  // each on its server; form: whether that form was there.
  function parsePage(page) {
    const lists = (Array.isArray(page?.selects) ? page.selects : []).slice(0, 20).map(options => (Array.isArray(options) ? options : []).slice(0, 400).map(squash));
    const texts = (Array.isArray(page?.texts) ? page.texts : []).slice(0, 4000).map(squash).filter(Boolean);
    const known = new Set(SERVERS.map(lower));
    // The list of servers first: its names tell the characters' list apart
    const share = (options, test) => options.length > 0 && options.filter(test).length >= Math.ceil(options.length * 0.6);
    const serverList = lists.findIndex(options => share(options, text => serverLabel(text, known) && !characterLabel(text, known)));
    // Its servers are servers, even ones of more than a word, once they say PvE or PvP
    if (serverList >= 0) {
      for (const text of lists[serverList]) {
        const found = serverName(text);
        if (found && (serverLabel(text, known) || /^Pv[EP]$/i.test(found.tag))) known.add(lower(found.name));
      }
    }
    const characterList = lists.findIndex((options, index) => index !== serverList && share(options, text => characterLabel(text, known)));
    const offered = [];
    if (characterList >= 0) {
      for (const text of lists[characterList]) {
        const who = characterLabel(text, known);
        if (who) offered.push({name: who.name, server: who.server});
      }
    }
    const planned = [], seen = new Set();
    for (let at = 0; at < texts.length; at++) {
      const who = labelAt(texts, at, text => characterLabel(text, known), 4);
      if (!who) continue;
      let next = who.next;
      while (next < texts.length && next < who.next + 3 && decorative(texts[next])) next++;
      const target = labelAt(texts, next, text => serverLabel(text, known), 3);
      if (!target || sameServer(target.found, who.found.server)) continue;
      const key = `${keyOf(who.found.name, who.found.server)}>${lower(target.found)}`;
      if (!seen.has(key)) {
        seen.add(key);
        planned.push({name: who.found.name, from: who.found.server, to: target.found});
      }
      at = target.next - 1;
    }
    // Characters the page names anywhere else, such as a list on the account page
    const listed = [], named = new Set([...planned.map(item => keyOf(item.name, item.from)), ...offered.map(item => keyOf(item.name, item.server))]);
    for (let at = 0; at < texts.length && listed.length < 400; at++) {
      const who = characterLabel(texts[at], known);
      if (!who || named.has(keyOf(who.name, who.server))) continue;
      named.add(keyOf(who.name, who.server));
      listed.push({name: who.name, server: who.server});
    }
    return {planned, offered, listed, form: characterList >= 0 || serverList >= 0, account: parseAccount(texts, page?.fields)};
  }
  // The login's own fields: {user, email}, each '' when the page doesn't show it, or null when it shows neither.
  // texts: the page's text in order; fields: [{label, value}] of its text boxes. An e-mail address without a label
  // counts when it is the only one on the page, as under the transfer page's My account.
  function parseAccount(texts, fields) {
    const found = {user: '', email: ''};
    const label = text => USER_LABEL.exec(text) || EMAIL_LABEL.exec(text);
    const take = (kind, value) => {
      const text = squash(value).replace(/^[:\s]+/, '').slice(0, 200);
      if (found[kind] || !text || label(text)) return;
      if (kind === 'user' && USER.test(text) && !EMAIL.test(text)) found.user = text;
      if (kind === 'email' && EMAIL.test(text)) found.email = text.toLowerCase();
    };
    const list = (Array.isArray(texts) ? texts : []).map(squash).filter(Boolean);
    for (let at = 0; at < list.length; at++) {
      for (const [kind, pattern] of [['user', USER_LABEL], ['email', EMAIL_LABEL]]) {
        const hit = pattern.exec(list[at]);
        if (!hit || list[at].length > 60) continue;
        if (hit[1]) { take(kind, hit[1]); continue; }
        let next = at + 1;
        while (next < list.length && next < at + 3 && decorative(list[next])) next++;
        if (next < list.length) take(kind, list[next]);
      }
    }
    for (const field of (Array.isArray(fields) ? fields : []).slice(0, 40)) {
      const name = squash(field?.label).slice(0, 60);
      if (USER_LABEL.test(name)) take('user', field?.value);
      else if (EMAIL_LABEL.test(name)) take('email', field?.value);
    }
    if (!found.email) {
      const loose = new Set([...list, ...(Array.isArray(fields) ? fields : []).slice(0, 40).map(field => squash(field?.value))].filter(text => EMAIL.test(text)).map(lower));
      if (loose.size === 1) found.email = [...loose][0];
    }
    return found.user || found.email ? found : null;
  }
  const cleanAccount = account => {
    const user = squash(account?.user), email = lower(squash(account?.email));
    const clean = {user: USER.test(user) && !EMAIL.test(user) ? user : '', email: EMAIL.test(email) ? email : ''};
    return clean.user || clean.email ? clean : null;
  };
  // A read from the site's page, as the background gets it, checked again; null when it isn't one
  function cleanRead(message) {
    if (!Array.isArray(message?.planned) || !Array.isArray(message?.offered) || message.planned.length > 40 || message.offered.length > 400) return null;
    if (message.listed !== undefined && (!Array.isArray(message.listed) || message.listed.length > 400)) return null;
    const read = {planned: [], offered: [], listed: [], form: message.form === true, account: cleanAccount(message.account)};
    for (const item of message.planned) {
      const name = String(item?.name ?? ''), from = cleanServer(item?.from), to = cleanServer(item?.to);
      if (NAME.test(name) && SERVER_NAME.test(from) && SERVER_NAME.test(to) && !sameServer(from, to)) read.planned.push({name, from, to});
    }
    for (const item of message.offered) {
      const name = String(item?.name ?? ''), server = cleanServer(item?.server);
      if (NAME.test(name) && SERVER_NAME.test(server)) read.offered.push({name, server});
    }
    for (const item of message.listed || []) {
      const name = String(item?.name ?? ''), server = cleanServer(item?.server);
      if (NAME.test(name) && SERVER_NAME.test(server)) read.listed.push({name, server});
    }
    return read;
  }

  // The records. Each: {id, name, from, to, state, at: registered, or first found planned; seen: last listed as planned;
  // here: seen being registered in this Chrome; ended: when it stopped being planned; offered: when the site's form
  // offered its character again after that; done: when it logged in on its new server; account: the characters the site
  // listed with it, server|name; events: [{at, what, text}]}.
  // States: planned, cancelled, moved (gone from its old server: a login on the new one confirms it), done, stayed (still
  // on its old server after the maintenance).
  // renamed: the name it has on its new server, when the transfer renamed it; notRenamed: names you said it doesn't
  // have there, so they aren't taken for it again. guess: who it is there was told by comparing, not by you or the game;
  // found: nobody saw it being registered, so the site never listed it.
  function validRecord(record) {
    return !!record && typeof record.id === 'string' && /^[a-z0-9]{6,24}$/.test(record.id) && NAME.test(String(record.name)) && SERVER_NAME.test(String(record.from))
      && SERVER_NAME.test(String(record.to)) && STATES.has(record.state) && timeOf(record.at) > 0;
  }
  function load(stored) {
    const list = Array.isArray(stored?.list) ? stored.list.filter(validRecord).map(record => JSON.parse(JSON.stringify(record))) : [];
    for (const record of list) {
      record.events = Array.isArray(record.events) ? record.events.filter(item => item && typeof item.text === 'string' && timeOf(item.at)) : [];
      record.account = Array.isArray(record.account) ? record.account.filter(key => typeof key === 'string').slice(0, MAX_ACCOUNT) : [];
      if (record.renamed !== undefined && !(typeof record.renamed === 'string' && NAME.test(record.renamed) && lower(record.renamed) !== lower(record.name))) delete record.renamed;
      if (record.notRenamed !== undefined) {
        record.notRenamed = Array.isArray(record.notRenamed) ? record.notRenamed.filter(item => typeof item === 'string' && NAME.test(item)).map(lower).slice(-MAX_NOT_RENAMED) : [];
        if (!record.notRenamed.length) delete record.notRenamed;
      }
      for (const mark of ['guess', 'found']) if (record[mark] !== true) delete record[mark];
    }
    return {v: 1, list};
  }
  function newId() {
    const bytes = new Uint8Array(8);
    crypto.getRandomValues(bytes);
    return Array.from(bytes, value => (value % 36).toString(36)).join('') + Date.now().toString(36).slice(-4);
  }
  function note(record, at, what, text) {
    record.events.push({at: iso(at), what, text: String(text).slice(0, 200)});
    // The first, how it began, and the newest
    if (record.events.length > MAX_EVENTS) record.events.splice(1, record.events.length - MAX_EVENTS);
  }
  function end(record, state, at, text) {
    record.state = state;
    record.ended = iso(at);
    note(record, at, state, text);
  }
  const listed = (list, record) => list.some(item => keyOf(item.name, item.from) === keyOf(record.name, record.from) && sameServer(item.to, record.to));
  function trim(list) {
    // Planned and moved ones stay; the oldest finished ones go first
    while (list.length > MAX_RECORDS) {
      let oldest = -1;
      list.forEach((record, index) => {
        if (record.state === 'planned' || record.state === 'moved') return;
        if (oldest < 0 || timeOf(record.at) < timeOf(list[oldest].at)) oldest = index;
      });
      list.splice(oldest < 0 ? list.length - 1 : oldest, 1);
    }
  }
  // What one read of the site's page changes. now: when; previous: what the same tab showed last, within half an hour,
  // or null. Returns {state, changed, added, ended}: the new records, whether anything changed, and what to tell the
  // player on the site.
  function applyRead(stored, read, {now = Date.now(), previous = null, maintenance = null} = {}) {
    const state = load(stored);
    const before = JSON.stringify(state);
    const records = state.list;
    const added = [], ended = [];
    const account = [...read.planned.map(item => keyOf(item.name, item.from)), ...read.offered.map(item => keyOf(item.name, item.server))];
    const accountKeys = new Set(account);
    const earlier = previous && now - (Number(previous.at) || 0) < TAB_MEMORY && Array.isArray(previous.planned) ? previous.planned : null;
    for (const item of read.planned) {
      let record = records.find(other => other.state === 'planned' && keyOf(other.name, other.from) === keyOf(item.name, item.from));
      // Registered again, for another server: the first one was cancelled
      if (record && !sameServer(record.to, item.to)) {
        end(record, 'cancelled', now, `Registered again, for ${item.to}`);
        ended.push(record);
        record = null;
      }
      const same = other => keyOf(other.name, other.from) === keyOf(item.name, item.from) && sameServer(other.to, item.to);
      // It has arrived, so the page is only late; one that nobody saw being registered was taken for another one
      const arrived = records.find(other => other.state === 'done' && same(other) && now - timeOf(other.done) < UNDO_CANCEL);
      if (arrived && !arrived.found) continue;
      if (arrived) unrename(arrived, now, `Planned on the transfer page, so it is still on ${item.from}`);
      // Listed again soon after it seemed to end, with no chance to register it in between: it never ended
      const finished = records.find(other => ['cancelled', 'stayed', 'moved'].includes(other.state) && !other.found && same(other));
      if (!record && finished && !timeOf(finished.offered) && now - timeOf(finished.ended) < UNDO_CANCEL && now - timeOf(finished.ended) >= 0) {
        record = finished;
        record.state = 'planned';
        delete record.ended;
        note(record, now, 'planned', 'Listed as planned on the transfer page again');
      }
      if (!record) {
        const here = !!earlier && !listed(earlier, item);
        record = {id: newId(), name: item.name, from: item.from, to: item.to, state: 'planned', at: iso(now), seen: iso(now), here, account: [], events: []};
        note(record, now, 'registered', `${here ? 'Registered' : 'Found planned'}${finished ? ' again' : ''} on the transfer page`);
        records.unshift(record);
        added.push(record);
      } else if (timeOf(record.seen) && dueOf(record, maintenance) <= now) {
        note(record, now, 'waiting', 'Still planned on the transfer page after the maintenance it was due in');
      }
      record.seen = iso(now);
      record.account = [...new Set([...record.account, ...account])].slice(0, MAX_ACCOUNT);
    }
    // Planned ones this page no longer lists, where it speaks for their account: it offers the character, the same tab
    // listed it just before, or the page lists others from the same account
    for (const record of records) {
      if (record.state !== 'planned' || listed(read.planned, record)) continue;
      const onFrom = read.offered.some(item => keyOf(item.name, item.server) === keyOf(record.name, record.from));
      const onTo = read.offered.some(item => keyOf(item.name, item.server) === keyOf(record.name, record.to));
      const sameTab = !!earlier && listed(earlier, record);
      const sameAccount = record.account.some(key => accountKeys.has(key));
      if (!onFrom && !onTo && !sameTab && !sameAccount) continue;
      const before = now < dueOf(record, maintenance);
      if (onTo) end(record, 'moved', now, `The transfer page lists it on ${record.to}`);
      else if (onFrom && !before) end(record, 'stayed', now, `Still on ${record.from} after the maintenance: the transfer page offers it again`);
      else if (before) end(record, 'cancelled', now, sameTab ? 'Cancelled on the transfer page' : 'No longer planned on the transfer page');
      else end(record, 'moved', now, 'No longer planned on the transfer page after the maintenance');
      ended.push(record);
    }
    // A cancelled or stayed one whose character the form offers again: listed as planned from now on, it is a new
    // registration, not this one coming back
    for (const record of records) {
      if ((record.state === 'cancelled' || record.state === 'stayed') && !record.offered
        && read.offered.some(item => keyOf(item.name, item.server) === keyOf(record.name, record.from))) record.offered = iso(now);
    }
    trim(records);
    return {state, changed: JSON.stringify(state) !== before, added, ended};
  }

  // The site's account, kept for its characters: {v: 1, chars: {'server|name': {user, email, at}}}
  function loadAccounts(stored) {
    const chars = Object.create(null);
    const kept = stored && typeof stored.chars === 'object' && stored.chars ? stored.chars : {};
    for (const [key, entry] of Object.entries(kept)) {
      const clean = cleanAccount(entry);
      if (/^[^|]{0,40}\|[^|]{2,32}$/.test(key) && clean && timeOf(entry.at)) chars[key] = {user: clean.user, email: clean.email, at: entry.at};
    }
    return {v: 1, chars};
  }
  // What one read of the site's account or transfer page links. recent: what the site showed last, {at, user, email},
  // from the background's session storage, or null. Returns {state, changed, recent: to keep for the next read,
  // linked: {user, email, count} or null, conflict: characters kept for another account, when nothing was linked}.
  function applyAccount(stored, read, {now = Date.now(), recent = null} = {}) {
    const state = loadAccounts(stored);
    const before = JSON.stringify(state);
    const fresh = recent && now - timeOf(recent.at) < ACCOUNT_MEMORY && now >= timeOf(recent.at) ? cleanAccount(recent) : null;
    let account = read.account ? {...read.account} : null;
    // One field shown, the other the same login showed a moment ago
    if (account && fresh && ((account.user && lower(account.user) === lower(fresh.user)) || (account.email && account.email === fresh.email))) {
      account.user = account.user || fresh.user;
      account.email = account.email || fresh.email;
    }
    const shown = !!account;
    account = account || fresh;
    const nextRecent = read.account ? {at: iso(now), ...account} : recent && fresh ? recent : null;
    const keys = [...new Set([...read.planned.map(item => keyOf(item.name, item.from)), ...read.offered.map(item => keyOf(item.name, item.server)),
      ...(read.listed || []).map(item => keyOf(item.name, item.server))])];
    if (!account || !keys.length) return {state, changed: false, recent: nextRecent, linked: null, conflict: 0};
    const other = entry => !!entry && ((account.user && entry.user && lower(entry.user) !== lower(account.user)) || (account.email && entry.email && entry.email !== account.email));
    // Remembered, not shown: a character kept for another account says that the site's login changed since
    const conflict = keys.filter(key => other(state.chars[key])).length;
    if (!shown && conflict) return {state, changed: false, recent: nextRecent, linked: null, conflict};
    let count = 0;
    for (const key of keys) {
      const old = state.chars[key];
      const same = old && !other(old);
      const entry = {user: account.user || (same ? old.user : ''), email: account.email || (same ? old.email : ''), at: iso(now)};
      const differs = !old || old.user !== entry.user || old.email !== entry.email;
      if (differs) count++;
      // The same link seen again within the hour isn't worth a write
      if (differs || now - timeOf(old.at) >= HOUR) state.chars[key] = entry;
    }
    const all = Object.keys(state.chars);
    if (all.length > MAX_LINKS) {
      all.sort((a, b) => timeOf(state.chars[a].at) - timeOf(state.chars[b].at));
      for (const key of all.slice(0, all.length - MAX_LINKS)) delete state.chars[key];
    }
    // Only when the link is new or different: a page read again doesn't count as news
    const changed = JSON.stringify(state) !== before;
    return {state, changed, recent: nextRecent, linked: count ? {user: account.user, email: account.email, count} : null, conflict: 0};
  }

  // A maintenance can start late or run long: a save this long after the start it was due in is surely after it
  const AFTER_MAINTENANCE = 3 * HOUR;
  // What the helper is told: the transfers that are planned or happened, in seconds since 1970, and nothing of the account.
  // due: the maintenance it is in; back: a save of its old copy after that is a login on its old server, so it didn't go;
  // not: names you said it doesn't have there.
  function forHelper(stored, maintenance = null) {
    const seconds = ms => Math.floor(ms / 1000);
    return load(stored).list.filter(record => ['planned', 'moved', 'done'].includes(record.state) || record.notRenamed).map(record => {
      const due = dueOf(record, maintenance);
      return {name: record.name, from: record.from, to: record.to, state: record.state, at: seconds(timeOf(record.at)), due: seconds(due), back: seconds(due + AFTER_MAINTENANCE),
        ended: seconds(timeOf(record.ended)), done: seconds(timeOf(record.done)), renamed: record.renamed || '', not: record.notRenamed || []};
    });
  }
  // A short name for one version of that list: the helper's folder says which one it has, and gets only another one
  function stampOf(list) {
    const text = JSON.stringify(list);
    let a = 0xdeadbeef, b = 0x41c6ce57;
    for (let at = 0; at < text.length; at++) {
      a = Math.imul(a ^ text.charCodeAt(at), 2654435761);
      b = Math.imul(b ^ text.charCodeAt(at), 1597334677);
    }
    return [a >>> 0, b >>> 0, text.length].map(part => part.toString(36)).join('-');
  }
  // ---- Who is who ----
  // The game moves no one below this level
  const TRANSFER_LEVEL = 85;
  // How much of what an old copy carried (0 to 1) the one on the new server has to have. Of a transfer the site listed: this much
  // (kept), at least that weight of it without the classes (things), and not too little beside all that either has (both); or
  // less (few) with enough that hardly anybody else of yours has (own). site, mate, name, fresh and near: what it counts that the
  // site showed both on one RoM account, that its account's login screen lists it, that it has the same name, that Global Bank
  // saw that name there for the first time, and that its name is nearly the same, which never decides alone. Others that come as
  // near as that (lead) have to be told apart by what only one of the two has (apart: its weight, and how often that of the other).
  // unseen: for characters nobody saw being registered for a transfer. step and unsure: see proof. gold: how much less or more
  // gold still counts for something.
  const LIKE = {kept: 0.6, things: 3, both: 0.3, few: 0.2, own: 3, site: 0.5, mate: 0.2, name: 0.3, fresh: 0.2, near: 0.09, lead: 0.1, apart: 3, step: 0.15, unsure: 0.1, gold: 0.05,
    unseen: {look: 0.5, kept: 0.8, weight: 15}};
  // What the same gold weighs, among things that weigh 1
  const GOLD = 3;
  // A thing says who somebody is as long as no more than this many have it. With fewer than CROWD others it can't be told
  // whether what nobody else has is anything special
  const RARE = 8, CROWD = 10;
  // Who it was before its transfers, when the game knew it again by what it carries (Global Bank's F record), the newest first:
  // [{name, server, key, at: milliseconds, 0 when the game couldn't tell}]
  const formersOf = character => (Array.isArray(character.former) ? character.former.slice(0, 10) : [])
    .map(was => ({name: String(was?.name ?? ''), server: cleanServer(was?.server), at: (Number(was?.at) || 0) * 1000}))
    .filter(was => NAME.test(was.name) && SERVER_NAME.test(was.server)).map(was => ({...was, key: keyOf(was.name, was.server)}));
  // The characters as they saved themselves, not as the page shows them: {character, name, server, key, saved: when, 0 when it
  // isn't certain, by: the latest it can be, roster, since: when Global Bank first saw it on that server, 0 when it doesn't say,
  // before: it was there before that already, known: the game says where it came from}
  function savesOf(characters) {
    const all = [], links = [], byName = new Map(), byKey = new Map(), byServer = new Map(), linksOf = new Map();
    const put = (map, key, save) => { if (map.has(key)) map.get(key).push(save); else map.set(key, [save]); };
    for (const character of characters || []) {
      if (character.notSaved) continue;
      const from = character.origin || character, formers = formersOf(character);
      // The name it saved: a transfer's new name shown on its old copy is the page's
      const name = String(character.origin?.name ?? character.base ?? character.name ?? '');
      const server = cleanServer(from.server);
      const save = {character, name, server, key: keyOf(name, server), saved: savedTime(character), by: savedBy(character), roster: new Set((from.roster || []).map(lower)),
        since: (Number(character.since) || 0) * 1000, before: character.before === true, known: formers.length > 0};
      all.push(save);
      put(byName, lower(name), save);
      put(byServer, lower(server), save);
      if (!byKey.has(save.key)) byKey.set(save.key, save);
      // Each of its transfers, as the game says: {was: who went, name, server, key: who that is there, at, saved}
      let who = save;
      for (const was of formers) {
        const at = was.at || who.saved;
        const link = {was, name: who.name, server: who.server, key: who.key, at, saved: who === save ? save.saved : at};
        links.push(link);
        put(linksOf, was.key, link);
        who = {...was, saved: at};
      }
    }
    return {
      all, links, get: key => byKey.get(key) || null, on: server => byServer.get(lower(cleanServer(server))) || [], linksOf: key => linksOf.get(key) || [],
      // The copy an old server has. One saved before servers were recorded is known by its daily reward's server, or by its name alone.
      old(name, server) {
        const found = byKey.get(keyOf(name, server));
        if (found) return found;
        const loose = (byName.get(lower(name)) || []).filter(save => !save.server);
        const reward = save => cleanServer(save.character.dailyLogin?.server);
        return loose.find(save => reward(save) && sameServer(reward(save), server)) || (loose.length === 1 && !reward(loose[0]) ? loose[0] : null);
      },
    };
  }
  // Each class and its level, and the highest of them
  function levelsOf(character) {
    const levels = new Map();
    for (const item of character.classes || []) if (item?.name) levels.set(lower(item.name), Number(item.level) || 0);
    if (!levels.size && character.class) levels.set(lower(character.class), Number(character.level) || 0);
    return levels;
  }
  const topLevel = character => Math.max(Number(character.level) || 0, ...levelsOf(character).values());
  // Nobody unlearns a class or loses a level
  function hasGrown(old, character) {
    const then = levelsOf(old), levels = levelsOf(character);
    return !then.size || !levels.size || [...then].every(([name, level]) => (levels.get(name) || 0) >= level);
  }
  // A number that two characters hardly have by chance: more than a few, no round one, and no full stack
  const odd = number => number > 5 && number % 5 !== 0 && number % 100 !== 99;
  // What tells a character from others, as the game compares them too (GB.Recognise in GlobalBank.lua): each stack it holds,
  // wherever that lies, what it wears, its points, its gold and its classes. Rubies don't move along, and diamonds belong
  // to the account. add(fact, weight, telling: what it is an amount of, when it says who it is as long as few others have it, or
  // '', isClass). Only amounts do: the same gear, runes and plus and all, can come out of the same package.
  function eachFact(character, bank, add) {
    const gold = Number(character.gold) || 0;
    if (gold > 0) add(`G~${gold}`, GOLD, gold >= 1000 && odd(gold) ? 'G' : '');
    for (const place of bank ? ['bag', 'bank'] : ['bag']) {
      for (const item of character[place] || []) {
        const gear = item.gear, stats = (gear ? gear.stats : item.stats) || [], runes = gear?.runes || [];
        add(`I~${item.count}~${item.id}~${gear ? `${gear.plus}~${gear.tier}~${gear.freeSlots}~` : ''}${stats.join(';')}~${runes.join(';')}`, 1, odd(item.count) ? `I~${item.id}` : '');
      }
    }
    for (const item of character.equip || []) add(`E~${item.where}~${item.name}`, 1, '');
    for (const money of character.currencies || []) if (money.key !== 'account' && money.key !== 'bonus') add(`M~${money.key}~${money.amount}`, 1, odd(money.amount) ? `M~${money.key}` : '');
    for (const [name, level] of levelsOf(character)) add(`C~${name}~${level}`, 2, '', true);
  }
  // How much it has of each item and currency, all its stacks together
  function amountsOf(character) {
    const amounts = new Map();
    for (const place of ['bag', 'bank']) for (const item of character[place] || []) amounts.set(`I~${item.id}`, (amounts.get(`I~${item.id}`) || 0) + item.count);
    for (const money of character.currencies || []) amounts.set(`M~${money.key}`, money.amount);
    return amounts;
  }
  // Compares saves with each other. What it works out is kept for as long as it is, one look at all of them: each fact has a
  // number, and each save the numbers of its facts (ids), how often it has each of those (counts), and the same by number (has).
  function comparer(all) {
    const numbers = new Map(), weights = [], telling = [], classes = [], kept = [new Map(), new Map()];
    const look = (save, bank = true) => {
      const cache = kept[bank ? 1 : 0];
      if (cache.has(save)) return cache.get(save);
      const facts = new Map();
      eachFact(save.character, bank, (fact, weight, tells = '', isClass = false) => {
        let number = numbers.get(fact);
        if (number === undefined) {
          numbers.set(fact, number = numbers.size);
          weights.push(weight);
          telling.push(tells);
          classes.push(isClass);
        }
        facts.set(number, (facts.get(number) || 0) + 1);
      });
      const ids = Int32Array.from(facts.keys()), counts = Int32Array.from(facts.values()), has = new Uint16Array(numbers.size);
      let sum = 0, things = 0;
      ids.forEach((number, at) => {
        has[number] = counts[at];
        sum += weights[number] * counts[at];
        if (!classes[number]) things += weights[number] * counts[at];
      });
      const made = {ids, counts, has, sum, things};
      cache.set(save, made);
      return made;
    };
    // A bank that was never seen can't be compared
    const seen = (...saves) => saves.every(save => save.character.bankSeen !== false);
    // save -> save -> how much only the two have in common: the weight of each thing nobody else has, less the more others have it
    let rare = null;
    const who = [];
    function pairs() {
      if (rare) return rare;
      for (const save of all) for (const number of look(save).ids) if (telling[number]) (who[number] = who[number] || []).push(save);
      rare = new Map();
      who.forEach((have, number) => {
        if (have.length < 2 || have.length > RARE) return;
        for (const one of have) {
          if (!rare.has(one)) rare.set(one, new Map());
          const mine = rare.get(one);
          for (const other of have) if (other !== one) mine.set(other, (mine.get(other) || 0) + weights[number] / (have.length - 1));
        }
      });
      return rare;
    }
    const amounts = new Map();
    const amountsHere = save => { if (!amounts.has(save)) amounts.set(save, amountsOf(save.character)); return amounts.get(save); };
    // Whether two things come together, as what every day's quests give does: who has more of the one than this save has more of
    // the other too, by the same proportion, or has as many of both. null when too few others have both to tell.
    function inStep(one, other, save, without) {
      const mine = amountsHere(save), ways = new Map();
      let have = 0, most = 0;
      for (const third of all) {
        if (third === save || third === without) continue;
        const theirs = amountsHere(third), a = theirs.get(one), b = theirs.get(other);
        if (a === undefined || b === undefined) continue;
        have++;
        const x = a - mine.get(one), y = b - mine.get(other);
        if (!x && !y) return true;
        if (!x || !y) continue;
        ways.set(x / y, (ways.get(x / y) || 0) + 1);
        most = Math.max(most, ways.get(x / y));
      }
      return (most >= 2 && most >= have * LIKE.step) || (have < 3 && all.length - 2 < CROWD ? null : false);
    }
    return {
      // Whether it has enough to be told by, classes aside
      enough: save => look(save).things >= LIKE.things,
      // Whether what the two have in common and hardly anybody else has is enough to say that they are one (own). Two that did
      // their dailies as many days have all of it alike, which is one thing in common and not ten: so nothing counts that comes
      // together with something that did already, and only a little what can't be told (unsure)
      proof(old, save) {
        if (!((pairs().get(old)?.get(save) || 0) >= LIKE.own)) return false;
        const mine = look(old), theirs = look(save), counted = [];
        let sum = 0;
        for (let at = 0; at < mine.ids.length; at++) {
          const number = mine.ids[at], what = telling[number];
          if (!what || !theirs.has[number] || who[number].length > RARE) continue;
          const steps = what === 'G' ? [] : counted.map(other => inStep(what, other, old, save));
          if (steps.includes(true)) continue;
          sum += weights[number] / (who[number].length - 1) * (steps.includes(null) ? LIKE.unsure : 1);
          if (sum >= LIKE.own) return true;
          if (what !== 'G') counted.push(what);
        }
        return false;
      },
      // {kept: how much of what old has is there too, both: of what either has, weight, things: that without the classes}
      alike(old, save) {
        const bank = seen(old, save), mine = look(old, bank), theirs = look(save, bank);
        // Nearly as much gold counts nearly as much as the same
        const gold = [old, save].map(one => Number(one.character.gold) || 0), other = Math.abs(gold[0] - gold[1]) / Math.max(...gold, 1);
        let things = other && Math.min(...gold) > 0 ? GOLD * Math.max(0, 1 - other / LIKE.gold) : 0, weight = things;
        for (let at = 0; at < mine.ids.length; at++) {
          // None of a fact that got its number after that save was looked at
          const number = mine.ids[at], same = Math.min(mine.counts[at], theirs.has[number] || 0) * weights[number];
          weight += same;
          if (!classes[number]) things += same;
        }
        return {kept: mine.sum ? weight / mine.sum : 0, both: weight / Math.max(mine.sum, theirs.sum, 1), weight, things};
      },
      own: (old, save) => pairs().get(old)?.get(save) || 0,
      pairs,
      // Of two that could both be this one: whether the first has enough of it that the second hasn't, and hardly the reverse
      apart(one, first, second) {
        const bank = seen(one, first, second), mine = look(one, bank), a = look(first, bank).has, b = look(second, bank).has;
        let more = 0, less = 0;
        for (let at = 0; at < mine.ids.length; at++) {
          const number = mine.ids[at], count = mine.counts[at];
          const differ = (Math.min(count, a[number] || 0) - Math.min(count, b[number] || 0)) * weights[number];
          if (differ > 0) more += differ;
          else less -= differ;
        }
        return more >= LIKE.apart && less * LIKE.apart <= more;
      },
    };
  }
  // How much of two names is the same, 0 to 1: a taken name often only gets a letter more, or another one
  function nameLikeness(one, other) {
    const a = lower(one), b = lower(other), most = Math.max(a.length, b.length), least = Math.min(a.length, b.length);
    if (a.includes(b) || b.includes(a)) return least / most;
    let start = 0, end = 0;
    while (start < least && a[start] === b[start]) start++;
    while (end < least - start && a[a.length - 1 - end] === b[b.length - 1 - end]) end++;
    return (start + end) / most;
  }
  // Pairs by what they have on one side: 'record', 'old' or 'save'
  const grouped = (pairs, side) => {
    const groups = new Map();
    for (const pair of pairs) if (groups.has(pair[side])) groups.get(pair[side]).push(pair); else groups.set(pair[side], [pair]);
    return groups;
  };
  // The pair that comes before all others of its group, which have one old copy (by: 'old', what: 'save') or one save in common
  // (the other way round); null when another is too near to tell
  function foremost(group, by, what, compare) {
    const best = group.reduce((a, b) => (b.total > a.total ? b : a));
    return group.every(pair => pair === best || pair.total <= best.total - LIKE.lead || (best.old && pair.old && compare.apart(best[by], best[what], pair[what]))) ? best : null;
  }
  const percent = like => `${Math.round(like.kept * 100)}%`;
  const isOver = record => record.state === 'cancelled' || record.state === 'stayed';
  const rejects = (record, name) => (record.notRenamed || []).includes(lower(name));
  // When it can have moved at the earliest: the maintenance it was due in, or sooner when it was seen to be gone sooner
  const startOf = (record, maintenance) => Math.min(dueOf(record, maintenance), (record.state === 'moved' && timeOf(record.ended)) || Infinity);
  // Its old copy, out of whoever has its name on its old server: not one that came there after it had left
  const notNew = (character, record, maintenance) => (character && !isNewThere(character, Math.min(startOf(record, maintenance), timeOf(record.done) || Infinity)) ? character : null);
  // Whether a save can be the one that this transfer brought to its server: 'new' when Global Bank first saw it there after the
  // transfer was registered, 'maybe' when nothing says since when it is there, and '' when it can't. Names are one to a server,
  // so a character that was there already keeps its name, and the one that comes gets another.
  function arrival(record, old, save, start) {
    const at = timeOf(record.at);
    // One that the game knew again is another's, or this one's and needs no comparing
    if (save.known || !sameServer(save.server, record.to) || !(save.saved > at) || !NAME.test(save.name) || rejects(record, save.name)) return '';
    // It was there already: the site listed it with this one, or its old name still logged in on the old server
    if ((record.account || []).includes(save.key) || (old && save.since && old.saved > save.since + MINUTE)) return '';
    const level = topLevel(save.character);
    if ((level && level < TRANSFER_LEVEL) || (old && !hasGrown(old.character, save.character))) return '';
    if (save.since && !save.before) return save.since > at ? 'new' : '';
    return save.saved > start && !(save.since && save.since <= start) ? 'maybe' : '';
  }
  // What the characters' saves show, as changes for the background to keep: [{id, state, at, text, name}], and for a transfer
  // that nobody saw being registered {state: 'found', name, from, to, renamed, at, text}. guess: told by comparing, so the
  // game's own word, or a login under its old name, comes before it.
  // characters: as the page loaded them, so each one's own server and login screen list. siteOf(key): what the site
  // showed for 'server|name', {user, email}, or null. maybe: gets the pairs that look the same and leave some doubt,
  // {name, from, to, renamed, like: 0 to 1}, for you to say.
  function evidence(records, characters, {now = Date.now(), maintenance = null, siteOf = null, maybe = null} = {}) {
    const saves = savesOf(characters), compare = comparer(saves.all), list = records || [];
    const changes = [], open = [], byOld = new Map(), taken = new Set(), settled = new Set(), apart = new Set();
    // Two that aren't the same, whichever of them saved later
    const keepApart = (record, name) => {
      const pair = [keyOf(record.name, record.from), keyOf(name, record.to)];
      apart.add(pair.join('>')).add(pair.reverse().join('>'));
    };
    for (const record of list) {
      const key = keyOf(record.name, record.from);
      for (const name of record.notRenamed || []) keepApart(record, name);
      if (!byOld.has(key)) byOld.set(key, []);
      byOld.get(key).push(record);
      // Names that transfers already account for, on the server they went to
      if (record.state === 'done' || (record.renamed && !isOver(record))) taken.add(keyOf(record.renamed || record.name, record.to));
    }
    const recent = save => save.saved <= now + DAY;
    // A transfer to that server that accounts for it, or one that you said it wasn't
    const spoken = (name, from, to) => (byOld.get(keyOf(name, from)) || []).some(record => sameServer(record.to, to.server) && (!isOver(record) || rejects(record, to.name)));
    // It arrived, as that save. why: what says that it has that name now
    const arrivedAs = (record, save, why, guess = false) => {
      const mark = guess ? {guess: true} : {}, renamed = lower(save.name) !== lower(record.renamed || record.name), at = save.at || save.saved;
      const said = renamed ? [{id: record.id, state: 'renamed', name: save.name, at, text: why, ...mark}] : [];
      said.push({id: record.id, state: 'done', at, text: record.state === 'done' ? why
        : `Logged in on ${record.to}${lower(save.name) !== lower(record.name) ? ` as ${save.name}` : ''}: transfer confirmed`, ...mark});
      // One that is over gets no new name: first it turns out to have happened after all
      changes.push(...(isOver(record) ? said.reverse() : said));
      taken.add(save.key);
      settled.add(keyOf(record.name, record.from));
    };
    for (const record of list) {
      const since = timeOf(record.at), name = lower(record.name), key = keyOf(record.name, record.from), over = isOver(record);
      const there = saves.old(record.name, record.from), old = there && notNew(there.character, record, maintenance) ? there : null;
      // The same character on its old server, as far as its level tells
      const again = old && recent(old) && !(topLevel(old.character) && topLevel(old.character) < TRANSFER_LEVEL) ? old : null;
      const known = saves.linksOf(key).find(link => sameServer(link.server, record.to) && link.at > since && recent(link) && !rejects(record, link.name));
      const gameSays = known ? `The game knew it again on ${record.to} by what it carries: it is ${known.name} there` : '';
      // It went to another server than the site said
      const elsewhere = known ? null : saves.linksOf(key).find(link => !sameServer(link.server, record.to) && link.at > since && !spoken(record.name, record.from, link));
      const where = elsewhere ? `It is on ${elsewhere.server}${lower(elsewhere.name) !== name ? ` as ${elsewhere.name}` : ''}, not on ${record.to}` : '';
      if (record.state === 'done') {
        const undo = (at, text) => {
          changes.push({id: record.id, state: 'unrename', at, text});
          keepApart(record, record.renamed || record.name);
        };
        if (known && record.guess) arrivedAs(record, known, gameSays);
        else if (elsewhere && record.guess) undo(elsewhere.saved, where);
        // Taken for one that it isn't: it logged in on its old server again
        else if ((record.guess || record.found) && again && again.saved > timeOf(record.done) + MINUTE) undo(again.saved, `Logged in on ${record.from} again: they aren't the same character`);
        continue;
      }
      // One that is over, and was registered again since
      if (over && byOld.get(key).slice(0, byOld.get(key).indexOf(record)).some(other => !isOver(other) || sameServer(other.to, record.to))) continue;
      // The name you gave it stands, once somebody has it there
      const named = record.renamed ? saves.get(keyOf(record.renamed, record.to)) : null;
      if (named && named.saved > since && recent(named) && !(known && record.guess)) {
        arrivedAs(record, named, '', record.guess);
        continue;
      }
      if (known) {
        arrivedAs(record, known, gameSays);
        continue;
      }
      if (over) {
        open.push({record, old, start: startOf(record, maintenance), due: false});
        continue;
      }
      if (elsewhere) {
        changes.push({id: record.id, state: 'stayed', at: elsewhere.saved, text: where});
        continue;
      }
      const start = startOf(record, maintenance);
      let moved = null;
      if (record.state === 'planned') {
        // The login screen of its old server, from its account's characters there that logged in after it was registered
        const mates = new Set([...(old ? old.roster : []), ...(record.account || []).filter(key => key.startsWith(`${lower(cleanServer(record.from))}|`)).map(key => key.slice(key.indexOf('|') + 1))]);
        mates.delete(name);
        const late = dueOf(record, maintenance) + AFTER_MAINTENANCE;
        let gone = null, still = null;
        for (const mate of mates) {
          const save = saves.get(keyOf(mate, record.from));
          if (!save || !(save.saved > since) || !save.roster.size) continue;
          // That list no longer has it: gone
          if (!save.roster.has(name)) gone = gone || save;
          // Still there, well after the maintenance it was due in: it didn't move
          else if (save.saved > late && recent(save)) still = still || save;
        }
        // It logged in on its old server itself, well after that maintenance
        const stayed = again && again.saved > since && again.saved > late ? again : gone ? null : still;
        if (stayed) {
          changes.push({id: record.id, state: 'stayed', at: stayed.saved, text: stayed === again ? `Logged in on ${record.from} after the maintenance it was due in: it didn't move`
            : `${record.from}'s login screen still lists it after the maintenance it was due in: ${stayed.name} logged in there`});
          continue;
        }
        // Its new server's login screen: a character there logged in after that maintenance, and its list has it, though nobody
        // by that name was there before
        const there = saves.get(keyOf(record.name, record.to));
        const free = (!there || arrival(record, old, there, start) === 'new') && !(record.account || []).includes(keyOf(record.name, record.to));
        const lister = saves.on(record.to).find(save => save.saved > Math.max(since, start) && recent(save) && ((free && save.roster.has(name)) || (record.renamed && save.roster.has(lower(record.renamed)))));
        if (lister) moved = {id: record.id, state: 'moved', at: lister.saved, text: `${record.to}'s login screen lists it: ${lister.name} logged in there`};
        else if (gone) moved = {id: record.id, state: 'moved', at: gone.saved, text: `${record.from}'s login screen no longer lists it: ${gone.name} logged in there`};
      } else if (again && topLevel(again.character) && again.saved > Math.max(since, timeOf(record.ended)) + MINUTE) {
        changes.push({id: record.id, state: 'stayed', at: again.saved, text: `Logged in on ${record.from} again: it didn't move`});
        continue;
      }
      open.push({record, old, start, moved, due: !!moved || now >= start});
    }
    const found = arrivals(open, saves, {list, taken, siteOf, now, compare});
    for (const {record, moved} of open) {
      const hit = found.get(record.id);
      if (hit) arrivedAs(record, hit.save, hit.text, true);
      else if (moved) changes.push(moved);
    }
    // Transfers that nobody saw being registered
    const foundOne = (name, from, to, at, text, guess) => {
      if (NAME.test(name) && SERVER_NAME.test(from) && NAME.test(to.name) && SERVER_NAME.test(to.server)) {
        changes.push({state: 'found', name, from, to: to.server, ...(lower(to.name) !== lower(name) ? {renamed: to.name} : {}), at, text, ...(guess ? {guess: true} : {})});
      }
    };
    // The game knew these again, and nobody is there under the old name since
    for (const link of saves.links) {
      const {was} = link;
      if (sameServer(was.server, link.server) || settled.has(was.key) || spoken(was.name, was.server, link)) continue;
      const old = saves.old(was.name, was.server);
      if (!old || old.saved <= link.at + MINUTE || isNewThere(old.character, link.at)) foundOne(was.name, was.server, link, link.at, `The game knew it again on ${link.server} by what it carries`);
    }
    const blocked = old => settled.has(old.key) || (byOld.get(old.key) || []).some(record => !isOver(record));
    for (const {old, save, like, sure} of oldCopies(saves, {taken, siteOf, compare, blocked, spoken, apart, maintenance})) {
      if (!sure) { if (maybe && NAME.test(old.name) && NAME.test(save.name)) maybe.push({name: old.name, from: old.server, to: save.server, renamed: save.name, like: like.kept}); }
      else foundOne(old.name, old.server, save, save.saved, `${save.name} on ${save.server} saved later and has ${percent(like)} of what it carried`, true);
    }
    return changes;
  }
  // Who is who on the new server, for the transfers in open ({record, old: its old copy, start, due: it may have moved}): one of
  // those that are new there and that nobody else accounts for, by its name, by what the old copy carried, by the RoM username
  // the site showed, and by its account's login screen. A taken name is changed in a transfer, so the name alone says little.
  // Each is taken only when no other comes near, either way. Returns Map(record id -> {save, text}).
  function arrivals(open, saves, {list, taken, siteOf = null, now, compare}) {
    const found = new Map(), olds = new Map(open.map(({record, old}) => [record, old]));
    const userOf = key => lower(siteOf?.(key)?.user || '');
    const pairs = [];
    for (const {record, old, start, due} of open) {
      if (record.renamed) continue;
      const mine = userOf(keyOf(record.name, record.from)), enough = !!old && compare.enough(old);
      for (const save of saves.on(record.to)) {
        const same = lower(save.name) === lower(record.name);
        if (taken.has(save.key) || save.saved > now + DAY || (!due && !same)) continue;
        const kind = arrival(record, old, save, start);
        if (!kind) continue;
        const theirs = userOf(save.key);
        if (mine && theirs && mine !== theirs) continue;
        const site = !!mine && mine === theirs, name = same ? LIKE.name + (kind === 'new' ? LIKE.fresh : 0) : 0;
        const like = old ? compare.alike(old, save) : {kept: 0, both: 0, weight: 0, things: 0};
        // One without anything to compare is known by its name, or by its account when it is new there. Others of yours can carry
        // much the same, so one that may have been there before needs something that hardly anybody else has.
        const fits = !enough ? due && (same || (site && kind === 'new'))
          : (kind === 'new' && like.kept + name >= LIKE.kept && (same || (like.things >= LIKE.things && (like.both >= LIKE.both || compare.own(old, save) > 0))))
            || (like.kept >= LIKE.few && (site || compare.proof(old, save)));
        if (!fits) continue;
        const near = same ? 0 : nameLikeness(save.name, record.name);
        pairs.push({record, old, save, site, same, like, score: (like.kept + like.both) / 2 + (site ? LIKE.site : 0) + name + (near >= 0.6 ? near * LIKE.near : 0)});
      }
    }
    if (!pairs.length) return found;
    const gone = new Set();
    const take = (pair, text) => {
      found.set(pair.record.id, {save: pair.save, text});
      gone.add(pair.save);
    };
    const reason = ({record, save, site, same, like}) => (same ? `Saved on ${record.to} under its own name`
      : site ? `Saved on ${record.to} as ${save.name}, on the same RoM account (${siteOf(save.key).user}): renamed in the transfer`
        : `Saved on ${record.to} as ${save.name}, with ${percent(like)} of what it carried: renamed in the transfer`);
    // On one RoM account: the site listed the two transfers together, or their old server's login screen did; and for two on the
    // new server, its login screen lists them together, or the site showed the same username
    const mates = (a, b) => a.roster.has(lower(b.name)) || b.roster.has(lower(a.name)) || (!!userOf(a.key) && userOf(a.key) === userOf(b.key));
    const together = (a, b) => (a.account || []).some(key => (b.account || []).includes(key))
      || (sameServer(a.from, b.from) && !!(olds.get(a)?.roster.has(lower(b.name)) || olds.get(b)?.roster.has(lower(a.name))));
    // What its account's characters on the new server say about one there: those the site listed there before, and those of its
    // transfers that arrived. 1: one login screen lists both, -1: its login screen has none of those that should be on it, and
    // it isn't on theirs
    const matesOf = record => {
      const there = `${lower(cleanServer(record.to))}|`;
      const before = (record.account || []).filter(key => key.startsWith(there)).map(key => key.slice(there.length)), since = [];
      for (const other of list) {
        if (other === record || !sameServer(other.to, record.to)) continue;
        const save = found.get(other.id)?.save || (other.state === 'done' ? saves.get(keyOf(other.renamed || other.name, other.to)) : null);
        if (save && together(record, other)) since.push(save);
      }
      return save => (before.some(name => save.roster.has(name)) || since.some(mate => mates(mate, save)) ? 1
        : save.roster.size && (before.length || since.some(mate => mate.roster.size)) ? -1 : 0);
    };
    // The pairs still open, each with its account counted in
    const left = () => {
      const rest = pairs.filter(pair => !found.has(pair.record.id) && !gone.has(pair.save)), known = new Map();
      for (const pair of rest) {
        if (!known.has(pair.record)) known.set(pair.record, matesOf(pair.record));
        pair.total = pair.score + known.get(pair.record)(pair.save) * LIKE.mate;
      }
      return rest;
    };
    const byName = (a, b) => (lower(a.name) < lower(b.name) ? -1 : lower(a.name) > lower(b.name) ? 1 : 0);
    // Those of one account that carry much the same can't always be told apart, and needn't be: once as many of one account have
    // arrived as left, each gets the one most like it
    const settleEqual = () => {
      const now = left(), best = new Map();
      for (const pair of now) for (const side of [pair.record, pair.save]) best.set(side, Math.max(best.get(side) ?? -Infinity, pair.total));
      let near = now.filter(pair => pair.total > best.get(pair.record) - LIKE.lead && pair.total > best.get(pair.save) - LIKE.lead), any = false;
      while (near.length) {
        const gone = new Set([near[0].record]), here = new Set();
        for (let size = 0; size !== gone.size + here.size;) {
          size = gone.size + here.size;
          for (const pair of near) if (gone.has(pair.record) || here.has(pair.save)) { gone.add(pair.record); here.add(pair.save); }
        }
        const mine = near.filter(pair => gone.has(pair.record)), used = new Set(), picks = [];
        near = near.filter(pair => !gone.has(pair.record));
        if (gone.size !== here.size || ![...gone].every(record => record === mine[0].record || together(record, mine[0].record))
          || ![...here].every(save => save === mine[0].save || mates(save, mine[0].save))) continue;
        for (const pair of mine.sort((a, b) => b.total - a.total || byName(a.record, b.record) || byName(a.save, b.save))) {
          if (used.has(pair.record) || used.has(pair.save)) continue;
          used.add(pair.record).add(pair.save);
          picks.push(pair);
        }
        if (picks.length !== gone.size) continue;
        const others = picks.length - 1;
        for (const pair of picks) {
          take(pair, others ? `Saved on ${pair.record.to} as ${pair.save.name}. ${others} more of its account moved with it and ${others === 1 ? 'carries' : 'carry'} much the same, so it can also be one of those` : reason(pair));
        }
        any = true;
      }
      return any;
    };
    // The one a save was most like in the end may have been taken for another one of its own account: what is left for it then
    // is no better than it was
    const claim = new Map();
    for (const pair of pairs) claim.set(pair.save, Math.max(claim.get(pair.save) ?? 0, pair.score));
    for (let size = -1; size !== found.size || settleEqual();) {
      size = found.size;
      const now = left();
      if (!now.length) break;
      const bySave = grouped(now, 'save');
      for (const group of grouped(now, 'record').values()) {
        const best = foremost(group, 'old', 'save', compare);
        if (best && !gone.has(best.save) && best.total > claim.get(best.save) - LIKE.lead && foremost(bySave.get(best.save), 'save', 'old', compare) === best) take(best, reason(best));
      }
    }
    return found;
  }
  // Old copies that are in the data already, of characters that nobody saw moving: [{old, save, like, sure}]. Without a doubt
  // (sure): one that saved later on another server, after a maintenance, has nearly all it carried, and things that hardly
  // anybody else of yours has.
  function oldCopies(saves, {taken, siteOf = null, compare, blocked, spoken, apart, maintenance = null}) {
    const userOf = key => lower(siteOf?.(key)?.user || '');
    const pairs = [], need = LIKE.unseen;
    for (const [old, others] of compare.pairs()) {
      if (!old.server || topLevel(old.character) < TRANSFER_LEVEL || blocked(old)) continue;
      const moved = nextMaintenance(old.saved || old.by, maintenance);
      for (const [save, own] of others) {
        if (own < 1 || save.known || !save.server || sameServer(save.server, old.server) || taken.has(save.key) || apart.has(`${old.key}>${save.key}`)) continue;
        // It saved after the game could have moved it. An undated copy is older than what its namesake saved at that time, by who
        // knows how much
        if (save.saved < (old.saved ? moved : old.by)) continue;
        // It was on its server while the old one still logged in on the other
        if (save.since && old.saved > save.since + MINUTE) continue;
        const mine = userOf(old.key), theirs = userOf(save.key);
        if ((mine && theirs && mine !== theirs) || !hasGrown(old.character, save.character) || spoken(old.name, old.server, save)) continue;
        const like = compare.alike(old, save);
        if (like.kept >= need.look) pairs.push({old, save, like, total: (like.kept + like.both) / 2, sure: like.kept >= need.kept && like.weight >= need.weight && compare.proof(old, save)});
      }
    }
    const bySave = grouped(pairs, 'save');
    return [...grouped(pairs, 'old').values()].map(group => foremost(group, 'old', 'save', compare)).filter(best => best && foremost(bySave.get(best.save), 'save', 'old', compare) === best);
  }
  // Who a character could be on another server, most alike first, for one you connect by hand: [{name, server, saved, like: 0 to
  // 1, fits: its classes and levels do}]. record: its transfer, so those on its server that saved since it was registered;
  // without one, those on every other server that saved after it did.
  function likest(characters, character, record = null) {
    const saves = savesOf(characters), compare = comparer(saves.all);
    const old = saves.all.find(save => save.character === character) || null;
    if (!old && !record) return [];
    const from = record ? record.from : old.server, at = record ? timeOf(record.at) : old.saved - 1;
    return saves.all.filter(save => save !== old && save.server && !sameServer(save.server, from) && (!record || sameServer(save.server, record.to)) && save.saved > at)
      .map(save => ({name: save.name, server: save.server, saved: save.saved, like: old ? compare.alike(old, save).kept : 0, fits: !old || hasGrown(old.character, save.character)}))
      .sort((a, b) => Number(b.fits) - Number(a.fits) || b.like - a.like || a.name.localeCompare(b.name));
  }

  // ---- Changes ----
  const MAX_CHANGES = 4 * MAX_RECORDS;
  const CHANGES = new Set(['moved', 'stayed', 'done', 'forget', 'renamed', 'unrename', 'found', 'apart']);
  // Changes from the Global Bank page, checked again: what its characters' saves showed, a record forgotten, the name a
  // transfer gave it (renamed, with its name) and taking that back (unrename), and, without an id, a transfer that nobody saw
  // being registered (found: name and from are who it was, to and renamed who it is) and two that only look like one (apart)
  function cleanChanges(list) {
    if (!Array.isArray(list) || !list.length || list.length > MAX_CHANGES) return null;
    const isName = name => typeof name === 'string' && NAME.test(name), isServer = server => typeof server === 'string' && SERVER_NAME.test(server);
    const changes = [];
    for (const change of list) {
      const state = change?.state, at = Number(change?.at);
      if (!CHANGES.has(state)) return null;
      const clean = {state, at: Number.isFinite(at) && at > 0 ? at : Date.now(), text: String(change.text ?? '').slice(0, 200)};
      if (state === 'found' || state === 'apart') {
        if (!isName(change.name) || !isName(change.renamed ?? change.name) || !isServer(change.from) || !isServer(change.to) || sameServer(change.from, change.to)) return null;
        Object.assign(clean, {name: change.name, from: change.from, to: change.to});
        if (lower(change.renamed ?? change.name) !== lower(change.name)) clean.renamed = change.renamed;
      } else {
        if (typeof change.id !== 'string' || !/^[a-z0-9]{6,24}$/.test(change.id) || (state === 'renamed' && !isName(change.name))) return null;
        clean.id = change.id;
        if (state === 'renamed') clean.name = change.name;
      }
      if (change.guess === true) clean.guess = true;
      changes.push(clean);
    }
    return changes;
  }
  const reject = (record, name) => { record.notRenamed = [...new Set([...(record.notRenamed || []), lower(name)])].slice(-MAX_NOT_RENAMED); };
  function accept(record, name) {
    if (!record.notRenamed) return;
    record.notRenamed = record.notRenamed.filter(item => item !== lower(name));
    if (!record.notRenamed.length) delete record.notRenamed;
  }
  const setGuess = (record, guess) => { if (guess) record.guess = true; else delete record.guess; };
  // Its name on the server it went to: a new one, or its own again. A transfer that didn't happen keeps none.
  function rename(record, name, at, text, guess = false) {
    if (!NAME.test(String(name || '')) || isOver(record)) return;
    const before = record.renamed || record.name;
    setGuess(record, guess);
    if (lower(name) === lower(before)) return;
    accept(record, name);
    if (lower(name) === lower(record.name)) {
      reject(record, before);
      delete record.renamed;
      note(record, at, 'unrenamed', text || `Not renamed to ${before}`);
    } else {
      record.renamed = name;
      note(record, at, 'renamed', text || `Renamed to ${name} on ${record.to}`);
    }
  }
  // Not that one after all: it isn't taken for it again. One that had arrived waits for its login there again, or didn't move
  // when the site had said so, or when nobody saw it being registered.
  function unrename(record, at, text) {
    const arrived = record.state === 'done', name = record.renamed || record.name;
    if (!record.renamed && !arrived) return;
    reject(record, name);
    note(record, at, 'unrenamed', text || (arrived ? `${name} on ${record.to} isn't the same character` : `Not renamed to ${name}`));
    delete record.renamed;
    delete record.guess;
    if (!arrived) return;
    delete record.done;
    const before = record.events.filter(item => STATES.has(item.what) && item.what !== 'done').at(-1)?.what;
    record.state = record.found ? 'stayed' : before === 'cancelled' || before === 'stayed' ? before : 'moved';
    if (record.found) record.ended = iso(at);
  }
  // The list has the newest first, and one that is found can be older than others
  function put(list, record) {
    const at = list.findIndex(other => timeOf(other.at) <= timeOf(record.at));
    list.splice(at < 0 ? list.length : at, 0, record);
  }
  // A transfer that nobody saw being registered. The two that you said aren't the same are only connected by hand again.
  function addFound(list, change, at) {
    const name = change.renamed || change.name;
    if (list.some(record => keyOf(record.name, record.from) === keyOf(change.name, change.from) && sameServer(record.to, change.to)
      && (!isOver(record) || (change.guess && rejects(record, name))))) return;
    const when = iso(at);
    const record = {id: newId(), name: change.name, from: change.from, to: change.to, state: 'done', at: when, seen: when, here: false, ended: when, done: when, found: true,
      ...(change.guess ? {guess: true} : {}), ...(change.renamed ? {renamed: change.renamed} : {}), account: [], events: []};
    note(record, at, 'done', change.text || `It is ${name} on ${change.to}`);
    put(list, record);
  }
  // Two that look like one character and aren't: kept, so that nobody is asked or takes them for it again
  function addApart(list, change, at) {
    const name = change.renamed || change.name, when = iso(at);
    if (list.some(record => keyOf(record.name, record.from) === keyOf(change.name, change.from) && sameServer(record.to, change.to) && (!isOver(record) || rejects(record, name)))) return;
    const record = {id: newId(), name: change.name, from: change.from, to: change.to, state: 'stayed', at: when, seen: when, here: false, ended: when, found: true, notRenamed: [lower(name)], account: [], events: []};
    note(record, at, 'stayed', `${name} on ${change.to} isn't the same character`);
    put(list, record);
  }
  // A transfer whose maintenance has passed happened, or is happening, in the game, and can't be undone there: it
  // stays in the log, and Forget is refused. Planned ones before their maintenance, cancelled ones and ones that
  // didn't move can be forgotten. Two that were taken for one and aren't stay too, or they would be again.
  function locked(record, now = Date.now(), maintenance = null) {
    if (record.state === 'moved' || record.state === 'done' || (record.found && record.notRenamed)) return true;
    return record.state === 'planned' && now >= dueOf(record, maintenance);
  }
  function applyChanges(stored, changes, now = Date.now(), maintenance = null) {
    const state = load(stored);
    const before = JSON.stringify(state);
    for (const change of changes) {
      const at = Math.min(change.at, now);
      if (change.state === 'found') { addFound(state.list, change, at); continue; }
      if (change.state === 'apart') { addApart(state.list, change, at); continue; }
      const index = state.list.findIndex(record => record.id === change.id);
      if (index < 0) continue;
      const record = state.list[index], waits = record.state === 'planned' || record.state === 'moved';
      if (change.state === 'forget') { if (!locked(record, now, maintenance)) state.list.splice(index, 1); }
      else if (change.state === 'moved' && record.state === 'planned') end(record, 'moved', at, change.text || 'Gone from its old server');
      else if (change.state === 'stayed' && waits) end(record, 'stayed', at, change.text || 'Still on its old server after the maintenance');
      else if (change.state === 'renamed') rename(record, change.name, at, change.text, change.guess);
      else if (change.state === 'unrename') unrename(record, at, change.text);
      else if (change.state === 'done' && record.state !== 'done') {
        if (record.state === 'planned') record.ended = iso(at);
        record.state = 'done';
        record.done = iso(at);
        setGuess(record, change.guess);
        if (!change.guess) accept(record, record.renamed || record.name);
        note(record, at, 'done', change.text || 'Logged in on its new server');
      } else if (change.state === 'done' && record.guess && !change.guess) {
        // No guess any more
        delete record.guess;
        note(record, at, 'done', change.text || 'Logged in on its new server');
      }
    }
    trim(state.list);
    return {state, changed: JSON.stringify(state) !== before};
  }

  // The page's characters, moved as the records say. One gone from its old server shows on its new one, with what it
  // carried, until it logs in there; then the copy its old server's save file keeps goes. The old server's login screen
  // lists stop naming it, so it isn't boxed with its old account. A transferred character nothing has saved yet gets a
  // row of its own from what the transfer page said: its name, its server and the plate, the rest left blank. Run
  // before every prepare: each time it starts again from what the characters saved themselves.
  // A transfer that renamed it: it shows under its new name, with the old one beside it (formerName), and its new
  // name's own save is the one that confirms it. gone: gets the old copies that it leaves out.
  function overlay(list, records, gone = [], maintenance = null) {
    for (const character of list) {
      if (!character.origin) {
        character.origin = {server: character.server ?? '', roster: Array.isArray(character.roster) ? character.roster : [], mail: character.mail,
          name: String(character.base ?? character.name ?? '')};
      } else {
        character.server = character.origin.server;
        character.roster = character.origin.roster;
        character.mail = character.origin.mail;
        if (character.origin.name !== undefined && character.base !== character.origin.name) character.base = character.name = character.origin.name;
      }
      delete character.transfer;
      delete character.formerKey;
      delete character.formerName;
    }
    const byName = new Map();
    for (const character of list) {
      const name = lower(character.base ?? character.name);
      if (!byName.has(name)) byName.set(name, []);
      byName.get(name).push(character);
    }
    // The server a character saved, or else the one its daily reward named; failing both, one by that name with no
    // server at all is taken for it
    const serverOf = character => cleanServer(character.origin.server) || cleanServer(character.dailyLogin?.server);
    const on = (mine, server) => mine.find(character => sameServer(serverOf(character), server))
      || (mine.filter(character => !serverOf(character)).length === 1 ? mine.find(character => !serverOf(character)) : undefined);
    // Rows for characters nothing saved, one for each name and server
    const blank = [], placed = new Set();
    const placeholder = (mine, record, server, shown) => {
      // On its new server under the name the transfer gave it
      const name = record.renamed && sameServer(server, record.to) ? record.renamed : record.name;
      const key = keyOf(name, server);
      if (placed.has(key) || mine.some(character => sameServer(serverOf(character), server))) return;
      placed.add(key);
      blank.push({name, server, roster: [], notSaved: true, fromTransfer: true, stale: false, transfer: shown,
        origin: {server: '', roster: [], mail: undefined}, ...(shown.carried ? {formerKey: keyOf(record.name, record.from)} : {}),
        ...(name !== record.name ? {formerName: record.name} : {})});
    };
    // Newest first, so a character's newest transfer is the one it shows
    const hidden = new Set(), touched = new Set(), left = new Map();
    for (const record of records || []) {
      if (isOver(record)) continue;
      const name = lower(record.name);
      const mine = byName.get(name) || [];
      // Renamed in the transfer: on its new server it has its new name
      const theirs = record.renamed ? byName.get(lower(record.renamed)) || [] : mine;
      const old = notNew(on(mine, record.from), record, maintenance);
      const shown = {id: record.id, state: record.state, name: record.name, from: record.from, to: record.to, ...(record.renamed ? {renamed: record.renamed} : {})};
      if (record.state === 'planned') {
        if (old && !touched.has(old)) {
          old.transfer = shown;
          touched.add(old);
        } else if (!old) placeholder(mine, record, record.from, shown);
        continue;
      }
      const there = theirs.find(character => character !== old && sameServer(serverOf(character), record.to));
      if (!old && !there && record.state === 'moved') placeholder(theirs, record, record.to, {...shown, carried: true});
      if (old && !touched.has(old)) {
        if (record.state === 'done') {
          // Its old server's copy, unless a new character took the name there since
          if (savedTime(old) <= timeOf(record.done || record.ended)) hidden.add(old);
        } else if (there) {
          // Somebody else has that name there, so it waits for its login under the name of its old server
          old.transfer = shown;
        } else {
          old.server = record.to;
          old.roster = [];
          old.mail = undefined;
          old.transfer = {...shown, carried: true};
          old.formerKey = keyOf(record.name, record.from);
          // Until its new name logs in, the copy it carried shows under that name
          if (record.renamed) {
            old.base = old.name = record.renamed;
            old.formerName = record.name;
          }
        }
        touched.add(old);
      }
      if (record.state === 'done' && there && !touched.has(there) && (record.found || savedTime(there) > timeOf(record.at))) {
        there.transfer = shown;
        there.formerKey = keyOf(record.name, record.from);
        if (record.renamed) there.formerName = record.name;
        touched.add(there);
      }
      // The old login screen's lists name it no more, unless a character by that name is there again
      if (!old || hidden.has(old) || old.transfer?.carried) {
        const server = lower(cleanServer(record.from));
        if (!left.has(server)) left.set(server, new Set());
        left.get(server).add(name);
      }
    }
    if (left.size) {
      for (const character of list) {
        const names = left.get(lower(cleanServer(character.origin.server)));
        if (names && (character.roster || []).some(other => names.has(lower(other)))) character.roster = character.roster.filter(other => !names.has(lower(other)));
      }
    }
    gone.push(...hidden);
    const kept = hidden.size ? list.filter(character => !hidden.has(character)) : list;
    return blank.length ? kept.concat(blank) : kept;
  }

  // How the page shows them
  let clocks = null;
  function clock() {
    if (!clocks) {
      clocks = {
        long: new Intl.DateTimeFormat(undefined, {dateStyle: 'medium', timeStyle: 'short'}),
        short: new Intl.DateTimeFormat(undefined, {month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'}),
        day: new Intl.DateTimeFormat(undefined, {weekday: 'short', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'}),
        german: new Intl.DateTimeFormat(undefined, {timeZone: ZONE, weekday: 'short', hour: '2-digit', minute: '2-digit'}),
      };
    }
    return clocks;
  }
  // "1d 23h 47m 12s", down to the second
  function countdown(ms) {
    let left = Math.max(0, Math.floor(ms / 1000));
    const days = Math.floor(left / 86400);
    left -= days * 86400;
    const hours = Math.floor(left / 3600);
    left -= hours * 3600;
    const minutes = Math.floor(left / 60);
    const seconds = left - minutes * 60;
    if (days) return `${days}d ${hours}h ${minutes}m ${seconds}s`;
    if (hours) return `${hours}h ${minutes}m ${seconds}s`;
    return minutes ? `${minutes}m ${seconds}s` : `${seconds}s`;
  }
  // "1d 3h", "3h 12m", "12m": for a table, where seconds would only flicker
  function roughly(ms) {
    const minutes = Math.max(0, Math.ceil(ms / MINUTE));
    const days = Math.floor(minutes / 1440), hours = Math.floor((minutes % 1440) / 60), rest = minutes % 60;
    if (days) return `${days}d ${hours}h`;
    if (hours) return `${hours}h ${rest}m`;
    return rest ? `${rest}m` : 'a moment';
  }
  const make = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  // What a record is now: planned, due (its maintenance has passed, nothing has said where it is yet), moved, done,
  // cancelled or stayed
  function phase(record, now, maintenance) {
    if (record.state !== 'planned') return record.state;
    return now >= dueOf(record, maintenance) ? 'due' : 'planned';
  }
  const PHASE_NAMES = {planned: 'Planned', due: 'Due: log in to check', moved: 'Moved: log in to confirm', done: 'Done', cancelled: 'Cancelled', stayed: 'Didn’t move'};
  const MAYBE = 'Same character?';
  // The plate on a character's row, or null: "Xfer › Kadmos › Nov 4, 08:12"
  function plateOf(character, records, now = Date.now(), maintenance = null) {
    const shown = character?.transfer;
    if (!shown || shown.state === 'done') return null;
    const record = (records || []).find(item => item.id === shown.id);
    if (!record) return null;
    const kind = phase(record, now, maintenance);
    const when = clock().short.format(timeOf(record.at));
    const as = record.renamed ? ` as ${record.renamed}` : '';
    const label = kind === 'moved' ? `Moved from ${record.from} to ${record.to}${as}, registered ${when}: log in with it on ${record.to} to confirm`
      : kind === 'due' ? `Transfer to ${record.to}, registered ${when}, was due in the last maintenance`
        : `Transfer to ${record.to}, registered ${when}`;
    return {id: record.id, kind, to: record.to, from: record.from, when, label, confirm: kind === 'moved'};
  }
  // The hover card's line about it, or null
  function cardLine(character, records, now = Date.now(), maintenance = null) {
    const shown = character?.transfer;
    if (!shown) return null;
    const record = (records || []).find(item => item.id === shown.id);
    if (!record) return null;
    const kind = phase(record, now, maintenance);
    const when = clock().short;
    if (kind === 'planned') return {kind: 'row', text: `Transfer to ${record.to} registered ${when.format(timeOf(record.at))}: due in the maintenance ${clock().day.format(dueOf(record, maintenance))}`};
    if (kind === 'due') return {kind: 'warn', text: `Transfer to ${record.to} was due in the maintenance ${clock().day.format(dueOf(record, maintenance))}: log in to check`};
    if (kind === 'moved') return {kind: 'warn', text: `Moved here from ${record.from}${record.renamed ? ` as ${record.renamed}, renamed from ${record.name}` : ''}: log in with it on ${record.to} to confirm the transfer`};
    return {kind: 'hint', text: `Came from ${record.from} by transfer${record.renamed ? `, renamed from ${record.name}` : ''}, ${when.format(timeOf(record.done || record.ended || record.at))}`};
  }
  // A record's tooltip, from the plate or the log: {title, lines: [{text, kind}], countdown: {label, at} or null}.
  // who: {rom, gameforge, mail}, its RoM and Gameforge account as the page knows them, and what its mailbox holds.
  function tipOf(record, now = Date.now(), maintenance = null, who = null) {
    const plan = maintenanceOf(maintenance);
    const kind = phase(record, now, maintenance);
    const lines = [{kind: 'sub', text: `${record.from} → ${record.to}${record.renamed ? `, renamed to ${record.renamed}` : ''}`}];
    const accounts = [who?.rom ? `RoM account: ${who.rom}` : '', who?.gameforge ? `Gameforge: ${who.gameforge}` : ''].filter(Boolean);
    if (accounts.length) lines.push({kind: 'row', text: accounts.join(' · ')});
    lines.push({kind: `state is-${kind}`, text: PHASE_NAMES[kind]});
    for (const item of record.events) lines.push({kind: 'event', text: `${clock().long.format(timeOf(item.at))} · ${item.text}`});
    const due = dueOf(record, maintenance);
    let next = null;
    if (kind === 'planned') {
      // The transfer page's own warning: what's left in the mailbox or the Auction House is lost
      if (who?.mail) lines.push({kind: 'warn', text: `Mailbox: ${who.mail}. Take it all out before the maintenance: the transfer page warns that mail left there is lost.`});
      lines.push({kind: 'hint', text: 'The game moves it in that maintenance. Cancel it on the transfer page and its plate goes.'});
      next = {label: `${DAYS[plan.day]} maintenance in`, at: due, when: `${clock().day.format(due)} your time`};
    } else if (kind === 'due') {
      lines.push({kind: 'warn', text: `The maintenance ${clock().day.format(due)} should have moved it. Log in on ${record.from} with a character of its account, or with ${record.name} on ${record.to}, to check.`});
      const after = nextMaintenance(now, maintenance);
      next = {label: `If it didn't move: next ${DAYS[plan.day]} maintenance in`, at: after, when: `${clock().day.format(after)} your time`};
    } else if (kind === 'moved') {
      lines.push({kind: 'warn', text: `Log in with it on ${record.to} to confirm the transfer.`});
      if (!record.renamed) lines.push({kind: 'hint', text: 'Logged in there, and it still says so? Right-click it on the Characters page and pick who it is there.'});
    } else if (kind === 'done' && record.guess) lines.push({kind: 'hint', text: 'Told by what the two carry. If they aren’t the same character, right-click it on the Characters page to say so.'});
    return {title: `Transfer: ${record.name}${record.renamed ? ` → ${record.renamed}` : ''}`, lines, countdown: next};
  }

  // The Global Bank page's side: the records, the maintenance setting, the tooltip with its countdown, and the log.
  // options: {storage: this extension's local storage, send(message): to the background, changed(what): 'records' when
  // a transfer moved characters or changed state, so the page prepares them again, 'times' when only what's drawn
  // changes; who(record): {rom, gameforge}; openLog(id): show the log at that record; tooltip: an element for it}
  function create(options = {}) {
    let state = {v: 1, list: []};
    let maintenance = {...MAINTENANCE};
    let gone = [];
    let maybe = [];
    let shape = '';
    let sending = false;
    let dueTimer = 0;
    const storage = options.storage || null;
    // What moves characters or changes a plate: a change only to when the site last listed one draws the page again
    const shapeOf = () => JSON.stringify(state.list.map(record => [record.id, record.state, record.name, record.from, record.to, record.at, record.ended || '', record.done || '', record.renamed || '']));
    function settle(stored, plan) {
      state = load(stored);
      maintenance = maintenanceOf(plan);
      const next = shapeOf();
      const moved = next !== shape;
      shape = next;
      scheduleDue();
      return moved;
    }
    // A planned transfer turns due when its maintenance starts, with nothing new saved
    function scheduleDue() {
      clearTimeout(dueTimer);
      const now = Date.now();
      const next = Math.min(...state.list.filter(record => record.state === 'planned').map(record => dueOf(record, maintenance)).filter(at => at > now));
      if (Number.isFinite(next)) dueTimer = setTimeout(() => { if (options.changed) options.changed('times'); scheduleDue(); }, Math.min(next - now + 1000, 2 ** 31 - 1));
    }
    const api = {
      STORE, MAINTENANCE_STORE,
      async load() {
        if (!storage) return;
        const saved = await storage.get([STORE, MAINTENANCE_STORE]).catch(() => ({}));
        settle(saved[STORE], saved[MAINTENANCE_STORE]);
      },
      // A change in storage, from the background or another copy of the page
      stored(changes) {
        if (!changes[STORE] && !changes[MAINTENANCE_STORE]) return;
        const moved = settle(changes[STORE] ? changes[STORE].newValue : state, changes[MAINTENANCE_STORE] ? changes[MAINTENANCE_STORE].newValue : maintenance);
        if (options.changed) options.changed(moved ? 'records' : 'times');
      },
      records: () => state.list,
      maintenance: () => maintenance,
      overlay(list) {
        gone = [];
        return overlay(list, state.list, gone, maintenance);
      },
      // The old copies that the last overlay left out: what they sent is still on its way
      gone: () => gone,
      plate: character => plateOf(character, state.list, Date.now(), maintenance),
      cardLine: character => cardLine(character, state.list, Date.now(), maintenance),
      // Planned, due and moved ones: the ones still waiting for something
      active: () => state.list.filter(record => record.state === 'planned' || record.state === 'moved'),
      record: id => state.list.find(record => record.id === id) || null,
      // What the newly loaded saves say, sent to the background to keep
      async check(characters) {
        const asked = JSON.stringify(maybe);
        maybe = [];
        const changes = evidence(state.list, characters, {now: Date.now(), maintenance, siteOf: options.siteOf || null, maybe});
        if (JSON.stringify(maybe) !== asked && options.changed) options.changed('times');
        if (!changes.length || sending || !options.send) return 0;
        sending = true;
        try {
          await options.send({type: 'transfers-change', changes: changes.slice(0, MAX_CHANGES)});
        } catch { /* told again on the next load */ } finally { sending = false; }
        return changes.length;
      },
      // Old copies that look like a character on another server, and leave some doubt: [{name, from, to, renamed, like}]
      maybe: () => maybe,
      // What you say about some of those: the same character, or not
      async answer(list, same) {
        const at = Date.now();
        if (list.length && options.send) await options.send({type: 'transfers-change', changes: list.map(({name, from, to, renamed}) => ({state: same ? 'found' : 'apart', name, from, to, renamed, at, text: `It is ${renamed} on ${to}: set by hand`}))});
      },
      // Who it could be there, most alike first, without those that other transfers account for
      likest(characters, character, record = null) {
        const taken = new Set(state.list.filter(other => other !== record && (other.state === 'done' || (other.renamed && !isOver(other)))).map(other => keyOf(other.renamed || other.name, other.to)));
        return likest(characters, character, record).filter(one => !taken.has(keyOf(one.name, one.server)));
      },
      // It is that one there, by hand: one of likest's. record: its transfer, or null for one that nobody saw being registered
      async connect(character, record, one) {
        if (!options.send) return;
        const at = Date.now(), text = `It is ${one.name} on ${one.server}: set by hand`;
        await options.send({type: 'transfers-change', changes: record
          ? [{id: record.id, state: 'renamed', name: one.name, at, text}, {id: record.id, state: 'done', at, text: `Saved on ${one.server} already: transfer confirmed`}]
          : [{state: 'found', name: character.origin?.name ?? character.base ?? character.name, from: cleanServer(character.origin?.server ?? character.server), to: one.server, renamed: one.name, at, text}]});
      },
      // It isn't that one after all, which isn't taken for it again
      async disconnect(id) {
        if (options.send) await options.send({type: 'transfers-change', changes: [{id, state: 'unrename', at: Date.now(), text: ''}]});
      },
      locked: (record, now = Date.now()) => locked(record, now, maintenance),
      // Whether the game could have moved it: for one that no transfer accounts for
      canMove: character => !character.notSaved && !!cleanServer((character.origin || character).server) && topLevel(character) >= TRANSFER_LEVEL,
      async forget(id) {
        if (options.send) await options.send({type: 'transfers-change', changes: [{id, state: 'forget', at: Date.now(), text: ''}]});
      },
      // The name a transfer gave it on its new server, as you know it
      async rename(id, name) {
        if (!options.send) return;
        await options.send({type: 'transfers-change', changes: [{id, state: 'renamed', name, at: Date.now(), text: `Renamed to ${name} on ${api.record(id)?.to || 'its new server'}: set by hand`}]});
      },
      async setMaintenance(plan) {
        maintenance = maintenanceOf(plan);
        if (storage) await storage.set({[MAINTENANCE_STORE]: maintenance});
        scheduleDue();
        if (options.changed) options.changed('times');
      },
      tip: (record, now = Date.now()) => tipOf(record, now, maintenance, options.who ? options.who(record) : null),
      phase: (record, now = Date.now()) => phase(record, now, maintenance),
      due: record => dueOf(record, maintenance),
      next: (now = Date.now()) => nextMaintenance(now, maintenance),
      // How many are planned, due and moved, the ones waiting for something, and how many the log holds
      counts(now = Date.now()) {
        const count = {planned: 0, due: 0, moved: 0, active: 0, total: state.list.length};
        for (const record of state.list) {
          const kind = phase(record, now, maintenance);
          if (kind in count) count[kind]++;
        }
        count.active = count.planned + count.due + count.moved;
        return count;
      },
      // The log, in a table's body: those to be asked about, the ones still waiting, then the newest. search: words a
      // record's name, servers or state must hold (filters, #like this, are for the characters' table). active: only the ones
      // still in transfer (planned, due or moved); forget: false leaves out the Forget button. Returns how many it shows.
      renderLog(body, {search = '', active = false, forget = true} = {}) {
        const now = Date.now();
        const words = lower(search).split(/[\s,]+/).filter(word => word && !word.startsWith('#'));
        const order = {planned: 0, due: 0, moved: 1};
        const rows = state.list.map(record => ({record, kind: phase(record, now, maintenance)}))
          .filter(({kind}) => !active || kind in order)
          .filter(({record, kind}) => words.every(word => lower(`${record.name} ${record.renamed || ''} ${record.from} ${record.to} ${PHASE_NAMES[kind]}`).includes(word)))
          .sort((a, b) => (order[a.kind] ?? 2) - (order[b.kind] ?? 2) || timeOf(b.record.at) - timeOf(a.record.at));
        const button = (text, mark, value, title) => {
          const node = make('button', 'gb-button--ghost gb-button--sm', text);
          node.type = 'button';
          node.dataset[mark] = value;
          node.title = title;
          return node;
        };
        const asked = (active ? [] : maybe).filter(one => words.every(word => lower(`${one.name} ${one.renamed} ${one.from} ${one.to} ${MAYBE}`).includes(word))).map(one => {
          // The buttons say which pair they're about themselves: the list can be another one by the time of the click
          const pair = JSON.stringify({name: one.name, from: one.from, to: one.to, renamed: one.renamed});
          const row = make('tr', 'xfer-row is-maybe'), who = make('td'), route = make('td', 'xfer-route'), chip = make('td'), actions = make('td', 'xfer-actions');
          who.append(make('b', 'xfer-name', one.name), make('span', 'xfer-renamed', ` → ${one.renamed}`));
          route.append(make('span', '', one.from), make('span', 'xfer-sep', ' › '), make('span', 'xfer-to', one.to));
          chip.append(make('span', 'xfer-state is-maybe', MAYBE));
          actions.append(button('Yes', 'xferSame', pair, `${one.renamed} on ${one.to} is ${one.name} from ${one.from}: its old copy goes`),
            button('No', 'xferApart', pair, 'They are two characters: both stay, and this isn’t asked again'));
          row.append(who, route, make('td', '', '–'), make('td', '', '–'), chip, make('td', 'xfer-news', `${one.renamed} saved later and has ${percent({kept: one.like})} of what it carried`), actions);
          return row;
        });
        body.replaceChildren(...asked, ...rows.map(({record, kind}) => {
          const row = make('tr', `xfer-row is-${kind}`);
          row.id = `xfer-${record.id}`;
          row.dataset.xfer = record.id;
          const who = make('td');
          who.append(make('b', 'xfer-name', record.name));
          if (record.renamed) who.append(make('span', 'xfer-renamed', ` → ${record.renamed}`));
          const route = make('td', 'xfer-route');
          route.append(make('span', '', record.from), make('span', 'xfer-sep', ' › '), make('span', 'xfer-to', record.to));
          const at = timeOf(record.at);
          // One that nobody saw being registered has neither
          const registered = make('td', '', record.found ? '–' : clock().short.format(at));
          registered.title = record.found ? 'Nobody saw it being registered' : clock().long.format(at);
          const due = dueOf(record, maintenance);
          const when = make('td', '', record.found ? '–' : clock().day.format(due));
          if (kind === 'planned') {
            const left = make('span', 'muted xfer-left', ` · in ${roughly(due - now)}`);
            left.dataset.xferLeft = String(due);
            when.append(left);
          }
          const chip = make('td');
          chip.append(make('span', `xfer-state is-${kind}`, PHASE_NAMES[kind]));
          const last = record.events[record.events.length - 1];
          const news = make('td', 'xfer-news', last ? last.text : '');
          if (last) news.title = clock().long.format(timeOf(last.at));
          row.append(who, route, registered, when, chip, news);
          if (forget) {
            const actions = make('td', 'xfer-actions');
            if (kind === 'done' && (record.guess || record.found)) {
              actions.append(button('Not the same…', 'xferNot', record.id, `${record.renamed || record.name} on ${record.to} isn’t ${record.name} from ${record.from}`));
              row.append(actions);
              return row;
            }
            if (locked(record, now, maintenance)) {
              const keep = make('span', 'muted', 'Kept');
              keep.title = record.found ? 'So that the two aren’t taken for the same character again.' : 'Its maintenance has passed, so the transfer can no longer be cleared.';
              actions.append(keep);
              row.append(actions);
              return row;
            }
            const clear = button('Forget', 'xferForget', record.id, '');
            clear.setAttribute('aria-label', `Forget ${record.name}'s transfer to ${record.to}`);
            actions.append(clear);
            row.append(actions);
          }
          return row;
        }));
        return asked.length + rows.length;
      },
      // The log's "in 1d 3h", kept current while it shows
      tickLog(body) {
        const now = Date.now();
        let passed = false;
        for (const node of body.querySelectorAll('[data-xfer-left]')) {
          const left = Number(node.dataset.xferLeft) - now;
          if (left <= 0) passed = true;
          else node.textContent = ` · in ${roughly(left)}`;
        }
        return passed;
      },
    };
    if (options.tooltip && typeof document !== 'undefined') attachTip(api, options);
    return api;
  }

  // One tooltip for every plate and log row: hovering or focusing [data-xfer] shows that record, with a countdown to
  // the maintenance that ticks while it is open. A click on a plate opens the log at that record.
  function attachTip(api, options) {
    const tooltip = options.tooltip;
    let shownId = null, ticker = 0, anchor = null;
    function place(x, y) {
      tooltip.style.left = Math.max(4, Math.min(x + 16, window.innerWidth - tooltip.offsetWidth - 8)) + 'px';
      tooltip.style.top = Math.max(4, Math.min(y + 16, window.innerHeight - tooltip.offsetHeight - 8)) + 'px';
    }
    function draw() {
      const record = api.record(shownId);
      if (!record) { hide(); return; }
      const tip = api.tip(record);
      const nodes = [make('strong', 'xfer-tip-title', tip.title)];
      for (const line of tip.lines) nodes.push(make('span', `xfer-tip-${line.kind}`, line.text));
      if (tip.countdown) {
        const box = make('span', 'xfer-tip-countdown');
        box.append(make('span', 'xfer-tip-countdown-label', tip.countdown.label), make('b', 'xfer-tip-countdown-time', countdown(tip.countdown.at - Date.now())),
          make('span', 'xfer-tip-countdown-when', tip.countdown.when));
        nodes.push(box);
      }
      if (anchor?.dataset.xferOpen !== undefined) nodes.push(make('span', 'xfer-tip-hint', 'Click for the transfer log'));
      tooltip.replaceChildren(...nodes);
    }
    function show(node, x, y) {
      const id = node.dataset.xfer;
      if (!api.record(id)) return;
      shownId = id;
      anchor = node;
      draw();
      tooltip.hidden = false;
      place(x, y);
      clearInterval(ticker);
      // Only the countdown changes: a second at a time while it shows
      ticker = setInterval(() => {
        const time = tooltip.querySelector('.xfer-tip-countdown-time');
        const record = api.record(shownId);
        const tip = record ? api.tip(record) : null;
        if (!tip || !time || !tip.countdown) { draw(); return; }
        time.textContent = countdown(tip.countdown.at - Date.now());
      }, 1000);
    }
    function hide() {
      clearInterval(ticker);
      tooltip.hidden = true;
      shownId = null;
      anchor = null;
    }
    document.addEventListener('mouseover', event => {
      const node = event.target?.closest?.('[data-xfer]');
      if (!node) { if (shownId) hide(); return; }
      if (node.dataset.xfer !== shownId || node !== anchor) show(node, event.clientX, event.clientY);
    });
    document.addEventListener('mousemove', event => { if (shownId && !tooltip.hidden) place(event.clientX, event.clientY); }, {passive: true});
    document.addEventListener('focusin', event => {
      const node = event.target?.closest?.('[data-xfer]');
      if (!node) return;
      const box = node.getBoundingClientRect();
      show(node, box.left, box.bottom);
    });
    document.addEventListener('focusout', event => { if (event.target?.closest?.('[data-xfer]')) hide(); });
    document.addEventListener('scroll', () => { if (shownId) hide(); }, {passive: true, capture: true});
    document.addEventListener('click', event => {
      const node = event.target?.closest?.('[data-xfer-open]');
      if (!node || !options.openLog) return;
      event.preventDefault();
      hide();
      options.openLog(node.dataset.xfer);
    });
  }

  return {STORE, MAINTENANCE_STORE, ACCOUNT_STORE, ACCOUNT_MEMORY, ZONE, MAINTENANCE, DAYS, SERVERS, TAB_MEMORY, PHASE_NAMES, cleanServer, keyOf, savedTime, zoneParts, zoneOffset, zoned,
    maintenanceOf, nextMaintenance, dueOf, serverLabel, characterLabel, parsePage, parseAccount, cleanRead, load, applyRead, loadAccounts, applyAccount, LIKE, evidence, likest, cleanChanges, applyChanges, locked,
    forHelper, stampOf, overlay, countdown, roughly, phase, plateOf, cardLine, tipOf, create};
})();
