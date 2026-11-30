/* ADAM/DS — src/ds/gallery-hero.js · hero + pager [plan:2026-09-29_132702-ds-docs-experience.md#phase-2] */
// Exports: dsHero, dsPager (globals, consumed by gallery-shell.js)
// Human label for a panel: the nav button's text, else the slug title-cased
const dsHeroLabel = (name) => {
  const btn = document.querySelector('.dnav__item[data-tab="' + name + '"]');
  const label = btn ? btn.textContent.trim() : '';
  if (label) return label;
  return name
    .split(/[-_]+/)
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
};
const dsHero = (name) => {
  const f = document.querySelector('[data-panel="' + name + '"]');
  if (!f) return;
  const ph = f.querySelector('[data-panel-hero] h1');
  const box = f.querySelector('[data-panel-hero]');
  if (!ph || !box) return;
  if (!ph.textContent) {
    const label = dsHeroLabel(name);
    if (label) ph.textContent = label;
  }
  box.hidden = false;
};
const dsPager = (name) => {
  const p = document.getElementById('dpager');
  if (!p) return;
  const i = DS_ORDER.indexOf(name);
  const pr = p.querySelector('[data-prev]');
  const nx = p.querySelector('[data-next]');
  if (pr) {
    if (i > 0) {
      pr.href = '#' + DS_ORDER[i - 1];
      pr.textContent = '← ' + DS_ORDER[i - 1];
      pr.hidden = false;
      pr.onclick = (e) => { e.preventDefault(); dsTab(DS_ORDER[i - 1]); };
    } else pr.hidden = true;
  }
  if (nx) {
    if (i >= 0 && i < DS_ORDER.length - 1) {
      nx.href = '#' + DS_ORDER[i + 1];
      nx.textContent = DS_ORDER[i + 1] + ' →';
      nx.hidden = false;
      nx.onclick = (e) => { e.preventDefault(); dsTab(DS_ORDER[i + 1]); };
    } else nx.hidden = true;
  }
};
