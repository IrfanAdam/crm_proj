/* ADAM/PAGE — src/pitch/pitch-fund-drawer.js · scenario drawer: open/close, pill render, md export */
var FUND_RAISE = 400000, FUND_FX = 87, FUND_MO = 18;
var FUND_SC = {
  minimal: { label: 'Minimal', burn: 15000, m6: 2000, note: 'One pilot org, single adapter. Slowest MRR, longest runway, thinnest proof.' },
  conservative: { label: 'Conservative', burn: 16000, m6: 5000, note: 'Two to three pilots, core loop validated. Field costs lift burn; early MRR fractions.' },
  ok: { label: 'OK · base', burn: 15000, m6: 8000, note: 'Org-configured logic live, multi-CRM path open. MRR tracks toward $8K on renewals.' },
  ideal: { label: 'Ideal', burn: 18000, m6: 12000, note: 'Multi-org scale, forecast story proven. Highest burn, fastest past $8K — only if every gate passes.' }
};
var fundCurrent = 'ok', fundReturn = null;
function fundUSD(v) { if (v < 1000) return '$' + Math.round(v); if (v < 1000000) return '$' + Math.round(v / 1000) + 'K'; return '$' + (v / 1000000) + 'M'; }
function fundINR(v) { var r = v * FUND_FX; if (r < 100000) return '₹' + Math.round(r / 1000) + 'K'; if (r < 10000000) return '₹' + Math.round(r / 100000) + 'L'; return '₹' + (r / 10000000).toFixed(1) + ' Cr'; }
function fundMoney(v) { return fundUSD(v) + ' · ' + fundINR(v); }
function fundMRR(sc, m) { var base = sc.m6 * Math.min(m / 6, 1); return Math.round(base + (m > 6 ? sc.m6 * (m - 6) * 0.08 : 0)); }
function fundSeries(id) { var sc = FUND_SC[id], left = FUND_RAISE, out = [], m; for (m = 1; m <= FUND_MO; m++) { var r = fundMRR(sc, m); left -= Math.max(sc.burn - r, 0); out.push({ m: m, burn: sc.burn, mrr: r, left: Math.max(Math.round(left), 0) }); } return out; }
function fundRunway(id) { var s = fundSeries(id), i; for (i = 0; i < s.length; i++) if (s[i].left <= 0) return 'M' + s[i].m; return FUND_MO + '+ mo'; }
function fundKPI(l, v) { return '<div class="fund-metric"><div class="fund-metric-label">' + l + '</div><div class="fund-metric-value">' + v + '</div><div class="fund-qual">scenario</div></div>'; }
function renderFund(id) {
  if (!FUND_SC[id]) id = 'ok'; fundCurrent = id;
  var rows = document.getElementById('fund-rows'); if (!rows) return;
  var sc = FUND_SC[id], s = fundSeries(id);
  document.getElementById('fund-assump').textContent = sc.note + ' Base burn ' + fundMoney(sc.burn) + '/mo · M6 MRR ' + fundMoney(sc.m6) + ' · scenario model.';
  document.getElementById('fund-kpis').innerHTML = fundKPI('Raise', fundMoney(FUND_RAISE)) + fundKPI('Burn', fundMoney(sc.burn) + ' /mo') + fundKPI('Runway', fundRunway(id)) + fundKPI('M6 MRR', fundMoney(sc.m6));
  document.getElementById('fund-table-label').textContent = sc.label + ' · ' + FUND_MO + '-mo scenario · $400K raise';
  rows.innerHTML = s.map(function (r) { return '<tr><td>M' + r.m + '</td><td class="fund-num">' + fundMoney(r.burn) + '</td><td class="fund-num">' + fundMoney(r.mrr) + '</td><td class="fund-num">' + fundMoney(r.left) + '</td></tr>'; }).join('');
  Array.prototype.forEach.call(document.querySelectorAll('[data-fsc]'), function (p) { p.setAttribute('aria-selected', p.dataset.fsc === id ? 'true' : 'false'); });
}
function openFundDrawer() {
  var d = document.getElementById('fund-drawer'), b = document.getElementById('fund-backdrop'); if (!d || !b) return;
  fundReturn = document.activeElement; renderFund(fundCurrent);
  b.hidden = false; d.hidden = false; void d.offsetWidth;
  b.classList.add('open'); d.classList.add('open'); document.body.style.overflow = 'hidden';
  document.getElementById('fund-drawer-body').scrollTop = 0; document.getElementById('fund-drawer-close').focus();
}
function closeFundDrawer() {
  var d = document.getElementById('fund-drawer'), b = document.getElementById('fund-backdrop'); if (!d || d.hidden) return;
  b.classList.remove('open'); d.classList.remove('open'); document.body.style.overflow = '';
  setTimeout(function () { b.hidden = true; d.hidden = true; }, 330);
  if (fundReturn && document.contains(fundReturn)) fundReturn.focus();
}
function fundDrawerToMarkdown() {
  var sc = FUND_SC[fundCurrent];
  var L = ['# Funding scenarios — ' + sc.label + ' (active)', '', sc.note, '', 'Scenario model — plan, not promise. Raise $400K · base burn $15K/mo · OK-base M6 MRR $8K.', '', '| Mo | Burn (USD) | MRR (USD) | Funding left (USD) |'];
  L.push('| --- | --- | --- | --- |');
  fundSeries(fundCurrent).forEach(function (r) { L.push('| M' + r.m + ' | ' + r.burn + ' | ' + r.mrr + ' | ' + r.left + ' |'); });
  return L.join('\n');
}
function exportFundDrawerMD() {
  var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([fundDrawerToMarkdown()], { type: 'text/markdown' }));
  a.download = 'fund-scenarios-' + fundCurrent + '.md'; document.body.appendChild(a); a.click(); a.remove();
}
document.addEventListener('click', function (e) {
  if (e.target.closest('[data-fsc]')) renderFund(e.target.closest('[data-fsc]').dataset.fsc);
  else if (e.target.closest('[data-fund-open]')) openFundDrawer();
  else if (e.target.closest('[data-fund-export]')) exportFundDrawerMD();
  else if (e.target.closest('#fund-backdrop') || e.target.closest('[data-fund-close]')) closeFundDrawer();
});
document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeFundDrawer(); });
document.addEventListener('ds:doc', function () { renderFund(fundCurrent); });
renderFund(fundCurrent);
