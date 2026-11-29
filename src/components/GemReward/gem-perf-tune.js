/* ADAM/SHARED — src/components/GemReward/gem-perf-tune.js · quality tuning sheet for the fullscreen gem */
// [plan:2026-11-28_210000-gem-mobile-fidelity.md#task-7] · header = tier · buffer@ratio · live med; each row's right cell = the ms that row costs above its floor.
// — Phone-only: a coarse pointer or a viewport under 700 px shows the tune pill; ?gemquality=full hides it on a phone, ?gemquality=tuned on desktop.
// — `high` hides the affordance too — read defensively from GEM_PERF.tier()/tierTable() (the tier lane's frozen API, may land after this file): absent reads '' and hides nothing.
// — Optics and bloom apply on every input; GEM_PERF.set + the gemTune write are debounced 120 ms and flushed on change, so a drag reallocates the buffer once, not per event.
// — A stored tune is re-applied when GEM_BLOOM becomes ready — a bounded poll, because the one-shot setTimeout(push, 0) could fire before the
// — bloom API existed and open() then adopted the live `true` over a stored bloomOn:0. Taps/bounce/bloom shares are the bloom-on split from
// — .hermes/evals/2026-11-28-gem-mobile-fidelity/budget.json, priced off the live median. Inert without #gem-screen — no pill, no timer.
// — Export map: window.GEM_PERF_TUNE { open, close, value, json } · sheet markup/JSON in gem-perf-tune-ext.js (load that first).
(function () {
const W = window, D = document, LS = 'gemTune', QS = String((W.location && W.location.search) || ''), DEB = 120;
const num = function (v, d) { const n = parseFloat(v); return isFinite(n) ? n : d; }, cl = function (v, a, b) { return Math.max(a, Math.min(b, v)); };
const qv = function (k) { const m = QS.match(new RegExp('[?&]' + k + '=([^&]*)')); return m ? m[1] : ''; };
const QUAL = qv('gemquality'), URLDPR = num(qv('gemdpr'), 0);
const GATE = QUAL === 'tuned' || (QUAL !== 'full' && ((W.matchMedia && W.matchMedia('(pointer:coarse)').matches) || W.innerWidth < 700));
const S = { taps: 3, bounce: 5, bloomOn: true, bloomIntensity: 0.32, dpr: 0 }, K = { taps: [1, 3], bounce: [1, 5], amt: [0, 0.5], dpr: [1, 2] };
const SH = { march: 0.52, bloom: 0.33, comp: 0.02 };   // bloom-on frame split: interior bounce scan · bloom chain · composite — budget.json
let btn = 0, sheet = 0, head = 0, iv = 0, pend = 0, rows = [], dirty = 0, lastDpr = -1, applied = 0, poll = 0, dl = 0, had = 0;
const X = function () { return W.GEM_PERF_TUNE_EXT || 0; }, store = function () { try { W.localStorage.setItem(LS, JSON.stringify(S)); } catch (e) { } };
const stop = function (e) { if (e && e.stopPropagation) e.stopPropagation(); };
function tier() { const P = W.GEM_PERF; try { if (P && typeof P.tier === 'function') { const t = P.tier(); if (t) return String(t); } const b = P && typeof P.tierTable === 'function' ? P.tierTable() : 0, c = P && P.config ? P.config() : 0, n = c && c.tier ? String(c.tier) : ''; return b && n && b[n] ? n : (n || ''); } catch (e) { return ''; } }
const blocked = function () { return tier() === 'high' && QUAL !== 'tuned'; };
const ready = function () { const B = W.GEM_BLOOM; return !!(B && typeof B.set === 'function' && typeof B.on === 'function'); };
function reapply() {          // — land the stored tune once the bloom API is real; a bounded 120 ms poll, cleared the moment it lands
if (ready()) { applied = 1; if (poll) { W.clearInterval(poll); poll = 0; } W.setTimeout(function () { push(0); }, 0); return 1; }
if (!poll && W.setInterval) { dl = (W.Date ? W.Date.now() : 0) + 12000; poll = W.setInterval(function () { (W.Date ? W.Date.now() : 0) > dl ? (W.clearInterval(poll), poll = 0) : reapply(); }, DEB); } return 0; }
function load() { let o = 0;
try { o = JSON.parse((W.localStorage && W.localStorage.getItem(LS)) || 'null'); } catch (e) { o = 0; }
if (!o) return 0;
S.taps = Math.round(cl(num(o.taps, 3), 1, 3)); S.bounce = Math.round(cl(num(o.bounce, 5), 1, 5));
S.bloomOn = !(o.bloomOn === false || o.bloomOn === 0 || o.bloomOn === '0' || o.bloomOn === 'false');   // a stored 0 is OFF — `0 !== false` was the lost-bloom bug
S.bloomIntensity = cl(num(o.bloomIntensity, 0.32), 0, 0.5); S.dpr = cl(num(o.dpr, 0), 0, 2); return 1; }
function persist() {
if (pend) { W.clearTimeout(pend); pend = 0; }
// — a taps/bounce/bloom change must NOT touch the controller: gem-perf set() wipes every live window + 8 frames of skip, so the readout would blank
// — for ~8 s on a slow phone. The ratio is written only when it actually moved.
try { const P = W.GEM_PERF; if (P && P.set && (dirty || S.dpr !== lastDpr)) P.set(S.dpr > 0 ? { min: S.dpr, max: S.dpr } : { min: 1, max: 0 }); store(); } catch (e) { }
lastDpr = S.dpr; dirty = 0; }
function push(live) { try {
const O = W.GEM_OPTICS, B = W.GEM_BLOOM;
if (O && O.set && O.apply) { const d = O.dump ? O.dump() : {}; Object.keys(d).forEach(function (n) { O.set(n, { fire: { taps: S.taps }, reflect: { bounce: S.bounce } }); }); O.apply(); }
if (B) { if (B.set) B.set(S.bloomOn); B.intensity = S.bloomIntensity; } } catch (e) { }
if (ready()) applied = 1; else reapply();
if (live) { if (pend) W.clearTimeout(pend); pend = W.setTimeout(persist, DEB); } else persist();
tick(); }
function stats() { const L = (W.GEM3D && W.GEM3D.rigs) || []; let r = 0, a = 0;
for (let i = 0; i < L.length; i++) { const q = L[i]; if (!q || !q.renderer) continue; if (!r && q.canvas && q.canvas.closest && q.canvas.closest('#gem-screen')) r = q; if (!a) a = q; }
r = r || a; const st = r && r.gp, m = st ? num(st.m, 0) : 0; let pr = r && W.GEM_PERF && W.GEM_PERF.pr ? num(W.GEM_PERF.pr(r), 0) : 0; if (!pr && st) pr = num(st.ratio, 0);
const el = r && r.renderer && r.renderer.domElement, w = el ? el.width | 0 : 0, h = el ? el.height | 0 : 0;
return { med: m, fps: m > 0 ? Math.round(1000 / m) : 0, ratio: pr, w: w, h: h }; }
function cost(s) {          // — ms each row spends above its floor at the current value: taps/bounce split the march, bloom the chain, dpr r²
const on = S.bloomOn, base = s.med > 0 ? (on ? s.med : s.med / (1 - SH.bloom)) : 0, n = base * SH.march * S.taps * S.bounce / 15, r = s.ratio > 0 ? s.ratio : (S.dpr > 0 ? S.dpr : 1);
return { taps: n * (S.taps - 1) / S.taps, bounce: n * (S.bounce - 1) / S.bounce, bloom: on ? s.med * SH.bloom : 0, amt: s.med * SH.comp * S.bloomIntensity / 0.5, dpr: s.med * (1 - 1 / (r * r)) }; }
function tick() { const s = stats(), m = s.med > 0 ? s.med.toFixed(1) + 'ms' : '—', f = s.fps ? s.fps + 'fps' : '—', c = cost(s);
if (head) head.textContent = (tier() || '—') + ' · ' + (s.w > 0 ? s.w + '×' + s.h + (s.ratio > 0 ? '@' + (+s.ratio.toFixed(2)) : '@auto') : 'buf —') + ' · med ' + m + ' · ' + f;
for (let i = 0; i < rows.length; i++) { const v = c[rows[i].k] || 0; rows[i].ro.textContent = v > 0.05 ? '-' + v.toFixed(1) + 'ms' : '0.0ms'; rows[i].ro.title = 'ms this row costs above its floor'; } }
function sync() { for (let i = 0; i < rows.length; i++) { const r = rows[i], k = r.k;
if (k === 'dpr' && URLDPR > 0) { r.inp.value = cl(URLDPR, 1, 2); r.val.textContent = 'url'; continue; }
if (k === 'dpr' && S.dpr <= 0) { r.inp.value = 1; r.val.textContent = 'auto'; continue; }
r.inp.value = k === 'taps' ? S.taps : k === 'bounce' ? S.bounce : k === 'bloom' ? (S.bloomOn ? 1 : 0) : k === 'amt' ? S.bloomIntensity : S.dpr;
r.val.textContent = k === 'bloom' ? (S.bloomOn ? 'on' : 'off') : k === 'amt' || k === 'dpr' ? (+r.inp.value).toFixed(2) : String(Math.round(+r.inp.value)); }
tick(); }
function set(k, v) { if (k === 'bloom') S.bloomOn = !(v < 0.5); else if (k === 'auto') { S.dpr = 0; dirty = 1; }
else { const b = K[k], n = cl(v, b[0], b[1]); S[k === 'amt' ? 'bloomIntensity' : k] = k === 'taps' || k === 'bounce' ? Math.round(n) : n; if (k === 'dpr') dirty = 1; }
push(k === 'auto' ? 0 : 1); sync(); }
function value() { return { taps: S.taps, bounce: S.bounce, bloomOn: !!S.bloomOn, bloomIntensity: Math.round(S.bloomIntensity * 100) / 100, dpr: S.dpr, tier: tier() }; }
function json() { const x = X(), v = value(); return x ? x.json(v, stats(), W.navigator && W.navigator.userAgent) : JSON.stringify(v); }
function build() { const x = X(), ov = D.getElementById('gem-screen');
if (sheet || !ov || !x) return sheet;
const r = x.sheet({ note: URLDPR > 0 ? '?gemdpr=' + URLDPR + ' fixes the ratio — the dpr slider cannot move it.' : '', lockDpr: URLDPR > 0, onInput: set, text: json, onClose: close, onAuto: function () { set('auto', 0); } });
sheet = r.node; head = r.head; rows = r.rows; rows.forEach(function (q) { q.inp.addEventListener('change', persist); });
return sheet; }
function open() { if (!GATE || blocked() || !build()) return; const ov = D.getElementById('gem-screen'); if (!ov) return;
try { ov.appendChild(sheet); } catch (e) { return; }
if (applied || !had) { const B = W.GEM_BLOOM; if (B && B.on) S.bloomOn = !!B.on(); if (B && typeof B.intensity === 'number') S.bloomIntensity = cl(B.intensity, 0, 0.5); }   // live wins only after a stored tune landed
push(0); sync(); if (iv) W.clearInterval(iv); iv = W.setInterval(tick, 500); }
function close() { if (iv) { W.clearInterval(iv); iv = 0; }
if (pend) persist();                                  // a flush still owed is written, not dropped
if (sheet && sheet.parentNode) { try { sheet.parentNode.removeChild(sheet); } catch (e) { } } }
function pill() {
if (!GATE || blocked()) return;
const ov = D.getElementById('gem-screen');
if (!ov || !ov.classList.contains('overlay--open') || ov.querySelector('.gem-tune-btn')) return;
btn = D.createElement('button'); btn.type = 'button'; btn.className = 'gem-tune-btn'; btn.textContent = 'tune';
btn.style.cssText = 'position:absolute;top:10px;right:92px;z-index:2147483647;font:600 11px/1 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.06em;padding:8px 11px;border-radius:99px;border:1px solid rgba(255,255,255,.42);background:rgba(0,0,0,.58);color:white;cursor:pointer;-webkit-tap-highlight-color:transparent';
btn.addEventListener('pointerdown', stop); btn.addEventListener('click', function (e) { stop(e); open(); });
ov.appendChild(btn); }
function watch() { const ov = D.getElementById('gem-screen');
if (!ov || !W.MutationObserver) return;
new W.MutationObserver(function () { if (ov.classList.contains('overlay--open')) pill(); else close(); }).observe(ov, { attributes: true, attributeFilter: ['class', 'hidden'] });
pill(); }
W.GEM_PERF_TUNE = { open: open, close: close, value: value, json: json };
D.addEventListener('click', function (e) { const t = e && e.target; if (t && t.closest && t.closest('[data-overlay-target="gem-screen"]')) W.setTimeout(pill, 60); }, true);
if ((had = load()) && GATE) { if (ready()) { applied = 1; W.setTimeout(function () { push(0); }, 0); } else reapply(); }
// — lastDpr starts at the controller's own state, so opening the sheet with an unchanged ratio calls GEM_PERF.set zero times.
try { const g = W.GEM_PERF && W.GEM_PERF.config && W.GEM_PERF.config(); lastDpr = g && g.max > 0 ? g.max : 0; } catch (e) { lastDpr = 0; }
watch(); })();
