"""Cascading the game windows: the extension's choice, its route to the local host, and the layout the helper uses."""
from pathlib import Path
import importlib.util
import json
import os
import sys
import re
import shutil
import subprocess
import tempfile
import unittest

from node_script import to_the_end

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'Interface/AddOns/CherrysKit/GlobalBank/Helper'
EXTENSION = HELPER / 'ChromeExtension'
WINDOWS = HELPER / 'GlobalBank-Windows.py'
NODE = shutil.which('node')
SHELL = shutil.which('powershell') or shutil.which('pwsh')


class CascadeWiringTests(unittest.TestCase):
    def test_page_has_the_options(self):
        html = (EXTENSION / 'control.html').read_text(encoding='utf-8')
        self.assertNotIn('cascade-on', html)
        for needle in ('id="cascade-corner"', 'Cascade game windows',
                       '<option value="bottom-left">', '<option value="top-left">', 'id="cascade-fit"', 'id="cascade-now"',
                       'id="cascade-monitor"', 'id="cascade-size"', 'id="cascade-top"', 'Keep game windows on top'):
            self.assertIn(needle, html)

    def test_popup_has_the_toggle_and_cascade_now_under_advanced(self):
        html = (EXTENSION / 'popup.html').read_text(encoding='utf-8')
        advanced = html[html.index('class="popup-settings"'):]
        self.assertNotIn('cascade-on', html)
        for needle in ('id="cascade-now"', 'Cascade game windows', 'id="cascade-status"',
                       'id="cascade-width"', 'id="cascade-height"', 'id="cascade-step-x"', 'id="cascade-step-y"',
                       'id="cascade-under-bank"', 'Move cascade button under Global Bank button',
                       'id="cascade-monitor"', 'id="cascade-size"', 'id="cascade-top"'):
            self.assertIn(needle, advanced)

    def test_no_cascade_on_launch(self):
        # Cascading is a button only: the helper's loop and the clock leave the windows alone.
        update = (HELPER / 'GlobalBank-Update.ps1').read_text(encoding='utf-8-sig')
        self.assertNotIn('Cascade', update)
        background = (EXTENSION / 'background.js').read_text(encoding='utf-8')
        self.assertNotIn('cascade', re.search(r'const stampClock = .*?\n};\n', background, re.S).group(0))
        self.assertNotIn('windowCascade', background)

    def test_cascade_runs_elevated_through_a_task_made_once(self):
        windows = (HELPER / 'GlobalBank-Windows.ps1').read_text(encoding='utf-8')
        self.assertIn("-Verb RunAs", windows)
        self.assertIn("'/Run', '/TN', $script:GBCascadeTask", windows)
        task = (HELPER / 'GlobalBank-WindowsTask.ps1').read_text(encoding='utf-8')
        self.assertIn('-RunLevel Highest', task)
        self.assertIn('CherrysKit', task)
        # The task's copy of the script is only changeable by administrators.
        self.assertIn('SetAccessRuleProtection($true, $false)', task)
        # Python reads no PYTHON... variable or package of the player's there, and a task made without that is made again.
        self.assertIn("@('-I', (& $quote $copy), 'cascade',", task)
        self.assertIn("function Get-GBCascadeTaskLine($python) { return $python.quiet + ' -I' }", windows)
        self.assertEqual(windows.count('(Get-GBCascadeTaskLine $python)'), 2)

    def test_host_routes_the_choice_and_cascade_now(self):
        host = (HELPER / 'GlobalBank-NativeHost.ps1').read_text(encoding='utf-8-sig')
        self.assertIn("if ($message.type -eq 'windows-cascade') {", host)
        self.assertIn('Write-GBCascadeSettings (Get-HelperDataDirectory) $message.cascade', host)
        # The extension asks for newer helper files when they don't know this message.
        self.assertGreaterEqual(int(re.search(r'\$BridgeVersion = (\d+)', host).group(1)), 6)
        self.assertIn("if ($message.type -eq 'windows-monitors') {", host)

    def test_windows_script_never_activates_or_types(self):
        text = WINDOWS.read_text(encoding='utf-8')
        for banned in ('SetForegroundWindow', 'SendInput', 'keybd_event', 'mouse_event', 'PostMessage', 'SendMessage'):
            self.assertNotIn(banned, text)
        self.assertIn('0x0010 | 0x0200', text)  # SWP_NOACTIVATE | SWP_NOOWNERZORDER
        self.assertIn('u.ShowWindow(hwnd, 4)', text)  # SW_SHOWNOACTIVATE
        # Nothing is compiled: Add-Type failed where Chrome's temp folder was C:\Windows\TEMP.
        self.assertNotIn('Add-Type', (HELPER / 'GlobalBank-Windows.ps1').read_text(encoding='utf-8'))

    def test_extension_copy_is_identical(self):
        extra = ROOT / 'extras/GlobalBankDailyRewards/GlobalBank/Helper'
        for name in ('GlobalBank-Windows.ps1', 'GlobalBank-Windows.py', 'GlobalBank-WindowsTask.ps1', 'GlobalBank-NativeHost.ps1', 'ChromeExtension/background.js',
                     'ChromeExtension/control.js', 'ChromeExtension/control.html', 'ChromeExtension/popup.js', 'ChromeExtension/popup.html'):
            self.assertEqual((extra / name).read_bytes(), (HELPER / name).read_bytes(), name)


@unittest.skipUnless(NODE, 'Node required')
@unittest.skipUnless(shutil.which('pwsh') and os.name != 'nt', 'needs PowerShell, and programs that are shell scripts')
class PythonTests(unittest.TestCase):
    def test_the_first_python_that_is_one_counts(self):
        # Windows' own python.exe comes first on the PATH and only opens the Microsoft Store
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        places = []
        for place, name, body in (('store', 'python', 'exit 49'), ('old', 'python', 'echo 2'), ('real', 'python', 'echo 3'), ('last', 'python3', 'echo 3')):
            (root / place).mkdir()
            (root / place / name).write_text(f'#!/bin/sh\n{body}\n')
            (root / place / name).chmod(0o755)
            places.append(str(root / place))
        def found(path):
            script = f". '{HELPER / 'GlobalBank-Windows.ps1'}'\n$env:PATH = '{path}'\n$found = Get-GBPython\nif ($found) {{ $found.exe }} else {{ 'none' }}"
            result = subprocess.run([shutil.which('pwsh'), '-NoProfile', '-NonInteractive', '-Command', script], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout.strip()
        self.assertEqual(found(os.pathsep.join(places)), str(root / 'real/python'))
        self.assertEqual(found(os.pathsep.join(places[:2] + places[3:])), str(root / 'last/python3'))
        self.assertEqual(found(os.pathsep.join(places[:2])), 'none')


class CascadeExtensionTests(unittest.TestCase):
    def run_js(self, source):
        result = subprocess.run([NODE, '-e', to_the_end(source), str(EXTENSION)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_background_gates_cascade_and_keeps_it_off_the_clock(self):
        self.run_js(r'''
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm'), path = require('node:path');
(async () => {
const listeners = {}, full = [];
const event = name => ({addListener:fn => { (listeners[name] ||= []).push(fn); }});
const runtime = {id:'test', getURL:file => 'chrome-extension://test/' + file,
  onMessage:event('message'), onStartup:event('startup'), onInstalled:event('installed'), onConnect:event('connect'),
  sendNativeMessage:(host, message, reply) => { full.push(message); reply({ok:true, found:2, moved:2, fullScreen:0}); }};
const stored = {windowCascade:{corner:'top-left', fit:false}};
const storage = {local:{get:async () => stored, set:async () => {}, setAccessLevel:async () => {}},
  session:{set:async () => {}, setAccessLevel:async () => {}}, onChanged:event('changed')};
const alarms = {create:() => {}, onAlarm:event('alarm')};
vm.runInNewContext(fs.readFileSync(path.join(process.argv[1], 'background.js'), 'utf8'), {chrome:{runtime, storage, alarms}, URL, importScripts:undefined, console});
const flush = () => new Promise(resolve => setImmediate(resolve));
const same = (actual, expected) => assert.deepEqual(JSON.parse(JSON.stringify(actual)), expected);
await flush();
// The clock carries no cascade: windows only move on the button.
listeners.alarm[0]({name:'globalbank-heartbeat'});
await flush();
assert.equal(full.at(-1).type, 'clock');
assert.equal(full.pop().cascade, undefined);
const ask = (message, url) => new Promise(resolve => {
  let answered = false;
  const kept = listeners.message.some(fn => fn(message, {id:'test', url}, value => { answered = true; resolve(value); }) === true);
  if (!kept && !answered) resolve(undefined);
});
assert.equal(await ask({type:'windows-cascade', cascade:{}}, 'https://example.com/'), undefined);
assert.equal(full.length, 0);
const answer = await ask({type:'windows-cascade', cascade:{on:true, corner:'top-left', fit:false, evil:1, width:1280, height:800.5, stepX:-3, stepY:40}},
  'chrome-extension://test/control.html');
assert.equal(answer.moved, 2);
same(full.pop(), {type:'windows-cascade', cascade:{corner:'top-left', fit:false, width:1280, height:0, stepX:0, stepY:40, monitor:0, onTop:false}});
assert.equal((await ask({type:'windows-cascade', cascade:{corner:'middle', monitor:2, onTop:true}}, 'chrome-extension://test/popup.html')).ok, true);
same(full.pop().cascade, {corner:'bottom-left', fit:true, width:0, height:0, stepX:0, stepY:0, monitor:2, onTop:true});
assert.equal((await ask({type:'windows-cascade', cascade:{monitor:33, onTop:'yes'}}, 'chrome-extension://test/popup.html')).ok, true);
same(full.pop().cascade, {corner:'bottom-left', fit:true, width:0, height:0, stepX:0, stepY:0, monitor:0, onTop:false});
// The Display list: only from the extension's own pages.
assert.equal(await ask({type:'windows-monitors'}, 'https://example.com/'), undefined);
assert.equal(full.length, 0);
await ask({type:'windows-monitors'}, 'chrome-extension://test/popup.html');
same(full.pop(), {type:'windows-monitors'});
})().catch(error => { console.error(error); process.exitCode = 1; });
''')


@unittest.skipUnless(NODE, 'Node required')
class CascadeSizeTests(unittest.TestCase):
    def test_suggested_sizes_scale_from_the_1440p_size(self):
        source = r'''
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
for (const file of ['control.js', 'popup.js']) {
  const text = fs.readFileSync(path.join(process.argv[1], file), 'utf8');
  const line = text.split('\n').find(l => l.includes('const cascadeSuggest = '));
  const cascadeSuggest = eval(line.trim().replace('const cascadeSuggest = ', '').replace(/;$/, ''));
  assert.deepEqual(cascadeSuggest(1440), {width:1134, height:818}, file);
  assert.deepEqual(cascadeSuggest(1080), {width:851, height:614}, file);
  assert.deepEqual(cascadeSuggest(2160), {width:1701, height:1227}, file);
}
'''
        result = subprocess.run([NODE, '-e', to_the_end(source), str(EXTENSION)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def load_windows():
    sys.dont_write_bytecode = True  # no __pycache__ beside the helper: it would ship in the release
    spec = importlib.util.spec_from_file_location('gb_windows', WINDOWS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # only the layout and settings: the Win32 calls load on Windows alone
    return module


class CascadeLayoutTests(unittest.TestCase):
    def setUp(self):
        self.gb = load_windows()

    def layout(self, count, corner, fit, frames=None, work=(0, 0, 1920, 1040), step=32, exact=False, step_y=None):
        frames = frames or [(1280, 800)] * count
        return self.gb.layout(frames, work, corner, fit, step, step if step_y is None else step_y, 800, 600, exact)

    def test_bottom_left_fits_the_work_area_going_up_and_right(self):
        cells = self.layout(3, 'bottom-left', True)
        self.assertEqual(cells[0], {'x': 0, 'y': 64, 'w': 1856, 'h': 976})
        self.assertEqual(cells[2], {'x': 64, 'y': 0, 'w': 1856, 'h': 976})

    def test_top_left_goes_down_and_right(self):
        cells = self.layout(3, 'top-left', True)
        self.assertEqual([(c['x'], c['y']) for c in cells], [(0, 0), (32, 32), (64, 64)])

    def test_own_sizes_stay_on_screen(self):
        cells = self.layout(2, 'bottom-left', False, [(1024, 768), (3000, 2000)])
        self.assertEqual(cells[0], {'x': 0, 'y': 272, 'w': 1024, 'h': 768})
        self.assertEqual(cells[1], {'x': 0, 'y': 0, 'w': 1920, 'h': 1040})

    def test_many_windows_step_closer_instead_of_shrinking(self):
        cells = self.layout(30, 'top-left', True)
        self.assertGreaterEqual(cells[0]['w'], 800)
        self.assertGreaterEqual(cells[0]['h'], 600)
        self.assertLessEqual(cells[-1]['y'] + cells[-1]['h'], 1040)

    def test_exact_resolution_and_offset(self):
        cells = self.layout(6, 'bottom-left', False, [(1280, 800)] * 6, step=60, step_y=30, exact=True)
        self.assertEqual([(c['x'], c['y'], c['w'], c['h']) for c in cells[:3]], [(0, 240, 1280, 800), (60, 210, 1280, 800), (120, 180, 1280, 800)])

    def test_a_full_row_wraps_into_a_new_row_with_its_own_corner(self):
        cells = self.layout(24, 'bottom-left', False, [(1134, 818)] * 24, work=(0, 0, 2560, 1392), exact=True)
        self.assertEqual((cells[17]['x'], cells[17]['y']), (544, 30))  # the last that fits going up
        self.assertEqual((cells[18]['x'], cells[18]['y']), (1134, 574))  # next row: beside the first window, at the bottom
        corners = {(c['x'], c['y']) for c in cells}
        self.assertEqual(len(corners), 24)
        for c in cells:
            self.assertLessEqual(c['x'] + c['w'], 2560)
            self.assertGreaterEqual(c['y'], 0)
        top = self.layout(20, 'top-left', False, [(1134, 818)] * 20, work=(0, 0, 2560, 1392), exact=True)
        self.assertEqual((top[18]['x'], top[18]['y']), (1134, 0))

    def test_settings_are_cleaned(self):
        self.assertEqual(self.gb.clean_settings({'on': 'yes', 'corner': 'x', 'fit': False, 'width': 1280.7, 'stepX': -1, 'stepY': True}),
                         {'corner': 'bottom-left', 'fit': False, 'width': 1280, 'height': 0, 'stepX': 0, 'stepY': 0,
                          'monitor': 0, 'onTop': False})
        self.assertEqual(self.gb.clean_settings({'monitor': 2, 'onTop': True})['monitor'], 2)
        self.assertTrue(self.gb.clean_settings({'onTop': True})['onTop'])
        self.assertEqual(self.gb.clean_settings({'monitor': 33})['monitor'], 0)

    def test_script_answers_in_json_when_it_cannot_run(self):
        for command in (['nonsense'], ['monitors']):  # no Win32 here: the monitors list fails with an answer
            result = subprocess.run([sys.executable, '-I', str(WINDOWS)] + command, capture_output=True, text=True, timeout=30)
            self.assertEqual(json.loads(result.stdout)['ok'], False)

    def test_cascade_brings_the_windows_to_the_front(self):
        text = WINDOWS.read_text(encoding='utf-8')
        self.assertIn("self.raise_windows([hwnd for hwnd, _ in windows], settings['onTop'])", text)
        self.assertIn('c.c_void_p(-1)', text)  # HWND_TOPMOST
        self.assertIn('c.c_void_p(-2)', text)  # HWND_NOTOPMOST unless kept on top
