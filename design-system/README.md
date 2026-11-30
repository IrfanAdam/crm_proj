# CRM Design System — Chapters 1–5

One order every layer follows. Doc → gallery tab → spec section.

| # | Chapter | Doc | Gallery tabs |
|---|---|---|---|
| 1 | Language | `design-system/docs/visual-language.md` (spec source; rendered in-gallery) | Language |
| 2 | Foundations | `design-system/docs/phase-1-foundations-tokens.md` + `design-system/tokens.css` | Color · Typography · Spacing · Radius · Shadow · Motion · Iconography |
| 3 | Components | `design-system/docs/phase-3-components.md` | Actions · Identity · Form (`text`) · Choice · Navigation (`nav`) · Overlays · Data · Cards |
| 4 | Patterns + Pages | `design-system/docs/phase-4-patterns.md` + `design-system/docs/phase-2-hierarchy-layout.md` | Operate · Monitor · Reports |
| 5 | Audit | `design-system/docs/phase-5-motion-gamification.md` (quarantine + gates) | Motion · Gems |

- `DESIGN.md` (repo root): machine-readable spec — lint with
  `npx -y @google/design.md lint DESIGN.md`.
- `design-system/tokens.css`: single-source token space (Tier 1→2→3).
- `design-system/references/` + `REGISTRY.md`: append-only intake + polish loop.
- `.hermes/plans/2026-09-23_002500-design-system-consolidation.md`: ground-up build plan.
- `design-system/docs/visual-language.md`: Chapter 1 — principles, registers, roles, composition law (2026-09-22, extended Phase 1).

## Front door — how a page enters

The system exists so a page is composed from library patterns,
never re-drawn from a screenshot. New work names its layer,
reuses the `src/patterns/` spec, and follows this rule verbatim:

"here's a rough X sample, add it to the system" → Intake (layer ID) → reverse-engineer tokens → §3 spec → flag deviations.

## Coverage — what the system proves, and where

| Area | Box | Proof |
|---|---|---|
| Tokens — 3-tier source, swap-slot, generated CSS | ✅ covered | `design-system/docs/audit-checklist.md` §1 — `node scripts/lint-tokens.mjs` → 0 leaks · 2,489 files · 0 over-limit |
| Contrast — 54 pairs, AA / AA-large floors | ✅ covered | §2 — `node tests/contrast.test.mjs` → all pairs pass; token-driven pairs + dark theme still ungated |
| Components — 35 dirs, 32 live documented | ✅ covered | `node tests/visual-language.test.mjs` → articles 32/32 (3 rigs excluded by plan); `ds-docs-delight` intro<lab<spec 10/10 |
| Docs pages — 23 panels, intro→lab→spec | ✅ covered | `node tests/ds-docs-experience.test.mjs` → 100/100; `ds-docs-delight` → 100/100 · tabs 23/23 |
| Patterns — 6 dirs + feedback law | ✅ covered | `node tests/ds-patterns.test.mjs` → 8/8 · 6/6 dirs · 47/47 tokens; `ds-feedback` → 7 states × 6 fields · budget 90/100 |
| Motion — token durations, elastic scroll, reduced motion | ✅ covered | `node tests/motion-tokens.test.mjs` → 3/3 · 140 sheets, 0 core raw durations, 42/53 guarded, 19/19 tokens; `morph-timing` pass |
| Mobile — drawer, 44px targets, 700px breakpoint | ◐ open | `ds-docs-delight` reads drawer + 700px + 44px from CSS text; no `tests/mobile-viewport.test.mjs`, no rendered 375px |
| Gates + ceremony — 23-step chain, DESIGN.md lint | ✅ covered | `package.json` test script — 23 steps incl. `scripts/lint-ceremony.mjs` → 0 leaks · 124 files · 9 surfaces, and `visual-language` 5/5; DESIGN.md lint → 0 errors · 0 warnings |

**Still ungated:** token-driven contrast pairs (`contrast-tokens`), dark
theme pairs (`contrast-dark`), pattern-built gallery surfaces
(`ds-pattern-surfaces`) and a 375px render (`mobile-viewport`).
Everything else above runs in `npm test`, and each green row names a
gate that exists.

Walk it: `design-system/docs/audit-checklist.md` — one section per area,
every item names its command and pass condition.
