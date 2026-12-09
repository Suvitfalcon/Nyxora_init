import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { JSDOM, VirtualConsole } from 'jsdom';
import { INTRO_SESSION_KEY, QUALITY_STORAGE_KEY } from '../src/cinematics.js';

const project = new URL('../../', import.meta.url);
const read = name => readFile(new URL(name, project), 'utf8');
const html = await read('web/index.html');
const bundle = await read('web/app.js');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const until = async (predicate, message) => {
  for (let i = 0; i < 210; i++) {
    if (predicate()) return;
    await delay(20);
  }
  assert.ok(predicate(), message);
};

function sampleState() {
  const now = Math.floor(Date.now() / 1000);
  return {
    settings: { folders: ['C:\\DemoProject'], paused: false, ide: false, browser: false, clipboard: false, keystrokes: false, screen: false, popups: true, app_activity: false, retention_days: 7 },
    stats: { open: 1, critical: 1, scans: 12, resolved: 2 },
    monitor: { files_tracked: 4, issue: '', limit_reached: false },
    system: { os: 'Windows test fixture', windows: true, cores: 8, cpu: 14, memory: 32, memory_used_gb: 5.1, memory_total_gb: 16 },
    clients: {}, paired: { ide: false, browser: false }, trend: [0, 0, 0, 0, 1, 0, 3, 0, 2, 1, 3, 2],
    findings: [{ id: 'fixture-1', name: 'Fictional API key', resource: 'C:\\DemoProject\\.env.example', source: 'files', severity: 'critical', status: 'open', line: 2, column_no: 4, first_seen: now - 90, last_seen: now, advice: 'Review this fictional test finding.' }],
    findings_total: 1,
    activity: [{ source: 'files', action: 'Scanned project file', resource: 'C:\\DemoProject\\.env.example', count: 1, time: now }],
    rules: [{ name: 'Fictional test rule' }],
  };
}

async function launch({ seen = true, reduced = false, disconnected = false } = {}) {
  const errors = [];
  const virtualConsole = new VirtualConsole();
  virtualConsole.on('jsdomError', error => errors.push(error));
  virtualConsole.on('error', (...args) => errors.push(args));
  const dom = new JSDOM(html, { url: 'http://127.0.0.1:8765/#token=fixture-session', runScripts: 'outside-only', pretendToBeVisual: true, virtualConsole });
  const w = dom.window;
  const calls = [];
  const fixture = sampleState();
  if (seen) w.sessionStorage.setItem(INTRO_SESSION_KEY, 'yes');
  w.matchMedia = query => ({ matches: query.includes('reduced-motion') ? reduced : query.includes('pointer: fine') || query.includes('hover: hover'), media: query, addEventListener() {}, removeEventListener() {} });
  w.IntersectionObserver = class {
    constructor(callback) { this.callback = callback; this.targets = new Set(); }
    observe(target) { this.targets.add(target); w.queueMicrotask(() => { if (this.targets.has(target)) this.callback([{ isIntersecting: true, target }]); }); }
    unobserve(target) { this.targets.delete(target); }
    disconnect() { this.targets.clear(); }
  };
  w.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  w.HTMLCanvasElement.prototype.getContext = () => null;
  w.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  w.HTMLDialogElement.prototype.close = function () { this.open = false; this.dispatchEvent(new w.Event('close')); };
  w.scrollTo = () => {};
  w.URL.createObjectURL = () => 'blob:http://127.0.0.1/test-fixture';
  w.URL.revokeObjectURL = () => {};
  w.fetch = async (url, options = {}) => {
    const body = options.body ? JSON.parse(options.body) : undefined;
    calls.push({ url, method: options.method || 'GET', body, auth: options.headers?.Authorization });
    if (disconnected && url === '/api/state') throw new Error('Test agent disconnected');
    let response = { ok: true };
    if (url === '/api/state') response = fixture;
    else if (url === '/api/screen_text') response = { enabled: true, available: true, text: 'Fictional screen text — test only.', at: Date.now() / 1000 };
    else if (url === '/api/settings') Object.assign(fixture.settings, body);
    else if (url === '/api/scan') response = { count: 1 };
    else if (url === '/api/rag/ask') response = { answer: 'A **local** fixture answer.', sources: [{ title: 'Fixture knowledge base' }] };
    else if (url === '/api/pair') response = { token: 'fictional-pairing-token' };
    else if (url === '/api/finding') fixture.findings[0].status = body.ignored ? 'ignored' : 'open';
    else if (url === '/api/folders/add') fixture.settings.folders.push(body.path);
    else if (url === '/api/folders/remove') fixture.settings.folders = fixture.settings.folders.filter(p => p !== body.path);
    return { ok: true, json: async () => structuredClone(response), blob: async () => new w.Blob(['fixture export']) };
  };
  w.eval(bundle);
  await until(() => w.document.body.dataset.webgl === 'fallback', 'React visuals should initialize with the WebGL fallback');
  if (!disconnected) await until(() => w.document.getElementById('stat-scans').textContent === '12', 'Controller should render agent data');
  const $ = id => w.document.getElementById(id);
  const click = selector => { const element = w.document.querySelector(selector); assert.ok(element, selector); element.click(); };
  const change = (element, checked) => { element.checked = checked; element.dispatchEvent(new w.Event('change', { bubbles: true })); };
  return { dom, w, $, click, change, calls, errors, fixture, close: () => w.close() };
}

test('original behavior source, IDs, API controls, and backend files are preserved', async () => {
  assert.equal(await read('frontend/src/legacy-dashboard.js'), await read('ui_original_backup/app.js'));
  const old = new JSDOM(await read('ui_original_backup/index.html'));
  const next = new JSDOM(html);
  const oldIds = [...old.window.document.querySelectorAll('[id]')].map(el => el.id);
  const newIds = [...next.window.document.querySelectorAll('[id]')].map(el => el.id);
  for (const id of oldIds) assert.equal(newIds.filter(x => x === id).length, 1, `Existing control ${id} must exist exactly once`);
  assert.equal(new Set(newIds).size, newIds.length, 'No duplicate IDs');
  for (const attr of ['data-page', 'data-goto', 'data-pair', 'data-revoke']) {
    for (const el of old.window.document.querySelectorAll(`[${attr}]`)) assert.ok(next.window.document.querySelector(`[${attr}="${el.getAttribute(attr)}"]`), `${attr} retained`);
  }
  const assets = [...next.window.document.querySelectorAll('script[src],link[href],img[src]')].map(el => el.getAttribute('src') || el.getAttribute('href'));
  assert.ok(assets.every(asset => ['/logo.svg', '/style.css', '/app.js'].includes(asset)), 'Only existing server asset routes are used');
  assert.equal(next.window.document.querySelectorAll('script:not([src])').length, 0, 'No inline scripts under the existing CSP');
  const manifest = JSON.parse(await read('frontend/tests/original-backend-sha256.json'));
  for (const [name, digest] of Object.entries(manifest)) {
    const bytes = await readFile(new URL(name, project));
    assert.equal(createHash('sha256').update(bytes).digest('hex'), digest, `Original file unchanged: ${name}`);
  }
  const build = JSON.parse(await read('frontend/BUILD_INFO.json'));
  assert.equal(build.framework, 'React Three Fiber');
  assert.equal(build.externalRuntimeImports, 0);
  old.window.close(); next.window.close();
});

test('compiled UI loads real agent fields, navigates every page, and handles OCR in fallback mode', async () => {
  const app = await launch();
  try {
    assert.equal(app.$('stat-open').textContent, '1');
    assert.equal(app.$('stat-sources').textContent, '1');
    assert.match(app.$('connection').textContent, /Local agent connected/);
    assert.equal(app.$('screen-text').value, 'Fictional screen text — test only.');
    assert.equal(app.w.location.hash, '', 'Authentication fragment is still cleared');
    assert.equal(app.w.sessionStorage.getItem('nyxora-session'), 'fixture-session');
    assert.ok(app.calls.every(call => call.auth === 'Bearer fixture-session'));
    for (const page of ['findings', 'activity', 'sources', 'settings', 'overview']) {
      app.click(`[data-page="${page}"]`);
      assert.ok(!app.$(page + '-page').classList.contains('hidden'));
      assert.equal(app.w.document.querySelectorAll('.page:not(.hidden)').length, 1);
    }
    assert.equal(app.w.document.querySelectorAll('[data-toggle]').length, 5);
    assert.equal(app.w.document.querySelectorAll('.source-card').length, 6);
    assert.equal(app.w.document.querySelectorAll('#dashboard-core .core-fallback').length, 1);
    assert.deepEqual(app.errors, []);
  } finally { app.close(); }
});

test('quick scan, assistant, masked findings, and filters keep their API contracts', async () => {
  const app = await launch();
  try {
    app.click('#scan-btn');
    assert.ok(app.$('modal').open);
    app.$('scan-text').value = 'fictional testing text';
    app.click('#run-quick-scan');
    await until(() => app.$('quick-result').textContent.includes('1 possible secret'), 'Quick scan result');
    assert.equal(app.$('scan-text').value, '');
    assert.deepEqual(app.calls.find(call => call.url === '/api/scan').body, { text: 'fictional testing text' });
    app.click('#close-modal');
    app.click('#assistant-btn');
    app.$('rag-q').value = 'How should I review a fictional exposure?';
    app.click('#rag-ask');
    await until(() => app.$('rag-answer').textContent.includes('Fixture knowledge base'), 'Assistant response');
    assert.equal(app.$('rag-answer').querySelector('strong').textContent, 'local');
    app.click('#close-modal');
    app.click('[data-page="findings"]');
    app.$('finding-search').value = 'no-matching-file';
    app.$('finding-search').dispatchEvent(new app.w.Event('input', { bubbles: true }));
    assert.equal(app.$('all-findings').querySelectorAll('[data-finding]').length, 0);
    app.$('finding-search').value = '';
    app.$('finding-search').dispatchEvent(new app.w.Event('input', { bubbles: true }));
    app.click('#all-findings button[data-finding]');
    assert.equal(app.$('modal-content').querySelector('.secret-block').textContent, '[REDACTED]');
    app.click('#ignore-finding');
    await until(() => !app.$('modal').open, 'Finding action closes the dialog');
    assert.deepEqual(app.calls.find(call => call.url === '/api/finding').body, { id: 'fixture-1', ignored: true });
    app.click('#export-btn');
    assert.ok(app.$('export-json') && app.$('export-csv'), 'Both original export options remain');
    assert.deepEqual(app.errors, []);
  } finally { app.close(); }
});

test('source switches, pause, pairing, folders, and settings retain their request bodies', async () => {
  const app = await launch();
  try {
    app.click('#pause-btn');
    await until(() => app.$('pause-label').textContent === 'Resume monitoring', 'Pause state');
    assert.deepEqual(app.calls.find(call => call.url === '/api/settings').body, { paused: true });
    app.click('[data-page="sources"]');
    const clipboard = app.w.document.querySelector('[data-toggle="clipboard"]');
    assert.equal(clipboard.checked, false);
    app.change(clipboard, true);
    await until(() => app.calls.some(call => call.body?.clipboard === true), 'Clipboard opt-in');
    app.click('[data-pair="browser"]');
    await until(() => app.$('pair-token'), 'Pairing dialog');
    assert.equal(app.$('pair-token').type, 'password');
    app.click('#reveal-token');
    assert.equal(app.$('pair-token').type, 'text');
    app.click('#close-modal');
    app.click('#add-folder-btn');
    app.$('folder-path').value = 'C:\\AnotherFixture';
    app.click('#save-folder');
    await until(() => !app.$('modal').open, 'Folder dialog closes');
    assert.ok(app.calls.some(call => call.url === '/api/folders/add' && call.body.path === 'C:\\AnotherFixture'));
    app.click('[data-page="settings"]');
    app.change(app.$('popups-toggle'), false);
    await until(() => app.calls.some(call => call.body?.popups === false), 'Popup setting retained');
    assert.deepEqual(app.errors, []);
  } finally { app.close(); }
});

test('opening sequence exits by button, replays, traps focus, and adds no monitoring requests', async () => {
  const app = await launch({ seen: false, reduced: true });
  try {
    await until(() => app.w.document.querySelector('.intro-screen'), 'Opening sequence');
    assert.equal(app.$('workspace-interface').inert, true);
    const intro = app.w.document.querySelector('.intro-screen');
    [...intro.querySelectorAll('button')].at(-1).focus();
    app.w.dispatchEvent(new app.w.KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true }));
    assert.equal(app.w.document.activeElement, intro.querySelector('.intro-skip'));
    app.click('.intro-enter');
    await until(() => !app.w.document.querySelector('.intro-screen'), 'Entry button opens dashboard');
    assert.equal(app.$('workspace-interface').inert, false);
    assert.equal(app.w.sessionStorage.getItem(INTRO_SESSION_KEY), 'yes');
    app.click('#replay-intro');
    await until(() => app.w.document.querySelector('.intro-screen'), 'Replay');
    app.w.dispatchEvent(new app.w.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await until(() => !app.w.document.querySelector('.intro-screen'), 'Escape closes opening sequence');
    app.click('#replay-intro');
    await until(() => app.w.document.querySelector('.intro-screen') && app.$('workspace-interface').inert, 'Replay before scroll entry');
    for (let i = 0; i < 12; i++) app.w.dispatchEvent(new app.w.WheelEvent('wheel', { deltaY: 180, cancelable: true }));
    await until(() => !app.w.document.querySelector('.intro-screen'), 'Scrolling enters the dashboard');
    assert.equal(app.$('workspace-interface').inert, false);
    assert.ok(app.calls.every(call => call.method === 'GET'), 'Visual controls never change monitoring');
    assert.equal(app.w.document.querySelectorAll('.cursor-layer').length, 0, 'Reduced motion uses native cursor');
    assert.deepEqual(app.errors, []);
  } finally { app.close(); }
});

test('quality and cursor controls operate locally and a failed agent is not displayed as connected', async () => {
  const app = await launch({ disconnected: true });
  try {
    assert.ok(!app.$('offline-banner').classList.contains('hidden'));
    assert.match(app.$('connection').textContent, /Disconnected/);
    assert.equal(app.w.document.body.dataset.visualQuality, 'cinematic');
    const button = app.$('visual-quality');
    button.dispatchEvent(new app.w.MouseEvent('pointermove', { bubbles: true, clientX: 220, clientY: 120 }));
    await until(() => app.w.document.body.classList.contains('nyxora-cursor-on'), 'Custom pointer activated');
    app.click('#visual-quality');
    await until(() => app.w.document.body.dataset.visualQuality === 'balanced', 'Balanced mode');
    app.click('#visual-quality');
    await until(() => app.w.document.body.dataset.visualQuality === 'still', 'Low motion mode');
    assert.equal(app.w.document.querySelectorAll('.cursor-layer').length, 0);
    assert.equal(app.$('visual-quality-label').textContent, 'Low motion');
    app.click('#visual-quality');
    await until(() => app.w.document.body.dataset.visualQuality === 'cinematic', 'Cinematic mode');
    assert.equal(app.w.localStorage.getItem(QUALITY_STORAGE_KEY), 'cinematic');
    assert.ok(app.calls.every(call => call.method === 'GET'));
    assert.deepEqual(app.errors, []);
  } finally { app.close(); }
});

test('scrolling, swiping, keyboard controls and chapter buttons move the entrance forward and backward', async () => {
  const app = await launch({ seen: false, reduced: true });
  try {
    const intro = app.w.document.querySelector('.intro-screen');
    const position = () => Number(intro.querySelector('[role="progressbar"]').getAttribute('aria-valuenow'));
    assert.equal(position(), 0);
    for (let i = 0; i < 4; i++) app.w.dispatchEvent(new app.w.WheelEvent('wheel', { deltaY: 180, cancelable: true }));
    await until(() => intro.dataset.chapter === '1', 'Scroll reveals the orbit chapter');
    assert.equal(position(), 50);
    assert.match(intro.querySelector('h1').textContent, /Zoom out/);
    for (let i = 0; i < 3; i++) app.w.dispatchEvent(new app.w.WheelEvent('wheel', { deltaY: -180, cancelable: true }));
    await until(() => intro.dataset.chapter === '0', 'Reverse scrolling rewinds the scene');
    assert.ok(position() < 20);
    app.click('.intro-chapters button:nth-child(3)');
    await until(() => intro.dataset.chapter === '2', 'Chapter navigation');
    assert.match(intro.querySelector('h1').textContent, /Zoom in/);
    const before = position();
    const touch = (type, y) => {
      const event = new app.w.Event(type, { bubbles: true, cancelable: true });
      Object.defineProperty(event, 'touches', { value: [{ clientY: y }] });
      intro.dispatchEvent(event);
    };
    touch('touchstart', 300); touch('touchmove', 460);
    await until(() => position() < before, 'Touch swipe rewinds');
    const afterSwipe = position();
    app.w.dispatchEvent(new app.w.KeyboardEvent('keydown', { key: 'ArrowDown', cancelable: true }));
    await until(() => position() > afterSwipe, 'Keyboard moves through the scene');
    app.click('.intro-skip');
    await until(() => !app.w.document.querySelector('.intro-screen'), 'Skip remains available from any chapter');
    assert.equal(app.$('workspace-interface').inert, false);
    assert.ok(app.calls.every(call => call.method === 'GET'));
    assert.deepEqual(app.errors, []);
  } finally { app.close(); }
});

test('the cinematic tour can pause and then complete its portal flight into the unchanged dashboard', async () => {
  const app = await launch({ seen: false });
  try {
    const intro = app.w.document.querySelector('.intro-screen');
    const position = () => Number(intro.querySelector('[role="progressbar"]').getAttribute('aria-valuenow'));
    app.click('.intro-tour');
    await until(() => position() > 0, 'Automatic sequence advances the camera timeline');
    app.click('.intro-tour');
    await until(() => intro.querySelector('.intro-tour').getAttribute('aria-pressed') === 'false', 'Tour pauses');
    const paused = position();
    await delay(100);
    assert.equal(position(), paused, 'Paused sequence remains stationary');
    app.click('.intro-chapters button:nth-child(3)');
    await until(() => intro.dataset.chapter === '2', 'Jump to the approach');
    app.click('.intro-tour');
    await until(() => !app.w.document.querySelector('.intro-screen'), 'Automatic portal flight finishes');
    assert.equal(app.$('workspace-interface').inert, false);
    assert.equal(app.$('stat-scans').textContent, '12');
    assert.ok(app.w.document.body.classList.contains('workspace-arriving'));
    assert.ok(app.calls.every(call => call.method === 'GET'));
    assert.deepEqual(app.errors, []);
  } finally { app.close(); }
});
