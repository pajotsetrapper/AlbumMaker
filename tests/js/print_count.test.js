// The print album counter next to the Favorites filter: a page estimate for the whole trip.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { fixture, sleep, load, thumbs, writeContent } = require('./lib');

const DAY = '/day/2026-05-01';
const countText = (w) => w.document.getElementById('print-count').textContent;

test('the counter shows the favourites of the trip and follows a click on the star', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const el = w.document.getElementById('print-count');
  assert.ok(el, 'the counter is there when editing');
  const before = parseInt(countText(w), 10);
  assert.ok(before >= 1);
  const a2 = thumbs(w)[1];                                  // not a favourite yet
  a2.querySelector('.fav-btn').click();
  await sleep(400);
  assert.equal(parseInt(countText(w), 10), before + 1);
});

test('the estimate is compared with what any book accepts', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const info = w.printCountInfo;
  const limits = { minPages: 20, maxPages: 178, maxPhotosPerPage: 6 };
  assert.match(info(0, limits).text, /No favourites yet/);
  assert.equal(info(0, limits).warn, false);
  assert.match(info(5, limits).text, /5 favourites → about 2–6 pages\. Few: books need at least 20/);
  assert.equal(info(5, limits).warn, true);
  assert.match(info(1, limits).text, /^1 favourite → about 2 pages/);
  assert.equal(info(60, limits).warn, false);
  assert.match(info(1200, limits).text, /Too many: no book takes more than 178/);
});

test('the buttons explain what they do, and the trip cover button says it is the front cover', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const tip = (id) => w.document.getElementById(id).title;
  assert.match(tip('edit-layout-full'), /highlight of its page.*share the page if there is room/);
  assert.match(tip('edit-layout-spread'), /both pages of a double page.*wide panoramas/);
  assert.match(tip('edit-layout-plain'), /never print this photo alone on a page or across two pages/);
  assert.match(tip('edit-trip-cover'), /front cover of the print album/);
  const thumb = thumbs(w)[0].querySelector('.layout-btn[data-layout="spread"]');
  assert.match(thumb.title, /both pages of a double page/);
});

test('without a trip cover a hint says the first photo is the front cover; setting one removes it', async () => {
  writeContent({ ...fixture.initialContent, cover: undefined });
  const { w } = await load(fixture.server, DAY);
  const hint = w.document.getElementById('print-cover-hint');
  assert.ok(hint);
  assert.equal(hint.hidden, false);
  assert.match(hint.textContent, /first photo as its front cover/);
  thumbs(w)[0].click();                                   // open the viewer on a photo
  w.document.getElementById('edit-trip-cover').click();
  await sleep(400);
  assert.equal(hint.hidden, true);
});

const { readContent } = require('./lib');
const change = (w, id, value) => {
  const el = w.document.getElementById(id);
  el.value = value;
  el.dispatchEvent(new w.Event('change'));
};

test('the book choice is saved with the trip and the counter then uses that book\'s limits', async () => {
  writeContent({ ...fixture.initialContent, print: undefined });
  const { w } = await load(fixture.server, DAY);
  const provider = w.document.getElementById('print-provider');
  const format = w.document.getElementById('print-format');
  assert.ok(provider && format);
  assert.equal(provider.value, '');
  assert.equal(format.disabled, true);
  assert.ok([...provider.options].some((o) => o.value === 'fotofabriek' && /PDF/.test(o.textContent)));

  change(w, 'print-provider', 'smartphoto');
  await sleep(400);
  assert.deepEqual(readContent().print, { provider: 'smartphoto', format: 'l-hardcover-landscape' });
  assert.equal(format.disabled, false);
  assert.equal(format.value, 'l-hardcover-landscape');
  assert.ok(format.querySelector('optgroup[label="Spiral (rings)"]'));
  assert.match(countText(w), /this book needs at least 20 pages/);

  change(w, 'print-format', 'l-spiral-square');
  change(w, 'print-spreads', 'few');
  await sleep(600);
  assert.deepEqual(readContent().print, { provider: 'smartphoto', format: 'l-spiral-square', spreads: 'few' });

  change(w, 'print-provider', '');                       // forget the service; the rest stays
  await sleep(400);
  assert.deepEqual(readContent().print, { spreads: 'few' });
  assert.equal(format.disabled, true);
  assert.doesNotMatch(countText(w), /this book/);
});

test('sharing the page of a highlighted photo is on by default and is saved with the trip', async () => {
  writeContent({ ...fixture.initialContent, print: undefined });
  const { w } = await load(fixture.server, DAY);
  const box = w.document.getElementById('print-shared');
  assert.ok(box);
  assert.equal(box.checked, true);
  assert.match(box.parentNode.title, /keep most of their size/);
  box.checked = false;
  box.dispatchEvent(new w.Event('change'));
  await sleep(400);
  assert.deepEqual(readContent().print, { shared: false });
  assert.equal(box.checked, false);
  box.checked = true;
  box.dispatchEvent(new w.Event('change'));
  await sleep(400);
  assert.deepEqual(readContent().print, { shared: true });
});

test('a trip that turned sharing off shows it off when the page opens', async () => {
  writeContent({ ...fixture.initialContent, print: { shared: false } });
  const { w } = await load(fixture.server, DAY);
  assert.equal(w.document.getElementById('print-shared').checked, false);
});

test('a saved choice is shown when the page opens', async () => {
  writeContent({ ...fixture.initialContent, print: { provider: 'cewe', format: 'large-portrait-hardcover', spreads: 'many' } });
  const { w } = await load(fixture.server, DAY);
  assert.equal(w.document.getElementById('print-provider').value, 'cewe');
  assert.equal(w.document.getElementById('print-format').value, 'large-portrait-hardcover');
  assert.equal(w.document.getElementById('print-spreads').value, 'many');
  assert.match(countText(w), /this book needs at least 26 pages/);   // 1 favourite in the fixture
});
