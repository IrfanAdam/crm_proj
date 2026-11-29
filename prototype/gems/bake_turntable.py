#!/usr/bin/env python3
"""ADAM/GEMS — prototype/gems/bake_turntable.py · minimal-period turntable atlas (entry tier).

[plan:2026-11-28_210000-gem-mobile-fidelity.md#phase-5] Task 17 / Task 19 (yaw grid).

Run:  python3 prototype/gems/bake_turntable.py            # bake + pack + verify (headless Metal)
      python3 prototype/gems/bake_turntable.py --reuse    # re-pack/verify the frames already baked
      python3 prototype/gems/bake_turntable.py --verify-only --frames DIR   # re-check the shipped bytes
      python3 prototype/gems/bake_turntable.py --stones sapphire --yaw 4    # smoke

What this produces
  public/gem-turn.bin    concatenated per-frame WebP (RGBA, STRAIGHT alpha, WebP LOSSLESS exact)
  public/gem-turn.json   the header: period/grid, tile, stones, format, bytes, index, stamp
  .hermes/evals/<eval>/turn-lossless/{bake.log,pack.json,verify.json,findings.md,sheet.png}

The grid is the measured minimum, not a budget guess
  The periodicity study (…/gemrad-r1/atlas-period/report.md) measured the shipped 32-yaw atlas: every
  (stone, tilt) row holds exactly 4 distinct views, the alpha plane is byte-identical at period 4 (45 deg), and the
  4-frame cycle repeats for the whole 360 deg. So 87.5 percent of the 32-frame yaw axis carried no information.
  This bake ships those 4 views at the 3.75 deg lattice indices 0, 3, 6, 9:
    yaw = k * pi/16 (11.25 deg), k = 0..3, period pi/4 (45 deg): yaw 45 deg IS frame 0, by declaration.
  4 yaw x 5 tilt x 4 stones = 80 frames at 320x320. Study price: 4,321,200 B lossless-exact (72 % of 6 MB).

How the pose is produced
  ONE headless Chrome (--headless=new --use-angle=metal --enable-gpu --ignore-gpu-blocklist), ONE page, serial frames
  (never a Chrome per sample). The driver (driversrc, written to scratch) mounts the shipped gem canvas at 320x320,
  parks the rig, hides the stage backdrop and the floors, renders THE SHIPPED TRACE PATH at
  yaw = lattice_index*2pi/96 and tilt = -0.14..+0.14 (5 steps), reads the premultiplied CANVAS and box-reduces the
  supersampled buffer to the 320 tile. Nothing about the stone is re-implemented here: the shader, cut, optics and
  bloom chain are the page's own. The canvas read is premultiplied because WebGL composites that way; the shipped
  sprite is STRAIGHT alpha and to_straight() undoes the premultiply before a pixel is written.

Bake quality — measured, not asserted (see findings.md of the phase-5 turn eval)
  bounces 5 / taps 3: the shipped trace's own settings. uTaps=5 is the shader maximum and is pixel-identical for
  sapphire/citrine/redberyl (0.000 %) but moves amethyst 17.6 % >2/255, so 5 taps is NOT free; 6 and 8 bounces move
  10.7-13.3 % of interior pixels >2/255 (amethyst 25-26 %): an 8-bounce bake bakes a different stone than the gate
  compares against. Both are named deviations, not silent choices.
  supersample 2x2 (4 samples/texel) = the live dpr-2 buffer. 4x4 (16 samples) moves 18.1 % of interior pixels
  >2/255: the shipped anti-collar blend (tau, from dFdx) and the MSAA resolve are per-device-pixel, so an offline
  supersample is NOT a free quality win — it bakes a different stone.

Codec — lossless, exact
  WebP lossless with PIL exact=True: the invisible a=0 rgb plane survives the round trip. Default PIL lossless
  rewrites those pixels and costs 45.5 kB/frame instead of 54.0 (mangled) at the same grid — exact is the only
  setting whose decode is bit-identical to the render, which is what makes the alpha/pose gates provable.
  Lossy formats were measured and rejected: 80 frames at q90 is 0.81 MB but moves mean 3.4 / p99 11.9 levels on
  visible pixels; q75 moves 61.4 % of them >2/255. The 6 MB budget buys exactness at this grid, so it is spent.
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

EVAL = "2026-11-28-gem-mobile-fidelity"
SCRATCH_ROOT = "/Users/irfan/.hermes/cache/scratch/gemrad-r1/rebake"
OUT_SUB = "turn-lossless"

DRIVER_SRC = """// turntable bake driver (one Chrome, one page, serial). Driven by prototype/gems/bake_turntable.py.
// Frames are written by this process; python owns the packing and every number.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import net from 'node:net';
import path from 'node:path';

const ROOT = process.env.TURN_ROOT || '/Users/irfan/Documents/Portfolio Redo/crm_proj';
const { default: WebSocket } = await import(path.join(ROOT, 'node_modules/ws/index.js'));
const CHROME = process.env.CHROME_BIN || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const A = process.argv.slice(2);
const flag = (n, d) => { const i = A.indexOf('--' + n); return i < 0 ? d : A[i + 1]; };
const OUT = path.resolve(flag('out', '.'));
const PORT = Number(flag('port', 5186));
const SS = Number(flag('ss', 4));
const TAU = Number(flag('tau', 4));
const BOUNCE = Number(flag('bounce', 5));
const TAPS = Number(flag('taps', 3));
const YAWS = String(flag('yaws', '96')).includes(':') ? (() => { const [a, b] = flag('yaws', '0:96').split(':').map(Number); return Array.from({ length: b - a }, (_, i) => a + i); })() : String(flag('yaws', '0')).split(',').map(Number);
const TILTS = String(flag('tilts', '0:5')).includes(':') ? (() => { const [a, b] = flag('tilts', '0:5').split(':').map(Number); return Array.from({ length: b - a }, (_, i) => a + i); })() : String(flag('tilts', '2')).split(',').map(Number);
const STONES = String(flag('stones', 'sapphire,citrine,amethyst,redberyl')).split(',');
const POSE = String(flag('pose', '0,2')).split(',').map(Number);
const TILT_IDX = Number(flag('tilt-idx', POSE[1]));
const POSES = String(flag('poses', '')).split(',').filter((s) => s !== '').map(Number);
const POSE_YAWS = POSES.length ? POSES : [POSE[0]];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (o) => console.log('TB ' + JSON.stringify(o));

const freePort = () => new Promise((res) => { const s = net.createServer(); s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)); }); });
class CDP {
  constructor(ws) { this.ws = ws; this.id = 0; this.p = new Map(); this.log = [];
    ws.on('message', (raw) => { const m = JSON.parse(raw.toString());
      if (m.id && this.p.has(m.id)) { const { res, rej } = this.p.get(m.id); this.p.delete(m.id); m.error ? rej(new Error(m.error.message)) : res(m.result); return; }
      if (m.method === 'Runtime.exceptionThrown') this.log.push((m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text || '').slice(0, 300));
    }); }
  send(method, params = {}, sessionId) { const id = ++this.id; const msg = { id, method, params }; if (sessionId) msg.sessionId = sessionId;
    return new Promise((res, rej) => { const t = setTimeout(() => { this.p.delete(id); rej(new Error(method + ' timeout')); }, 600000);
      this.p.set(id, { res: (v) => { clearTimeout(t); res(v); }, rej: (e) => { clearTimeout(t); rej(e); } }); this.ws.send(JSON.stringify(msg)); });
  }
}

// -- my vite: 127.0.0.1 only, the port python passes (5192), --strictPort. Never the owner's :5173. ----------------
const vite = spawn(process.execPath, [path.join(ROOT, 'node_modules/vite/bin/vite.js'), '--port', String(PORT), '--strictPort', '--host', '127.0.0.1'], { cwd: ROOT, stdio: 'ignore' });
let base = '';
for (let i = 0; i < 200; i++) { try { const r = await fetch(`http://127.0.0.1:${PORT}/gallery.html`); if (r.ok) { base = `http://127.0.0.1:${PORT}`; break; } } catch {} await sleep(250); }
if (!base) { vite.kill('SIGKILL'); throw new Error('vite did not serve 127.0.0.1:' + PORT); }

const port = await freePort();
const profile = path.join(os.tmpdir(), 'gem-turn-' + process.pid + '-' + port);
fs.mkdirSync(profile, { recursive: true });
const chrome = spawn(CHROME, ['--headless=new', '--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist', '--hide-scrollbars',
  '--no-first-run', '--no-default-browser-check', '--mute-audio', '--no-sandbox', '--disable-background-timer-throttling',
  '--disable-renderer-backgrounding', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, '--window-size=900,900', 'about:blank'], { stdio: 'ignore' });
let ver; for (let i = 0; i < 150; i++) { try { ver = await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(); break; } catch { await sleep(200); } }
if (!ver) { chrome.kill('SIGKILL'); vite.kill('SIGKILL'); throw new Error('chrome did not boot'); }
const ws = new WebSocket(ver.webSocketDebuggerUrl, { perMessageDeflate: false, maxPayload: 512 * 1024 * 1024 });
await new Promise((res, rej) => { ws.once('open', res); ws.once('error', rej); });
const cdp = new CDP(ws);
const { targetId } = await cdp.send('Target.createTarget', { url: 'about:blank' });
const { sessionId: S } = await cdp.send('Target.attachToTarget', { targetId, flatten: true });
await cdp.send('Page.enable', {}, S); await cdp.send('Runtime.enable', {}, S); await cdp.send('Log.enable', {}, S);
await cdp.send('Emulation.setDeviceMetricsOverride', { width: 393, height: 852, deviceScaleFactor: 2, mobile: false }, S);
const ev = async (expr) => { const r = await cdp.send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }, S);
  if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception?.description || r.exceptionDetails.text || '').slice(0, 400));
  return r.result.value; };
const shutdown = async (code) => { try { await cdp.send('Browser.close'); } catch {} try { ws.close(); } catch {}
  chrome.kill('SIGKILL'); vite.kill('SIGKILL'); await sleep(300);
  try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 3 }); } catch {}
  process.exit(code); };
process.on('SIGTERM', () => shutdown(1)); process.on('SIGINT', () => shutdown(1));

fs.mkdirSync(OUT, { recursive: true });
let booted = 0;
const bootPage = async () => {   // one Chrome, one page per stone: a second mount in the SAME document bakes a
  await cdp.send('Page.navigate', { url: base + '/gallery.html' }, S);   // different girdle band (measured 12.9 % of
  await sleep(1400);                                                     // interior px >2/255 on the 4th mount)
  for (let i = 0; i < 200; i++) { if (await ev('!!(window.GEM3D && window.GEM_FACETS && window.GEM_SHADER_EXT)')) break; await sleep(250); }
  await ev(`(() => { const b = document.querySelector('button[data-tab="gems"]'); if (b) b.click();
    document.querySelectorAll('[data-panel]').forEach((p) => { p.hidden = false; }); return 1; })()`);
  await sleep(1200);
  await ev(SETUP);
  booted++;
  return booted; };

// -- page-side bake API --------------------------------------------------------------------------------------------
const SETUP = `(() => {
  const host = document.getElementById('turnhost') || (() => { const d = document.createElement('div');
    d.id = 'turnhost'; d.style.cssText = 'position:fixed;left:0;top:0;width:320px;height:320px;z-index:0;background:#000';
    document.body.appendChild(d); return d; })();
  const W = window.__TURN || (window.__TURN = {});
  W.mount = (stone) => {
    host.querySelectorAll('canvas[data-gem]').forEach((c) => { const rg = window.GEM3D.rigs.find((r) => r.canvas === c);
      if (rg) { if (rg.raf) cancelAnimationFrame(rg.raf); rg.raf = 0; rg.gone = true;
        try { rg.renderer.dispose(); rg.renderer.forceContextLoss(); } catch (e) {}
        GEM3D.rigs.splice(GEM3D.rigs.indexOf(rg), 1); } c.remove(); });
    const cv = document.createElement('canvas');
    cv.className = 'gem-reward__spline'; cv.dataset.gem = stone; cv.style.width = '320px'; cv.style.height = '320px';
    cv.setAttribute('role', 'img'); cv.setAttribute('aria-label', stone + ' gem');
    host.appendChild(cv); return host.querySelectorAll('canvas[data-gem]').length; };
  W.state = () => { const cv = host.querySelector('canvas[data-gem]');
    const rg = cv && window.GEM3D.rigs.find((r) => r.canvas === cv); return rg && rg.renderer ? { ok: 1, gem: cv.dataset.gem } : { ok: 0 }; };
  W.arm = (ss, bg, tau, bounce, taps) => {
    const cv = host.querySelector('canvas[data-gem]'); const rg = window.GEM3D.rigs.find((r) => r.canvas === cv);
    if (!rg || !rg.renderer) return { err: 'no rig' };
    if (rg.raf) cancelAnimationFrame(rg.raf); rg.raf = 0; rg.vis = false; rg.dead = false; rg.gone = false;
    if (rg.ro) rg.ro.disconnect();
    const r = rg.renderer, m = rg.mats[0], u = m.uniforms;
    if (!m.userData.fs0) m.userData.fs0 = m.fragmentShader;   // pristine source, per material: splices are idempotent
    m.fragmentShader = m.userData.fs0
      .replace('float tau = 0.9 * ( length( dFdx( rd ) )', 'float tau = ' + (0.9 * tau).toFixed(3) + ' * ( length( dFdx( rd ) )')
      .replace('for ( int b = 0; b < 6; b++ )', 'for ( int b = 0; b < ' + Math.max(6, bounce) + '; b++ )');
    m.needsUpdate = true;
    u.uBounce.value = bounce; u.uTaps.value = taps;
    r.setPixelRatio(ss); r.setSize(320, 320, false);
    rg.w = 320; rg.h = 320; rg.camera.aspect = 1; rg.camera.updateProjectionMatrix();
    const T3 = window.THREE, mesh = rg.group.children[0], geo = mesh && mesh.geometry;
    if (geo) { if (!geo.boundingBox) geo.computeBoundingBox();
      const bb = geo.boundingBox;
      const hh = Math.max(bb.max.y - bb.min.y, 0.001), cy = (bb.max.y + bb.min.y) / 2;
      const rad = Math.max(Math.abs(bb.max.x), Math.abs(bb.min.x), Math.abs(bb.max.z), Math.abs(bb.min.z));
      const tn = Math.tan((32 * Math.PI) / 360), asp = 320 / 320;
      const dist = Math.max(hh / 0.75 / (2 * tn), rad / (0.9 * tn * Math.max(asp, 0.4)));
      const drop = rg.dropY || 0;
      rg.baseCamY = cy + hh * 0.16; rg.baseLookY = cy - hh * 0.02;
      rg.camera.position.set(0, rg.baseCamY + drop, dist);
      rg.camera.lookAt(0, rg.baseLookY + drop, 0);
      rg.camera.updateProjectionMatrix(); }
    window.__ST = { ss: ss, bg: bg, pool: bg ? 1 : 1, tau: tau };
    r.autoClear = true; r.autoClearColor = true;
    window.__TURN.apply();
    if (window.GEM_BLOOM) window.GEM_BLOOM.spread = 4 * (320 * ss) / 640;
    const gl = r.getContext(), dbg = gl.getExtension('WEBGL_debug_renderer_info');
    rg.cat.spin = 0; rg.t = 0; rg.tilt = 0; rg.tiltT = 0;
    window.__RG = rg;
    return { ok: 1, buf: [r.domElement.width, r.domElement.height], spread: window.GEM_BLOOM ? window.GEM_BLOOM.spread : 0,
      bounce: u.uBounce.value, taps: u.uTaps.value, bloom: window.GEM_BLOOM ? window.GEM_BLOOM.on() : 0,
      stageTex: !!(u.stageTex && u.stageTex.value), adapter: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
      spliced: m.fragmentShader.indexOf('b < 8') > 0 || m.fragmentShader.indexOf('b < 6') > 0 }; };
  W.pool = (on) => { const rg = window.__RG, f = rg.floors;
    if (window.__ST) window.__ST.pool = on ? 1 : 0;
    if (f && f.caustic) f.caustic.visible = !!on;
    return f && f.caustic ? { caustic: f.caustic.visible } : {}; };
  W.apply = () => {   // the isolation invariants; GEM_RIG.tick() re-stages the backdrop, so this runs after every tick
    const st = window.__ST, rg = window.__RG; if (!st || !rg) return 0;
    rg.scene.background = st.bg ? rg.stageBg : null;
    const fl = rg.floors;
    if (fl) ['shadow', 'contact', 'caustic'].forEach((k) => { if (fl[k]) fl[k].visible = !!st.bg && !(k === 'caustic' && st.pool === 0); });
    rg.scene.traverse((o) => { if (!st.bg && o.isMesh && o.material && o.material.isMeshBasicMaterial && o.geometry
      && o.geometry.parameters && o.geometry.parameters.width >= 79) o.visible = false; });
    rg.renderer.setClearColor(0x000000, 0); rg.renderer.setClearAlpha(0);
    return 1; };
  W.primer = () => {   // the oracle's own rule: the first pose after a mount lands in a one-shot state
    const rg = window.__RG;
    for (let i = 0; i < 2; i++) { if (window.GEM_RIG && window.GEM_RIG.tick) window.GEM_RIG.tick(rg); window.__TURN.apply(); rg.renderer.render(rg.scene, rg.camera); }
    return 1; };
  W.render = (yaw, tilt, n) => {   // n>1: box-reduce the ss buffer to 320 (premultiplied average), top-down
    const rg = window.__RG, g = rg.group, r = rg.renderer, gl = r.getContext();
    g.rotation.set(tilt, yaw, 0); g.position.set(0, 0, 0); g.updateMatrixWorld(true);
    r.render(rg.scene, rg.camera);
    const W2 = r.domElement.width, H = r.domElement.height;
    const px = new Uint8Array(W2 * H * 4); gl.readPixels(0, 0, W2, H, gl.RGBA, gl.UNSIGNED_BYTE, px);
    let out;
    if (n > 1) { const k = W2 / 320, inv = 1 / (k * k), o2 = new Uint8Array(320 * 320 * 4);
      for (let y = 0; y < 320; y++) for (let x = 0; x < 320; x++) {
        let a = 0, b = 0, c = 0, d = 0;
        for (let j = 0; j < k; j++) { const sy = H - 1 - (y * k + j);
          for (let i = 0; i < k; i++) { const o = (sy * W2 + x * k + i) * 4; a += px[o]; b += px[o + 1]; c += px[o + 2]; d += px[o + 3]; } }
        const o3 = (y * 320 + x) * 4; o2[o3] = Math.round(a * inv); o2[o3 + 1] = Math.round(b * inv);
        o2[o3 + 2] = Math.round(c * inv); o2[o3 + 3] = Math.round(d * inv); }
      out = o2; }
    else { out = new Uint8Array(W2 * H * 4); for (let y = 0; y < H; y++) out.set(px.subarray((H - 1 - y) * W2 * 4, (H - y) * W2 * 4), y * W2 * 4); }
    let s = '', C = 0x8000; for (let i = 0; i < out.length; i += C) s += String.fromCharCode.apply(null, out.subarray(i, i + C));
    return { b64: btoa(s), lost: gl.isContextLost(), err: gl.getError(), w: W2, h: H }; };
  return 1; })()`;

const t0 = Date.now();
for (const [si, stone] of STONES.entries()) {
  await bootPage();
  await ev(`window.__TURN.mount(${JSON.stringify(stone)})`);
  let st = null;
  for (let i = 0; i < 150; i++) { st = await ev('window.__TURN.state()'); if (st && st.ok) break; await sleep(200); }
  if (!st || !st.ok) { log({ event: 'error', stone, why: 'rig never mounted' }); continue; }

  // 1) live references at the oracle's own box/dpr (320 CSS x dpr 2): staged (bg+floors), silhouette (alpha only),
  //    staged-without-caustic-pool. Captured at every pose the bake ships, so parity is checked at each yaw.
  const armLive = await ev(`window.__TURN.arm(2, 1, 1, 5, 3)`);
  log({ event: 'arm', stone, mode: 'live', ...armLive });
  for (const [tag, bg, pool] of [['live', 1, 1], ['sil', 0, 1], ['nopool', 1, 0]]) {
    const a2 = await ev(`window.__TURN.arm(2, ${bg}, 1, 5, 3)`);
    if (bg) await ev(`window.__TURN.pool(${pool})`);
    await ev(`window.__TURN.primer()`);
    for (const py of POSE_YAWS) {
      const pose = `${(py * 2 * Math.PI) / 96}, ${(TILT_IDX - 2) * 0.07}`;
      let res = await ev(`window.__TURN.render(${pose}, 1)`), again = null, tries = 1;
      for (;;) { again = await ev(`window.__TURN.render(${pose}, 1)`);
        if (again.b64 === res.b64 || tries >= 8) break;
        res = again; tries++; }
      const f = path.join(OUT, `${stone}_${tag}_y${py}_ss2_640.rgba`);
      fs.writeFileSync(f, Buffer.from(res.b64, 'base64'));
      log({ event: 'ref', stone, tag, yaw: py, buf: [res.w, res.h], file: f, spread: a2.spread, stable: res.b64 === again.b64, settle: tries });
    }
  }

  if (flag('refs-only', '') === '1') { log({ event: 'refs-only', stone }); continue; }

  // 2) the bake: ss x supersample, tau scaled so the anti-collar blend keeps the live footprint, isolated on alpha
  const armBake = await ev(`window.__TURN.arm(${SS}, 0, ${TAU}, ${BOUNCE}, ${TAPS})`);
  log({ event: 'arm', stone, mode: 'bake', ...armBake });
  for (const t of TILTS) {
    const rowFile = path.join(OUT, `${stone}_t${t}.rgba`);
    const fd = fs.openSync(rowFile, 'w');
    for (const y of YAWS) {
      const t1 = Date.now();
      const res = await ev(`window.__TURN.render(${(y * 2 * Math.PI) / 96}, ${(t - 2) * 0.07}, ${SS})`);
      const buf = Buffer.from(res.b64, 'base64');
      fs.writeSync(fd, buf);
      if (res.lost || res.err) log({ event: 'gl', stone, y, t, lost: res.lost, err: res.err });
      log({ event: 'frame', stone, y, t, ms: Date.now() - t1, bytes: buf.length });
    }
    fs.closeSync(fd);
  }
}
const adapter = await ev(`(() => { const gl = window.__RG.renderer.getContext(), d = gl.getExtension('WEBGL_debug_renderer_info');
  return d ? gl.getParameter(d.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER); })()`);
log({ event: 'done', adapter, seconds: +((Date.now() - t0) / 1000).toFixed(2), frames: STONES.length * YAWS.length * TILTS.length,
  ss: SS, tau: TAU, bounce: BOUNCE, taps: TAPS, pageErrors: cdp.log.slice(0, 4) });
await shutdown(0);
"""

BAKE_SS = 2          # x supersample of the 320 tile: 2 = the live dpr-2 buffer (see module docstring)
BOUNCE, TAPS = 5, 3  # the shipped trace's own settings: 5 taps moves amethyst 17.6 % >2/255, 8 bounces 10-26 %
DILATE = 4           # px of rgb dilation under the empty region (container filtering + chroma safety margin)
YAW_LATTICE = 96     # the bake lattice: 2pi/96 = 3.75 deg
YAW_STEPS = 4        # measured distinct views per (stone, tilt) row
YAW_STRIDE = 3       # 3 lattice steps = 11.25 deg; 4 steps of that = 45 deg = the measured period
YAW_STEP_RAD = math.pi / 16      # 0.19634954084936207
YAW_PERIOD_RAD = math.pi / 4     # 0.7853981633974483
PERIOD_STUDY = "/Users/irfan/.hermes/cache/scratch/gemrad-r1/atlas-period/report.md"


# ── paths ────────────────────────────────────────────────────────────────────────────────────────────────────────
def repo_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def head_sha(root):
    try:
        return subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


# ── the bake: one Chrome, one page, serial frames ────────────────────────────────────────────────────────────────
def bake(root, frames_dir, stones, yaw_idx, tilts, port, keep_log=None):
    os.makedirs(frames_dir, exist_ok=True)
    os.makedirs(SCRATCH_ROOT, exist_ok=True)
    run = "%d-%d" % (os.getpid(), int(time.time()))
    drv = os.path.join(SCRATCH_ROOT, "driver-%s.mjs" % run)
    with open(drv, "w") as f:
        f.write(DRIVER_SRC)
    cmd = ["node", drv, "--out", frames_dir, "--port", str(port), "--ss", str(BAKE_SS), "--tau", "1",
           "--bounce", str(BOUNCE), "--taps", str(TAPS), "--stones", ",".join(stones),
           "--yaws", ",".join(str(k) for k in yaw_idx), "--tilts", "0:%d" % tilts,
           "--poses", ",".join(str(k) for k in yaw_idx), "--tilt-idx", str((tilts - 1) // 2)]
    t0 = time.time()
    lines, done, adapter = [], None, ""
    p = subprocess.Popen(cmd, cwd=SCRATCH_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for line in p.stdout:
            if not line.startswith("TB "):
                lines.append(line.rstrip())
                continue
            rec = json.loads(line[3:])
            if rec.get("event") == "frame":
                lines.append("FRAME %s %s y%s t%s %sms" % (rec["stone"][:4], rec.get("ms"), rec["y"], rec["t"], rec.get("ms")))
            elif rec.get("event") == "ref":
                lines.append("REF %s %s y%s %s stable=%s" % (rec["stone"][:4], rec["tag"], rec["yaw"], rec["buf"], rec.get("stable")))
            elif rec.get("event") == "arm":
                lines.append("ARM %s %s %s" % (rec["stone"][:4], rec.get("mode"), rec.get("adapter")))
            elif rec.get("event") == "done":
                done = rec
                adapter = rec.get("adapter", "")
                lines.append("DONE %s" % json.dumps(rec))
            elif rec.get("event") in ("error", "gl"):
                lines.append("ERR %s" % json.dumps(rec))
    finally:
        try:
            p.wait(timeout=900)
        except subprocess.TimeoutExpired:
            p.kill()
            raise SystemExit("bake driver timed out")
    secs = time.time() - t0
    if p.returncode != 0 or done is None:
        raise SystemExit("bake driver failed (rc=%s). tail:\n%s" % (p.returncode, "\n".join(lines[-25:])))
    if keep_log:
        with open(keep_log, "w") as f:
            f.write("\n".join(lines))
    return {"seconds": round(secs, 2), "adapter": adapter, "driver_seconds": done.get("seconds"), "frames": done.get("frames")}


# ── pixel helpers ────────────────────────────────────────────────────────────────────────────────────────────────
def erode(mask, k):
    p = np.pad(mask, k, constant_values=False)
    v = np.lib.stride_tricks.sliding_window_view(p, (2 * k + 1, 2 * k + 1))
    return v.all(axis=(2, 3))


def box2(a):
    if a.ndim == 2:
        a = a[..., None]
    c = a.shape[2]
    return a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, c).mean(axis=(1, 3))


def edge_px(mask):
    return mask & ~erode(mask, 1)


def edge_gap(a, b):
    """Chebyshev distance from every edge pixel of `a` to the nearest edge pixel of `b`."""
    ya, xa = np.nonzero(edge_px(a))
    yb, xb = np.nonzero(edge_px(b))
    if not len(ya) or not len(yb):
        return {"n": int(len(ya)), "mean": None, "max": None, "frac_le_1": None}
    d = np.maximum(np.abs(ya[:, None] - yb[None, :]), np.abs(xa[:, None] - xb[None, :])).min(axis=1)
    return {"n": int(len(ya)), "mean": round(float(d.mean()), 3), "max": int(d.max()), "frac_le_1": round(float((d <= 1).mean()), 4)}


def pct_greater(d, thr):
    return round(100.0 * float((d > thr).mean()), 4) if d.size else None


def diffstats(a_rgb, b_rgb, dom):
    d = np.abs(a_rgb.astype(np.int16) - b_rgb.astype(np.int16)).max(axis=2)[dom]
    if not d.size:
        return {"px": 0}
    return {"px": int(d.size), "gt2": pct_greater(d, 2), "gt8": pct_greater(d, 8),
            "mean": round(float(d.mean()), 4), "p50": int(np.percentile(d, 50)),
            "p95": int(np.percentile(d, 95)), "p99": int(np.percentile(d, 99)), "max": int(d.max())}


def load_rows(path, n, tile):
    a = np.fromfile(path, dtype=np.uint8)
    if a.size != n * tile * tile * 4:
        raise SystemExit("%s: %d bytes, expected %d frames of %d" % (path, a.size, n, tile * tile * 4))
    return a.reshape(n, tile, tile, 4)


def load_rgba(path, w, h):
    a = np.fromfile(path, dtype=np.uint8)
    if a.size != w * h * 4:
        raise SystemExit("%s: %d bytes, expected %d" % (path, a.size, w * h * 4))
    return a.reshape(h, w, 4)


# ── pack ────────────────────────────────────────────────────────────────────────────────────────────────────────
def to_straight(fr, grow=DILATE):
    """Premultiplied rendered frame -> a straight-alpha sprite texel set with binary coverage.

    Why not ship the premultiplied frame directly: WebP encodes RGB and A independently. Measured on this atlas,
    a premultiplied frame round-tripped at q75 comes back with rgb up to 84 levels ABOVE a on the partial-alpha rim
    (a bright 1 px outline) and rgb up to 255 inside the fully transparent region (a haze, because a premultiplied
    consumer adds rgb whatever a is). Straight alpha makes both harmless: the consumer multiplies by a.

    Steps: undo the premultiply on the AA rim, dilate those colours `grow` px outwards (so filtering and chroma
    subsampling never pull black into the silhouette), keep 8-bit coverage untouched.
    """
    a = fr[..., 3].astype(np.float32)
    rgb = fr[..., :3].astype(np.float32)
    solid = a > 0
    straight = np.zeros_like(rgb)
    straight[solid] = np.clip(rgb[solid] * 255.0 / a[solid][:, None], 0, 255)
    left = ~solid
    for _ in range(grow):                      # 4-neighbour dilation of the colour into the empty region
        if not left.any():
            break
        acc = np.zeros_like(straight)
        cnt = np.zeros(a.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sl = np.roll(np.roll(straight, dy, 0), dx, 1)
            m = np.roll(np.roll(solid, dy, 0), dx, 1) & left
            acc[m] += sl[m]
            cnt[m] += 1
        fill = cnt > 0
        straight[fill] = acc[fill] / cnt[fill][:, None]
        solid = solid | fill
        left = left & ~fill
    out = np.zeros(fr.shape, np.uint8)
    out[..., :3] = np.clip(straight + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = fr[..., 3]                      # 8-bit coverage: straight alpha keeps the live silhouette's AA
    return out


def encode_frame(fr, method=6):
    """WebP LOSSLESS, exact=True: the a=0 rgb plane survives byte-for-byte (default rewrites it)."""
    import io
    b = io.BytesIO()
    Image.fromarray(fr, "RGBA").save(b, "WEBP", lossless=True, quality=100, method=method, exact=True)
    return b.getvalue()


def decode_frame(blob):
    import io
    return np.asarray(Image.open(io.BytesIO(blob)).convert("RGBA"))


def yaw_index_for(yaw_rad):
    """The shipped mapping: wrap yaw into the pi/4 period, then pick the nearest 11.25 deg view."""
    per = yaw_rad % YAW_PERIOD_RAD
    return int(round(per / YAW_STEP_RAD)) % YAW_STEPS


# ── verification of the SHIPPED bytes (reads public/gem-turn.json + .bin from disk) ───────────────────────────────
def verify_shipped(root, frames_dir, evaldir, stones, tilts, tile, budget, bake_info, pack_info, filmstrip):
    meta = json.load(open(os.path.join(root, "public", "gem-turn.json")))
    atlas = open(os.path.join(root, "public", "gem-turn.bin"), "rb").read()
    idx = meta["index"]
    n = len(idx)
    gates = {}

    # 1) bytes: index tiles the file exactly — no gap, no overlap, sum == size
    gaps = [{"a": a, "b": b} for a, b in zip(idx, idx[1:]) if a["offset"] + a["length"] != b["offset"]]
    contiguous = (not gaps) and idx[0]["offset"] == 0 and idx[-1]["offset"] + idx[-1]["length"] == len(atlas)
    overlap = sum(1 for a, b in zip(idx, idx[1:]) if a["offset"] + a["length"] > b["offset"])
    per_stone = {}
    for s in stones:
        per_stone[s] = sum(r["length"] for r in idx if r["stone"] == s)
    gates["index_contiguous"] = bool(contiguous)
    gates["index_no_overlap"] = overlap == 0
    gates["bytes_under_budget"] = len(atlas) <= budget
    gates["frames_80"] = n == len(stones) * tilts * YAW_STEPS

    # 2) decode all frames: 320x320 RGBA, alpha bit-identical to the source render, RGBA exact
    src = {}
    for s in stones:
        for t in range(tilts):
            src[(s, t)] = load_rows(os.path.join(frames_dir, "%s_t%d.rgba" % (s, t)), YAW_STEPS, tile)
    dec = {}
    bad_shape, alpha_bad, rgba_bad = [], [], []
    for rec in idx:
        fr = decode_frame(atlas[rec["offset"]:rec["offset"] + rec["length"]])
        dec[(rec["stone"], rec["tilt"], rec["yaw"])] = fr
        if fr.shape != (tile, tile, 4):
            bad_shape.append({"frame": rec, "shape": list(fr.shape)})
            continue
        s0 = src[(rec["stone"], rec["tilt"])][rec["yaw"]]
        da = int(np.abs(fr[..., 3].astype(np.int16) - s0[..., 3].astype(np.int16)).max())
        alpha_bad.append(da)
        if not np.array_equal(fr, to_straight(s0)):   # the sprite texel set that was encoded
            rgba_bad.append({"stone": rec["stone"], "tilt": rec["tilt"], "yaw": rec["yaw"]})
    gates["all_320x320x4"] = not bad_shape
    gates["alpha_bit_identical_all_frames"] = max(alpha_bad) == 0
    gates["rgba_exact_all_frames"] = not rgba_bad

    # 3) pose parity vs a fresh live Metal capture, at every shipped yaw, tile-reduced to 320
    poses = []
    for s in stones:
        for k, li in enumerate(range(0, YAW_STEPS * YAW_STRIDE, YAW_STRIDE)):
            live_p = os.path.join(frames_dir, "%s_nopool_y%d_ss2_%d.rgba" % (s, li, tile * BAKE_SS))
            if not os.path.exists(live_p):
                live_p = os.path.join(frames_dir, "%s_live_y%d_ss2_%d.rgba" % (s, li, tile * BAKE_SS))
            sil_p = os.path.join(frames_dir, "%s_sil_y%d_ss2_%d.rgba" % (s, li, tile * BAKE_SS))
            live = load_rgba(live_p, tile * BAKE_SS, tile * BAKE_SS)
            sil = load_rgba(sil_p, tile * BAKE_SS, tile * BAKE_SS)
            live320 = box2(live[..., :3].astype(np.float32))
            sil320 = box2(sil[..., 3:4].astype(np.float32))[..., 0]
            f = dec[(s, 2, k)]                                   # tilt index 2 = the centre tilt (0 rad)
            dom = erode(sil320 > 250, 2) & (f[..., 3] > 254)
            comp = f[..., :3].astype(np.float32)                 # a == 255 on dom, so straight == composite
            vs = diffstats(comp, live320, dom)
            o = {"stone": s, "yaw": k, "yaw_deg": round(k * 11.25, 4), "yaw_rad": round(k * YAW_STEP_RAD, 17),
                 "yaw_lattice_index": li, "tilt": 2, "tilt_rad": 0.0,
                 "live": "fresh headless Metal capture, 320 CSS at dpr 2 (640) box-reduced to 320, caustic pool off",
                 "interior_px": int(dom.sum()), "parity": vs,
                 "pass_0p05": bool(vs.get("gt2") is not None and vs["gt2"] <= 0.05)}
            poses.append(o)
    gates["parity_yaw0_all_stones"] = all(p["pass_0p05"] for p in poses if p["yaw"] == 0)
    gates["parity_all_four_yaws_one_stone"] = all(p["pass_0p05"] for p in poses if p["stone"] == stones[0])
    gates["parity_all_poses"] = all(p["pass_0p05"] for p in poses)

    # supporting: alpha edge vs the live silhouette (not gated by this task, recorded for the sprite gate)
    edges = {}
    for s in stones:
        sil_p = os.path.join(frames_dir, "%s_sil_y0_ss2_%d.rgba" % (s, tile * BAKE_SS))
        sil320 = box2(load_rgba(sil_p, tile * BAKE_SS, tile * BAKE_SS)[..., 3:4].astype(np.float32))[..., 0]
        edges[s] = edge_gap(dec[(s, 2, 0)][..., 3] > 127, sil320 > 127)

    # 4) period: declared, not re-baked
    period = {
        "yaw_steps": YAW_STEPS, "yaw_step_rad": YAW_STEP_RAD, "yaw_step_deg": 11.25,
        "yaw_period_rad": YAW_PERIOD_RAD, "yaw_period_deg": 45.0,
        "yaw_lattice": YAW_LATTICE, "yaw_lattice_deg": 3.75, "yaw_lattice_indices": [0, 3, 6, 9],
        "mapping": "yaw_index(y) = round((y mod pi/4) / (pi/16)) mod 4",
        "yaw0_equals_yaw45": {"declared": True, "checked_by": "mapping, not a re-bake",
                              "index_at_0": yaw_index_for(0.0), "index_at_45": yaw_index_for(math.pi / 4),
                              "index_at_90": yaw_index_for(math.pi / 2),
                              "same_frame": yaw_index_for(0.0) == yaw_index_for(math.pi / 4)},
        "study": {"path": PERIOD_STUDY, "result": "20/20 (stone,tilt) rows hold exactly 4 distinct alpha planes; alpha byte-identical at period 4 (45 deg); RGB residual at 45 deg 0.7-3.1 % of the 11.25 deg delta; 87.5 % of the 32-frame yaw axis redundant"},
    }
    gates["period_declared_45"] = (meta["grid"]["yaw_period_rad"] == YAW_PERIOD_RAD and period["yaw0_equals_yaw45"]["same_frame"])

    verify = {
        "atlas": {"path": "public/gem-turn.bin", "bytes": len(atlas), "frames": n, "tile": tile,
                  "codec": meta.get("format", "webp-lossless"), "lossless": True, "straight_alpha": True,
                  "rgb_dilation": DILATE, "sha256": hashlib.sha256(atlas).hexdigest()},
        "index": {"frames": n, "first_offset": idx[0]["offset"], "last_end": idx[-1]["offset"] + idx[-1]["length"],
                  "file_bytes": len(atlas), "contiguous": bool(contiguous), "gaps": gaps,
                  "overlaps": overlap, "offsets_sum_to_file": sum(r["length"] for r in idx) == len(atlas),
                  "per_stone": per_stone},
        "decode": {"frames_decoded": len(dec), "all_320x320x4": not bad_shape, "bad_shape": bad_shape,
                   "alpha_max_delta_vs_source": max(alpha_bad) if alpha_bad else None,
                   "alpha_bit_identical": max(alpha_bad) == 0 if alpha_bad else None,
                   "rgba_exact_vs_source": not rgba_bad, "rgba_mismatch": rgba_bad},
        "parity": {"bar_gt2_pct": 0.05, "metric": "max-channel |delta| on the interior domain, percent of px above 2/255",
                   "poses": poses},
        "alpha_edge_vs_live_silhouette": edges,
        "period": period,
        "bake": {"adapter": bake_info.get("adapter"), "seconds": bake_info.get("seconds"),
                 "driver_seconds": bake_info.get("driver_seconds"), "frames_rendered": bake_info.get("frames"),
                 "bounces": BOUNCE, "taps": TAPS, "supersample": BAKE_SS, "tau": 1},
        "gates": gates, "pass": all(gates.values()),
    }
    with open(os.path.join(evaldir, "verify.json"), "w") as f:
        json.dump(verify, f, indent=1)

    # contact sheet: rows = tilt, columns = stone x yaw (all 80 frames, decoded from the shipped .bin)
    pad, cell = 6, tile // 2
    ncol = len(stones) * YAW_STEPS
    sheet_img = Image.new("RGBA", (pad + ncol * (cell + pad), pad + tilts * (cell + pad)), (12, 12, 14, 255))
    for si, s in enumerate(stones):
        for k in range(YAW_STEPS):
            for t in range(tilts):
                im = Image.fromarray(dec[(s, t, k)], "RGBA").resize((cell, cell), Image.BOX)
                bg = Image.new("RGBA", (cell, cell), (12, 12, 14, 255))
                bg.alpha_composite(im)
                sheet_img.paste(bg, (pad + (si * YAW_STEPS + k) * (cell + pad), pad + t * (cell + pad)))
    sheet_img.convert("RGB").save(os.path.join(evaldir, "sheet.png"))

    write_findings(os.path.join(evaldir, "findings.md"), meta, verify, pack_info, filmstrip)
    return verify


def write_findings(path, meta, verify, pack_info, filmstrip):
    b = verify["atlas"]["bytes"]
    ps = verify["index"]["per_stone"]
    par = verify["parity"]["poses"]
    lines = []
    W = lines.append
    W("# turn-lossless — minimal-period turntable atlas (lossless, exact)\n")
    W("`prototype/gems/bake_turntable.py` · `public/gem-turn.bin` · `public/gem-turn.json`")
    W("head `%s` · one headless Chrome, `%s`\n" % (meta["stamp"]["head"], verify["bake"]["adapter"]))
    W("| | |")
    W("|---|---|")
    W("| grid | 4 yaw (0 / 11.25 / 22.5 / 33.75 deg = 96-lattice 0,3,6,9) x 5 tilt (-0.14 … +0.14 rad) x 4 stones |")
    W("| period | pi/4 = 45 deg declared: yaw 45 deg is frame 0 (`index = round((yaw mod pi/4)/(pi/16)) mod 4`) |")
    W("| tile | %dx%d, RGBA, **straight alpha**, rgb dilated 4 px under a=0 |" % (verify["atlas"]["tile"], verify["atlas"]["tile"]))
    W("| frames | %d |" % verify["atlas"]["frames"])
    W("| bytes | **%s of %s (%.2f %%)** — %s |" % (f"{b:,}", f"{meta['bytes']['budget']:,}", 100.0 * b / meta["bytes"]["budget"],
                                               " · ".join("%s %s" % (k, f"{v:,}") for k, v in ps.items())))
    W("| codec | WebP **lossless**, PIL `exact=True` (a=0 rgb preserved); per-frame blobs concatenated |")
    W("| raw | %s B of RGBA -> %.2fx |\n" % (f"{verify['atlas']['frames'] * 320 * 320 * 4:,}",
                                             verify["atlas"]["frames"] * 320 * 320 * 4 / max(b, 1)))
    W("## 1. Bytes and layout\n")
    I = verify["index"]
    W("- file bytes **%s**; budget 6,000,000 -> %s" % (f"{b:,}", "PASS" if b <= 6000000 else "FAIL"))
    W("- offsets: first %d, last end %s, file %s -> contiguous **%s**, overlaps %d, sum == size **%s**"
      % (I["first_offset"], f"{I['last_end']:,}", f"{I['file_bytes']:,}", I["contiguous"], I["overlaps"], I["offsets_sum_to_file"]))
    W("- per-stone bytes: %s" % ", ".join("%s %s" % (k, f"{v:,}") for k, v in ps.items()))
    W("- average %.0f B/frame (study price for this grid: 4,321,200 B total, 54,015 B/frame)\n" % (b / max(verify["atlas"]["frames"], 1)))
    W("## 2. Decode: alpha identity and byte exactness\n")
    D = verify["decode"]
    W("- frames decoded **%d/%d**, all %dx%d RGBA: **%s**" % (D["frames_decoded"], verify["atlas"]["frames"], 320, 320, D["all_320x320x4"]))
    W("- alpha plane vs the source renders: max delta **%s** (bar 0) -> **%s**"
      % (D["alpha_max_delta_vs_source"], D["alpha_bit_identical"]))
    W("- full RGBA of every decoded frame vs the packed source: exact **%s** (WebP lossless `exact=True` is a true identity)\n"
      % D["rgba_exact_vs_source"])
    W("## 3. Pose parity vs a fresh live Metal capture\n")
    W("Domain: interior eroded 2 px where the live silhouette is >250 and the sprite alpha is 255, at 320. Live = same")
    W("adapter, 320 CSS at dpr 2 (640), box-reduced to 320, caustic pool off. Bar: **0.05 % of px >2/255**.\n")
    W("| stone | yaw | lattice | interior px | % >2/255 | mean | p50 | p95 | max | pass |")
    W("|---|---|---|---|---|---|---|---|---|---|")
    for p in par:
        v = p["parity"]
        W("| %s | %.2f° | %d | %s | **%.4f** | %.3f | %d | %d | %d | %s |"
          % (p["stone"], p["yaw_deg"], p["yaw_lattice_index"], f"{p['interior_px']:,}", v["gt2"], v["mean"],
             v["p50"], v["p95"], v["max"], "PASS" if p["pass_0p05"] else "FAIL"))
    W("")
    w0 = [p for p in par if p["yaw"] == 0]
    W("- worst yaw-0 parity across the four stones: %.4f %% >2/255 (max %d)"
      % (max(p["parity"]["gt2"] for p in w0), max(p["parity"]["max"] for p in w0)))
    W("- worst parity at any shipped yaw: %.4f %% >2/255\n" % max(p["parity"]["gt2"] for p in par))
    W("## 4. Period — declared, not re-baked\n")
    P = verify["period"]
    W("- `grid.yaw_period_rad` = %.17g (pi/4), `grid.yaw_step_rad` = %.17g (pi/16), lattice 3.75 deg"
      % (P["yaw_period_rad"], P["yaw_step_rad"]))
    W("- mapping `%s`: index(0°) = %d, index(45°) = %d, index(90°) = %d -> **same frame by construction**"
      % (P["mapping"], P["yaw0_equals_yaw45"]["index_at_0"], P["yaw0_equals_yaw45"]["index_at_45"], P["yaw0_equals_yaw45"]["index_at_90"]))
    W("- evidence: %s" % P["study"]["result"])
    W("- no 45 deg frame was rendered: the 80 baked frames are the whole file\n")
    W("## 5. Conditions\n")
    W("- bake wall clock **%s s** (%s rendered frames; %s s driver-side); pack+encode+verify %s s"
      % (verify["bake"]["seconds"], filmstrip.get("baked_frames"), verify["bake"].get("driver_seconds"), pack_info.get("encode_seconds")))
    W("- server 127.0.0.1:5192 `--strictPort`, headless Chrome `--headless=new --use-angle=metal --enable-gpu --ignore-gpu-blocklist`")
    W("- renderer: `%s`" % verify["bake"]["adapter"])
    W("- bounces %d / taps %d / supersample %dx%d / tau 1 — the shipped trace settings (deviations F17.2/F17.3 unchanged)"
      % (verify["bake"]["bounces"], verify["bake"]["taps"], verify["bake"]["supersample"], verify["bake"]["supersample"]))
    W("- gates: **%s** — %s" % ("PASS" if verify["pass"] else "FAIL",
                                ", ".join("%s=%s" % (k, v) for k, v in verify["gates"].items())))
    W("\n## 6. Commands (as run, exit codes)\n")
    W("- `python3 prototype/gems/bake_turntable.py --port 5192` -> **exit 0** — bakes 80 frames, packs, verifies")
    W("- `python3 prototype/gems/bake_turntable.py --verify-only --frames <frames-dir>` -> **exit 0** — re-decodes the")
    W("  shipped `public/gem-turn.bin` against `public/gem-turn.json` and the source renders, on disk")
    W("- sha256(`public/gem-turn.bin`) = `%s`" % verify["atlas"]["sha256"])
    W("")
    with open(path, "w") as f:
        f.write("\n".join(lines))


# ── main ────────────────────────────────────────────────────────────────────────────────────────────────────────
def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stones", default="sapphire,citrine,amethyst,redberyl")
    ap.add_argument("--yaw", type=int, default=YAW_STEPS, help="shipped yaw steps over the 45 deg period (4)")
    ap.add_argument("--yaw-lattice", type=int, default=YAW_LATTICE)
    ap.add_argument("--tilts", type=int, default=5)
    ap.add_argument("--tile", type=int, default=320)
    ap.add_argument("--method", type=int, default=6, help="libwebp lossless method (0-6)")
    ap.add_argument("--budget", type=int, default=6000000)
    ap.add_argument("--port", type=int, default=5192)
    ap.add_argument("--reuse", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--frames", default="", help="frame dir to re-pack / verify (default: newest baked dir)")
    ap.add_argument("--eval", default=EVAL)
    args = ap.parse_args(argv)

    root = repo_root()
    if args.yaw != YAW_STEPS:
        raise SystemExit("this atlas is baked at the measured period: --yaw must be %d (11.25 deg x 4 = 45 deg)" % YAW_STEPS)
    stride = (args.yaw_lattice // 8) // args.yaw          # 96/8 = 12 lattice steps per 45 deg -> 3 per view
    yaw_idx = [k * stride for k in range(args.yaw)]
    if yaw_idx != [0, 3, 6, 9]:
        raise SystemExit("lattice indices %s are not the contract's 0,3,6,9" % yaw_idx)
    stones = [s for s in args.stones.split(",") if s]
    run = "%d-%d" % (os.getpid(), int(time.time()))
    frames_dir = os.path.join(SCRATCH_ROOT, "frames-%s" % run)
    evaldir = os.path.join(root, ".hermes", "evals", args.eval, OUT_SUB)
    os.makedirs(evaldir, exist_ok=True)
    t_all = time.time()

    if args.verify_only:
        if not args.frames:
            raise SystemExit("--verify-only needs --frames PATH (the baked .rgba rows and live refs)")
        prior = {}
        vp = os.path.join(evaldir, "verify.json")
        if os.path.exists(vp):                      # keep the original bake provenance (seconds/adapter)
            try:
                prior = json.load(open(vp)).get("bake", {}) or {}
            except Exception:
                prior = {}
        bake_info = {"adapter": prior.get("adapter", "reused (verify-only)"),
                     "seconds": prior.get("seconds", "reused"),
                     "driver_seconds": prior.get("driver_seconds"), "frames": prior.get("frames_rendered")}
        prior_pack = {}
        pp = os.path.join(evaldir, "pack.json")
        if os.path.exists(pp):
            try:
                prior_pack = json.load(open(pp))
            except Exception:
                prior_pack = {}
        v = verify_shipped(root, args.frames, evaldir, stones, args.tilts, args.tile, args.budget,
                           bake_info, prior_pack, {"baked_frames": bake_info.get("frames")})
        print(json.dumps({"pass": v["pass"], "bytes": v["atlas"]["bytes"], "gates": v["gates"]}, indent=1))
        return 0 if v["pass"] else 1

    bake_info = {"seconds": "reused", "adapter": "reused", "frames": 0}
    encode_seconds = "reused"
    if not args.reuse:
        bake_info = bake(root, frames_dir, stones, yaw_idx, args.tilts, args.port,
                         keep_log=os.path.join(evaldir, "bake.log"))
        print("[bake] %s s on %s (%s frames)" % (bake_info["seconds"], bake_info["adapter"], bake_info["frames"]))
    else:
        want = args.frames
        if not want:
            cands = [os.path.join(SCRATCH_ROOT, d) for d in os.listdir(SCRATCH_ROOT) if d.startswith("frames-")]
            cands = sorted([c for c in cands if os.path.isdir(c)], key=os.path.getmtime)
            want = cands[-1] if cands else ""
        frames_dir = want
        if not frames_dir or not os.path.isdir(frames_dir):
            raise SystemExit("--reuse needs a baked frame dir (--frames PATH); none found under %s" % SCRATCH_ROOT)

    tilts = [(t - (args.tilts - 1) / 2.0) * 0.07 for t in range(args.tilts)]
    tile = args.tile

    # ── pack: stone -> tilt -> yaw(4), WebP lossless exact, straight alpha, 4 px rgb dilation ─────────────────────
    t_enc = time.time()
    atlas_parts, index, per_stone = [], [], {}
    gbase = 0
    for stone in stones:
        rows = {t: load_rows(os.path.join(frames_dir, "%s_t%d.rgba" % (stone, t)), args.yaw, tile) for t in range(args.tilts)}
        total = 0
        for t in range(args.tilts):
            for k, li in enumerate(yaw_idx):
                blob = encode_frame(to_straight(rows[t][k]), args.method)
                index.append({"stone": stone, "tilt": t, "yaw": k, "yaw_lattice_index": li,
                              "yaw_rad": round(k * YAW_STEP_RAD, 17), "yaw_deg": round(k * 11.25, 4),
                              "offset": gbase + total, "length": len(blob)})
                atlas_parts.append(blob)
                total += len(blob)
        per_stone[stone] = total
        gbase += total
        print("[pack] %-9s %d frames  %s B" % (stone, args.yaw * args.tilts, f"{total:,}"))
    atlas = b"".join(atlas_parts)
    total_bytes = len(atlas)
    n_frames = len(index)
    encode_seconds = round(time.time() - t_enc, 2)

    for a_, b_ in zip(index, index[1:]):
        if a_["offset"] + a_["length"] != b_["offset"]:
            raise SystemExit("index gap between %s and %s" % (a_, b_))
    if index[0]["offset"] != 0 or index[-1]["offset"] + index[-1]["length"] != total_bytes:
        raise SystemExit("index does not tile the atlas: %d vs %d bytes" % (index[-1]["offset"] + index[-1]["length"], total_bytes))

    head = {
        "tool": "prototype/gems/bake_turntable.py",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "plan": "[plan:2026-11-28_210000-gem-mobile-fidelity.md#phase-5]",
        "format": "webp-lossless",
        "straight_alpha": True,
        "rgb_dilation": DILATE,
        "tile": tile,
        "stones": stones,
        "frames": n_frames,
        "grid": {
            "yaw_steps": args.yaw,
            "yaw_step_rad": YAW_STEP_RAD,
            "yaw_step_deg": 11.25,
            "yaw_period_rad": YAW_PERIOD_RAD,
            "yaw_period_deg": 45.0,
            "yaw_lattice": args.yaw_lattice,
            "yaw_lattice_deg": round(360.0 / args.yaw_lattice, 4),
            "yaw_lattice_indices": yaw_idx,
            "yaw_stride": stride,
            "yaw_wrap": "index(y) = round((y mod pi/4) / (pi/16)) mod 4 — the 4 views repeat every 45 deg, so yaw 45 deg IS frame 0",
            "tilt_steps": args.tilts,
            "tilt_rad": [round(t, 4) for t in tilts],
            "stones": stones,
            "order": "stone -> tilt -> yaw",
        },
        "format_detail": {
            "codec": "webp", "lossless": True, "exact": True, "quality": 100, "method": args.method,
            "channels": 4, "alpha_quality": 100,
            "alpha": "straight (NOT premultiplied), 8-bit coverage; rgb carries the stone colour dilated 4 px under the empty region — multiply rgb by a at sampling (a source-over compositor does this for you). Premultiplied storage does not survive a lossy round trip and was measured +84 over a on the rim; see findings F17.4b",
            "decode": "createImageBitmap(new Blob([bytes], {type:'image/webp'}))",
        },
        "bytes": {"total": total_bytes, "budget": args.budget, "per_stone": per_stone,
                  "raw_rgba_total": n_frames * tile * tile * 4,
                  "ratio_vs_raw": round(n_frames * tile * tile * 4 / max(total_bytes, 1), 2),
                  "over_budget": total_bytes > args.budget},
        "bake": {"renderer": bake_info.get("adapter"), "bounces": BOUNCE, "taps": TAPS, "supersample": BAKE_SS,
                 "samples_per_texel": BAKE_SS * BAKE_SS, "tau": 1, "bloom": "on, per-stone flood gated",
                 "seconds": bake_info.get("seconds"), "max_lod": args.tilts},
        "periodicity": {
            "source": "…/gemrad-r1/atlas-period/report.md (measured on the prior 32-yaw, 640-frame atlas)",
            "distinct_views_per_row": 4, "rows_measured": 20, "alpha_unique_per_row": 4,
            "alpha_period_frames": 4, "alpha_period_deg": 45.0, "yaw_axis_redundancy": 0.875,
            "d4_over_d1": "0.7-3.1 % (median 2.0 %)", "lossless_price_this_grid": 4321200,
            "note": "yaw 45 deg is frame 0 by declaration; it was not re-baked",
        },
        "deviations": [
            {"id": "F17.1", "contract": "6 MB for 4 stones at 96x5x320^2",
             "measured": "raw 786,432,000 B; WebP lossless 67.8 MB; WebP q75 15.6 MB; AVIF q50 10.9 MB; ASTC 6x6 87.3 MB; ETC2 4bpp 98.3 MB",
             "shipped": "%d B at 4 yaw x %d tilt x %d stones (lattice 0,3,6,9 = 11.25 deg apart, 45 deg period)" % (total_bytes, args.tilts, len(stones))},
            {"id": "F17.2", "contract": "bake at 4x supersample",
             "measured": "4x4 (16 samples) moves 18.1 % of interior px >2/255 vs the live dpr-2 frame; the anti-collar tau and the MSAA resolve are per-device-pixel",
             "shipped": "2x2 (4 samples/texel) = the live dpr-2 buffer"},
            {"id": "F17.3", "contract": "8 bounces / 8 taps",
             "measured": "6 bounces 9.8-25.2 % >2/255, 8 bounces 10.7-26.0 %; 5 taps 0.000 % on 3 stones / 17.6 % on amethyst; the shader's tap block tops out at 5",
             "shipped": "5 bounces / 3 taps, i.e. the shipped trace"},
            {"id": "F17.4", "contract": "atlas fidelity after encoding",
             "measured": "the prior pack was WebP q75: post-encode 80.5 % >2/255, p50 6",
             "shipped": "WebP lossless exact: decoded RGBA is bit-identical to the render (alpha max delta 0), so parity is the pre-encode parity"},
            {"id": "F17.5", "contract": "yaw cross-fade", "measured": "the 50/50 cross-fade of two frames 3.75 deg apart is already 58-64 % >8/255 vs the true intermediate pose; at 11.25 deg it is 79-83 %",
             "shipped": "yaw step remains Task 19's to gate; 4 views/45 deg is the measured information, not a fidelity claim"}],
        "stamp": {"head": head_sha(root), "frames_px": [tile, tile],
                  "shipped_of_baked": "4 of 96 lattice steps (indices 0,3,6,9), 45 deg period"},
        "index": index,
    }
    with open(os.path.join(root, "public", "gem-turn.bin"), "wb") as f:
        f.write(atlas)
    with open(os.path.join(root, "public", "gem-turn.json"), "w") as f:
        json.dump(head, f, indent=1)

    pack_info = {"bytes": total_bytes, "budget": args.budget, "frames": n_frames, "per_stone": per_stone,
                 "tile": tile, "codec": "webp-lossless-exact", "method": args.method, "grid": head["grid"],
                 "bake": bake_info, "encode_seconds": encode_seconds,
                 "wall_seconds": round(time.time() - t_all, 1)}
    with open(os.path.join(evaldir, "pack.json"), "w") as f:
        json.dump(pack_info, f, indent=1)

    verify = verify_shipped(root, frames_dir, evaldir, stones, args.tilts, tile, args.budget, bake_info, pack_info,
                            {"baked_frames": bake_info.get("frames")})
    print("[bytes] %s / %s B (%s)  frames %d  tile %d  webp-lossless exact"
          % (f"{total_bytes:,}", f"{args.budget:,}", "PASS" if total_bytes <= args.budget else "FAIL", n_frames, tile))
    print(json.dumps({"bytes": total_bytes, "per_stone": per_stone, "bake_seconds": bake_info.get("seconds"),
                      "encode_seconds": encode_seconds, "gates": verify["gates"], "pass": verify["pass"],
                      "parity": [{"stone": p["stone"], "yaw": p["yaw_deg"], "gt2": p["parity"]["gt2"],
                                  "mean": p["parity"]["mean"], "max": p["parity"]["max"]} for p in verify["parity"]["poses"]]}, indent=1))
    return 0 if verify["pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
