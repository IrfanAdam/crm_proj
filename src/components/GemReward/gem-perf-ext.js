/* ADAM/SHARED — src/components/GemReward/gem-perf-ext.js · renderer family table + capability classification, split out of gem-perf.js */
// — Contract: classic script, loaded BEFORE gem-perf.js. window.GEM_PERF_EXT = { env(quality) -> {gpu, coarse, vw}, classify(env, quality) -> tier, table() }.
// — Why this file exists: gem-perf.js is held to the 100-line gate, and the family rules are data plus one pure function, so they split clean while the
// — controller keeps its frozen public API (tick, config, set, pr, cap, tier, tierTable, phone). gem-perf.js reads this defensively: absent the global it
// — falls back to the pointer alone (coarse -> mid, fine -> high) and never throws.
// — env(): ONE 1x1 WebGL context, renderer read, then killed via WEBGL_lose_context — the rigs build theirs after this file, so nothing is evicted.
// — classify(): family first (Mali-G<57 entry, >=57 mid; Adreno <640 entry, >=640 mid; PowerVR entry), then the input tells. A desktop-spoofed phone
// — renderer on a fine pointer and a wide viewport stays high; an unknown renderer is mid only on a coarse pointer. ?gemquality=full outranks both.
(function () {
const FAM = [
{ re: /Mali-G(\d+)/i, edge: 57 },
{ re: /Adreno[^0-9]{0,12}(\d{3})/i, edge: 640 },
{ re: /PowerVR/i, entry: true } ];
function probe() {
try {
const c = document.createElement('canvas'); c.width = 1; c.height = 1;
const g = c.getContext('webgl2') || c.getContext('webgl') || c.getContext('experimental-webgl');
if (!g) return '';
const x = g.getExtension('WEBGL_debug_renderer_info'), s = String((x ? g.getParameter(x.UNMASKED_RENDERER_WEBGL) : '') || g.getParameter(g.RENDERER) || '');
const l = g.getExtension('WEBGL_lose_context'); if (l) l.loseContext();
return s.replace(/\s+/g, ' ').slice(0, 96);
} catch (e) { return ''; }
}
function env(quality) {
return { gpu: quality === 'full' ? '' : probe(), coarse: !!(window.matchMedia && window.matchMedia('(pointer:coarse)').matches), vw: Number(window.innerWidth) || 0 };
}
function classify(e, quality) {
if (quality === 'full') return 'high';
const s = String((e && e.gpu) || ''), coarse = !!(e && e.coarse), w = Number((e && e.vw) || 0);
let row = null, n = 0;
for (let i = 0; i < FAM.length && !row; i++) { const m = s.match(FAM[i].re); if (m) { row = FAM[i]; n = Number(m[1]) || 0; } }
if (!row) return coarse ? 'mid' : 'high';
if (!(coarse || w < 700)) return 'high';
if (row.entry) return 'entry';
return n >= row.edge ? 'mid' : 'entry';
}
window.GEM_PERF_EXT = { env: env, classify: classify, table: function () { return FAM; } };
})();
