/* ADAM/SHARED — src/components/GemReward/gem-perf.js · adaptive gem pixel ratio (option A) */
// — Contract (classic script, after gem-perf-ext.js, before gem3d.js): tick(rig, dt) · config() · set(p) · pr(rig) · cap() · tier() · tierTable() · phone().
// — TIER rows are frozen here: high {max 2, bloom 1, msaa 4, live}, mid {1.5, bloom 1, msaa 4, rad}, entry {1.5, bloom 1, msaa 4, live; the sprite is OPT-IN via ?gemsprite=1 only, never a tier default — the composite REJECT'd it}. Bloom is never thinned — the rim gate
// — rejected 0.75 (32.95 % of rim px >2/255) and 0.5 (38.09 %) and bloom+comp is 0.1-0.3 ms of a 12.4 ms frame; bloomScale 1 is policy metadata.
// — Law: a phone holds 60 fps by stepping its own canvas down; desktop holds target AT the ceiling (same ratio, same pixels, ZERO calls). Down above
// — t*1.15, up within 3% of est, last full window only; down-step memory stops one hitch ratcheting a rig down. Priority: ?gemdpr > gemDpr > CONFIG > defaults.
// — ?gemquality=full → high; ?gemphone=N caps the ceiling, never raises a fixed ratio.
(function () {
const D = { min: 1, max: 0, target: 15.5, downStep: 0.2, upStep: 0.2, window: 30, cooldownMs: 1200 };
const LS = 'gemDpr', live = [], qs = String((window.location && window.location.search) || '');
const param = function (k) { const m = qs.match(new RegExp('[?&]' + k + '=([^&]*)')); return m ? m[1] : ''; };
let cfg = {}, fixed = 0, QF = 0;
function number(v) { const n = parseFloat(v); return isFinite(n) && n > 0 ? n : 0; }
const PHONE = number(param('gemphone'));   // ?gemphone=1|1.5|2 — opt-in phone ceiling (0 = off; 2 == the default ceiling, so ratio-wise a no-op)
function merge(o) { for (const k in D) if (o && typeof o[k] === 'number' && isFinite(o[k])) cfg[k] = o[k]; return cfg; }
// — TIER TABLE: the one map gem-perf.js, gem-bloom.js and the rad/sprite lanes read. Frozen so a consumer cannot rewrite the law.
const TT = {
high: { max: 2, bloomScale: 1, msaa: 4, taps: 3, bounce: 5, bake: 'live' },
mid: { max: 1.5, bloomScale: 1, msaa: 4, taps: 3, bounce: 5, bake: 'rad' },
entry: { max: 1.5, bloomScale: 1, msaa: 4, taps: 3, bounce: 5, bake: 'live' } };
for (const k in TT) Object.freeze(TT[k]); Object.freeze(TT);
// — tier: gem-perf-ext.js owns the probe, the family table and classify(); absent it the pointer is the only signal → coarse mid, fine high.
const X = window.GEM_PERF_EXT, QUAL = param('gemquality');
const ENV = X && X.env ? X.env(QUAL) : { gpu: '', coarse: !!(window.matchMedia && window.matchMedia('(pointer:coarse)').matches), vw: Number(window.innerWidth) || 0 };
const TIER = X && X.classify ? X.classify(ENV, QUAL) : (ENV.coarse ? 'mid' : 'high'), TC = TT[TIER] || TT.high;
function boot() {
for (const k in D) cfg[k] = D[k]; if (window.GEM_PERF_CONFIG && typeof window.GEM_PERF_CONFIG === 'object') merge(window.GEM_PERF_CONFIG);
let raw = ''; try { raw = window.localStorage.getItem(LS) || ''; if (raw.charAt(0) === '{') merge(JSON.parse(raw)); else fixed = number(raw); } catch (e) { }
QF = number(param('gemdpr'));
if (QF) fixed = QF;                                  // a URL ratio is the owner's base, permanent — the phone ceiling still caps it
}
const base = function () { return cfg.max > 0 ? cfg.max : Math.min(window.devicePixelRatio || 1, 2); };
const tbase = function () { return PHONE > 0 || TIER === 'high' ? base() : Math.min(base(), TC.max); };   // high and an explicit gemphone keep TODAY's expression, provably
const cap = function (v) { return PHONE > 0 && PHONE < v ? PHONE : v; }, ceiling = function () { return cap(tbase()); };   // phone policy lowers a CEILING, and a fixed ratio above it
const policy = function () { return PHONE > 0 || TIER !== 'high'; };   // does a ceiling exist that the rig has not been moved to yet? high: never
const fix = function (v) { return PHONE > 0 ? cap(v) : (TIER === 'high' ? v : Math.min(v, TC.max)); };   // ?gemdpr is capped by the tier/phone, never raised
const clamp = function (v) { return Math.max(cfg.min, Math.min(ceiling(), v)); };
const pr = function (rig) { return fixed > 0 ? fix(fixed) : (rig && rig.gp ? rig.gp.ratio : ceiling()); }, config = function () { const o = {}; for (const k in D) o[k] = cfg[k]; o.tier = TIER; return o; };
function apply(st, ratio, step) {   // ONE realloc: setPixelRatio re-enters setSize (a double reset); gem-rig's size early-returns on an unchanged box
const r = st.r;
if (!r.renderer || r.dead || !r.w || !r.h) return 0;
ratio = Math.round(ratio * 100) / 100;
const el = r.renderer.domElement, W = Math.floor(r.w * ratio), H = Math.floor(r.h * ratio);
if (el.width === W && el.height === H) { st.ratio = ratio; return 0; }   // already that size — no step, no hitch
r.renderer.setDrawingBufferSize(r.w, r.h, ratio);
st.ratio = ratio;
if (step) { st.steps++; st.n = 0; st.i = 0; st.ok = 0; st.skip = st.f + 8; st.t0 = performance.now(); }
return 1;
}
function stats(st, cut) {   // sort a COPY of the full ring, drop the `cut` largest, median the rest, est = smallest sample over 4 ms
const b = st.buf, s = st.srt, n = b.length;
s.set(b); s.sort();
let est = 0;
for (let i = 0; i < n; i++) if (b[i] > 4 && (!est || b[i] < est)) est = b[i];
const k = n - cut, h = k >> 1;
st.m = k % 2 ? s[h] : (s[h - 1] + s[h]) / 2;
st.est = est;
}
function decide(st) {
const t = cfg.target, c = ceiling(), m = st.m, est = st.est, now = performance.now(), up = st.ratio + cfg.upStep;
if (m > t * 1.15 && st.ratio > cfg.min + 0.001) { st.failAt = st.ratio; st.failT = now; st.failEst = est; return apply(st, Math.max(cfg.min, st.ratio - cfg.downStep), 1); }
const fresh = now - st.failT < 20000, head = m <= t * 0.6;   // stale evidence is a different machine; 40% under budget is a faster one
const proven = up <= st.failAt - 0.001 || (fresh && est * 1.03 >= st.failEst);   // memory: aim elsewhere, or show the ratio bought nothing
const yes = m <= est * 1.03 && est <= t * 1.10 && st.ratio < c - 0.001 && (head || proven);
st.ok = yes ? st.ok + 1 : 0;                         // 2 windows must agree: one lucky window cannot climb
return yes && st.ok > 1 ? apply(st, Math.min(c, up), 1) : 0;
}
function tick(rig, dt) {
if (!rig || !rig.renderer || rig.dead) return;
let st = rig.gp;
if (!st) {
st = rig.gp = { r: rig, buf: 0, srt: 0, n: 0, i: 0, f: 0, skip: 12, t0: -1e9, at: 0, ratio: 0, steps: 0, m: 0, est: 0, ok: 0, failAt: 1e9, failT: -1e9, failEst: 0 };
live.push(st); st.ratio = fixed > 0 ? fix(fixed) : ceiling();
if (fixed > 0 || cfg.max > 0 || policy()) apply(st, st.ratio, 0);   // explicit config or a lowering tier lands once; the AUTO/high path calls nothing at all
}
st.tIn = performance.now(); if (window.GEM_PERF_HUD) window.GEM_PERF_HUD.frame(rig, st, st.m);   // HUD start clock; the panel self-throttles
st.f++; if (st.f <= st.skip || !rig.w || !rig.h) return;   // 12 frames at start, 8 after a step: the realloc is not a signal
if (!st.buf) { const n = cfg.window > 1 ? Math.round(cfg.window) : 30; st.buf = new Float32Array(n); st.srt = new Float32Array(n); }
st.buf[st.i] = Math.min(Math.max(dt || 0, 0) * 1000, 50);
st.i = (st.i + 1) % st.buf.length;
if (st.n < st.buf.length) st.n++;
if (fixed > 0 || st.n < st.buf.length || st.f - st.at < 6) return;   // a FULL window only: no partial-window decision
st.at = st.f;
const now = performance.now();
stats(st, st.buf.length > 7 ? 3 : 0);
if (now - st.t0 < cfg.cooldownMs) return;
decide(st);
}
function set(p) {
merge(p); fixed = QF;                                // a persisted object replaces a bare-number gemDpr; the URL still wins
try { window.localStorage.setItem(LS, JSON.stringify(cfg)); } catch (e) { }
for (let i = 0; i < live.length; i++) { const st = live[i], t = fixed > 0 ? fix(fixed) : clamp(st.ratio);
st.buf = 0, st.srt = 0, st.n = 0, st.i = 0, st.ok = 0, st.failAt = 1e9, st.failT = -1e9, st.skip = st.f + 8; if (fixed > 0 || t !== st.ratio) apply(st, t, 0); }
return config();
}
window.GEM_PERF = { tick: tick, config: config, set: set, pr: pr, cap: ceiling, tier: function () { return TIER; }, tierTable: function () { return TT; }, phone: function () { return PHONE; } };
boot();
if (param('gemtimer') === '1' && window.GEM_PERF_TIMER_EXT) window.GEM_PERF_TIMER_EXT.arm(window.GEM_PERF);
})();
