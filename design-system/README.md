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

## Coverage — what the system proves, and where

| Area | Box | Proof |
|---|---|---|
| Tokens — 3-tier source, swap-slot, generated CSS | ✅ covered | `audit-checklist.md` §1 — `node scripts/lint-tokens.mjs` → 0 leaks, ≈2.5k files |
| Contrast — 54 pairs, AA / AA-large floors | ✅ covered | §2 — `node tests/contrast.test.mjs` → all pairs pass; dark theme still ungated |
| Components — 35 dirs, 34 doc pages | ◐ open | §3 — 3 rigs undocumented, parity ungated |
| Docs pages — 23 gallery panels, intro→lab→spec | ✅ covered | §4 — `node tests/ds-docs-delight.test.mjs` → 100/100 |
| Patterns — 6 dirs + feedback law | ✅ covered | §5 — `node tests/ds-patterns.test.mjs` 8/8, `ds-feedback` 5/5 |
| Motion — morph curves, elastic scroll, reduced motion | ◐ open | §6 — no global duration/reduced-motion gate |
| Mobile — drawer, 44px targets, 700px breakpoint | ◐ open | §7 — no 375px render gate |
| Gates — 20-step chain, DESIGN.md lint | ◐ open | §8 — 40 orphan-token warnings still uncounted |

**Open now:** the feedback law and pattern library are in progress, not missing — `design-system/docs/feedback.md` (68 lines) and `prototype/gallery/patterns.md` + `src/patterns/OppsHome/README.md` exist and pass their gates; `ds-feedback`, `ds-patterns` and `tests/a11y/audit.test.mjs` are all chained in `npm test` (20 steps) and `verify:atlas` is fresh. Remaining: 7 checks are UNGATED (§2 token-driven contrast, §2 dark-theme pairs, §3 component parity, §5 surface composition, §6 motion tokens, §7 viewport, §8 orphan count).

Walk it: `design-system/docs/audit-checklist.md` — one section per area, every item names its command and pass condition.
