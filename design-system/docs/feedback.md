# Feedback — seven states, one contract

> Law for Task 13 of `2026-09-23_002500-design-system-consolidation.md`. Read out of the components, not invented: every row names the file it was derived from. `[assumption]` marks the few values the code does not settle.

## The law

1. **One state, one owner.** Empty, loading, disabled, toast, error, success and partial each have one component that defines copy, shape and timing; a page composes it and never re-types it.
2. **Motion explains the swap, never decorates it.** Every owner lands its end state instantly under `prefers-reduced-motion: reduce` (`src/components/Button/button-base.css`, `src/patterns/OppsHome/reward-sheet.css`).
3. **Copy is product voice** — short, sentence case, no exclamation. Celebration copy belongs to the reward sheet only (`design-system/docs/visual-language.md` §Voice).

## Empty — the list resolved to nothing

| Field | Rule |
|---|---|
| Trigger | A list, table or tab resolves to zero rows. Callers pass the noun: `EMPTY_HTML(t)` renders the title once (`src/patterns/OppsHome/opps-home.js:19`); the table's filtered-empty row is the tabular variant (`src/ds/table-lab.js:23`). |
| Copy | Fixed body `Nothing here yet.`; the title is the caller's noun (`src/patterns/EmptyState/empty-state.js:6`). Table variant: `No deals match this filter.` (`src/ds/table-lab.js:23`). |
| Visual | Ceramic panel: `--bg-surface`, 1px `--border-thin`, `--radius-lg`, `--spacing-8` block padding, centred; title `--type-card` bold, body `--font-size-sm` muted (`src/patterns/EmptyState/empty-state.css`). |
| Timing | None — static, no transition declared (`src/patterns/EmptyState/empty-state.css`). |
| a11y | No role and no live region: it renders at rest, so it is read in document order. The title is a `<p>`, not a heading — [assumption] keep it non-live; nothing is announced by arriving, because nothing arrived. |
| Owner | `src/patterns/EmptyState/empty-state.js` |

## Loading — content has not arrived

| Field | Rule |
|---|---|
| Trigger | A fetch or mount is in flight: the pitch shell writes its placeholder before the fragment resolves (`src/pitch/pitch-load.js:24`); a button carries `--loading` / `data-loading="1"` (`src/components/Button/button-base.css`). |
| Copy | `loading thesis…` — the only loading copy in the app (`src/pitch/pitch-load.js:24`). Skeletons carry no words and are hidden from AT (`aria-hidden="true"`, `src/patterns/OppsHome/reward-sheet.js:14`). |
| Visual | Shape-matched shimmer bars for content (`src/components/Table/table.css`); a `currentColor` ring for actions (`.btn__spinner`, `src/components/Button/button-base.css`), with the control at `--opacity-subtle` while busy. |
| Timing | Bar shimmer `--motion-duration-xl` = 600ms, linear, infinite (`tokens/motion.json` duration.xl); ring spins the same 600ms; sheet skeleton pulses 1100ms alternate (`src/patterns/OppsHome/reward-sheet.css:22`). |
| a11y | `aria-busy="true"` on the row still loading (`src/ds/table-lab.js:33`); bars are `aria-hidden="true"`; the spinner adds no name — the button keeps its text [assumption: the label is not swapped for "Loading…", so the accessible name is stable]; animation `none` under reduced motion (`src/components/Button/button-base.css`). |
| Owner | `src/components/Button/button-base.css` · `src/components/Table/table.css` |

## Disabled — the control cannot act yet

| Field | Rule |
|---|---|
| Trigger | The current state forbids the action: pagination on page 1 renders `<button class="pagination__btn" disabled>Prev</button>` (`src/ds/pagination-lab.js:14`); a locked accordion row renders `disabled` (`src/ds/accordion-lab.js:17`). |
| Copy | `Prev` — the verb stays, the dimmed state is the whole explanation (`src/ds/pagination-lab.js:14`); a locked row names itself `Locked history` (`public/gallery-panels/nav.html:65`). |
| Visual | `opacity: var(--opacity-disabled)` with `cursor: not-allowed`; native `disabled` adds `pointer-events: none` while `aria-disabled="true"` keeps the pointer (`src/components/Button/button-base.css:59`). Frame, radius and the 44px target are unchanged (`src/components/Button/button-base.css:13`). |
| Timing | Opacity fades on `--transition-fast`, the same ramp as hover; `none` under reduced motion (`src/components/Button/button-base.css:18`). |
| a11y | Native `disabled` drops the control from the tab order and swallows activation; `aria-disabled="true"` only dims — it stays focusable so the label can explain the block (`src/components/Button/button-base.css:64`). [assumption: no script guard backs `aria-disabled` — `src/components/Button/button.js:4` checks `.disabled` only]. The 44px target is kept either way. |
| Owner | `src/components/Button/button-base.css` · `src/ds/pagination-lab.js` |

## Error — the value or the write failed

| Field | Rule |
|---|---|
| Trigger | A field fails validation, or an action reports failure. Field: `aria-invalid="true"` (`src/ds/textinput-lab.js:15`). Action: the danger toast at `role="alert"` (`src/ds/overlay-lab.js:37`). |
| Copy | `Enter a valid amount.` — the shipped field error (`public/gallery-panels/textinput-lab.html:49`); it sits in `.field__error`, tied to the field by id. |
| Visual | 1px `--role-danger` border; on focus a 2px `--role-danger` outline offset 2px (`src/components/TextInput/text-input.css:61`); text is `--font-size-xs` in `--role-danger` (`src/components/TextInput/text-input.css:85`). The danger toast adds a 2px `--role-danger-strong` left edge (`src/components/Overlay/overlay-toast.css`). |
| Timing | No timeout — the message persists while the value is invalid [assumption: no dismiss timer exists in `text-input.css`; the caller clears it on re-render]. |
| a11y | `aria-invalid="true"` plus `aria-describedby` pointing at the error id (`src/ds/textinput-lab.js:15`); colour is never the only signal — the text states the failure. The danger toast raises `role="alert"` inside the `aria-live="polite"` region (`src/ds/overlay-lab.js:37`). |
| Owner | `src/components/TextInput/text-input.css` · `src/components/Overlay/overlay-toast.css` |

## Success — the write landed

| Field | Rule |
|---|---|
| Trigger | A mutation commits: the toast defaults to `Deal saved` with an `Undo` action (`src/ds/overlay-toast-lab.js:12`); the peak bar opens the reward sheet (`src/patterns/OppsHome/reward-sheet.js`). |
| Copy | `Deal saved` plus `Undo` (`src/ds/overlay-toast-lab.js:12`); celebration `Rock Solid Goals` / `+Rs 4lakh · Beyond Target` (`src/patterns/OppsHome/reward-sheet.js:9`). |
| Visual | Capsule toast: `--primitive-neutral-dark-700`, `--radius-full`, `--shadow-md`, success tone a 2px `--role-success-strong` edge (`src/components/Overlay/overlay-toast.css`); reward = gem first, copy second. |
| Timing | Dwell 4000ms; 8000ms when a `.toast__action` exists; hover and focus pause it, leave and blur restart it (`src/components/Overlay/overlay-behavior.js:3`). Enter/exit ride `--transition-spring`. |
| a11y | Region `aria-live="polite"`, toast `role="status"` (`src/ds/overlay-lab.js:37`); focus is not taken, because a toast is not a dialog (`src/components/Overlay/overlay.js`) [assumption: no focus return on expire]; reduced motion sets the transition to `none`. |
| Owner | `src/components/Overlay/overlay.js` · `src/patterns/OppsHome/reward-sheet.js` |

## Toast — a transient confirmation, not a page change

| Field | Rule |
|---|---|
| Trigger | A write confirms without changing context: the toast defaults to `Deal saved` with `Undo` (`src/ds/overlay-toast-lab.js:12`), and `openOverlay` starts the dwell for any `.toast` (`src/components/Overlay/overlay.js:31`). |
| Copy | `Deal saved` plus `Undo` (`src/ds/overlay-toast-lab.js:12`); a failing write swaps the sentence for the danger tone at `role="alert"` (`src/ds/overlay-lab.js:37`). |
| Visual | Fixed `.toast-region` at `--z-index-toast`, column stack; capsule on `--primitive-neutral-dark-700`, `--radius-full`, `--shadow-md`, tone as a 2px left edge (`src/components/Overlay/overlay-toast.css:32`). |
| Timing | Dwell 4000ms, 8000ms with a `.toast__action`; hover and focus pause, leave and blur restart (`src/components/Overlay/overlay-behavior.js:51`); enter/exit ride `--transition-spring`, `none` under reduced motion (`src/components/Overlay/overlay-toast.css:78`). |
| a11y | Region `aria-live="polite"` with toast `role="status"` announces without moving focus (`public/gallery-panels/overlays.html:74`); focus is never taken because a toast is not a dialog (`src/components/Overlay/overlay.js:28`); Esc closes the top layer (`src/components/Overlay/overlay.js:93`). |
| Owner | `src/components/Overlay/overlay.js` · `src/components/Overlay/overlay-toast.css` · `src/components/Overlay/overlay-behavior.js` |

## Partial — some of the content resolved

| Field | Rule |
|---|---|
| Trigger | Only the reward sheet resolves in stages: the gem paints before the copy (`src/patterns/OppsHome/reward-sheet.js:14`). The table has no partial state — `buildTable()` assembles the whole `tbody` and `render()` writes it in one `innerHTML`, so a skeleton row is a static toggle, never streaming. |
| Copy | None while it loads — the copy arrives entire: `Rock Solid Goals` (`src/patterns/OppsHome/reward-sheet.js:13`); the skeleton is `aria-hidden`, so nothing half-written is announced. |
| Visual | Skeleton bars sit under the stage until the text lands, then cross-fade out (`src/patterns/OppsHome/reward-sheet.css:18`, `src/patterns/OppsHome/reward-sheet.css:24`); the table's bars are its whole-table loading toggle, not per-row progress. |
| Timing | Gem at 140ms, text at 420ms (`src/patterns/OppsHome/reward-sheet.js:35`); skeleton fade `var(--motion-duration-soft)` = 200ms, pulse 1100ms (`src/patterns/OppsHome/reward-sheet.css:18`, `src/patterns/OppsHome/reward-sheet.css:22`). |
| a11y | The sheet keeps `role="dialog"` + `aria-modal="true"` (`src/patterns/OppsHome/reward-sheet.js:10`) and moves focus to the close button after the morph (`src/patterns/OppsHome/reward-sheet.js:36`); the skeleton is `aria-hidden="true"`, so the half-drawn shape is never announced (`src/patterns/OppsHome/reward-sheet.js:14`). |
| Owner | `src/patterns/OppsHome/reward-sheet.js` · `src/patterns/OppsHome/reward-sheet.css` |

## Enforcement

`tests/ds-feedback.test.mjs` asserts each of the seven states twice — a heading exists, and its six fields are non-empty with every cited path on disk. Partial is the seventh: the task's five (loading, error, disabled, empty, toast) plus success and partial, which ship.
