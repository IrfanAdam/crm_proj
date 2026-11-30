<!-- ADAM/PATTERN — src/patterns/OppsHome/README.md
     Recipe: Operate (src/patterns/OperateScreen/operate-screen.js) · 7 steps
     [plan:2026-09-23_002500-design-system-consolidation.md#phase-5] -->
# OppsHome — Operate recipe, 7 steps

The live instance of the Operate order law. Documentation only: `opps-home.js` is at
its 100-line budget, so no code lives here. Steps run in this order; the morph in
`frame()` (`opps-home.js:43-55`) is what keeps steps 1 and 2 one element.

| # | Step | Mounts | File |
|---|---|---|---|
| 1 | Title | `Avatar` (`.opps__avatar`, 44px) | `opps-home.js:18` · `opps-home.css:5-13` |
| 2 | KPI pill | none — pattern-owned pill | `opps-home.js:18` · `opps-home.css:15-16` |
| 3 | ActivityStrip | `activityStripHTML()` → `.activity-strip` | `opps-home.js:7,18` · `ActivityStrip/activity-strip.css` |
| 4 | Delta line | none — text row | `opps-home.js:18` · `opps-home.css:18-19` |
| 5 | Map hero | `mapViewHTML()` / `initMap()` → `.opps__map` | `opps-home.js:1,66` · `nearby-map.js` |
| 6 | Filter row | `Chip` (`.chip--faces`), `Avatar` mini-stack | `opps-home.js:18` · `opps-home.css:63-71` |
| 7 | Card list | `OpportunityCard` (`.opp-card`) | `opps-home.js:14-17` · `components/OpportunityCard` |

### 1 — Title

`.opps__compact` (sticky, 44px) and `.opps__header` both render the same title and
avatar: the compact one is the landing point of the scroll morph, not a second element
(`opps-home.js:18`, `opps-home.css:5-13`). `frame()` writes transform/opacity;
`measure()` (`:26`) re-bases the small title on the compact box so the hand-off survives
zoom.

### 2 — KPI pill

`4/32 closed +2%` in one `--radius-full` pill, centered (`opps-home.css:15-16`). The
value takes `--role-measure-strong`; the pill itself takes `--bg-surface` + `--border-thin`.

### 3 — ActivityStrip

`activityStripHTML()` (`src/patterns/ActivityStrip/activity-strip.js`) is called once at
`:7`, mounted inside `.activity-strip` with `role="img"` and an aria-label naming the gems
(`:18`). On mount the strip is scrolled to its end so today is visible (`:76`). Metrics:
56 bars, peak gem filled.

### 4 — Delta line

`↑ +32 than yesterday` plus a freshness stamp, one muted row (`opps-home.css:18-19`); it
reads the strip's result, so it never appears without step 3.

### 5 — Map hero

`mapViewHTML()` renders the frame at `:18`; `initMap()` (`:66`) resolves after Leaflet's
first load and creates `#map-sheet-host`, fills it with `sheetHTML()` and binds
`initSheet`. `initRewardSheet` (`:64`) arms the reward path. The pulse is paused while
the card is off-screen (`opps-home-intersect.js`).

### 6 — Filter row

Tune button (`.opps__tune`, 44px), then `Chip`s (`src/components/Chip`): the faces chip
carries a mini `Avatar` stack + count, then Value range / Stages / Nearby
(`opps-home.css:63-71`). Horizontal scroll, edge-to-edge bleed, 44px touch floor.

### 7 — Card list

`.opps__list` of `OpportunityCard` markup (`.opp-card`) built at `:14-17`. For Home and
Leads the same pattern renders title only, then `emptyStateHTML(title)` (`:19`) in place
of steps 3–7 — the title is never dropped.

There is no in-pattern tab bar: the 5-item `TabBar` belongs to the device shell
(`src/components/TabBar`, loaded in `index.html`), not to this pattern.

## Token map

Every token below is read by `opps-home.css` or the two pattern sheets it mounts, and
each is defined in `design-system/tokens.css`.

| Group | Tokens |
|---|---|
| Surface & border | `bg-primary` `bg-surface` `bg-interactive` `border-thin` `border-width-thin` `border-width-medium` `shadow-md` `shadow-mark` `focus-ring` |
| Text & role | `text-primary` `text-secondary` `text-muted` `role-measure` `role-measure-soft` `role-measure-strong` |
| Type | `type-title` `type-title-tracking` `type-compact` `type-card` `font-size-sm` `font-size-xs` `font-weight-semibold` `font-weight-bold` |
| Space | `spacing-1` `spacing-2` `spacing-3` `spacing-4` `spacing-8` `spacing-odd-6` `spacing-odd-14` `spacing-odd-18` `spacing-odd-26` `spacing-odd-44` |
| Radius | `radius-full` `radius-lg` `radius-xl` |
| Icon | `icon-size-lg` `icon-size-md` |
| Primitive | `primitive-gray-white` `primitive-red-beryl-400` `primitive-sapphire-ui-50` `primitive-sapphire-ui-100` `primitive-sapphire-ui-200` `primitive-sapphire-ui-300` `primitive-sapphire-ui-400` `primitive-sapphire-ui-500` `primitive-sapphire-ui-700` |

47 tokens. Adding one means `design-system/tokens.css` first, then this table.
`--h` (bar height, set inline by `activityStripHTML`) and `--me-delay` (marker pulse
delay) are runtime values on elements, not tokens — they are deliberately absent here.
