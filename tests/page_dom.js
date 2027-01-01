'use strict';
// A small browser for the tests of the Chrome extension's pages: enough of a page to load control.html with its own
// scripts in their order, click, type and let time pass. Nothing here draws: sizes are 0 unless a test sets them.
//
//   const {Browser} = require('./page_dom.js');
//   const browser = new Browser({answers: {'bank-data': message => ({json: '…', total: 1})}});
//   const page = await browser.open();
//   await page.click('gf-lock');
//
// Time only passes through page.tick(ms) (and a little for each message, so replies come in the order Chrome gives them).
// browser.hold('encrypt') makes the page's calls of crypto.subtle.encrypt wait until the function it returns is called,
// and browser.hold('storage events') what Chrome tells the pages about changes in its storage.
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const {File} = require('node:buffer');

// Another copy of the extension can be tried with GB_PAGE_FOLDER
const FOLDER = process.env.GB_PAGE_FOLDER || path.join(__dirname, '../Interface/AddOns/CherrysKit/GlobalBank/Helper/ChromeExtension');
const VOID = new Set(['area', 'br', 'col', 'hr', 'img', 'input', 'link', 'meta', 'source', 'wbr']);
const RAW = new Set(['script', 'style']);
const ENTITIES = {amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: '\u00a0', hellip: '\u2026', times: '\u00d7', middot: '\u00b7', rsquo: '\u2019', mdash: '\u2014', ndash: '\u2013'};
const decode = text => text.replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (all, name) => {
  if (name[0] === '#') return String.fromCodePoint(name[1].toLowerCase() === 'x' ? parseInt(name.slice(2), 16) : parseInt(name.slice(1), 10));
  if (!(name in ENTITIES)) throw new Error(`page_dom.js doesn't know the entity ${all}`);
  return ENTITIES[name];
});
const encode = text => text.replace(/[&<>]/g, letter => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[letter]));

// ---------------------------------------------------------------- selectors
const COMPOUND = /^(?:(\*|[a-z][a-z0-9-]*)|#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:([~^$*|]?=)(?:"([^"]*)"|'([^']*)'|([\w-]+)))?\]|:(disabled|checked|scope|not\(((?:[^()]|\([^()]*\))*)\)))/i;
const parsed = new Map();
function parseSelector(text) {
  if (parsed.has(text)) return parsed.get(text);
  const list = [];
  for (const part of splitTop(text, ',')) {
    const steps = [];
    let rest = part.trim(), how = ' ';
    while (rest) {
      const tests = [];
      for (let found; (found = COMPOUND.exec(rest)); rest = rest.slice(found[0].length)) {
        const [, tag, id, name, attribute, operator, double, single, bare, pseudo, inner] = found;
        const value = double ?? single ?? bare;
        if (tag) { if (tag !== '*') tests.push(node => node.localName === tag.toLowerCase()); }
        else if (id) tests.push(node => node.id === id);
        else if (name) tests.push(node => node.classList.contains(name));
        else if (attribute) {
          if (operator && operator !== '=' && operator !== '^=') throw new Error(`page_dom.js can't do ${text}`);
          tests.push(node => (node.hasAttribute(attribute) && (!operator || (operator === '=' ? node.getAttribute(attribute) === value : node.getAttribute(attribute).startsWith(value)))));
        } else if (pseudo === 'disabled') tests.push(node => !!node.disabled);
        else if (pseudo === 'checked') tests.push(node => !!node.checked);
        else if (pseudo === 'scope') tests.push((node, scope) => node === scope);
        else {
          const not = parseSelector(inner);
          tests.push((node, scope) => !matches(node, not, scope));
        }
        if (!rest.slice(found[0].length)) { rest = ''; break; }
      }
      steps.push({how, tests});
      const next = /^\s*([>\s])\s*/.exec(rest);
      if (rest && !next) throw new Error(`page_dom.js can't read the selector ${text}`);
      if (next) { how = next[0].includes('>') ? '>' : ' '; rest = rest.slice(next[0].length); }
    }
    list.push(steps);
  }
  parsed.set(text, list);
  return list;
}
function splitTop(text, mark) {
  const parts = [];
  let depth = 0, from = 0;
  for (let at = 0; at < text.length; at++) {
    if ('(['.includes(text[at])) depth++;
    else if (')]'.includes(text[at])) depth--;
    else if (text[at] === mark && !depth) { parts.push(text.slice(from, at)); from = at + 1; }
  }
  return parts.concat(text.slice(from));
}
function matchesSteps(node, steps, at, scope) {
  if (!steps[at].tests.every(test => test(node, scope))) return false;
  if (!at) return true;
  if (steps[at].how === '>') return !!node.parentElement && matchesSteps(node.parentElement, steps, at - 1, scope);
  for (let up = node.parentElement; up; up = up.parentElement) if (matchesSteps(up, steps, at - 1, scope)) return true;
  return false;
}
const matches = (node, list, scope) => list.some(steps => matchesSteps(node, steps, steps.length - 1, scope));

// ---------------------------------------------------------------- nodes
class Listeners {
  addEventListener(type, run, options) {
    const capture = options === true || !!options?.capture;
    this.listeners ??= [];
    if (!this.listeners.some(item => item.type === type && item.run === run && item.capture === capture)) this.listeners.push({type, run, capture, once: !!options?.once});
  }
  removeEventListener(type, run, options) {
    const capture = options === true || !!options?.capture;
    this.listeners = (this.listeners || []).filter(item => !(item.type === type && item.run === run && item.capture === capture));
  }
  hear(event, capture) {
    for (const item of [...(this.listeners || [])]) {
      if (item.type !== event.type || (capture !== null && item.capture !== capture)) continue;
      if (item.once) this.removeEventListener(item.type, item.run, item.capture);
      event.currentTarget = this;
      item.run.call(this, event);
      if (event.stoppedNow) return;
    }
  }
}
class Text {
  constructor(text) { this.data = String(text); this.parentNode = null; }
  get textContent() { return this.data; }
  set textContent(text) { this.data = String(text); }
  get parentElement() { return this.parentNode; }
  get outerHTML() { return encode(this.data); }
}
class ClassList {
  constructor(node) { this.node = node; }
  get list() { return this.node.className.split(/\s+/).filter(Boolean); }
  contains(name) { return this.list.includes(name); }
  add(...names) { this.node.className = [...new Set([...this.list, ...names])].join(' '); }
  remove(...names) { this.node.className = this.list.filter(name => !names.includes(name)).join(' '); }
  toggle(name, on = !this.contains(name)) { if (on) this.add(name); else this.remove(name); return !!on; }
  [Symbol.iterator]() { return this.list[Symbol.iterator](); }
}
const camel = name => name.replace(/-([a-z])/g, (all, letter) => letter.toUpperCase());
const dashed = name => name.replace(/[A-Z]/g, letter => '-' + letter.toLowerCase());
const styleOf = () => new Proxy({}, {
  get: (kept, name) => (name === 'setProperty' ? (key, value) => { kept[camel(key)] = String(value); } : name === 'getPropertyValue' ? key => kept[camel(key)] ?? ''
    : name === 'removeProperty' ? key => { delete kept[camel(key)]; } : kept[name] ?? ''),
  set: (kept, name, value) => { kept[name] = String(value); return true; },
});

class Element extends Listeners {
  constructor(document, tag) {
    super();
    this.ownerDocument = document;
    this.localName = tag.toLowerCase();
    this.tagName = tag.toUpperCase();
    this.nodeType = 1;
    this.attributes = new Map();
    this.childNodes = [];
    this.parentNode = null;
    this.style = styleOf();
    this.classList = new ClassList(this);
    this.dataset = new Proxy(this, {
      get: (node, name) => (typeof name === 'string' ? node.getAttribute('data-' + dashed(name)) ?? undefined : undefined),
      set: (node, name, value) => { node.setAttribute('data-' + dashed(name), value); return true; },
      has: (node, name) => node.hasAttribute('data-' + dashed(name)),
      deleteProperty: (node, name) => { node.removeAttribute('data-' + dashed(name)); return true; },
      ownKeys: node => [...node.attributes.keys()].filter(name => name.startsWith('data-')).map(name => camel(name.slice(5))),
      getOwnPropertyDescriptor: (node, name) => ({value: node.getAttribute('data-' + dashed(name)), enumerable: true, configurable: true}),
    });
    this.scrollTop = this.scrollLeft = 0;
    this.offsetWidth = this.offsetHeight = this.clientWidth = this.clientHeight = this.scrollHeight = this.scrollWidth = 0;
  }
  // attributes
  getAttribute(name) { return this.attributes.has(name) ? this.attributes.get(name) : null; }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  removeAttribute(name) { this.attributes.delete(name); }
  hasAttribute(name) { return this.attributes.has(name); }
  toggleAttribute(name, on = !this.hasAttribute(name)) { if (on) this.setAttribute(name, ''); else this.removeAttribute(name); return on; }
  // tree
  get children() { return this.childNodes.filter(node => node instanceof Element); }
  get childElementCount() { return this.children.length; }
  get parentElement() { return this.parentNode instanceof Element ? this.parentNode : null; }
  get firstChild() { return this.childNodes[0] || null; }
  get lastChild() { return this.childNodes.at(-1) || null; }
  get firstElementChild() { return this.children[0] || null; }
  get lastElementChild() { return this.children.at(-1) || null; }
  get nextElementSibling() { const all = this.parentElement?.children || []; return all[all.indexOf(this) + 1] || null; }
  get previousElementSibling() { const all = this.parentElement?.children || []; return all[all.indexOf(this) - 1] || null; }
  get isConnected() { return this.ownerDocument.documentElement.contains(this); }
  contains(node) { for (let at = node; at; at = at.parentNode) if (at === this) return true; return false; }
  // Taken out of the page: a field in it loses the focus, as in a browser
  removed(node) {
    const active = this.ownerDocument.focused;
    if (active && node instanceof Element && node.contains(active)) this.ownerDocument.focused = null;
  }
  insertBefore(node, before) {
    if (!(node instanceof Element) && !(node instanceof Text)) node = new Text(node);
    if (node instanceof Element && node.contains(this)) throw new Error('A node can\'t go into itself');
    node.remove?.();
    if (node instanceof Text && node.parentNode) node.parentNode.childNodes.splice(node.parentNode.childNodes.indexOf(node), 1);
    const at = before ? this.childNodes.indexOf(before) : this.childNodes.length;
    if (at < 0) throw new Error('The node to insert before isn\'t a child');
    this.childNodes.splice(at, 0, node);
    node.parentNode = this;
    return node;
  }
  appendChild(node) { return this.insertBefore(node, null); }
  append(...nodes) { for (const node of nodes) this.insertBefore(node, null); }
  prepend(...nodes) { const first = this.firstChild; for (const node of nodes) this.insertBefore(node, first); }
  before(...nodes) { for (const node of nodes) this.parentNode.insertBefore(node, this); }
  after(...nodes) { const next = this.parentNode.childNodes[this.parentNode.childNodes.indexOf(this) + 1] || null; for (const node of nodes) this.parentNode.insertBefore(node, next); }
  remove() {
    if (!this.parentNode) return;
    const parent = this.parentNode;
    parent.childNodes.splice(parent.childNodes.indexOf(this), 1);
    this.parentNode = null;
    this.removed(this);
  }
  removeChild(node) { if (node.parentNode !== this) throw new Error('Not a child'); node.remove(); return node; }
  replaceChildren(...nodes) {
    for (const node of [...this.childNodes]) { node.parentNode = null; this.removed(node); }
    this.childNodes = [];
    this.append(...nodes);
  }
  get textContent() { return this.childNodes.map(node => node.textContent).join(''); }
  set textContent(text) { this.replaceChildren(...(String(text ?? '') ? [String(text)] : [])); }
  get innerHTML() { return this.childNodes.map(node => node.outerHTML).join(''); }
  set innerHTML(text) {
    this.replaceChildren();
    parseInto(this, String(text));
  }
  get outerHTML() {
    const names = [...this.attributes].map(([name, value]) => (value === '' ? ` ${name}` : ` ${name}="${encode(value).replace(/"/g, '&quot;')}"`)).join('');
    return `<${this.localName}${names}>` + (VOID.has(this.localName) ? '' : `${this.innerHTML}</${this.localName}>`);
  }
  *descendants() { for (const node of this.children) { yield node; yield* node.descendants(); } }
  querySelectorAll(selector) { const list = parseSelector(selector); return [...this.descendants()].filter(node => matches(node, list, this)); }
  querySelector(selector) { const list = parseSelector(selector); for (const node of this.descendants()) if (matches(node, list, this)) return node; return null; }
  matches(selector) { return matches(this, parseSelector(selector), this); }
  closest(selector) { const list = parseSelector(selector); for (let node = this; node; node = node.parentElement) if (matches(node, list, this)) return node; return null; }
  // Whether it shows: nothing around it is hidden, and it's not in a closed menu
  get shown() {
    for (let node = this; node; node = node.parentElement) {
      if (node.hidden) return false;
      const parent = node.parentElement;
      if (parent?.localName === 'details' && !parent.open && node.localName !== 'summary') return false;
      if (node.localName === 'dialog' && !node.open) return false;
    }
    return this.isConnected;
  }
  get offsetParent() { return this.shown ? this.parentElement : null; }
  getBoundingClientRect() { return {left: 0, top: 0, right: this.offsetWidth, bottom: this.offsetHeight, width: this.offsetWidth, height: this.offsetHeight, x: 0, y: 0}; }
  scrollIntoView() { this.ownerDocument.scrolledTo = this; }
  // forms
  get value() {
    if (this.localName === 'select') return this.options.find(option => option.selected)?.value ?? '';
    if (this.localName === 'option') return this.getAttribute('value') ?? this.textContent;
    if (this.localName === 'textarea') return this.typed ?? this.textContent;
    return this.typed ?? this.getAttribute('value') ?? '';
  }
  set value(value) {
    if (this.localName === 'select') { for (const option of this.options) option.selected = option.value === String(value); }
    else if (this.localName === 'option') this.setAttribute('value', value);
    else {
      let text = String(value ?? '');
      if (this.type === 'time') text = /^\d\d:\d\d$/.test(text) ? text : '';
      if (this.type === 'number') text = text !== '' && Number.isFinite(Number(text)) ? text : '';
      if (this.type === 'color') text = /^#[0-9a-f]{6}$/i.test(text) ? text.toLowerCase() : '#000000';
      this.typed = text;
      this.selectionStart = this.selectionEnd = text.length;
    }
  }
  // A list's options. On any other element it's a name like every other, which a script can use for its own
  get options() { return this.localName === 'select' ? [...this.descendants()].filter(node => node.localName === 'option') : this.ownOptions; }
  set options(value) { if (this.localName !== 'select') this.ownOptions = value; }
  get selectedIndex() { return this.options.findIndex(option => option.selected); }
  set selectedIndex(index) { this.options.forEach((option, at) => { option.selected = at === index; }); }
  // The first option shows in a list with none chosen
  get selected() {
    if (this.chosen !== undefined && this.chosen) return true;
    const list = this.closest('select');
    if (!list) return !!this.chosen;
    const options = list.options;
    return !options.some(option => option.chosen) && options[0] === this && !list.nothing;
  }
  set selected(on) {
    this.chosen = !!on;
    const list = this.closest('select');
    if (list && on) for (const option of list.options) if (option !== this) option.chosen = false;
    if (list) list.nothing = !list.options.some(option => option.chosen);
  }
  get checked() { return this.ticked ?? this.hasAttribute('checked'); }
  set checked(on) { this.ticked = !!on; }
  get type() { return this.getAttribute('type') || (this.localName === 'button' ? 'submit' : this.localName === 'input' ? 'text' : ''); }
  set type(value) { this.setAttribute('type', value); }
  get form() { return this.closest('form'); }
  select() { this.selectionStart = 0; this.selectionEnd = this.value.length; }
  setSelectionRange(from, to) { this.selectionStart = from; this.selectionEnd = to; }
  focus() {
    if (this.disabled || !this.isConnected || this.ownerDocument.focused === this) return;
    this.ownerDocument.focused?.blur();
    this.ownerDocument.focused = this;
    this.dispatchEvent(event('focus', {bubbles: false}));
    this.dispatchEvent(event('focusin'));
  }
  blur() {
    if (this.ownerDocument.focused !== this) return;
    this.ownerDocument.focused = null;
    this.dispatchEvent(event('blur', {bubbles: false}));
    this.dispatchEvent(event('focusout'));
  }
  // dialogs
  showModal() { this.open = true; }
  show() { this.open = true; }
  close(value) { if (!this.open) return; this.open = false; if (value !== undefined) this.returnValue = value; this.dispatchEvent(event('close', {bubbles: false})); }
  // canvas: the picture it gives is known by its first dot, as "dot 1,2,3,255"
  getContext() { return {font: '', measureText: text => ({width: String(text).length * 6}), putImageData: picture => { this.dot = [...picture.data.slice(0, 4)].join(); }, drawImage() {}}; }
  toDataURL() { return 'dot ' + (this.dot || 'none'); }
  dispatchEvent(happened) {
    happened.target = this;
    const way = [];
    for (let node = this.parentNode; node; node = node.parentNode) way.push(node);
    if (this.isConnected) way.push(this.ownerDocument, this.ownerDocument.defaultView);
    for (const node of [...way].reverse()) { if (happened.stopped) break; node.hear(happened, true); }
    if (!happened.stopped) this.hear(happened, null);
    if (happened.bubbles) for (const node of way) { if (happened.stopped) break; node.hear(happened, false); }
    return !happened.defaultPrevented;
  }
  // A handler set as a property, such as onclick, hears the event too
  hear(happened, capture) {
    super.hear(happened, capture);
    const run = this['on' + happened.type];
    if (capture === true || happened.stoppedNow || typeof run !== 'function') return;
    happened.currentTarget = this;
    run.call(this, happened);
  }
  // What a click does in a browser besides telling the page
  click(more = {}) {
    if (this.disabled) return;
    const box = this.localName === 'input' && ['checkbox', 'radio'].includes(this.type) ? this : null;
    const before = box?.checked;
    if (box) box.checked = box.type === 'radio' || !before;
    const goes = this.dispatchEvent(event('click', {detail: 1, ...more}));
    if (!goes) { if (box) box.checked = before; return; }
    if (box) { if (box.checked !== before) { box.dispatchEvent(event('input')); box.dispatchEvent(event('change')); } return; }
    const button = this.closest('button');
    if (button?.type === 'submit' && button.form) button.form.dispatchEvent(event('submit', {submitter: button}));
    const label = this.closest('label');
    if (label && this.localName !== 'input' && !button) label.querySelector('input[type="checkbox"]')?.click();
    if (this.localName === 'summary') { const menu = this.parentElement; menu.open = !menu.open; }
  }
}
for (const name of ['id', 'title', 'placeholder', 'name', 'alt', 'src', 'href', 'autocomplete', 'htmlFor', 'max', 'min', 'step', 'role', 'download', 'accept', 'loading', 'colSpan']) {
  const attribute = {htmlFor: 'for', colSpan: 'colspan'}[name] || name;
  Object.defineProperty(Element.prototype, name, {get() { return this.getAttribute(attribute) ?? ''; }, set(value) { this.setAttribute(attribute, value); }});
}
Object.defineProperty(Element.prototype, 'className', {get() { return this.getAttribute('class') ?? ''; }, set(value) { this.setAttribute('class', value); }});
for (const name of ['hidden', 'disabled', 'readOnly', 'draggable', 'multiple']) {
  Object.defineProperty(Element.prototype, name, {get() { return this.hasAttribute(name.toLowerCase()); }, set(on) { this.toggleAttribute(name.toLowerCase(), !!on); }});
}
Object.defineProperty(Element.prototype, 'maxLength', {get() { return Number(this.getAttribute('maxlength') ?? -1); }, set(value) { this.setAttribute('maxlength', value); }});
Object.defineProperty(Element.prototype, 'tabIndex', {get() { return Number(this.getAttribute('tabindex') ?? -1); }, set(value) { this.setAttribute('tabindex', value); }});
Object.defineProperty(Element.prototype, 'open', {
  get() { return this.hasAttribute('open'); },
  set(on) {
    if (this.open === !!on) return;
    this.toggleAttribute('open', !!on);
    // A menu tells later, not at once
    if (this.localName === 'details') this.ownerDocument.defaultView.later(() => this.dispatchEvent(event('toggle', {bubbles: false})));
  },
});
function event(type, more = {}) {
  return Object.assign({type, bubbles: true, isTrusted: true, defaultPrevented: false, stopped: false, stoppedNow: false, detail: 0, clientX: 0, clientY: 0, key: '', shiftKey: false, ctrlKey: false,
    altKey: false, metaKey: false, button: 0, preventDefault() { this.defaultPrevented = true; }, stopPropagation() { this.stopped = true; },
    stopImmediatePropagation() { this.stopped = this.stoppedNow = true; }}, more);
}

// ---------------------------------------------------------------- HTML, as control.html and the scripts write it
const TAG = /<!--[\s\S]*?-->|<!doctype[^>]*>|<\/([a-z][a-z0-9]*)\s*>|<([a-z][a-z0-9]*)((?:\s+[^\s=>/"']+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>"']+))?)*)\s*\/?>/gi;
const ATTRIBUTE = /([^\s=>/"']+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>"']+)))?/g;
function parseInto(root, html) {
  const open = [root];
  let at = 0;
  TAG.lastIndex = 0;
  const text = upTo => { if (upTo > at) open.at(-1).append(new Text(decode(html.slice(at, upTo)))); };
  for (let found; (found = TAG.exec(html));) {
    text(found.index);
    at = TAG.lastIndex;
    const [, closing, opening, attributes] = found;
    if (closing) {
      if (open.at(-1).localName !== closing.toLowerCase()) throw new Error(`</${closing}> closes <${open.at(-1).localName}> near: ${html.slice(Math.max(0, found.index - 120), at)}`);
      open.pop();
    } else if (opening) {
      const svg = opening.toLowerCase() === 'svg' || open.at(-1).inSvg;
      const node = new Element(root.ownerDocument, opening);
      node.inSvg = svg;
      for (const [, name, double, single, bare] of (attributes || '').matchAll(ATTRIBUTE)) node.setAttribute(svg ? name : name.toLowerCase(), decode(double ?? single ?? bare ?? ''));
      if (node.getAttribute('style')) for (const part of node.getAttribute('style').split(';')) { const [name, value] = part.split(/:(.*)/); if (value) node.style.setProperty(name.trim(), value.trim()); }
      open.at(-1).append(node);
      if (node.localName === 'option' && node.hasAttribute('selected')) node.selected = true;
      if (RAW.has(node.localName)) {
        const end = html.toLowerCase().indexOf(`</${node.localName}`, at);
        TAG.lastIndex = at = html.indexOf('>', end) + 1;
      } else if (!VOID.has(node.localName) && !found[0].endsWith('/>')) open.push(node);
    }
  }
  text(html.length);
  if (open.length !== 1) throw new Error(`<${open.at(-1).localName}> isn't closed`);
}

class Document extends Listeners {
  constructor(view) {
    super();
    this.defaultView = view;
    this.focused = null;
    this.hidden = false;
    this.title = '';
    this.documentElement = new Element(this, 'html');
  }
  get visibilityState() { return this.hidden ? 'hidden' : 'visible'; }
  get body() { return this.documentElement.querySelector('body'); }
  get activeElement() { return this.focused || this.body; }
  createElement(tag) { return new Element(this, tag); }
  createTextNode(text) { return new Text(text); }
  getElementById(id) { for (const node of this.documentElement.descendants()) if (node.id === id) return node; return null; }
  querySelector(selector) { return this.documentElement.querySelector(selector); }
  querySelectorAll(selector) { return this.documentElement.querySelectorAll(selector); }
  // The text in an element, node by node: all the scripts walk through
  createTreeWalker(root) {
    const nodes = [], walk = node => { for (const child of node.childNodes) { if (child instanceof Text) nodes.push(child); else walk(child); } };
    walk(root);
    let at = -1;
    return {nextNode: () => nodes[++at] || null, get currentNode() { return nodes[at]; }};
  }
  hasFocus() { return !this.hidden; }
  execCommand() { return false; }
}

// ---------------------------------------------------------------- a database in the browser, for the chosen folders
class Database {
  constructor(browser) { this.browser = browser; this.stores = {}; this.opened = new Set(); }
  // Every request answers a moment later through its onsuccess
  answer(page, work) {
    const request = {result: undefined, error: null};
    page.later(() => {
      try { request.result = work(); } catch (error) { request.error = error; request.onerror?.({target: request}); return; }
      request.onsuccess?.({target: request});
    });
    return request;
  }
  for(page) {
    const kept = this;
    const store = name => ({
      get: key => kept.answer(page, () => kept.stores[name].get(key)), put: (value, key) => kept.answer(page, () => { kept.stores[name].set(key, value); return key; }),
      delete: key => kept.answer(page, () => { kept.stores[name].delete(key); }),
    });
    const database = {createObjectStore: name => { kept.stores[name] = new Map(); return store(name); }, objectStoreNames: {contains: name => name in kept.stores}, close() {},
      transaction: () => { const made = {objectStore: store}; page.later(() => page.later(() => page.later(() => made.oncomplete?.()))); return made; }};
    return {open: name => {
      const request = {result: database, error: null};
      page.later(() => { if (!kept.opened.has(name)) { kept.opened.add(name); request.onupgradeneeded?.({target: request}); } request.onsuccess?.({target: request}); });
      return request;
    }};
  }
}

// ---------------------------------------------------------------- folders on the PC, for a page without the helper
// What showDirectoryPicker gives a page: new Folder('Runes of Magic'), with files put into it at a time. As on Windows,
// a name is found whatever its capitals. access is what Chrome says about reading it: 'granted' or 'prompt'.
const refused = (name, message) => Object.assign(new Error(message), {name});
class Folder {
  constructor(name) { Object.assign(this, {kind: 'directory', name, access: 'granted', inside: []}); }
  find(name) { return this.inside.find(item => item.name.toLowerCase() === name.toLowerCase()); }
  put(where, content, time) {
    const [name, ...rest] = where.split('/');
    let item = this.find(name);
    if (!item) this.inside.push(item = rest.length ? new Folder(name) : new DiskFile(name));
    return rest.length ? item.put(rest.join('/'), content, time) : Object.assign(item, {bytes: Buffer.from(content), time: new Date(time).getTime()});
  }
  drop(name) { this.inside = this.inside.filter(item => item !== this.find(name)); }
  async *entries() { for (const item of [...this.inside]) yield [item.name, item]; }
  async handle(name, kind) {
    const item = this.find(name);
    if (!item) throw refused('NotFoundError', 'A requested file or directory could not be found.');
    if (item.kind !== kind) throw refused('TypeMismatchError', 'The path supplied exists, but was not an entry of requested type.');
    return item;
  }
  getDirectoryHandle(name) { return this.handle(name, 'directory'); }
  getFileHandle(name) { return this.handle(name, 'file'); }
  async queryPermission() { return this.access; }
  async requestPermission() { return this.access = 'granted'; }
}
// locked: another program has it open and lets nobody read it. reads: how often a page read what's in it.
class DiskFile {
  constructor(name) { Object.assign(this, {kind: 'file', name, bytes: Buffer.alloc(0), time: 0, locked: false, reads: 0}); }
  async getFile() {
    if (this.locked) throw refused('NotReadableError', 'The requested file could not be read.');
    const file = new File([this.bytes], this.name, {lastModified: this.time});
    const read = file.arrayBuffer.bind(file);
    file.arrayBuffer = () => { this.reads++; return read(); };
    return file;
  }
}

// ---------------------------------------------------------------- the browser
// options: {answers: what the extension's background says to each message type: (message, page) => the reply, or throws;
// stored: Chrome's storage to start with, now: the time it is, clipboard: false when Chrome refuses it}
class Browser {
  constructor({answers = {}, stored = {}, now = Date.UTC(2026, 11, 26, 12, 0, 0), clipboard = true} = {}) {
    this.answers = answers;
    this.stored = JSON.parse(JSON.stringify(stored));
    this.now = now;
    this.clipboardWorks = clipboard;
    this.clipboard = null;
    this.pages = [];
    this.channels = [];
    this.database = new Database(this);
    // Every message a page sent: {type, …}
    this.sent = [];
    // Set to an error's text while Chrome's storage takes nothing
    this.storageFull = '';
    this.held = {};
    // Work outside JavaScript that is still running: the encryption
    this.busy = 0;
  }
  // sizes: {id: [width, height]} for elements whose size matters to the test
  async open({file = 'control.html', hash = '', confirm = () => true, prompt = () => null, sizes = {}} = {}) {
    const page = new Page(this, {file, hash, confirm, prompt});
    this.pages.push(page);
    page.load(sizes);
    await page.settle();
    return page;
  }
  // Another site's page, with these of the extension's scripts in it as its manifest puts them there
  async visit(url, html, scripts) {
    const page = new Page(this, {file: '', hash: '', site: {url, html, scripts}});
    this.pages.push(page);
    page.load({});
    await page.settle();
    return page;
  }
  storageChanged(changes) {
    const held = this.held['storage events']?.free;
    for (const page of this.pages) for (const run of page.storageListeners) {
      const tell = () => page.later(() => run(JSON.parse(JSON.stringify(changes)), 'local'));
      if (held) held.then(tell);
      else tell();
    }
  }
  // Lets time pass on every page: timers run in their order, with everything they start
  async tick(ms) {
    const until = this.now + ms;
    await this.settle();
    for (;;) {
      const due = this.pages.flatMap(page => [...page.timers.values()].map(timer => ({page, timer}))).filter(({timer}) => timer.at <= until).sort((a, b) => a.timer.at - b.timer.at || a.timer.id - b.timer.id)[0];
      if (!due) break;
      this.now = Math.max(this.now, due.timer.at);
      if (due.timer.every) due.timer.at = this.now + Math.max(1, due.timer.every);
      else due.page.timers.delete(due.timer.id);
      due.timer.run(...due.timer.values);
      await this.settle();
    }
    this.now = until;
  }
  hold(what) {
    let release;
    const held = this.held[what] = {free: new Promise(resolve => { release = resolve; })};
    return () => { if (this.held[what] === held) delete this.held[what]; release(); return this.settle(); };
  }
  // Until nothing is waiting any more but timers
  async settle() {
    for (let quiet = 0; quiet < 4;) {
      await new Promise(resolve => setImmediate(resolve));
      const waiting = this.pages.flatMap(page => page.soon.splice(0));
      for (const run of waiting) { run(); await null; }
      if (waiting.length || this.busy) quiet = 0;
      else quiet++;
      if (this.busy) await new Promise(resolve => setTimeout(resolve, 1));
    }
    const failed = this.pages.flatMap(page => page.errors.splice(0));
    if (failed.length) throw failed[0];
  }
}

class Page extends Listeners {
  constructor(browser, {file, hash, confirm, prompt, site = null}) {
    super();
    Object.assign(this, {browser, file, site, timers: new Map(), soon: [], errors: [], storageListeners: [], observers: new Set(), lastTimer: 0, confirms: [], frames: 0});
    this.document = new Document(this);
    const page = this, document = this.document;
    const RealDate = Date;
    class PageDate extends RealDate {
      constructor(...values) { if (values.length) super(...values); else super(browser.now); }
      static now() { return browser.now; }
    }
    const timer = (run, ms, values, every) => {
      const id = ++page.lastTimer;
      page.timers.set(id, {id, at: browser.now + Math.max(0, Number(ms) || 0), every: every ? Math.max(1, Number(ms) || 0) : 0, run, values});
      return id;
    };
    const window = this.window = {
      document, console, TextEncoder, TextDecoder, Uint8Array, btoa, atob, structuredClone, URL: Object.assign(class extends URL {}, {createObjectURL: () => 'blob:', revokeObjectURL() {}}), Blob,
      Date: PageDate, DecompressionStream: globalThis.DecompressionStream, Response: globalThis.Response, DataView,
      innerWidth: 1600, innerHeight: 900, devicePixelRatio: 1,
      setTimeout: (run, ms, ...values) => timer(run, ms, values, false), clearTimeout: id => { page.timers.delete(id); },
      setInterval: (run, ms, ...values) => timer(run, ms, values, true), clearInterval: id => { page.timers.delete(id); },
      requestAnimationFrame: run => timer(() => { page.frames++; run(browser.now); }, 16, [], false), cancelAnimationFrame: id => { page.timers.delete(id); },
      queueMicrotask,
      addEventListener: (...values) => page.addEventListener(...values), removeEventListener: (...values) => page.removeEventListener(...values),
      confirm: text => { page.confirms.push(text); return confirm(text); }, prompt: (text, start) => prompt(text, start), alert() {},
      getComputedStyle: () => ({fontFamily: 'sans-serif', getPropertyValue: () => ''}), getSelection: () => ({removeAllRanges() {}, toString: () => '', isCollapsed: true}),
      matchMedia: () => ({matches: false, addEventListener() {}}), scrollTo() {},
      CSS: {escape: text => String(text).replace(/["\\\]]/g, '\\$&')},
      NodeFilter: {SHOW_TEXT: 4},
      ResizeObserver: class { observe() {} disconnect() {} }, IntersectionObserver: class { observe() {} disconnect() {} },
      MutationObserver: class { constructor(run) { this.run = run; } observe() { page.observers.add(this); } disconnect() { page.observers.delete(this); } },
      ImageData: class { constructor(data, width, height) { Object.assign(this, {data, width, height}); } },
      location: site ? new URL(site.url) : {hash: hash ? '#' + hash : '', href: `chrome-extension://test/${file}`, reload() { page.reloaded = true; }},
      history: {replaceState: (state, title, url) => { window.location.hash = String(url); }},
      indexedDB: browser.database.for(page),
      navigator: {clipboard: {async writeText(text) { if (!browser.clipboardWorks) throw new Error('Write permission denied.'); browser.clipboard = String(text); }}, userAgent: 'test', language: 'en'},
      crypto: {
        getRandomValues: list => globalThis.crypto.getRandomValues(list), randomUUID: () => globalThis.crypto.randomUUID(),
        subtle: new Proxy({}, {get: (none, name) => async (...values) => {
          // Far fewer rounds than the page asks for, so the tests stay quick
          if (name === 'deriveKey') values[0] = {...values[0], iterations: Math.max(1, Math.round(values[0].iterations / 10000))};
          await browser.held[name]?.free;
          browser.busy++;
          try { return await globalThis.crypto.subtle[name](...values); } finally { browser.busy--; }
        }}),
      },
      BroadcastChannel: class extends Listeners {
        constructor(name) { super(); this.name = name; this.page = page; browser.channels.push(this); }
        postMessage(data) {
          for (const other of browser.channels) if (other !== this && other.name === this.name) other.page.later(() => { other.hear(event('message', {data}), null); other.onmessage?.({data}); });
        }
        close() { browser.channels.splice(browser.channels.indexOf(this), 1); }
      },
      chrome: {
        runtime: {
          id: 'test', getManifest: () => JSON.parse(fs.readFileSync(path.join(FOLDER, 'manifest.json'), 'utf8')), getURL: name => `chrome-extension://test/${name}`,
          sendMessage: message => page.message(message), onMessage: {addListener() {}},
        },
        storage: {
          local: {
            get: async names => {
              const all = JSON.parse(JSON.stringify(browser.stored));
              const wanted = names === undefined || names === null ? Object.keys(all) : [].concat(names);
              return Object.fromEntries(wanted.filter(name => name in all).map(name => [name, all[name]]));
            },
            set: async values => {
              if (browser.storageFull) throw new Error(browser.storageFull);
              const changes = {};
              for (const [name, value] of Object.entries(JSON.parse(JSON.stringify(values)))) {
                if (JSON.stringify(browser.stored[name]) === JSON.stringify(value)) continue;
                changes[name] = {oldValue: browser.stored[name], newValue: value};
                browser.stored[name] = value;
              }
              if (Object.keys(changes).length) browser.storageChanged(changes);
            },
            remove: async names => {
              const changes = {};
              for (const name of [].concat(names)) if (name in browser.stored) { changes[name] = {oldValue: browser.stored[name]}; delete browser.stored[name]; }
              if (Object.keys(changes).length) browser.storageChanged(changes);
            },
          },
          session: {get: async () => ({}), set: async () => {}},
          onChanged: {addListener: run => { page.storageListeners.push(run); }},
        },
        tabs: {create() {}, update() {}},
      },
    };
    window.window = window.self = window.globalThis = window;
    document.defaultView = page;
  }
  later(run) { this.soon.push(run); }
  // What the background answers: a page gets {ok: false, error} when something there fails
  async message(message) {
    const copy = JSON.parse(JSON.stringify(message));
    this.browser.sent.push(copy);
    await new Promise(resolve => this.later(resolve));
    const answer = this.browser.answers[copy.type];
    if (!answer) return {ok: false, error: 'Specified native messaging host not found.'};
    try {
      const reply = await answer(copy, this);
      return JSON.parse(JSON.stringify({ok: true, ...reply}));
    } catch (error) {
      return {ok: false, error: error.message};
    }
  }
  load(sizes) {
    const html = this.site ? this.site.html : fs.readFileSync(path.join(FOLDER, this.file), 'utf8');
    parseInto(this.document.documentElement, html.replace(/<!doctype[^>]*>/i, '').replace(/<\/?html[^>]*>/gi, ''));
    this.document.title = this.document.querySelector('title')?.textContent || '';
    for (const [id, [width, height]] of Object.entries(sizes)) Object.assign(this.id(id), {clientWidth: width, offsetWidth: width, clientHeight: height, offsetHeight: height});
    vm.createContext(this.window);
    // Every error nobody caught is the test's to see
    this.window.reportError = error => this.errors.push(error);
    for (const name of this.site ? this.site.scripts : this.document.querySelectorAll('script').map(script => script.getAttribute('src'))) {
      vm.runInContext(fs.readFileSync(path.join(FOLDER, name), 'utf8'), this.window, {filename: name});
    }
  }
  // Changes the page as its site would, and tells whoever watches it
  mutate(change) {
    change(this.document);
    for (const observer of this.observers) this.later(() => observer.run([], observer));
    return this.settle();
  }
  // A script's own name for something: page.name('GBBank')
  name(text) { return vm.runInContext(text, this.window); }
  settle() { return this.browser.settle(); }
  tick(ms) { return this.browser.tick(ms); }
  id(id) {
    const node = this.document.getElementById(id);
    if (!node) throw new Error(`There is no #${id} on the page`);
    return node;
  }
  text(id) { return this.id(id).textContent; }
  // The element for an id, a node, or the button with these words in it: page.find('Edit', row)
  find(what, inside = null) {
    if (typeof what !== 'string') return what;
    if (!inside) return this.id(what);
    const root = typeof inside === 'string' ? this.id(inside) : inside;
    const found = root.querySelectorAll('button').filter(node => node.textContent.trim() === what || node.querySelector('.gf-copy-text')?.childNodes[0]?.data === what);
    if (found.length !== 1) throw new Error(`${found.length} buttons say ${what}`);
    return found[0];
  }
  async click(what, inside = null, more = {}) {
    const node = this.find(what, inside);
    if (!node.shown) throw new Error(`${typeof what === 'string' ? what : node.outerHTML.slice(0, 80)} can't be clicked: it doesn't show`);
    if (['button', 'input', 'select', 'textarea'].includes(node.localName)) node.focus();
    node.click(more);
    await this.settle();
  }
  // Typed into a box, as a person does: over what was there
  async type(what, text) {
    const node = this.find(what);
    if (!node.shown) throw new Error(`${what} can't be typed into: it doesn't show`);
    node.focus();
    node.value = text;
    node.dispatchEvent(event('input'));
    await this.settle();
  }
  async choose(what, value) {
    const node = this.find(what);
    node.value = value;
    if (node.localName === 'select' && node.value !== String(value)) throw new Error(`The list has no ${value}`);
    node.dispatchEvent(event('input'));
    node.dispatchEvent(event('change'));
    await this.settle();
  }
  async fire(what, type, more = {}) {
    const node = what === 'document' ? this.document.documentElement : this.find(what);
    node.dispatchEvent(event(type, more));
    await this.settle();
  }
  async close() {
    this.hear(event('pagehide'), null);
    this.browser.pages.splice(this.browser.pages.indexOf(this), 1);
    this.browser.channels = this.browser.channels.filter(channel => channel.page !== this);
    this.timers.clear();
    await this.browser.settle();
  }
}

process.on('unhandledRejection', error => { console.error(error); process.exit(1); });
module.exports = {Browser, Page, Folder, FOLDER, event};
