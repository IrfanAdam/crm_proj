# Task 17 — turntable bake: findings

`prototype/gems/bake_turntable.py` · `public/gem-turn.bin` · `public/gem-turn.json`
head `d19a60a` · one headless Chrome, `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Max, Unspecified Version)` ·
bake 55.7 s wall for 1,920 rendered frames (96 yaw × 5 tilt × 4 stones at 640²) + 20.7 s to encode/pack ·
whole script 77 s · load average 7.50 / 6.61 / 7.17 while packing (a shared machine — these are draws, not a
quiet-box constant).

## What shipped

| | |
|---|---|
| grid | 32 yaw (11.25°) × 5 tilt (−0.14 … +0.14 rad) × 4 stones, order stone → tilt → yaw |
| tile | 320×320, RGBA, **straight alpha** (see F17.4b), 8-bit coverage |
| frames | 640 |
| bytes | **5,169,536 of 6,000,000 (PASS)** — sapphire 1,363,052 · citrine 1,413,828 · amethyst 1,260,590 · redberyl 1,132,066 |
| format | one WebP per frame (quality 75, alpha lossless) concatenated; `gem-turn.json.index` carries `offset`+`length` per frame and tiles the file exactly (asserted) |
| raw | 262,144,000 B of RGBA for those 640 frames → 50.7× |

The bake renders **the shipped trace path itself** — cut, optics, env and bloom chain, all page-side — with the stage
backdrop and floors hidden and the caustic pool excluded (the pool is a live layer Task 18 keeps). The bloom halo lands
*inside* the stone's own silhouette because the shipped bloom gates on depth, so the sprite needs no halo margin: a
depth-gated glow never leaves the geometry (measured: 37 of 102,400 px carry `rgb>0` with `a==0` in the isolated
render, and those are zeroed by the straight-alpha pass).

## The two verify numbers (sampled pose: yaw 0, tilt 0)

Domain for both: the 30,759 px fully covered in the live silhouette **and** in the sprite, eroded 2 px, at 320²
(the sprite's own resolution; the live capture is the oracle's 640² dpr-2 frame, box-reduced 2×).

1. **Pose parity — 0.000 % of pixels above 2/255** (max Δ 1, p99 1). Sapphire 0.000 / max 1 · citrine 0.000 / 1 ·
   amethyst 0.000 / 2 · redberyl 0.000 / 1. The plan's bar is 0.05 %.
2. **Alpha edge — 0 px gap**: the sprite's alpha boundary and the live silhouette are the *same* 968 pixels
   (mean 0.00 px, max 0 px, 100 % within 1 px). Bar is 1 px.

Provenance, and the instrument's own floor — this is the number that matters:

| comparison (sampled pose) | % >2/255 | % >8/255 | max |
|---|---|---|---|
| sprite vs **same-adapter live** (Metal 640² → 320², pool hidden) | **0.000** | 0.000 | 1 |
| sprite vs **repo oracle** (`pixel-oracle.mjs`, SwiftShader 640²) | 1.284 | 0.628 | 58 |
| **null pair**: same-adapter live vs oracle, no sprite involved | 1.284 | 0.624 | 58 |
| alpha edge vs the oracle's own mask PNG | — | — | 2 px (99.9 % ≤1 px) |

The sprite sits **exactly on the null pair**: the entire residual against the plan's literal comparator is
Metal-vs-SwiftShader renderer differential in this shader's single-pixel entry-plane selection, not sprite error. A
2/255 bar cannot be met against a capture from a different adapter by any bake.

Oracle provenance: one cell only, as instructed —
`node prototype/gems/pixel-oracle.mjs --capture --stones sapphire --tilts 0.00 --buffers card`
→ `turn/live/card-sapphire-x000.png` (+ mask). The 24-cell matrix was not run.

## Deviations, each measured

**F17.1 — 6 MB was arithmetically infeasible at the contracted grid; the yaw grid is what got cut.**
320² RGBA = 409,600 B raw per frame; 96 yaw × 5 tilt × 4 stones = 1,920 frames = **786,432,000 B raw**, i.e. the whole
budget is 3,125 B/frame. Measured encodings at that grid (per-frame × 1,920):

| encoding | B/frame | total | interior error vs the frame |
|---|---|---|---|
| WebP lossless | 35,326 | 67.8 MB | exact (0.000 %) |
| PNG (optimize) | 50,566 | 97.1 MB | exact |
| raw + zlib −9 | 54,047 | 103.8 MB | exact |
| ASTC 6×6 (arithmetic, no encoder installed) | 45,511 | 87.3 MB | — |
| ETC2 4bpp (arithmetic, no encoder installed) | 51,200 | 98.3 MB | — |
| WebP q95 | 16,974 | 32.6 MB | 55.9 % >2/255 |
| WebP q90 | 13,506 | 25.9 MB | 65.0 % >2/255 |
| WebP q75 (**shipped**) | 8,142–8,952 | 15.6 MB | 80.1 % >2/255, p50 6 |
| AVIF q50 | 5,706 | 10.9 MB | 82.7 % >2/255 |

No codec reaches 6 MB at 96×5×4, and the best lossy quality in the table is still 2.6× the budget *and* already
breaks the parity bar. So the yaw lattice was decimated by stride 3 — every shipped angle lands exactly on a 3.75°
multiple — and the deviation is named, not silent. The alternative that fits (8 yaw = 45°/frame) is not a stone.

**F17.2 — 4× supersample is not a free quality win; it bakes a different stone.**
The shipped anti-collar blend is `tau` from `dFdx(rd)`, i.e. per device pixel. Measured at the sampled pose vs the live
640² frame: 2×2 box (shipped) 0.000 % >2/255; **4×4 (16 samples) 18.1 % >2/255, max 238**. Scaling `tau` by the
supersample factor to restore the live footprint does not recover it (20.2 % at tau×4, 26.0 % at tau×8, 18.1 % at
tau×1) — the difference is the MSAA/crease structure, not the blend width. The bake therefore renders at the live dpr-2
buffer and box-reduces 2×2: 4 samples/texel, the resolution the device actually draws.

**F17.3 — 8 bounces / 8 taps is not expressible in the shipped shader, and would not match live if it were.**
`tr()`'s bounce loop is emitted `b < 6` and `uBounce` stops it at 5; the dispersion block tops out at 5 taps. Measured
at the sampled pose with a page-side splice (same page, same pose):

| setting | % >2/255 | % >8/255 | max |
|---|---|---|---|
| 6 bounces | 9.8 / 10.7 / 25.2 / 9.8 | 7.1–19.5 | 197–249 |
| 8 bounces (spliced loop) | 10.7 / 11.5 / 26.0 / 10.7 | 7.9–20.2 | 224–248 |
| 5 taps | 0.000 / 0.000 / **17.6** / 0.000 | 0 / 0 / 12.3 / 0 | 0 / 0 / 60 / 0 |

(stone order: sapphire, citrine, amethyst, redberyl — amethyst's ior 1.545 crosses a quantisation boundary, so 5 taps
is *not* free there.) The bake ships the shipped 5 bounces / 3 taps: anything deeper bakes a stone the gate and the
live page do not show.

**F17.4 — the packed bytes are lossy: pose parity holds for the baked frames, not for the file.**
Encode→decode at q75 then re-multiply by alpha: 80.1 % of the sampled pose's interior pixels >2/255 (p50 6, p99 36,
max 76), and the silhouette ring is the worst band (2-px ring: mean 10.5, max 58). Alpha itself is bit-exact.
Every lossy codec in F17.1 behaves the same way — the stone's facet creases are 1-px transitions and chroma
subsampling destroys them, so raising quality barely moves the error (q95 still 55.9 %). Parity-exact storage is
WebP-lossless at 67.8 MB for the contracted grid. **If the plan keeps a 2/255 gate on the packed atlas the budget must
be re-priced by an order of magnitude; if it keeps 6 MB the gate has to be restated as a look bar.**

**F17.4b — premultiplied storage does not survive a lossy round trip; the atlas ships straight alpha.**
Measured on this atlas at q75 with premultiplied frames: rgb came back up to **84 levels above a** on the partial-alpha
rim (a bright 1-px outline on every frame) and up to **255 inside the fully transparent region** (a haze, because a
premultiplied consumer adds rgb whatever a is). The pack therefore ships **straight alpha** — 8-bit coverage kept, rgb
on the rim un-premultiplied, and the colour dilated 4 px under the empty region so filtering and chroma subsampling
never pull black into the silhouette. Verified: composited over a flat background, the empty region deviates **0.0**
levels from the background. Consumers must multiply by a (any source-over compositor does it; a WebGL quad needs
`c.rgb *= c.a`). This is a deliberate departure from the contract's "premultiplied" and is recorded in
`gem-turn.json.format.alpha`.

**F17.5 — cross-fade ghosting is already large at the plan's own 3.75° step.**
50/50 cross-fade of two baked frames vs the true intermediate pose, interior, per stone:

| yaw step | % >8/255 | max |
|---|---|---|
| 3.75° (96 steps) | 58.1 / 64.0 / 62.9 / 60.7 | 124–127 |
| 7.50° (48) | 69.2 / 73.3 / 71.8 / 69.9 | 206–240 |
| 11.25° (32, **shipped**) | 78.9 / 83.1 / 81.3 / 79.5 | 215–246 |
| 15.00° (24) | 83.1 / 87.4 / 85.2 / 83.1 | 222–246 |

This cut's girdle is 48 walls 7.5° apart, so a 3.75° turn already swaps half the highlight pattern. Linear cross-fade
at *any* shippable density double-exposes; Task 18/19 should plan on nearest-frame (or a much finer lattice) rather
than assume the plan's 3.75° step is ghost-free.

**F17.6 — a second mount in the same document bakes a different girdle band.**
Mounting the 4th stone into a page that had already mounted three produced a reference 12.88 % >2/255 away from the
baked frame, concentrated in the girdle band; a fresh document for the same stone reproduces the baked frame
**exactly** (0.000 %, max 0). The harness therefore reloads the page per stone — still one Chrome process for all
1,920 frames and still serial (the plan's "never spawn Chrome per sample" rule is intact).

**Also for Task 18 (out of this task's files, but it constrains the design):** at 320² the full 96×5 grid is 187.5 MB
of RGBA *texture memory per stone* (750 MB for four) before any upload. Meeting the on-disk budget does not make the
whole lattice uploadable on an entry phone; a windowed upload (only the yaw frames near the current pose) is what
makes the sprite tier viable. Worth pricing before Task 19's gate is trusted.

## Reference-capture notes

- The live reference is captured **with the caustic pool hidden**: the pool is a live layer Task 18 keeps and its
  traced field is not bit-stable between runs — the same staged pose re-captured with the pool visible drifts
  11.5 / 21.1 % >2/255 on sapphire / citrine (0.0 on amethyst / redberyl). With the pool hidden every stone reproduces
  at 0.000 %, so that drift is the pool, not the stone.
- The staged first frame after a mount is not a fixed point either: the ref capture re-renders until two consecutive
  reads agree (observed settle: 1–2 extra renders).
- Load average at pack time: 7.50 / 6.61 / 7.17. All numbers in one machine state; the parity/edge numbers are
  bit-exact comparisons, so they are not load-sensitive.
