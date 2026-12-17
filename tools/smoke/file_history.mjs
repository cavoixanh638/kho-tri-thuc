/** One synthetic upload through the built app. Requires a fresh, isolated QA account. */
import assert from 'node:assert/strict';
import { setTimeout as delay } from 'node:timers/promises';
import { Browser } from './p08_cdp.mjs';
import { makePdf } from './pdf_fixture.mjs';
import { qaUrl, qaDatabase } from './p08_report.mjs';

const url = qaUrl(process.env.KT_JOURNEY_URL);
qaDatabase(process.env.KT_JOURNEY_DB_NAME);
assert.equal(process.env.KT_JOURNEY_ISOLATED, 'YES');
const username = process.env.KT_JOURNEY_USER;
const password = process.env.KT_JOURNEY_PASSWORD;
assert.ok(username === 'kt-joint-qa' && password, 'Fresh synthetic account required');
const filename = 'Biên bản thử nghiệm.pdf';
const browser = await Browser.launch();
try {
  const page = await browser.newPage();
  async function wait(selector) {
    for (let i = 0; i < 150; i++) {
      if (await page.eval(s => !!document.querySelector(s), selector)) return;
      await delay(100);
    }
    throw Error('Timed out waiting for ' + selector);
  }
  async function get(path) {
    return page.eval(async p => {
      const response = await fetch('/api/v1' + p);
      if (!response.ok) throw Error('HTTP ' + response.status);
      return response.json();
    }, path);
  }
  await page.goto(url + '/#/gui');
  await wait('input[autocomplete="username"]');
  for (const [selector, text] of [['input[autocomplete="username"]', username], ['input[type="password"]', password]]) {
    await page.eval(s => document.querySelector(s).focus(), selector);
    await page.send('Input.insertText', { text });
  }
  await page.eval(() => document.querySelector('input[type="password"]').form.requestSubmit());
  await wait('.capture-file-input');
  await wait('.library-tree-shell');
  assert.equal((await get('/session')).username, username);
  assert.equal((await get('/items')).results.length, 0);
  assert.equal((await get('/captures')).results.length, 0);

  await page.eval(({ name, bytes }) => {
    window.qaTree = document.querySelector('.library-tree-shell');
    window.qaChanges = 0;
    window.addEventListener('knowledge-explorer-changed', () => window.qaChanges++);
    const input = document.querySelector('.capture-file-input');
    const data = new DataTransfer();
    data.items.add(new File([new Uint8Array(bytes)], name, { type: 'application/pdf' }));
    input.files = data.files;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }, { name: filename, bytes: Array.from(makePdf()) });
  await wait('.capture-file-row');
  await page.eval(() => document.querySelector('#capture-input').form.requestSubmit());
  await wait('.receipt li time');
  await wait('.capture-list.compact a.capture-entry');
  const { results } = await get('/captures');
  assert.equal(results.length, 1);
  const [row] = results;
  assert.equal(row.raw_kind, 'file');
  assert.equal(row.raw_text, filename);
  assert.equal(row.original_url, '');
  assert.equal(row.source_channel, 'upload');
  assert.ok(row.item_id && row.capture_id && row.received_at);
  const href = '#/muc/' + row.item_id;
  assert.ok(await page.eval(({ row, href }) => {
    const receipt = document.querySelector('.receipt');
    const recent = document.querySelector('.capture-list.compact a.capture-entry');
    return receipt.querySelector('strong').textContent === row.raw_text
      && receipt.innerText.includes(row.capture_id) && receipt.innerText.includes('Chưa xác nhận')
      && receipt.querySelector('a').hash === href && receipt.querySelector('time').dateTime === row.received_at
      && recent.hash === href && recent.innerText.includes(row.raw_text) && window.qaChanges > 0;
  }, { row, href }), 'Receipt, recent entry or tree refresh mismatch');

  await page.eval(() => document.querySelector('.panel-heading a[href="#/lich-su"]').click());
  await wait('.capture-list:not(.compact) a.capture-entry');
  assert.ok(await page.eval(({ row, href }) => {
    const entries = document.querySelectorAll('.capture-list:not(.compact) a.capture-entry');
    return entries.length === 1 && entries[0].hash === href
      && entries[0].querySelector('.capture-original').textContent === row.raw_text
      && entries[0].querySelector('time').dateTime === row.received_at;
  }, { row, href }), 'History mismatch');
  await page.eval(() => document.querySelector('a.capture-entry').click());
  await wait('.workspace-tab.is-active[data-tab-id="' + row.item_id + '"]');
  assert.ok(await page.eval(h => location.hash === h &&
    document.querySelector('.library-tree-shell') === window.qaTree, href), 'Workspace remounted');
  assert.deepEqual((await get('/items/' + row.item_id + '/captures')).results, [row]);
  console.log('PASS synthetic upload, receipt, recent entry, history, workspace tab and item API');
} finally {
  await browser.close();
}
