// Print-album layout hints in the viewer: "full page" / "spread" / "keep ordinary" on a favorite.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { fixture, sleep, load, press, thumbs, readContent, writeContent } = require('./lib');

const DAY = '/day/2026-05-01';
const byId = (w, id) => w.document.getElementById(id);
const layoutBtn = (thumb, mode) => thumb.querySelector('.layout-btn[data-layout="' + mode + '"]');
const photo = (rel) => (readContent().photos || {})[rel];

test('layout buttons are on the thumbnails, with the current state', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const a1 = thumbs(w)[0];                                   // a favorite
  assert.ok(a1.querySelector('.layout-tools'));
  assert.equal(layoutBtn(a1, 'full').getAttribute('aria-pressed'), 'false');
  assert.equal(layoutBtn(a1, 'spread').getAttribute('aria-pressed'), 'false');
});

test('full page and spread exclude each other, and are saved to the file', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const a1 = thumbs(w)[0];
  layoutBtn(a1, 'full').click();
  await sleep(400);
  assert.equal(photo('a1.jpg').layout, 'full');
  assert.equal(a1.classList.contains('layout-full'), true);
  assert.equal(layoutBtn(a1, 'full').getAttribute('aria-pressed'), 'true');

  layoutBtn(a1, 'spread').click();                           // replaces it: never both
  await sleep(400);
  assert.equal(photo('a1.jpg').layout, 'spread');
  assert.equal(a1.classList.contains('layout-spread'), true);
  assert.equal(a1.classList.contains('layout-full'), false);
  assert.equal(layoutBtn(a1, 'full').getAttribute('aria-pressed'), 'false');
  assert.equal(layoutBtn(a1, 'spread').getAttribute('aria-pressed'), 'true');

  layoutBtn(a1, 'spread').click();                           // the active one again: clears it
  await sleep(400);
  assert.equal('layout' in photo('a1.jpg'), false);
  assert.equal(photo('a1.jpg').favorite, true, 'still a favorite');
  assert.equal(a1.classList.contains('layout-spread'), false);
  assert.equal(w.document.getElementById('slideshow').classList.contains('open'), false, 'the viewer did not open');
});

test('a photo that is not a favorite cannot get a layout', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const a2 = thumbs(w)[1];
  layoutBtn(a2, 'full').click();
  await sleep(400);
  assert.equal(photo('a2.jpg'), undefined, 'nothing was saved');
  assert.equal(a2.classList.contains('layout-full'), false);
});

test('P and D set the layout of the open photo, and the viewer buttons follow', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  thumbs(w)[0].click();
  press(w, 'p');
  await sleep(400);
  assert.equal(photo('a1.jpg').layout, 'full');
  assert.equal(byId(w, 'edit-layout-full').classList.contains('on'), true);
  press(w, 'd');
  await sleep(400);
  assert.equal(photo('a1.jpg').layout, 'spread');
  assert.equal(byId(w, 'edit-layout-spread').classList.contains('on'), true);
  assert.equal(byId(w, 'edit-layout-full').classList.contains('on'), false);
  byId(w, 'edit-layout-spread').click();                     // the button toggles it off again
  await sleep(400);
  assert.equal('layout' in photo('a1.jpg'), false);
});

test('keep ordinary is a third hint: thumbnail button, N key, viewer button and filter chip', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const a1 = thumbs(w)[0];
  assert.equal(layoutBtn(a1, 'plain').getAttribute('aria-pressed'), 'false');
  assert.match(layoutBtn(a1, 'plain').title, /never print this photo alone on a page or across two pages/);
  layoutBtn(a1, 'full').click();
  await sleep(400);
  layoutBtn(a1, 'plain').click();                            // replaces Full page: one value only
  await sleep(400);
  assert.equal(photo('a1.jpg').layout, 'plain');
  assert.equal(a1.classList.contains('layout-plain'), true);
  assert.equal(a1.classList.contains('layout-full'), false);
  const chip = w.document.querySelector('.layout-filter[data-layout="plain"]');
  assert.equal(chip.hidden, false);
  assert.match(chip.textContent, /Keep ordinary \(1\)/);
  chip.click();
  assert.equal(byId(w, 'thumb-grid').classList.contains('layout-only-plain'), true);
  chip.click();
  a1.click();                                                // the viewer: N toggles it, the button follows
  assert.equal(byId(w, 'edit-layout-plain').classList.contains('on'), true);
  press(w, 'n');
  await sleep(400);
  assert.equal('layout' in photo('a1.jpg'), false);
  assert.equal(byId(w, 'edit-layout-plain').classList.contains('on'), false);
  press(w, 'n');
  await sleep(400);
  assert.equal(photo('a1.jpg').layout, 'plain');
  byId(w, 'edit-layout-plain').click();
  await sleep(400);
  assert.equal('layout' in photo('a1.jpg'), false);
});

test('a photo that is not a favorite cannot be kept ordinary either', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  thumbs(w)[1].click();                                      // a2: no favorite
  assert.equal(byId(w, 'edit-layout-plain').disabled, true);
  press(w, 'n');
  await sleep(300);
  assert.equal('a2.jpg' in (readContent().photos || {}) && 'layout' in photo('a2.jpg'), false);
});

test('in the viewer the layout buttons are off until the photo is a favorite', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  thumbs(w)[1].click();                                      // a2: no favorite
  assert.equal(byId(w, 'edit-layout-full').disabled, true);
  assert.equal(byId(w, 'edit-layout-spread').disabled, true);
  press(w, 's');
  await sleep(400);
  assert.equal(byId(w, 'edit-layout-full').disabled, false);
  assert.equal(byId(w, 'edit-layout-spread').disabled, false);
});

test('unfavoriting keeps the hint in the file but out of effect; favoriting again brings it back', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  thumbs(w)[0].click();
  press(w, 'p');
  await sleep(400);
  press(w, 's');                                             // unfavorite
  await sleep(400);
  assert.equal(photo('a1.jpg').layout, 'full', 'kept, in case the star was an accident');
  assert.equal(thumbs(w)[0].classList.contains('layout-full'), false, 'but not shown as set');
  press(w, 's');                                             // favorite again
  await sleep(400);
  assert.equal(thumbs(w)[0].classList.contains('layout-full'), true);
});

test('the filter chips show counts, and filter the thumbnails and the viewer', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const chip = (mode) => w.document.querySelector('.layout-filter[data-layout="' + mode + '"]');
  assert.equal(chip('full').hidden, true, 'no chip until something is flagged');
  layoutBtn(thumbs(w)[0], 'full').click();
  await sleep(400);
  assert.equal(chip('full').hidden, false);
  assert.match(chip('full').textContent, /\(1\)/);
  assert.equal(chip('spread').hidden, true);

  chip('full').click();
  const grid = byId(w, 'thumb-grid');
  assert.equal(grid.classList.contains('layout-only-full'), true);
  assert.equal(chip('full').classList.contains('active'), true);
  // the viewer then steps through those photos only (just this one)
  thumbs(w)[0].click();
  press(w, 'ArrowRight');
  assert.equal(w.eval('currentSlide'), 0);
  chip('full').click();                                      // off again
  assert.equal(grid.classList.contains('layout-only-full'), false);
});

test('a rejected change leaves the page as it was', async () => {
  writeContent(fixture.initialContent);
  const { w } = await load(fixture.server, DAY);
  const before = JSON.stringify(readContent());
  thumbs(w)[1].click();                                      // a2: not a favorite
  press(w, 'd');
  await sleep(300);
  assert.equal(JSON.stringify(readContent()), before);
});
