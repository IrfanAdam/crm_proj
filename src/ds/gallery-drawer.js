/* ADAM/DS - src/ds/gallery-drawer.js - mobile drawer [plan:2026-09-29_132702-ds-docs-experience.md#phase-3] */
// Exports: gClose, gOpen (globals) - drawer toggles .is-open + scrim + body lock
const gtop = document.querySelector('.gtop__menu');
const scrim = document.querySelector('.gscrim');
const dnavEl = document.getElementById('dnav');
const G_FOCUSABLE = 'button, a[href], input, select, textarea, [tabindex]';
// visible focusables inside the drawer; tabindex="-1" is never a tab stop
const gFocusables = () => dnavEl ? Array.prototype.slice.call(dnavEl.querySelectorAll(G_FOCUSABLE))
  .filter((el) => el.getAttribute('tabindex') !== '-1' && (el.offsetParent !== null || el.getClientRects().length > 0)) : [];
// open state is read from the DOM (class or aria-expanded), never a private flag
const gIsOpen = () => !!((dnavEl && dnavEl.classList.contains('is-open')) || (gtop && gtop.getAttribute('aria-expanded') === 'true'));
let gReturnTo = null;
const gClose = () => {
  const wasOpen = gIsOpen();
  if (gtop) gtop.setAttribute('aria-expanded', 'false');
  if (scrim) scrim.hidden = true;
  if (dnavEl) dnavEl.classList.remove('is-open');
  document.body.classList.remove('is-locked');
  if (!wasOpen) return;
  const back = gReturnTo && document.contains(gReturnTo) && !gReturnTo.disabled && gReturnTo.getAttribute('tabindex') !== '-1' ? gReturnTo : gtop;
  if (back && typeof back.focus === 'function') back.focus();
  gReturnTo = null;
};
const gOpen = () => {
  gReturnTo = document.activeElement && document.activeElement !== document.body && document.activeElement !== document.documentElement && document.activeElement.getAttribute('tabindex') !== '-1' ? document.activeElement : gtop;
  if (gtop) gtop.setAttribute('aria-expanded', 'true');
  if (scrim) scrim.hidden = false;
  if (dnavEl) dnavEl.classList.add('is-open');
  // mobile only: the sticky .gtop bar paints over the drawer's head, so publish its measured bottom as
  // --dnav-top; only the 700px block reads it, so desktop can never inherit and a stale value is harmless
  if (window.matchMedia('(max-width:700px)').matches) {
    const gbar = document.querySelector('.gtop');
    if (gbar) document.documentElement.style.setProperty('--dnav-top', Math.round(gbar.getBoundingClientRect().bottom) + 'px');
  }
  document.body.classList.add('is-locked');
  // focus the container, not a field: no soft keyboard on open, and Tab still starts inside the drawer
  if (dnavEl) { if (!dnavEl.hasAttribute('tabindex')) dnavEl.setAttribute('tabindex', '-1'); dnavEl.focus(); }
};
if (gtop) gtop.addEventListener('click', () => {
  const o = gtop.getAttribute('aria-expanded') === 'true';
  if (o) gClose(); else gOpen();
});
if (scrim) scrim.addEventListener('click', gClose);
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') gClose(); });
// Tab trap - wraps only while the drawer is open; closed drawer keeps native Tab
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Tab' || !gIsOpen()) return;
  const items = gFocusables();
  if (!items.length) { e.preventDefault(); if (dnavEl) dnavEl.focus(); return; }
  const first = items[0], last = items[items.length - 1], active = document.activeElement;
  if (!dnavEl || !dnavEl.contains(active)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); return; }
  if (e.shiftKey && active === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && active === last) { e.preventDefault(); first.focus(); }
});
// auto-close on nav tap at <=700px — delegated (capture, chips call stopPropagation) so late-built chips close it
if (dnavEl) dnavEl.addEventListener('click', (e) => {
  if (e.target.closest('.dnav__item,.dnav__subitem') && window.matchMedia('(max-width:700px)').matches) gClose();
}, true);
