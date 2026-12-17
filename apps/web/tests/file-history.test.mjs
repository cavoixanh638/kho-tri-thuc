import assert from 'node:assert/strict';
import { after, afterEach, before, beforeEach, test } from 'node:test';
import { setImmediate as settle } from 'node:timers/promises';
import { createServer } from 'vite';
import { JSDOM, VirtualConsole } from 'jsdom';

let server, ui, dom, root, container;
const originalFetch = globalThis.fetch;
const username = 'g02-fixture';
const session = { authenticated: true, username, csrf_token: 'fixture-csrf' };
const filename = 'Tài liệu thử – đêm.pdf';
const first = { item_id: 'item-a', asset_id: 'asset-a', capture_id: 'event-a', received_at: '2026-12-13T16:59:00Z', state: 'queued' };
const second = { item_id: 'item-b', asset_id: 'asset-b', capture_id: 'event-b', received_at: '2026-12-13T17:00:00Z', state: 'queued' };
const event = (receipt, raw_text = filename) => ({
  capture_id: receipt.capture_id, item_id: receipt.item_id, received_at: receipt.received_at,
  raw_kind: 'file', raw_text, original_url: '', source_channel: 'upload', state: 'received',
});
const page = results => ({ results, next_offset: null });
function response(data, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
}
before(async () => {
  dom = new JSDOM('<!doctype html><html><body></body></html>', {
    url: 'http://127.0.0.1:5173/', pretendToBeVisual: true, virtualConsole: new VirtualConsole(),
  });
  for (const name of ['window', 'document', 'navigator', 'HTMLElement', 'Element', 'Node', 'Event', 'MouseEvent', 'CustomEvent', 'MutationObserver', 'getComputedStyle']) {
    Object.defineProperty(globalThis, name, { value: name === 'getComputedStyle' ? dom.window[name].bind(dom.window) : dom.window[name], configurable: true, writable: true });
  }
  window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} });
  globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  Object.defineProperty(document, 'fonts', { value: new dom.window.EventTarget(), configurable: true });
  globalThis.requestAnimationFrame = window.requestAnimationFrame.bind(window);
  globalThis.cancelAnimationFrame = window.cancelAnimationFrame.bind(window);
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  server = await createServer({ server: { middlewareMode: true, hmr: false, host: '127.0.0.1' }, appType: 'custom', logLevel: 'silent' });
  ui = await server.ssrLoadModule('/tests/file-history-entry.tsx');
});
beforeEach(() => {
  window.history.replaceState(null, '', '/#/gui');
  ui.clearCaptureDraft(username);
  container = document.createElement('div');
  document.body.append(container);
  root = ui.createRoot(container);
});
afterEach(async () => {
  await ui.act(async () => { root.unmount(); await settle(); });
  container.remove();
  globalThis.fetch = originalFetch;
});
after(async () => { await server?.close(); dom?.window.close(); });
async function render(component = ui.CaptureScreen, props = { csrf: 'fixture-csrf' }) {
  await ui.act(async () => {
    root.render(ui.createElement(ui.MantineProvider, { forceColorScheme: 'light' }, ui.createElement(component, props)));
    await settle(); await settle();
  });
}
async function input(field, value) {
  const proto = field.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
  await ui.act(async () => {
    Object.getOwnPropertyDescriptor(proto, 'value').set.call(field, value);
    field.dispatchEvent(new window.Event('input', { bubbles: true }));
    await settle();
  });
}
async function choose(...files) {
  const picker = container.querySelector('input[type="file"]');
  Object.defineProperty(picker, 'files', { value: files, configurable: true });
  await ui.act(async () => { picker.dispatchEvent(new window.Event('change', { bubbles: true })); await settle(); });
}
const file = (bytes = 'fixture', name = filename) => new File([bytes], name, { type: 'application/pdf' });
async function submit() {
  await ui.act(async () => {
    container.querySelector('form').dispatchEvent(new window.Event('submit', { bubbles: true, cancelable: true }));
    await settle(); await settle();
  });
}
const recentRows = () => [...container.querySelectorAll('[aria-labelledby="recent-title"] .capture-entry')];
const receiptRows = () => [...container.querySelectorAll('.receipt li')];
const hrefs = rows => rows.map(row => (row.matches('a') ? row : row.querySelector('a')).getAttribute('href'));
const times = rows => rows.map(row => row.querySelector('time')?.dateTime);
function assertVietnamTime(row, date, time) {
  assert.ok(row.querySelector('time'));
  const text = row.querySelector('time').textContent;
  assert.ok(text.includes(date), text);
  assert.ok(text.includes(time), text);
}

test('partial batch refreshes after the first ACK even while next upload waits; retry sends only remaining key', async () => {
  let finishSecond, attempts = [], events = [], historyReads = 0, retry = false, notifications = 0;
  const notify = () => { notifications++; };
  window.addEventListener('knowledge-explorer-changed', notify);
  try {
    globalThis.fetch = async (path, options) => {
      if (path.endsWith('/session')) return response(session);
      if (path.endsWith('/uploads')) {
        attempts.push({ key: options.headers.get('Idempotency-Key'), name: options.body.get('file').name, note: options.body.get('note') });
        if (attempts.length === 1) { events.unshift(event(first)); return response(first, 201); }
        if (!retry) return new Promise(resolve => {
          finishSecond = () => {
            events.unshift(event(second));
            resolve(response({}, 503));
          };
        });
        return response(second, 200);
      }
      if (path.startsWith('/api/v1/captures?')) { historyReads++; return response(page(events)); }
      return response(page([]));
    };
    await render(); await input(container.querySelector('textarea'), 'Chú thích tiếng Việt');
    await choose(file('a'), file('b')); await submit();
    assert.ok(finishSecond, 'second upload is still unresolved');
    assert.equal(notifications, 1);
    assert.ok(historyReads >= 2, 'recent history refreshed after first ACK');
    assert.deepEqual(hrefs(receiptRows()), ['#/muc/item-a']);
    assert.deepEqual(hrefs(recentRows()), ['#/muc/item-a']);
    assert.equal(receiptRows()[0].querySelector('strong').textContent, filename);
    assert.deepEqual(times(receiptRows()), [first.received_at]);
    assertVietnamTime(receiptRows()[0], '13/12/2026', '23:59');
    assert.equal(ui.readCaptureFiles(username).length, 1);
    const failedKey = attempts[1].key;
    assert.notEqual(attempts[0].key, failedKey, 'same filename is not identity');
    await ui.act(async () => { finishSecond(); await settle(); await settle(); });
    assert.match(container.querySelector('[role="alert"]').textContent, /Chưa xác nhận tệp/);
    assert.equal(container.querySelector('textarea').value, 'Chú thích tiếng Việt');
    assert.equal(ui.readCaptureFiles(username)[0].key, failedKey);
    assert.equal(notifications, 1, 'failure did not emit an ACK event');
    assert.equal(receiptRows().length, 1);
    assert.deepEqual(hrefs(recentRows()), ['#/muc/item-a']);
    retry = true; await submit();
    assert.equal(attempts.length, 3);
    assert.deepEqual(attempts[2], attempts[1]);
    assert.equal(notifications, 2);
    assert.deepEqual(hrefs(receiptRows()), ['#/muc/item-a', '#/muc/item-b']);
    assert.deepEqual(hrefs(recentRows()), ['#/muc/item-b', '#/muc/item-a']);
    assert.deepEqual(times(receiptRows()), [first.received_at, second.received_at]);
    assertVietnamTime(receiptRows()[1], '14/12/2026', '00:00');
    assert.equal(ui.readCaptureFiles(username).length, 0);
    assert.equal(container.querySelector('textarea').value, '');
    assert.ok(!container.querySelector('.receipt').textContent.includes('Đã xác minh trên Drive'));
  } finally { window.removeEventListener('knowledge-explorer-changed', notify); }
});

test('file receipt and history use the same Vietnamese basename for Windows paths', async () => {
  const names = ['Bản thảo: đêm.pdf', filename];
  const uploads = [first, second];
  const events = [];
  let index = 0;
  globalThis.fetch = async path => {
    if (path.endsWith('/session')) return response(session);
    if (path.endsWith('/uploads')) {
      const receipt = uploads[index];
      events.unshift(event(receipt, names[index]));
      index++;
      return response(receipt, 201);
    }
    return response(page(events));
  };
  await render();
  await choose(file('a', 'C:\\Riêng tư\\' + names[0]), file('b', 'D:' + names[1]));
  await submit();
  assert.deepEqual(receiptRows().map(row => row.querySelector('strong').textContent), names);
  assert.deepEqual(recentRows().map(row => row.querySelector('.capture-preview').textContent), [...names].reverse());
  await render(ui.HistoryScreen, {});
  assert.deepEqual([...container.querySelectorAll('.capture-original')].map(row => row.textContent), [...names].reverse());
});

test('legacy upload receipts with omitted or null event fields do not invent a history event or verification', async () => {
  let reads = 0, index = 0;
  const receipts = [
    { item_id: 'legacy-item', asset_id: 'legacy-asset', state: 'succeeded' },
    { item_id: 'legacy-replay', asset_id: 'legacy-replay-asset', state: 'succeeded', capture_id: null, received_at: null },
  ];
  globalThis.fetch = async path => {
    if (path.endsWith('/session')) return response(session);
    if (path.endsWith('/uploads')) return response(receipts[index++]);
    if (path.startsWith('/api/v1/captures?')) reads++;
    return response(page([]));
  };
  await render(); await choose(file('a'), file('b')); await submit();
  assert.deepEqual(hrefs(receiptRows()), ['#/muc/legacy-item', '#/muc/legacy-replay']);
  for (const row of receiptRows()) {
    assert.equal(row.querySelector('time'), null);
    assert.match(row.textContent, /Máy chủ chưa cung cấp giờ tiếp nhận/);
    assert.doesNotMatch(row.textContent, /Lượt gửi:|Đã xác minh trên Drive/);
  }
  assert.ok(reads >= 2);
  assert.equal(recentRows().length, 0);
  assert.match(container.querySelector('[aria-labelledby="recent-title"]').textContent, /Lượt gửi đầu tiên/);
  await render(ui.HistoryScreen, {});
  assert.equal(container.querySelectorAll('.capture-entry').length, 0);
});

test('explicit verified and failed processing states are distinguished from acceptance', async () => {
  let index = 0;
  const receipts = [{ ...first, state: 'verified' }, { ...second, state: 'failed' }];
  globalThis.fetch = async path => path.endsWith('/session') ? response(session)
    : path.endsWith('/uploads') ? response(receipts[index++]) : response(page([]));
  await render(); await choose(file('a'), file('b')); await submit();
  assert.equal(receiptRows().length, 2);
  assert.match(receiptRows()[0].textContent, /Đã xác minh trên Drive/);
  assert.match(receiptRows()[1].textContent, /Tác vụ xử lý báo lỗi; chưa xác nhận Drive/);
  assert.doesNotMatch(receiptRows()[1].textContent, /Đã xác minh trên Drive/);
  assert.equal(container.querySelectorAll('.receipt time').length, 2);
});

test('history renders distinct file events and filters inclusive Vietnam days, not UTC dates', async () => {
  const records = [event(second), event(first)];
  const requests = [];
  globalThis.fetch = async path => {
    const query = new URL(path, window.location.origin).searchParams;
    requests.push(query);
    const from = query.get('received_from'), before = query.get('received_before');
    return response(page(records.filter(row => (!from || Date.parse(row.received_at) >= Date.parse(from))
      && (!before || Date.parse(row.received_at) < Date.parse(before)))));
  };
  await render(ui.HistoryScreen, {});
  const rows = () => [...container.querySelectorAll('.capture-entry')];
  assert.deepEqual(hrefs(rows()), ['#/muc/item-b', '#/muc/item-a']);
  assert.ok(rows().every(row => row.querySelector('.capture-kind').textContent === 'Tệp'));
  assert.ok(rows().every(row => row.querySelector('.capture-original').textContent === filename));
  assertVietnamTime(rows()[0], '14/12/2026', '00:00');
  assertVietnamTime(rows()[1], '13/12/2026', '23:59');
  assert.doesNotMatch(container.textContent, /Đã xác minh trên Drive/);
  const [from, to] = container.querySelectorAll('input[type="date"]');
  await input(from, '2026-12-13'); await input(to, '2026-12-13'); await submit();
  assert.equal(requests.at(-1).get('received_from'), '2026-12-13T00:00:00+07:00');
  assert.equal(requests.at(-1).get('received_before'), '2026-12-13T17:00:00.000Z');
  assert.equal(requests.at(-1).get('offset'), '0');
  assert.deepEqual(hrefs(rows()), ['#/muc/item-a']);
  // Change the date range to the next local day.
  await input(to, '2026-12-14'); await input(from, '2026-12-14'); await submit();
  assert.deepEqual(hrefs(rows()), ['#/muc/item-b']);
  await ui.act(async () => {
    [...container.querySelectorAll('button')].find(button => button.textContent === 'Xóa bộ lọc').click(); await settle(); await settle();
  });
  assert.deepEqual(hrefs(rows()), ['#/muc/item-b', '#/muc/item-a']);
  assert.equal(requests.at(-1).has('received_from'), false);
  assert.equal(requests.at(-1).has('received_before'), false);
});

test('text and link keep exact payloads and emit explorer updates only after ACK', async () => {
  const sent = [], records = [];
  let notifications = 0;
  const notify = () => notifications++;
  window.addEventListener('knowledge-explorer-changed', notify);
  try {
    globalThis.fetch = async (path, options) => {
      if (path.endsWith('/session')) return response(session);
      if (path === '/api/v1/captures' && options.method === 'POST') {
        const body = JSON.parse(options.body);
        sent.push(body);
        const ack = { capture_id: 'event-' + sent.length, item_id: 'note-' + sent.length, received_at: first.received_at, state: 'received' };
        records.unshift({ ...ack, raw_kind: body.kind, raw_text: body.text, original_url: body.url ?? '', source_channel: body.source_channel });
        return response(ack, 201);
      }
      return response(page(records));
    };
    await render();
    const note = '# Bản gốc\n\n  Tiếng Việt **giữ nguyên**  ';
    await input(container.querySelector('textarea'), note); await submit();
    assert.deepEqual(sent[0], { kind: 'text', source_channel: 'web', text: note });
    assert.equal(notifications, 1);
    await input(container.querySelector('textarea'), 'https://example.invalid/nguon\nChú thích'); await submit();
    assert.deepEqual(sent[1], { kind: 'link', source_channel: 'web', url: 'https://example.invalid/nguon', text: 'Chú thích' });
    assert.equal(notifications, 2);
    assert.deepEqual(hrefs(recentRows()), ['#/muc/note-2', '#/muc/note-1']);
    assert.equal(recentRows()[0].querySelector('.capture-preview').textContent, sent[1].url);
    assert.equal(recentRows()[1].querySelector('.capture-preview').textContent, note);
    await render(ui.HistoryScreen, {});
    assert.equal(container.querySelector('.capture-annotation').textContent, 'Chú thích');
    assert.deepEqual(hrefs([...container.querySelectorAll('.capture-entry')]), ['#/muc/note-2', '#/muc/note-1']);
  } finally { window.removeEventListener('knowledge-explorer-changed', notify); }
});

test('unacknowledged first upload preserves draft and key without changing history or emitting event', async () => {
  let notifications = 0, key, reads = 0;
  const notify = () => notifications++;
  window.addEventListener('knowledge-explorer-changed', notify);
  try {
    globalThis.fetch = async (path, options) => {
      if (path.endsWith('/session')) return response(session);
      if (path.endsWith('/uploads')) { key = options.headers.get('Idempotency-Key'); throw new TypeError('fixture network'); }
      if (path.startsWith('/api/v1/captures?')) reads++;
      return response(page([]));
    };
    await render(); await input(container.querySelector('textarea'), 'Bản nháp');
    await choose(file()); const initialReads = reads; await submit();
    assert.equal(notifications, 0);
    assert.equal(reads, initialReads);
    assert.equal(receiptRows().length, 0);
    assert.equal(recentRows().length, 0);
    assert.equal(ui.readCaptureFiles(username)[0].key, key);
    assert.equal(ui.readCaptureDraft(username).note, 'Bản nháp');
  } finally { window.removeEventListener('knowledge-explorer-changed', notify); }
});
