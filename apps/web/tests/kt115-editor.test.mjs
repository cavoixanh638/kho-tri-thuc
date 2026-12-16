import assert from 'node:assert/strict';
import { before, after, beforeEach, afterEach, test } from 'node:test';
import { setImmediate as settle, setTimeout as delay } from 'node:timers/promises';
import { createServer } from 'vite';
import { JSDOM, VirtualConsole } from 'jsdom';
import { fixtures } from './kt115-fixtures.mjs';

let server, ui, App, dom, root, container, saved, requests, failSave, latest;
const originalFetch = globalThis.fetch;
before(async () => {
  dom = new JSDOM('<html><body></body></html>', { url: 'http://127.0.0.1/', pretendToBeVisual: true, virtualConsole: new VirtualConsole() });
  for (const name of ['window', 'document', 'sessionStorage', 'navigator', 'HTMLElement', 'Element', 'Node', 'Event', 'MouseEvent', 'CustomEvent', 'MutationObserver', 'getComputedStyle']) {
    Object.defineProperty(globalThis, name, { value: name === 'getComputedStyle' ? dom.window[name].bind(dom.window) : dom.window[name], configurable: true, writable: true });
  }
  window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} });
  window.scrollTo = () => {};
  globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  Object.defineProperty(document, 'fonts', { value: new dom.window.EventTarget(), configurable: true });
  globalThis.requestAnimationFrame = window.requestAnimationFrame.bind(window);
  globalThis.cancelAnimationFrame = window.cancelAnimationFrame.bind(window);
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  server = await createServer({ server: { middlewareMode: true, hmr: false }, appType: 'custom', logLevel: 'silent' });
  ui = await server.ssrLoadModule('/tests/kt115-entry.tsx');
  ({ App } = await server.ssrLoadModule('/src/App.tsx'));
});
const response = (data, status = 200) => new Response(JSON.stringify(data), { status });
beforeEach(() => {
  sessionStorage.clear(); requests = []; failSave = false; latest = undefined;
  saved = { item_id: 'kt115', kind: 'text', title: 'Bài kiểm thử', description: '', note: 'Gốc', saved_at: '2026-11-20T00:00:00Z', updated_at: '2026-11-20T00:00:00Z', published_at: null, favorite: false, deleted: false, classification_status: 'unclassified', original_url: '', source_fetch: 'not_applicable', content_extract: 'done', asset_storage: 'not_applicable', assets: [] };
  container = document.createElement('div'); document.body.append(container); root = ui.createRoot(container);
  globalThis.fetch = async (path, options = {}) => {
    requests.push({ path, ...options });
    if (path.endsWith('/items/kt115')) {
      if (options.method === 'PATCH') {
        if (failSave) return response({}, 503);
        saved = { ...saved, ...JSON.parse(options.body) };
      }
      return response(latest ?? saved);
    }
    if (path.includes('/organization')) return response({ topics: [], projects: [], tags: [] });
    return response({ results: [], next_offset: null });
  };
});
afterEach(async () => { await ui.act(async () => root.unmount()); container.remove(); });
after(async () => { globalThis.fetch = originalFetch; await server.close(); dom.window.close(); });
async function render() {
  await ui.act(async () => { root.render(ui.createElement(ui.MantineProvider, null, ui.createElement(ui.ItemScreen, { id: 'kt115', csrf: 'fixture-csrf' }))); await settle(); });
}
async function click(label) {
  const button = [...container.querySelectorAll('button')].find((node) => node.textContent === label);
  assert.ok(button, label);
  await ui.act(async () => { button.click(); await settle(); });
}
const field = () => container.querySelector('.markdown-editor textarea');
async function input(value) {
  await ui.act(async () => {
    Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set.call(field(), value);
    field().dispatchEvent(new window.Event('input', { bubbles: true })); await settle();
  });
}
async function event(type, options = {}) {
  await ui.act(async () => {
    field().dispatchEvent(type.startsWith('composition') ? new window.CompositionEvent(type, { bubbles: true, ...options }) : new window.KeyboardEvent(type, { bubbles: true, cancelable: true, ...options })); await settle();
  });
}
async function reload() {
  await ui.act(async () => root.unmount()); root = ui.createRoot(container); await render();
}
test('corpus contains exactly 40 distinct fixtures', () => { assert.equal(fixtures.length, 40); assert.equal(new Set(fixtures.map(([id]) => id)).size, 40); });
for (const [id, raw, selector, expected] of fixtures) test(`raw + HTML round trip: ${id}`, async () => {
  saved.note = raw; await render(); await click('Chỉnh sửa');
  assert.equal(sessionStorage.length, 0, 'opening does not create a draft or mutate raw');
  await click('Soạn + Xem trước');
  assert.equal(container.querySelector(`.markdown-editor-preview ${selector}`)?.textContent, expected);
  await click('Đọc bản nháp'); await click('Soạn thảo');
  const suffix = '\n\nSửa chủ ý ✓';
  await input(field().value + suffix);
  await click('Lưu thay đổi');
  const newline = raw.match(/\r\n|\r|\n/)?.[0] ?? '\n';
  const intended = raw + suffix.replace(/\n/g, newline);
  assert.deepEqual(Buffer.from(saved.note), Buffer.from(intended), 'unexpected_changed_bytes = 0');
  const patches = requests.filter((request) => request.method === 'PATCH');
  assert.equal(patches.length, 1); assert.deepEqual(JSON.parse(patches[0].body), { note: intended });
  assert.equal(patches[0].headers.get('X-CSRFToken'), 'fixture-csrf');
  assert.equal(sessionStorage.length, 0);
  await reload();
  assert.equal(container.querySelector('.raw-knowledge pre').textContent, intended);
  assert.equal(container.querySelector(`.knowledge-text ${selector}`)?.textContent, expected);
  assert.equal(container.querySelectorAll('script,img,iframe').length, 0);
  assert.equal(container.querySelectorAll('a[href^="javascript:"],a[href^="data:"]').length, 0);
  assert.ok(requests.every(({ method, path }) => !method || method === 'PATCH' && path.endsWith('/items/kt115')), 'no capture/asset/Drive writes');
});
test('failed network save retains draft, survives remount, retries once and clears recovery', async () => {
  await render(); await click('Chỉnh sửa'); await input('Bản nháp chưa gửi'); failSave = true;
  await click('Lưu thay đổi'); assert.equal(field().value, 'Bản nháp chưa gửi');
  await reload(); assert.equal(field().value, 'Bản nháp chưa gửi'); assert.match(container.textContent, /Đã khôi phục/);
  failSave = false; await click('Lưu thay đổi'); assert.equal(saved.note, 'Bản nháp chưa gửi'); assert.equal(sessionStorage.length, 0);
});
test('composition blocks submit and shortcuts, then Ctrl+Enter saves committed Vietnamese', async () => {
  await render(); await click('Chỉnh sửa'); await event('compositionstart'); await input('Tiếng Việt');
  await event('keydown', { key: 'Enter', ctrlKey: true, isComposing: true }); await click('Lưu thay đổi');
  assert.equal(requests.filter(({ method }) => method === 'PATCH').length, 0);
  await event('compositionend', { data: 'Việt' });
  await event('keydown', { key: 'ArrowLeft' }); await event('keydown', { key: 'Backspace' });
  assert.equal(field().value, 'Tiếng Việt', 'jsdom dispatch does not emulate native edits');
  await event('keydown', { key: 'Enter', ctrlKey: true }); assert.equal(saved.note, 'Tiếng Việt');
});
test('discard requires explicit choice; beforeunload warns while dirty; expiry removes drafts', async () => {
  await render(); await click('Chỉnh sửa'); await input('Nháp');
  const leaving = new window.Event('beforeunload', { cancelable: true }); window.dispatchEvent(leaving); assert.equal(leaving.defaultPrevented, true);
  await click('Hủy'); assert.ok(field()); await click('Tiếp tục soạn'); assert.equal(field().value, 'Nháp');
  await click('Hủy'); await click('Bỏ bản nháp'); assert.equal(sessionStorage.length, 0); assert.equal(saved.note, 'Gốc');
  await click('Chỉnh sửa'); await input('Riêng tư');
  await ui.act(async () => window.dispatchEvent(new window.Event('session-expired'))); assert.equal(sessionStorage.length, 0);
});
test('observed concurrent edit blocks PATCH and retains draft', async () => {
  await render(); await click('Chỉnh sửa'); await input('Nháp của tôi'); latest = { ...saved, note: 'Sửa ở phiên khác' };
  await click('Lưu thay đổi'); assert.match(container.textContent, /Nội dung đã thay đổi ở phiên khác/); assert.equal(field().value, 'Nháp của tôi');
  assert.equal(requests.filter(({ method }) => method === 'PATCH').length, 0);
});
test('editing in middle preserves mixed newlines and decomposed Unicode around the changed span', () => {
  assert.equal(ui.editRawMarkdown('A\r\nB\nC\rD', 'A\nViệt\nC\nD'), 'A\r\nViệt\nC\rD');
  assert.equal(ui.editRawMarkdown('Tiếng\r\nViệt', 'Tiếng\nViệt!'), 'Tiếng\r\nViệt!');
  assert.equal(ui.editRawMarkdown('a\r\nb', 'a\nb'), 'a\r\nb');
});
test('storage quota failure is visible and the live draft remains saveable', async () => {
  const prototype = window.Storage.prototype, original = prototype.setItem;
  prototype.setItem = () => { throw new window.DOMException('quota', 'QuotaExceededError'); };
  try {
    await render(); await click('Chỉnh sửa'); await input('Nháp còn trong bộ nhớ');
    assert.match(container.querySelector('form').textContent, /Không lưu được bản nháp trong tab/);
    await click('Lưu thay đổi'); assert.equal(saved.note, 'Nháp còn trong bộ nhớ');
  } finally { prototype.setItem = original; }
});


test('WS-03 tab navigation persists dirty Markdown before switch; storage failure blocks tab navigation',async()=>{
 await render();await click('Chỉnh sửa');await input('Nháp khi đổi tab');
 const event=new window.Event('knowledge-before-tab-navigation',{cancelable:true});
 assert.equal(window.dispatchEvent(event),true);
 assert.ok(sessionStorage.getItem('kt-markdown-draft-v1:kt115').includes('Nháp khi đổi tab'));
 const original=window.Storage.prototype.setItem;
 window.Storage.prototype.setItem=function(){throw Error('quota');};
 try{
   const denied=new window.Event('knowledge-before-tab-navigation',{cancelable:true});
   await ui.act(async()=>{assert.equal(window.dispatchEvent(denied),false);await settle();});
   assert.equal(field().value,'Nháp khi đổi tab');assert.match(container.textContent,/Không lưu được bản nháp trong tab/);
 }finally{window.Storage.prototype.setItem=original;}
});


const workspaceNoteId = '12345678-1234-4567-89ab-123456789abc';
const workspaceNote = '#/muc/' + workspaceNoteId;
const historyPage = '#/lich-su';
const searchPage = '#/tim-kiem';

async function renderWorkspace(initialPath) {
  let authenticated = true;
  const itemFetch = globalThis.fetch;
  saved.item_id = workspaceNoteId;
  globalThis.fetch = async (path, options = {}) => {
    if (path.endsWith('/session')) {
      if (options.method === 'DELETE') authenticated = false;
      return response({ authenticated, username: authenticated ? 'fixture' : null, csrf_token: 'fixture-csrf' });
    }
    if (path.endsWith('/knowledge-tree')) return response({ nodes: [] });
    if (path.endsWith('/groups')) return response({ topics: [], projects: [], tags: [] });
    if (path.endsWith('/structure')) return response({ item_id: workspaceNoteId, home_topic_id: null, ancestors: [], children: [] });
    if (path.endsWith('/navigation/tabs?ids=' + workspaceNoteId)) return response({ items: [] });
    return itemFetch(path.replace(workspaceNoteId, 'kt115'), options);
  };
  if (initialPath) window.history.replaceState(null, '', initialPath);
  await ui.act(async () => {
    root.render(ui.createElement(ui.MantineProvider, null, ui.createElement(App)));
    await settle();
  });
  return () => { authenticated = false; };
}

async function changeHash(navigate, expected) {
  await ui.act(async () => {
    const controller = new window.AbortController();
    let timeout;
    try {
      await new Promise((resolve, reject) => {
        timeout = setTimeout(() => reject(new Error('Expected hash ' + expected)), 1000);
        window.addEventListener('hashchange', () => {
          if (window.location.hash === expected) resolve();
        }, { signal: controller.signal });
        navigate();
      });
    } finally {
      clearTimeout(timeout);
      controller.abort();
    }
  });
  assert.equal(window.location.hash, expected);
}

test('WS-03 header and browser Back/Forward keep an unstorable draft, then retain the original history', async () => {
  await renderWorkspace(historyPage);
  await changeHash(() => { window.location.hash = workspaceNote; }, workspaceNote);
  await changeHash(() => { window.location.hash = searchPage; }, searchPage);
  await changeHash(() => window.history.back(), workspaceNote);
  await ui.act(async () => root.unmount());
  root = ui.createRoot(container);
  await renderWorkspace();
  await click('Chỉnh sửa');

  const storage = window.Storage.prototype;
  const original = storage.setItem;
  storage.setItem = () => { throw new window.DOMException('quota', 'QuotaExceededError'); };
  try {
    await input('Nháp đang soạn');
    const anchor = container.querySelector('.desktop-nav a[href="' + historyPage + '"]');
    await ui.act(async () => {
      assert.equal(anchor.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true })), false);
    });
    assert.equal(window.location.hash, workspaceNote);
    assert.match(container.textContent, /Không lưu được bản nháp trong tab/);

    await click('Điều hướng');
    await ui.act(async () => delay(150));
    const mobileLink = document.querySelector('[role="menuitem"][href="' + searchPage + '"]');
    assert.ok(mobileLink);
    await ui.act(async () => {
      assert.equal(mobileLink.dispatchEvent(new window.MouseEvent('click', { bubbles: true, cancelable: true })), false);
      container.querySelector('.skip-link').click();
    });
    assert.equal(document.activeElement, container.querySelector('main'));
    assert.equal(window.location.hash, workspaceNote);

    await changeHash(() => window.history.back(), workspaceNote);
    assert.equal(field().value, 'Nháp đang soạn');
    await changeHash(() => window.history.forward(), workspaceNote);
    assert.equal(field().value, 'Nháp đang soạn');
  } finally {
    storage.setItem = original;
  }

  await changeHash(() => window.history.back(), historyPage);
  assert.equal(field(), null);
  assert.match(container.textContent, /Lịch sử tiếp nhận/);
  await changeHash(() => window.history.forward(), workspaceNote);
  assert.equal(field().value, 'Nháp đang soạn');
  await changeHash(() => window.history.forward(), searchPage);
  assert.equal(field(), null);
});

test('WS-03 a blocked new hash leaves one editor entry and Back still reaches history', async () => {
  await renderWorkspace(historyPage);
  await changeHash(() => { window.location.hash = workspaceNote; }, workspaceNote);
  await click('Chỉnh sửa');
  const storage = window.Storage.prototype;
  const original = storage.setItem;
  try {
    storage.setItem = () => { throw new window.DOMException('quota', 'QuotaExceededError'); };
    await input('Nháp trước khi chuyển trang');
    await changeHash(() => { window.location.hash = searchPage; }, workspaceNote);
    assert.equal(field().value, 'Nháp trước khi chuyển trang');
  } finally {
    storage.setItem = original;
  }
  await changeHash(() => window.history.back(), historyPage);
  await changeHash(() => window.history.forward(), workspaceNote);
  assert.equal(field().value, 'Nháp trước khi chuyển trang');
});

test('WS-03 session expiry still clears an unstorable draft and allows navigation', async () => {
  const expire = await renderWorkspace(workspaceNote);
  await click('Chỉnh sửa');
  const storage = window.Storage.prototype;
  const original = storage.setItem;
  storage.setItem = () => { throw new window.DOMException('quota', 'QuotaExceededError'); };
  try {
    await input('Bản nháp riêng');
    await changeHash(() => {
      expire();
      window.dispatchEvent(new window.Event('session-expired'));
      window.location.hash = historyPage;
    }, historyPage);
    assert.equal(field(), null);
    assert.ok(container.querySelector('input[autocomplete="current-password"]'));
  } finally {
    storage.setItem = original;
  }
});

test('EDIT-04 formatting helper preserves raw mixed line endings and decomposed Unicode inside selection',()=>{
 const raw='Đầu\r\nTiếng Việt\nCuối\rKhác';
 const display=raw.replace(/\r\n?/g,'\n');
 const start=display.indexOf('Tie'),end=display.indexOf('Cuối')+4;
 assert.equal(ui.formatMarkdown(raw,start,end,'bold').raw,'Đầu\r\n**Tiếng Việt\nCuối**\rKhác');
 assert.equal(ui.formatMarkdown(raw,start,end,'bullet').raw,'Đầu\r\n- Tiếng Việt\n- Cuối\rKhác');
});
test('EDIT-04 toolbar formats selected Markdown, explicit undo/redo, no save until confirmed',async()=>{
 saved.note='Trước Tiếng Việt sau';await render();await click('Chỉnh sửa');
 await ui.act(async()=>{field().focus();field().setSelectionRange(6,16);await settle();});
 const bold=container.querySelector('button[aria-label="In đậm"]');
 await ui.act(async()=>{bold.click();await new Promise(r=>setTimeout(r,30));});
 assert.equal(field().value,'Trước **Tiếng Việt** sau');
 await ui.act(async()=>{container.querySelector('button[aria-label="Hoàn tác định dạng"]').click();await settle();});
 assert.equal(field().value,'Trước Tiếng Việt sau');
 await ui.act(async()=>{container.querySelector('button[aria-label="Làm lại định dạng"]').click();await settle();});
 assert.equal(field().value,'Trước **Tiếng Việt** sau');
 assert.equal(requests.filter(row=>row.method==='PATCH').length,0);
 await click('Lưu thay đổi');assert.equal(saved.note,'Trước **Tiếng Việt** sau');
});
