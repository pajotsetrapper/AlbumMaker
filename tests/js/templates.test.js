// The Cinema, Journal and Scrapbook templates, on the static site built with --template cinema.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { fixture, load } = require('./lib');

test('the Cinema homepage shows its days even when the map library cannot load', async () => {
  // no internet, or a blocked CDN: Leaflet never arrives
  const { w, d } = await load(fixture.cinemaSite, '/index.html', { block: ['leaflet'] });
  assert.equal(typeof w.L, 'undefined');
  const scenes = Array.from(d.querySelectorAll('.cn-scene[data-index]'));
  assert.ok(scenes.length > 1);
  // the content of a scene is invisible until the scene is marked in view
  scenes.forEach((s) => assert.ok(s.classList.contains('in-view'), s.id + ' stays hidden'));
  assert.ok(d.getElementById('cn-mini').hidden);   // the map's corner is not left empty
});

test('the Cinema homepage with its map works as before', async () => {
  const { w, d } = await load(fixture.cinemaSite, '/index.html');
  if (typeof w.L === 'undefined') return;           // Leaflet is not installed
  assert.ok(!d.getElementById('cn-mini').hidden);
  assert.ok(d.querySelector('#overview-map.leaflet-container'));
  d.querySelectorAll('.cn-scene[data-index]').forEach((s) => assert.ok(s.classList.contains('in-view')));
});

test('in a library, Esc on the Cinema homepage closes the enlarged map before leaving', async () => {
  const { w, d } = await load(fixture.cinemaSite, '/index.html');
  if (typeof w.L === 'undefined') return;           // Leaflet is not installed
  w.eval("window.__went = []; navigateTo = (href) => { __went.push(href); }; initHomeNav('../index.html');");
  const went = () => JSON.parse(w.eval('JSON.stringify(__went)'));
  const esc = () => d.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
  d.getElementById('cn-mini-toggle').click();
  assert.ok(d.getElementById('cn-mini').classList.contains('is-open'));
  esc();
  assert.ok(!d.getElementById('cn-mini').classList.contains('is-open'));
  assert.deepEqual(went(), []);
  esc();                                              // now it leaves
  assert.equal(went().length, 1);
});

test('a caption edit shows on the Cinema thumbnail itself, and goes away when cleared', async () => {
  const { w, d } = await load(fixture.cinemaSite, '/days/2026-05-01.html');
  const thumb = (i) => d.querySelector('[data-slide-index="' + i + '"]');
  const shown = (i) => thumb(i).querySelector('[data-caption]');
  // a photo without a caption still has the (hidden) element, ready to be filled in
  const empty = Array.from(d.querySelectorAll('[data-slide-index]')).findIndex((t) => !t.querySelector('img').alt);
  assert.ok(empty >= 0);
  assert.ok(shown(empty).hidden);
  w.eval(`SLIDES[${empty}].caption = 'A new caption'; applyThumbState(${empty});`);
  assert.equal(shown(empty).textContent, 'A new caption');
  assert.ok(!shown(empty).hidden);
  assert.equal(thumb(empty).getAttribute('aria-label'), 'A new caption');
  w.eval(`SLIDES[${empty}].caption = ''; applyThumbState(${empty});`);
  assert.ok(shown(empty).hidden);
  assert.equal(thumb(empty).getAttribute('aria-label'), 'Open photo');
});

test('the Cinema homepage loads a day\'s background only when its scene comes near', async () => {
  const far = await load(fixture.cinemaSite, '/index.html', { stubs: { visible: () => false } });
  const days = (d) => Array.from(d.querySelectorAll('.cn-day .cn-bg'));
  assert.ok(days(far.d).length > 1);
  days(far.d).forEach((bg) => {
    assert.ok(bg.dataset.bg, 'still waiting');
    assert.equal(bg.style.backgroundImage, '');
  });
  const near = await load(fixture.cinemaSite, '/index.html', { stubs: { visible: () => true } });
  days(near.d).forEach((bg) => {
    assert.equal(bg.dataset.bg, undefined);
    assert.match(bg.style.backgroundImage, /url\(/);
  });
  // without IntersectionObserver every background is loaded straight away
  const old = await load(fixture.cinemaSite, '/index.html', { stubs: { noObserver: true } });
  days(old.d).forEach((bg) => assert.match(bg.style.backgroundImage, /url\(/));
});
