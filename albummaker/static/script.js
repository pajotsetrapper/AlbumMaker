/* AlbumMaker - Copyright (c) 2026 Pieter Remi Coppens
 * SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
 * https://polyformproject.org/licenses/noncommercial/1.0.0
 * Third-party components keep their own licenses (see THIRD_PARTY_NOTICES.md). */
// ---------- shared map helpers ----------
function fmtTime(iso){
  const d = new Date(iso);
  return d.toLocaleString(undefined, {month:'short', day:'numeric', hour:'2-digit', minute:'2-digit'});
}

// ---------- small shared helpers ----------
function isTyping(el){
  if(!el || !el.tagName) return false;
  const tag = el.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || !!el.isContentEditable;
}

// A key press that only confirms or cancels an input method's composition (Japanese,
// Chinese, Korean ...): its Enter or Esc belongs to the input method, not to the page.
function isComposing(e){
  return !!(e.isComposing || e.keyCode === 229);
}

// ---------- text typed into the day and trip editors is not lost by accident ----------
let leavingAfterSave = false;     // set just before a saved form reloads the page
function formDirty(fields){
  return fields.some(f => f && f.value !== f.defaultValue);
}
// Esc on a form with changed text asks first; the Cancel button itself does not.
function confirmDiscard(fields){
  return !formDirty(fields) || window.confirm('Discard the text you changed?');
}
// Leaving the page (a link, closing the tab) with changed text asks the browser to confirm.
function guardUnsavedText(fields){
  window.addEventListener('beforeunload', (e) => {
    if(leavingAfterSave || !formDirty(fields)) return;
    e.preventDefault();
    e.returnValue = '';
  });
}
// Runs a save once at a time: a second click while it is on its way does nothing.
async function saveOnce(button, save){
  if(button.disabled) return;
  button.disabled = true;
  try { await save(); } finally { button.disabled = false; }
}

let toastTimer = null;
// The live region exists (empty) before its first message: screen readers often stay
// silent about a region that is added to the page with its text already in it.
function toastElement(){
  let el = document.getElementById('toast');
  if(!el && document.body){
    el = document.createElement('div');
    el.id = 'toast';
    el.className = 'toast';
    el.setAttribute('role', 'status');
    el.style.display = 'none';
    document.body.appendChild(el);
  }
  return el;
}
if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', toastElement);
else toastElement();
function showToast(msg, isError){
  const el = toastElement();
  if(!el) return;
  // an error interrupts (alert); a confirmation waits its turn (status)
  el.setAttribute('role', isError ? 'alert' : 'status');
  el.textContent = msg;
  el.classList.toggle('error', !!isError);
  el.style.display = 'block';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.style.display = 'none'; }, isError ? 5000 : 2200);
}

// Saves an edit through album_server.py. Returns the parsed reply, or null
// (after showing why) if it didn't work.
// A 409 reply means the text was changed elsewhere (trip_content.json edited by
// hand, another browser) since this page was loaded: nothing was saved, and the
// reply says so. Callers keep what was typed in the box either way.
// A request that gets no answer (the computer running the server went to sleep, the
// Wi-Fi dropped) is given up after API_TIMEOUT_MS, so the saves queued behind it and
// the disabled Save buttons don't wait forever.
let API_TIMEOUT_MS = 15000;            // (a let: the tests shorten it)
async function apiPost(path, body, timeoutMs){
  const abort = typeof AbortController === 'function' ? new AbortController() : null;
  const timer = abort ? setTimeout(() => abort.abort(), timeoutMs || API_TIMEOUT_MS) : null;
  try {
    const r = await fetch((window.API_BASE || '') + path, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body),
      signal: abort ? abort.signal : undefined
    });
    const data = await r.json().catch(() => ({}));
    if(!r.ok || !data.ok){
      showToast(data.error || ('Could not save (' + r.status + ')'), true);
      return null;
    }
    return data;
  } catch(e){
    showToast('Could not reach the server, so nothing was saved', true);
    return null;
  } finally {
    clearTimeout(timer);
  }
}

// ---------- template picker (the owner, on the library page) ----------
// Saves the choice (the server remembers it in library_settings.json), then reloads
// so the page comes back in the new look.
function initTemplatePicker(){
  const select = document.getElementById('template-select');
  if(!select) return;
  let current = select.value;
  select.addEventListener('change', async () => {
    select.disabled = true;
    const data = await apiPost('/api/library-template', {template: select.value});
    if(data){
      current = select.value;
      location.reload();
    } else {
      select.value = current;
      select.disabled = false;
    }
  });
}

// ---------- size controls: thumbnails on day pages, cards on the homepage ----------
// Each .size-toggle names the element it resizes (data-target) and the browser-storage
// key that remembers the choice (data-store), so the two pages choose independently.
const SIZES = ['small', 'medium', 'large', 'xl'];

function applySize(toggle, size){
  const target = document.getElementById(toggle.dataset.target);
  if(!target) return;
  if(SIZES.indexOf(size) < 0) size = 'medium';
  SIZES.forEach(s => target.classList.remove('size-' + s));
  if(size !== 'medium') target.classList.add('size-' + size);
  toggle.querySelectorAll('.size-btn').forEach(b => {
    const on = b.dataset.size === size;
    b.classList.toggle('active', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  try { localStorage.setItem(toggle.dataset.store, size); } catch(e) { /* private browsing, etc. */ }
  sharpenVisible();          // a bigger size may want bigger thumbnails
}

function initSizeControls(){
  document.querySelectorAll('.size-toggle').forEach(toggle => {
    let saved = 'medium';
    try { saved = localStorage.getItem(toggle.dataset.store) || 'medium'; } catch(e) {}
    applySize(toggle, saved);
    toggle.querySelectorAll('.size-btn').forEach(b => {
      b.addEventListener('click', () => applySize(toggle, b.dataset.size));
    });
  });
}

// ---------- sharper thumbnails where the screen can use more pixels ----------
// A thumbnail is small (see --thumb-size). When the layout (L or XL, a card that crops a
// portrait photo) or a high-resolution screen would stretch one, the page swaps in the
// larger version named by data-hi. Only tiles near the viewport are checked, so a long day
// doesn't download hundreds of large images at once, and a failed download leaves the
// normal thumbnail in place.
const hiSeen = new Set();        // tiles near the viewport that have a larger version
const HI_SLACK = 1.05;           // a 5% stretch is not worth a bigger download

// How many times the screen would stretch the thumbnail along each side (> 1: it wants more pixels).
function stretchFor(el, nw, nh){
  const r = el.getBoundingClientRect();
  if(!r.width || !r.height || !nw || !nh) return 0;
  // a card's cover fills its box (cropping); a grid tile fits the whole image inside its box
  const cover = el.classList.contains('cover');
  const scale = cover ? Math.max(r.width / nw, r.height / nh) : Math.min(r.width / nw, r.height / nh);
  return scale * (window.devicePixelRatio || 1);
}

// The normal thumbnail's own size, measured once (before it is ever replaced).
function baseDims(el, done){
  if(el.dataset.bw){ done(+el.dataset.bw, +el.dataset.bh); return; }
  const finish = (w, h) => {
    if(!w || !h) return;
    el.dataset.bw = w;
    el.dataset.bh = h;
    done(w, h);
  };
  if(el.tagName === 'IMG'){
    if(el.complete && el.naturalWidth) finish(el.naturalWidth, el.naturalHeight);
    else el.addEventListener('load', () => finish(el.naturalWidth, el.naturalHeight), {once: true});
  } else {
    const probe = new Image();
    probe.onload = () => finish(probe.naturalWidth, probe.naturalHeight);
    probe.src = el.dataset.lo;
  }
}

function sharpen(el){
  if(!el.dataset.hi || el.dataset.tier === 'hi') return;
  baseDims(el, (nw, nh) => {
    if(el.dataset.tier === 'hi' || stretchFor(el, nw, nh) <= HI_SLACK) return;
    el.dataset.tier = 'hi';      // claimed now, so a second check can't start a second download
    const loader = new Image();
    loader.onload = () => {
      if(el.tagName === 'IMG') el.src = el.dataset.hi;
      else el.style.backgroundImage = "url('" + el.dataset.hi + "')";
    };
    loader.onerror = () => { el.dataset.tier = ''; };   // keep the normal thumbnail; try again later
    loader.src = el.dataset.hi;
  });
}

function sharpenVisible(){ hiSeen.forEach(sharpen); }

function initSharpThumbs(){
  const els = document.querySelectorAll('img[data-hi], .cover[data-hi]');
  if(!els.length || !('IntersectionObserver' in window)) return;   // older browsers keep the normal thumbnails
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if(e.isIntersecting){ hiSeen.add(e.target); sharpen(e.target); }
      else hiSeen.delete(e.target);
    });
  }, {rootMargin: '300px'});
  els.forEach(el => observer.observe(el));
  let timer = null;     // resizing, zooming the page or moving to another screen changes what is needed
  window.addEventListener('resize', () => { clearTimeout(timer); timer = setTimeout(sharpenVisible, 250); });
}

// ---------- day pages: previous/next day (keys, swipe) and Esc back to the overview ----------
// Every move from one page to another goes through here.
function navigateTo(href){ window.location.href = href; }

// A trip's homepage inside a library: Esc goes back to the list of trips.
function initHomeNav(libraryHref){
  document.addEventListener('keydown', (e) => {
    if(e.key !== 'Escape' || e.repeat || e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    if(isTyping(e.target)){ e.target.blur(); return; }
    const popupClose = document.querySelector('.leaflet-popup-close-button');
    if(popupClose){ popupClose.click(); return; }
    if(document.querySelector('.cn-mini.is-open')) return;   // Cinema's enlarged map: Esc closes it first
    navigateTo(libraryHref);
  });
}

// The library page: every trip as a line on one map; clicking one opens it.
function initLibraryMap(elId, trips){
  const map = L.map(elId, {scrollWheelZoom:false});
  addBaseMap(map);
  const all = [];
  trips.forEach(trip => {
    if(!trip.points.length) return;
    trip.points.forEach(p => all.push(p));
    const go = () => navigateTo(trip.href);
    const label = trip.title + ' \u2014 ' + trip.dates;
    // one line per stretch of the trip: no line across the world to the next continent
    splitLongHops(trip.points).forEach(line => {
      L.polyline(line, {color: trip.color, weight: 3, opacity: 0.8}).addTo(map)
        .bindTooltip(textNode(label), {sticky: true}).on('click', go);
    });
    L.circleMarker(trip.points[0], {radius: 6, color: trip.color, fillColor: trip.color, fillOpacity: 1, weight: 1})
      .addTo(map).bindTooltip(textNode(label)).on('click', go);
  });
  // (a cap: one trip with a single place would otherwise zoom in to one street)
  if(all.length) map.fitBounds(all, {padding: [30, 30], maxZoom: 9});
  else map.setView([20, 0], 2);
}

function initDayNav(prevHref, nextHref, homeHref){
  function slideshowOpen(){
    const el = document.getElementById('slideshow');
    return !!(el && el.classList.contains('open'));
  }
  function inMap(el){
    return !!(el && el.closest && el.closest('.leaflet-container'));
  }

  // Esc backs out one level at a time: an open map popup, then the title/description
  // form, and only then the page itself.
  function onEscape(e){
    const popupClose = document.querySelector('.leaflet-popup-close-button');
    if(popupClose){ popupClose.click(); return; }
    const editor = document.getElementById('day-editor');
    if(editor && !editor.hidden){
      if(!confirmDiscard([document.getElementById('edit-title'), document.getElementById('edit-desc')])) return;
      document.getElementById('day-cancel').click();
      if(isTyping(e.target)) e.target.blur();
      return;
    }
    if(isTyping(e.target)){ e.target.blur(); return; }     // leaving a text box isn't leaving the page
    if(homeHref) navigateTo(homeHref);
  }

  document.addEventListener('keydown', (e) => {
    if(e.defaultPrevented) return;                 // the viewer already used this key press
    if(isComposing(e)) return;                     // the input method's own Esc
    if(e.ctrlKey || e.metaKey || e.altKey) return; // e.g. Alt+Left is the browser's own Back
    if(slideshowOpen()) return;                    // the slideshow has its own key handling
    if(e.key === 'Escape'){
      if(!e.repeat) onEscape(e);                   // holding Esc must not carry on past the first press
      return;
    }
    if(isTyping(e.target)) return;                 // typing in the title/caption boxes
    const editor = document.getElementById('day-editor');
    if(editor && !editor.hidden) return;           // (its Save and Cancel buttons): the text would be lost
    if(inMap(document.activeElement)) return;      // let Leaflet's own keyboard map-panning work
    if(e.key === 'ArrowLeft' && prevHref) navigateTo(prevHref);
    else if(e.key === 'ArrowRight' && nextHref) navigateTo(nextHref);
  });

  // A swipe is one finger, from touching to letting go. A pinch (two fingers, then
  // lifted one by one) is the browser zooming, never a swipe; nor is panning a page the
  // browser has zoomed in on.
  let touchStartX = null, touchStartY = null, touchInMap = false, multiTouch = false;
  document.addEventListener('touchstart', (e) => {
    if(e.touches.length > 1){ multiTouch = true; return; }
    if(slideshowOpen()) return;
    multiTouch = false;
    touchInMap = inMap(e.target) || !!(e.target.closest && e.target.closest('.day-editor'));
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
  }, {passive: true});

  document.addEventListener('touchend', (e) => {
    if(e.touches.length) return;                   // fingers still down: not over yet
    const wasPinch = multiTouch;
    multiTouch = false;
    if(wasPinch){ touchStartX = null; return; }
    if(slideshowOpen() || touchInMap || touchStartX === null) return;
    if(window.visualViewport && window.visualViewport.scale > 1.01){ touchStartX = null; return; }
    const t = e.changedTouches[0];
    const dx = t.clientX - touchStartX;
    const dy = t.clientY - touchStartY;
    touchStartX = null;
    // a map drag can also be a long horizontal touch, so this only fires for
    // touches that didn't originate inside the map (checked above) and are
    // clearly horizontal, deliberate swipes rather than a scroll or a tap
    if(Math.abs(dx) > 80 && Math.abs(dx) > Math.abs(dy) * 1.8){
      if(dx < 0 && nextHref) navigateTo(nextHref);
      else if(dx > 0 && prevHref) navigateTo(prevHref);
    }
  }, {passive: true});
}

// ---------- map basics shared by all three maps ----------
const DEFAULT_TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
// a 1x1 transparent image, shown in place of a tile that can't be loaded
const BLANK_TILE = 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==';
// Rough outline of the continents (Natural Earth, public domain), drawn under
// the tiles: it only shows where no tile is available (no internet, or an
// area that was never cached), so the points still have something to sit on.
// Stored as integer tenths of a degree: [lon, lat, lon, lat, ...] per ring.
const WORLD_LAND = __WORLD_LAND__;
let worldOutlineCache = null;

function worldOutline(){
  if(!worldOutlineCache){
    worldOutlineCache = WORLD_LAND.map(poly => poly.map(flat => {
      const pts = [];
      for(let i = 0; i + 1 < flat.length; i += 2) pts.push([flat[i + 1] / 10, flat[i] / 10]);
      return pts;
    }));
  }
  return worldOutlineCache;
}

// Shows a small notice while NO tile has loaded but some have failed, i.e.
// the map is effectively offline. A few missing tiles among loaded ones are
// not worth announcing.
function watchTiles(map, layer){
  let loaded = 0, failed = 0, badge = null;
  function refresh(){
    const offline = failed > 0 && loaded === 0;
    if(offline && !badge){
      badge = document.createElement('div');
      badge.className = 'map-offline-badge';
      badge.textContent = 'Map tiles unavailable (offline?). Showing a rough outline.';
      map.getContainer().appendChild(badge);
    } else if(!offline && badge){
      badge.remove();
      badge = null;
    }
  }
  layer.on('tileload', () => { loaded++; refresh(); });
  layer.on('tileerror', () => { failed++; refresh(); });
}

// Map tooltips get a DOM node, never a string: Leaflet would insert a string as
// HTML, and trip titles and folder names are the user's text, not markup.
function textNode(text){
  const span = document.createElement('span');
  span.textContent = text;
  return span;
}

function escapeHtml(text){
  return String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
}

// The credit shown in the corner of every map. Leaflet's attribution control
// only takes HTML, so the server's text (album_server.py --tile-attribution, plain
// text) is escaped; the default OpenStreetMap credit links to its copyright page.
const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';
function tileAttribution(){
  const custom = window.TILE_ATTRIBUTION;
  return (typeof custom === 'string' && custom) ? escapeHtml(custom) : OSM_ATTRIBUTION;
}

// ---------- lines that don't cross the world ----------
// A line through photo positions (or one point per day, or a whole trip) is straight between two
// neighbours. When those are on different continents (a flight, or a photo taken at the airport
// before the plane left) the line would cut across the map, so it is split there instead: this
// gives the lines to draw, each of at least two points. (A GPX track is already cut at its jumps
// when the site is built; see albummaker/gpx.py.)
const LONG_HOP_KM = 250;

function hopKm(a, b){
  const rad = Math.PI / 180;
  const h = Math.pow(Math.sin((b[0] - a[0]) * rad / 2), 2) +
            Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.pow(Math.sin((b[1] - a[1]) * rad / 2), 2);
  return 2 * 6371 * Math.asin(Math.min(1, Math.sqrt(h)));
}

function splitLongHops(points, maxKm){
  const limit = maxKm || LONG_HOP_KM;
  const lines = [];
  let current = [];
  (points || []).forEach(p => {
    if(current.length && hopKm(current[current.length - 1], p) > limit){
      if(current.length > 1) lines.push(current);
      current = [];
    }
    current.push(p);
  });
  if(current.length > 1) lines.push(current);
  return lines;
}

function addBaseMap(map, options){
  const pane = map.createPane('outline');
  pane.style.zIndex = 150;   // under the tiles (200), which hide it wherever they load
  worldOutline().forEach(poly => {
    L.polygon(poly, {pane: 'outline', interactive: false, color: 'rgba(237,230,214,0.22)',
                     weight: 1, fillColor: '#1b2a45', fillOpacity: 1}).addTo(map);
  });
  const layer = L.tileLayer(window.TILE_URL || DEFAULT_TILE_URL, Object.assign({
    maxZoom: 19, className: 'dark-tiles', errorTileUrl: BLANK_TILE, attribution: tileAttribution()
  }, options || {})).addTo(map);
  watchTiles(map, layer);
  return layer;
}

function initOverviewMap(elId, days){
  const map = L.map(elId, {scrollWheelZoom:false});
  addBaseMap(map);

  const allPts = [];
  days.forEach(day => {
    // the way travelled (GPX track), under the photo points
    (day.track || []).forEach(stretch => {
      L.polyline(stretch, {color: day.color, weight: 2, opacity: 0.7, interactive: false}).addTo(map);
      stretch.forEach(p => allPts.push(p));
    });
    day.route.forEach(p => {
      allPts.push(p);
      L.circleMarker(p, {radius:4, color: day.color, fillColor: day.color, fillOpacity:1, weight:1})
        .addTo(map)
        .bindTooltip(textNode(day.label), {sticky:true})
        .on('click', () => { navigateTo(day.href); });
    });
  });
  if(allPts.length){
    map.fitBounds(allPts, {padding:[30,30]});
  } else {
    map.setView([20,0], 2);
  }
}

// A small label on a day map with the route's facts ("12.4 km · 450 m up"); only when asked for.
function addRouteInfo(map, text){
  if(!text) return null;
  const control = L.control({position: 'bottomleft'});
  control.onAdd = function(){
    const box = L.DomUtil.create('div', 'route-info');
    box.textContent = text;       // text, never markup
    return box;
  };
  control.addTo(map);
  return control;
}

function initDayMap(elId, route, thumbs, slideIndices, track, routeInfo){
  const map = L.map(elId, {scrollWheelZoom:false});
  addBaseMap(map);
  addRouteInfo(map, routeInfo);

  // the way travelled (GPX track), under the photo markers
  const trackPts = [];
  (track || []).forEach(stretch => {
    L.polyline(stretch, {color: '#4FA5A0', weight: 3, opacity: 0.8, interactive: false}).addTo(map);
    stretch.forEach(p => trackPts.push(p));
  });

  if(route.length || trackPts.length){
    route.forEach((p, i) => {
      const marker = L.circleMarker(p, {radius:6, color:'#E3A857', fillColor:'#16233B', fillOpacity:1, weight:2}).addTo(map);
      if(thumbs[i]){
        // built as DOM nodes rather than an HTML string, so nothing in the
        // URL can ever be interpreted as markup
        const popup = document.createElement('div');
        const img = document.createElement('img');
        img.src = thumbs[i];
        img.className = 'map-popup-thumb';
        img.alt = '';
        img.addEventListener('click', () => openSlideshow(slideIndices[i]));
        const hint = document.createElement('div');
        hint.className = 'map-popup-hint';
        hint.textContent = 'Click photo to view full-size';
        popup.append(img, hint);
        marker.bindPopup(popup);
      }
    });
    map.fitBounds(route.concat(trackPts), {padding:[30,30]});
  } else {
    map.setView([20,0], 2);
  }
}

// ---------- slideshow ----------
let SLIDES = [];
let currentSlide = 0;
let infoPanelOpen = false;
let infoMap = null;
let infoMarker = null;
let EDITABLE = false;     // true only when album_server.py says this viewer may edit
let DAY_KEY = '';
let FAV_ONLY = false;
let PRINT_COUNTER = null;   // editing only: {tripFavorites, minPages, maxPages, maxPhotosPerPage}
let OTHER_DAYS_FAVORITES = 0; // favourite photos on the other days of the trip (this page counts its own)
let LAYOUT_ONLY = '';        // '' | 'full' | 'spread' | 'plain': show / step through only photos with that print-album hint
const LAYOUT_MODES = ['full', 'spread', 'plain'];
const LAYOUT_LABELS = {full: 'Full page', spread: 'Two-page spread', plain: 'Keep ordinary'};
const LAYOUT_ICONS = {
  full: '<svg class="layout-ico" viewBox="0 0 16 16" aria-hidden="true"><rect x="4" y="1.5" width="8" height="13" rx="1"/></svg>',
  spread: '<svg class="layout-ico" viewBox="0 0 24 16" aria-hidden="true"><rect x="1.5" y="1.5" width="10" height="13" rx="1"/><rect x="12.5" y="1.5" width="10" height="13" rx="1"/></svg>',
  plain: '<svg class="layout-ico" viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="1.5" width="5.5" height="5.5" rx=".8"/><rect x="9" y="1.5" width="5.5" height="5.5" rx=".8"/><rect x="1.5" y="9" width="5.5" height="5.5" rx=".8"/><rect x="9" y="9" width="5.5" height="5.5" rx=".8"/></svg>'
};
let lastFocus = null;
let playing = false;      // slideshow autoplay
let playTimer = null;
let playMs = 5000;
let liveActive = false;   // a Live Photo clip is playing in place of the photo
let ignoreNextPop = false;
const PLAY_SPEEDS = [3000, 5000, 8000, 12000];
let kenBurns = false;     // slow pan and zoom on each photo while the slideshow plays (the visitor's choice)

const INFO_LABELS = {
  filename: 'File', dimensions: 'Dimensions', filesize: 'File size',
  camera: 'Camera', lens: 'Lens', aperture: 'Aperture', shutter: 'Shutter',
  iso: 'ISO', focal_length: 'Focal length', codec: 'Codec', fps: 'Frame rate',
  duration: 'Duration', place: 'Place', gps_display: 'Location', altitude: 'Altitude',
  date_note: 'Date'
};
const INFO_ORDER = ['filename','date_note','dimensions','filesize','camera','lens','aperture','shutter',
                    'iso','focal_length','codec','fps','duration','place','gps_display','altitude'];

function buildSlideStage(item){
  // Returns a DOM element (not an HTML string): URLs and filenames are set
  // as properties, so they can never be interpreted as markup.
  if(item.type === 'video'){
    // muted is required for autoplay to work under browser autoplay
    // policies; poster gives a real starting frame either way, and native
    // controls let people unmute.
    const v = document.createElement('video');
    v.src = item.display;
    v.controls = true;
    v.autoplay = true;
    v.muted = true;
    v.setAttribute('muted', '');
    v.playsInline = true;
    v.setAttribute('playsinline', '');
    if(item.poster) v.poster = item.poster;
    return v;
  }
  // always the browser-safe display version (item.display), even for HEIC;
  // the true original is available via the download link where offered.
  const img = document.createElement('img');
  img.src = item.display;
  img.alt = item.caption || '';
  return img;
}

// ---------- zoom / pan (images only) ----------
let ZOOM = {scale: 1, x: 0, y: 0};
const ZOOM_MIN = 1, ZOOM_MAX = 5;
// Below this a pinch or the wheel counts as "back to normal" (and snaps to it): one rule
// for everything that behaves differently while zoomed (swipe, autoplay, the nav zones).
const ZOOM_SNAP = 1.05;
function isZoomed(){ return ZOOM.scale > 1.001; }
function snapZoom(){
  if(ZOOM.scale < ZOOM_SNAP){ ZOOM = {scale: 1, x: 0, y: 0}; applyZoomTransform(); }
}

function resetZoom(){
  ZOOM = {scale: 1, x: 0, y: 0};
  const img = document.querySelector('#slideshow-media img');
  if(img) img.style.transform = '';
  document.querySelectorAll('.slideshow-nav').forEach(el => el.style.pointerEvents = '');
}

function applyZoomTransform(){
  const img = document.querySelector('#slideshow-media img');
  const stage = document.getElementById('slideshow-stage');
  if(!img || !stage) return;

  // apply scale alone first so we can measure the actual on-screen size at
  // this zoom level, then clamp the pan so the image can't be dragged
  // further than its own edge reaching the edge of the viewport
  if(isZoomed()) clearKenBurns();   // zooming by hand takes over from the animation
  img.style.transform = `scale(${ZOOM.scale})`;
  const imgRect = img.getBoundingClientRect();
  const stageRect = stage.getBoundingClientRect();
  const maxX = Math.max(0, (imgRect.width - stageRect.width) / 2);
  const maxY = Math.max(0, (imgRect.height - stageRect.height) / 2);
  ZOOM.x = Math.max(-maxX, Math.min(maxX, ZOOM.x));
  ZOOM.y = Math.max(-maxY, Math.min(maxY, ZOOM.y));
  img.style.transform = `translate(${ZOOM.x}px, ${ZOOM.y}px) scale(${ZOOM.scale})`;
  img.classList.toggle('zoomed', isZoomed());

  // once zoomed in, dragging near the screen edge should pan the photo, not
  // jump to the next/previous one — the nav click-zones step aside while zoomed
  document.querySelectorAll('.slideshow-nav').forEach(el => {
    el.style.pointerEvents = isZoomed() ? 'none' : '';
  });
}

function zoomBy(delta){
  if(!document.querySelector('#slideshow-media img')) return; // videos aren't zoomable
  ZOOM.scale = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, ZOOM.scale + delta));
  if(ZOOM.scale < ZOOM_SNAP){ ZOOM.scale = 1; ZOOM.x = 0; ZOOM.y = 0; }
  applyZoomTransform();
}

function toggleZoomAt(){
  if(!document.querySelector('#slideshow-media img')) return;
  if(isZoomed()){
    ZOOM = {scale: 1, x: 0, y: 0};
  } else {
    ZOOM.scale = 2.5;
  }
  applyZoomTransform();
}

// ---------- links to a photo, and the Back button ----------
// Opening the viewer adds ONE history entry (#p=<key>); moving between photos
// only rewrites that hash. So Back, or a phone's back button, closes the viewer
// instead of leaving the page, and the address always links to the photo shown.
function slideHash(i){
  const s = SLIDES[i];
  return (s && s.key !== undefined) ? '#p=' + encodeURIComponent(String(s.key)) : '';
}

function slideIndexFromHash(){
  const m = /^#p=(.+)$/.exec(location.hash);
  if(!m) return -1;
  let key;
  try { key = decodeURIComponent(m[1]); } catch(e){ return -1; }
  return SLIDES.findIndex(s => String(s.key) === key);
}

// A link like day.html#p=IMG_0412.jpg opens straight onto that photo. The
// viewer then has no history entry of its own, so closing it only drops the hash.
function openSlideshowFromHash(){
  const idx = slideIndexFromHash();
  if(idx < 0) return;
  try { history.replaceState(null, '', location.href); } catch(e){}
  openSlideshow(idx, true);
  if(EDITABLE) reopenInfoAfterCorrection();
}

function onPopState(){
  if(ignoreNextPop){ ignoreNextPop = false; return; }
  const idx = slideIndexFromHash();
  const open = document.getElementById('slideshow').classList.contains('open');
  if(idx >= 0){
    if(!open) openSlideshow(idx, true);
    else if(idx !== currentSlide){ currentSlide = idx; renderSlide(); }
  } else if(open){
    closeSlideshow(true);
  }
}

function openSlideshow(index, fromHistory){
  lastFocus = document.activeElement;
  currentSlide = index;
  const overlay = document.getElementById('slideshow');
  overlay.classList.add('open');
  if(fromHistory !== true && slideHash(index)){
    try { history.pushState({viewer: true}, '', slideHash(index)); } catch(e){}
  }
  renderSlide();
  document.body.style.overflow = 'hidden';
  // into the dialog, so a screen reader announces it and Tab stays inside (the dialog
  // itself, not a button: Space and Enter must stay the viewer's keys)
  if(!overlay.contains(document.activeElement)){
    try { overlay.focus({preventScroll: true}); } catch(e){ overlay.focus(); }
  }
}

// Tab and Shift+Tab go round the viewer's own controls, never to the page behind it.
function trapTab(e){
  const overlay = document.getElementById('slideshow');
  const focusable = Array.prototype.filter.call(
    overlay.querySelectorAll('button, a[href], input, select, textarea, [tabindex]:not([tabindex="-1"])'),
    el => !el.disabled && !el.hidden && !el.closest('[hidden]') && el.style.display !== 'none' &&
          !(el.closest('.info-panel') && !infoPanelOpen) &&
          // also what CSS hides (the bar in full screen); checkVisibility is missing in older browsers
          (typeof el.checkVisibility !== 'function' || el.checkVisibility()));
  if(!focusable.length){ e.preventDefault(); overlay.focus(); return; }
  const first = focusable[0], last = focusable[focusable.length - 1];
  const at = focusable.indexOf(document.activeElement);
  if(e.shiftKey && at <= 0){ e.preventDefault(); last.focus(); }
  else if(!e.shiftKey && (at < 0 || at === focusable.length - 1)){ e.preventDefault(); first.focus(); }
}

function closeSlideshow(fromHistory){
  const overlay = document.getElementById('slideshow');
  if(!overlay.classList.contains('open')) return;
  stopPlaying();
  overlay.classList.remove('open');
  clearKenBurns();
  document.getElementById('slideshow-media').innerHTML = '';
  shownSlide = -1;
  document.body.style.overflow = '';
  closeInfoPanel();
  if(document.fullscreenElement) document.exitFullscreen();
  if(lastFocus && lastFocus.focus) lastFocus.focus();
  if(fromHistory !== true && location.hash.indexOf('#p=') === 0){
    if(history.state && history.state.viewer){
      ignoreNextPop = true;   // we opened it, so step back over our own entry
      history.back();
    } else {
      // arrived on a shared link: just drop the hash and stay on the page
      try { history.replaceState(null, '', location.pathname + location.search); } catch(e){}
    }
  }
}

// ---------- Ken Burns: a slow pan and zoom on each photo while the slideshow plays ----------
// Off unless the visitor switches it on (button or K), and remembered in the browser. It is a CSS
// animation on the photo (see .kb in style.css) as long as one photo is shown, so it ends as the
// slideshow moves on. It only runs while playing, on photos (not videos), never while zoomed in by
// hand, and never for people who asked their system for less motion. Every photo gets one of a few
// gentle moves (a scale of 1.0 to 1.1 and a drift of a few percent), in turn, so it keeps varying.
const KB_MOVES = [          // [x, y, scale] at the start and at the end; x and y in % of the photo
  [[0, 0, 1],      [-2.5, -2, 1.1]],
  [[2, 1.5, 1.1],  [0, 0, 1]],
  [[-2, 2, 1],     [2.5, -1.5, 1.1]],
  [[0, -2.5, 1.1], [0, 2, 1.03]],
  [[2.5, 0, 1.03], [-2.5, 0, 1.1]],
  [[0, 0, 1.1],    [1.5, 2, 1]],
];

function kenBurnsAllowed(){
  return !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
}

function loadKenBurns(){
  try { return localStorage.getItem('tripKenBurns') === '1'; } catch(e){ return false; }
}

function syncKenBurnsButton(){
  const btn = document.getElementById('slideshow-kb');
  if(!btn) return;
  btn.hidden = !kenBurnsAllowed();
  btn.classList.toggle('on', kenBurns);
  btn.setAttribute('aria-pressed', kenBurns ? 'true' : 'false');
}

function clearKenBurns(){
  const media = document.getElementById('slideshow-media');
  if(!media) return;
  media.classList.remove('kb-on');
  const img = media.querySelector('img');
  if(img) img.classList.remove('kb', 'kb-paused');
}

// (Re)start the movement on the photo that is shown, or remove it where it doesn't belong.
function applyKenBurns(){
  clearKenBurns();
  const item = SLIDES[currentSlide];
  const media = document.getElementById('slideshow-media');
  const img = media && media.querySelector('img');
  if(!img || !item || item.type !== 'image') return;
  if(!playing || !kenBurns || !kenBurnsAllowed() || isZoomed()) return;
  const [from, to] = KB_MOVES[((currentSlide % KB_MOVES.length) + KB_MOVES.length) % KB_MOVES.length];
  img.style.setProperty('--kb-x0', from[0] + '%');
  img.style.setProperty('--kb-y0', from[1] + '%');
  img.style.setProperty('--kb-s0', from[2]);
  img.style.setProperty('--kb-x1', to[0] + '%');
  img.style.setProperty('--kb-y1', to[1] + '%');
  img.style.setProperty('--kb-s1', to[2]);
  img.style.setProperty('--kb-ms', (playMs + 800) + 'ms');     // still moving as it moves on
  // begin once the photo is there, or the first seconds would play on an empty screen
  const go = () => {
    if(!img.isConnected || !playing || !kenBurns || isZoomed()) return;
    media.classList.add('kb-on');       // (the photo grows within its frame, not over the buttons)
    img.classList.add('kb');
  };
  if(img.complete) go(); else img.addEventListener('load', go, {once: true});
}

// Pausing keeps the photo where it is instead of snapping back.
function freezeKenBurns(){
  const img = document.querySelector('#slideshow-media img.kb');
  if(img) img.classList.add('kb-paused');
}

function toggleKenBurns(){
  kenBurns = !kenBurns;
  try { localStorage.setItem('tripKenBurns', kenBurns ? '1' : '0'); } catch(e){ /* private browsing, etc. */ }
  syncKenBurnsButton();
  applyKenBurns();
}

// ---------- autoplay ----------
function autoBlocked(){
  // don't move on while someone is reading details, zoomed in, typing a
  // caption, watching a Live Photo clip, or has the tab in the background
  return infoPanelOpen || liveActive || isZoomed() || document.hidden ||
         isTyping(document.activeElement);
}

function resetProgress(){
  const bar = document.getElementById('slideshow-progress-bar');
  if(!bar) return;
  bar.style.transition = 'none';
  bar.style.width = '0';
}

function startProgress(ms){
  const bar = document.getElementById('slideshow-progress-bar');
  if(!bar) return;
  resetProgress();
  void bar.offsetWidth;   // restart the animation
  bar.style.transition = 'width ' + ms + 'ms linear';
  bar.style.width = '100%';
}

// The one timer (playTimer) that moves the slideshow on: pausing, closing or any
// change of slide cancels it. `videoEvent` is 'ended' or 'error' when a video
// slide's own event calls this (see renderSlide).
let VIDEO_START_GRACE_MS = 3000;      // (a let: the tests shorten it)
function scheduleAdvance(videoEvent){
  clearTimeout(playTimer);
  resetProgress();
  if(!playing || !document.getElementById('slideshow').classList.contains('open')) return;
  const item = SLIDES[currentSlide];
  if(!item) return;
  if(item.type === 'video'){
    if(videoEvent === 'ended'){
      // it just finished: move on now, or as soon as nothing holds the slide
      if(autoBlocked()){ playTimer = setTimeout(() => scheduleAdvance('ended'), 500); return; }
      stepSlide(1);
      return;
    }
    // still playing: it holds the slide until it ends. One that has already
    // ended or failed (Play pressed afterwards) gets the same wait as a photo.
    const v = document.querySelector('#slideshow-media video');
    if(videoEvent !== 'error' && !(v && (v.ended || v.error))){
      // A video the browser would not start (autoplay blocked, iPhone Low Power Mode)
      // never ends, and would stop the slideshow for good: if it still has not started
      // after a few seconds, it gets the usual wait of a photo instead.
      playTimer = setTimeout(() => {
        if(v && document.querySelector('#slideshow-media video') === v &&
           v.paused && !v.ended && !v.currentTime) scheduleAdvance('error');
      }, VIDEO_START_GRACE_MS);
      return;
    }
  }
  if(autoBlocked()){ playTimer = setTimeout(scheduleAdvance, 500); return; }
  startProgress(playMs);
  playTimer = setTimeout(() => {
    if(autoBlocked()){ scheduleAdvance(); return; }
    stepSlide(1);
  }, playMs);
}

function setPlaying(on){
  playing = !!on;
  const btn = document.getElementById('slideshow-play');
  const spd = document.getElementById('slideshow-speed');
  if(btn){
    btn.innerHTML = playing ? '&#10074;&#10074; Pause' : '&#9654; Play';
    btn.setAttribute('aria-pressed', playing ? 'true' : 'false');
    btn.classList.toggle('on', playing);
  }
  if(spd){ spd.hidden = !playing; spd.textContent = (playMs / 1000) + 's'; }
  if(playing) applyKenBurns(); else freezeKenBurns();
  scheduleAdvance();
}

function stopPlaying(){
  if(playing) setPlaying(false);
  else { clearTimeout(playTimer); resetProgress(); }
}

function togglePlaying(){ setPlaying(!playing); }

function cycleSpeed(){
  const i = PLAY_SPEEDS.indexOf(playMs);
  playMs = PLAY_SPEEDS[(i + 1) % PLAY_SPEEDS.length];
  try { localStorage.setItem('tripSlideMs', String(playMs)); } catch(e){}
  document.getElementById('slideshow-speed').textContent = (playMs / 1000) + 's';
  applyKenBurns();         // so the movement takes as long as the photo now stays
  scheduleAdvance();
}

function loadPlayMs(){
  try {
    const v = parseInt(localStorage.getItem('tripSlideMs'), 10);
    if(PLAY_SPEEDS.indexOf(v) >= 0) return v;
  } catch(e){}
  return 5000;
}

function preloadSlide(index){
  // warm the browser cache for the neighboring slide so arrow/swipe
  // navigation feels instant instead of popping in. Images only — video
  // preloading is heavier on bandwidth (especially mobile data) for a
  // benefit people notice far less than instant photo navigation.
  const item = SLIDES[index];
  if(!item || item.type !== 'image') return;
  const img = new Image();
  img.src = item.display;
}

function renderCaption(){
  const item = SLIDES[currentSlide];
  const capEl = document.getElementById('slideshow-caption');
  if(!item || !capEl) return;
  capEl.textContent = '';
  if(item.caption){
    const t = document.createElement('div');
    t.className = 'cap-text';
    t.textContent = item.caption;
    capEl.appendChild(t);
  }
  const meta = document.createElement('div');
  meta.textContent = (item.time ? fmtTime(item.time) + ' — ' : '') + (currentSlide + 1) + ' / ' + SLIDES.length;
  capEl.appendChild(meta);
}

let shownSlide = -1;      // the slide renderSlide last drew (it also redraws the same one)

function renderSlide(){
  if(currentSlide !== shownSlide) leaveCaptionBox();   // not when only redrawing, e.g. after a Live clip
  shownSlide = currentSlide;
  liveActive = false;
  resetZoom();
  const item = SLIDES[currentSlide];
  const mediaEl = document.getElementById('slideshow-media');
  mediaEl.classList.add('loading');
  mediaEl.textContent = '';
  mediaEl.appendChild(buildSlideStage(item));

  const clearLoading = () => mediaEl.classList.remove('loading');
  const mediaTag = mediaEl.querySelector('img, video');
  if(mediaTag){
    if(item.type === 'video'){
      mediaTag.addEventListener('loadeddata', clearLoading, {once: true});
      // not {once: true}: a clip replayed with its controls can end again
      const onEnd = (what) => () => {
        if(mediaTag.isConnected && SLIDES[currentSlide] === item) scheduleAdvance(what);
      };
      mediaTag.addEventListener('ended', onEnd('ended'));
      mediaTag.addEventListener('error', onEnd('error'));
    } else if(mediaTag.complete){
      clearLoading();
    } else {
      mediaTag.addEventListener('load', clearLoading, {once: true});
      mediaTag.addEventListener('error', clearLoading, {once: true});
    }
  } else {
    clearLoading();
  }

  applyKenBurns();
  renderCaption();
  if(infoPanelOpen) renderInfoPanel();
  syncEditBar();

  const liveBtn = document.getElementById('slideshow-live');
  if(liveBtn) liveBtn.hidden = !item.live;

  preloadSlide((currentSlide + 1) % SLIDES.length);
  preloadSlide((currentSlide - 1 + SLIDES.length) % SLIDES.length);

  const h = slideHash(currentSlide);
  if(h && document.getElementById('slideshow').classList.contains('open')){
    try { history.replaceState(history.state, '', h); } catch(e){}
  }
  scheduleAdvance();
}

// With "Favorites" (or a layout filter) switched on, arrows/swipes step through those photos only.
function slideShown(s){
  return (!FAV_ONLY || s.favorite) && (!LAYOUT_ONLY || s.layout === LAYOUT_ONLY);
}
function stepSlide(dir){
  const n = SLIDES.length;
  for(let k = 1; k <= n; k++){
    const i = (((currentSlide + dir * k) % n) + n) % n;
    if(slideShown(SLIDES[i])){ currentSlide = i; renderSlide(); return; }
  }
}
function nextSlide(){ stepSlide(1); }
function prevSlide(){ stepSlide(-1); }

function toggleFullscreen(){
  const overlay = document.getElementById('slideshow');
  if(!document.fullscreenElement){
    overlay.requestFullscreen?.().catch(()=>{});
  } else {
    document.exitFullscreen();
  }
}

// ---------- Live Photos ----------
function playLive(){
  // Plays the photo's motion clip in place of the photo, then returns to
  // the photo when it ends. Started from a click or key press, so browsers
  // allow it to play with sound; if they don't, it retries muted.
  const item = SLIDES[currentSlide];
  if(!item || !item.live) return;
  resetZoom();
  liveActive = true;
  clearTimeout(playTimer);
  resetProgress();
  const mediaEl = document.getElementById('slideshow-media');
  const v = document.createElement('video');
  v.src = item.live;
  v.poster = item.display;   // keep showing the photo until the clip starts
  v.playsInline = true;
  v.setAttribute('playsinline', '');
  const slideAtStart = currentSlide;
  const backToPhoto = () => {
    if(currentSlide === slideAtStart && v.isConnected) renderSlide();
  };
  v.addEventListener('ended', backToPhoto, {once: true});
  v.addEventListener('error', backToPhoto, {once: true});
  mediaEl.classList.remove('loading');
  mediaEl.textContent = '';
  mediaEl.appendChild(v);
  v.play().catch(() => { v.muted = true; v.play().catch(backToPhoto); });
}

// ---------- info panel ----------
function fillInfoRows(container, detail){
  // textContent, never innerHTML: EXIF strings and filenames come from the
  // files themselves and must not be able to inject markup or script.
  container.textContent = '';
  INFO_ORDER.filter(key => detail[key]).forEach(key => {
    const row = document.createElement('div');
    row.className = 'info-row';
    const k = document.createElement('span');
    k.className = 'k';
    k.textContent = INFO_LABELS[key];
    const v = document.createElement('span');
    v.className = 'v';
    v.textContent = String(detail[key]);
    row.append(k, v);
    container.appendChild(row);
  });
}

function renderInfoPanel(){
  const item = SLIDES[currentSlide];
  const detail = item.detail || {};
  document.getElementById('info-title').textContent = item.time ? fmtTime(item.time) : 'Details';
  fillInfoRows(document.getElementById('info-rows'), detail);

  const downloadLink = document.getElementById('info-download');
  if(downloadLink){
    if(item.downloadUrl){
      downloadLink.href = item.downloadUrl;
      downloadLink.style.display = '';
    } else {
      downloadLink.style.display = 'none';
    }
  }

  const mapWrap = document.getElementById('info-map-wrap');
  const noGps = document.getElementById('info-no-gps');
  if(placePick && placePick.rel !== item.rel) stopPicking();     // moved on to another photo
  if(EDITABLE) renderFixPanel(item);
  if(placePick){ showPickMap(item); return; }
  if(item.lat != null && item.lon != null){
    mapWrap.style.display = '';
    noGps.style.display = 'none';
    try {
      ensureInfoMap();
      const latlng = [item.lat, item.lon];
      infoMap.setView(latlng, 15);
      if(infoMarker){
        infoMarker.setLatLng(latlng);
      } else {
        infoMarker = L.circleMarker(latlng, {radius:7, color:'#E3A857', fillColor:'#E3A857', fillOpacity:1, weight:2}).addTo(infoMap);
      }
      // panel slide-in transition + map container becoming visible both need a resize nudge
      setTimeout(() => { if(infoMap) infoMap.invalidateSize(); }, 260);
    } catch(e){
      console.error('Map failed to load (check your internet connection):', e);
      mapWrap.style.display = 'none';
    }
  } else {
    mapWrap.style.display = 'none';
    noGps.style.display = '';
  }
}

function ensureInfoMap(){
  if(infoMap) return infoMap;
  // a small map, so a compact credit: no "Leaflet" prefix, smaller type (style.css)
  infoMap = L.map('info-map', {zoomControl:false, attributionControl:false, scrollWheelZoom:false});
  L.control.attribution({prefix: false}).addTo(infoMap);
  addBaseMap(infoMap);
  return infoMap;
}

// ---------- correcting a photo's date, its camera's clock and its location (editing only) ----------
// The trip is sorted again by the server after each of these, so the page is reloaded: the
// photo may now be on another day, in another place in the day, or on another spot of the map.
let placePick = null;            // while choosing a location on the map: {rel, latlng or null}
let pickMarker = null;
const REOPEN_INFO_KEY = 'albummakerReopenInfo';

function localInputValue(iso){
  // "2026-05-03T14:22:05" -> the same, as <input type="datetime-local" step="1"> wants it
  return (iso || '').slice(0, 19);
}

// After a correction: show the photo again, where it is now (maybe another day's page).
function showCorrected(res, message){
  try { sessionStorage.setItem(REOPEN_INFO_KEY, res.key || ''); } catch(e){}
  leavingAfterSave = true;
  if(res.date_key && res.date_key !== DAY_KEY && res.href){
    showToast(message + ' It is now on ' + res.date_key + '.');
    setTimeout(() => { window.location.href = res.href; }, 900);
  } else {
    showToast(message);
    if(res.key) location.hash = '#p=' + encodeURIComponent(res.key);
    setTimeout(() => location.reload(), 600);
  }
}

function renderFixPanel(item){
  const box = document.getElementById('info-fix');
  if(!box || !item) return;
  const time = document.getElementById('fix-time');
  if(document.activeElement !== time) time.value = localInputValue(item.edit_time);
  const cameraBtn = document.getElementById('fix-camera-save');
  cameraBtn.hidden = !item.camera;
  if(item.camera){
    cameraBtn.textContent = 'Shift all photos from ' + item.camera;
    cameraBtn.title = 'This camera\'s clock was wrong: move all its photos by the same amount, so this one gets this time';
  }
  document.getElementById('fix-time-reset').hidden = item.dt_fix !== 'manual';
  const unsorted = DAY_KEY === 'unknown';
  document.getElementById('fix-time-note').textContent =
    item.dt_fix === 'manual' ? 'This date was set by hand.'
    : item.dt_fix === 'camera' ? 'The time is corrected for the camera\'s clock (Camera clocks, on the trip page).'
    : unsorted ? 'This file has no usable date: the time shown is when the file was last changed.' : '';
  const picking = placePick && placePick.rel === item.rel;
  document.getElementById('fix-place-pick').hidden = !!picking;
  document.getElementById('fix-place-save').hidden = !picking;
  document.getElementById('fix-place-save').disabled = !(picking && placePick.latlng);
  document.getElementById('fix-place-cancel').hidden = !picking;
  document.getElementById('fix-place-reset').hidden = !item.location_fix || !!picking;
  document.getElementById('fix-place-note').textContent = picking
    ? (placePick.latlng ? 'Click again to move the pin, then save.' : 'Click the map where the photo was taken. Scroll or use + and \u2212 to zoom.')
    : (item.location_fix ? 'This location was set by hand.' : '');
}

function pickCenter(item){
  if(item.lat != null && item.lon != null) return {latlng: [item.lat, item.lon], zoom: 15};
  // the nearest photo of the day that has a location (by position in the day), else the world
  for(let d = 1; d < SLIDES.length; d++){
    for(const j of [currentSlide - d, currentSlide + d]){
      const s = SLIDES[j];
      if(s && s.lat != null && s.lon != null) return {latlng: [s.lat, s.lon], zoom: 13};
    }
  }
  return {latlng: [20, 0], zoom: 2};
}

function showPickMap(item){
  const mapWrap = document.getElementById('info-map-wrap');
  mapWrap.style.display = '';
  document.getElementById('info-no-gps').style.display = 'none';
  try {
    const map = ensureInfoMap();
    if(!map._pickZoom){ map._pickZoom = L.control.zoom({position: 'topright'}); }
    map._pickZoom.addTo(map);
    map.scrollWheelZoom.enable();
    const at = placePick.latlng ? {latlng: placePick.latlng, zoom: map.getZoom() || 13} : pickCenter(item);
    map.setView(at.latlng, at.zoom);
    if(infoMarker){ infoMarker.remove(); infoMarker = null; }
    if(!map._pickHandler){
      map._pickHandler = (e) => {
        if(!placePick) return;
        placePick.latlng = [e.latlng.lat, e.latlng.lng];
        if(pickMarker) pickMarker.setLatLng(e.latlng);
        else pickMarker = L.marker(e.latlng).addTo(map);
        renderFixPanel(SLIDES[currentSlide]);
      };
      map.on('click', map._pickHandler);
    }
    setTimeout(() => { if(infoMap) infoMap.invalidateSize(); }, 260);
  } catch(e){
    console.error('Map failed to load (check your internet connection):', e);
    showToast('The map could not be loaded, so a location can\'t be picked', true);
    stopPicking();
  }
}

function stopPicking(){
  placePick = null;
  if(pickMarker){ pickMarker.remove(); pickMarker = null; }
  if(infoMap){
    if(infoMap._pickZoom) infoMap._pickZoom.remove();
    infoMap.scrollWheelZoom.disable();
  }
}

function initFixPanel(){
  const box = document.getElementById('info-fix');
  if(!box) return;
  const time = document.getElementById('fix-time');
  time.addEventListener('keydown', (e) => {
    if(e.key === 'Enter' && !isComposing(e)){ e.preventDefault(); document.getElementById('fix-time-save').click(); }
  });
  const typed = () => {
    if(!time.value){ showToast('Type a date and time first', true); return null; }
    return time.value.length === 16 ? time.value + ':00' : time.value;
  };
  const saveTime = document.getElementById('fix-time-save');
  saveTime.addEventListener('click', () => saveOnce(saveTime, async () => {
    const item = SLIDES[currentSlide], value = typed();
    if(!item || !value) return;
    const res = await apiPost('/api/photo-date', {rel: item.rel, date: value});
    if(res) showCorrected(res, 'Date saved.');
  }));
  const resetTime = document.getElementById('fix-time-reset');
  resetTime.addEventListener('click', () => saveOnce(resetTime, async () => {
    const item = SLIDES[currentSlide];
    if(!item) return;
    const res = await apiPost('/api/photo-date', {rel: item.rel, date: null});
    if(res) showCorrected(res, 'The file\'s own date is used again.');
  }));
  const camera = document.getElementById('fix-camera-save');
  camera.addEventListener('click', () => saveOnce(camera, async () => {
    const item = SLIDES[currentSlide], value = typed();
    if(!item || !item.camera || !value) return;
    const res = await apiPost('/api/camera-clock', {camera: item.camera, rel: item.rel, time: value});
    if(res) showCorrected(res, res.offset ? 'Every photo from ' + item.camera + ' is shifted by ' + res.offset_text + '.'
                                          : 'The clock correction of ' + item.camera + ' is removed.');
  }));
  document.getElementById('fix-place-pick').addEventListener('click', () => {
    const item = SLIDES[currentSlide];
    if(!item) return;
    placePick = {rel: item.rel, latlng: null};
    renderInfoPanel();
  });
  document.getElementById('fix-place-cancel').addEventListener('click', () => { stopPicking(); renderInfoPanel(); });
  const savePlace = document.getElementById('fix-place-save');
  savePlace.addEventListener('click', () => saveOnce(savePlace, async () => {
    const item = SLIDES[currentSlide];
    if(!item || !placePick || placePick.rel !== item.rel || !placePick.latlng) return;
    const at = placePick.latlng.map(v => Math.round(v * 1e6) / 1e6);
    const res = await apiPost('/api/location', {rel: item.rel, location: at});
    if(res){ stopPicking(); showCorrected(res, 'Location saved.'); }
  }));
  const resetPlace = document.getElementById('fix-place-reset');
  resetPlace.addEventListener('click', () => saveOnce(resetPlace, async () => {
    const item = SLIDES[currentSlide];
    if(!item) return;
    const res = await apiPost('/api/location', {rel: item.rel, location: null});
    if(res) showCorrected(res, 'The location set by hand is removed.');
  }));
}

// After a correction reloaded the page: open the Details panel again on the same photo.
function reopenInfoAfterCorrection(){
  let key = null;
  try { key = sessionStorage.getItem(REOPEN_INFO_KEY); sessionStorage.removeItem(REOPEN_INFO_KEY); } catch(e){}
  if(key === null || !document.getElementById('slideshow').classList.contains('open')) return;
  const item = SLIDES[currentSlide];
  if(item && String(item.key) === key && !infoPanelOpen) toggleInfoPanel();
}

// ---------- the order of a day's photos (editing only) ----------
// Drag a thumbnail onto another, or focus one and press Alt+Left / Alt+Right. The order is
// saved in trip_content.json (also used by the print album) and the page is reloaded.
const REFOCUS_KEY = 'albummakerRefocus';
async function saveDayOrder(dateKey, rels, focusKey){
  const res = await apiPost('/api/day-order', {date: dateKey, order: rels});
  if(!res) return;
  try { if(focusKey) sessionStorage.setItem(REFOCUS_KEY, focusKey); } catch(e){}
  leavingAfterSave = true;
  location.reload();
}

function movedOrder(from, to){
  const rels = SLIDES.map(s => s.rel);
  const [moved] = rels.splice(from, 1);
  rels.splice(to, 0, moved);
  return rels;
}

function initDayOrder(dateKey, opts){
  const thumbs = Array.from(document.querySelectorAll('[data-slide-index]'));
  if(!thumbs.length || !SLIDES.every(s => s.rel)) return;
  let dragFrom = -1;
  const clearMarks = () => thumbs.forEach(t => t.classList.remove('drop-before', 'drop-after', 'dragging'));
  const after = (el, e) => {
    const r = el.getBoundingClientRect();
    return e.clientX > r.left + r.width / 2;
  };
  thumbs.forEach(el => {
    const idx = parseInt(el.dataset.slideIndex, 10);
    el.draggable = true;
    el.querySelectorAll('img').forEach(img => { img.draggable = false; });
    el.title = (el.title ? el.title + ' \u00b7 ' : '') + 'Drag to change the order (or Alt+\u2190 / Alt+\u2192)';
    el.addEventListener('dragstart', (e) => {
      dragFrom = idx;
      el.classList.add('dragging');
      try { e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', String(idx)); } catch(err){}
    });
    el.addEventListener('dragend', () => { dragFrom = -1; clearMarks(); });
    el.addEventListener('dragover', (e) => {
      if(dragFrom < 0 || dragFrom === idx) return;
      e.preventDefault();
      const later = after(el, e);
      el.classList.toggle('drop-after', later);
      el.classList.toggle('drop-before', !later);
    });
    el.addEventListener('dragleave', () => el.classList.remove('drop-before', 'drop-after'));
    el.addEventListener('drop', (e) => {
      if(dragFrom < 0 || dragFrom === idx) return;
      e.preventDefault();
      let to = idx + (after(el, e) ? 1 : 0);
      if(dragFrom < to) to -= 1;
      const from = dragFrom;
      dragFrom = -1;
      clearMarks();
      if(to !== from) saveDayOrder(dateKey, movedOrder(from, to), SLIDES[from].key);
    });
    el.addEventListener('keydown', (e) => {
      if(e.target !== el || !e.altKey || isComposing(e)) return;
      const step = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
      if(!step) return;
      e.preventDefault();
      e.stopPropagation();
      const to = idx + step;
      if(to < 0 || to >= SLIDES.length) return;
      saveDayOrder(dateKey, movedOrder(idx, to), SLIDES[idx].key);
    });
  });
  // back to the order the photos were taken in
  const anchor = document.getElementById('fav-filter');
  if(opts.customOrder && anchor){
    const reset = document.createElement('button');
    reset.type = 'button';
    reset.className = 'fav-filter order-reset';
    reset.textContent = 'Back to time order';
    reset.title = 'The photos of this day are in an order you chose. Click to sort them by time again.';
    reset.addEventListener('click', () => saveOnce(reset, async () => {
      const res = await apiPost('/api/day-order', {date: dateKey, order: null});
      if(res){ leavingAfterSave = true; location.reload(); }
    }));
    anchor.after(reset);
  }
  // after a move by keyboard: keep the focus on the photo that moved
  let key = null;
  try { key = sessionStorage.getItem(REFOCUS_KEY); sessionStorage.removeItem(REFOCUS_KEY); } catch(e){}
  if(key !== null){
    const i = SLIDES.findIndex(s => String(s.key) === key);
    const el = i >= 0 ? document.querySelector('[data-slide-index="' + i + '"]') : null;
    if(el) el.focus();
  }
}

function toggleInfoPanel(){
  infoPanelOpen = !infoPanelOpen;
  document.getElementById('info-panel').classList.toggle('open', infoPanelOpen);
  if(infoPanelOpen) renderInfoPanel();
  scheduleAdvance();
}

function closeInfoPanel(){
  if(placePick) stopPicking();
  infoPanelOpen = false;
  document.getElementById('info-panel').classList.remove('open');
  scheduleAdvance();
}

// ---------- favorites filter, and editing (editing only when album_server.py allows it) ----------
function updateFavUi(){
  const btn = document.getElementById('fav-filter');
  if(!btn) return;
  const n = SLIDES.filter(s => s.favorite).length;
  btn.textContent = '★ Favorites (' + n + ')';
  btn.classList.toggle('active', FAV_ONLY);
  btn.hidden = (n === 0 && !FAV_ONLY && !EDITABLE);
  updatePrintCount();
  document.querySelectorAll('.layout-filter').forEach(chip => {
    const mode = chip.dataset.layout;
    const count = SLIDES.filter(s => s.layout === mode).length;
    chip.innerHTML = LAYOUT_ICONS[mode] + '<span>' + LAYOUT_LABELS[mode] + ' (' + count + ')</span>';
    chip.classList.toggle('active', LAYOUT_ONLY === mode);
    chip.setAttribute('aria-pressed', LAYOUT_ONLY === mode ? 'true' : 'false');
    chip.hidden = (count === 0 && LAYOUT_ONLY !== mode);   // no clutter until something is flagged
  });
}

// "Full page" / "Spread" chips next to the Favorites filter (editing only).
// The size of the print album so far. No print service or book is chosen while favourites are
// picked, so this is a range, compared with what any book accepts: the fewest and most pages
// of all formats. A photo-only page holds up to maxPhotosPerPage photos, and each photo can have
// a page of its own, so pages run from favourites / maxPhotosPerPage to favourites (+ title page).
function printCountInfo(count, limits){
  if(count === 0) return {text: 'No favourites yet: star the photos you want in the print album', warn: false};
  const low = Math.ceil(count / (limits.maxPhotosPerPage || 6)) + 1;
  const high = count + 1;
  const noun = count === 1 ? 'favourite' : 'favourites';
  let text = count + ' ' + noun + ' \u2192 about ' + (low === high ? low : low + '\u2013' + high) + ' pages';
  // with a book chosen the limits are that book's own; without one, what any book accepts
  const what = limits.book ? 'this book' : 'books';
  if(high < limits.minPages){
    return {text: text + '. Few: ' + what + ' need' + (limits.book ? 's' : '') + ' at least ' + limits.minPages +
      ' pages, so blank lined pages are added', warn: true};
  }
  if(low > limits.maxPages){
    return {text: text + '. Too many: ' + (limits.book ? 'this book takes at most ' : 'no book takes more than ') +
      limits.maxPages + ' pages', warn: true};
  }
  if(limits.book) text += ' \u00b7 this book takes ' + limits.minPages + '\u2013' + limits.maxPages;
  return {text: text, warn: false};
}

// The limits the counter compares with: the chosen book's, else what any book accepts.
function printLimits(){
  const choice = PRINT_COUNTER.choice || {};
  const options = PRINT_COUNTER.options;
  const book = options && choice.provider && choice.format
    ? (options.formats[choice.provider] || []).find(f => f.key === choice.format) : null;
  if(!book) return PRINT_COUNTER;
  return Object.assign({}, PRINT_COUNTER, {minPages: book.minPages, maxPages: book.maxPages, book: book.label});
}

function updatePrintCount(){
  const el = document.getElementById('print-count');
  if(!el || !PRINT_COUNTER) return;
  const count = OTHER_DAYS_FAVORITES + SLIDES.filter(s => s.favorite && !s.hidden && s.type !== 'video').length;
  const info = printCountInfo(count, printLimits());
  el.textContent = info.text;
  el.classList.toggle('warn', info.warn);
  el.style.color = info.warn ? 'var(--warn)' : '';   // each template sets a --warn that reads on its background
  // the trip cover is the front cover of the print album: say so while no cover is chosen
  const hint = document.getElementById('print-cover-hint');
  if(hint) hint.hidden = !!PRINT_COUNTER.tripCoverSet || count === 0;
}

function initPrintCount(){
  const favBtn = document.getElementById('fav-filter');
  if(!favBtn || !EDITABLE || !PRINT_COUNTER) return;
  const own = SLIDES.filter(s => s.favorite && !s.hidden && s.type !== 'video').length;
  OTHER_DAYS_FAVORITES = Math.max(0, (PRINT_COUNTER.tripFavorites || 0) - own);
  const el = document.createElement('span');
  el.id = 'print-count';
  el.className = 'print-count';
  el.setAttribute('role', 'status');
  el.title = 'Estimate for the whole trip. It becomes exact when you choose a print service and book in the app.';
  el.style.cssText = 'font-size:.85rem;opacity:.85;';
  const group = favBtn.parentNode;
  group.appendChild(el);
  const hint = document.createElement('span');
  hint.id = 'print-cover-hint';
  hint.hidden = true;
  hint.style.cssText = 'font-size:.85rem;opacity:.85;';
  hint.textContent = 'No trip cover chosen yet: the print album uses the first photo as its front cover. ' +
    'Open a photo and press \u201cSet trip cover\u201d to pick one.';
  group.appendChild(hint);
  buildPrintPanel(group);
}

// "Book" choices for the print album, saved with the trip: the service, its book format and how
// readily panoramas run across two pages. The app's export starts from them; the counter above
// uses the chosen book's page limits.
function buildPrintPanel(group){
  const options = PRINT_COUNTER.options;
  if(!options) return;
  const choice = PRINT_COUNTER.choice = PRINT_COUNTER.choice || {};
  const panel = document.createElement('span');
  panel.id = 'print-panel';
  panel.style.cssText = 'display:inline-flex;flex-wrap:wrap;align-items:center;gap:.4rem;font-size:.85rem;';
  const make = (id, label, title) => {
    const wrap = document.createElement('label');
    wrap.style.cssText = 'display:inline-flex;align-items:center;gap:.3rem;';
    wrap.appendChild(document.createTextNode(label));
    const select = document.createElement('select');
    select.id = id;
    select.title = title;
    wrap.appendChild(select);
    panel.appendChild(wrap);
    return select;
  };
  const provider = make('print-provider', 'Print album',
    'The print service for the album. The app\u2019s export starts from this choice.');
  const format = make('print-format', 'Book', 'The book size and cover. It sets the page limits shown above.');
  const spreads = make('print-spreads', 'Panoramas across two pages',
    'How readily a wide panorama is printed across both pages of a double page.');
  const sharedWrap = document.createElement('label');
  sharedWrap.style.cssText = 'display:inline-flex;align-items:center;gap:.3rem;';
  sharedWrap.title = 'Full page and Spread photos stay the highlight: they keep most of their size and stay clearly bigger than the photos that share the page. ' +
    'When this is on, other photos may fill the space that is left. Turn it off to print them alone.';
  const shared = document.createElement('input');
  shared.type = 'checkbox';
  shared.id = 'print-shared';
  sharedWrap.appendChild(shared);
  sharedWrap.appendChild(document.createTextNode('Let other photos share the page of a highlighted photo'));
  panel.appendChild(sharedWrap);
  const reorderWrap = document.createElement('label');
  reorderWrap.style.cssText = sharedWrap.style.cssText;
  reorderWrap.title = 'A Spread photo must start on a left page. When that would leave a blank lined page, ' +
    'up to two other photos from the same day may swap places with it. Photos only move to avoid a blank page. ' +
    'Turn it off to keep the pages in time order.';
  const reorder = document.createElement('input');
  reorder.type = 'checkbox';
  reorder.id = 'print-reorder';
  reorderWrap.appendChild(reorder);
  reorderWrap.appendChild(document.createTextNode('Reorder photos to avoid blank pages'));
  panel.appendChild(reorderWrap);
  const add = (select, value, text, parent) => {
    const o = document.createElement('option');
    o.value = value; o.textContent = text;
    (parent || select).appendChild(o);
    return o;
  };
  add(provider, '', 'Choose a print service\u2026');
  options.providers.forEach(p => add(provider, p[0], p[1]));
  options.spreads.forEach(s => add(spreads, s[0], s[1]));
  const fillFormats = () => {
    format.innerHTML = '';
    const list = options.formats[choice.provider] || [];
    format.disabled = !list.length;
    if(!list.length){ add(format, '', 'Choose a service first'); return; }
    let group = null, cover = null;
    list.forEach(f => {
      if(f.cover !== cover){
        cover = f.cover;
        group = document.createElement('optgroup');
        group.label = cover;
        format.appendChild(group);
      }
      add(format, f.key, f.label, group);
    });
    format.value = choice.format || '';
  };
  const show = () => {
    provider.value = choice.provider || '';
    fillFormats();
    spreads.value = choice.spreads || 'some';
    shared.checked = choice.shared !== false;    // on unless the trip says otherwise
    reorder.checked = choice.reorder !== false;
    updatePrintCount();
  };
  // One save at a time, in the order of the changes: the server answers requests in
  // parallel, so an older reply arriving last would otherwise put back an older state.
  let saving = Promise.resolve(), queued = 0;
  const save = (fields) => {
    queued++;
    saving = saving.then(async () => {
      const res = await apiPost('/api/print', fields);
      queued--;
      if(res) PRINT_COUNTER.choice = Object.assign(choice, {provider: '', format: ''}, res.print);
      // a newer change still on its way keeps what the controls show until it is answered
      if(!res || queued === 0) show();
    });
    return saving;
  };
  provider.addEventListener('change', () => save({provider: provider.value}));
  format.addEventListener('change', () => save({format: format.value}));
  spreads.addEventListener('change', () => save({spreads: spreads.value}));
  shared.addEventListener('change', () => save({shared: shared.checked}));
  reorder.addEventListener('change', () => save({reorder: reorder.checked}));
  show();
  group.appendChild(panel);
}

function initLayoutFilters(){
  const favBtn = document.getElementById('fav-filter');
  if(!favBtn || !EDITABLE) return;
  const group = document.createElement('span');
  group.className = 'filter-group';
  favBtn.parentNode.insertBefore(group, favBtn);
  group.appendChild(favBtn);
  LAYOUT_MODES.forEach(mode => {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'fav-filter layout-filter';
    chip.dataset.layout = mode;
    chip.title = 'Show only photos marked "' + LAYOUT_LABELS[mode].toLowerCase() + '" for the print album';
    chip.hidden = true;
    chip.addEventListener('click', () => {
      LAYOUT_ONLY = LAYOUT_ONLY === mode ? '' : mode;
      const grid = document.getElementById('thumb-grid');
      if(grid){
        grid.classList.toggle('layout-only-full', LAYOUT_ONLY === 'full');
        grid.classList.toggle('layout-only-spread', LAYOUT_ONLY === 'spread');
        grid.classList.toggle('layout-only-plain', LAYOUT_ONLY === 'plain');
      }
      updateFavUi();
    });
    group.appendChild(chip);
  });
}

function initFavFilter(){
  const btn = document.getElementById('fav-filter');
  if(btn){
    btn.addEventListener('click', () => {
      FAV_ONLY = !FAV_ONLY;
      const grid = document.getElementById('thumb-grid');
      if(grid) grid.classList.toggle('fav-only', FAV_ONLY);
      updateFavUi();
    });
  }
  updateFavUi();
}

function applyThumbState(i){
  const item = SLIDES[i];
  const el = document.querySelector('[data-slide-index="' + i + '"]');
  if(el && item){
    el.classList.toggle('is-fav', !!item.favorite);
    el.classList.toggle('is-hidden', !!item.hidden);
    el.classList.toggle('layout-full', item.layout === 'full');
    el.classList.toggle('layout-spread', item.layout === 'spread');
    el.classList.toggle('layout-plain', item.layout === 'plain');
    el.querySelectorAll('.layout-btn').forEach(b =>
      b.setAttribute('aria-pressed', item.layout === b.dataset.layout ? 'true' : 'false'));
    const star = el.querySelector('.fav-btn');
    if(star){
      star.textContent = item.favorite ? '\u2605' : '\u2606';
      star.setAttribute('aria-pressed', item.favorite ? 'true' : 'false');
    }
    const img = el.querySelector('img');
    if(img) img.alt = item.caption || '';
    // the caption some templates show on the thumbnail itself (hidden while there is none)
    const shown = el.querySelector('[data-caption]');
    if(shown){
      shown.textContent = item.caption || '';
      if(shown.dataset.caption !== 'keep') shown.hidden = !item.caption;   // "keep": the empty note stays (Scrapbook)
    }
    el.setAttribute('aria-label', item.caption || (item.type === 'video' ? 'Open video' : 'Open photo'));
  }
  updateFavUi();
}

function syncEditBar(){
  if(!EDITABLE) return;
  const item = SLIDES[currentSlide];
  const fav = document.getElementById('edit-fav');
  const hide = document.getElementById('edit-hide');
  const cap = document.getElementById('edit-caption');
  if(!item || !fav || !hide || !cap) return;
  fav.classList.toggle('on', !!item.favorite);
  fav.textContent = item.favorite ? '★ Favorite' : '☆ Favorite';
  hide.classList.toggle('on', !!item.hidden);
  hide.textContent = item.hidden ? 'Unhide' : 'Hide';
  document.querySelectorAll('#slideshow-edit [data-layout]').forEach(b => {
    const mode = b.dataset.layout;
    const usable = item.type !== 'video' && item.favorite && !item.hidden;
    b.classList.toggle('on', item.layout === mode);
    b.setAttribute('aria-pressed', item.layout === mode ? 'true' : 'false');
    b.disabled = !usable;
    b.title = usable ? LAYOUT_TIPS[mode]
      : (item.type === 'video' ? 'Only photos go in the print album'
        : item.hidden ? 'A hidden photo is left out of the print album'
        : 'Favorite the photo first (S)');
  });
  if(document.activeElement !== cap) cap.value = item.caption || '';
}

// One photo's saves go out one after another: each starts from the state the previous
// one left (so pressing S twice quickly is a toggle and its undo, not "favorite" twice,
// and a second caption edit is sent with the caption the first one saved). `fields` is
// an object, or a function that makes it from the photo when its turn comes.
const slideSaves = {};
function saveSlide(fields, idx){
  if(idx === undefined) idx = currentSlide;
  const item = SLIDES[idx];
  if(!item || !item.rel) return Promise.resolve(null);
  const before = slideSaves[item.rel] || Promise.resolve();
  const save = before.then(() => sendSlide(typeof fields === 'function' ? fields(item) : fields, idx, item));
  slideSaves[item.rel] = save.catch(() => null);
  return save;
}

async function sendSlide(fields, idx, item){
  const body = Object.assign({rel: item.rel}, fields);
  // a caption is saved only over the one this page showed: if it was changed
  // elsewhere meanwhile, the server refuses (409) rather than overwrite it
  if('caption' in fields) body.original_caption = item.caption || '';
  const res = await apiPost('/api/photo', body);
  if(res){
    Object.assign(item, res.photo);
    applyThumbState(idx);
    if(currentSlide === idx){ renderCaption(); }
  }
  syncEditBar();
  return res;
}

const LAYOUT_TIPS = {
  full: 'Full page (P): makes this photo the highlight of its page. Other photos may share the page if there is room (see the Print album panel). Click again to undo.',
  spread: 'Two-page spread (D): prints this photo across both pages of a double page, with the fold through its middle. Best for wide panoramas. Other photos may share the pages if there is room (see the Print album panel). Click again to undo.',
  plain: 'Keep ordinary (N): never print this photo alone on a page or across two pages. It stays a normal photo in the layout. Click again to undo.'
};

// Print-album hint for a favorite: click the active one again to clear it. A photo
// has only one of the three, so picking one replaces the other.
async function toggleLayout(mode, idx){
  if(idx === undefined) idx = currentSlide;
  const item = SLIDES[idx];
  if(!item || item.type === 'video') return null;
  if(!item.favorite){ showToast('Favorite the photo first (S), then pick a print layout'); return null; }
  if(item.hidden){ showToast('A hidden photo is left out of the print album'); return null; }
  const res = await saveSlide(it => ({layout: it.layout === mode ? null : mode}), idx);
  if(res && res.photo.layout === mode) showToast('Print album: ' + LAYOUT_LABELS[mode].toLowerCase());
  return res;
}

function toggleFavorite(){
  const item = SLIDES[currentSlide];
  if(item) saveSlide(it => ({favorite: !it.favorite}));
}

async function toggleHidden(){
  const item = SLIDES[currentSlide];
  if(!item) return;
  const res = await saveSlide(it => ({hidden: !it.hidden}));
  if(res && res.photo.hidden){
    showToast('Hidden from visitors. You still see it here, dimmed.');
  }
}

async function setCover(){
  const item = SLIDES[currentSlide];
  if(!item || !item.rel) return;
  const res = await apiPost('/api/cover', {date: DAY_KEY, rel: item.rel});
  if(res) showToast('Cover photo set for this day');
}

async function setTripCover(){
  const item = SLIDES[currentSlide];
  if(!item || !item.rel) return;
  const res = await apiPost('/api/trip-cover', {rel: item.rel});
  if(res){
    showToast('Trip cover photo set. It is also the front cover of the print album.');
    if(PRINT_COUNTER) PRINT_COUNTER.tripCoverSet = true;
    updatePrintCount();
  }
}

// The star on each thumbnail (day pages, while editing): (un)favorite without opening the photo.
function initThumbFavButtons(){
  document.querySelectorAll('[data-slide-index] .fav-btn').forEach(btn => {
    const idx = parseInt(btn.closest('[data-slide-index]').dataset.slideIndex, 10);
    btn.addEventListener('click', (e) => {
      e.stopPropagation();   // not a click on the thumbnail: the viewer must not open
      saveSlide(it => ({favorite: !it.favorite}), idx);
    });
  });
}

// The two layout buttons on each thumbnail, under the star (day pages, while editing).
function initThumbLayoutButtons(){
  document.querySelectorAll('[data-slide-index] .fav-btn').forEach(star => {
    const thumb = star.closest('[data-slide-index]');
    const idx = parseInt(thumb.dataset.slideIndex, 10);
    const item = SLIDES[idx];
    if(!item || item.type === 'video') return;
    const tools = document.createElement('span');
    tools.className = 'layout-tools';
    LAYOUT_MODES.forEach(mode => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'layout-btn';
      b.dataset.layout = mode;
      b.title = LAYOUT_TIPS[mode];
      b.setAttribute('aria-label', LAYOUT_LABELS[mode] + ' in the print album');
      b.setAttribute('aria-pressed', item.layout === mode ? 'true' : 'false');
      b.innerHTML = LAYOUT_ICONS[mode];
      b.addEventListener('click', (e) => {
        e.stopPropagation();   // not a click on the thumbnail: the viewer must not open
        toggleLayout(mode, idx);
      });
      tools.appendChild(b);
    });
    star.after(tools);
  });
}

function initEditBar(){
  document.getElementById('edit-fav').addEventListener('click', toggleFavorite);
  LAYOUT_MODES.forEach(mode => {
    const b = document.getElementById('edit-layout-' + mode);
    if(!b) return;
    b.insertAdjacentHTML('afterbegin', LAYOUT_ICONS[mode]);
    b.addEventListener('click', () => toggleLayout(mode));
  });
  document.getElementById('edit-hide').addEventListener('click', toggleHidden);
  document.getElementById('edit-cover').addEventListener('click', setCover);
  document.getElementById('edit-trip-cover').addEventListener('click', setTripCover);
  const cap = document.getElementById('edit-caption');
  // The viewer can move to another photo while the box has focus (a swipe, the end
  // of a video), so the caption is saved for the photo it was typed for.
  let capIdx = -1;
  cap.addEventListener('focus', () => { capIdx = currentSlide; });
  cap.addEventListener('blur', () => { capIdx = -1; });         // (browsers fire 'change' first)
  // 'change' fires when the box loses focus (or Enter is pressed) with new text
  cap.addEventListener('change', async () => {
    const idx = capIdx >= 0 ? capIdx : currentSlide, typed = cap.value;
    const res = await saveSlide({caption: typed}, idx);
    // not saved (the toast says why): keep what was typed rather than wiping it
    if(!res && currentSlide === idx && document.activeElement !== cap) cap.value = typed;
  });
  cap.addEventListener('keydown', (e) => { if(e.key === 'Enter' && !isComposing(e)) cap.blur(); });
}

// Before another photo is shown: finish a caption edit (saving it for its own photo).
function leaveCaptionBox(){
  const cap = document.getElementById('edit-caption');
  if(cap && document.activeElement === cap) cap.blur();
}

function initDayEditor(dateKey, opts){
  initDayOrder(dateKey, opts || {});
  const openBtn = document.getElementById('day-edit');
  const box = document.getElementById('day-editor');
  if(!openBtn || !box) return;
  const title = document.getElementById('edit-title');
  const desc = document.getElementById('edit-desc');
  openBtn.addEventListener('click', () => { box.hidden = false; openBtn.hidden = true; title.focus(); });
  // a day without a title is offered one made of its place names
  const suggestion = document.getElementById('use-suggestion');
  if(suggestion) suggestion.addEventListener('click', () => { title.value = suggestion.dataset.title; title.focus(); });
  document.getElementById('day-cancel').addEventListener('click', () => {
    title.value = title.defaultValue;
    desc.value = desc.defaultValue;
    box.hidden = true;
    openBtn.hidden = false;
  });
  guardUnsavedText([title, desc]);
  const saveBtn = document.getElementById('day-save');
  saveBtn.addEventListener('click', () => saveOnce(saveBtn, async () => {
    // only what was changed is sent, with the text the form started from: the
    // server refuses (409) if that text was changed elsewhere meanwhile, so an
    // untouched field can never overwrite a hand edit in trip_content.json
    const body = {date: dateKey};
    if(title.value !== title.defaultValue){ body.title = title.value; body.original_title = title.defaultValue; }
    if(desc.value !== desc.defaultValue){ body.description = desc.value; body.original_description = desc.defaultValue; }
    if(!('title' in body) && !('description' in body)){
      box.hidden = true;
      openBtn.hidden = false;
      return;
    }
    const res = await apiPost('/api/day', body);
    if(res){ leavingAfterSave = true; location.reload(); }   // not saved: the toast says why, and the typed text stays
  }));
}

// The trip's own title and subtitle, edited from its main page. Same rules as the day
// editor: only changed fields are sent, with the text the form started from, so the server
// can refuse (409) if trip_content.json was changed elsewhere meanwhile.
// "Look for new photos": the server reads the folder again (new, changed and removed files).
function initRescan(){
  const btn = document.getElementById('trip-rescan');
  if(!btn) return;
  btn.addEventListener('click', () => saveOnce(btn, async () => {
    const label = btn.textContent;
    btn.textContent = 'Reading the folder\u2026';
    try {
      // new photos are read in full, which can take a while for a big card
      const res = await apiPost('/api/rescan', {}, 30 * 60 * 1000);
      if(!res) return;
      const parts = [];
      if(res.added) parts.push(res.added + ' new');
      if(res.changed) parts.push(res.changed + ' changed');
      if(res.removed) parts.push(res.removed + ' removed');
      showToast(parts.length ? 'Found ' + parts.join(', ') + '. ' + res.files + ' files on ' + res.days + ' day(s).'
                             : 'Nothing new: the folder has the same ' + res.files + ' files.');
      if(parts.length){ leavingAfterSave = true; setTimeout(() => location.reload(), 1200); }
    } finally {
      btn.textContent = label;
    }
  }));
}

// "+1:03:00", "-0:40", "+2d 0:00:00", "" -> seconds; null when it isn't one
function parseClockOffset(text){
  const t = (text || '').trim().replace('\u2212', '-');
  if(!t) return 0;
  const m = /^([+-])?\s*(?:(\d+)\s*d\s*)?(\d+)(?::(\d{1,2}))?(?::(\d{1,2}))?$/i.exec(t);
  if(!m) return null;
  const mins = m[4] ? parseInt(m[4], 10) : 0, secs = m[5] ? parseInt(m[5], 10) : 0;
  if(mins > 59 || secs > 59) return null;
  const total = (parseInt(m[2] || '0', 10) * 86400) + parseInt(m[3], 10) * 3600 + mins * 60 + secs;
  return m[1] === '-' ? -total : total;
}

function initCameraClocks(){
  const openBtn = document.getElementById('cameras-edit');
  const box = document.getElementById('camera-clocks');
  if(!openBtn || !box) return;
  const inputs = Array.from(box.querySelectorAll('.camera-offset'));
  const close = () => { box.hidden = true; openBtn.hidden = false; };
  openBtn.addEventListener('click', () => { box.hidden = false; openBtn.hidden = true; if(inputs[0]) inputs[0].focus(); });
  document.getElementById('cameras-cancel').addEventListener('click', () => {
    inputs.forEach(f => { f.value = f.defaultValue; f.classList.remove('invalid'); });
    close();
  });
  inputs.forEach(f => f.addEventListener('keydown', (e) => {
    if(e.key === 'Enter' && !isComposing(e)){ e.preventDefault(); document.getElementById('cameras-save').click(); }
  }));
  guardUnsavedText(inputs);
  const saveBtn = document.getElementById('cameras-save');
  saveBtn.addEventListener('click', () => saveOnce(saveBtn, async () => {
    const changes = [];
    for(const f of inputs){
      const seconds = parseClockOffset(f.value);
      f.classList.toggle('invalid', seconds === null);
      if(seconds === null){
        f.focus();
        showToast('Write the correction as hours:minutes:seconds, for example +1:03:00 or -0:00:40', true);
        return;
      }
      if(seconds !== parseInt(f.dataset.offset || '0', 10)){
        changes.push({camera: f.closest('.camera-row').dataset.camera, offset: seconds});
      }
    }
    if(!changes.length){ close(); return; }
    for(const body of changes){
      if(!await apiPost('/api/camera-clock', body)) return;     // the toast says why
    }
    leavingAfterSave = true;
    location.reload();
  }));
}

function initTripEditor(){
  initRescan();
  initCameraClocks();
  const openBtn = document.getElementById('trip-edit');
  const box = document.getElementById('trip-editor');
  if(!openBtn || !box) return;
  const title = document.getElementById('trip-edit-title');
  const subtitle = document.getElementById('trip-edit-subtitle');
  const fields = [title, subtitle].filter(Boolean);
  const close = () => { box.hidden = true; openBtn.hidden = false; };
  openBtn.addEventListener('click', () => { box.hidden = false; openBtn.hidden = true; title.focus(); title.select(); });
  document.getElementById('trip-cancel').addEventListener('click', () => { fields.forEach(f => { f.value = f.defaultValue; }); close(); });
  fields.forEach(f => f.addEventListener('keydown', (e) => {
    if(isComposing(e)) return;                    // the input method's own Enter or Esc
    if(e.key === 'Enter'){ e.preventDefault(); document.getElementById('trip-save').click(); }
    else if(e.key === 'Escape'){
      e.preventDefault();                         // (never also leaves the page)
      if(confirmDiscard(fields)) document.getElementById('trip-cancel').click();
    }
  }));
  guardUnsavedText(fields);
  const saveBtn = document.getElementById('trip-save');
  saveBtn.addEventListener('click', () => saveOnce(saveBtn, async () => {
    const body = {};
    if(title.value !== title.defaultValue){ body.title = title.value; body.original_title = title.defaultValue; }
    if(subtitle && subtitle.value !== subtitle.defaultValue){ body.subtitle = subtitle.value; body.original_subtitle = subtitle.defaultValue; }
    if(!('title' in body) && !('subtitle' in body)){ close(); return; }
    const res = await apiPost('/api/trip', body);
    if(res){ leavingAfterSave = true; location.reload(); }   // not saved: the toast says why, and the typed text stays
  }));
}

function initSlideshow(items, opts){
  opts = opts || {};
  SLIDES = items;
  EDITABLE = !!opts.editable;
  PRINT_COUNTER = opts.printCounter || null;
  DAY_KEY = opts.dayKey || '';
  document.querySelectorAll('[data-slide-index]').forEach(el => {
    el.addEventListener('click', () => openSlideshow(parseInt(el.dataset.slideIndex, 10)));
    el.addEventListener('keydown', (e) => {
      // the star button inside the thumbnail handles its own Enter / Space
      if(e.target !== el) return;
      // a clicked thumbnail keeps the focus behind the open viewer: its keys are the viewer's then
      if(document.getElementById('slideshow').classList.contains('open')) return;
      if(e.key === 'Enter' || e.key === ' '){
        e.preventDefault();
        e.stopPropagation();   // the viewer's own Space (play/pause) must not see this key press
        openSlideshow(parseInt(el.dataset.slideIndex, 10));
      }
    });
  });
  if(EDITABLE) initThumbFavButtons();
  if(EDITABLE) initThumbLayoutButtons();
  initLayoutFilters();   // before initFavFilter, which fills in the chips' counts
  initPrintCount();
  initFavFilter();
  if(EDITABLE) initEditBar();
  if(EDITABLE) initFixPanel();
  playMs = loadPlayMs();
  kenBurns = loadKenBurns();
  syncKenBurnsButton();
  const kbBtn = document.getElementById('slideshow-kb');
  if(kbBtn) kbBtn.addEventListener('click', toggleKenBurns);
  document.getElementById('slideshow-close').addEventListener('click', () => closeSlideshow());
  document.getElementById('slideshow-play').addEventListener('click', togglePlaying);
  document.getElementById('slideshow-speed').addEventListener('click', cycleSpeed);
  document.getElementById('slideshow-next').addEventListener('click', nextSlide);
  document.getElementById('slideshow-prev').addEventListener('click', prevSlide);
  document.getElementById('slideshow-fs').addEventListener('click', toggleFullscreen);
  document.getElementById('slideshow-info').addEventListener('click', toggleInfoPanel);
  document.getElementById('slideshow-live').addEventListener('click', playLive);
  document.getElementById('info-close').addEventListener('click', closeInfoPanel);
  document.getElementById('slideshow').addEventListener('click', (e) => {
    if(e.target.id === 'slideshow') closeSlideshow();
  });
  // after a mouse click, a button must not keep the keyboard focus: otherwise
  // the next Space press would "click" it again instead of play/pausing
  document.getElementById('slideshow').addEventListener('click', (e) => {
    const b = e.target.closest && e.target.closest('button');
    if(b && e.detail > 0) b.blur();
  });
  window.addEventListener('popstate', onPopState);

  document.addEventListener('keydown', (e) => {
    if(!document.getElementById('slideshow').classList.contains('open')) return;
    if(isComposing(e)) return;                       // the input method's own Esc
    if(e.key === 'Tab'){ trapTab(e); return; }
    if(isTyping(e.target)){ if(e.key === 'Escape'){ e.preventDefault(); e.target.blur(); } return; }
    if(e.ctrlKey || e.metaKey || e.altKey) return;   // the browser's shortcuts (Ctrl+S, Cmd+F, Alt+Left ...)
    // a video that has the focus (its controls were used) keeps Space and the arrows for
    // itself: pause and seek, not also play/pause the slideshow or change the slide
    if(e.target.tagName === 'VIDEO' && (e.key === ' ' || e.key === 'ArrowRight' || e.key === 'ArrowLeft')) return;
    if(e.key === ' ' && e.target.tagName !== 'BUTTON'){ e.preventDefault(); togglePlaying(); }
    else if(e.key === 'ArrowRight') nextSlide();
    else if(e.key === 'ArrowLeft') prevSlide();
    else if(e.key === 'Escape'){ e.preventDefault(); infoPanelOpen ? closeInfoPanel() : closeSlideshow(); }
    else if(e.key.toLowerCase() === 'f') toggleFullscreen();
    else if(e.key.toLowerCase() === 'i') toggleInfoPanel();
    else if(e.key.toLowerCase() === 'l') playLive();
    else if(e.key.toLowerCase() === 'k') toggleKenBurns();
    else if(e.key.toLowerCase() === 's' && EDITABLE) toggleFavorite();
    else if(e.key.toLowerCase() === 'p' && EDITABLE) toggleLayout('full');
    else if(e.key.toLowerCase() === 'd' && EDITABLE) toggleLayout('spread');
    else if(e.key.toLowerCase() === 'n' && EDITABLE) toggleLayout('plain');
    else if(e.key === '+' || e.key === '=') zoomBy(0.4);
    else if(e.key === '-' || e.key === '_') zoomBy(-0.4);
    else if(e.key === '0') resetZoom();
  });

  const stage = document.getElementById('slideshow-stage');
  const mediaEl = document.getElementById('slideshow-media');

  // mouse wheel to zoom in/out, centered on the stage
  stage.addEventListener('wheel', (e) => {
    if(!document.querySelector('#slideshow-media img')) return;
    e.preventDefault();
    zoomBy(e.deltaY < 0 ? 0.25 : -0.25);
  }, {passive: false});

  // double-click to toggle zoom
  stage.addEventListener('dblclick', (e) => {
    if(!document.querySelector('#slideshow-media img')) return;
    e.preventDefault();
    toggleZoomAt();
  });

  // mouse-drag to pan once zoomed in
  let dragging = false, dragStartX = 0, dragStartY = 0, dragOrigX = 0, dragOrigY = 0;
  mediaEl.addEventListener('mousedown', (e) => {
    if(!isZoomed()) return;
    dragging = true;
    dragStartX = e.clientX; dragStartY = e.clientY;
    dragOrigX = ZOOM.x; dragOrigY = ZOOM.y;
    e.preventDefault();
  });
  document.addEventListener('mousemove', (e) => {
    if(!dragging) return;
    ZOOM.x = dragOrigX + (e.clientX - dragStartX);
    ZOOM.y = dragOrigY + (e.clientY - dragStartY);
    applyZoomTransform();
  });
  document.addEventListener('mouseup', () => { dragging = false; });

  // touch: one finger swipes to navigate (only while not zoomed in), one
  // finger pans once zoomed in, two fingers pinch to zoom
  let touchStartX = 0, touchStartY = 0, panOrigX = 0, panOrigY = 0;
  let pinchStartDist = 0, pinchStartScale = 1;
  let viewerMultiTouch = false;     // this gesture used two fingers: a pinch, never a swipe

  function touchDist(a, b){
    return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
  }

  stage.addEventListener('touchstart', (e) => {
    if(e.touches.length > 1) viewerMultiTouch = true;
    else viewerMultiTouch = false;
    if(e.touches.length === 2){
      pinchStartDist = touchDist(e.touches[0], e.touches[1]);
      pinchStartScale = ZOOM.scale;
    } else if(e.touches.length === 1){
      const t = e.touches[0];
      touchStartX = t.clientX; touchStartY = t.clientY;
      panOrigX = ZOOM.x; panOrigY = ZOOM.y;
    }
  }, {passive: true});

  stage.addEventListener('touchmove', (e) => {
    if(!document.querySelector('#slideshow-media img')) return;
    if(e.touches.length === 2){
      e.preventDefault();
      const dist = touchDist(e.touches[0], e.touches[1]);
      if(pinchStartDist > 0){
        ZOOM.scale = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, pinchStartScale * (dist / pinchStartDist)));
        applyZoomTransform();
      }
    } else if(e.touches.length === 1 && isZoomed()){
      e.preventDefault();
      const t = e.touches[0];
      ZOOM.x = panOrigX + (t.clientX - touchStartX);
      ZOOM.y = panOrigY + (t.clientY - touchStartY);
      applyZoomTransform();
    }
  }, {passive: false});

  stage.addEventListener('touchend', (e) => {
    if(e.touches.length === 1){
      // one finger of a pinch lifted, one still down: it pans from where it is now,
      // instead of from where it touched before the pinch (the photo would jump)
      const t = e.touches[0];
      touchStartX = t.clientX; touchStartY = t.clientY;
      snapZoom();
      panOrigX = ZOOM.x; panOrigY = ZOOM.y;
    }
    if(e.touches.length) return;                     // fingers still down: not over yet
    const wasPinch = viewerMultiTouch;
    viewerMultiTouch = false;
    if(wasPinch) snapZoom();                         // pinched back to about 1x: exactly 1x
    if(wasPinch || isZoomed() || e.changedTouches.length !== 1) return;
    const t = e.changedTouches[0];
    const dx = t.clientX - touchStartX;
    const dy = t.clientY - touchStartY;
    // require a clearly horizontal, deliberate swipe so it doesn't fire on
    // small taps or on a vertical scroll/drag inside the info panel area
    if(Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.5){
      dx < 0 ? nextSlide() : prevSlide();
    }
  }, {passive: true});
}
