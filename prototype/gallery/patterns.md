# Patterns — the library

A pattern is a composition: components + order + spacing. Every entry states three
fields — **combines** (component names), **layout** (spacing tokens between steps),
**when / else** (the real alternative, named). A pattern exists only if it has a directory under `src/patterns/`.

| Pattern | Directory | Combines | Used by |
|---|---|---|---|
| ActivityStrip | `src/patterns/ActivityStrip/` | inlined `Icon` gem-minimal geometry (`src/components/Icon`), bar column, today dot | `src/patterns/OppsHome/opps-home.js:7` |
| EmptyState | `src/patterns/EmptyState/` | none — one `.empty-state` block | `src/patterns/OppsHome/opps-home.js:19` |
| MonitorScreen | `src/patterns/MonitorScreen/` | `Avatar`, `Chip`, `src/logic/funnel-machine.js` | `gallery.html:36` (static markup) |
| OperateScreen | `src/patterns/OperateScreen/` | `Avatar`, `Chip`, `TabBar` | `gallery.html:35` (static markup) |
| OppsHome | `src/patterns/OppsHome/` | ActivityStrip, EmptyState, `OpportunityCard` (`.opp-card`), `Avatar`, `Chip`, `nearby-map.js`, `nearby-sheet.js`, `reward-sheet.js` | `index.html:93` → `src/device/frame.js:10` |
| ReportsMatrix | `src/patterns/ReportsMatrix/` | `Chip`, one blob/goals cell | `gallery.html:37` (static markup) |

The three screen patterns export `render*()` (`operate-screen.js:1`, `monitor-screen.js:1`,
`reports-matrix.js:2`) that no page imports yet — `gallery.html` carries a hand-written
copy of the markup. Compose the export; do not copy the frame.

## ActivityStrip

**File:** `src/patterns/ActivityStrip/activity-strip.js` (+ `activity-strip.css`).
**Combines:** `activityStripHTML()` → `.activity-strip__bar` columns, each an inline gem
(peak filled, hits outlined) over a bar, with a dot on today.
**Layout:** strip `gap:6px`, column `width:14px`, gem slot `18px`, dot `7px`; bleeds
edge-to-edge with `margin:0 calc(var(--spacing-4) * -1)`, pads back `var(--spacing-4)`. Internals are px — the one part of the page off the 4px grid.
**When:** 4–8 weeks of daily volume where shape beats exact values and "today" must be
findable. **Else:** `EmptyState` when there is no history at all; a KPI number
(`OperateScreen` `.operate-screen__kpi`) when one total answers the question.

## EmptyState

**File:** `src/patterns/EmptyState/empty-state.js` (+ `empty-state.css`).
**Combines:** nothing — `emptyStateHTML(title)` emits `.empty-state` with a title and a fixed body (`empty-state.js:6`).
**Layout:** `padding:var(--spacing-8) var(--spacing-4)`, `var(--radius-lg)`, title `margin-bottom:var(--spacing-2)`, centered.
**When:** a tab has no rows but its title must still render — Home and Leads
(`opps-home.js:19,59`). **Else:** `ActivityStrip` when data is sparse but present;
never for loading (that is the skeleton in `design-system/docs/visual-language.md`).

## MonitorScreen

**File:** `src/patterns/MonitorScreen/monitor-screen.js` (+ `monitor-screen.css`).
**Combines:** `Avatar`, `Chip` (timeline Y/Q/M/W/D + Now), metric cells; selecting a funnel segment expands that stage's card via `src/logic/funnel-machine.js` (P4).
**Layout:** root `gap:var(--spacing-4)`, padding `var(--spacing-4)`; metrics grid 2
columns, `gap:var(--spacing-3)`; funnel hero `160px`, `var(--radius-xl)`.
**When:** one funnel, and the question is depth — which stage leaks. **Else:**
`ReportsMatrix` when the question is across time periods rather than within one funnel;
`OperateScreen` when the user acts on a queue, not on a chart.

## OperateScreen

**File:** `src/patterns/OperateScreen/operate-screen.js` (+ `operate-screen.css`).
**Combines:** `Avatar`, `Chip` filter row, `TabBar`, and caller-supplied cards.
**Layout:** order law — title → KPI → hero → delta → chips → cards → 5-item tab; root
`gap:var(--spacing-4)`, KPI `padding:var(--spacing-3)` + `var(--radius-md)`, chips
`gap:var(--spacing-2)`, cards `gap:var(--spacing-3)`; `operate-screen.js:2` warns in dev
when title or KPI is missing.
**When:** the tab is a work queue — scan, filter, open a record. **Else:** `MonitorScreen`
when the job is reading one funnel's depth, not working a list; `OppsHome` is this
recipe's live instance (`src/patterns/OppsHome/README.md`).

## OppsHome

**File:** `src/patterns/OppsHome/opps-home.js` (+ `opps-home.css`); steps in
`src/patterns/OppsHome/README.md`.
**Combines:** ActivityStrip, EmptyState, `OpportunityCard`, `Avatar`, `Chip`,
`nearby-map.js`, `nearby-sheet.js`, `reward-sheet.js`.
**Layout:** root `.opps` `gap:var(--spacing-3)`, side bleed
`calc(var(--spacing-4) * -1)`, list `gap:var(--spacing-3)`.
**When:** the phone's home tab — the pinned proof of Operate's order. **Else:** for
Home/Leads the composition drops steps 3–7 for `emptyStateHTML`, keeping the title
(`opps-home.js:19`); the title is never dropped.

## ReportsMatrix

**File:** `src/patterns/ReportsMatrix/reports-matrix.js` (+ `reports-matrix.css`).
**Combines:** `Chip` state row (Business/Performance/Productivity) plus one `.reports-matrix__cell` pair — Activity dots (transient) vs Goal bar (temporal).
**Layout:** root `gap:var(--spacing-4)`, tabs `gap:var(--spacing-2)` over a
`var(--border-thin)` rule, grid 2 columns `gap:var(--spacing-3)`, cells `72px`.
**When:** transient blobs and temporal Goals are compared side by side across D/W/M/Q/Y
(`MATRIX`, `reports-matrix.js:1`). **Else:** `MonitorScreen` for a single period's funnel
depth; `ActivityStrip` for one continuous run of days, no goals column.

## Composition — ActivityStrip + EmptyState (ordered)

1. Render the title block first — neither `activityStripHTML` nor `emptyStateHTML` emits a title; the caller owns it (`opps-home.js:18-19`).
2. Test for history: no bar data → jump to step 5.
3. Mount the strip as `role="img"` inside `.activity-strip`, aria-label naming the marks in one sentence (`opps-home.js:18`).
4. Pin today: after mount set `scrollLeft = scrollWidth` so the last day is visible (`opps-home.js:76`).
5. Empty branch: `emptyStateHTML(title)` replaces strip **and** list in the same slot — pass the title only, the body is fixed (`empty-state.js:6`).
6. Both sit in one `.opps` column at `gap:var(--spacing-3)`, mutually exclusive — a strip above an empty state reads as "some data", which is false.

## Intake — proposing a new pattern

Paste this line in the proposal; it is the whole gate:

"here's a rough X sample, add it to the system" → Intake (layer ID) → reverse-engineer tokens → §3 spec → flag deviations.

Then add `src/patterns/<Name>/` with its own `.css`/`.js`, add a table row with real paths, and state all three fields. No directory, no pattern.
