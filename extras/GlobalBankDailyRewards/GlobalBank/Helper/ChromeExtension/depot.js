'use strict';
// Reads the shop's item depot page while the player has it open, and hands the items to the extension's page.
// It never fetches anything, and never keeps the page's address, which holds a private token.
(() => {
  if (!/^[a-z0-9-]+-shop-runesofmagic\.gameforge\.com$/i.test(location.hostname) || !/^\/depotitems\//.test(location.pathname)) return;
  const MAX_ITEMS = 2000;
  // Lines, and letters in all
  const MAX_OUTLINE = 500, MAX_LETTERS = 40000;
  const signature = node => node.tagName + '.' + [...node.classList].sort().join('.');
  // Without the classes that only say how a row looks right now: the lines of a striped table are one set
  const LOOK = /^(?:odd|even|alt|first|last|active|current|selected|hover|new)$/i;
  const kindOf = node => node.tagName + '.' + [...node.classList].filter(name => !LOOK.test(name)).sort().join('.');

  // The address of a picture, https only, without anything after a ?.
  function pictureOf(node) {
    const image = node.querySelector('img');
    if (!image?.src) return '';
    try {
      const url = new URL(image.src), address = url.origin + url.pathname;
      return url.protocol === 'https:' && address.length <= 500 ? address : '';
    } catch { return ''; }
  }
  function textLines(node) {
    const lines = [];
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const text = walker.currentNode.textContent.trim();
      if (text) lines.push(text);
    }
    return lines;
  }
  // Items are the biggest set of same-looking neighbours that each hold a picture and some text.
  function findRows(root) {
    let best = [];
    for (const parent of root.querySelectorAll('*')) {
      const groups = new Map();
      for (const child of parent.children) {
        if (!child.querySelector('img') || !textLines(child).length) continue;
        const key = kindOf(child);
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(child);
      }
      for (const group of groups.values()) if (group.length > best.length) best = group;
    }
    return best;
  }
  function readRow(row) {
    const lines = textLines(row);
    const image = row.querySelector('img');
    const named = lines.find(line => !/^[x×]?\s*\d+\s*[x×]?$/i.test(line) && !/^\d/.test(line));
    const counted = lines.map(line => line.match(/^[x×]?\s*(\d+)\s*[x×]?$/i) || line.match(/[x×]\s*(\d+)\b/i)).find(Boolean);
    const name = (image?.alt || image?.title || named || lines[0] || '').trim();
    return {name: name.slice(0, 120), count: counted ? Math.min(Math.max(Number(counted[1]), 1), 1e9) : 1, picture: pictureOf(row)};
  }
  function readItems() {
    return findRows(document.body).slice(0, MAX_ITEMS).map(readRow).filter(item => item.name);
  }
  // The page's shape, for working out a page this doesn't read yet: tags and class names only, so no names, items or links.
  function outline() {
    const lines = [];
    const walk = (node, depth) => {
      if (lines.length >= MAX_OUTLINE || ['SCRIPT', 'STYLE', 'SVG', 'NOSCRIPT'].includes(node.tagName)) return;
      lines.push(' '.repeat(depth) + signature(node).toLowerCase());
      for (const child of node.children) walk(child, depth + 1);
    };
    walk(document.body, 0);
    return lines.join('\n').slice(0, MAX_LETTERS);
  }
  function serverName() {
    const spans = [...(document.querySelector('.welcome')?.querySelectorAll(':scope > span') || [])];
    return spans.find(span => !span.querySelector('a'))?.textContent?.trim().slice(0, 120) || '';
  }
  // The page may still be filling in its list, and an empty one would take the place of the items seen last time: it
  // counts once it stayed empty for a while
  const EMPTY_WAIT = 3000;
  let timer = 0, due = 0, last = '', emptySince = 0;
  // The page is read at most that often however busy it is; what comes sooner wins
  function later(ms) {
    const at = Date.now() + ms;
    if (timer && due <= at) return;
    clearTimeout(timer);
    due = at;
    timer = setTimeout(() => { timer = 0; report(); }, ms);
  }
  // Once the extension was reloaded nobody takes a report from this page any more
  const active = () => { try { return !!chrome.runtime?.id; } catch { return false; } };
  const observer = new MutationObserver(() => { if (active()) later(500); else stop(); });
  function stop() {
    clearTimeout(timer);
    observer.disconnect();
  }
  function report() {
    if (!active()) { stop(); return; }
    const items = readItems();
    if (items.length) emptySince = 0;
    else {
      emptySince ||= Date.now();
      const left = emptySince + EMPTY_WAIT - Date.now();
      if (left > 0) { later(left); return; }
    }
    const text = JSON.stringify(items), before = last;
    if (text === last) return;
    last = text;
    // Not taken: sent again with the page's next change
    const again = () => { if (last === text) last = before; };
    try {
      chrome.runtime.sendMessage({type: 'depot-items', server: serverName(), items, outline: outline()}).then(answer => { if (!answer?.ok) again(); }, again);
    } catch { again(); }
  }
  observer.observe(document.body, {childList: true, subtree: true});
  report();
})();
