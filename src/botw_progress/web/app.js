'use strict';

// ---------- the app's own words ----------
// In the same language as the game text (Settings -> Language; follows Savage Wind by default). The server
// merges web/i18n/<code>.json over English (USen.json), the source and the fallback for anything missing.
const I18N = (() => {
  try {
    const x = new XMLHttpRequest();
    x.open('GET', '/api/i18n', false);
    x.send();
    if (x.status === 200) return JSON.parse(x.responseText);
  } catch {}
  return { lang: 'USen', locale: 'en-US', strings: {} };
})();
const LOCALE = I18N.locale || 'en-US';
const STR = I18N.strings || {};
const fill = (s, vars) => (vars ? s.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m)) : s);
// t('key', {n: 3}): the text for `key` with {n} filled in. Values may hold markup (only from our own files);
// callers escape what they fill in when the result goes into innerHTML.
const t = (key, vars) => fill(typeof STR[key] === 'string' ? STR[key] : key, vars);
// tn('badge.slots', 2): the plural form for that number (`key.one`, `key.few`, ... `key.other`)
const plural = new Intl.PluralRules(LOCALE);
const tn = (key, n, vars) => {
  const k = `${key}.${plural.select(n)}`;
  return t(k in STR ? k : `${key}.other`, { n, ...vars });
};
// Messages the server sends in English (setup notes, progress, errors): looked up by their English text.
const SERVER_PATTERNS = [
  [/^Drawing the map… (\d+)\/(\d+)$/, m => t('msg.drawing', { i: m[1], n: m[2] })],
  [/^(Quest list not built: .*) (Outfit list not built: .*)$/s, m => `${tMsg(m[1])} ${tMsg(m[2])}`],
  [/^Quest list not built: (.*)$/s, m => t('msg.noQuests', { error: m[1] })],
  [/^Outfit list not built: (.*)$/s, m => t('msg.noOutfits', { error: m[1] })],
  [/^Could not open port (\d+) on ([^:]+): (.*)$/s, m => t('msg.port', { port: m[1], ip: m[2], error: m[3] })],
  [/^RuntimeError: (.*)$/s, m => tMsg(m[1])],
  [/^map data: /, () => tMsg('Finding shrines, Koroks and everything else in your game files…')],
  [/^outfits: /, () => tMsg('Finding every outfit and where to get it…')],
  [/^could not read slot (\d+): (.*)$/s, m => t('msg.slot', { n: m[1], error: tMsg(m[2]) })],
  [/^Could not start (.*?): (.*)$/s, m => t('msg.noStart', { name: m[1], error: m[2] })],
  [/^Could not open a file window here \((.*)\)\. Install zenity or kdialog\.$/s, m => t('msg.noFileWindow', { error: m[1] })],
  [/^at most (\d+) markers$/, m => t('msg.tooManyMarkers', { n: m[1] })],
];
function tMsg(s) {
  if (!s) return s;
  const table = STR.server || {};
  if (typeof table[s] === 'string') return table[s];
  for (const [rx, f] of SERVER_PATTERNS) { const m = rx.exec(s); if (m) return f(m); }
  return s;
}
// Labels the map and outfit data have in English (Korok hints, set names, how to get a piece): see build_mapdata.py and
// build_outfits.py.
function tData(s) {
  if (!s) return s;
  const table = STR.data || {};
  return typeof table[s] === 'string' ? table[s] : s;
}
function applyI18n() {
  document.documentElement.lang = LOCALE;
  document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
  document.querySelectorAll('[data-i18n-html]').forEach(el => { el.innerHTML = t(el.dataset.i18nHtml); });
  for (const a of ['title', 'placeholder', 'aria-label']) {
    document.querySelectorAll(`[data-i18n-${a}]`).forEach(el => el.setAttribute(a, t(el.getAttribute(`data-i18n-${a}`))));
  }
}
applyI18n();
const fmtNum = (n, digits = 0) => n.toLocaleString(LOCALE, { minimumFractionDigits: digits, maximumFractionDigits: digits });
// what Leaflet writes itself, in English
const popupCloseName = e => {
  const b = e.popup.getElement() && e.popup.getElement().querySelector('.leaflet-popup-close-button');
  if (b) b.setAttribute('aria-label', t('close'));
};

// key must match savefile.CATEGORIES; data = map_data.json key. `on`: shown the first time (all ~2,500
// markers at once are slow); the rest is a click away in the legend, or "Show all". `phone`: the even smaller
// first set on phones and tablets opening the map over the network.
const CATS = [
  { key: 'korok', data: 'koroks', label: t('cat.korok'), icon: 'korok', group: t('group.collectibles'), size: 20, on: true },
  { key: 'shrine', data: 'shrines', label: t('cat.shrine'), icon: 'shrine', group: t('group.collectibles'), on: true, phone: true },
  { key: 'tower', data: 'towers', label: t('cat.tower'), icon: 'tower', group: t('group.places'), on: true, phone: true },
  { key: 'divine_beast', data: 'divine_beasts', label: t('cat.divine_beast'), icon: 'divine_beast', group: t('group.places'), on: true, phone: true },
  { key: 'great_fairy', data: 'great_fairies', label: t('cat.great_fairy'), icon: 'great_fairy', group: t('group.places'), on: true },
  { key: 'location', data: 'locations', label: t('cat.location'), icon: 'location', group: t('group.places') },
  { key: 'stable', data: 'stables', label: t('cat.stable'), icon: 'stable', group: t('group.places'), on: true },
  { key: 'tech_lab', data: 'tech_labs', label: t('cat.tech_lab'), icon: 'tech_lab', group: t('group.places'), on: true },
  // Malanya brings back a horse that died: a place to go, nothing to complete
  { key: 'horse_god', data: 'horse_gods', label: t('cat.horse_god'), icon: 'horse_god', group: t('group.places'), on: true, track: false, note: 'pop.horse_god' },
  // Farosh, Dinraal and Naydra where they rise, with the routes they fly (build_mapdata.dragons)
  { key: 'dragon', data: 'dragons', label: t('cat.dragon'), icon: 'dragon', group: t('group.places'), on: true, track: false, note: 'pop.dragon' },
  { key: 'memory', data: 'memories', label: t('cat.memory'), icon: 'memory', group: t('group.memories'), on: true },
  { key: 'zora_monument', data: 'zora_monuments', label: t('cat.zora_monument'), icon: 'zora_monument', group: t('group.memories') },
  { key: 'hinox', data: 'hinoxes', label: t('cat.hinox'), icon: 'hinox', group: t('group.bosses') },
  { key: 'talus', data: 'taluses', label: t('cat.talus'), icon: 'talus', group: t('group.bosses') },
  { key: 'molduga', data: 'moldugas', label: t('cat.molduga'), icon: 'molduga', group: t('group.bosses') },
  // Lynels come back after every Blood Moon, so the game keeps no lasting record: where they are, not tracked
  { key: 'lynel', data: 'lynels', label: t('cat.lynel'), icon: 'lynel', group: t('group.bosses'), track: false },
  { key: 'armor_chest', data: 'armor_chests', label: t('cat.armor_chest'), icon: 'armor_chest', group: t('group.chests'), on: true },
  // ~1,300 chests: off unless asked for
  { key: 'treasure_chest', data: 'treasure_chests', label: t('cat.treasure_chest'), icon: 'treasure_chest', group: t('group.chests'), size: 20 },
  // places to use, not to find: nothing to track, never a ? in spoiler-free mode (the stables are Places: discovered)
  { key: 'goddess_statue', data: 'goddess_statues', label: t('cat.goddess_statue'), icon: 'goddess_statue', group: t('group.services'), track: false, service: true },
  { key: 'cooking_pot', data: 'cooking_pots', label: t('cat.cooking_pot'), icon: 'cooking_pot', group: t('group.services'), size: 20, track: false, service: true },
];
// a dragon's route colour, by the kind in its actor's name (Enemy_Dragon_Fire)
const DRAGON_COLOR = { Electric: '#d6e34a', Fire: '#ef6a3a', Ice: '#7cc8f2' };
// Not a marker layer, but switched on and off in the legend the same way (its key in state.off): place names
const NAMES = 'names';
const LEGEND = [...CATS, { key: NAMES, on: true, phone: true }];
const SIZE = 1500;
const POLL_MS = 4000;

// View settings (legend, filters, layer, tab, ...) are kept by the app in config.json (/api/prefs), so they
// survive restarts and a port change, and are the same in the app window and the browser. Read once,
// synchronously, before the page sets itself up; localStorage is only a fallback.
// Opened from another device on the network (Settings -> Open on your phone): a read-only view.
const REMOTE = !['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
// Adding and editing your own markers: always on the PC; in the network view only when the PC allows it (Settings ->
// Open on your phone, from /api/ping in loadMine).
let MINE_EDIT = !REMOTE;
const PREFS = REMOTE ? {} : (() => {
  try {
    const x = new XMLHttpRequest();
    x.open('GET', '/api/prefs', false);
    x.send();
    return x.status === 200 ? JSON.parse(x.responseText) || {} : {};
  } catch { return {}; }
})();
let prefsTimer = null, prefsPending = {};
// A phone keeps its own settings in its browser, under their own names (never mixed with the PC's).
const LS = REMOTE ? 'botwp.phone.' : 'botwp.';
const store = {
  get(k, d) {
    if (k in PREFS) return PREFS[k];
    try { const v = localStorage.getItem(LS + k); return v == null ? d : JSON.parse(v); } catch { return d; }
  },
  set(k, v) {
    PREFS[k] = v;
    try { localStorage.setItem(LS + k, JSON.stringify(v)); } catch {}
    if (REMOTE) return;   // a phone keeps its own view settings
    prefsPending[k] = v;
    clearTimeout(prefsTimer);
    prefsTimer = setTimeout(() => {
      const body = JSON.stringify(prefsPending);
      prefsPending = {};
      fetch('/api/prefs', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-BotW-Progress': '1' }, body, keepalive: true })
        .catch(() => {});
    }, 300);
  },
  flush() {   // closing the window right after a click: send what's still waiting
    if (!Object.keys(prefsPending).length) return;
    clearTimeout(prefsTimer);
    const body = JSON.stringify(prefsPending);
    prefsPending = {};
    fetch('/api/prefs', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-BotW-Progress': '1' }, body, keepalive: true })
      .catch(() => {});
  },
};
addEventListener('pagehide', () => store.flush());

const state = {
  data: null,
  progress: null,
  slot: store.get('slot', 'latest'),
  layer: 'surface',
  mode: store.get('mode', 'missing'),
  off: new Set(store.get('off', LEGEND.filter(c => !(REMOTE ? c.phone : c.on)).map(c => c.key))),
  known: new Set(store.get('known', LEGEND.filter(c => !c.added).map(c => c.key))),
  search: '',
  lastMtime: null,
  tab: store.get('tab', 'map'),
  qmode: store.get('qmode', 'active'),
  qtargets: store.get('qtargets', true),
  qstarts: store.get('qstarts', false),
  qsecrets: store.get('qsecrets', false),   // hidden quest goals: spoilers, off until asked for
  // Spoiler-free: everything not found yet is a plain "?" (no type, name or Korok route), see render()
  mystery: store.get('mystery', false),
  // Regions without their Sheikah Tower as the game's blueprint, see syncReveal()
  reveal: store.get('reveal', false),
  covered: {},       // map tile 'col-row' not uncovered whole: the bits of its towers that are on (/api/reveal)
  quests: null,      // definitions from /data/quests.json
  openQuest: null,
  omode: store.get('omode', 'missing'),
  outfits: null,     // definitions from /data/outfits.json
  openOutfit: null,
};
// Layers added after the legend was saved start the way a new user would see them (most are on, the
// ~1,200 treasure chests are off), instead of all showing because they aren't in the saved "off" list.
if (LEGEND.some(c => !state.known.has(c.key))) {
  for (const c of LEGEND) if (!state.known.has(c.key) && !(REMOTE ? c.phone : c.on)) state.off.add(c.key);
  store.set('off', [...state.off]);
  store.set('known', LEGEND.map(c => c.key));
}
const QCATS = ['main', 'side_quest', 'shrine'].map(k => [k, t('qcat.' + k)]);
const QSTATUS = Object.fromEntries(['active', 'available', 'queued', 'locked', 'done'].map(k => [k, t('qs.' + k)]));

const $ = s => document.querySelector(s);
const layerOf = () => 'surface';   // BotW's Hyrule is one map (shrine interiors aren't on it)
const toLatLng = p => [-(SIZE / 2 + p.z / 8), SIZE / 2 + p.x / 8];
const fromLatLng = ll => ({ x: (ll.lng - SIZE / 2) * 8, z: (-ll.lat - SIZE / 2) * 8 });
const fmtTime = s => { const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return h ? t('time.hm', { h, m }) : t('time.m', { m }); };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ---------- map ----------
const map = L.map('map', { crs: L.CRS.Simple, minZoom: -1.5, maxZoom: 3, zoomSnap: 0.25, attributionControl: false, zoomControl: false });
L.control.zoom({ zoomInTitle: t('zoom.in'), zoomOutTitle: t('zoom.out') }).addTo(map);
map.on('popupopen', popupCloseName);
const bounds = [[-SIZE, 0], [0, SIZE]];
const overlays = {};
// Map built from the game's own map tiles: 12 x 10 tiles of 1000 world units = 125 units in this 1500 px space,
// rows start 125 px down (z -5000). Three detail levels: 300 px tiles zoomed out, 840 px tiles zoomed in, and the
// game's own 3000 px tiles closest in, cut into 4 x 4 pieces of 750 px (maptiles.PIECES). A level cut into n x n
// pieces is a layer whose native zoom is log2(n): there a 125 px tile is one piece, and the rows start n tiles down.
const GameTiles = L.TileLayer.extend({
  // ?v=: a new URL after the tiles are redrawn, so the browser doesn't keep showing cached old tiles
  getTileUrl(c) {
    const { layerName, lod, pieces: n } = this.options, y = c.y - n;
    const bits = state.covered[`${Math.floor(c.x / n)}-${Math.floor(y / n)}`];
    return `/assets/tiles/${bits === undefined ? `${layerName}/${lod}` : `reveal/${lod}/${bits}`}/${c.x}-${y}.webp?v=${state.tileStamp}`;
  },
  // Tiles whose picture changed get it in place: the old one stays until the new one is there, no flicker
  refresh() {
    for (const { el, coords } of Object.values(this._tiles)) {
      const url = this.getTileUrl(coords);
      if (el.getAttribute('src') !== url) el.src = url;
    }
  },
});
// Each more detailed level is added on top from its zoom on: the 840 px tiles where the 300 px ones get blurry,
// the 3000 px pieces where the 840 px ones do (840 px per 125 units is sharp up to zoom log2(840 / 125) = 2.75).
// Switched here, not with the layers' minZoom/maxZoom: Leaflet rounds the zoom before checking those, so with
// quarter-step zooms both layers could be off at once (e.g. 1.25 rounds to 1) and the map went black in places.
// The less detailed layers stay underneath, so there's no gap while detailed tiles load.
const DETAIL_LEVELS = [{ lod: '01', from: 1.25 }, { lod: '00', from: 2.75 }];
// The 3000 px level is sharp to zoom log2(3000 / 125) = 4.6; without it (tiles from an older version) the map stops at 3
const MAX_ZOOM = { withFinest: 5, without: 3 };
function gameTileLayer(name, meta) {
  const lods = (meta && meta.lods) || ['02', '01'];
  const pieces = (meta && meta.pieces) || {};
  const layer = (lod, zIndex) => {
    const n = pieces[lod] || 1, native = Math.log2(n);
    return new GameTiles('', { layerName: name, lod, pieces: n, zIndex, tileSize: 125, minNativeZoom: native,
      maxNativeZoom: native, minZoom: -10, maxZoom: 10, noWrap: true,
      bounds: L.latLngBounds([[-1375, 0], [-125, 1500]]), keepBuffer: 4 });
  };
  const group = L.layerGroup([layer('02', 1)]);
  const detail = DETAIL_LEVELS.filter(d => lods.includes(d.lod)).map((d, i) => ({ ...d, layer: layer(d.lod, i + 2) }));
  group.syncDetail = () => {
    for (const d of detail) {
      const want = map.getZoom() >= d.from;
      if (want && !group.hasLayer(d.layer)) group.addLayer(d.layer);
      else if (!want && group.hasLayer(d.layer)) group.removeLayer(d.layer);
    }
  };
  group.maxZoom = lods.includes('00') ? MAX_ZOOM.withFinest : MAX_ZOOM.without;
  return group;
}
map.on('zoomend', () => { const o = overlays[state.layer]; if (o && o.syncDetail) o.syncDetail(); });
// ---------- unexplored regions as the blueprint (off by default) ----------
// The game has each tile ready for every set of towers; the app draws the ones this save needs (towerreveal.py) and
// says which tiles to show instead of the whole ones. Nothing is asked for or drawn while the setting is off.
const REVEAL_POLL_MS = 500;
let revealTimer = null, revealRun = 0, revealShown = false, revealNote = '';
function showReveal(covered, note = '') {
  state.covered = covered;
  revealShown = true;
  setRevealNote(note);
  map.getContainer().classList.remove('reveal-wait');
  for (const o of Object.values(overlays)) o.eachLayer(l => l.refresh());
}
function setRevealNote(note) {
  revealNote = note;
  const el = $('#reveal-note');
  if (el) el.textContent = note || t('reveal.what');
}
async function syncReveal() {
  clearTimeout(revealTimer);
  const run = ++revealRun;   // a newer call (another save, the switch) makes this one's answer worthless
  if (!state.reveal) { showReveal({}); return; }
  try {
    const r = await getJSON('/api/reveal?slot=' + encodeURIComponent(state.slot));
    if (run !== revealRun) return;
    if (r.ready) { showReveal(r.tiles); return; }
    setRevealNote(t('reveal.drawing', { pct: Math.round(r.progress * 100) }));
    // the page just opened: no map yet rather than a glimpse of all of it
    map.getContainer().classList.toggle('reveal-wait', !revealShown);
    revealTimer = setTimeout(syncReveal, REVEAL_POLL_MS);
  } catch (e) {
    if (run !== revealRun) return;
    if (e instanceof TypeError) revealTimer = setTimeout(syncReveal, POLL_MS);   // the app isn't running: keep the map as it is
    else showReveal({}, t('reveal.error', { error: tMsg(e.message) }));
  }
}
async function setupBaseMaps() {
  let meta = null;
  try { meta = await getJSON('/assets/tiles/meta.json'); } catch {}
  state.tileStamp = meta ? (meta.built || meta.version || 1) : 1;
  // tiles drawn from the player's game files at setup; without them the map stays blank but markers still work
  for (const l of ['surface']) overlays[l] = gameTileLayer(l, meta);
  map.setMaxZoom(overlays.surface.maxZoom);
  state.mapSource = meta ? 'game' : 'none';
  // Icons taken from the player's own game files (build_icons.py); the app's own SVGs otherwise.
  try {
    const m = await getJSON('/assets/gameicons/meta.json');
    state.gameIcons = new Set(m.icons);
    state.iconStamp = m.built || 0;   // new URL after a rebuild, so the browser doesn't keep old cached icons
  } catch {}
  document.querySelectorAll('#layers img[data-icon]').forEach(img => { img.src = iconSrc(img.dataset.icon); });
}
const iconSrc = name => (state.gameIcons && state.gameIcons.has(name)
  ? `/assets/gameicons/${name}.png?v=${state.iconStamp}` : `/icons/${name}.svg`);
map.fitBounds(bounds);
map.setMaxBounds(L.latLngBounds(bounds).pad(0.2));
const markerLayer = L.layerGroup().addTo(map);
const questLayer = L.layerGroup().addTo(map);
const scaleIcons = () => {
  const z = map.getZoom(); // -1.5 (whole map) .. 5 (3 with tiles from an older version)
  const s = z <= -1 ? 0.5 : z <= 0 ? 0.65 : z <= 1 ? 0.85 : z <= 2 ? 1 : 1.15;
  map.getContainer().style.setProperty('--s', s);
  // which place names show (style.css: #map.lt<n> shows .place.t<n>)
  LABEL_ZOOM.forEach((from, i) => map.getContainer().classList.toggle('lt' + (i + 1), z >= from));
  declutterLabels();
};
// ---------- place names ----------
// Text on the map, like the game's own map: the big places from mid zoom, the rest as you zoom in (tier n shows from
// LABEL_ZOOM[n - 1] on). Locations by their kind (build_mapdata.place_kind), plus shrines, towers and Divine Beasts.
const LABEL_ZOOM = [-0.75, 0.5, 1.5, 2.5];
const LABEL_TIER = { Village: 1, Castle: 1, Hatago: 2, Labo: 2, CheckPoint: 2, StartPoint: 2, Spot: 3, Detail: 4 };
const LABEL_CATS = { divine_beast: 1, tower: 2, stable: 2, tech_lab: 2, shrine: 3, location: o => LABEL_TIER[o.kind] || 0 };
// The game map's names for regions, lakes, mountains and forests (build_mapdata.region_names), by the game's ShowLevel:
// [from, below] this map's zoom. The 8 regions only on the zoomed-out map, like the game; they win over other names
// there (rank 0), the rest give way to the place names (rank 5).
const REGION_ZOOM = { 1: [-Infinity, 0.5], 2: [-0.75, 1.5], 4: [0.5, Infinity], 8: [1.5, Infinity] };
const regionShown = (m, z) => z >= m._zoom[0] && z < m._zoom[1];
// Under the markers and never clickable: a click goes through to the marker (and the stacked-marker list) below.
map.createPane('labels').style.zIndex = 550;
const labelLayer = L.layerGroup().addTo(map);
let labelKey = null;
function renderLabels() {
  const on = !!state.data && !state.off.has(NAMES);
  const key = on ? `${state.mystery}|${state.progress ? `${state.progress.slot}:${state.progress.mtime}` : ''}` : 'off';
  if (key === labelKey) return;
  labelKey = key;
  labelLayer.clearLayers();
  if (!on) return;
  const done = state.progress ? state.progress.done : {};
  const found = (state.progress && state.progress.found) || {};
  for (const cat of CATS) {
    const tier = LABEL_CATS[cat.key];
    if (!tier) continue;
    const d = done[cat.key] || [], f = found[cat.key] || [];
    (state.data[cat.data] || []).forEach((o, i) => {
      const n = typeof tier === 'function' ? tier(o) : tier;
      // spoiler-free: a place not visited or found yet keeps its name to itself, like its ? marker
      if (!n || !o.display_name || (state.mystery && !d[i] && !f[i])) return;
      const m = L.marker(toLatLng(o.position), { pane: 'labels', interactive: false, keyboard: false,
        icon: L.divIcon({ className: `place t${n}`, html: `<span>${esc(tData(o.display_name))}</span>`, iconSize: [0, 0] }) });
      m._tier = n;
      labelLayer.addLayer(m);
    });
  }
  for (const r of state.data.region_names || []) {
    const m = L.marker(toLatLng(r.position), { pane: 'labels', interactive: false, keyboard: false,
      icon: L.divIcon({ className: `region r${r.level} k-${r.kind}`, html: `<span>${esc(r.name)}</span>`, iconSize: [0, 0] }) });
    m._zoom = REGION_ZOOM[r.level] || REGION_ZOOM[4];
    m._tier = r.level === 1 ? 0 : 5;
    labelLayer.addLayer(m);
  }
  declutterLabels();
}
// Places close together (Rito Village and its stable, Voo Lota Shrine by Warbler's Nest) would print their names on
// top of each other: at each zoom, a name that overlaps one of a bigger tier (or an earlier one of its own) is left out.
function declutterLabels() {
  const z = map.getZoom(), shown = [];
  labelLayer.eachLayer(m => {
    if (!m._icon) return;
    m._icon.classList.remove('hid');
    const on = m._zoom ? regionShown(m, z) : z >= LABEL_ZOOM[m._tier - 1];
    if (m._zoom) m._icon.classList.toggle('on', on);
    if (on) shown.push(m);
  });
  if (!shown.length) return;
  shown.sort((a, b) => a._tier - b._tier);
  const top = 11 * (parseFloat(map.getContainer().style.getPropertyValue('--s')) || 1) + 1;
  const boxes = shown.map(m => {   // all reads first, then all writes: one layout
    const sp = m._icon.firstChild, p = map.latLngToLayerPoint(m.getLatLng()), w = sp.offsetWidth / 2;
    if (m._zoom) return [p.x - w, p.y - sp.offsetHeight / 2, p.x + w, p.y + sp.offsetHeight / 2];   // centred on the spot
    return [p.x - w, p.y + top, p.x + w, p.y + top + sp.offsetHeight];
  });
  const kept = [];
  shown.forEach((m, i) => {
    const b = boxes[i];
    if (kept.some(k => b[0] < k[2] && b[2] > k[0] && b[1] < k[3] && b[3] > k[1])) m._icon.classList.add('hid');
    else kept.push(b);
  });
}
map.on('zoomend', scaleIcons);
scaleIcons();
const pathLayer = L.layerGroup().addTo(map);
// In spoiler-free mode all ? markers are shown or hidden together, under this key in state.off: one filter per
// category would tell which ? is a Korok and which a chest. The category filters then only apply to what's found.
const UNK = 'undiscovered';
// All map markers (icons and ? alike) are drawn on one canvas, not as HTML elements: with every category on, the
// thousands of markers as HTML made the map lag on every pan and zoom. Above the place names, under the quest and
// Link markers (still HTML, and few).
map.createPane('icons').style.zIndex = 560;
const markerRenderer = L.canvas({ padding: 0.3, pane: 'icons' });
const iconScale = () => parseFloat(map.getContainer().style.getPropertyValue('--s')) || 1;
const unkRadius = () => 10 * iconScale();
// the size markers grow to under the mouse or when lit up from a stacked-marker list
const HOVER = 1.35;
// icon pictures, loaded once; the canvas is redrawn when one arrives
const iconImgs = {};
let imgRedraw = 0;
function iconImg(name) {
  const src = iconSrc(name);
  let im = iconImgs[src];
  if (!im) {
    im = iconImgs[src] = new Image();
    im.onload = () => {
      if (!imgRedraw) imgRedraw = requestAnimationFrame(() => { imgRedraw = 0; if (markerRenderer._map) markerRenderer._redraw(); });
    };
    im.src = src;
  }
  return im;
}
// One marker on the canvas: the category's icon at its size times the zoom's scale, faded with a ✓ when done, a …
// when found; clicks and hovers within the icon (Leaflet's canvas hit test uses the radius, half the icon).
const IconMarker = L.CircleMarker.extend({
  options: { stroke: false, fill: false },
  initialize(latlng, options) {
    L.CircleMarker.prototype.initialize.call(this, latlng, { ...options, radius: options.size / 2 * iconScale() });
    this.on('mouseover', () => { this._hover = true; this.bringToFront(); this.redraw(); });
    this.on('mouseout', () => { this._hover = false; this.redraw(); });
  },
  // room for the hover size and the badge, so the canvas clears and redraws all of it
  _updateBounds() {
    const r = this._radius * HOVER + 8;
    this._pxBounds = new L.Bounds(this._point.subtract([r, r]), this._point.add([r, r]));
  },
  _updatePath() {
    const rd = this._renderer;
    if (!rd._drawing || this._empty()) return;
    const ctx = rd._ctx, p = this._point, o = this.options;
    const big = this._hover || this._lit;
    const s = this._radius * 2 * (big ? HOVER : 1);
    const im = iconImg(o.icon);
    if (this._lit) {
      ctx.beginPath();
      ctx.arc(p.x, p.y, s / 2 + 3, 0, 2 * Math.PI);
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    if (im.complete && im.naturalWidth) {
      ctx.globalAlpha = o.done ? 0.5 : 1;
      ctx.drawImage(im, p.x - s / 2, p.y - s / 2, s, s);
      ctx.globalAlpha = 1;
    }
    if (o.done || o.found) {
      const br = 6, c = p.add([s / 2 - 2, s / 2 - 2]);
      ctx.beginPath();
      ctx.arc(c.x, c.y, br, 0, 2 * Math.PI);
      ctx.fillStyle = o.done ? DONE_COLOR : '#6fd3c2';
      ctx.fill();
      ctx.fillStyle = '#0b1a0b';
      ctx.font = `700 ${o.done ? 9 : 10}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(o.done ? '✓' : '…', c.x, o.done ? c.y + 0.5 : c.y - 2);
    }
  },
});
const DONE_COLOR = getComputedStyle(document.documentElement).getPropertyValue('--done').trim() || '#7ccf7a';
const iconMarker = (cat, latlng, done, found) => new IconMarker(latlng, { renderer: markerRenderer, icon: cat.icon,
  size: cat.size || 24, done, found });
// icons and ? markers follow the zoom's scale (scaleIcons sets --s on zoomend, before this): set the sizes, then one redraw
map.on('zoomend', () => {
  const s = iconScale(), r = unkRadius();
  markerLayer.eachLayer(m => {
    m._radius = m.options.radius = m instanceof IconMarker ? m.options.size / 2 * s : r;
    if (m._map) m._project();
  });
  if (markerRenderer._map) markerRenderer._redraw();
});
const UnkMarker = L.CircleMarker.extend({
  _updatePath() {
    const r = this._renderer;
    r._updateCircle(this);
    if (!r._drawing || this._empty()) return;
    const ctx = r._ctx, p = this._point;
    ctx.fillStyle = '#f1ead6';
    ctx.font = `800 ${Math.round(this._radius * 1.25)}px system-ui, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('?', p.x, p.y + 1);
  },
});
const unkMarker = latlng => new UnkMarker(latlng, { renderer: markerRenderer, radius: unkRadius(), color: '#c9c2ae', weight: 1.5,
  fillColor: '#3a3f46', fillOpacity: 1 });
const unkRows = o => `<div class="row">${esc(t('mystery.pop'))}</div>
  <div class="row">x ${Math.round(o.position.x)} · y ${Math.round(o.position.y)} · z ${Math.round(o.position.z)}</div>`;

// one of a kind, for names of markers without one of their own (Korok seed: Lift the rock, ...)
const SINGULAR = Object.fromEntries(['korok', 'hinox', 'talus', 'molduga', 'lynel', 'armor_chest', 'treasure_chest', 'memory', 'zora_monument']
  .map(k => [k, t('one.' + k)]));
// what "done" means, per layer (default: Done / Not yet)
const DONE_WORDS = Object.fromEntries(['korok', 'tower', 'divine_beast', 'location', 'great_fairy', 'hinox', 'talus', 'molduga',
  'armor_chest', 'treasure_chest', 'memory', 'zora_monument'].map(k => [k, [t(`done.${k}.yes`), t(`done.${k}.no`)]]));
DONE_WORDS.tech_lab = DONE_WORDS.stable = DONE_WORDS.location;
function objName(cat, o) {
  if (o.drop) return SINGULAR[cat.key] || cat.label;   // chests: named by what's inside, in the popup
  // memories and monuments: numbered in the game's order (the album's, the monuments' own)
  if (o.number) return t('name.numbered', { n: o.number, name: o.display_name || SINGULAR[cat.key] || cat.label });
  if (o.display_name) return tData(o.display_name);
  const one = SINGULAR[cat.key] || cat.label;
  return o.type ? t('name.typed', { name: one, type: tData(o.type) }) : one;
}

// Enemies and chests only Master Mode has (build_mapdata: hard) show and count when the server says so for this save:
// Settings -> Master Mode, which follows the save's own mode unless switched on or off.
const inThisGame = o => !o.hard || !!(state.progress && state.progress.master_items);

// what tells a marker apart from another of its kind in the same spot: a chest's contents, else its height
const stackNote = o => o.drop ? o.display_name || o.drop : t('stack.height', { h: Math.round(o.position.y) });

function popupRows(cat, o, done, found) {
  const p = o.position;
  const [yes, no] = DONE_WORDS[cat.key] || [t('done.yes'), t('done.no')];
  const status = cat.service ? '' : cat.track === false
    ? `<div class="row">${esc(t(cat.note || 'pop.lynel'))}</div>`
    : `<div class="row">${esc(t('pop.status'))} <span class="st ${done ? 'yes' : found ? 'found' : 'no'}">${esc(done ? yes : found ? t('pop.found') : no)}</span></div>`;
  let extra = o.drop ? `<div class="row">${esc(t('pop.contains', { item: o.display_name || o.drop }))}</div>`
    : o.subtitle ? `<div class="row"><i>${esc(o.subtitle)}</i></div>` : '';
  // a Captured Memory: its photo from the Sheikah Slate album (copied from the game files at setup)
  if (o.photo) extra += `<img class="pop-photo" src="/assets/memories/${encodeURIComponent(o.photo)}?v=${(state.data.meta || {}).built || 0}" alt="" loading="lazy">`
    + (o.place ? `<div class="row">${esc(t('pop.photo', { place: o.place }))}</div>` : '');
  // how to get at it, from the game files (build_mapdata.chest_hint, ShrineSeals): only while it's still to do
  if (o.hint && !done) extra += `<div class="row hint">${esc(t('hint.chest.' + o.hint))}</div>`;
  if (o.seal && !done) extra += `<div class="row hint">${esc(t('hint.shrine.' + o.seal, { quest: o.seal_quest || '' }))}</div>`;
  if (o.hard) extra += `<div class="row">${esc(t('pop.master'))}</div>`;
  if (o.necklace) extra += `<div class="row">${esc(t('pop.necklace', { items: o.necklace.join(t('list.sep')) }))}</div>`;
  // a dragon: the spring or lake it rises from, the parts it drops, and a tip
  if (o.drops) extra += (o.place ? `<div class="row">${esc(t('pop.dragonRises', { place: o.place }))}</div>` : '')
    + (o.drops.length ? `<div class="row">${esc(t('pop.dragonDrops', { items: o.drops.join(t('list.sep')) }))}</div>` : '')
    + `<div class="row hint">${esc(t('hint.dragon'))}</div>`;
  return `<div class="row">${esc(cat.label)}</div>${extra}
    ${status}
    <div class="row">x ${Math.round(p.x)} · y ${Math.round(p.y)} · z ${Math.round(p.z)}</div>`;
}

// ---------- stacked markers ----------
// Markers that sit on top of each other (a chest on a Korok's rock, a side quest next to a shrine) can't all be
// clicked. So a click looks for every marker drawn near the clicked one: one alone opens its own popup, several open
// one list, a row per marker that expands to that marker's details. Each marker carries what the list needs in _st:
// { icon: html, name, st: 'yes' | 'found' | 'no' | '' (status dot), body: () => html (details), pop?: () => html,
//   kind?: what it is (Treasure chest), note?: what sets it apart from others of its kind (Bomb Arrow x5),
//   at?: {x, y, z} where it is in the game (else worked out from the marker, without a height),
//   start?: {x, y, z} where its puzzle starts (a Korok race or flower trail) }.
const stackLayers = () => [markerLayer, questLayer, outfitLayer, mineLayer];
function stackable(m, st) {
  if (!st.at) { const g = fromLatLng(m.getLatLng()); st.at = { x: g.x, y: null, z: g.z }; }
  m._st = st;
  return m.on('click', stackClick);
}
function popAnchor(m) {
  if (m instanceof L.CircleMarker) return L.point(0, -m.getRadius());
  const o = m.options.icon.options;
  return L.point(o.popupAnchor && (o.popupAnchor[0] || o.popupAnchor[1]) ? o.popupAnchor : [0, -(o.iconSize ? o.iconSize[1] / 2 : 11)]);
}
const openAt = (m, content, opts) =>
  L.popup({ offset: L.point(0, 7).add(popAnchor(m)), ...opts }).setLatLng(m.getLatLng()).setContent(content).openOn(map);
function stackClick(e) {
  const m = e.target;
  const c = map.latLngToContainerPoint(m.getLatLng());
  const r = 16 * (parseFloat(map.getContainer().style.getPropertyValue('--s')) || 1);
  const hits = [];
  for (const g of stackLayers()) g.eachLayer(o => {
    if (!o._st) return;
    const d = map.latLngToContainerPoint(o.getLatLng()).distanceTo(c);
    if (d <= r) hits.push([o === m ? -1 : d, o]);
  });
  if (hits.length < 2) return openAt(m, m._st.pop ? m._st.pop() + placeActions(m._st) : `<div class="pop"><h3>${esc(m._st.name)}</h3>${m._st.body()}${placeActions(m._st)}</div>`);
  hits.sort((a, b) => a[0] - b[0]);
  openAt(m, stackList(hits.map(h => h[1])), { maxHeight: 360, minWidth: 220, className: 'stack-popup' });
}
// Hover a row (or open it) and its marker lights up on the map, so it's clear which icon the row is.
let stackLit = null;
function lightMarker(m) {
  if (stackLit === m) return;
  if (stackLit) {
    if (stackLit instanceof IconMarker) { stackLit._lit = false; stackLit.redraw(); }
    else if (stackLit instanceof L.CircleMarker) stackLit.setStyle({ color: '#c9c2ae', weight: 1.5 });
    else { stackLit.setZIndexOffset(stackLit._stZ || 0); stackLit._icon && stackLit._icon.classList.remove('stack-hl'); }
  }
  stackLit = m;
  if (!m) return;
  if (m instanceof IconMarker) { m._lit = true; m.bringToFront(); m.redraw(); }
  else if (m instanceof L.CircleMarker) { m.setStyle({ color: '#fff', weight: 3 }); m.bringToFront(); }
  else { m._stZ = m.options.zIndexOffset; m.setZIndexOffset(20000); m._icon && m._icon.classList.add('stack-hl'); }
}
map.on('popupclose', () => lightMarker(null));
// Rows that would read the same (two chests, two Koroks of one puzzle type) get a word after the name: the kind
// when the look-alikes are different kinds of thing, else the note (a chest's contents, a Korok's height), else a
// number. Rows with a name of their own get nothing.
function stackQualifiers(ms) {
  const out = ms.map(() => '');
  const groups = {};
  ms.forEach((m, i) => (groups[m._st.name] = groups[m._st.name] || []).push(i));
  for (const g of Object.values(groups)) {
    if (g.length < 2) continue;
    const kinds = new Set(g.map(i => ms[i]._st.kind || ''));
    for (const i of g) out[i] = (kinds.size > 1 ? ms[i]._st.kind : ms[i]._st.note) || '';
    const seen = {};
    for (const i of g) seen[out[i]] = (seen[out[i]] || 0) + 1;
    const n = {};
    for (const i of g) if (seen[out[i]] > 1) { n[out[i]] = (n[out[i]] || 0) + 1; out[i] = `${out[i]} #${n[out[i]]}`.trim(); }
  }
  return out;
}
function stackList(ms) {
  const el = document.createElement('div');
  const qual = stackQualifiers(ms);
  el.className = 'pop stack';
  el.innerHTML = `<h3>${esc(t('stack.title', { n: ms.length }))}</h3>` + ms.map((m, i) => `<details data-i="${i}">
    <summary><span class="si">${m._st.icon}</span><span class="nm">${esc(m._st.name)}${qual[i] ? ` <span class="nq">· ${esc(qual[i])}</span>` : ''}</span>${m._st.st ? `<i class="sd ${m._st.st}"></i>` : ''}</summary>
    <div class="sb"></div></details>`).join('');
  const rows = [...el.querySelectorAll('details')];
  const openRow = () => rows.find(d => d.open);
  rows.forEach(d => {
    const m = ms[d.dataset.i];
    d.addEventListener('toggle', () => {
      if (!d.open) { if (!openRow()) lightMarker(null); return; }
      d.querySelector('.sb').innerHTML = m._st.body() + placeActions(m._st);
      rows.forEach(o => o !== d && (o.open = false));   // one open at a time
      lightMarker(m);
    });
    d.querySelector('summary').addEventListener('mouseenter', () => lightMarker(m));
  });
  el.addEventListener('mouseleave', () => { const o = openRow(); lightMarker(o ? ms[o.dataset.i] : null); });
  return el;
}

// ---------- render ----------
function render() {
  markerLayer.clearLayers();
  pathLayer.clearLayers();
  if (!state.data) return;
  const q = state.tab === 'map' ? state.search.trim().toLowerCase() : '';
  const done = state.progress ? state.progress.done : {};
  const foundAll = (state.progress && state.progress.found) || {};
  const unkOff = state.off.has(UNK);
  const ms = [];
  for (const cat of CATS) {
    const catOff = state.off.has(cat.key);
    if (catOff && (!state.mystery || unkOff)) continue;
    const list = state.data[cat.data] || [];
    const flags = done[cat.key] || [];
    const found = foundAll[cat.key] || [];
    // the 13th memory is the one the twelve lead to: shown once they're all recalled, like in the game
    const twelve = cat.key === 'memory' && list.every((o, i) => o.last || flags[i]);
    list.forEach((o, i) => {
      if (!inThisGame(o)) return;
      if (o.last && !twelve && !flags[i]) return;
      const isDone = !!flags[i];
      const isFound = !isDone && !!found[i];
      const hidden = state.mystery && !cat.service && !isDone && !isFound;
      if (hidden ? unkOff : catOff) return;
      if (state.mode === 'missing' && isDone) return;
      if (state.mode === 'done' && !isDone) return;
      if (layerOf(o.position.y) !== state.layer) return;
      // a ? never matches a search: typing "Korok" would show which ones are Koroks
      if (q && (hidden || !`${objName(cat, o)} ${o.display_name || ''}`.toLowerCase().includes(q))) return;
      const m = hidden ? unkMarker(toLatLng(o.position)) : iconMarker(cat, toLatLng(o.position), isDone, isFound);
      stackable(m, hidden
        ? { icon: '<b class="unk">?</b>', name: t('mystery.label'), st: '', body: () => unkRows(o), at: o.position }
        : { icon: `<img src="${iconSrc(cat.icon)}" alt="">`, name: objName(cat, o), st: cat.track === false ? '' : isDone ? 'yes' : isFound ? 'found' : 'no',
            body: () => popupRows(cat, o, isDone, isFound), kind: SINGULAR[cat.key] || cat.label, note: stackNote(o),
            at: o.position, start: o.path && (o.path.start || (o.path.flowers && o.path.flowers[0].position)),
            // a memory's photo needs the wider popup
            pop: o.photo ? () => `<div class="pop wide"><h3>${esc(objName(cat, o))}</h3>${popupRows(cat, o, isDone, isFound)}</div>` : undefined });
      ms.push(m);
      // a Korok's puzzle: the flowers to follow, a race from its start, or the loop a moving light flies
      const path = o.path && (o.path.flowers ? o.path.flowers.map(f => f.position) : o.path.loop || (o.path.start && [o.path.start, o.path.end]));
      // a dragon's routes, in its own colour
      if (o.route && !hidden) for (const r of o.route)
        pathLayer.addLayer(L.polyline(r.map(([x, z]) => toLatLng({ x, z })), { color: DRAGON_COLOR[o.kind] || '#9fd3b4', weight: 2, opacity: 0.7, dashArray: '6 6', interactive: false }));
      if (path && !isDone && !hidden) {
        pathLayer.addLayer(L.polyline(path.map(toLatLng), { color: o.path.loop ? '#f3e39a' : cat.key === 'carry_korok' ? '#e3c27a' : '#6fd3c2', weight: 2, opacity: 0.8, dashArray: '4 4', interactive: false }));
        if (o.path.flowers) for (const f of path) pathLayer.addLayer(L.circleMarker(toLatLng(f), { radius: 2.5, color: '#f5a3d0', weight: 1, fillOpacity: 1, interactive: false }));
      }
    });
  }
  // drawn north to south, so a marker further down the map is on top, as HTML markers were
  ms.sort((a, b) => b.getLatLng().lat - a.getLatLng().lat).forEach(m => markerLayer.addLayer(m));
  renderMine();
  renderLabels();
  renderPlayer();
}

// Link's position: live from a running Savage Wind when its control port answers (/api/live, see pollLive), else
// where the game last saved (PlayerStatus.SavePos).
const playerLayer = L.layerGroup().addTo(map);
let playerMarker = null, playerMarkerKey = '';
const playerPos = () => state.live || (state.progress && state.progress.player) || null;
function playerPopup(p) {
  const when = !state.live && state.progress && state.progress.mtime ? new Date(state.progress.mtime * 1000).toLocaleString(LOCALE) : '';
  return `<div class="pop"><h3>${esc(t('link'))}</h3><div class="row">${esc(t(state.live ? 'player.whereLive' : 'player.where'))}</div>
    ${when ? `<div class="row">${esc(t('player.saved', { when }))}</div>` : ''}<div class="row">x ${Math.round(p.x)} · y ${Math.round(p.y)} · z ${Math.round(p.z)}</div></div>`;
}
function renderPlayer() {
  const p = playerPos();
  $('#find-link').hidden = !p;
  const key = p && layerOf(p.y) === state.layer ? (state.live ? 'live' : 'saved') : '';
  if (!state.live) setFollow(false);
  renderTarget();
  if (key && key === playerMarkerKey && playerMarker) {   // same marker: just move it (live updates, 4 a second)
    playerMarker.setLatLng(toLatLng(p));
    playerMarker.setPopupContent(playerPopup(p));
    turnPlayer(p);
    if (state.follow) map.panTo(toLatLng(p), { animate: true, duration: 0.25, easeLinearity: 1, noMoveStart: true });
    return;
  }
  playerLayer.clearLayers();
  playerMarker = null;
  playerMarkerKey = key;
  if (!key) return;
  const s = 30;
  playerMarker = L.marker(toLatLng(p), {
    icon: L.divIcon({ className: 'mk player' + (state.live ? ' live' : ''), html: `<img src="${iconSrc('player')}" alt="">`,
      iconSize: [s, s], iconAnchor: [s / 2, s / 2], popupAnchor: [0, -s / 2] }),
    zIndexOffset: 10000, keyboard: false,
  });
  playerMarker.bindPopup(playerPopup(p));
  playerLayer.addLayer(playerMarker);
  playerTurn = null;
  turnPlayer(p);
}
// The arrow points up (north) in the icon. Live, it turns the way the camera looks (heading: degrees clockwise from
// north, from the yaw of Savage Wind's `pos`), which while playing is the way Link goes. The angle is kept unwrapped
// so the short glide between updates never spins the long way round (359 -> 1 turns by 2 degrees). A save has no
// facing: the arrow then points north.
let playerTurn = null;
function turnPlayer(p) {
  const img = playerMarker && playerMarker.getElement() && playerMarker.getElement().querySelector('img');
  if (!img) return;
  if (typeof p.heading !== 'number') { img.style.transform = ''; playerTurn = null; return; }
  if (playerTurn === null) playerTurn = p.heading;
  else playerTurn += ((p.heading - playerTurn) % 360 + 540) % 360 - 180;
  img.style.transform = `rotate(${playerTurn}deg)`;
}

// ---------- Target (from Hyrule Compass): pick any place (a popup's "Set as target", or a right-click on the map)
// and a dashed line from Link plus an arrow at the top (also over the game in the mini map) show the way and how far.
// While the game is live the arrow turns with the camera, so straight up is straight ahead; from a save it points on
// the map (north up). Reached while live (within TARGET_REACHED m): gone, with a note.
const TARGET_REACHED = 15;
const TARGET_DY_SHOWN = 15;   // a height difference smaller than this isn't shown
const targetLayer = L.layerGroup().addTo(map);
state.target = store.get('target', null);
function setTarget(tg) {
  state.target = tg;
  store.set('target', tg);
  map.closePopup();
  renderTarget();
}
const fmtDist = d => d >= 1000 ? t('unit.km', { n: fmtNum(d / 1000, 1) }) : t('unit.m', { n: Math.round(d) });
function renderTarget() {
  targetLayer.clearLayers();
  const hud = $('#target-hud'), tg = state.target;
  if (!hud) return;
  hud.hidden = !tg;
  if (!tg) return;
  targetLayer.addLayer(L.marker(toLatLng(tg), { icon: L.divIcon({ className: 'tgt', html: '<i></i>', iconSize: [34, 34] }),
    zIndexOffset: 9000, keyboard: false, interactive: false }));
  $('#target-name').textContent = tg.name || t('target.spot');
  const p = playerPos();
  if (!p) { $('#target-dist').textContent = $('#target-dy').textContent = ''; $('#target-arrow').style.transform = ''; return; }
  if (layerOf(p.y) === state.layer)
    targetLayer.addLayer(L.polyline([toLatLng(p), toLatLng(tg)], { color: '#ffd23f', weight: 3, opacity: 0.9, dashArray: '8 7', interactive: false }));
  const dx = tg.x - p.x, dz = tg.z - p.z, d = Math.hypot(dx, dz);
  if (state.live && d < TARGET_REACHED) { toast(t('target.arrived', { name: tg.name || t('target.spot') })); setTarget(null); return; }
  const bearing = Math.atan2(dx, -dz) * 180 / Math.PI;   // clockwise from north (-z), like heading
  const live = !!state.live && typeof p.heading === 'number';
  $('#target-arrow').style.transform = `rotate(${live ? bearing - p.heading : bearing}deg)`;
  $('#target-dist').textContent = fmtDist(d);
  const dy = tg.y != null && p.y != null ? Math.round(tg.y - p.y) : 0;
  $('#target-dy').textContent = Math.abs(dy) >= TARGET_DY_SHOWN ? `${dy > 0 ? '▲' : '▼'} ${t('unit.m', { n: Math.abs(dy) })}` : '';
  hud.title = t(live ? 'target.hudLive' : 'target.hudMap');
}

// ---------- Teleport (from ali-ee's fork): with the game live on this PC, a popup's "Teleport here" (and "Teleport
// to the start" for a Korok race or flower trail) asks the server to send Savage Wind's `goto`. The buttons show only
// while the game answers live (body.game-live) and never on other devices (the server refuses them anyway).
async function teleport(at) {
  if (!state.live) { toast(t('tp.notLive')); return; }
  try {
    const r = await post('/api/teleport', { x: at.x, y: at.y, z: at.z });
    if (r.ok) { map.closePopup(); toast(t('tp.going')); if (!state.follow) setFollow(true); }
    else toast(r.error === 'not_running' ? t('tp.notLive') : r.error === 'unreadable' ? t('live.status.unreadable') : t('tp.failed', { error: r.error || '' }));
  } catch { toast(t('tp.notLive')); }
}
// The buttons under a place's details. What they point at is kept in popActs under a number, so no position or name
// has to go through the HTML; only the last few hundred are kept (a popup's content is made when it opens).
const TGT_SVG = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><circle cx="8" cy="8" r="5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 0v4M8 12v4M0 8h4M12 8h4" stroke="currentColor" stroke-width="1.6"/></svg>';
const popActs = new Map();
let popActsN = 0;
function placeActions(st) {
  const i = ++popActsN;
  popActs.set(i, st);
  if (popActs.size > 300) popActs.delete(popActs.keys().next().value);
  const tp = st.at && st.at.y != null && !REMOTE;
  return `<div class="acts" data-a="${i}"><button type="button" class="tgt-btn">${TGT_SVG}${esc(t('target.set'))}</button>`
    + (tp ? `<button type="button" class="tp" data-tp="at" title="${esc(t('tp.warn'))}">${esc(t('tp.here'))}</button>` : '')
    + (tp && st.start ? `<button type="button" class="tp" data-tp="start" title="${esc(t('tp.warn'))}">${esc(t('tp.start'))}</button>` : '') + '</div>';
}
document.addEventListener('click', e => {
  const b = e.target.closest('.acts button');
  if (!b) return;
  const st = popActs.get(+b.closest('.acts').dataset.a);
  if (!st) return;
  e.stopPropagation();
  if (b.classList.contains('tgt-btn')) setTarget({ x: st.at.x, y: st.at.y, z: st.at.z, name: st.name });
  else teleport(b.dataset.tp === 'start' ? st.start : st.at);
});
$('#target-clear').onclick = () => setTarget(null);
renderTarget();

// ---------- My markers (#11): spots the player marks themselves, with a color, an icon, a title and a note. Kept
// by the app (usermarkers.py, /api/markers) in markers.json; the page sends the whole list after each change.
// Right-click the map to add one; its popup edits or deletes it. Shown on phones, but only changed on this PC.
// Their own switch in the legend (state.mineOff), apart from the other filters, Show all / Hide all and
// spoiler-free mode: they're the player's own notes.
const MARKER_COLORS = { red: '#e05a4f', orange: '#ef9a3c', yellow: '#e8cf4a', green: '#5fbf5a', blue: '#4f9be0',
  purple: '#a874e6', white: '#e8e4d8' };
const MARKER_DARK = new Set(['yellow', 'white']);   // a dark glyph on these
const ring = (cx, cy, r) => `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0z`;
// Glyphs drawn for this app in a 32 x 32 box (filled paths); the question mark is a character.
const MARKER_ICONS = {
  star: 'M16 5l3.4 7 7.6 1.1-5.5 5.4 1.3 7.6L16 22.5l-6.8 3.6 1.3-7.6L5 13.1l7.6-1.1z',
  mushroom: 'M5 17C5 10.5 10 6 16 6s11 4.5 11 11z M13 18.5h6v5.5a3 3 0 0 1-6 0z',
  plant: 'M15 15h2v12h-2z M16 17C10 17 6.5 13 6.5 7.5c6 0 9.5 3.5 9.5 9.5z M16 14c0-5 3.5-8.5 9.5-8.5 0 5-3.5 8.5-9.5 8.5z',
  animal: ring(9, 14.5, 2.6) + ring(13, 9.5, 2.6) + ring(19, 9.5, 2.6) + ring(23, 14.5, 2.6)
    + ' M16 16c-4 0-8 4-8 7.5 0 2 1.5 3.5 3.5 3.5 1.8 0 3-1 4.5-1s2.7 1 4.5 1c2 0 3.5-1.5 3.5-3.5 0-3.5-4-7.5-8-7.5z',
  ore: 'M10 7h12l5 6-11 14L5 13z',
  chest: 'M6 14.5h20V25a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1z M6 13a10 6.5 0 0 1 20 0z',
  weapon: 'M24 5h3v3L15.5 19.5l-3-3z M8 15l9 9-1.5 1.5-9-9z M11 20l1.5 1.5L7 27l-1.5-1.5z',
  question: null,
};
const MINE_SIZE = 24;
const glyphPaths = {};
const glyphPath = icon => glyphPaths[icon] || (glyphPaths[icon] = new Path2D(MARKER_ICONS[icon]));
// the same badge as HTML (legend, stacked lists, the editor's icon buttons)
function mineBadge(color, icon, size = 22) {
  const fill = MARKER_COLORS[color] || MARKER_COLORS.red, ink = MARKER_DARK.has(color) ? '#1b1b1b' : '#fff';
  const glyph = MARKER_ICONS[icon]
    ? `<path d="${MARKER_ICONS[icon]}" fill="${ink}" transform="translate(4.8 4.8) scale(.7)"/>`
    : `<text x="16" y="17" text-anchor="middle" dominant-baseline="central" font-size="19" font-weight="800" fill="${ink}" font-family="system-ui, sans-serif">?</text>`;
  return `<svg class="mine-badge" viewBox="0 0 32 32" width="${size}" height="${size}" aria-hidden="true"><circle cx="16" cy="16" r="14.5" fill="${fill}" stroke="#141414" stroke-width="1.5"/>${glyph}</svg>`;
}
const MineMarker = L.CircleMarker.extend({
  options: { stroke: false, fill: false },
  initialize(latlng, options) {
    L.CircleMarker.prototype.initialize.call(this, latlng, { ...options, radius: MINE_SIZE / 2 * iconScale() });
    this.on('mouseover', () => { this._hover = true; this.bringToFront(); this.redraw(); });
    this.on('mouseout', () => { this._hover = false; this.redraw(); });
  },
  _updateBounds: IconMarker.prototype._updateBounds,
  _updatePath() {
    const rd = this._renderer;
    if (!rd._drawing || this._empty()) return;
    const ctx = rd._ctx, p = this._point, mk = this.options.mine;
    const s = this._radius * 2 * (this._hover || this._lit ? HOVER : 1), r = s / 2;
    const ink = MARKER_DARK.has(mk.color) ? '#1b1b1b' : '#fff';
    ctx.beginPath();
    ctx.arc(p.x, p.y, r - 1, 0, 2 * Math.PI);
    ctx.fillStyle = MARKER_COLORS[mk.color] || MARKER_COLORS.red;
    ctx.fill();
    ctx.lineWidth = this._lit ? 3 : 1.5;
    ctx.strokeStyle = this._lit ? '#fff' : '#141414';
    ctx.stroke();
    ctx.fillStyle = ink;
    if (MARKER_ICONS[mk.icon]) {
      ctx.save();
      ctx.translate(p.x - r * 0.7, p.y - r * 0.7);
      ctx.scale(s * 0.7 / 32, s * 0.7 / 32);
      ctx.fill(glyphPath(mk.icon));
      ctx.restore();
    } else {
      ctx.font = `800 ${Math.round(s * 0.6)}px system-ui, sans-serif`;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('?', p.x, p.y + 1);
    }
  },
});
const mineLayer = L.layerGroup().addTo(map);
map.on('zoomend', () => {
  const r = MINE_SIZE / 2 * iconScale();
  mineLayer.eachLayer(m => { m._radius = m.options.radius = r; if (m._map) m._project(); });
});
state.mine = [];
state.mineOff = store.get('mineOff', false);
const mineName = mk => mk.title || t('mine.untitled');
const mineAt = mk => ({ x: mk.x, y: mk.y, z: mk.z });
function mineRows(mk) {
  return `${mk.note ? `<div class="row mine-note">${esc(mk.note)}</div>` : ''}
    <div class="row">x ${Math.round(mk.x)}${mk.y != null ? ` · y ${Math.round(mk.y)}` : ''} · z ${Math.round(mk.z)}</div>
    ${!MINE_EDIT ? '' : `<div class="acts mine-acts" data-id="${esc(mk.id)}"><button type="button" class="mine-edit">${esc(t('mine.edit'))}</button>
      <button type="button" class="mine-del">${esc(t('mine.delete'))}</button></div>`}`;
}
function renderMine() {
  mineLayer.clearLayers();
  if (state.mineOff) return;
  const q = state.tab === 'map' ? state.search.trim().toLowerCase() : '';
  for (const mk of state.mine) {
    if (q && !`${mk.title} ${mk.note}`.toLowerCase().includes(q)) continue;
    const m = new MineMarker(toLatLng(mk), { renderer: markerRenderer, mine: mk });
    if (mk.title) m.bindTooltip(esc(mk.title), { direction: 'top', offset: [0, -MINE_SIZE / 2], className: 'mine-tip' });
    stackable(m, { icon: mineBadge(mk.color, mk.icon), name: mineName(mk), st: '', kind: t('mine.kind'), at: mineAt(mk),
      body: () => mineRows(mk) });
    mineLayer.addLayer(m);
  }
}
async function saveMine(list) {
  try {
    const r = await post('/api/markers', { markers: list });
    state.mine = r.markers;
  } catch (e) {
    toast(t('mine.saveFailed', { error: tMsg(e.message) }));
  }
  renderMine();
  renderLegend();
}
const newMineId = () => `m${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
// The editor, in a popup where the marker is (or will be): title, note, color, icon. A new marker is only kept on Save.
function editMine(mk) {
  const isNew = !state.mine.some(o => o.id === mk.id);
  const draft = { ...mk };
  const el = document.createElement('form');
  el.className = 'pop mine-form';
  el.innerHTML = `<h3>${esc(t(isNew ? 'mine.add' : 'mine.edit'))}</h3>
    <input name="title" maxlength="80" placeholder="${esc(t('mine.title'))}" value="${esc(draft.title)}" autocomplete="off">
    <textarea name="note" maxlength="500" rows="3" placeholder="${esc(t('mine.note'))}">${esc(draft.note)}</textarea>
    <div class="mine-pick colors" role="radiogroup" aria-label="${esc(t('mine.color'))}">${Object.keys(MARKER_COLORS).map(c =>
      `<button type="button" data-color="${c}" title="${esc(t('mine.color.' + c))}" style="--c:${MARKER_COLORS[c]}"></button>`).join('')}</div>
    <div class="mine-pick icons" role="radiogroup" aria-label="${esc(t('mine.icon'))}">${Object.keys(MARKER_ICONS).map(i =>
      `<button type="button" data-icon="${i}" title="${esc(t('mine.icon.' + i))}"></button>`).join('')}</div>
    <div class="acts"><button type="submit" class="mine-save">${esc(t('mine.save'))}</button>
      <button type="button" class="mine-cancel">${esc(t('mine.cancel'))}</button></div>`;
  // (the icons are drawn again only for a new color: a button whose content is replaced while it's being clicked
  // is no longer in the popup, and Leaflet then takes the click for one on the map and closes the popup)
  const paint = recolor => {
    el.querySelectorAll('[data-color]').forEach(b => b.classList.toggle('on', b.dataset.color === draft.color));
    el.querySelectorAll('[data-icon]').forEach(b => {
      b.classList.toggle('on', b.dataset.icon === draft.icon);
      if (recolor) b.innerHTML = mineBadge(draft.color, b.dataset.icon, 24);
    });
  };
  el.querySelectorAll('[data-color]').forEach(b => b.onclick = () => { draft.color = b.dataset.color; paint(true); });
  el.querySelectorAll('[data-icon]').forEach(b => b.onclick = () => { draft.icon = b.dataset.icon; paint(false); });
  el.querySelector('.mine-cancel').onclick = () => map.closePopup();
  el.onsubmit = e => {
    e.preventDefault();
    draft.title = el.elements.title.value.trim();
    draft.note = el.elements.note.value.trim();
    map.closePopup();
    saveMine(isNew ? [...state.mine, draft] : state.mine.map(o => o.id === draft.id ? draft : o));
  };
  paint(true);
  L.popup({ minWidth: 250, className: 'mine-popup', autoPanPadding: [20, 20] }).setLatLng(toLatLng(mk)).setContent(el).openOn(map);
  setTimeout(() => el.elements.title.focus(), 50);
}
document.addEventListener('click', e => {
  const b = e.target.closest('.mine-acts button');
  if (!b) return;
  const mk = state.mine.find(o => o.id === b.closest('.mine-acts').dataset.id);
  if (!mk) return;
  e.stopPropagation();
  if (b.classList.contains('mine-edit')) editMine(mk);
  else if (confirm(t('mine.deleteConfirm', { name: mineName(mk) }))) { map.closePopup(); saveMine(state.mine.filter(o => o !== mk)); }
});
async function loadMine() {
  if (REMOTE) { try { MINE_EDIT = !!(await getJSON('/api/ping')).markers; } catch { MINE_EDIT = false; } }
  try { state.mine = (await getJSON('/api/markers')).markers || []; } catch { state.mine = []; }
  renderMine();
}
// Add a marker (the legend's button): the next click on the map places it, for a trackpad, touch screen or anyone
// who doesn't think of right-clicking. Esc or the button again cancels.
let placingMine = false;
function setPlacing(on) {
  placingMine = on;
  map.getContainer().classList.toggle('placing', on);
  renderLegend();
}
map.on('click', e => {
  if (!placingMine) return;
  setPlacing(false);
  const g = fromLatLng(e.latlng);
  editMine({ id: newMineId(), x: g.x, y: null, z: g.z, color: 'red', icon: 'star', title: '', note: '' });
});
document.addEventListener('keydown', e => { if (e.key === 'Escape' && placingMine) setPlacing(false); });
// Right-click anywhere: a small menu there, to set a target (as before) or add a marker. A phone only reads, so
// there it sets the target straight away.
map.on('contextmenu', e => {
  const g = fromLatLng(e.latlng);
  const target = () => setTarget({ x: g.x, y: null, z: g.z, name: t('target.spot') });
  if (!MINE_EDIT) { target(); return; }
  const el = document.createElement('div');
  el.className = 'pop acts ctx';
  el.innerHTML = `<button type="button" class="tgt-btn">${TGT_SVG}${esc(t('target.set'))}</button>
    <button type="button" class="mine-new">${mineBadge('red', 'star', 14)}${esc(t('mine.add'))}</button>`;
  el.querySelector('.tgt-btn').onclick = target;
  el.querySelector('.mine-new').onclick = () =>
    editMine({ id: newMineId(), x: g.x, y: null, z: g.z, color: 'red', icon: 'star', title: '', note: '' });
  L.popup({ className: 'ctx-popup', closeButton: false }).setLatLng(e.latlng).setContent(el).openOn(map);
});

// Live position. Savage Wind started with SAVAGEWIND_CONTROL=7777 answers `pos` on a local port; the server asks it
// four times a second for /api/live. Fast polls here while it answers, slow ones while it doesn't (game closed or
// started without the variable), and none while switched off.
const LIVE_MS = 250, LIVE_IDLE_MS = 2000;
state.liveOn = store.get('live', true);
state.live = null;
state.liveReason = 'missing';
let liveTimer = null;
function setLive(p, reason) {
  const was = state.live;
  state.live = p;
  state.liveReason = p ? 'live' : reason || 'missing';
  document.body.classList.toggle('game-live', !!p && !REMOTE);   // (shows the Teleport buttons)
  if (!!was !== !!p || (was && p && (was.x !== p.x || was.y !== p.y || was.z !== p.z || was.heading !== p.heading))) renderPlayer();
  if (p && !was && isMini()) miniFollow();   // the game came up while the mini map is open
  renderLiveStatus();
}
async function pollLive() {
  clearTimeout(liveTimer);
  if (!state.liveOn) { setLive(null, 'off'); return; }
  try {
    const r = await getJSON('/api/live');
    setLive(r.live ? { x: r.x, y: r.y, z: r.z, heading: r.heading } : null, r.reason);
  } catch { setLive(null, 'missing'); }
  if (state.liveOn) liveTimer = setTimeout(pollLive, state.live ? LIVE_MS : LIVE_IDLE_MS);
}
function renderLiveStatus() {
  const el = $('#live-msg');
  if (el) el.textContent = t('live.status.' + state.liveReason);
  if (state.live) state.gameStarting = false;
  if (typeof renderGame === 'function') renderGame();
}

// A display setting at the top of the legend: icon, name, a line saying what it does, and a switch
function viewSwitch(id, icon, note) {
  return `<label class="view-opt" title="${esc(t(`${id}.hint`))}">${icon}<span><b>${esc(t(`${id}.name`))}</b>
    <small id="${id}-note" role="status">${esc(note)}</small></span>
    <input type="checkbox" role="switch" id="${id}" ${state[id] ? 'checked' : ''}></label>`;
}
const REVEAL_ICON = `<svg class="view-ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6l6-2.5v14.5L3 20.5zM9 3.5l6 2.5v14.5L9 18z" fill="currentColor" fill-opacity=".25"/>
  <path d="M3 6l6-2.5L15 6l6-2.5v14.5L15 20.5 9 18l-6 2.5zM9 3.5V18M15 6v14.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
function renderLegend() {
  const done = state.progress ? state.progress.done : {};
  const counts = state.progress ? state.progress.counts : {};
  const el = $('#legend');
  el.innerHTML = `<h2>${esc(t('view.title'))}</h2><div class="view-opts">${viewSwitch('reveal', REVEAL_ICON, revealNote || t('reveal.what'))}
    ${viewSwitch('mystery', '<span class="unk-ico">?</span>', t('mystery.what'))}</div>`;
  el.querySelector('#mystery').onchange = e => { state.mystery = e.target.checked; store.set('mystery', state.mystery); renderLegend(); render(); };
  if (state.mystery) {
    const found = (state.progress && state.progress.found) || {};
    let left = 0;
    for (const cat of CATS) {
      if (cat.service) continue;
      const d = done[cat.key] || [], f = found[cat.key] || [];
      (state.data[cat.data] || []).forEach((o, i) => { if (inThisGame(o) && !d[i] && !f[i]) left++; });
    }
    const b = document.createElement('button');
    b.className = 'cat' + (state.off.has(UNK) ? ' off' : '');
    b.title = state.off.has(UNK) ? t('legend.show') : t('legend.hide');
    b.innerHTML = `<span class="unk-ico">?</span><span>${esc(t('mystery.label'))}</span><span class="n">${left}</span>`;
    b.onclick = () => { state.off.has(UNK) ? state.off.delete(UNK) : state.off.add(UNK); store.set('off', [...state.off]); renderLegend(); render(); };
    el.appendChild(b);
    el.insertAdjacentHTML('beforeend', `<p class="mystery-note">${esc(t('mystery.note'))}</p>`);
  }
  el.querySelector('#reveal').onchange = e => {
    state.reveal = e.target.checked; store.set('reveal', state.reveal);
    revealShown = true;   // the map is on screen already: it stays while the blueprint is drawn
    syncReveal();
  };
  let group = null;
  for (const cat of CATS) {
    if (cat.group !== group) {
      group = cat.group;
      el.insertAdjacentHTML('beforeend', `<h2>${esc(group)}</h2>`);
      if (cat.key === 'tower') el.appendChild(namesButton());   // first row of "Places"
    }
    // (before a save is read: what there is, none of it done)
    const [n, total] = counts[cat.key] || [0, (state.data[cat.data] || []).filter(inThisGame).length];
    const b = document.createElement('button');
    b.className = 'cat' + (state.off.has(cat.key) ? ' off' : '') + (total && n === total ? ' complete' : '');
    b.title = state.off.has(cat.key) ? t('legend.show') : t('legend.hide');
    b.innerHTML = cat.track === false
      ? `<img src="${iconSrc(cat.icon)}" alt=""><span>${esc(cat.label)}</span><span class="n">${total}</span>`
      : `<img src="${iconSrc(cat.icon)}" alt=""><span>${esc(cat.label)}</span><span class="n">${n} / ${total}</span>
      <span class="bar"><i style="width:${total ? (100 * n / total).toFixed(1) : 0}%"></i></span>`;
    b.onclick = () => { state.off.has(cat.key) ? state.off.delete(cat.key) : state.off.add(cat.key); store.set('off', [...state.off]); renderLegend(); render(); };
    el.appendChild(b);
  }
  // the player's own markers: their own switch (see My markers)
  el.insertAdjacentHTML('beforeend', `<h2>${esc(t('mine.group'))}</h2>`);
  const b = document.createElement('button');
  b.className = 'cat' + (state.mineOff ? ' off' : '');
  b.title = state.mineOff ? t('legend.show') : t('legend.hide');
  b.innerHTML = `${mineBadge('red', 'star', 24)}<span>${esc(t('mine.legend'))}</span><span class="n">${state.mine.length}</span>`;
  b.onclick = () => { state.mineOff = !state.mineOff; store.set('mineOff', state.mineOff); renderLegend(); renderMine(); };
  el.appendChild(b);
  if (!MINE_EDIT) return;
  const add = document.createElement('button');
  add.type = 'button';
  add.className = 'btn mine-place' + (placingMine ? ' on' : '');
  add.setAttribute('aria-pressed', placingMine);
  add.innerHTML = `${mineBadge('red', 'star', 14)}${esc(t('mine.add'))}`;
  add.onclick = () => setPlacing(!placingMine);
  el.appendChild(add);
  if (placingMine || !state.mine.length) el.insertAdjacentHTML('beforeend', `<p class="mystery-note">${esc(t(placingMine ? 'mine.place' : 'mine.addHint'))}</p>`);
}

function namesButton() {
  const off = state.off.has(NAMES);
  const b = document.createElement('button');
  b.className = 'cat' + (off ? ' off' : '');
  b.title = off ? t('legend.show') : t('legend.hide');
  b.innerHTML = `<span class="names-ico">Aa</span><span>${esc(t('legend.names'))}</span>`;
  b.onclick = () => { off ? state.off.delete(NAMES) : state.off.add(NAMES); store.set('off', [...state.off]); renderLegend(); renderLabels(); };
  return b;
}

function renderSummary() {
  const d = state.progress ? state.progress.done : {};
  const cnt = k => (d[k] || []).filter(Boolean).length;
  const all = k => ((state.data && state.data[k]) || []).length;
  const items = [
    [t('sum.korokSeeds'), cnt('korok'), all('koroks') || 900],
    [t('sum.shrines'), cnt('shrine'), all('shrines') || 120],
    [t('sum.towers'), cnt('tower'), all('towers') || 15],
    [t('sum.beasts'), cnt('divine_beast'), all('divine_beasts') || 4],
    [t('sum.playtime'), state.progress ? fmtTime(state.progress.playtime) : '–', null],
  ];
  $('#summary').innerHTML = items.map(([l, n, t]) =>
    `<div class="big"><b>${t == null ? esc(n) : `${n}<small style="color:var(--muted);font-size:12px"> / ${t}</small>`}</b><span>${esc(l)}</span></div>`).join('');
}

// ---------- quests ----------
const ptLatLng = p => toLatLng({ x: p[0], z: p[2] });
const ptPos = p => ({ x: p[0], y: p[1], z: p[2] });
const rawStatus = q => (state.progress && state.progress.quests && state.progress.quests[q.id]) || ['locked', 'NotReady'];
// "queued": unlocked, but its giver hands out the previous quest of the series first
function qStatus(q) {
  const s = rawStatus(q);
  if (s[0] === 'available' && q.after) {
    const prev = state.quests.find(x => x.id === q.after);
    if (prev && rawStatus(prev)[0] !== 'done') return ['queued', s[1], false];
  }
  return s;
}
const qStep = (q, name) => q.steps.find(s => s.name === name);
// where to go for an active quest: the places of the step after the one reached
const targetPoints = q => { const s = qStep(q, rawStatus(q)[3]); return (s && s.points) || []; };
// Hidden goal of the step to do (build_quests.goal_finder): where the game sets what the step waits for but doesn't
// pin it (a riddle's treasure, a shrine that appears). Spoilers: only with the toggle on.
const secretPoints = q => {
  if (!state.qsecrets || qStatus(q)[0] !== 'active') return [];
  const s = qStep(q, rawStatus(q)[3]);
  return (s && s.goal) || [];
};
const humanize = s => s.replace(/_/g, ' ').replace(/([a-z])([A-Z0-9])/g, '$1 $2');

const questName = id => (state.quests.find(q => q.id === id) || {}).name || humanize(id);
const startPoints = q => (q.start && q.start.points) || [];
// "To start: talk to <giver> in <region>." (either part may be missing)
const startText = q => (q.giver && q.region ? t('quest.startBoth', { who: q.giver, region: q.region })
  : q.giver ? t('quest.startWho', { who: q.giver }) : q.region ? t('quest.startWhere', { region: q.region }) : '');

function questText(q) {
  const [st, step] = qStatus(q);
  const sp = startPoints(q), approx = q.start && !q.start.exact;
  if (st === 'locked') {
    const needs = ((q.requires && q.requires.quests) || []).filter(id => id !== q.id)
      .filter(id => { const s = state.quests.find(x => x.id === id); return !s || qStatus(s)[0] !== 'done'; });
    return {
      label: t('qs.locked'),
      need: needs.length ? t('quest.needs', { list: needs.map(questName).join(t('list.sep')) }) : t('quest.later'),
      points: sp, goto: sp.length ? (approx ? t('goto.area') : t('goto.giver')) : '', kind: 'start',
    };
  }
  if (st === 'queued') {
    return {
      label: t('qs.queued'),
      need: t('quest.queuedBy', { who: q.giver || t('quest.theGiver'), quest: questName(q.after) }),
      points: sp, goto: sp.length ? (approx ? t('goto.area') : t('goto.giver')) : '', kind: 'start',
    };
  }
  if (st === 'available') {
    return {
      label: q.category === 'main' ? t('quest.mainNotStarted') : t('qs.available'),
      need: startText(q),
      hint: q.category === 'main' ? '' : t('quest.appearHint'),
      points: sp, goto: sp.length ? (approx ? t('goto.startArea') : t('goto.giver')) : '', kind: 'start',
    };
  }
  const s = qStep(q, step);
  if (st === 'done') return { label: t('quest.completed'), text: s ? s.text : '' };
  const pts = targetPoints(q), goal = secretPoints(q);
  return { label: t('quest.inProgress'), text: (s && s.text) || '', points: pts, goto: pts.length ? t('goto.step') : '', kind: 'target',
    goal, gotoGoal: goal.length ? t('goto.goal') : '' };
}

function renderQuests() {
  const el = $('#quests');
  if (!state.quests) { el.innerHTML = `<div class="empty">${t('quests.noData')}</div>`; return; }
  const q = state.search.trim().toLowerCase();
  const counts = { active: 0, available: 0, queued: 0, done: 0, locked: 0 };
  for (const x of state.quests) counts[qStatus(x)[0]]++;
  $('#qsummary').innerHTML = [[t('qs.active'), counts.active], [t('qs.done'), `${counts.done}<small style="color:var(--muted);font-size:12px"> / ${state.quests.length}</small>`],
    [t('qsum.ready'), counts.available], [t('qsum.waiting'), `${counts.queued + counts.locked}`]]
    .map(([l, n]) => `<div class="big"><b>${n}</b><span>${esc(l)}</span></div>`).join('');
  const open = store.get('qopen', { main: true, side_quest: true, shrine: true });
  let html = '', shown = 0;
  for (const [cat, label] of QCATS) {
    const all = state.quests.filter(x => x.category === cat);
    const list = all.filter(x => {
      const st = qStatus(x)[0];
      if (state.qmode === 'active' && st !== 'active') return false;
      if (state.qmode === 'available' && !['available', 'queued', 'locked'].includes(st)) return false;
      if (state.qmode === 'done' && st !== 'done') return false;
      return !q || `${x.name} ${x.giver} ${x.region}`.toLowerCase().includes(q);
    });
    if (!list.length) continue;
    shown += list.length;
    const done = all.filter(x => qStatus(x)[0] === 'done').length;
    html += `<details class="qgroup" data-cat="${cat}" ${open[cat] !== false ? 'open' : ''}><summary>${esc(label)}<span class="n">${esc(t('quests.groupDone', { done, all: all.length }))}</span></summary>`;
    for (const x of list) {
      const [st] = qStatus(x);
      const t = questText(x);
      html += `<div class="quest ${state.openQuest === x.id ? 'open' : ''}" data-id="${esc(x.id)}">
        <div class="t"><b>${esc(x.name)}</b><span class="chip ${st}">${QSTATUS[st]}</span></div>
        <div class="meta">${esc([x.giver, x.region].filter(Boolean).join(' · '))}</div>
        <div class="body"><div class="step">${esc(t.label)}</div>
        ${t.need ? `<div class="need">${esc(t.need)}</div>` : ''}${t.text ? `<div class="txt">${esc(t.text)}</div>` : ''}
        ${t.hint ? `<div class="hint">${esc(t.hint)}</div>` : ''}
        ${t.goto ? `<button class="goto" data-id="${esc(x.id)}">${esc(t.goto)}</button>` : ''}
        ${t.gotoGoal ? `<button class="goto goal" data-id="${esc(x.id)}" data-goal="1">${esc(t.gotoGoal)}</button>` : ''}</div></div>`;
    }
    html += '</details>';
  }
  el.innerHTML = shown ? html : `<div class="empty">${esc(q ? t('quests.noneSearch') : t('quests.none'))}</div>`;
}

function renderQuestTargets(focusId) {
  questLayer.clearLayers();
  if (!state.quests || !state.progress) return;
  for (const x of state.quests) {
    const [st, step] = qStatus(x);
    const focus = x.id === focusId;
    for (const p of secretPoints(x)) {   // (none unless the hidden-goals toggle is on)
      if (layerOf(p[1]) !== state.layer) continue;
      const m = L.marker(ptLatLng(p), { icon: L.divIcon({ className: 'gmk' + (focus ? ' focus' : ''), html: '?', iconSize: [22, 22] }), zIndexOffset: 1050 });
      stackable(m, { icon: '<b class="g">?</b>', name: x.name, st: '', at: ptPos(p), body: () => `<div class="row">${esc(t('quest.goal'))}</div>` });
      questLayer.addLayer(m);
    }
    if (st === 'active' && (state.qtargets || focus)) {
      for (const p of targetPoints(x)) {
        if (layerOf(p[1]) !== state.layer) continue;
        const m = L.marker(ptLatLng(p), { icon: L.divIcon({ className: 'qmk' + (focus ? ' focus' : ''), iconSize: [26, 26] }), zIndexOffset: 1000 });
        stackable(m, { icon: '<b class="q"></b>', name: x.name, st: '', at: ptPos(p), body: () => `<div class="row">${esc(t('quest.inProgress'))}</div>
          <div class="row">${esc([x.giver, x.region].filter(Boolean).join(' · '))}</div>` });
        questLayer.addLayer(m);
      }
    } else if ((st === 'available' && state.qstarts) || (['available', 'queued', 'locked'].includes(st) && focus)) {
      const approx = x.start && !x.start.exact;
      for (const p of startPoints(x).slice(0, approx ? 1 : 4)) {
        if (layerOf(p[1]) !== state.layer) continue;
        const m = L.marker(ptLatLng(p), { icon: L.divIcon({ className: 'smk' + (approx ? ' approx' : '') + (focus ? ' focus' : ''), html: '!', iconSize: [22, 22] }), zIndexOffset: 900 });
        stackable(m, { icon: '<b class="s">!</b>', name: x.name, st: '', at: ptPos(p), body: () => `
          <div class="row">${QSTATUS[st]}${x.giver ? ` · ${esc(x.giver)}` : ''}${x.region ? ` · ${esc(x.region)}` : ''}</div>
          <div class="row">${esc(approx ? t('quest.approx') : t('quest.giverSpot'))}</div>` });
        questLayer.addLayer(m);
      }
    }
  }
}

function showQuestOnMap(id, goal) {
  const x = state.quests.find(q => q.id === id);
  const t = x && questText(x);
  const pts = t && (goal ? t.goal : t.points);
  if (!pts || !pts.length) return;
  const p = pts[0];
  if (layerOf(p[1]) !== state.layer) setLayer(layerOf(p[1]));
  renderQuestTargets(id);
  map.flyTo(ptLatLng(p), Math.max(map.getZoom(), 1.5), { duration: 0.6 });
  if (window.innerWidth <= 760) document.body.classList.remove('panel-open');
}

$('#quests').addEventListener('click', e => {
  const go = e.target.closest('.goto');
  if (go) { e.stopPropagation(); showQuestOnMap(go.dataset.id, !!go.dataset.goal); return; }
  const card = e.target.closest('.quest');
  if (card) { state.openQuest = state.openQuest === card.dataset.id ? null : card.dataset.id; renderQuests(); }
});
$('#quests').addEventListener('toggle', e => {
  const d = e.target.closest('.qgroup');
  if (!d) return;
  const open = store.get('qopen', {}); open[d.dataset.cat] = d.open; store.set('qopen', open);
}, true);

// ---------- outfits ----------
// Definitions from /data/outfits.json (build_outfits.py): sets of pieces, each with its upgrade levels (one actor
// and IsGet_ flag per level, the materials each takes) and where to get it. The save gives, per piece,
// [best level ever had, level carried now] (-1: none) and the material counts in the inventory.
const outfitLayer = L.layerGroup().addTo(map);
const pieces = () => (state.outfits || []).flatMap(s => s.pieces);
const oState = p => (state.progress && state.progress.outfits && state.progress.outfits[p.id]) || [-1, -1];
const maxLevel = p => p.levels.length - 1;
const fairiesRestored = () => ((state.progress && state.progress.done.great_fairy) || []).filter(Boolean).length;
function oStatus(p) {
  const [ever, now] = oState(p);
  if (ever < 0) return 'missing';
  if (ever >= maxLevel(p) && maxLevel(p) > 0) return 'max';
  return now < 0 ? 'stored' : 'have';
}
const OSTATUS = Object.fromEntries(['missing', 'have', 'stored', 'max'].map(k => [k, t('ost.' + k)]));
const stars = (n, max) => max > 0 ? `<span class="stars">${'★'.repeat(Math.max(n, 0))}<i>${'★'.repeat(max - Math.max(n, 0))}</i></span>` : '';
// The Adventure Log quest named after the piece (the DLC's EX treasure quests), if there is one
// the piece's inventory picture from the game files (build_outfits.write_icons); ?v= changes after a rebuild
const outfitImg = (p, cls) => p.icon ? `<img class="${cls}" src="/assets/outfiticons/${encodeURIComponent(p.id)}.webp?v=${state.outfitStamp || 0}" alt="" loading="lazy">` : `<span class="${cls} noimg"></span>`;
const outfitQuest = p => (state.quests || []).find(q => q.name.includes(p.name) && q.category === 'side_quest');

function sourceHtml(p, s, i) {
  const go = s.points && s.points.length ? `<button class="goto" data-id="${esc(p.id)}" data-src="${i}">${esc(t('goto.outfit'))}</button>` : '';
  let main = '', sub = [];
  if (s.type === 'shop') {
    main = s.place ? t('outfit.shop', { who: s.who, place: s.place }) : t('outfit.shopNoPlace', { who: s.who });
    if (s.price) sub.push(t('outfit.price', { n: s.price.toLocaleString(LOCALE) }));
    if (s.rebuy) sub.push(t('outfit.rebuy'));
  } else if (s.type === 'chest') main = t('outfit.chest', { place: s.place });
  else if (s.type === 'shrine') main = t('outfit.shrine', { place: s.place });
  else if (s.type === 'amiibo') main = t('outfit.amiibo', { name: tData(s.text) });
  else main = tData(s.text);
  return `<div class="src"><span>${esc(main)}${sub.length ? `<br><span class="sub">${esc(sub.join(' · '))}</span>` : ''}</span>${go}</div>`;
}

function upgradesHtml(p) {
  if (maxLevel(p) < 1) return '';
  const [ever] = oState(p);
  const have = (state.progress && state.progress.materials) || {};
  const fairies = fairiesRestored();
  let html = `<div class="sec">${esc(t('outfit.upgrades'))}</div>`;
  p.levels.forEach((lv, i) => {
    if (!i) return;
    const done = ever >= i;
    const mats = lv.mats.map(([id, name, n]) => {
      const c = have[id] || 0;
      return done ? `${esc(name)} ×${n}` : `<span class="${c >= n ? 'ok' : 'short'}">${esc(name)} ${c}/${n}</span>`;
    }).join(esc(t('list.sep')));
    const fairy = done ? '' : `<span class="fairy">${esc(tn('outfit.fairiesNeeded', i, { have: fairies }))}</span>`;
    html += `<div class="lv ${done ? 'done' : ''}"><b>${esc(t('outfit.level', { n: i }))}</b>${done ? `${esc(t('outfit.levelDone'))} · ` : ''}${mats}${fairy}</div>`;
  });
  return html;
}

function renderOutfits() {
  const el = $('#outfits');
  if (!state.outfits) { el.innerHTML = `<div class="empty">${t('outfits.noData')}</div>`; $('#osummary').innerHTML = ''; return; }
  const all = pieces();
  const q = state.tab === 'outfits' ? state.search.trim().toLowerCase() : '';
  const haveN = all.filter(p => oState(p)[0] >= 0).length;
  const upg = all.filter(p => maxLevel(p) > 0);
  const setsDone = state.outfits.filter(s => s.pieces.every(p => oState(p)[0] >= 0)).length;
  const small = n => `<small style="color:var(--muted);font-size:12px"> / ${n}</small>`;
  $('#osummary').innerHTML = [[t('osum.have'), `${haveN}${small(all.length)}`], [t('osum.sets'), `${setsDone}${small(state.outfits.length)}`],
    [t('osum.max'), `${upg.filter(p => oStatus(p) === 'max').length}${small(upg.length)}`], [t('osum.fairies'), `${fairiesRestored()}${small(4)}`]]
    .map(([l, n]) => `<div class="big"><b>${n}</b><span>${esc(l)}</span></div>`).join('');
  const open = store.get('oopen', {});
  let html = '', shown = 0;
  for (const set of state.outfits) {
    const list = set.pieces.filter(p => {
      const st = oStatus(p);
      if (state.omode === 'missing' && st !== 'missing') return false;
      if (state.omode === 'have' && st === 'missing') return false;
      if (state.omode === 'upgrade' && !((st === 'have' || st === 'stored') && maxLevel(p) > 0)) return false;
      if (!q) return true;
      const hay = [p.name, tData(set.name), p.effect, ...p.sources.map(s => `${s.who || ''} ${s.place || ''} ${tData(s.text) || ''}`)].join(' ');
      return hay.toLowerCase().includes(q);
    });
    if (!list.length) continue;
    shown += list.length;
    const got = set.pieces.filter(p => oState(p)[0] >= 0).length;
    html += `<details class="qgroup" data-set="${esc(set.name)}" ${open[set.name] !== false ? 'open' : ''}><summary>${esc(tData(set.name))}<span class="n">${esc(t('outfits.groupHave', { have: got, all: set.pieces.length }))}</span></summary>`;
    for (const p of list) {
      const st = oStatus(p), [ever, now] = oState(p);
      const quest = outfitQuest(p);
      const meta = [t('oslot.' + p.slot), p.effect, p.bonus ? t('outfit.bonus') : ''].filter(Boolean).join(' · ');
      const carried = now > 0 ? t('outfit.carried', { n: now }) : st === 'stored' && maxLevel(p) > 0 ? t('outfit.everHad', { n: ever }) : '';
      html += `<div class="quest outfit ${st} ${state.openOutfit === p.id ? 'open' : ''}" data-id="${esc(p.id)}">
        <div class="orow">${outfitImg(p, 'oimg')}<div class="ocol">
        <div class="t"><b>${esc(p.name)}</b>${stars(Math.max(ever, 0), maxLevel(p))}<span class="chip ${st}">${esc(OSTATUS[st])}</span></div>
        <div class="meta">${esc(meta)}</div></div></div>
        <div class="body">${p.icon ? outfitImg(p, 'obig') : ''}${carried ? `<div class="need">${esc(carried)}</div>` : ''}
          <div class="sec">${esc(t('outfit.howTo'))}</div>
          ${p.sources.length ? p.sources.map((s, i) => sourceHtml(p, s, i)).join('') : `<div class="src">${esc(t('outfit.unknown'))}</div>`}
          ${quest ? `<div class="src">${esc(t('outfit.quest', { quest: quest.name, status: QSTATUS[qStatus(quest)[0]] }))}</div>` : ''}
          ${upgradesHtml(p)}</div></div>`;
    }
    html += '</details>';
  }
  el.innerHTML = shown ? html : `<div class="empty">${esc(q ? t('outfits.noneSearch') : t('outfits.none'))}</div>`;
}

function showOutfitSource(id, i) {
  const p = pieces().find(x => x.id === id);
  const s = p && p.sources[i];
  if (!s || !s.points || !s.points.length) return;
  outfitLayer.clearLayers();
  const where = s.type === 'shop' ? (s.place ? t('outfit.shop', { who: s.who, place: s.place }) : t('outfit.shopNoPlace', { who: s.who }))
    : s.type === 'chest' ? t('outfit.chest', { place: s.place }) : s.type === 'shrine' ? t('outfit.shrine', { place: s.place }) : (s.place || tData(s.text) || '');
  for (const pt of s.points) {
    const m = L.marker(ptLatLng(pt), { icon: L.divIcon({ className: 'omk', html: '★', iconSize: [22, 22] }), zIndexOffset: 1100 });
    stackable(m, { icon: '<b class="o">★</b>', name: p.name, st: '', at: ptPos(pt), body: () => `<div class="row">${esc(where)}</div>`,
      pop: () => `<div class="pop opop">${outfitImg(p, 'pimg')}<div><h3>${esc(p.name)}</h3><div class="row">${esc(where)}</div></div></div>` });
    outfitLayer.addLayer(m);
  }
  if (s.points.length === 1) map.flyTo(ptLatLng(s.points[0]), Math.max(map.getZoom(), 1.5), { duration: 0.6 });
  else map.flyToBounds(L.latLngBounds(s.points.map(ptLatLng)).pad(0.3), { duration: 0.6, maxZoom: 1.5 });
  if (window.innerWidth <= 760) document.body.classList.remove('panel-open');
}

$('#outfits').addEventListener('click', e => {
  const go = e.target.closest('.goto');
  if (go) { e.stopPropagation(); showOutfitSource(go.dataset.id, Number(go.dataset.src)); return; }
  const card = e.target.closest('.outfit');
  if (card) { state.openOutfit = state.openOutfit === card.dataset.id ? null : card.dataset.id; renderOutfits(); }
});
$('#outfits').addEventListener('toggle', e => {
  const d = e.target.closest('.qgroup');
  if (!d) return;
  const open = store.get('oopen', {}); open[d.dataset.set] = d.open; store.set('oopen', open);
}, true);

function setTab(tab) {
  state.tab = tab; store.set('tab', tab);
  document.body.classList.toggle('tab-quests', tab === 'quests');
  document.body.classList.toggle('tab-outfits', tab === 'outfits');
  document.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === tab));
  $('#search').placeholder = t(tab === 'quests' ? 'search.quests' : tab === 'outfits' ? 'search.outfits' : 'search.map');
  $('#search').value = '';
  state.search = '';
  render();
  renderQuests();
  renderOutfits();
}

function setStatus(text, cls) { const s = $('#status'); s.textContent = text; s.className = 'status' + (cls ? ' ' + cls : ''); }

// ---------- data ----------
async function getJSON(url) {
  const r = await fetch(url, { cache: 'no-store' });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}

async function loadSlots() {
  const s = await getJSON('/api/slots');
  const sel = $('#slot');
  const cur = state.slot;
  sel.innerHTML = `<option value="latest">${esc(t('slot.latest', { n: s.latest ?? '–' }))}</option>` +
    s.slots.map(x => `<option value="${x.slot}" ${x.error ? 'disabled' : ''}>${esc(t('slot.item', { n: x.slot,
      info: x.error ? t('slot.unreadable') : fmtTime(x.playtime), date: new Date(x.mtime * 1000).toLocaleString(LOCALE) }))}</option>`).join('');
  sel.value = [...sel.options].some(o => o.value === String(cur)) ? String(cur) : 'latest';
  state.slot = sel.value;
  return s;
}

async function loadProgress() {
  const p = await getJSON('/api/progress?slot=' + encodeURIComponent(state.slot));
  state.progress = p;
  state.lastMtime = p.mtime;
  renderSummary(); renderLegend(); render(); renderQuests(); renderQuestTargets(); renderOutfits();
  setStatus(t('status.live', { n: p.slot, time: new Date(p.mtime * 1000).toLocaleTimeString(LOCALE) }), 'live');
  if (state.reveal) syncReveal();
}

async function poll() {
  let again = true;
  try {
    const s = await loadSlots();
    const slotNo = state.slot === 'latest' ? s.latest : Number(state.slot);
    const info = s.slots.find(x => x.slot === slotNo);
    // (the Master Mode setting, or a caption.sav written after the save, changes what shows without a new save)
    if (info && (info.mtime !== state.lastMtime || !state.progress || state.progress.slot !== slotNo
      || info.master_items !== state.progress.master_items)) await loadProgress();
    // background update of the map data (e.g. first start after an app update)
    if (s.job && s.job.upgrade) {
      if (s.job.running) setStatus(`${tMsg(s.job.message)} ${Math.round(s.job.progress * 100)}%`);
      else if (state.upgrading && s.job.done) { location.reload(); return; }
      state.upgrading = s.job.running;
    }
  } catch (e) {
    if (e instanceof TypeError) setStatus(t('status.notRunning'), 'err');
    else if (/setup required/.test(e.message)) { again = false; setStatus(t('status.setup')); openSetup(true); }
    else setStatus(t('status.cannotRead', { error: tMsg(e.message) }), 'err');
  } finally {
    if (again) setTimeout(poll, POLL_MS);
  }
}

// ---------- UI wiring ----------
function setLayer(l) {
  state.layer = l; store.set('layer', l);
  for (const k in overlays) map.hasLayer(overlays[k]) && map.removeLayer(overlays[k]);
  overlays[l].addTo(map);
  if (overlays[l].syncDetail) overlays[l].syncDetail();
  if (overlays[l].bringToBack) overlays[l].bringToBack();
  document.querySelectorAll('#layers button[data-layer]').forEach(b => b.classList.toggle('on', b.dataset.layer === l));
  render();
  renderQuestTargets();
}

document.querySelectorAll('#layers button[data-layer]').forEach(b => b.onclick = () => setLayer(b.dataset.layer));
// Link button: fly to Link. While the game is live it also keeps the map on him as he moves (the button stays lit),
// until it is clicked again, the map is dragged, or the live position ends.
function setFollow(on) {
  state.follow = on;
  $('#find-link').classList.toggle('on', on);
  $('#find-link').title = t(on ? 'link.following' : state.live ? 'link.titleLive' : 'link.title');
}
function focusLink() {
  const p = playerPos();
  if (!p) return;
  if (state.follow) { setFollow(false); return; }
  if (layerOf(p.y) !== state.layer) setLayer(layerOf(p.y));
  map.flyTo(toLatLng(p), Math.max(map.getZoom(), 1.5), { duration: 0.8 });
  if (state.live) map.once('moveend', () => { if (state.live) setFollow(true); });
  else setTimeout(() => playerMarker && playerMarker.openPopup(), 900);
}
$('#find-link').onclick = focusLink;
map.on('dragstart', () => setFollow(false));
// (style.css: the live arrow's glide is off while the map moves, so it doesn't trail behind during a fly or zoom;
// follow mode's own pans pass noMoveStart and keep it)
map.on('movestart zoomstart', () => map.getContainer().classList.add('map-moving'));
map.on('moveend zoomend', () => map.getContainer().classList.remove('map-moving'));
document.querySelectorAll('#mode button').forEach(b => {
  b.classList.toggle('on', b.dataset.mode === state.mode);
  b.onclick = () => {
    state.mode = b.dataset.mode; store.set('mode', state.mode);
    document.querySelectorAll('#mode button').forEach(x => x.classList.toggle('on', x === b));
    render();
  };
});
$('#slot').onchange = e => { state.slot = e.target.value; store.set('slot', state.slot); loadProgress().catch(err => setStatus(tMsg(err.message), 'err')); };
let searchTimer;
$('#search').oninput = e => { clearTimeout(searchTimer); searchTimer = setTimeout(() => { state.search = e.target.value; render(); renderQuests(); renderOutfits(); }, 150); };
document.querySelectorAll('#tabs button').forEach(b => b.onclick = () => setTab(b.dataset.tab));
document.querySelectorAll('#qmode button').forEach(b => {
  b.classList.toggle('on', b.dataset.q === state.qmode);
  b.onclick = () => {
    state.qmode = b.dataset.q; store.set('qmode', state.qmode);
    document.querySelectorAll('#qmode button').forEach(x => x.classList.toggle('on', x === b));
    renderQuests();
  };
});
document.querySelectorAll('#omode button').forEach(b => {
  b.classList.toggle('on', b.dataset.o === state.omode);
  b.onclick = () => {
    state.omode = b.dataset.o; store.set('omode', state.omode);
    document.querySelectorAll('#omode button').forEach(x => x.classList.toggle('on', x === b));
    renderOutfits();
  };
});
$('#qtargets').checked = state.qtargets;
$('#qtargets').onchange = e => { state.qtargets = e.target.checked; store.set('qtargets', state.qtargets); renderQuestTargets(); };
$('#qstarts').checked = state.qstarts;
$('#qstarts').onchange = e => { state.qstarts = e.target.checked; store.set('qstarts', state.qstarts); renderQuestTargets(); };
$('#qsecrets').checked = state.qsecrets;
$('#qsecrets').onchange = e => { state.qsecrets = e.target.checked; store.set('qsecrets', state.qsecrets); renderQuests(); renderQuestTargets(); };
$('#all-on').onclick = () => { state.off.clear(); store.set('off', []); renderLegend(); render(); };
$('#all-off').onclick = () => { LEGEND.forEach(c => state.off.add(c.key)); state.off.add(UNK); store.set('off', [...state.off]); renderLegend(); render(); };
$('#panel-toggle').onclick = () => document.body.classList.toggle('panel-open');
// On small screens the open panel covers the ☰ button: close with ×, by tapping the map beside it, or Esc.
const closePanel = () => document.body.classList.remove('panel-open');
$('#panel-close').onclick = closePanel;
$('#panel-scrim').onclick = closePanel;
addEventListener('keydown', e => { if (e.key === 'Escape') closePanel(); });

// ---------- setup / settings ----------
async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-BotW-Progress': '1' }, body: JSON.stringify(body || {}) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.statusText);
  return j;
}

const setup = { selected: null, candidates: [], firstRun: false, polling: null };

function badgeHtml(info) {
  const b = [];
  b.push(info.exe || info.game ? '<span class="badge ok">Savage Wind</span>' : `<span class="badge warn">${esc(t('badge.saveOnly'))}</span>`);
  b.push(info.slots ? `<span class="badge ok">${esc(tn('badge.slots', info.slots))}</span>` : `<span class="badge warn">${esc(t('badge.noSaves'))}</span>`);
  b.push(info.game ? `<span class="badge ok">${esc(t('badge.quests'))}</span>` : `<span class="badge warn">${esc(t('badge.noQuests'))}</span>`);
  return `<div class="badges">${b.join('')}</div>`;
}

function renderCandidates() {
  const el = $('#cands');
  const list = [...setup.candidates];
  if (setup.selected && !list.some(c => c.path.toLowerCase() === setup.selected.path.toLowerCase())) list.unshift(setup.selected);
  if (!list.length) {
    el.innerHTML = `<div class="muted">${t('setup.noneFound')}</div>`;
  } else {
    el.innerHTML = list.map((c, i) => `<button class="cand ${setup.selected && setup.selected.path === c.path ? 'sel' : ''}" data-i="${i}">
      <span class="radio"></span><span><div class="p">${esc(c.path)}</div>${badgeHtml(c)}</span></button>`).join('');
    el.querySelectorAll('.cand').forEach(b => b.onclick = () => { selectFolder(list[+b.dataset.i]); });
  }
}

function selectFolder(info) {
  setup.selected = info;
  renderCandidates();
  const ch = $('#choice');
  ch.hidden = !(info && info.notes && info.notes.length);
  ch.innerHTML = info && info.notes ? info.notes.map(n => `<div class="note">${esc(tMsg(n))}</div>`).join('') : '';
  $('#setup-go').disabled = !(info && info.ok);
}

// ---------- new versions (the server asks GitHub; see server.Updates)
function renderUpdate(u) {
  const v = u.latest && u.latest.version;
  $('#update').hidden = !(u.newer && store.get('updateSkip', null) !== v);
  if (v) {
    $('#update-text').textContent = t('update.available', { v });
    $('#update-link').href = u.latest.url;
  }
  $('#update-on').checked = !!u.enabled;
  $('#update-msg').textContent = !u.enabled ? ''
    : u.newer ? t('update.available', { v }) + ' ' + t('update.current', { v: u.current })
    : v ? t('update.latest', { v: u.current })
    : u.error ? t('update.failed') : t('update.checking');
}
async function checkUpdate() {
  if (REMOTE) return;
  try { renderUpdate(await getJSON('/api/update')); } catch {}
}
$('#update-skip').onclick = () => {   // hidden until a version newer than this one
  getJSON('/api/update').then(u => { if (u.latest) store.set('updateSkip', u.latest.version); $('#update').hidden = true; }).catch(() => {});
};
$('#update-on').onchange = async e => {
  try { renderUpdate(await post('/api/update', { enabled: e.target.checked })); } catch {}
  setTimeout(checkUpdate, 4000);   // the check itself runs in the background
};
if (!REMOTE) { setTimeout(checkUpdate, 4000); setInterval(checkUpdate, 30 * 60 * 1000); }

// ---------- Play: start Savage Wind with its control port (server.Game); the page never says which file
state.game = null;
async function loadGame() {
  if (REMOTE) return;
  try { state.game = await getJSON('/api/game'); } catch { state.game = null; }
  renderGame();
}
// The game chip at the top of the map, next to Link: ▶ Play (asks for savagewind.exe first when it isn't known yet),
// Starting…, Load a save (the game answers, no save loaded) or Live (following; a click centres on Link).
function gameChip() {
  if (state.live) return 'live';
  if (state.liveOn && state.liveReason === 'not_in_world') return 'open';
  if (state.gameStarting) return 'starting';
  return 'play';
}
function renderGame() {
  const g = state.game;
  const chip = gameChip(), b = $('#play-game');
  b.hidden = REMOTE;
  b.dataset.state = chip;
  b.disabled = chip === 'starting';
  b.querySelector('span').textContent = t('game.chip.' + chip);
  b.title = t('game.chipTitle.' + chip);
  $('#game-play').disabled = !g || !!state.gameStarting;
  if (state.gameMsg) $('#game-msg').textContent = state.gameMsg;
  else $('#game-msg').textContent = !g ? '' : g.exe ? t('game.exe', { path: g.exe }) : t('game.none');
}
let toastTimer = null;
function toast(msg) {
  const el = $('#toast');
  el.textContent = msg; el.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { el.hidden = true; }, 8000);
}
async function chooseGame() {
  state.gameMsg = t('setup.browseNote'); renderGame();
  try { state.game = await post('/api/game/choose', {}); state.gameMsg = ''; }
  catch (e) { state.gameMsg = tMsg(e.message); toast(state.gameMsg); }
  renderGame();
  return state.game && state.game.exe;
}
async function playGame() {
  if (!state.game) await loadGame();
  if (!(state.game && state.game.exe)) {   // not known yet: pick it once, then start
    toast(t('game.pickFirst'));
    if (!await chooseGame()) return;
  }
  state.gameStarting = true; state.gameMsg = t('game.starting'); renderGame();
  try {
    state.game = await post('/api/game/start', {});
    if (!state.liveOn) { state.liveOn = true; store.set('live', true); $('#live-on').checked = true; }
    toast(t('game.starting'));
    pollLive();
    setTimeout(() => { state.gameStarting = false; state.gameMsg = ''; renderGame(); }, 20000);   // time to load
  } catch (e) {
    state.gameStarting = false; state.gameMsg = tMsg(e.message); toast(state.gameMsg);
  }
  renderGame();
}
$('#play-game').onclick = () => {
  const chip = gameChip();
  if (chip === 'live') { if (!state.follow) focusLink(); }
  else if (chip === 'open') toast(t('game.chipTitle.open'));
  else if (chip === 'play') playGame();
};
$('#game-play').onclick = playGame;
$('#game-choose').onclick = chooseGame;
if (REMOTE) $('#game-play').closest('.game-row').hidden = true;

// ---------- Live position switch (Settings)
$('#live-on').checked = state.liveOn;
$('#live-on').onchange = e => {
  state.liveOn = e.target.checked;
  store.set('live', state.liveOn);
  pollLive();
};
renderLiveStatus();

// ---------- Open on your phone
function renderLan(st) {
  // Settings section and the floating phone button's popup show the same thing
  $('#share-btn').classList.toggle('on', !!st.enabled);
  $('#share-off').hidden = !!st.enabled;
  $('#share-box').hidden = !st.enabled;
  $('#share-qr').innerHTML = st.qr || '';
  $('#share-url').textContent = st.url || '';
  $('#share-msg').hidden = !st.error;
  $('#share-msg').textContent = tMsg(st.error) || '';
  $('#lan-on').checked = !!st.enabled;
  $('#lan-box').hidden = !st.enabled;
  $('#lan-qr').innerHTML = st.qr || '';
  $('#lan-url').textContent = st.url || '';
  $('#lan-msg').hidden = !st.error;
  $('#lan-msg').textContent = tMsg(st.error) || '';
  $('#lan-markers').checked = !!st.markers;
}
$('#lan-markers').onchange = async e => {
  try { renderLan(await post('/api/lan/markers', { enabled: e.target.checked })); }
  catch (err) { e.target.checked = !e.target.checked; $('#lan-msg').hidden = false; $('#lan-msg').textContent = tMsg(err.message); }
};
async function setLan(enabled) {
  const btn = enabled ? $('#share-on') : $('#share-stop'), label = btn.textContent;
  btn.disabled = true;
  btn.textContent = enabled ? t('share.turningOn') : t('share.turningOff');
  try { renderLan(await post('/api/lan', { enabled })); }
  catch (err) { renderLan({ enabled: false, error: err.message }); }
  finally { btn.disabled = false; btn.textContent = label; }
}
$('#lan-on').onchange = e => setLan(e.target.checked);
$('#share-on').onclick = () => setLan(true);
$('#share-stop').onclick = () => setLan(false);
function showShare(open) {
  $('#share-pop').hidden = !open;
  $('#share-btn').setAttribute('aria-expanded', String(open));
  if (open) getJSON('/api/lan').then(renderLan).catch(e => renderLan({ enabled: false, error: e.message }));
}
$('#share-btn').onclick = () => showShare($('#share-pop').hidden);
$('#share-close').onclick = () => showShare(false);
addEventListener('keydown', e => { if (e.key === 'Escape' && !$('#share-pop').hidden) showShare(false); });
$('#share-btn').hidden = REMOTE;   // the phone itself doesn't need it
if (!REMOTE) getJSON('/api/lan').then(st => $('#share-btn').classList.toggle('on', !!st.enabled)).catch(() => {});

async function openSetup(firstRun) {
  setup.firstRun = firstRun;
  $('#setup').hidden = false;
  $('#setup-close').hidden = firstRun;
  $('#setup-go').textContent = firstRun ? t('setup.go') : t('setup.save');
  $('#setup-title').textContent = firstRun ? t('setup.title') : t('settings');
  $('#setup-error').hidden = true;
  $('#job').hidden = true;
  $('#cands').innerHTML = `<div class="muted">${esc(t('setup.looking'))}</div>`;
  const dataNote = (dir, portable) => { $('#data-note').innerHTML = t('setup.dataNote', { dir: `<code id="data-dir">${esc(dir)}</code>` + (portable ? ' ' + esc(t('setup.portable')) : '') }); };
  dataNote('');
  try {
    const st = await getJSON('/api/setup?scan=1');
    dataNote(st.data_dir, st.portable);
    $('#setup-foot').textContent = t('setup.version', { v: st.version }) + (st.install ? t('setup.folder', { path: st.install.path }) : '');
    setup.candidates = st.candidates || [];
    setup.current = st.ready && st.install ? st.install.path : null;
    $('#rebuild-row').hidden = firstRun || !setup.current;
    $('#lan-step').hidden = firstRun;
    $('#live-step').hidden = firstRun;
    if (!firstRun) loadGame();
    if (!firstRun) getJSON('/api/lan').then(renderLan).catch(() => {});
    checkUpdate();
    renderLang(st.lang);
    // (only the DLC has Master Mode: nothing to set without it)
    $('#master-step').hidden = firstRun || !CATS.some(c => ((state.data || {})[c.data] || []).some(o => o.hard));
    $('#master-sel').value = st.master_mode;
    selectFolder(st.install && st.install.ok ? st.install : (setup.candidates[0] || null));
    if (st.job.running) watchJob();
  } catch (e) {
    $('#cands').innerHTML = `<div class="err">${esc(tMsg(e.message))}</div>`;
  }
}

// Language of the game text (names, quests): built from the game files in that language.
function renderLang(l) {
  if (!l) return;
  const name = code => (l.options.find(o => o[0] === code) || [code, code])[1];
  $('#lang-sel').innerHTML = [`<option value="auto">${esc(t('lang.auto', { name: name(l.game) }))}</option>`,
    ...l.options.map(([code, label]) => `<option value="${esc(code)}">${esc(label)}</option>`)].join('');
  $('#lang-sel').value = l.setting;
  $('#lang-msg').hidden = true;
}
$('#lang-sel').onchange = async e => {
  $('#lang-msg').hidden = true;
  try {
    await post('/api/lang', { lang: e.target.value });
    const st = await getJSON('/api/setup');
    if (st.job.running) watchJob();   // rebuilding names and quests in the new language, then reloads
    else if (st.lang && st.lang.effective !== I18N.lang) location.reload();   // nothing to rebuild (e.g. not set up yet)
  } catch (err) {
    $('#lang-msg').hidden = false;
    $('#lang-msg').textContent = tMsg(err.message);
  }
};

$('#master-sel').onchange = async e => {
  $('#master-msg').hidden = true;
  try {
    await post('/api/master-mode', { setting: e.target.value });
    await loadProgress();
  } catch (err) {
    $('#master-msg').hidden = false;
    $('#master-msg').textContent = tMsg(err.message);
  }
};

$('#browse').onclick = async () => {
  $('#browse-note').textContent = t('setup.browseNote');
  try {
    const r = await post('/api/setup/browse', { initial: setup.selected && setup.selected.path });
    if (r.info) selectFolder(r.info);
  } catch (e) {
    $('#browse-note').textContent = tMsg(e.message);
    return;
  }
  $('#browse-note').textContent = '';
};

function watchJob() {
  $('#job').hidden = false;
  $('#setup-go').disabled = true;
  $('#rebuild').disabled = true;
  clearInterval(setup.polling);
  setup.polling = setInterval(async () => {
    let st;
    try { st = await getJSON('/api/setup'); } catch { return; }
    const j = st.job;
    $('#job-bar').style.width = `${Math.round(j.progress * 100)}%`;
    $('#job-msg').textContent = tMsg(j.message) || '';
    if (j.running) return;
    clearInterval(setup.polling);
    if (j.error) {
      $('#setup-error').hidden = false;
      $('#setup-error').textContent = tMsg(j.error);
      $('#setup-go').disabled = false;
      $('#setup-go').textContent = t('setup.retry');
      $('#rebuild').disabled = false;
    } else if (j.done) {
      $('#job-msg').textContent = j.warning ? t('setup.readyWarn', { warning: tMsg(j.warning) }) : t('setup.ready');
      setTimeout(() => location.reload(), j.warning ? 2500 : 700);
    }
  }, 500);
}

// Rebuild: the whole setup again with the folder already set up (e.g. after the game files changed).
$('#rebuild').onclick = async () => {
  $('#setup-error').hidden = true;
  try {
    await post('/api/setup/rebuild', {});
    watchJob();
  } catch (e) {
    $('#setup-error').hidden = false;
    $('#setup-error').textContent = tMsg(e.message);
  }
};

$('#setup-go').onclick = async () => {
  if (!setup.selected) return;
  // Settings with the same, already set up folder: nothing to rebuild, just close.
  if (!setup.firstRun && setup.current && setup.selected.path === setup.current) { $('#setup').hidden = true; return; }
  $('#setup-error').hidden = true;
  try {
    await post('/api/setup/apply', { path: setup.selected.path });
    watchJob();
  } catch (e) {
    $('#setup-error').hidden = false;
    $('#setup-error').textContent = tMsg(e.message);
  }
};
$('#setup-close').onclick = () => { $('#setup').hidden = true; };
$('#open-settings').onclick = () => openSetup(false);
$('#open-settings').hidden = REMOTE;   // settings stay on the PC
// Inside the app's own window (server.run_window opens /?app=1) closing the window quits, so there's no
// Quit button; "Open in browser" shows the same map in the browser (e.g. on a second screen).
const IN_APP = new URLSearchParams(location.search).has('app');
$('#quit').hidden = IN_APP;
$('#open-browser').hidden = !IN_APP;
$('#open-browser').onclick = () => post('/api/open-browser').catch(() => {});
$('#quit').onclick = async () => {
  try { await post('/api/quit'); } catch {}
  document.body.insertAdjacentHTML('beforeend', `<div class="bye"><div><h2>${esc(t('bye.title'))}</h2><p>${esc(t('bye.text'))}</p></div></div>`);
};

// ---------- Mini map (#5, app window only): the window shrinks to a corner of the screen and stays on top of the
// game (server.Ui.set_view: size, place, on top), showing only the map following Link and the zoom buttons. Back to
// the full window with the button at the top right, or Esc. The browser (and the packaged Linux build, which always
// uses it) has no window to shrink: no button there.
const MINI_REFOLLOW_MS = 5000;   // dragged away in the mini map while live: back on Link after this long
let miniBusy = false, miniTimer = null;
$('#mini-btn').hidden = !IN_APP || REMOTE;
function isMini() { return document.body.classList.contains('mini'); }
function showMini(on) {
  document.body.classList.toggle('mini', on);
  if (on) { closePanel(); showShare(false); }
}
async function setMini(on) {
  if (miniBusy || isMini() === on) return;
  miniBusy = true;
  clearTimeout(miniTimer);
  map.closePopup();
  showMini(on);
  try { await post('/api/window', { mode: on ? 'mini' : 'normal' }); }
  catch (e) { showMini(!on); toast(tMsg(e.message)); }
  finally { miniBusy = false; }
  // the window has its new size now: let the map fill it, then go to Link
  setTimeout(() => { map.invalidateSize(); if (isMini()) miniFollow(); }, 200);
}
// Centre on Link (live, or where the game last saved) and, while the game is live, keep following him.
function miniFollow() {
  const p = playerPos();
  if (!isMini() || !p) return;
  if (layerOf(p.y) !== state.layer) setLayer(layerOf(p.y));
  map.setView(toLatLng(p), Math.max(map.getZoom(), 1), { animate: false });
  if (state.live) setFollow(true);
}
map.on('dragend', () => {
  clearTimeout(miniTimer);
  if (isMini() && state.live) miniTimer = setTimeout(() => { if (isMini() && state.live && !state.follow) miniFollow(); }, MINI_REFOLLOW_MS);
});
$('#mini-btn').onclick = () => setMini(true);
$('#mini-back').onclick = () => setMini(false);
$('#mini-back').ondblclick = () => setMini(false);
addEventListener('keydown', e => { if (e.key === 'Escape' && isMini()) setMini(false); });

(async function init() {
  try {
    const st = await getJSON('/api/setup');
    if (!st.ready && REMOTE) { setStatus(t('status.remoteNotSetUp'), 'err'); return; }
    if (!st.ready) { setStatus(t('status.setup')); await openSetup(true); return; }
    await setupBaseMaps();
    state.data = await getJSON('/data/map_data.json');
    try { state.quests = (await getJSON('/data/quests.json')).quests; } catch { state.quests = null; }
    try { const o = await getJSON('/data/outfits.json'); state.outfits = o.sets; state.outfitStamp = o.built || 0; } catch { state.outfits = null; }
    setTab(state.tab);
    if (state.reveal) await syncReveal();   // before the first tiles are asked for
    setLayer(state.layer);
    await loadMine();
    renderLegend(); renderSummary();
    await loadSlots();
    await loadProgress();
    // reloaded while mini (e.g. a language change): stay mini
    if (IN_APP && !REMOTE && (await getJSON('/api/window')).view === 'mini') { showMini(true); miniFollow(); }
  } catch (e) {
    setStatus(t('status.error', { error: tMsg(e.message) }), 'err');
  }
  setTimeout(poll, POLL_MS);
  pollLive();
  loadGame();
})();
