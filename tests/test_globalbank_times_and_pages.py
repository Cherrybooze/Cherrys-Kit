"""Global Bank's page is known by its address on any of its tabs, and saved times don't follow the Windows region.

The PowerShell checks run wherever PowerShell is installed (CI has pwsh); all writes stay in temporary fixtures.
"""
from datetime import datetime
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import unittest
import uuid

from node_script import to_the_end

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'Interface/AddOns/CherrysKit/GlobalBank/Helper'
EXTENSION = HELPER / 'ChromeExtension'
NODE = shutil.which('node')
SHELL = shutil.which('powershell') or shutil.which('pwsh')


def quote(path):
    return "'" + str(path).replace("'", "''") + "'"


@unittest.skipUnless(NODE, 'Node required')
class PageAddressTests(unittest.TestCase):
    def run_js(self, source):
        result = subprocess.run([NODE, '-e', to_the_end(source), str(EXTENSION)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_the_page_is_answered_on_any_of_its_tabs(self):
        # The page keeps its open tab in its address, and Chrome names the sender with it once the page was reloaded.
        self.run_js(r'''
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
let listener; const sent = [];
const runtime = {id:'test',getURL:file => 'chrome-extension://test/' + file,
  onMessage:{addListener:fn => { listener = fn; }}, onStartup:{addListener() {}}, onInstalled:{addListener() {}},
  connectNative:() => ({postMessage:message => sent.push(message.type), disconnect() {}, onMessage:{addListener() {}}, onDisconnect:{addListener() {}}}),
  sendNativeMessage:(host,message,reply) => { sent.push(message.type); reply({ok:true}); }};
vm.runInNewContext(fs.readFileSync(path.join(process.argv[1], 'background.js'), 'utf8'), {chrome:{runtime},URL,setTimeout:() => 0,clearTimeout() {}});
const ask = (type, url, more = {}) => listener({type}, {id:'test', url, ...more}, () => {});
const page = 'chrome-extension://test/control.html', popup = 'chrome-extension://test/popup.html';
for (const url of [page, page + '#bank', page + '#mail', page + '#']) assert.equal(ask('bank-data', url, {tab:{id:1}}), true, url);
assert.equal(sent.length, 4);
for (const url of [page + 'x', page + '.other#mail', 'https://example.com/#' + page, '#' + page, 'chrome-extension://other/control.html#mail', '', undefined]) {
  assert.equal(ask('bank-data', url, {tab:{id:1}}), undefined, String(url));
}
// The popup is still only what the popup asks for, and only where it isn't a tab
assert.equal(ask('helper-stop', popup + '#x'), true);
assert.equal(ask('bank-data', popup), undefined);
assert.equal(ask('helper-stop', popup, {tab:{id:2}}), undefined);
assert.deepEqual(sent.slice(4), ['helper-stop']);
''')

    def test_open_goes_to_the_page_already_open_on_any_of_its_tabs(self):
        self.run_js(r'''
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
const source = fs.readFileSync(path.join(process.argv[1], 'popup.js'), 'utf8');
const flush = async () => { for (let i = 0; i < 12; i++) await new Promise(resolve => setImmediate(resolve)); };
async function press(contexts) {
  const elements = Object.fromEntries(['helper','start','stop','status','reset','reset-time','auto-helper','show-terminal','open-tools','reload-extension'].map(id => [id, {
    textContent:'', hidden:true, disabled:false, checked:false, addEventListener(type, callback) { this[type] = callback; }
  }]));
  const did = [];
  // As Chrome does it: documentUrls takes whole addresses, so "control.html" doesn't find "control.html#mail"
  const getContexts = async filter => contexts.filter(item => (!filter.contextTypes || filter.contextTypes.includes(item.contextType)) &&
    (!filter.documentUrls || filter.documentUrls.includes(item.documentUrl)));
  vm.runInNewContext(source, {document:{getElementById:id => elements[id]}, Date, Intl,
    chrome:{storage:{local:{get:async () => ({}), set:async () => {}}},
      runtime:{getURL:file => 'chrome-extension://test/' + file, getContexts:contexts && getContexts, sendMessage:async () => ({ok:true,running:true})},
      tabs:{update:async (id, change) => { did.push(['tab', id, change.active]); }, create:({url}) => { did.push(['new', url]); }},
      windows:{update:async (id, change) => { did.push(['window', id, change.focused]); }}},
    setTimeout:() => 0, clearTimeout:() => {}, console});
  await flush();
  elements['open-tools'].click({isTrusted:true});
  await flush();
  return did;
}
const tab = (documentUrl, tabId, windowId = 1) => ({contextType:'TAB', documentUrl, tabId, windowId});
const page = 'chrome-extension://test/control.html';
(async () => {
  for (const url of [page, page + '#bank', page + '#mail']) assert.deepEqual(await press([tab('chrome-extension://test/popup.html', 5), tab(url, 7, 3)]), [['tab', 7, true], ['window', 3, true]], url);
  assert.deepEqual(await press([]), [['new', page]]);
  assert.deepEqual(await press([tab('chrome-extension://test/popup.html', 5), tab(page + '#bank', -1)]), [['new', page]]);
  assert.deepEqual(await press(null), [['new', page]]); // before Chrome 116
})().catch(error => { console.error(error); process.exitCode = 1; });
''')


@unittest.skipUnless(SHELL, 'PowerShell required')
class SavedTimeTests(unittest.TestCase):
    FILES = ('GlobalBank-Update.ps1', 'GlobalBank-Data.ps1', 'GlobalBank-Control.ps1', 'GlobalBank-Backups.ps1', 'GlobalBank-Macros.ps1', 'AAH-Cache.ps1',
             'GlobalBank-Bridge.ps1', 'GlobalBank-Commands.ps1', 'GlobalBank-Console.ps1')

    def setUp(self):
        self.root = ROOT / ('gb-times-test-' + uuid.uuid4().hex)
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        self.helper = self.root / 'Interface/AddOns/CherrysKit/GlobalBank/Helper'
        self.helper.mkdir(parents=True)
        for name in self.FILES:
            shutil.copy2(HELPER / name, self.helper / name)
        self.saves = self.root / 'saves'
        self.data = self.root / 'Interface/GlobalBankHelper'
        self.data.mkdir()

    def save(self, folder, text, when):
        (self.saves / folder).mkdir(parents=True, exist_ok=True)
        path = self.saves / folder / 'SaveVariables.lua'
        path.write_text(text, encoding='utf-8')
        seconds = datetime.strptime(when, '%Y-%m-%d %H:%M').timestamp()
        os.utime(path, (seconds, seconds))

    def powershell(self, command, region):
        result = subprocess.run([SHELL, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command',
                                 f"[Threading.Thread]::CurrentThread.CurrentCulture = '{region}'; {command}"], capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def update(self, region):
        self.powershell(f"& {quote(self.helper / 'GlobalBank-Update.ps1')} -SaveFolder {quote(self.saves)} -Command update", region)
        return (self.data / 'GlobalBankDatabase.lua').read_text(encoding='latin-1')

    def test_the_region_is_not_in_the_saved_times(self):
        self.save('Ann', 'GlobalBank_Char = "GB1~Ann~Mage~60~500~0~0~0~`S~Aynara"\n', '2026-01-05 08:12')
        for region in ('fi-FI', 'th-TH'):
            with self.subTest(region=region):
                database = self.update(region)
                self.assertIn('{ saved = "2026-01-05 08:12", s = "GB1~Ann~', database)
                self.assertRegex(database, r'made = "20\d\d-\d\d-\d\d \d\d:\d\d"')
                exported = json.loads((self.data / 'GlobalBank.json').read_text(encoding='utf-8'))
                self.assertEqual(exported['characters'][0]['saved'], '2026-01-05 08:12')
                self.assertRegex(exported['made'], r'^20\d\d-\d\d-\d\d \d\d:\d\d$')

    def test_a_database_from_a_finnish_helper_is_brought_along(self):
        # Kept from before: Same on another server, with the time as it was written then
        self.save('Same', 'GlobalBank_Char = "GB1~Same~Mage~60~333~0~0~0~`S~Aynara"\n', '2026-01-05 08:12')
        (self.data / 'GlobalBankDatabase.lua').write_text('GlobalBank_Import = {\r\n  made = "2026-01-04 10.00",\r\n'
            '  { saved = "2026-01-03 21.40", s = "GB1~Same~Mage~60~222~0~0~0~`S~Sonnenwind" },\r\n}\r\n', encoding='latin-1', newline='')
        database = self.update('fi-FI')
        self.assertIn('{ saved = "2026-01-03 21:40", s = "GB1~Same~Mage~60~222~', database)
        self.assertNotRegex(database, r'\d\d\.\d\d')

    def test_a_character_removed_under_the_old_time_stays_removed(self):
        self.save('Ann', 'GlobalBank_Char = "GB1~Ann~Mage~60~500~0~0~0~`S~Aynara"\n', '2026-01-05 08:12')
        self.save('Zed', 'GlobalBank_Char = "GB1~Zed~Mage~60~7~0~0~0~`S~Aynara"\nGlobalBank_Removed = "Ann~2026-01-05 08.12"\n', '2026-01-06 09:00')
        database = self.update('fi-FI')
        self.assertIn('GB1~Zed~', database)
        self.assertNotIn('GB1~Ann~', database)
        # A newer save brings it back, as before
        self.save('Ann', 'GlobalBank_Char = "GB1~Ann~Mage~60~501~0~0~0~`S~Aynara"\n', '2026-01-07 08:12')
        self.assertIn('GB1~Ann~', self.update('fi-FI'))


if __name__ == '__main__':
    unittest.main()
