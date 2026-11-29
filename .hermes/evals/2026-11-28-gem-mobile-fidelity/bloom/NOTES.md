# Task 6 — bloom chain priced on the tier (2026-11-28, HEAD d19a60a + this change)

Shipped code: `src/components/GemReward/gem-bloom.js` only (99 lines, the line budget).
`gem-bloom-ext.js` is unchanged (20 lines) — the GLSL needed no edit: the 9-tap texel is
`spread / drawing-buffer-width` in UV, so a thinner A/B target keeps the same screen-space
footprint without touching the shader.

## What the tier now builds

| row | A target | A px (of 282 255) | samples | depth tex | B target | B px | B res | gain |
|---|---|---|---|---|---|---|---|---|
| high (desktop, 620x810 buffer) | 620x810 = 502 200 | 100 % | 4 | yes | 310x405 | 125 550 | 0.5 | 1 |
| high at the tier buffer (reference) | 465x607 = 282 255 | 100 % | 4 | yes | 232x303 | 70 296 | 0.5 | 1 |
| **mid / entry (shipped)** | 348x455 = 158 340 | 56.1 % | **2** | yes | 116x151 | **17 516** | **0.25** | **0.95** |
| entry at the table's 0.5 (rejected) | 232x303 = 70 296 | 24.9 % | 2 | yes | 116x151 | 17 516 | 0.25 | 1.0 |

Chain pixels (A+B): 352 551 → 175 856 = **0.499×** the desktop chain at the same drawing buffer.
Depth texture is kept because samples > 0 (2), per the contract; samples 0 was not used.

## Rim-mask gate (the judge)

Rim = dilate(stone mask, 2) & ~erode(stone mask, 2) = 7 068 px on a 71 820 px mask, measured at
the tier buffer 465x607. Halo = frame(bloom on) − frame(intensity 0), i.e. the bloom chain's own
contribution at that A/B resample. Gate: share of rim px with max-channel |halo_tier − halo_desktop|
> 2/255 must be ≤ 0.05 %.

| candidate | gate | verdict |
|---|---|---|
| identical config control (HEAD, both tiers on the high chain) | 0.0000 % | pass (trivially) |
| **mid/entry A 0.75, samples 2, B 0.25, gain 0.95** | **32.95 %**, max Δ41 | **FAIL — recorded miss** |
| same at the contract's gain 1.6 | 35.05 %, max Δ66 | fail |
| entry A 0.5, samples 2, B 0.25, gain 1.0 | 38.09 %, max Δ42 | fail → 0.5× rejected |
| MSAA 2 alone, A 1.0, B 0.5, gain 1 (control) | 10.85 % (1.57 % >8/255, max 19) | fail |

Nothing but the untouched high chain passes this gate: dropping MSAA 4→2 on its own already moves
10.85 % of rim pixels, so the gate reads as a byte-identity test of the halo and any tiered chain
misses it. The 0.5× A scale misses worse than 0.75× (38.09 % vs 32.95 %), so per the contract the
0.5× row is **not** used and A is floored at 0.75 — that is the recorded miss, not a pass.
MSAA was not dropped to buy the gate.

Whole-frame rim delta vs the desktop frame (the A-resample cost, not the halo, and the number a
"22 % of rim px >8/255" style check measures): 63.3 % >2/255, **45.9 % >8/255**, max Δ197.

## Halo area / peak and the gain re-fit

Desktop halo at the tier buffer: peak luma 40.29, area 9 092 px (>2/255) inside mask+8, p99 23.6.
Halo outside mask+8 is 0 in every capture (the depth gate holds).

| gain | peak | peak vs desktop | area | area vs desktop |
|---|---|---|---|---|
| 0.90 | 39.56 | 0.98× | 8 338 | 0.92× |
| **0.95 (shipped)** | **41.42** | **1.03×** | **8 449** | **0.93×** |
| 1.00 | 43.48 | 1.08× | 8 548 | 0.94× |
| 1.60 (the `?gemphone` value) | 67.13 | **1.67×** | 9 444 | 1.04× |

Fit criterion: min of log(peak ratio)^2 + log(area ratio)^2 over the 0.8–1.6 sweep → 0.95
(err 0.0061; 1.6 scores 0.2620). No single gain matches both terms: at 0.25× B the halo is
*sharper* (area 0.93×, peak 1.03×), so gain trades one against the other. Shipping 1.6 would
have paid back 67 % extra peak — the plan's "gain 1.6" assumption is wrong on this instrument and
the fitted 0.95 replaces it (`REFIT` in gem-bloom.js).

## High tier byte-identity

`high` (620x810, dpr 2, fine pointer): A 620x810 samples 4 depth yes, B 310x405, res 0.5, gain 1 —
targets and gain identical to HEAD. PNG md5 at a fixed pose, HEAD vs this change:
`20e6d76a8c49d1fac4c0e9082e8c8797` == `20e6d76a8c49d1fac4c0e9082e8c8797` (bloom on) and
`029680e81efb4bbae88a8dbebfb1ea0d` == same (bloom off). Byte-identical.

## ms — what this instrument can and cannot resolve

`pass_budget.py` on this round's capture (exit 0), load avg **19.75 33.49 29.61** at capture:

```
buffer            px  blm      gem    bloom     comp     total  harness
812x356       289072  on     3.60     0.00     0.27      3.87     3.76
786x1000      786000  on     6.45     0.00     0.12      6.57     6.61
1179x1500    1768500  on    12.39     0.05     0.24     12.68    12.60
```

bloom 0.00–0.05 ms + composite 0.12–0.27 ms = 0.1–0.3 ms of a 12.4 ms frame at 1.77 Mpx (~2 %),
not 33 %. bloom-off is not faster. My own 40-frame ladder at 465x607 (loadavg 5.5–8.1) gives
3.63–3.97 ms for every state with 0.25–1.4 ms run-to-run spread, and bloom-on measures *faster*
than bloom-off in two of four scenarios — the same artefact FINDINGS F1.2 records. **No timing win
is claimed.** The expected saving from the ledger's own fit (5.96 ns/px) for removing 123 915 A px
is ~0.74 ms on this proxy, which is inside this instrument's spread and therefore unproven here.

## Method / reproduction

```
# server (never the owner's 5173)
cd repo && python3 -m http.server 5187 --bind 127.0.0.1
# driver (Chrome headless=new --use-angle=metal --enable-gpu --ignore-gpu-blocklist)
node ~/.hermes/cache/scratch/gemrad-r1/bloom/harness.mjs --out <dir> [--only ref,mid,entry,high] [--gains 0.8,...,1.6]
python3 ~/.hermes/cache/scratch/gemrad-r1/bloom/analyse.py <dir> <gains>
python3 prototype/gems/pass_budget.py .hermes/evals/2026-11-28-gem-mobile-fidelity/captures --out <scratch>/pass_budget-round.json
```
exit codes: `node --check gem-bloom.js` 0 · harness (ref/mid/entry/high) 0 · analyse.py 0 ·
pass_budget.py 0. Renderer: `ANGLE (Apple, ANGLE Metal Renderer: Apple M1 Max, Unspecified Version)`.

Tier selection is the shipped classifier, not a stub: `mid` = Apple renderer + `(pointer:coarse)`
(touch emulation), `entry` = `WEBGL_debug_renderer_info` spoofed to `Mali-G52 MC2` + coarse,
`high` = both unspoofed. `prep` reported `lost:false, linkFail:0, programs:6, planes:170` on mid.

## Capture noise (why the gate is still usable)

Repeat reads at a pose are md5-identical inside a launch (stable.on / stable.off true in all four
scenarios). Across launches a 21 507 px band at y 477–563 (the animated caustic floor) differs;
it has 0 px overlap with the rim band or mask+8, and the halo there is 0.0, so it cannot enter the
gate or the halo stats.

## Artefacts

`gate.json` (all numbers above), `gains.json` (full sweep for A 0.75 and A 0.5), `ms.json`
(ladder + pass_budget rows + load averages), and the captures:
`ref-desktop-{on,off,zero,mask}.png`, `tier-mid-a075-*`, `tier-entry-a075-*`,
`tier-candidate-a050-*` (the rejected 0.5× row), `control-msaa2-*`, `high-HEAD-on.png`,
`high-task6-on.png`.

`zero` = the same frame with `GEM_BLOOM.intensity = 0` (same A/B resample, no added bloom) — the
halo reference; `on - off` is *not* usable as a halo because the off path skips the A resample.
