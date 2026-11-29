# turn-lossless — minimal-period turntable atlas (lossless, exact)

`prototype/gems/bake_turntable.py` · `public/gem-turn.bin` · `public/gem-turn.json`
head `d19a60a14a204fcc83091173c5e5912e8fac75ed` · one headless Chrome, `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Max, Unspecified Version)`

| | |
|---|---|
| grid | 4 yaw (0 / 11.25 / 22.5 / 33.75 deg = 96-lattice 0,3,6,9) x 5 tilt (-0.14 … +0.14 rad) x 4 stones |
| period | pi/4 = 45 deg declared: yaw 45 deg is frame 0 (`index = round((yaw mod pi/4)/(pi/16)) mod 4`) |
| tile | 320x320, RGBA, **straight alpha**, rgb dilated 4 px under a=0 |
| frames | 80 |
| bytes | **3,159,772 of 6,000,000 (52.66 %)** — sapphire 790,806 · citrine 786,524 · amethyst 804,924 · redberyl 777,518 |
| codec | WebP **lossless**, PIL `exact=True` (a=0 rgb preserved); per-frame blobs concatenated |
| raw | 32,768,000 B of RGBA -> 10.37x |

## 1. Bytes and layout

- file bytes **3,159,772**; budget 6,000,000 -> PASS
- offsets: first 0, last end 3,159,772, file 3,159,772 -> contiguous **True**, overlaps 0, sum == size **True**
- per-stone bytes: sapphire 790,806, citrine 786,524, amethyst 804,924, redberyl 777,518
- average 39497 B/frame (study price for this grid: 4,321,200 B total, 54,015 B/frame)

## 2. Decode: alpha identity and byte exactness

- frames decoded **80/80**, all 320x320 RGBA: **True**
- alpha plane vs the source renders: max delta **0** (bar 0) -> **True**
- full RGBA of every decoded frame vs the packed source: exact **True** (WebP lossless `exact=True` is a true identity)

## 3. Pose parity vs a fresh live Metal capture

Domain: interior eroded 2 px where the live silhouette is >250 and the sprite alpha is 255, at 320. Live = same
adapter, 320 CSS at dpr 2 (640), box-reduced to 320, caustic pool off. Bar: **0.05 % of px >2/255**.

| stone | yaw | lattice | interior px | % >2/255 | mean | p50 | p95 | max | pass |
|---|---|---|---|---|---|---|---|---|---|
| sapphire | 0.00° | 0 | 30,759 | **0.0000** | 0.617 | 1 | 1 | 1 | PASS |
| sapphire | 11.25° | 3 | 30,816 | **0.0000** | 0.620 | 1 | 1 | 1 | PASS |
| sapphire | 22.50° | 6 | 30,552 | **0.0000** | 0.594 | 1 | 1 | 1 | PASS |
| sapphire | 33.75° | 9 | 30,803 | **0.0000** | 0.630 | 1 | 1 | 1 | PASS |
| citrine | 0.00° | 0 | 30,759 | **0.0000** | 0.635 | 1 | 1 | 1 | PASS |
| citrine | 11.25° | 3 | 30,816 | **0.0000** | 0.605 | 1 | 1 | 1 | PASS |
| citrine | 22.50° | 6 | 30,552 | **0.0000** | 0.633 | 1 | 1 | 1 | PASS |
| citrine | 33.75° | 9 | 30,803 | **0.0000** | 0.612 | 1 | 1 | 1 | PASS |
| amethyst | 0.00° | 0 | 30,759 | **0.0000** | 0.660 | 1 | 1 | 2 | PASS |
| amethyst | 11.25° | 3 | 30,816 | **0.0000** | 0.625 | 1 | 1 | 1 | PASS |
| amethyst | 22.50° | 6 | 30,552 | **0.0000** | 0.666 | 1 | 1 | 2 | PASS |
| amethyst | 33.75° | 9 | 30,803 | **0.0000** | 0.647 | 1 | 1 | 2 | PASS |
| redberyl | 0.00° | 0 | 30,759 | **0.0000** | 0.620 | 1 | 1 | 1 | PASS |
| redberyl | 11.25° | 3 | 30,816 | **0.0000** | 0.612 | 1 | 1 | 1 | PASS |
| redberyl | 22.50° | 6 | 30,552 | **0.0000** | 0.614 | 1 | 1 | 2 | PASS |
| redberyl | 33.75° | 9 | 30,803 | **0.0000** | 0.625 | 1 | 1 | 1 | PASS |

- worst yaw-0 parity across the four stones: 0.0000 % >2/255 (max 2)
- worst parity at any shipped yaw: 0.0000 % >2/255

## 4. Period — declared, not re-baked

- `grid.yaw_period_rad` = 0.78539816339744828 (pi/4), `grid.yaw_step_rad` = 0.19634954084936207 (pi/16), lattice 3.75 deg
- mapping `yaw_index(y) = round((y mod pi/4) / (pi/16)) mod 4`: index(0°) = 0, index(45°) = 0, index(90°) = 0 -> **same frame by construction**
- evidence: 20/20 (stone,tilt) rows hold exactly 4 distinct alpha planes; alpha byte-identical at period 4 (45 deg); RGB residual at 45 deg 0.7-3.1 % of the 11.25 deg delta; 87.5 % of the 32-frame yaw axis redundant
- no 45 deg frame was rendered: the 80 baked frames are the whole file

## 5. Conditions

- bake wall clock **18.84 s** (80 rendered frames; 17.19 s driver-side); pack+encode+verify 100.22 s
- server 127.0.0.1:5192 `--strictPort`, headless Chrome `--headless=new --use-angle=metal --enable-gpu --ignore-gpu-blocklist`
- renderer: `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Max, Unspecified Version)`
- bounces 5 / taps 3 / supersample 2x2 / tau 1 — the shipped trace settings (deviations F17.2/F17.3 unchanged)
- gates: **PASS** — index_contiguous=True, index_no_overlap=True, bytes_under_budget=True, frames_80=True, all_320x320x4=True, alpha_bit_identical_all_frames=True, rgba_exact_all_frames=True, parity_yaw0_all_stones=True, parity_all_four_yaws_one_stone=True, parity_all_poses=True, period_declared_45=True

## 6. Commands (as run, exit codes)

- `python3 prototype/gems/bake_turntable.py --port 5192` -> **exit 0** — bakes 80 frames, packs, verifies
- `python3 prototype/gems/bake_turntable.py --verify-only --frames <frames-dir>` -> **exit 0** — re-decodes the
  shipped `public/gem-turn.bin` against `public/gem-turn.json` and the source renders, on disk
- sha256(`public/gem-turn.bin`) = `cbc59f92b43e5a22011e3f86f79fb01ea1773cc0f4ff0a8755e8dafd10787a9e`
