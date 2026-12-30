// Correcting a photo's date, its camera's clock and its location, the order of a
// day's photos, and "Look for new photos": the editor's controls for them.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { fixture, sleep, load, press, thumbs, readContent, writeContent } = require('./lib');

const DAY = '/day/2026-05-01';
const byId = (w, id) => w.document.getElementById(id);
const reset = () => writeContent({ ...fixture.initialContent, _test_reset: Date.now() });

function altKey(w, key, target) {
  target.dispatchEvent(new w.KeyboardEvent('keydown', { key, altKey: true, bubbles: true, cancelable: true }));
}

test('clock corrections are read as hours:minutes:seconds', async () => {
  const { w } = await load(fixture.server, DAY);
  const parse = (t) => w.eval('parseClockOffset(' + JSON.stringify(t) + ')');
  assert.equal(parse(''), 0);
  assert.equal(parse('+1:03:00'), 3780);
  assert.equal(parse('-0:00:40'), -40);
  assert.equal(parse('2'), 7200);
  assert.equal(parse('+2d 0:00:05'), 172805);
  assert.equal(parse('\u22121:00'), -3600);
  assert.equal(parse('1:75'), null);
  assert.equal(parse('an hour'), null);
});

test('the Info panel offers the photo\'s date to correct, and saves a new one', async () => {
  reset();
  const { w } = await load(fixture.server, DAY);
  thumbs(w)[1].click();                                   // a2.jpg, 10:00
  press(w, 'i');
  await sleep(100);
  const time = byId(w, 'fix-time');
  assert.match(time.value, /^2026-05-01T10:00(:00)?$/);   // (browsers leave out :00 seconds)
  assert.equal(byId(w, 'fix-camera-save').hidden, true, 'no camera name in this photo');
  assert.equal(byId(w, 'fix-time-reset').hidden, true, 'nothing set by hand yet');
  time.value = '2026-05-02T08:30';
  byId(w, 'fix-time-save').click();
  await sleep(500);
  assert.equal(readContent().photos['a2.jpg'].date, '2026-05-02T08:30:00');
  assert.match(byId(w, 'toast').textContent, /2026-05-02/);
  reset();
});

test('typing in the date box does not drive the viewer', async () => {
  const { w } = await load(fixture.server, DAY);
  thumbs(w)[0].click();
  press(w, 'i');
  await sleep(100);
  const time = byId(w, 'fix-time');
  time.focus();
  const before = w.eval('currentSlide');
  press(w, 'ArrowRight', time);
  press(w, 's', time);
  await sleep(200);
  assert.equal(w.eval('currentSlide'), before);
  assert.equal(readContent().photos['a1.jpg'].favorite, true);
});

test('Alt+Right moves a photo one place later and saves the day\'s order', async () => {
  reset();
  const { w } = await load(fixture.server, DAY);
  const first = thumbs(w)[0];
  assert.equal(first.draggable, true);
  first.focus();
  altKey(w, 'ArrowRight', first);
  await sleep(500);
  assert.deepEqual(readContent().days['2026-05-01'].order, ['a2.jpg', 'a1.jpg', 'sub/a3.jpg']);
  const again = await load(fixture.server, DAY);
  assert.deepEqual(JSON.parse(JSON.stringify(again.w.eval('SLIDES.map(s => s.rel)'))), ['a2.jpg', 'a1.jpg', 'sub/a3.jpg']);
  const back = again.d.querySelector('.order-reset');
  assert.ok(back, 'a way back to time order');
  back.click();
  await sleep(500);
  assert.equal(readContent().days['2026-05-01'].order, undefined);
  reset();
});

test('visitors get no correcting controls', async () => {
  const { w, d } = await load(fixture.server, DAY + '?preview=1');
  assert.equal(byId(w, 'info-fix'), null);
  assert.equal(thumbs(w)[0].draggable, false);
  assert.equal(d.querySelector('.order-reset'), null);
  const home = await load(fixture.server, '/?preview=1');
  assert.equal(home.d.getElementById('trip-rescan'), null);
});

test('Look for new photos reads the folder and says what it found', async () => {
  const { w } = await load(fixture.server, '/');
  const btn = byId(w, 'trip-rescan');
  assert.ok(btn);
  btn.click();
  await sleep(1500);
  assert.match(byId(w, 'toast').textContent, /Nothing new/);
});
