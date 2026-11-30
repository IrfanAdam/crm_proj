# Open decisions — four owner calls
Measured 2026-11-30 at HEAD 6102d2d; numbers are from the repo, not estimates.

## 1. navigation.md — index or §3 spec?
**Question:** Is `prototype/gallery/navigation.md` a link index into the six articles, or a §3 spec in its own right?

**Evidence**
- navigation.md: 85 lines, 40 bullets, 0 `href`s. Six controls, each with variants/states/tokens/a11y, an 8-row token table, 5 Dos/Don'ts.
- Six articles (`public/component-docs/{tabs,breadcrumbs,pagination,accordion,tabbar,toolbar}.html`): 221 lines total; each 6 `<h3>` fields (Variants, States, Tokens, Snippet, Accessibility, Related), 13 table rows, a Do/Don't pair; 5 of 6 add 3 anatomy laws (tabs has none).
- Duplication: all 40 bullets restate article fields. Only 2 facts are unique — Tabs `overflow-x: auto`; TabBar supersession dated 2026-09-22 (tabbar.html has the ≤3 rule, not the date).
- Circularity: all 6 articles end "Full spec: navigation.md", so the thinner file is declared authoritative by the fuller ones.

**Options**
- A. Index (≤30 lines): 6 links + 6 one-line summaries, 6 back-links rewritten, 2 facts migrated. 85→~30 lines, 8 edits, no content lost.
- B. Full §3 spec: 6 files under `prototype/gallery/nav/` (6 controls cannot fit one 100-line file) ≈ 300 new lines duplicating 78 rows, two §3 homes per control.

**Recommendation:** A — the articles are the richer artifact; navigation.md is the copy.
**Unblocks:** Task 11 (each control resolves to exactly one §3 spec, linked).

## 2. sprite.svg — delete or keep as fallback?
**Question:** Delete `src/components/Icon/sprite.svg`, or keep it as the documented Phosphor fallback?

**Evidence**
- File: 12 lines, 1,103 bytes, 10 `<symbol>`s, 0 `<use>`.
- Importers: 0 (`import|require.*sprite` hits only gem-sprite canvas code and a dist bundle).
- `<use>` in the tree: 0 in code, 1 prose example (`prototype/gallery/identity.md:221`).
- Mentions: 27 in 9 files — 18 in 3 `.hermes` plans, 9 in 6 shipped docs (icon.html ×2, identity.md ×3, icon-intro, 2 gallery panels, iconography).
- Task 11 gate wants `grep -rn sprite.svg` to match only the decision line; it returns 27.

**Options**
- A. Delete: −1 dead file, 9 doc mentions reworded to "removed", gate passes as written.
- B. Keep: 0 code change, but docs promise a fallback with 0 importers and the gate needs 9 permitted hits — never passes as written.

**Recommendation:** A. All 10 glyphs have Phosphor equivalents; a never-imported fallback is a doc promise plus a gate exception.
**Unblocks:** Task 11 (icon half: zero-importer guarantee + grep gate).

## 3. ceremony allowlist — 2, 4, or 8 dirs?
**Question:** Which dirs does `lint-ceremony` exempt?

**Evidence** (files with gem/spline/iridescen/prism/facet/sparkle, hit counts)
- `src/components`: GemReward 42/810, IllusionCube 7/13, Icon 4/67, IntelCube 2/9, Sparkline 1/5, GoalBar 1/3, GlassDeck 1/3, FunnelGlyph 1/2 — 8 dirs, 59 files.
- `src/patterns` (the lint's scan set): OppsHome 4/43, ActivityStrip 2/15, EmptyState 0/0.
- Outside src: `prototype/gems` 41/782 (gallery Gems panel).
- Plan names 4 (GemReward, GlassDeck, IllusionCube, IntelCube = 52 files); the tree has 8 component dirs (59 files). The scanned dirs already hold 58 hits, incl. `spline` ×2 and "Rock Solid" ×1 in `OppsHome/reward-sheet.{js,css}`, 15 gem hits in ActivityStrip.

**Options**
- A. Narrow 2 (GemReward + Gems panel): first run fails on 58 hits in the scan set.
- B. Four named: exempts 52 of 59 component files; first run still fails on the 3 reward-sheet hits.
- C. All 8 component dirs + exempt `reward-sheet.js/.css` and `activity-strip__gem`: green on a clean tree; 2-line exemption list.

**Recommendation:** C. The allowlist was never the blocker — the scan set is; ceremony lives by design in the reward sheet and the activity gem.
**Unblocks:** Task 17 (Phase 6 gate 2/3 → 3/3).

## 4. DESIGN.md orphans — deprecate or reserve?
**Question:** Deprecate the orphaned colour tokens, or document them as reserved?

**Evidence**
- `npx -y @google/design.md lint DESIGN.md` (v0.4.0): errors 0, warnings 40 = 39 `orphaned-tokens` + 1 `contrast-ratio` (`components.goal-bar`, #fff on #a54cff, 4.14:1). The plan's "40 orphans" is 39 orphans + 1 contrast.
- Orphans by family: citrine 8, redberyl 8, amethyst 8, sapphire 7, neutral 6, signal 2.
- Live in `src`: 21 of 39 (sapphire 6, citrine 7, amethyst 6, signal 2). Dead everywhere: 18 (neutral 6, redberyl 8, sapphire-800, citrine-900, amethyst-800/900).
- Body has 23 `{colors.*}` refs; the full ramps also live in `tokens/primitives.json`, so all 56 colours are duplicated into the spec.
- Prose does not clear the warning: a 5-line "Reserved" block referencing all 39 still lints 40 warnings. Only `components:` refs count, with 3 colour slots per component → ≥13 synthetic components (~90 lines) and fabricated contrast pairs (a 3-ref test component added 1 broken-ref + 1 contrast warning).

**Options**
- A. Deprecate: remove the 18 dead stops (56→38 colours), clearing 18. Removing all 39 clears the gate but strips 21 colours the product paints (Sparkline, pitch, IllusionCube).
- B. Reserve: 39 tokens documented as reserved; prose costs 0 warnings, component refs cost ~90 lines of fake usage and new contrast warnings.

**Recommendation:** A, split by evidence — delete the 18 dead stops, reference the 21 live ones from their real components, keep full ramps in primitives.json. Fix goal-bar 4.14:1 separately; "warnings 0" cannot be reached by orphan work alone.
**Unblocks:** Task 20 (Phase 7 lock).

## Summary

| # | Decision | Recommendation | Unblocks |
|---|---|---|---|
| 1 | navigation.md: index vs spec | Index (≤30 lines), migrate 2 facts | Task 11 |
| 2 | sprite.svg: delete vs fallback | Delete; 0 importers, 0 `<use>` | Task 11 |
| 3 | ceremony allowlist: 2/4/8 dirs | 8 dirs + reward-sheet/activity-gem exemption | Task 17 |
| 4 | DESIGN.md orphans: deprecate vs reserve | Split: drop 18 dead, reference 21 live | Task 20 |
