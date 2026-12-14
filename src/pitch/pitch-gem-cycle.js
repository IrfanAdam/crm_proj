/* ADAM/PAGE — src/pitch/pitch-gem-cycle.js · hero stone: variant retint + shadow line */
(function () {
var VARIANTS = ['sapphire', 'amethyst', 'redberyl', 'citrine'];
var DWELL = 3000;
var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function canvas() { return document.querySelector('.pitch-gem__canvas[data-gem]'); }
function rigOf(cv) {
  var list = (window.GEM3D && window.GEM3D.rigs) || [];
  for (var i = 0; i < list.length; i++) if (list[i].canvas === cv) return list[i];
  return null;
}
function stage() { return window.PITCH_GEM_STAGE || null; }
function align(tries) {
  var cv = canvas();
  var head = document.querySelector('.brand-headline');
  if (!cv || !head || !window.GEM_SCENE || !window.GEM_SCENE.frame) return;
  var rig = rigOf(cv), st = stage();
  if (!rig || !rig.group || !rig.camera || !rig.floors) {
    if (tries < 12) setTimeout(function () { align(tries + 1); }, 220);
    return;
  }
  rig.dropY = 0;
  window.GEM_SCENE.frame(rig);
  if (st) st.clear(rig);
  if (!window.matchMedia('(min-width: 761px)').matches) { if (st) st.fit(rig); return; }
  var box = cv.getBoundingClientRect();
  var want = head.getBoundingClientRect().bottom - box.top;
  var perPx = 2 * Math.tan(rig.camera.fov * Math.PI / 360) * rig.camera.position.z / box.height;
  for (var pass = 0; pass < 2; pass++) {
    rig.camera.updateMatrixWorld();
    var v = rig.floors.shadow.position.clone().project(rig.camera);
    rig.dropY += (want - (1 - (v.y * 0.5 + 0.5)) * box.height) * perPx;
    window.GEM_SCENE.frame(rig);
  }
  if (st) { st.clear(rig); st.fit(rig); }
}
function schedule(cv, i) { setTimeout(function () { next(cv, i); }, DWELL); }
function next(cv, i) {
  if (reduce || document.hidden || !cv.isConnected || !cv.offsetParent) {
    schedule(cv, i);
    return;
  }
  if (window.GEM_TINT) window.GEM_TINT.apply(cv, VARIANTS[(i + 1) % VARIANTS.length]);
  schedule(cv, i + 1);
}
function boot() {
  var cv = canvas(), st = stage();
  if (!cv) return;
  align(0);
  var n = 0;
  var iv = setInterval(function () {
    var rig = rigOf(cv);
    if (rig && rig.renderer && rig.scene) {
      if (st) { st.clear(rig); st.fit(rig); }
      clearInterval(iv);
    }
    if (++n > 40) clearInterval(iv);
  }, 250);
  if (cv.dataset.cycling || reduce) return;
  cv.dataset.cycling = '1';
  schedule(cv, VARIANTS.indexOf(cv.dataset.gem));
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
else boot();
document.addEventListener('ds:doc', boot);
window.addEventListener('resize', function () { setTimeout(function () { align(0); }, 140); });
if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { align(0); });
})();
