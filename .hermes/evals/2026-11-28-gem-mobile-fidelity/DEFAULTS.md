# Task 20 — Defaults and switches

HEAD `d19a60a` + the Task 20 working-tree edits (`gem-sprite.js` activation, `gem-perf.js` entry row,
`tiers.json` entry row). Instrument for the switch matrix: one headless Chrome on
`--use-angle=metal --enable-gpu --ignore-gpu-blocklist` against lane server `127.0.0.1:5195`
(`vite --strictPort`, this task's own server; the owner's :5173 was never touched). Load average at
write **4.26 / 4.93 / 5.38**. Raw results:
`.hermes/cache/scratch/gemrad-r1/defaults/switches.json` (probe `…/defaults/probe.mjs`).

**The sprite is not a default.** The Task 16 fidelity composite judged the shipped turntable tile against
the live build at matched 320 SwiftShader and **REJECTED** it: weighted **0.4723** over the measured
weight 0.85 (0.4014 with the missing terms as 0), deciding term **photo 0.4286**, vetoes
**girdle_band** (24.153 % of citrine band px > 8/255 against a 2.0 % limit, max delta 194/255) and
**rim_aliasing** (citrine 0.2429 px vs live 0.053 px = 4.58x the live jaggedness; limit 1.10x).
The atlas covers tilt ±0.14 rad against a gated pose population of ±0.30 rad, so it clamps where the
live stone keeps moving, and the bake's high-frequency detail is already softer than a native 320
render (hp_sigma −18 %, blotch −12 %). `?gemsprite=1` is therefore the **only** way in.

## Tier defaults

| tier | devices | dpr ceiling | drawing buffer (310×405 CSS) | bloom A / B | msaa | bake | sprite |
|---|---|---|---|---|---|---|---|
| `high` | M1-class, desktop | **2** = `min(dpr, 2)`, zero `setDrawingBufferSize` calls | 620×810 = 502 200 px | 1 / 0.5 | 4 | **live** | **off** |
| `mid` | Adreno 619 / Mali-G57 / A14 | **1.5** | 465×608 = 282 720 px | 1 / 0.5 | 4 | **live** (`rad` is metadata) | **off** |
| `entry` | Mali-G52 MC2 / Adreno 610 | **1.5** | 465×608 = 282 720 px | 1 / 0.5 | 4 | **live** (sprite opt-in only) | **off by default** |

- **Bloom is never thinned.** `bloomScale: 1`, `msaa: 4` on every tier: the rim gate rejected 0.75
  (32.95 % of rim px > 2/255), 0.5 (38.09 %) and msaa 2 (10.85 %), and bloom+comp is 0.1–0.3 ms of a
  12.4 ms frame. `bloom_scale_b` 0.5 is the shipped B target; 0.25 only under `?gemphone`.
- **`mid`'s `bake: 'rad'` is a recorded value, not a runtime path this round.** Phase 3 was deferred by
  F1.1 (mid already passes on the live build), and no `gem-rad.js` consumer ships: mid renders the live
  march at the 1.5 ceiling, which is the build the 15.0 ms row below was measured on.
- **`entry`'s `bake` is `live`** in `gem-perf.js` `tierTable()` and in `tiers.json`. The turntable sprite
  is reachable only by URL, never by tier.
- `high` is provably a no-op: 24/24 cells 0.000 % > 2/255, zero drawing-buffer reallocations (the
  ceiling is exactly today's `min(dpr, 2)`).

## URL switches (exact spellings)

| switch | exact spelling | effect | persisted |
|---|---|---|---|
| quality | `?gemquality=full` | forces tier `high`, skips the GPU probe, desktop chain; sprite still off | no |
| quality (tune) | `?gemquality=tuned` | reveals the tune sheet on a desktop-sized fine pointer; does not change tier or bake | no |
| phone ceiling | `?gemphone=N` (e.g. `gemphone=1`, `gemphone=1.5`) | caps the dpr **ceiling** at N, never raises a fixed ratio; `gemphone=1` on a 3× phone renders at 1; `gemphone=2` is ratio-wise a no-op | no |
| fixed ratio | `?gemdpr=N` | sets a fixed ratio; still capped by the tier max (1.5 on mid/entry) and by `gemphone` | no |
| perf HUD | `?gemperf=1` / `?gemperf=0` | shows / hides the diagnostics panel (`#perf`, METRICS button); `=0` is an explicit off and clears the key | yes — `localStorage['gemperf']` |
| GPU pass timer | `?gemtimer=1` | arms the GPU pass timer (`GEM_TIMER`) if `gem-perf-timer-ext.js` is loaded; absent = nothing runs | no |
| sprite | `?gemsprite=1` | turns the turntable sprite on at any tier (silent no-op if the atlas or header is missing) | no |
| sprite off | `?gemsprite=0` | explicit off — now identical to the default; any other value also reads off | no |

Persisted keys, complete list:

| key | written by | shape |
|---|---|---|
| `gemDpr` | `gem-perf.js` (`set()`) | JSON config object `{min,max,target,downStep,upStep,window,cooldownMs}` or a bare number |
| `gemperf` | `gem-perf-hud.js` | `1` / `0` |
| `gemTune` | `gem-perf-tune.js` (the tune sheet) | JSON `{taps, bounce, bloomOn, bloomIntensity, dpr}` |

Precedence for the ratio: `?gemdpr` > `gemDpr` > `GEM_PERF_CONFIG` > the tier/default ceiling. The tune
sheet's `dpr` is applied through `GEM_PERF.set()`, so it lands in `gemDpr` like any other tune.

## Measured outcomes beside each default

| row | number | target | verdict |
|---|---|---|---|
| `mid` projection, 465×608 | 1.69 ms fill × 7 + 3.2 ms fixed = **15.0 ms** | ≤ 16.7 ms | **PASS** (ledger fit: 1.83 ms fixed + 5.96 ns/px, R² 1.000) |
| `entry` live projection, 465×608 | 1.69 ms fill × 89 = 150.4 ms, + 3.2 ms fixed = **≈150 ms** (153.6) | ≤ 33 ms | **PARTIAL — misses 33**; recorded, not smoothed (plan Task 22; the entry tier ships live and is over budget on this projection) |
| sprite pass, 465×608 | **0.042 ms** (0.064 ms at 620×810), 1 draw call, 2 triangles | ≤ 1.0 ms | **PASS on cost, REJECT on pixels** — composite weighted 0.4723, vetoes girdle_band + rim_aliasing → opt-in only |
| `high` | 24/24 cells byte-identical, zero reallocs | invariant | **PASS** |

The `≈150 ms` row is a projection from the ledger fit (fill × mult + 3.2 ms fixed), not a handset
measurement; the filler named is `fill` and the multiplier is the published ×89. It is the honest
consequence of shipping `live` at entry: the sprite bought the speed and lost the composite, so the
default keeps the pixels and misses the 30 fps floor until a re-bake clears the composite or a handset
says otherwise (Task 22).

## Verified switch matrix (this run, headless, ADAPTER renderer read from the page)

Entry spoof = `Mali-G52 MC2` renderer string + `(pointer:coarse)` true + 390×844 viewport at dsf 3
(`Page.addScriptToEvaluateOnNewDocument`, so classification happens before the gem scripts boot);
high = desktop 1440×900 at dsf 2, no spoof. Page `/gallery.html?gem=sapphire`, gem tab opened, all rAF
loops parked, pose forced to `rotation(-0.15, 0.30)`, one render, full-buffer `readPixels` FNV hash.
`perf.now`/`Date.now` frozen at document start so the two live cases are comparable.

| case | tier | `GEM_SPRITE.on` | ready | tex | wrapped | group visible | frame hash |
|---|---|---|---|---|---|---|---|
| A entry, no param | entry | **false** | 0 | 0 | false | **true** | `e8c33a8b` |
| B entry + `gemsprite=1` | entry | **true** | **1** | 6 | **true** | false | `f20c8b36` |
| C entry + `gemsprite=0` | entry | **false** | 0 | 0 | false | **true** | `e8c33a8b` |
| D high, no param | high | **false** | 0 | 0 | false | true | `1e4c6597` |
| E high + `gemsprite=1` | high | **true** | 1 | 6 | true | false | `36e83a75` |

- **A ≡ C bit-exactly** (`e8c33a8b`, and stable across a second render in the same task): an entry-tier
  load with no parameter draws the same frame as an explicit `gemsprite=0`, i.e. the live path — no
  wrapper is installed (`String(renderer.render)` never mentions `__spr`), the sprite's early return sits
  before its first fetch, and nothing is uploaded (`tex 0`, `ready 0`). The two live hashes reproduce
  across runs; the sprite hashes do not (the quad rides `rig.dropY`, the drop-in offset, whose value
  depends on when the loop was parked) — they only have to differ from the live frame, and they do.
- **B** shows the opt-in actually replacing the stone draw: `ready 1`, 6 resident tiles of the 8-tile
  LRU cap, header `4 yaw × 5 tilt`, tilt rows `-0.14 … +0.14`, quad `size 1.6309`, group hidden.
- Ratio/buffer per tier: entry `cap 1.5`, `ratio 1.5`, buffer 414×181 (gallery card box, not the ceremony
  box); high `cap 2`, `ratio 2`, buffer 1020×446.
- Renderer strings printed by the page: entry spoof `Mali-G52 MC2`; high
  `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Max, Unspecified Version)`.

Reproduce: `npx vite --port 5195 --strictPort --host 127.0.0.1`, then `node …/defaults/probe.mjs`
(it starts and kills its own Chrome, writes `switches.json`).
