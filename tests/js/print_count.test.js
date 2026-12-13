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
  assert.match(tip('edit-layout-full'), /alone on its own page/);
  assert.match(tip('edit-layout-spread'), /both pages of a double page.*wide panoramas/);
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
