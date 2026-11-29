/* ADAM/SHARED — src/components/GemReward/gem-sprite.js · turntable sprite, opt-in only (Task 18, gate Task 19, opt-in Task 20) */
// [plan:2026-11-28_210000-gem-mobile-fidelity.md#phase-5] · quad billboard over public/gem-turn.bin (4 yaw × 45° period × 5 tilt × 4 stones, 320², straight alpha, lossless).
// Yaw is the rig's own group.rotation.y (cat.spin·t) folded into the header's grid.yaw_period_rad: f = ((yaw mod period)/step) mod YN, so yaw 45° IS frame 0.
// The two nearest yaw frames blend with a weight linear in angle (the Task 18 contract; re-adopted in Task 19b — the old ±0.25 band's 0.27-weight jump
// measured 2.77× the live build's own frame-to-frame motion at that step). Tilt stays bilinear; bob moves the quad; floors stay live.
// — Upload window: only the 2 yaw × 2 tilt frames under the pose are resident (LRU cap 8 ≈ 3.2 MB); the full grid is 80 × 409,600 B = 31 MB/stone, never uploaded.
// — Bytes by index offset: one stone-range fetch, one decode per frame. OPT-IN ONLY (?gemsprite=1; =0 off; no tier enables it) — composite REJECT at matched 320 SwiftShader (weighted 0.4723, vetoes girdle_band + rim_aliasing). Missing header/atlas = silent no-op; draws after the bloom composite via renderer.__gemOrig, premultiplied (rgb·a) · GEM_SPRITE.stat(rig) · no per-frame allocation.
(function () {
const T = window.THREE, QS = String((window.location && window.location.search) || ''), CAP = 8;
const par = function (k) { const m = QS.match(new RegExp('[?&]' + k + '=([^&]*)')); return m ? m[1] : ''; };
const SPQ = par('gemsprite');
const on = SPQ === '1';   // opt-in ONLY: the entry tier no longer turns it on (composite REJECT); gemsprite=0 and any other value are off
const still = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
let ready = 0, head = 0, YN = 32, TN = 5, TL0 = -0.14, TGW = 0.07, PER = Math.PI * 2, ST = Math.PI * 2 / 32, cell = {}, tex = new Map(), pend = {}, buf = {}, rigs = [];
const api = { on: on, still: still, keep: 0, ready: function () { return ready; }, stat: function () { return { on: on ? 1 : 0, ready: ready }; } };
window.GEM_SPRITE = api; if (!T || !on) return;
const VERT = 'varying vec2 vUv; void main(){ vUv = vec2(uv.x, 1.0 - uv.y); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }';
const FRAG = 'uniform sampler2D uA; uniform sampler2D uB; uniform sampler2D uC; uniform sampler2D uD; uniform vec4 uW; varying vec2 vUv;\n' +
'vec4 sr(vec4 c) { return vec4(c.rgb * c.a, c.a); }   // straight alpha → premultiplied at the sample (F17.4b)\n' +
'void main() { vec4 c = sr(texture2D(uA, vUv)) * uW.x;\n#if STILL\n#else\n' +
'c += sr(texture2D(uB, vUv)) * uW.y + sr(texture2D(uC, vUv)) * uW.z + sr(texture2D(uD, vUv)) * uW.w;\n#endif\n' +
'gl_FragColor = c; if (c.a < 0.0039) discard; }';
const mat = new T.ShaderMaterial({ defines: { STILL: still ? 1 : 0 }, vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthTest: false, depthWrite: false, premultipliedAlpha: true, blending: T.CustomBlending, uniforms: { uA: { value: null }, uB: { value: null }, uC: { value: null }, uD: { value: null }, uW: { value: new T.Vector4(1, 0, 0, 0) } } });
mat.blendSrc = mat.blendSrcAlpha = T.OneFactor; mat.blendDst = mat.blendDstAlpha = T.OneMinusSrcAlphaFactor;
const getJ = function (u) { return fetch(u).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }; const wake = function () { for (let i = 0; i < rigs.length; i++) { const r = rigs[i]; if (r.renderer && !r.gone && (still || !r.raf)) r.renderer.render(r.scene, r.camera); } };
const rng = function (s) {   // one byte-range fetch per stone (1.1-1.4 MB), never the 5.2 MB multi-stone atlas
if (buf[s]) return buf[s]; const a = cell[s][0], b = cell[s][1], end = b.offset + b.length;
buf[s] = fetch('/public/gem-turn.bin', { headers: { Range: 'bytes=' + a.offset + '-' + (end - 1) } }).then(function (r) { return r.ok ? r.arrayBuffer() : null; })
.then(function (ab) { if (!ab) return null; const u8 = new Uint8Array(ab); return { u8: u8, base: u8.length === end - a.offset ? a.offset : 0 }; })   // base = absolute offset of u8[0]: a.offset on a 206, 0 on a 200
.catch(function () { return null; }); return buf[s]; };
const ask = function (s, t, y) {   // decode → upload one frame: the ONLY path that ever puts a tile on the GPU
const k = s + ':' + t + ':' + y, rec = cell[s] && cell[s][2][t * YN + y];
if (!rec || tex.has(k) || pend[k]) return; pend[k] = 1;
rng(s).then(function (b) { if (!b) return;
const blob = new Blob([b.u8.subarray(rec.offset - b.base, rec.offset - b.base + rec.length)], { type: 'image/webp' }); return createImageBitmap(blob).then(function (bm) {
const tx = new T.Texture(bm); tx.minFilter = tx.magFilter = T.LinearFilter; tx.generateMipmaps = false; tx.colorSpace = T.NoColorSpace; tx.flipY = false; tx.needsUpdate = true; tex.set(k, { t: tx, b: bm });   // ImageBitmap rows are top-down: the vertex stage flips v
const it = tex.keys();   // recycle oldest-first, never one of the four the pose is showing
for (let n = it.next(); !n.done && tex.size > CAP; n = it.next()) {
if (api.keep && api.keep.indexOf(n.value) >= 0) continue;
const e = tex.get(n.value); try { e.t.dispose(); e.b.close(); } catch (x) { } tex.delete(n.value); }
ready = 1; wake(); });
}).catch(function () { }).then(function () { delete pend[k]; }); };
const fit = function (rig) {   // exact bake framing: the quad's world height IS the camera's frustum height at the quad's own plane
const g = rig.group, geo = g && g.children[0] && g.children[0].geometry, cm = rig.camera;   // — so a 320 px tile lands 1:1 in a 320 px buffer
if (!geo || !cm) return 0; if (!geo.boundingBox) geo.computeBoundingBox(); const bb = geo.boundingBox, h = Math.max(bb.max.y - bb.min.y, 0.001);
const st = rig.__spr || (rig.__spr = { mesh: new T.Mesh(new T.PlaneGeometry(1, 1), mat), scene: new T.Scene() });
st.lookY = (bb.max.y + bb.min.y) / 2 - h * 0.02;   // the stage camera's own lookAt point
st.size = 2 * cm.position.distanceTo(new T.Vector3(0, st.lookY + (rig.dropY || 0), 0)) * Math.tan(cm.fov * Math.PI / 360);
st.mesh.frustumCulled = false; st.scene.add(st.mesh); return 1; };
const step = function (rig, st, cm) { if (!head || !st) return 0;
const g = rig.group, s = (rig.canvas.dataset && rig.canvas.dataset.gem) || head.grid.stones[0];
let yaw = g.rotation.y % PER; if (yaw < 0) yaw += PER;   // period-aware: the 4 views repeat every 45 deg, so yaw 45 maps to frame 0
const f = ((yaw / ST) % YN + YN) % YN, ft = (Math.max(TL0, Math.min(TL0 + TGW * (TN - 1), g.rotation.x)) - TL0) / TGW, fr = f - Math.floor(f);
const k0 = (still ? Math.round(f) : Math.floor(f)) % YN, wy = still ? 0 : fr;   // weight linear in angle; reduced motion binds one whole frame
const t0 = Math.max(0, Math.min(TN - (still ? 1 : 2), still ? Math.round(ft) : Math.floor(ft))), wt = still ? 0 : Math.min(1, Math.max(0, ft - t0));
const k1 = (k0 + 1) % YN, t1 = still ? t0 : t0 + 1; const K = [s + ':' + t0 + ':' + k0, s + ':' + t0 + ':' + k1, s + ':' + t1 + ':' + k0, s + ':' + t1 + ':' + k1];
const W = still ? [1, 0, 0, 0] : [(1 - wt) * (1 - wy), (1 - wt) * wy, wt * (1 - wy), wt * wy];   // wy = 0 only when reduced motion binds a whole frame
api.keep = K; if (!still) { ask(s, t0, (k0 + 2) % YN); ask(s, t0, (k0 + 3) % YN); }   // lookahead: the two frames the spin reaches next
for (let i = 0; i < 4; i++) if (!tex.has(K[i])) {   // not resident yet: ask, and stand in with the nearest resident frame
const y = i % 2 ? k1 : k0, t = i < 2 ? t0 : t1, pre = s + ':' + t + ':';
ask(s, t, y); let alt = 0;
for (let d = 1; d <= YN && !alt; d++) if (tex.has(pre + (y + d) % YN)) alt = pre + (y + d) % YN;
if (!alt) { const it = tex.keys(); for (let n = it.next(); !n.done; n = it.next()) if (n.value.indexOf(s + ':') === 0) { alt = n.value; break; } }
if (alt) K[i] = alt; }
if (!tex.has(K[0])) return 0;
const u = mat.uniforms; u.uA.value = tex.get(K[0]).t; u.uW.value.set(W[0], W[1], W[2], W[3]);
if (!still) { u.uB.value = tex.get(K[1]).t; u.uC.value = tex.get(K[2]).t; u.uD.value = tex.get(K[3]).t; }
st.mesh.quaternion.copy(cm.quaternion);   // billboard: the tile is a screen-space render of this camera's frustum
st.mesh.scale.set(st.size, st.size, 1);
st.mesh.position.set(0, st.lookY + (rig.dropY || 0) + g.position.y, 0); return 1; };   // bob translates the quad; the page owns the background
const wrap = function (rig) {
const r = rig.renderer; if (!r || r.__gemSprite || !rig.group || !fit(rig)) return 0;
if (window.GEM_BLOOM && !r.__gemBloom && (rig.__sprWait = (rig.__sprWait || 0) + 1) < 12) return 0;   // stay outside bloom's wrapper
r.__gemSprite = 1;
const orig = r.render, raw = r.__gemOrig || r.render;
r.render = function (sc, cm) {
const n = step(rig, rig.__spr, cm);           // 0 until a frame is resident: step() is also the prefetch that loads it
if (rig.group) rig.group.visible = !n;        // the sprite replaces the stone draw; the floors stay live
orig.call(r, sc, cm); if (!n) return;
r.setRenderTarget(null); const ac = r.autoClear; r.autoClear = false;
raw.call(r, rig.__spr.scene, cm);            // after the bloom composite: the tile is already tone-mapped and sRGB
r.autoClear = ac; };
rigs.push(rig); step(rig, rig.__spr, rig.camera); return 1; };   // kick the first prefetch: nothing else asks until a frame is resident
const poll = function () { if (!head) return; const L = (window.GEM3D && window.GEM3D.rigs) || []; for (let i = 0; i < L.length; i++) wrap(L[i]); };
api.stat = function (rig) { const st = rig && rig.__spr;
return { on: on ? 1 : 0, still: still ? 1 : 0, ready: ready, yaw: YN, tilt: TN, res: head ? ((head.tile && head.tile.w) || Number(head.tile) || 0) : 0, tex: tex.size, cap: CAP, bound: still ? 1 : 4, size: st ? Math.round(st.size * 1e4) / 1e4 : 0, keep: api.keep || [] }; };
getJ('/public/gem-turn.json').then(function (H) {
if (!H || !H.index || !H.index.length || !H.tile || !H.grid) return null;   // silent no-op: no header, no sprite
YN = H.grid.yaw_steps | 0; TN = H.grid.tilt_steps | 0; PER = +H.grid.yaw_period_rad > 0 ? +H.grid.yaw_period_rad : Math.PI * 2;
ST = +H.grid.yaw_step_rad > 0 ? +H.grid.yaw_step_rad : PER / YN; if (ST > PER) ST = PER / YN;   // fallbacks keep a 32-frame full-turn atlas working
TL0 = H.grid.tilt_rad[0]; TGW = (H.grid.tilt_rad[TN - 1] - TL0) / (TN - 1);
if (YN < 2 || TN < 2) return null;
for (let i = 0; i < H.index.length; i++) { const x = H.index[i], s = x.stone;
if (!cell[s]) cell[s] = [x, x, []];
cell[s][1] = x; cell[s][2][x.tilt * YN + x.yaw] = x; }
head = H; poll(); wake(); return 1;
}).catch(function () { });
poll(); setInterval(poll, 400); if (document.addEventListener) document.addEventListener('ds:doc', poll);
})();
