# Task 16 composite — shipped sprite candidate, matched 320 SwiftShader population

HEAD `d19a60a14a204fcc83091173c5e5912e8fac75ed`. Composite `prototype/gems/fidelity_composite.py`
unmodified, thresholds `prototype/gems/audit-thresholds.json` (round-10) unmodified. No threshold,
weight or veto line was changed; no source, page, atlas, sheet or composite file was touched.

## Setup — one renderer, one buffer, both sides

Both populations were captured headless with the same Chrome binary, same flags, same camera fit,
same pose write and same mask rule, at a **320x320 drawing buffer**:

```
--headless=new --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist
  --force-device-scale-factor=1   (deviceScaleFactor 1, dpr 1, CSS 320x320)
renderer: ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (LLVM 10.0.0) (0x0000C0DE)), SwiftShader driver)
```

| side | URL | tier | cells | buffer |
|---|---|---|---|---|
| live320swift | `/gallery.html?gem=high&gemsprite=0&gemdpr=1` | live trace | 21/21 valid | 320x320 |
| sprite320swift | `/gallery.html?gem=high&gemsprite=1&gemdpr=1` | shipped entry sprite (`gem-sprite.js`, atlas `public/gem-turn.bin`) | 21/21 valid | 320x320 |

7 poses x 3 stones: tilt -0.30/-0.15/0/+0.15/+0.30 at spin 0, tilt +0.28 spin 0.35,
tilt -0.35 spin 0.90. Each cell: two identical renders (md5 stable), an oracle mask
(`abs(L(head)-L(no-gem))>6`, group **and** sprite quad hidden), PNG + mask PNG.

Captures:
`.hermes/evals/2026-11-28-gem-mobile-fidelity/composite-sprite/captures/{live320swift,sprite320swift}/`
(21 PNG + 21 mask PNG + manifest.json each; mask px 30,661-39,560, all >= 20,000).

The sprite side is the real shipped tier, not a Python composite: `GEM_SPRITE` on, atlas frames
resident, `group.visible === false` (the tier replaced the stone draw), quad re-fitted to the forced
320 box. Recorded per cell: `keep`, weights, tile row. The quad is **1:1**: tile `320` in a 320 buffer,
sprite mask 33,192 px vs live 33,169 px (sapphire x000), mask IoU 0.977-0.987 across stones. The
0.15/0.30 and -0.15/-0.30 sprite cells are the same tile to compositing noise (mean |d| 0.006/255
inside the mask), i.e. the 5-tilt-row atlas clamps both.

## Candidate — exact command

```
python3 prototype/gems/fidelity_composite.py \
  --run .hermes/evals/2026-11-28-gem-mobile-fidelity/composite-sprite/captures/sprite320swift \
  --reference .hermes/evals/2026-11-28-gem-mobile-fidelity/composite-sprite/captures/live320swift \
  --stone sapphire,citrine,amethyst \
  --out .hermes/evals/2026-11-28-gem-mobile-fidelity/composite-sprite/candidate-composite.json
```
exit **1**. Mode `compare` (explicit pair; both manifests carry the same repo sha `d19a60a` because the
sprite is a runtime tier of the same build — the composite prints its byte-identical-sha note and still
runs compare, as declared).

| term | wt | value | verdict | detail |
|---|---|---|---|---|
| photo | 0.40 | 0.4286 | FAIL | 0/14 cells, 24/56 cell x axis; axes L50 2/14, L95 2/14, sat 12/14, hue 8/14 |
| structure | 0.30 | 0.2667 | FAIL | 4/15 stone x detector pairs within +-10 % |
| colour | 0.15 | 1.0000 | PASS | 9/9 masked-interior checks |
| vision | 0.15 | n/a | NOT CAPTURED | excluded from the total |
| **weighted over measured weight 0.85** | | **0.4723** | | missing terms as 0: 0.4014 |

Deciding term: **photo** (largest weighted deficit). Vetoes: **girdle_band VETO**
(pct_gt8 24.153 % at citrine; sapphire 16.72 %, amethyst 22.76 %; max |delta| 194/255),
**rim_aliasing VETO** (citrine 0.2429 px vs live 0.053 px = 4.58x; amethyst 2.42x; sapphire 0.51x),
direction_banding and crossfade_ghosting NOT CAPTURED, fire_local_p90 clear (worst citrine 12.32 deg vs
live 14.01, floor 12.01). Verdict **REJECT (veto)**, exit 1.

Photo is measured on **14 cells x 2 stones x 4 axes = 56 checks**, not 21 cells: `audit-thresholds.json`
has no photo target for amethyst, so amethyst cells report NOT CAPTURED and only the 14
sapphire/citrine cells are scored (the "6 photo-anchored cells" note is the same limitation on the
3-tilt archive subset — see control).

Structure, level card cell (tilt 0, spin 0):

| stone | detector | live | sprite | delta | within |
|---|---|---|---|---|---|
| sapphire | plate_pct | 5.260 | 5.190 | -1.3% | PASS |
| sapphire | hp_sigma | 23.829 | 19.517 | -18.1% | FAIL |
| sapphire | seg_z | 3.740 | 3.500 | -6.4% | PASS |
| sapphire | blotch_pct | 1.290 | 1.140 | -11.6% | FAIL |
| sapphire | rim_alias_px | 0.299 | 0.153 | -48.6% | FAIL |
| citrine | plate_pct | 3.040 | 3.130 | +3.0% | PASS |
| citrine | hp_sigma | 24.054 | 19.565 | -18.7% | FAIL |
| citrine | seg_z | 2.820 | 4.770 | +69.2% | FAIL |
| citrine | blotch_pct | 1.480 | 1.120 | -24.3% | FAIL |
| citrine | rim_alias_px | 0.053 | 0.243 | +358.3% | FAIL |
| amethyst | plate_pct | 2.700 | 2.910 | +7.8% | PASS |
| amethyst | hp_sigma | 23.854 | 19.558 | -18.0% | FAIL |
| amethyst | seg_z | 2.630 | 7.450 | +183.3% | FAIL |
| amethyst | blotch_pct | 1.360 | 1.120 | -17.6% | FAIL |
| amethyst | rim_alias_px | 0.164 | 0.397 | +141.7% | FAIL |

The structure drop is **not** an upscale: the tile is native 320 in a 320 buffer. Decoding the shipped
sapphire tilt0/yaw0 tile straight out of `gem-turn.bin` and running the same `structure_cell` on it gives
plate 3.49 / **hp_sigma 18.214** / seg_z 2.56 / blotch 1.11 / rim 0.1249 against live 5.26 / **23.829** /
3.74 / 1.29 / 0.299. The deficit is already in the baked tile; the rendered sprite cell (hp_sigma 19.52)
sits between tile and live, so the quad/linear filter adds nothing material. What the tile lost is the
live build's high-frequency detail (hp sigma -18 %, blotch -12 %, rim alias halved on sapphire, and a
stone-dependent rim blow-up on citrine/amethyst). The atlas header records the bake renderer as
`ANGLE Metal` (`public/gem-turn.json` `bake.renderer`), so part of that delta is a Metal-baked tile
measured against SwiftShader live — a renderer effect the Task-15 note already quantifies
(640 Metal 12/15 vs 640 SwiftShader 15/15 for the same build).

Quantization is the photo term's decisive failure: at tilt -0.30 and -0.15 the sprite shows the same
-0.14 row tile, at +0.15/+0.30 the same +0.14 row tile, so L50/L95 cannot follow the live pose. Example
citrine: live delta from anchor L50 +63.6/+45.4/+58.5 at -0.30/-0.15/+0.30, sprite +42.2/+42.2/+31.9;
sapphire x030 L50 -4.1 vs live +33.4 (37.5 levels apart). The two off-axis poses blend yaw frames
(spin 0.35 -> weights 0.00/0.00/0.22/0.78; tilt -0.35 -> row 0, weights 0.42/0.58) and fail hardest
(L95 38.6 and 31.1 levels apart, sat 7.7 and 3.9).

## Control — is the instrument matched at 320 SwiftShader?

```
python3 prototype/gems/fidelity_composite.py \
  .hermes/evals/2026-11-28-gem-mobile-fidelity/composite-sprite/captures/live320swift \
  --stone sapphire,citrine,amethyst \
  --out /Users/irfan/.hermes/cache/scratch/gemrad-r1/composite-sprite/control-live320-vs-basea.json
```
exit **1**, mode `identity` (single-argument form, same sha as `captures/base-a`; reference = the archived
640 SwiftShader baseline). Result: photo 0.8333 PASS (3/6 cells, 20/24 axes), **structure 0.0667 FAIL
(1/15)**, colour 0.8889 FAIL (8/9), weighted 0.5725 over 0.85, deciding term **structure**,
verdict **FAIL (identity)**, exit 1.

| detector | base-a (640 Swift) | live320swift | delta |
|---|---|---|---|
| plate_pct | 8.69 / 4.58 / 4.83 | 5.26 / 3.04 / 2.70 | -34 to -44 % |
| hp_sigma | 17.36 / 17.97 / 17.62 | 23.83 / 24.05 / 23.85 | +34 to +37 % |
| seg_z | 2.35 / 1.41 / 2.08 | 3.74 / 2.82 / 2.63 | +26 to +100 % |
| blotch_pct | 0.58 / 0.61 / 0.53 | 1.29 / 1.48 / 1.36 | +122 to +157 % |
| rim_alias_px | 0.161 / 0.049 / 0.058 | 0.299 / 0.053 / 0.164 | +8 to +184 % |

The same build at 320 SwiftShader does **not** reproduce the archived 640 SwiftShader population: every
detector moves, `plate_pct` down a third and `hp_sigma`/`blotch` up a third or more. The absolute identity
condition therefore does **not** hold at 320 SwiftShader either. The sheet's 15/15 belongs to 640
SwiftShader only, exactly as its resolution note says; 320 is a third population.

Compare-mode control (live320swift as `--run`, base-a as `--reference`) is not usable: the girdle veto
subtracts the two level cells and dies on shapes (320,320,3) vs (640,640,3), exit 1 with `ValueError`
before any term prints. That is a harness limitation, not a result; the identity-mode control above is the
same measure and is what is reported.

Consequence for the candidate verdict: it is a **same-population comparison** — sprite320 vs live320, both
320 SwiftShader, same camera and masks — valid for judging the sprite tier against the live build at that
population. It is **not** evidence about the 640 thresholds: 4/15 here cannot be read as 4 of the archive's
15/15, because live itself only scores 1/15 against the archive at 320. No bar was relaxed and no
threshold re-based.

## Bottom line

- Shipped sprite tier at 320 SwiftShader: **REJECT (veto), exit 1**, weighted 0.4723 over measured
  weight 0.85; deciding term photo; vetoes girdle band (24.15 % > 2.0 % at citrine) and rim aliasing
  (4.58x live at citrine).
- Structure 4/15 at matched population, at 1:1 tile scale, with the deficit already present in the
  decoded atlas tile (hp sigma 18.21 vs live 23.83) — not an upscaling artefact.
- Control proves the instrument is population-specific: live320 vs base-a structure 1/15. Absolute
  identity does not hold at 320 SwiftShader.
- Photo scored on 14 of 21 cells (no amethyst photo anchor); control photo on 6 cells.
- Vision: **NOT CAPTURED** (no 2x photo crops; excluded, coverage 0.85).

## Files

- `candidate-composite.json` — the composite's own output, unedited.
- `captures/live320swift/`, `captures/sprite320swift/` — 21 cells + masks + manifest each.
- Scratch (not under the eval dir): `capture_320.mjs`, `server.py`, `probe_sprite.mjs`,
  `candidate.log`, `control-identity.log`, `control-live320-vs-basea.json` in
  `/Users/irfan/.hermes/cache/scratch/gemrad-r1/composite-sprite/`.
