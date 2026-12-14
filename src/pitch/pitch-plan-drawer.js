/* ADAM/PAGE — src/pitch/pitch-plan-drawer.js · phased-backlog drawer: hidden mount, pills, .md export */
// Mirrors fund-drawer lifecycle: hidden attr → reflow read → .open class (slide .32s) → re-hide at 330ms, scroll lock, focus return.
var planReturnFocus = null, planSpyBound = false;
function planBackdrop() { return document.getElementById('mvp-backdrop'); }
function planPanel() { return document.getElementById('mvp-drawer'); }
function planBody() { return document.getElementById('mvp-drawer-body'); }
function planClean(t) { return (t || '').replace(/\s+/g, ' ').trim(); }
function planPills() { return document.querySelectorAll('[data-pill]'); }
function planSetPill(id) {
  Array.prototype.forEach.call(planPills(), function (p) {
    var on = !!id && p.getAttribute('data-pill') === id;
    if (on) { p.classList.add('is-active'); p.setAttribute('aria-current', 'true'); }
    else { p.classList.remove('is-active'); p.removeAttribute('aria-current'); }
  });
}
function openPlanDrawer() {
  var d = planPanel(), b = planBackdrop(); if (!d || !b) return;
  planReturnFocus = document.activeElement;
  b.hidden = false; d.hidden = false; void d.offsetWidth;
  b.classList.add('open'); d.classList.add('open'); document.body.style.overflow = 'hidden';
  var body = planBody(); if (body) body.scrollTop = 0;
  var pills = planPills(); planSetPill(pills.length ? pills[0].getAttribute('data-pill') : null);
  var c = document.getElementById('mvp-drawer-close'); if (c) c.focus();
  planSpy();
}
function closePlanDrawer() {
  var d = planPanel(), b = planBackdrop(); if (!d || d.hidden) return;
  if (b) b.classList.remove('open');
  d.classList.remove('open'); document.body.style.overflow = '';
  setTimeout(function () { if (b) b.hidden = true; d.hidden = true; }, 330);
  var ret = planReturnFocus; planReturnFocus = null;
  if (ret && ret.focus && document.contains(ret)) ret.focus();
}
function planGo(id) {
  var body = planBody(), el = id ? document.getElementById(id) : null; if (!body || !el) return;
  planSetPill(id);
  body.scrollTop = body.scrollTop + el.getBoundingClientRect().top - body.getBoundingClientRect().top - 12;
}
function planSpy() {
  if (planSpyBound) return; var body = planBody(); if (!body) return;
  planSpyBound = true;
  body.addEventListener('scroll', function () {
    var secs = body.querySelectorAll('.mvp-sec'), cur = null, edge = body.getBoundingClientRect().top + 120;
    Array.prototype.forEach.call(secs, function (s) { if (s.getBoundingClientRect().top <= edge) cur = s.id; });
    if (!cur && secs.length) cur = secs[0].id;
    if (cur) planSetPill(cur);
  }, { passive: true });
}
function planLabeled(k, v) { return '**' + planClean(k) + ':** ' + planClean(v); }
function planCardLines(card, out) {
  Array.prototype.forEach.call(card.querySelectorAll('.mvp-phase-row'), function (row) {
    var k = row.querySelector('.mvp-phase-k'), p = row.querySelector('p');
    if (k && p) out.push(planLabeled(k.textContent, p.textContent));
  });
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
    L.push('## ' + clean((n ? clean(n.textContent) + ' · ' : '') + (h ? h.textContent : 'Phase')));
    planCardLines(a, L); L.push('');
  });
  var table = body.querySelector('.mvp-scen-table'), rows = table ? table.querySelectorAll('tbody tr') : [];
  if (rows.length) {
    var cols = [], head = table.querySelector('thead tr');
    if (head) Array.prototype.forEach.call(head.children, function (th) { cols.push(clean(th.textContent) || '—'); });
    if (!cols.length) cols = ['Scenario', 'Phase', 'Signal', 'Notes'];
    L.push('## Scenarios', '', '| ' + cols.join(' | ') + ' |', '|' + cols.map(function () { return ' --- |'; }).join(''));
    Array.prototype.forEach.call(rows, function (tr) {
      L.push('| ' + Array.prototype.map.call(tr.querySelectorAll('td'), function (td) { return clean(td.textContent); }).join(' | ') + ' |');
    });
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
  var pill = t.closest('[data-pill]');
  if (pill) { planGo(pill.getAttribute('data-pill')); return; }
  if (t.closest('[data-export-plan]')) exportPlanDrawerMD();
});
document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closePlanDrawer(); });
window.openPlanDrawer = openPlanDrawer; window.closePlanDrawer = closePlanDrawer; window.exportPlanDrawerMD = exportPlanDrawerMD;
