/* ADAM/PAGE — src/pitch/pitch-gem-stage.js · transparent stage + framing fit */
(function () {
function clearStage(rig) {
  if (!rig || !rig.scene || !rig.renderer) return;
  try {
    rig.scene.background = null;
    if (rig.renderer.setClearColor) rig.renderer.setClearColor(0x000000, 0);
    rig.renderer.autoClearColor = true;
  } catch (e) { return; }
  rig.scene.traverse(function (o) {
    if (!o.isMesh || !o.material || !o.material.isMeshBasicMaterial) return;
    var g = o.geometry;
    if (!g || !g.parameters) return;
    if (g.parameters.width !== 80 || o.material.toneMapped !== false) return;
    o.visible = false;
  });
  if (rig.floors) {
    ['shadow', 'contact', 'caustic'].forEach(function (k) {
      var m = rig.floors[k];
      if (m) m.visible = true;
    });
    // The shared wash is tuned for a staged card (so 0.48); on the open page it
    // reads as no shadow. Raise the weight pitch-side — aim() derives per-frame
    // opacity from fl.so, so this persists without touching the shared rig.
    if (rig.floors.so) rig.floors.so = Math.max(rig.floors.so, 0.85);
  } else fallbackFloor(rig);
}
function fallbackFloor(rig) {
  var T = window.THREE, E = window.GEM_BARE_EXT;
  if (!T || !E || !E.floor || !E.coreTex || !rig.group) return;
  try {
    var box = new T.Box3().setFromObject(rig.group);
    var sh = E.floor(T, E.coreTex(T), box.min.y - 0.02, 1.2, -1.4);
    sh.position.x = 0; sh.position.z = 0;
    rig.scene.add(sh);
    rig.floors = { shadow: sh, contact: sh, caustic: sh, base: null };
  } catch (e) {}
}
function fit(rig) {
  if (!rig || !rig.camera || !rig.group) return;
  var T = window.THREE;
  var tan = Math.tan(rig.camera.fov * Math.PI / 360);
  var maxDrop = tan * rig.camera.position.z * 0.30;
  if (rig.dropY > maxDrop) rig.dropY = maxDrop;
  if (rig.dropY < -maxDrop) rig.dropY = -maxDrop;
  if (window.GEM_SCENE && window.GEM_SCENE.frame) window.GEM_SCENE.frame(rig);
  if (!T) return;
  var tries = 0;
  while (tries < 6) {
    rig.camera.updateMatrixWorld();
    var box;
    try { box = new T.Box3().setFromObject(rig.group); }
    catch (e) { return; }
    var pts = [new T.Vector3(0, box.max.y, 0), new T.Vector3(0, box.min.y, 0)];
    if (rig.floors && rig.floors.shadow) pts.push(rig.floors.shadow.position.clone());
    var ok = true, i, v;
    for (i = 0; i < pts.length; i++) {
      v = pts[i].project(rig.camera);
      if (Math.abs(v.x) > 0.95 || Math.abs(v.y) > 0.92) { ok = false; break; }
    }
    if (ok) break;
    rig.camera.position.z *= 1.12;
    rig.camera.updateProjectionMatrix();
    tries++;
  }
}
window.PITCH_GEM_STAGE = { clear: clearStage, fit: fit };
})();
