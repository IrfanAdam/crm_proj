# Task 18 — runtime sprite: findings

`src/components/GemReward/gem-sprite.js` (new, 98 lines + trailing newline = `split('\n').length` 99) ·
harness `harness.html` (gallery.html's 37 GemReward tags + every head `<link>`, served from a symlinked mirror) on
`127.0.0.1:5189` · one headless Chrome, `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Max, Unspecified Version)` · load average 7.7 / 7.8 / 7.1 during the run
(the plan's shared-machine caveat: deltas, not absolutes, are the comparable numbers).

## What shipped

| | |
|---|---|
| quad | one `PlaneGeometry(1,1)` billboard in its own scene, drawn **after** the bloom composite through `renderer.__gemOrig` |
| size | `2 · dist_bake · tan(16°)` — the bake's own aspect-1 frame in world units; the fov is vertical, so one quad holds at any canvas aspect (measured: bbox `300 × 186` at centre `(159.5, 150.5)` in both live and sprite at 320²) |
| yaw | `rig.group.rotation.y` (the rig's own `cat.spin·t`, or the drag pose) → `k = θ/(2π/32)`, blend `(1-w, w)` **linear in angle** |
| tilt | `rig.group.rotation.x` clamped to the baked ±0.14 → bilinear over the 5 tilt rows |
| alpha | straight-alpha storage (F17.4b) → `rgb·a` per sample, `ONE / ONE_MINUS_SRC_ALPHA` blending |
| bob | `mesh.position.y = lookY + dropY + group.position.y` (the page owns the background) |
| live layers | the floors (`caustic`, `contact`, `shadow`) are untouched; only `rig.group.visible` flips, so the pool still tracks the pose |
| reduced motion | one `#define STILL` shader path, nearest yaw+tilt, no lookahead — **1 texture bound** at the GL level |
| activation | inert unless `GEM_PERF.tier() === 'entry'` or `?gemsprite=1`; `?gemsprite=0` forces off; missing header = silent no-op |

## Windowed upload (the 65 MB problem)

- `public/gem-turn.json` is fetched once; the per-frame `{offset,length}` index is sorted into `stone → tilt → yaw`.
- On first need, one **byte-range** `fetch('/public/gem-turn.bin', {Range: bytes=a-b})` per stone pulls that stone's
  1.13–1.41 MB only (never the 5.2 MB multi-stone file). A 200 response (host ignores Range) is handled by slicing
  from `0` instead of `a`.
- `createImageBitmap(blob)` → one `THREE.Texture` per frame, uploaded only when the pose asks for it.
- Resident set = the 4 frames under the pose (2 yaw × 2 tilt) + 2 lookahead yaw frames of the primary tilt row;
  **LRU cap 8 = 3.3 MB of GPU** (measured `tex: 8` at steady state, `819,200 B × 8`). The full grid would be
  160 × 409,600 B = 65 MB per stone and is never allocated.
- Eviction skips any key in `api.keep` (the 4 the current pose is showing), disposes the texture and closes the bitmap.
- A frame that is not resident yet is stood in for by the nearest resident frame in the same tilt row, so a cold
  pose never draws nothing; the pose settles onto the exact frame as soon as the decode lands.

## The four numbers

Domain for all of them: the live silhouette (`sil`, background and floors hidden) eroded 2 px → **31,465 interior px**
at 320² — the bake's own domain (30,759 px at its pose).

| # | measurement | result |
|---|---|---|
| 1 | **pose parity**, yaw 0 / tilt 0, sprite vs a fresh live capture (Metal, 640² box-reduced to 320) | **80.43 % >2/255**, mean 8.84, p50 6, p99 41, max 83 |
| 1b | the **codec baseline** at the same pose: the same atlas frame decoded vs the same live capture | 80.32 % >2/255, mean 8.45, p50 6, p99 36, max 76 |
| 1c | **sampler isolation**: sprite output vs the atlas frame it samples | 16.15 % >2/255, **mean 1.58, p50 0**, p99 18, max 52 |
| 2 | **idle**, 3 consecutive 60 fps frames at 0.6 rad/s — 1.9× the shipped 0.315 rad/s, so 0.009 rad = 0.516°/frame and frame 2 crosses an 11.25° boundary | mean 2.42 / 3.32 levels, max 9 / 12, `>8/255` 0.17 % / 7.47 % — **the boundary-crossing pair is the smaller of the two**, i.e. no step |
| 3 | **drag** at 0.3 rad/frame (17.2°, 1.53 yaw frames per step), 8 poses | **74.2 % >8/255 mean**, 57.6–81.1 % range; 94.3 % >2/255 |
| 4 | **sprite draw cost** at 620 × 810 | **0.04–0.14 ms** for the sprite pass (0.041 and 0.144 across two runs, each a median of 120 draws + a `readPixels` sync, load avg 7.7 — a shared machine), 1 draw call, 2 triangles; whole frame with the stone replaced = 0.33–0.34 ms |
| 5 | **prefers-reduced-motion** | `still: 1`, `bound: 1`, and **1 non-null `bindTexture`** per sprite pass (motion mode: 4) |

### Reading #1 honestly

The plan's 0.05 % bar is a property of the **pre-encode** frames (F17.4 measured 0.000 % there). The shipped atlas is
WebP q75, and F17.4 already measured that encode→decode alone costs 80.1 % >2/255 (p50 6) against the live frame.
The sprite lands on **80.43 %** against a **80.32 %** codec floor — the sampler adds **+0.11 pp**, and against the tile
it samples it is **p50 0 / mean 1.58** (the residual is the 1-px facet-crease band and the 4 px dilation ring).
Any 2/255 gate on the packed atlas must be restated as a look bar or the atlas must go lossless (67.8 MB) — this is
F17.4's finding, reproduced from the consumer side.

### Reading #3 honestly

74.2 % >8/255 at the shipped 11.25° step reproduces F17.5's 79–83 % prediction for a linear cross-fade: the cross-fade
double-exposes at this density. The contract asks for the linear blend, so that is what ships; the **near-frame**
alternative (weight snapped to the nearest yaw, blend only within ±0.25 frame) is a one-line change in `step()` and is
the first thing Task 19 should price. The sheet's row 2 is this number made visible.

## Sheet

`sprite/sheet.png` — row 1 yaw 0 (live / sprite / diff×6), row 2 yaw 0.65. Row 1's diff is thin facet-edge lines;
row 2's is filled — that is the codec versus the cross-fade, side by side.

## Activation, no-op, and what is untested

- `tier=high` + no param → `GEM_SPRITE.on = false`, no header fetch effect, group visible (measured).
- tier forced to `entry` → `on = true`, 8 tiles resident, group hidden (measured).
- header 404 with the atlas present (second server root, `public/gem-turn.json` removed) → `on: true`, `ready: 0`,
  no sprite scene, group visible, stone still renders, **zero exceptions** (measured).
- Not measured this round: a cold first paint at a non-zero pose (one decode of latency), and the drag **load-in**
  pop when a pose jumps more than one yaw frame while its frames are still decoding — both are the substitution path,
  and both settle to the exact frame.

## For the next round (files this round may not touch)

Tag line, identical in all three pages, to be inserted **immediately after** the `gem3d.js` tag on the same line:

```
<script src="src/components/GemReward/gem-sprite.js"></script>
```

| page | line | anchor (document position) |
|---|---|---|
| `gallery.html` | 59 | `<script src="src/components/GemReward/gem3d.js"></script>` → before `gem-occlusion.js` |
| `index.html` | 93 | same anchor → before `gem-occlusion.js` |
| `pitch.html` | 33 | same anchor → before `gem-bloom-ext.js` |

`scripts/vite/gem-boot.mjs:21` asserts `list.length < 33` gem sources from `index.html`; adding the tag makes it 34, so
that round must bump the count and regenerate `/vendor/gem-boot.js` in the same change or `vite build` fails.
