/* ADAM/PAGE — src/pitch/pitch-plan-drawer.js · phased-backlog drawer: slide/fade lifecycle, phase pills, .md export */
// Delegated clicks (fragment injects async) · mirrors heal plan-drawer lifecycle: slide .32s, scrim fade .25s, scroll lock, focus, backdrop/close/Escape dismiss.
var PLAN_ROOT_ID = "mvp-plan-drawer", planReturnFocus = null, planSpyBound = false;
function planRoot() { return document.getElementById(PLAN_ROOT_ID); }
function openPlanDrawer() {
  var r = planRoot(); if (!r || r.classList.contains("is-open")) return;
  planReturnFocus = document.activeElement; r.classList.add("is-open");
  document.body.style.overflow = "hidden";
  var b = r.querySelector(".mvp-plan-body"); if (b) b.scrollTop = 0;
  planClearPills(r);
  var c = r.querySelector(".mvp-plan-close"); if (c) c.focus();
  planSpyInit(r);
}
function closePlanDrawer() {
  var r = planRoot(); if (!r || !r.classList.contains("is-open")) return;
  r.classList.remove("is-open"); document.body.style.overflow = "";
  if (planReturnFocus && planReturnFocus.focus) { try { planReturnFocus.focus(); } catch (e) {} }
  planReturnFocus = null;
}
function planClearPills(r) { (r || planRoot() || document).querySelectorAll('[data-pill]').forEach(function (p) { p.classList.remove("is-active"); }); }
function planGo(id, pill) {
  var el = document.getElementById(id); if (!el) return;
  planClearPills(); if (pill) pill.classList.add("is-active");
  var b = planRoot().querySelector(".mvp-plan-body"); if (!b) return;
  b.scrollTop = b.scrollTop + el.getBoundingClientRect().top - b.getBoundingClientRect().top - 12;
}
function planSpyInit(r) {
  if (planSpyBound) return; var b = r.querySelector(".mvp-plan-body"); if (!b) return;
  planSpyBound = true;
  b.addEventListener("scroll", function () {
    var cards = Array.prototype.slice.call(b.querySelectorAll(".mvp-plan-phases .mvp-week"));
    var cur = null, edge = b.getBoundingClientRect().top + 120;
    cards.forEach(function (c) { if (c.getBoundingClientRect().top <= edge) cur = c.id; });
    if (!cur && cards.length) cur = cards[0].id;
    planClearPills(r);
    var pill = r.querySelector('[data-pill="' + cur + '"]'); if (pill) pill.classList.add("is-active");
  }, { passive: true });
}
function planPhasesMarkdown() {
  var r = planRoot(); if (!r) return "";
  var clean = function (t) { return t.trim().replace(/\s+/g, " "); };
  var lines = ["# MVP — phased backlog (scenario, not forecast)", ""];
  r.querySelectorAll(".mvp-plan-phases .mvp-week").forEach(function (w) {
    var h = w.querySelector("h4"), p = w.querySelector("p"), g = w.querySelector(".mvp-gate");
    lines.push("## " + (h ? clean(h.textContent) : "Phase"));
    if (p) lines.push("", clean(p.textContent));
    if (g) lines.push("", "**" + clean(g.querySelector("span").textContent) + ":** " + clean(g.textContent.replace(g.querySelector("span").textContent, "")));
    lines.push("");
  });
  var rows = r.querySelectorAll(".mvp-plan-scen tbody tr");
  if (rows.length) {
    lines.push("## Scenarios", "", "| Scenario | Burn / mo | MRR target | Funding left |", "|---|---|---|---|");
    rows.forEach(function (tr) { lines.push("| " + Array.prototype.map.call(tr.querySelectorAll("td"), function (td) { return clean(td.textContent); }).join(" | ") + " |"); });
    lines.push("");
  }
  var rules = r.querySelector(".mvp-plan-rules p");
  if (rules) lines.push("## Standing rules", "", clean(rules.textContent), "");
  lines.push("_Scenario model — planning figures, not commitments._");
  return lines.join("\n");
}
function exportPlanDrawerMD() {
  var md = planPhasesMarkdown(); if (!md) return;
  var blob = new Blob([md], { type: "text/markdown" });
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "mvp-phased-backlog.md";
  document.body.appendChild(a); a.click();
  setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 400);
}
document.addEventListener("click", function (e) {
  var t = e.target;
  var opener = t.closest ? t.closest("[data-open-plan]") : null;
  if (opener) { e.preventDefault(); openPlanDrawer(); return; }
  var closer = t.closest ? t.closest("[data-close-plan]") : null;
  if (closer) { e.preventDefault(); closePlanDrawer(); return; }
  var pill = t.closest ? t.closest("[data-pill]") : null;
  if (pill) { planGo(pill.getAttribute("data-pill"), pill); return; }
  var exp = t.closest ? t.closest("[data-export-plan]") : null;
  if (exp) { exportPlanDrawerMD(); }
});
document.addEventListener("keydown", function (e) {
  if (e.key === "Escape") closePlanDrawer();
});
window.openPlanDrawer = openPlanDrawer; window.closePlanDrawer = closePlanDrawer; window.exportPlanDrawerMD = exportPlanDrawerMD;
