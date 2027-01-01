'use strict';
// The Bank tab on a PC without the local host: reads the save files and icons straight from folders the
// player picks, the same way GlobalBank-Data.ps1 does. It only reads. Nothing leaves this PC.
const GBFolders = (() => {
  const DATABASE = 'gbFolders';
  const STORE = 'kept';
  const HEADS_AT_ONCE = 256;
  const HEAD_BYTES = 320;

  // The save files are read byte for byte (Latin-1). Names the game wrote as UTF-8 are decoded here.
  function bytesToRaw(bytes) {
    const parts = [];
    for (let at = 0; at < bytes.length; at += 32768) parts.push(String.fromCharCode.apply(null, bytes.subarray(at, at + 32768)));
    return parts.join('');
  }
  const utf8 = new TextDecoder('utf-8', {fatal: true});
  function readable(raw, otherwise = () => raw) {
    if (!raw || !/[\x80-\xff]/.test(raw)) return raw || '';
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
    try { return utf8.decode(bytes); } catch { return otherwise(); }
  }
  // The same for a whole list of records at once. The separators are plain letters, so what's valid as a whole is valid in
  // each part. Where a letter was cut in half (Global Bank before 1.6.16), only the part that has it stays as it was.
  const readableRecords = (raw, separators) => readable(raw, () => raw.replace(new RegExp(`[^${separators}]+`, 'g'), part => readable(part)));
  function number(text) {
    const value = Number(text);
    return Number.isSafeInteger(value) ? value : 0;
  }
  // What a line such as  GlobalBank_Char = "..."  holds, still escaped as the file has it
  function savedString(text, name) {
    const start = name + ' = "';
    let at = text.startsWith(start) ? 0 : text.indexOf('\n' + start);
    if (at < 0) return null;
    at += (text[at] === '\n' ? 1 : 0) + start.length;
    for (let end = at; end < text.length; end++) {
      if (text[end] === '\\') end++;
      else if (text[end] === '\r' || text[end] === '\n') return null;
      else if (text[end] === '"') return text.slice(at, end);
    }
    return null;
  }
  const list = text => (text ? text.split(';') : []);
  // GB1~name~class~level~gold~bagSlots~bankSlots~bankSeen~time, then these records, all joined by backticks, into the
  // character GlobalBank.json would hold:
  //   C~class~level, S~server, T~class token, R~the account's characters, L~steam, M~currency~amount~name
  //   A~when Global Bank first saw it on its server~o when it was there before that
  //   F~name~server~when, for each transfer: who it was until then, the newest first
  //   B or K~slot~count~id~name~icon[~1 if bound][~ST~stats, or a piece of gear's details]
  //   W~how many are worn, then E~slot~count~place~name~icon~durability~most~quality for each
  function snapshot(text, saved) {
    if (!text || !text.startsWith('GB1~')) return null;
    const records = readableRecords(text, '~`;').split('`');
    const head = records[0].split('~');
    if (!head[1]) return null;
    const character = {name: head[1], class: head[2] || '', classes: [], server: '', classToken: '', roster: [], currencies: [], level: number(head[3]), gold: number(head[4]),
      bagSlots: number(head[5]), bankSlots: number(head[6]), bankSeen: head[7] === '1', saved, note: '', dailyLogin: null, accountId: null, bag: [], bank: [], equip: null, mail: null};
    for (const record of records.slice(1)) {
      const field = record.split('~');
      const [tag, first] = field;
      if ((tag === 'B' || tag === 'K') && field.length >= 4) {
        (tag === 'B' ? character.bag : character.bank).push({slot: number(first), count: Math.max(1, number(field[2])), id: field[3],
          name: field[4] || '', icon: field[5] || '', ...(field[6] === '1' ? {bound: true} : {}),
          ...(field.length >= 9 && field[7] === 'ST' ? {stats: list(field[8])} : {}),
          ...(field.length >= 15 ? {gear: {dura: number(field[7]), maxDura: number(field[8]), plus: number(field[9]), tier: number(field[10]), freeSlots: number(field[11]),
            stats: list(field[12]), runes: list(field[13]), color: field[14]}} : {})});
      } else if (tag === 'W') character.equip ||= [];
      else if (tag === 'E' && character.equip && field.length >= 9) {
        character.equip.push({slot: number(first), where: field[3], count: Math.max(1, number(field[2])), name: field[4], icon: field[5],
          dura: number(field[6]), maxDura: number(field[7]), quality: number(field[8])});
      } else if (tag === 'C' && first && number(field[2]) > 0) character.classes.push({name: first, level: number(field[2])});
      else if (tag === 'S' && first) character.server = first;
      else if (tag === 'T' && first) character.classToken = first;
      else if (tag === 'R' && first) character.roster = list(first);
      else if (tag === 'L' && first === 'steam') character.steam = true;
      else if (tag === 'A' && field.length >= 3) Object.assign(character, {since: number(first), before: field[2] === 'o'});
      else if (tag === 'F' && first && field.length >= 4) (character.former ||= []).push({name: first, server: field[2], at: number(field[3])});
      else if (tag === 'M' && first && number(field[2]) > 0) character.currencies.push({key: first, amount: number(field[2]), name: field[3] || ''});
    }
    return character;
  }
  // <B, K or E><slot>~<lines> joined by backticks; lines joined by ^, and fields by =
  function tipsFrom(text) {
    const tips = {};
    for (const record of readableRecords(text || '', '~`^=').split('`')) {
      const at = record.indexOf('~');
      if (at > 0) tips[record.slice(0, at)] = record.slice(at + 1).split('^').map(line => line.split('='));
    }
    return tips;
  }
  // The mailbox when it was last open (I~when, then an N record for each mail) and the mail this character sent (O records)
  function mailFrom(text) {
    if (!text) return null;
    const mail = {read: 0, inbox: null, sent: []};
    for (const record of readableRecords(text, '~`').split('`')) {
      const field = record.split('~');
      if (field[0] === 'I' && field.length >= 2) {
        mail.read = number(field[1]);
        mail.inbox = [];
      } else if (field[0] === 'N' && field.length >= 9 && mail.inbox) {
        mail.inbox.push({from: field[1], subject: field[2], gold: number(field[3]), diamonds: number(field[4]), cod: number(field[5]), items: number(field[6]),
          minutes: number(field[7]), unread: field[8].startsWith('u'), returned: field[8].endsWith('r')});
      } else if (field[0] === 'O' && field.length >= 8) {
        mail.sent.push({at: number(field[1]), to: field[2], subject: field[3], gold: number(field[4]), diamonds: number(field[5]), cod: number(field[6]), items: field[7],
          ...(field.length >= 10 ? {send: number(field[8]), details: field[9]} : {})});
      }
    }
    return mail;
  }
  function localTime(milliseconds) {
    const date = new Date(milliseconds);
    const two = value => String(value).padStart(2, '0');
    return `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())} ${two(date.getHours())}:${two(date.getMinutes())}`;
  }
  // What tells a character apart: the game has one save folder per name, and names repeat between servers
  const keyOf = character => (character.server ? `${character.name} (${character.server})` : character.name);
  // What a save file, {folder, text, time}, holds: its characters, notes and removals
  function readSave({folder, text, time}) {
    const read = {folder, time, characters: [], notes: [], removed: []};
    const saved = localTime(time);
    const add = (character, undated) => {
      const key = keyOf(character);
      if (!read.characters.some(entry => entry.key === key)) read.characters.push({key, folder, saved: character.saved, undated, character});
    };
    const own = snapshot(savedString(text, 'GlobalBank_Char'), saved);
    if (own) {
      const tips = tipsFrom(savedString(text, 'GlobalBank_Tips'));
      for (const [place, tag] of [['bag', 'B'], ['bank', 'K'], ['equip', 'E']]) {
        for (const item of own[place] || []) if (tips[tag + item.slot]) item.tip = tips[tag + item.slot];
      }
      own.mail = mailFrom(savedString(text, 'GlobalBank_Mail'));
      add(own, false);
    }
    // The same name on other servers shares this file. A copy that doesn't say when it was made has only the file's
    // time, and that is the time of the character above.
    for (const raw of (savedString(text, 'GlobalBank_Others') || '').split(/`(?=GB1~)/)) {
      const made = raw.split('`', 1)[0].split('~')[8] || '';
      const undated = !/^\d{4}-\d\d-\d\d /.test(made);
      const other = snapshot(raw, undated ? saved : made);
      if (other) add(other, undated);
    }
    for (const record of (savedString(text, 'GlobalBank_Notes') || '').split('`')) {
      const [name, version, note] = record.split('~');
      if (name && /^\d+$/.test(version || '')) read.notes.push({name: readable(name), version: Number(version), text: readable(note)});
    }
    for (const record of (savedString(text, 'GlobalBank_Removed') || '').split('`')) {
      const [name, stamp] = record.split('~');
      // A database written on a Finnish Windows before Global Bank 1.6.16 said 08.12, and the game kept that
      if (name && stamp) read.removed.push({name: readable(name), stamp: stamp.replace(/^(\d{4}-\d\d-\d\d \d\d)\.(\d\d)$/, '$1:$2')});
    }
    return read;
  }
  // What readSave() found in every file, into the characters to show. The same rules as the helper: notes with the highest
  // version win, then the newest file, and go along with a transfer; a character comes from its own file before another one's,
  // then from the newest; and one that was removed in game stays out unless it has saved since.
  function together(files, excluded = new Set()) {
    const small = name => name.toLowerCase();
    const hidden = new Set([...excluded].map(small));
    const notes = new Map(), removed = new Map(), best = new Map();
    const isOwn = entry => small(entry.folder) === small(entry.character.name);
    for (const file of files) {
      if (hidden.has(small(file.folder))) continue;
      for (const entry of file.characters) {
        if (hidden.has(small(entry.character.name))) continue;
        const have = best.get(entry.key);
        if (!have || (isOwn(entry) === isOwn(have) ? entry.saved > have.saved : isOwn(entry))) best.set(entry.key, entry);
      }
      for (const {name, version, text} of file.notes) {
        const have = notes.get(small(name));
        if (!have || version > have.version || (version === have.version && file.time > have.time)) notes.set(small(name), {version, time: file.time, text});
      }
      for (const {name, stamp} of file.removed) if (!removed.has(small(name)) || stamp > removed.get(small(name))) removed.set(small(name), stamp);
    }
    const isGone = entry => [entry.key, entry.folder].some(name => removed.has(small(name)) && (entry.undated || entry.saved <= removed.get(small(name))));
    // Its old name's note is its own, unless somebody has logged in under that name there since
    const wasIt = (was, entry) => {
      const old = best.get(keyOf(was));
      return !old || old.undated || old.saved <= (was.at ? localTime(was.at * 1000) : entry.saved);
    };
    const noteOf = entry => [entry.key, entry.character.name, ...(entry.character.former || []).filter(was => wasIt(was, entry)).flatMap(was => [keyOf(was), was.name])]
      .map(name => notes.get(small(name))).find(Boolean)?.text || '';
    return [...best.values()].filter(entry => !isGone(entry)).map(entry => ({...entry.character, note: noteOf(entry), ...(entry.undated ? {undated: true} : {})}))
      .sort((a, b) => a.name.localeCompare(b.name));
  }
  const charactersFrom = (saves, excluded) => together(saves.map(readSave), excluded);

  function iconKey(name) {
    const key = String(name).replaceAll('/', '\\').replace(/^\\+/, '').toLowerCase();
    return /^interface\\icons\\[a-z0-9_\-\\. ]+$/.test(key) && !key.includes('..') ? `${key}.dds` : null;
  }
  // interface.fdb: magic, entry count, then 16 bytes for each entry ending in where it starts. Its index has no
  // names, so every entry's head is read once to find the item icons.
  async function iconIndex(file) {
    const start = new DataView(await file.slice(0, 8).arrayBuffer());
    const count = start.getUint32(4, true);
    const table = new DataView(await file.slice(8, 8 + count * 16).arrayBuffer());
    const index = {};
    const readHead = async at => {
      const head = new DataView(await file.slice(at, at + HEAD_BYTES).arrayBuffer());
      if (head.byteLength < 32) return;
      const length = head.getInt32(28, true);
      if (length <= 0 || 32 + length > head.byteLength) return;
      const name = bytesToRaw(new Uint8Array(head.buffer, 32, length)).replace(/\0+$/, '').toLowerCase();
      if (name.startsWith('interface\\icons\\')) index[name] = [at + 32 + length, head.getInt32(16, true), head.getInt32(8, true)];
    };
    for (let i = 0; i < count; i += HEADS_AT_ONCE) {
      const waiting = [];
      for (let j = i; j < Math.min(count, i + HEADS_AT_ONCE); j++) waiting.push(readHead(table.getUint32(j * 16 + 12, true)));
      await Promise.all(waiting);
    }
    return index;
  }
  // One icon as icons.js decodes it: the picture's 16-byte head, then its largest picture. Packing method 3 is zlib
  // and 0 is none; anything else returns null and the page shows initials.
  async function readIcon(file, [at, packed, method]) {
    if ((method !== 3 && method !== 0) || packed > 2097152) return null;
    const head = new Uint8Array(await file.slice(at, at + 16).arrayBuffer());
    if (head.length < 16) return null;
    const view = new DataView(head.buffer);
    const format = view.getUint32(0, true), width = view.getUint32(4, true), height = view.getUint32(8, true);
    if (width > 1024 || height > 1024) return null;
    const across = Math.ceil(width / 4), down = Math.ceil(height / 4);
    const wanted = {4: width * height * 4, 6: across * down * 8, 8: across * down * 16}[format];
    if (!wanted) return null;
    const plain = new Uint8Array(16 + wanted);
    plain.set(head);
    const body = file.slice(at + 16, at + 16 + packed);
    let stream = body.stream();
    if (method === 3) stream = stream.pipeThrough(new DecompressionStream('deflate'));
    const reader = stream.getReader();
    let filled = 16;
    while (filled < plain.length) {
      const {done, value} = await reader.read();
      if (done) break;
      plain.set(value.subarray(0, plain.length - filled), filled);
      filled += value.length;
    }
    reader.cancel().catch(() => {});
    return filled < plain.length ? null : plain;
  }

  // Where the picked folders are kept. Chrome can keep a folder only in IndexedDB.
  function openDatabase() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(DATABASE, 1);
      request.onupgradeneeded = () => request.result.createObjectStore(STORE);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }
  async function keep(key, value) {
    const database = await openDatabase();
    await new Promise((resolve, reject) => {
      const write = database.transaction(STORE, 'readwrite');
      write.objectStore(STORE).put(value, key);
      write.oncomplete = resolve;
      write.onerror = () => reject(write.error);
    });
    database.close();
  }
  async function kept(key) {
    const database = await openDatabase();
    const value = await new Promise((resolve, reject) => {
      const read = database.transaction(STORE).objectStore(STORE).get(key);
      read.onsuccess = () => resolve(read.result);
      read.onerror = () => reject(read.error);
    });
    database.close();
    return value;
  }

  async function looksLikeSaves(folder) {
    for await (const [, entry] of folder.entries()) {
      if (entry.kind !== 'directory') continue;
      try { await entry.getFileHandle('SaveVariables.lua'); return true; } catch { /* the next one */ }
    }
    return false;
  }
  async function iconFile(game) {
    return (await (await game.getDirectoryHandle('fdb')).getFileHandle('interface.fdb')).getFile();
  }
  async function looksLikeGame(folder) {
    try { await iconFile(folder); return true; } catch { return false; }
  }
  const PICKS = {
    saves: {id: 'gbsaves', startIn: 'documents', check: looksLikeSaves, wrong: "That isn't it: it has no character folders with a SaveVariables.lua. Look for Documents\\Runes of Magic."},
    game: {id: 'gbgame', check: looksLikeGame, wrong: "That isn't it: it has no fdb\\interface.fdb. Pick the folder Runes of Magic is installed in."},
  };
  // Returns the folder's name, or null if the player closed the window. Needs a click on the page.
  async function choose(kind) {
    const pick = PICKS[kind];
    let folder;
    try {
      folder = await showDirectoryPicker({id: pick.id, mode: 'read', ...(pick.startIn ? {startIn: pick.startIn} : {})});
    } catch (error) {
      if (error.name === 'AbortError') return null;
      throw error;
    }
    if (!await pick.check(folder)) throw new Error(pick.wrong);
    await keep(kind, folder);
    return folder.name;
  }
  // For each kind: {name, access}, where access is 'granted', or 'prompt' when Chrome needs a click to allow it again.
  async function state() {
    const result = {};
    for (const kind of Object.keys(PICKS)) {
      const folder = await kept(kind);
      result[kind] = folder ? {name: folder.name, access: await folder.queryPermission({mode: 'read'})} : null;
    }
    return result;
  }
  // Needs a click on the page.
  async function allowAgain() {
    for (const kind of Object.keys(PICKS)) {
      const folder = await kept(kind);
      if (folder) await folder.requestPermission({mode: 'read'});
    }
  }
  async function usable(kind) {
    const folder = await kept(kind);
    return folder && await folder.queryPermission({mode: 'read'}) === 'granted' ? folder : null;
  }
  async function readExcluded(game) {
    if (!game) return new Set();
    try {
      const helper = await (await game.getDirectoryHandle('interface')).getDirectoryHandle('GlobalBankHelper');
      const file = await (await helper.getFileHandle('ExcludedCharacters.json')).getFile();
      const names = JSON.parse(await file.text()).names;
      return new Set(Array.isArray(names) ? names.map(String) : []);
    } catch (error) {
      // Without that file nobody is excluded; with one that can't be read, nobody knows who
      if (error.name === 'NotFoundError') return new Set();
      throw new Error('Cannot read ExcludedCharacters.json, the characters you stopped tracking. Try again in a moment.');
    }
  }
  // What each save file held, by folder. A file is read again only when its size or date changed: with thousands of
  // characters, coming back to the page only looks at those. One the game is writing right now counts as busy: what it
  // held before stays, and the next read picks it up.
  const files = new Map();
  const AT_ONCE = 16;
  const WRITING = 2000;
  let lastRead = null;
  let reads = 0;
  async function readCharacters() {
    const folder = await usable('saves');
    if (!folder) throw new Error('Chrome needs your OK to read your save folder: use the buttons under Connection.');
    const waiting = [];
    for await (const [name, entry] of folder.entries()) if (entry.kind === 'directory') waiting.push([name, entry]);
    const here = new Set();
    let busy = 0;
    const next = async () => {
      for (let item; (item = waiting.pop());) {
        const [name, entry] = item;
        let handle;
        try { handle = await entry.getFileHandle('SaveVariables.lua'); } catch { continue; }
        here.add(name);
        try {
          const file = await handle.getFile();
          const stamp = `${file.size}:${file.lastModified}`, have = files.get(name);
          if (have?.stamp === stamp) continue;
          const age = Date.now() - file.lastModified;
          if (have && age >= 0 && age < WRITING) { busy++; continue; }
          files.set(name, {stamp, ...readSave({folder: name, text: bytesToRaw(new Uint8Array(await file.arrayBuffer())), time: file.lastModified})});
        } catch { busy++; }
      }
    };
    await Promise.all(Array.from({length: AT_ONCE}, next));
    for (const name of [...files.keys()]) if (!here.has(name)) files.delete(name);
    const excluded = await readExcluded(await usable('game'));
    const all = [...files.values()].sort((a, b) => (a.folder < b.folder ? -1 : 1));
    const stamp = JSON.stringify([all.map(file => [file.folder, file.stamp]), [...excluded].sort()]);
    if (lastRead?.stamp !== stamp) {
      const characters = together(all, excluded);
      lastRead = {stamp, count: characters.length, written: String(++reads), json: JSON.stringify({made: localTime(Date.now()), characters})};
    }
    return {...lastRead, busy};
  }
  let icons = null;
  async function readIcons(names) {
    const game = await usable('game');
    if (!game) return null;
    const file = await iconFile(game);
    const stamp = `${file.size}:${file.lastModified}`;
    if (!icons || icons.stamp !== stamp) {
      const saved = await kept('iconIndex');
      icons = saved?.stamp === stamp ? saved : {stamp, index: await iconIndex(file)};
      if (icons !== saved) await keep('iconIndex', icons).catch(() => {});
    }
    const found = {};
    for (const name of names) {
      const entry = icons.index[iconKey(name)];
      if (!entry) continue;
      const picture = await readIcon(file, entry).catch(() => null);
      if (picture) found[name] = picture;
    }
    return found;
  }
  // Takes the same requests the local host does, for the Bank tab's needs.
  async function answer(message) {
    if (message.type === 'bank-icons') {
      const found = await readIcons(message.names);
      return found ? {ok: true, icons: found} : {ok: true, icons: {}, noArchive: true};
    }
    const {json, count, busy, written} = await readCharacters();
    if (message.type === 'bank-data') return {ok: true, json, total: json.length, written};
    const some = (n, one, more) => `${n} ${n === 1 ? one : more}`;
    return {ok: true, output: `Read ${some(count, 'character', 'characters')} from your save files.${busy ? ` The game is still writing ${some(busy, 'file', 'files')}, so try again in a moment.` : ''}`};
  }
  return {choose, state, allowAgain, usable, answer, bytesToRaw, savedString, snapshot, charactersFrom, tipsFrom, mailFrom, iconKey, iconIndex, readIcon};
})();
