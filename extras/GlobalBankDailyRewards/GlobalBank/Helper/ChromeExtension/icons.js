'use strict';
// Item icons for the Bank tab. The local host reads them from the game's own interface.fdb, in a format a
// page can't show, so they are decoded here and kept as PNG data URLs. Nothing leaves this PC.
// They're kept in this extension's IndexedDB: thousands of them would fill Chrome's extension storage, which the
// encrypted Gameforge accounts also need.
const GBIcons = (() => {
  const CACHE = 'icon:';
  const BATCH = 20;
  const DATABASE = 'gb-icons';
  const STORE = 'icons';
  const MOVED = 'iconCacheMoved';
  let opening = null;
  function database() {
    if (!opening) {
      opening = new Promise((resolve, reject) => {
        const request = indexedDB.open(DATABASE, 1);
        request.onupgradeneeded = () => request.result.createObjectStore(STORE);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      opening.catch(() => { opening = null; });
    }
    return opening;
  }
  function readCached(keys) {
    return database().then(db => new Promise(resolve => {
      const found = {};
      let left = keys.length;
      if (!left) { resolve(found); return; }
      const store = db.transaction(STORE).objectStore(STORE);
      for (const key of keys) {
        const request = store.get(key);
        request.onsuccess = () => { if (request.result) found[key] = request.result; if (!--left) resolve(found); };
        request.onerror = () => { if (!--left) resolve(found); };
      }
    }));
  }
  function writeCached(values) {
    if (!Object.keys(values).length) return Promise.resolve();
    return database().then(db => new Promise((resolve, reject) => {
      const write = db.transaction(STORE, 'readwrite');
      const store = write.objectStore(STORE);
      for (const [key, value] of Object.entries(values)) store.put(value, key);
      write.oncomplete = resolve;
      write.onerror = () => reject(write.error);
      write.onabort = () => reject(write.error);
    }));
  }
  // Icons an older version kept in Chrome's extension storage move over once, and their room is given back.
  let moving = null;
  function moveOldCache() {
    if (!moving) {
      moving = (async () => {
        if ((await chrome.storage.local.get(MOVED))[MOVED]) return;
        const everything = await chrome.storage.local.get(null);
        const old = Object.fromEntries(Object.entries(everything).filter(([key]) => key.startsWith(CACHE)));
        await writeCached(old);
        await chrome.storage.local.remove(Object.keys(old));
        await chrome.storage.local.set({[MOVED]: true});
      })().catch(() => {});
    }
    return moving;
  }

  function color565(value) {
    return [((value >> 11) & 31) * 255 / 31, ((value >> 5) & 63) * 255 / 63, (value & 31) * 255 / 31];
  }
  function colorBlock(view, at, pixels, width, x, y, fourColors) {
    const c0 = view.getUint16(at, true), c1 = view.getUint16(at + 2, true);
    const a = color565(c0), b = color565(c1);
    const palette = [a, b];
    if (fourColors || c0 > c1) {
      palette.push(a.map((v, i) => (2 * v + b[i]) / 3), a.map((v, i) => (v + 2 * b[i]) / 3));
    } else {
      palette.push(a.map((v, i) => (v + b[i]) / 2), [0, 0, 0]);
    }
    let bits = view.getUint32(at + 4, true);
    const transparent = !fourColors && c0 <= c1;
    for (let row = 0; row < 4; row++) {
      for (let col = 0; col < 4; col++) {
        const index = bits & 3;
        bits >>>= 2;
        const out = ((y + row) * width + x + col) * 4;
        if (out + 3 >= pixels.length || x + col >= width) continue;
        pixels[out] = palette[index][0];
        pixels[out + 1] = palette[index][1];
        pixels[out + 2] = palette[index][2];
        pixels[out + 3] = transparent && index === 3 ? 0 : 255;
      }
    }
  }
  function alphaBlock(view, at, pixels, width, x, y) {
    const a0 = view.getUint8(at), a1 = view.getUint8(at + 1);
    const table = [a0, a1];
    if (a0 > a1) for (let i = 1; i < 7; i++) table.push(((7 - i) * a0 + i * a1) / 7);
    else { for (let i = 1; i < 5; i++) table.push(((5 - i) * a0 + i * a1) / 5); table.push(0, 255); }
    const low = view.getUint8(at + 2) | view.getUint8(at + 3) << 8 | view.getUint8(at + 4) << 16;
    const high = view.getUint8(at + 5) | view.getUint8(at + 6) << 8 | view.getUint8(at + 7) << 16;
    for (let row = 0; row < 4; row++) {
      const bits = row < 2 ? low : high;
      for (let col = 0; col < 4; col++) {
        const shift = (row % 2) * 12 + col * 3;
        const out = ((y + row) * width + x + col) * 4;
        if (out + 3 < pixels.length && x + col < width) pixels[out + 3] = table[(bits >> shift) & 7];
      }
    }
  }
  // A picture as interface.fdb stores it: format, width, height and mip count as 32-bit numbers, then the
  // largest picture. Format 4 is BGRA, 6 is DXT1, 8 is DXT5. Returns null for anything else.
  function decode(bytes) {
    if (bytes.length < 16) return null;
    const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const format = view.getUint32(0, true), width = view.getUint32(4, true), height = view.getUint32(8, true);
    if (!width || !height || width > 1024 || height > 1024) return null;
    const pixels = new Uint8ClampedArray(width * height * 4);
    let at = 16;
    if (format === 4) {
      if (at + width * height * 4 > bytes.length) return null;
      for (let i = 0; i < width * height; i++, at += 4) {
        pixels[i * 4] = bytes[at + 2];
        pixels[i * 4 + 1] = bytes[at + 1];
        pixels[i * 4 + 2] = bytes[at];
        pixels[i * 4 + 3] = bytes[at + 3];
      }
      return {width, height, pixels};
    }
    if (format !== 6 && format !== 8) return null;
    const size = format === 6 ? 8 : 16;
    for (let y = 0; y < height; y += 4) {
      for (let x = 0; x < width; x += 4, at += size) {
        if (at + size > bytes.length) return null;
        colorBlock(view, at + size - 8, pixels, width, x, y, format === 8);
        if (format === 8) alphaBlock(view, at, pixels, width, x, y);
      }
    }
    return {width, height, pixels};
  }
  function toDataUrl(picture) {
    const canvas = document.createElement('canvas');
    canvas.width = picture.width;
    canvas.height = picture.height;
    canvas.getContext('2d').putImageData(new ImageData(picture.pixels, picture.width, picture.height), 0, 0);
    return canvas.toDataURL('image/png');
  }
  function fromBase64(text) {
    const binary = atob(text);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    return bytes;
  }
  // Names the archive has no picture for that shows here. Each look for one goes through the whole archive, so a name is
  // looked for once while the page is open.
  const without = new Set();
  // Names being looked for: {tell: everyone who wants to know, look: the look itself, url: once it's there}. A page drawn
  // again meanwhile waits for that look.
  const coming = new Map();
  let loads = 0;
  // Fetches what isn't cached yet, a batch at a time, and calls show(name, url) for each icon as it arrives.
  function load(names, send, show) {
    const own = [], looks = new Set();
    for (const name of new Set(names)) {
      if (!name || without.has(name)) continue;
      const known = coming.get(name);
      if (known?.url) show(name, known.url);
      else if (known) {
        known.tell.push(show);
        looks.add(known.look);
      } else {
        coming.set(name, {tell: [show], look: null, url: ''});
        own.push(name);
      }
    }
    if (own.length) {
      const look = fetchIcons(own, send).finally(() => { for (const name of own) coming.delete(name); });
      for (const name of own) coming.get(name).look = look;
      looks.add(look);
    }
    return Promise.all(looks);
  }
  function arrived(name, url) {
    const wanted = coming.get(name);
    wanted.url = url;
    for (const show of wanted.tell) show(name, url);
  }
  async function fetchIcons(names, send) {
    const number = ++loads;
    const keys = names.map(name => CACHE + name.toLowerCase());
    await moveOldCache();
    const cached = await readCached(keys).catch(() => ({}));
    const missing = [];
    names.forEach((name, i) => {
      if (cached[keys[i]]) arrived(name, cached[keys[i]]);
      else missing.push(name);
    });
    while (missing.length) {
      const batch = missing.splice(0, BATCH);
      const response = await send({type: 'bank-icons', names: batch, load: number, last: !missing.length});
      // There's no local host, and no game folder is chosen: that can still come
      if (response.noArchive) return;
      const found = Object.entries(response.icons || {});
      // What didn't fit into this answer. When nothing did, each of them is too big for any.
      const later = new Set(found.length && Array.isArray(response.later) ? response.later : []);
      missing.push(...later);
      const store = {}, shown = new Set();
      for (const [name, data] of found) {
        // The local host sends base64, folders.js the bytes themselves.
        const picture = decode(typeof data === 'string' ? fromBase64(data) : data);
        if (!picture) continue;
        const url = toDataUrl(picture);
        store[CACHE + name.toLowerCase()] = url;
        shown.add(name);
        arrived(name, url);
      }
      for (const name of batch) if (!shown.has(name) && !later.has(name)) without.add(name);
      // A cache that can't be written only means icons are read again next time.
      await writeCached(store).catch(() => {});
    }
  }
  return {decode, load};
})();
