# Audit checklist — walk it, don't read the plan

Run top to bottom. Each item names the command or file and the one-line pass
condition. Flag every element **✓ compliant** / **⚠ deviation** / **∅ gap**; a
gap needs an owner file before the phase can close. Nothing here is green by
assumption: items with no gate say so and name the file that should carry one.

**Intake (when a screen fails):** "here's a rough X sample, add it to the system"
→ Intake (layer ID) → reverse-engineer tokens → §3 spec → flag deviations.

## 1. Tokens
- [ ] **No raw paint outside the source** — `node scripts/lint-tokens.mjs` → exit 0, `0 raw leaks` (≈2.5k files scanned; 0 files scanned is a hard fail, not a pass).
- [ ] **File budget holds** — same run → `0 over-limit`; any file over 100 lines fails it.
- [ ] **Generated CSS matches source** — `npm run build` (package.json) → `git status --short design-system/tokens.css` empty afterwards.
- [ ] **Machine spec parses** — `npx -y @google/design.md lint DESIGN.md` → exit 0, `"errors": 0`. Warnings are counted in §8, not waived.
- [ ] **Swap-slot intact** — `grep -n -- '--signal' design-system/tokens.css` → `--signal:var(--primitive-sapphire-ui-500)`; repointing it re-themes without a rename.

## 2. Contrast
- [ ] **Every declared pair clears its floor** — `node tests/contrast.test.mjs` → exit 0, `✓ contrast — all pairs pass`.
- [ ] **Amethyst fill clears AA at its shipped size** — same run → `goal-bar fill on white … 7.82`; `src/components/GoalBar/goal-bar.css` fills with `--primitive-amethyst-500`, and the 700 step stays gem-only.
- [ ] **Muted never a decorative hue** — `grep -n 'text.muted' tests/contrast.test.mjs` → `#737373 on #fafafa` asserted; ladder is neutral-only.
- [ ] **∅ UNGATED** — the pair list is hand-typed hex, not read from `design-system/tokens.css`; a ramp edit can break a pair silently. Should carry: `tests/contrast-tokens.test.mjs`.
- [ ] **∅ UNGATED** — dark theme: the `[data-theme="dark"]` block in `design-system/tokens.css` does not re-point `--role-measure`/`--role-measure-strong`, so the light amethyst lands on `#292929` at 3.52 and 1.86:1. No shipped surface sets `data-theme="dark"` (no toggle, no `prefers-color-scheme` handler), so no dark pair is asserted. Should carry: `tests/contrast-dark.test.mjs`.

## 3. Components
- [ ] **Each doc page is intro → lab → spec** — `node tests/ds-docs-delight.test.mjs` → `labFrames=10 intro<lab<spec=10`.
- [ ] **One H1 per panel (23)** — same run → `frames=23 exactlyOne=23`.
- [ ] **Pattern-level a11y contract** — `node tests/a11y/audit.test.mjs` → `✓ a11y audit — 16 checks, 0 violations`.
- [ ] **Mechanics token shim** — `node tests/mechanics-tokens.test.mjs` → all required tokens present, exit 0.
- [ ] **∅ UNGATED** — nothing maps `src/components/*` to docs. Today 32/35 have a same-named intro, `KpiStat`→`kpi` and `Overlay`→`overlays` are silent aliases, and `GlassDeck`/`IllusionCube`/`IntelCube` have none. Should carry: `tests/ds-component-docs.test.mjs`.

## 4. Docs pages
- [ ] **Docs experience ≥85/100** — `node tests/ds-docs-experience.test.mjs` → exit 0 (100/100 today).
- [ ] **Docs delight ≥85 and hygiene ≥12** — `node tests/ds-docs-delight.test.mjs` → exit 0 (100/100, hygiene 15/15 today).
- [ ] **Every nav tab resolves** — same run → `nav tabs: tabs=23 panels=23 resolved=23`.
- [ ] **Deep links survive reload** — same run → `nav hash: location.hash=true dsTab=true panelLookup=true`.
- [ ] **Chapter order declared** — `design-system/README.md` lists Chapters 1–5 and `gallery.html` opens on `data-tab="language"`.

## 5. Patterns
- [ ] **All six pattern dirs documented** — `node tests/ds-patterns.test.mjs` → `coverage — 6/6 dirs in the table`.
- [ ] **No dead citation** — same run → `citations — 43/43 named paths exist`; `fields — 6/6` state combines/layout/when/else.
- [ ] **Feedback law, 5 states × 6 fields** — `node tests/ds-feedback.test.mjs` → `5/5 detectors`, `budget 68/100`.
- [ ] **Transient vs temporal** — `node tests/temporal.test.mjs` → `✓ temporal — windows, filters, scale math pass`.
- [ ] **Seven funnel states, in order** — `node tests/funnel-machine.test.mjs` → `FUNNEL_STATES covers 7 stages`.
- [ ] **Demo surfaces composed from patterns** — ∅ **UNGATED**: the gallery `operate`/`monitor`/`reports` panels in `gallery.html` are hand-built markup; no test asserts they use `OperateScreen`/`MonitorScreen`/`ReportsMatrix`. Should carry: `tests/ds-pattern-surfaces.test.mjs`.

## 6. Motion
- [ ] **Sheet morph endpoints + monotonic close** — `node tests/morph-timing.test.mjs` → exit 0.
- [ ] **Elastic scroll + tilt** — `node tests/illusion-timeline.test.mjs`, `node tests/illusion-audio.test.mjs` → exit 0.
- [ ] **Reduced motion honored** — `node tests/a11y/audit.test.mjs` → `prefers-reduced-motion in opps-home.css` and `activity-strip.css`.
- [ ] **∅ UNGATED** — no gate asserts every duration comes from `--motion-*` outside those two files. Should carry: `tests/motion-tokens.test.mjs`.

## 7. Mobile
- [ ] **Drawer closes three ways** — `node tests/ds-docs-delight.test.mjs` → `aria-expanded=true scrim=true escape=true`.
- [ ] **44px tap targets at 700px** — same run → `navRow=44px chip=44px need>=44`.
- [ ] **No fixed min-width ≥100px** — same run → `>=100px=0`.
- [ ] **Breakpoints stay raw px** — `design-system/docs/phase-2-hierarchy-layout.md` → ≤767 / ≥768 mapping stated; tokens are invalid inside `@media`.
- [ ] **∅ UNGATED** — no gate renders a 375px viewport; the docs gates parse CSS text only. Should carry: `tests/mobile-viewport.test.mjs`.

## 8. Gates
- [ ] **The chain is green** — `npm test` (package.json: lint:tokens → 15 tests → plan:names → ds-track → verify:atlas → verify:mechanics, 20 steps) → exit 0.
- [ ] **Atlas + mechanics manifests fresh** — `node scripts/generate-arch-atlas.mjs --check` and `node scripts/generate-mechanics-graph.js --check` → `✓ verify:atlas` / `✓ verify:mechanics`.
- [ ] **Every gate on disk is wired** — `for f in $(find tests -name '*.test.mjs'); do grep -q "$f" package.json || echo "unwired: $f"; done` → no output.
- [ ] **Plan traceability** — `node scripts/plan-names.mjs` (23 plans named) and `node scripts/ds-track.mjs` (577 DS commits linked) → exit 0.
- [ ] **Changelog cancels resolve** — `node tests/changelog-cancelled.test.mjs` → exit 0.
- [ ] **Atlas shell mounts** — `node tests/atlas-shell.test.mjs`, `node tests/arch-atlas.test.mjs` → exit 0.
- [ ] **DESIGN.md orphans counted, not waived** — lint today: 0 errors, 40 `orphaned-tokens`. ∅ **UNGATED**: no test pins the count. Should carry: `tests/design-md-orphans.test.mjs`.
