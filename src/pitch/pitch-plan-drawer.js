/* ADAM/PAGE — src/pitch/pitch-plan-drawer.js · phased-backlog drawer: one-scroll, scroll-spy tabs, .md export */
// Mirrors fund-drawer lifecycle: hidden attr → reflow read → .open class (slide .32s) → re-hide at 330ms, scroll lock, focus return.
var planReturnFocus = null, planSpyBound = false, PLAN_ORDER = ['mvp-sec-research', 'mvp-sec-scope', 'mvp-sec-reqs', 'mvp-sec-nfr', 'mvp-sec-principles', 'mvp-sec-phases', 'mvp-sec-scenarios'];
function planBackdrop() { return document.getElementById('mvp-backdrop'); } function planPanel() { return document.getElementById('mvp-drawer'); } function planBody() { return document.getElementById('mvp-drawer-body'); } function planClean(t) { return (t || '').replace(/\s+/g, ' ').trim(); } function planTabs() { return document.querySelectorAll('#mvp-drawer [data-tab]'); } function planId(t) { return t.getAttribute('data-tab') || t.getAttribute('data-pill'); }
function planMark(id) {
  var idx = PLAN_ORDER.indexOf(id);
  Array.prototype.forEach.call(planTabs(), function (t, i) {
    var on = planId(t) === id;
    t.setAttribute('aria-selected', on ? 'true' : 'false'); t.tabIndex = on ? 0 : -1;
    if (on) { t.setAttribute('aria-current', 'step'); t.classList.add('is-active'); } else { t.removeAttribute('aria-current'); t.classList.remove('is-active'); }
    if (idx > -1 && i < idx) t.classList.add('is-done'); else t.classList.remove('is-done');
  });
}
function planGo(id) {
  var body = planBody(), el = id ? document.getElementById(id) : null; if (!body || !el) return; planMark(id);
  var top = body.scrollTop + el.getBoundingClientRect().top - body.getBoundingClientRect().top - 12;
  var smooth = !window.matchMedia || !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  try { body.scrollTo({ top: top, behavior: smooth ? 'smooth' : 'auto' }); } catch (e) { body.scrollTop = top; }
}
function planSpy() {
  if (planSpyBound) return; var body = planBody(); if (!body) return; planSpyBound = true;
  body.addEventListener('scroll', function () {
    var secs = body.querySelectorAll('.mvp-sec'), cur = null, edge = body.getBoundingClientRect().top + 120;
    Array.prototype.forEach.call(secs, function (s) { if (s.getBoundingClientRect().top <= edge) cur = s.id; });
    if (!cur && secs.length) cur = secs[0].id; if (cur) planMark(cur);
  }, { passive: true });
}
function openPlanDrawer() {
  var d = planPanel(), b = planBackdrop(); if (!d || !b) return;
  planReturnFocus = document.activeElement;
  b.hidden = false; d.hidden = false; void d.offsetWidth;
  b.classList.add('open'); d.classList.add('open'); document.body.style.overflow = 'hidden';
  var body = planBody(); if (body) body.scrollTop = 0; planMark(PLAN_ORDER[0]); planSpy();
  var c = document.getElementById('mvp-drawer-close'); if (c) c.focus();
}
function closePlanDrawer() {
  var d = planPanel(), b = planBackdrop(); if (!d || d.hidden) return;
  if (b) b.classList.remove('open');
  d.classList.remove('open'); document.body.style.overflow = '';
  setTimeout(function () { if (b) b.hidden = true; d.hidden = true; }, 330);
  var ret = planReturnFocus; planReturnFocus = null;
  if (ret && ret.focus && document.contains(ret)) ret.focus();
}
function planTabStep(dir) {
  var tabs = planTabs(), cur = -1, next;
  Array.prototype.forEach.call(tabs, function (t, i) { if (t.getAttribute('aria-selected') === 'true') cur = i; });
  next = cur + dir; if (next < 0) next = tabs.length - 1; if (next >= tabs.length) next = 0;
  var t = tabs[next]; if (!t) return; planGo(planId(t)); if (t.focus) t.focus();
}
function planLabeled(k, v) { return '**' + planClean(k) + ':** ' + planClean(v); }
function planCardLines(card, out) {
  Array.prototype.forEach.call(card.querySelectorAll('.mvp-phase-row'), function (row) { var k = row.querySelector('.mvp-phase-k'), p = row.querySelector('p'); if (k && p) out.push(planLabeled(k.textContent, p.textContent)); });
  var g = card.querySelector('.mvp-phase-gate');
  if (g) { var gk = g.querySelector('.mvp-phase-k'), gp = g.querySelector('p'); if (gk && gp) out.push(planLabeled(gk.textContent, gp.textContent)); }
  return out;
}
function planPhasesMarkdown() {
  var body = planBody(); if (!body) return '';
  var L = ['# MVP phased backlog — scenario, not forecast', ''], clean = planClean;
  Array.prototype.forEach.call(body.querySelectorAll('.mvp-phase'), function (a) {
    if (a.classList.contains('is-rule')) return;
    var n = a.querySelector('.mvp-phase-n'), h = a.querySelector('h4');
    L.push('## ' + clean((n ? clean(n.textContent) + ' · ' : '') + (h ? h.textContent : 'Phase'))); planCardLines(a, L); L.push('');
  });
  var table = body.querySelector('.mvp-scen-table'), rows = table ? table.querySelectorAll('tbody tr') : [];
  if (rows.length) {
    var cols = [], head = table.querySelector('thead tr');
    if (head) Array.prototype.forEach.call(head.children, function (th) { cols.push(clean(th.textContent) || '—'); });
    if (!cols.length) cols = ['Scenario', 'Phase', 'Signal', 'Notes'];
    L.push('## Scenarios', '', '| ' + cols.join(' | ') + ' |', '|' + cols.map(function () { return ' --- |'; }).join(''));
    Array.prototype.forEach.call(rows, function (tr) { L.push('| ' + Array.prototype.map.call(tr.querySelectorAll('td'), function (td) { return clean(td.textContent); }).join(' | ') + ' |'); });
    L.push('');
  }
  var rule = body.querySelector('.mvp-phase.is-rule');
  if (rule) { L.push('## Standing rules', ''); planCardLines(rule, L); L.push(''); }
  var foot = body.querySelector('.mvp-footnote'); if (foot) L.push('_' + clean(foot.textContent) + '_');
  return L.join('\n');
}
function exportPlanDrawerMD() {
  var md = planPhasesMarkdown(); if (!md) return;
  var url = URL.createObjectURL(new Blob([md], { type: 'text/markdown' })), a = document.createElement('a');
  a.href = url; a.download = 'mvp-phased-backlog.md'; document.body.appendChild(a); a.click();
  setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 400);
}
document.addEventListener('click', function (e) {
  var t = e.target; if (!t || !t.closest) return;
  if (t.closest('[data-open-plan]')) { e.preventDefault(); openPlanDrawer(); return; }
  if (t.closest('#mvp-backdrop') || t.closest('[data-close-plan]')) { e.preventDefault(); closePlanDrawer(); return; }
  var cb = t.closest('[data-car]'); if (cb) { var cw = cb.closest('.mvp-car'), tr = cw ? cw.querySelector('.mvp-strip') : null; if (tr) { var dx = parseFloat(cb.getAttribute('data-car')) * tr.clientWidth * 0.85, ok = !window.matchMedia || !window.matchMedia('(prefers-reduced-motion: reduce)').matches; try { tr.scrollBy({ left: dx, behavior: ok ? 'smooth' : 'auto' }); } catch (e) { tr.scrollLeft += dx; } } return; }
  var tab = t.closest('[data-tab]') || t.closest('[data-pill]');
  if (tab) { planGo(planId(tab)); return; }
  if (t.closest('[data-export-plan]')) exportPlanDrawerMD();
});
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') { closePlanDrawer(); return; }
  if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && e.target && e.target.closest && e.target.closest('[data-tab]')) { e.preventDefault(); planTabStep(e.key === 'ArrowRight' ? 1 : -1); }
});
window.openPlanDrawer = openPlanDrawer; window.closePlanDrawer = closePlanDrawer; window.exportPlanDrawerMD = exportPlanDrawerMD; window.planGo = planGo; window.planMark = planMark;
