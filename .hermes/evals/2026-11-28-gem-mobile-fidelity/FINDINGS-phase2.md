# Phase 2 repair — bloom thinning reverted, gem-perf.js split under the line gate

*Lane: phase 2 repair, base `d19a60a`, 2026-11-28. Plan: `.hermes/plans/2026-11-28_210000-gem-mobile-fidelity.md` (Task 6, Task 4).*
*Evidence files: `tiers.json` (`bloom_thinning_rejected`), `tier-matrix.json` (re-run), this file.*

---

## F2.1 — Bloom thinning is rejected by the rim gate (Task 6 reverted)

**Defect.** Task 6 shipped `bloomScale 0.75` (mid) / `0.5` (entry) and `msaa 2` on the A target. Measured against the desktop halo at the **same buffer** (rim mask = silhouette dilated 2 px minus eroded interior), the plan's own look gate is `% >2/255 ≤ 0.05`:

| A scale | samples | rim px >2/255 | limit | verdict |
|---|---|---|---|---|
| 0.75 | 4 | **32.95 %** | 0.05 % | rejected |
| 0.5 | 4 | **38.09 %** | 0.05 % | rejected |
| 1.0 | 2 | **10.85 %** | 0.05 % | rejected (MSAA alone) |

**Cost side.** Bloom + composite measure 0.1–0.3 ms of a 12.4 ms frame at 1.77 Mpx — about 2 % — and the bloom-off build is not faster. A thinner A cannot buy resolvable time, so the thinning was pure look loss.

**Action taken.**
- `src/components/GemReward/gem-bloom.js` restored to its exact HEAD bytes (`git show HEAD:… > <scratch>/gem-bloom.head.js`, blob `18b64b4` verified by `git hash-object` before the copy back). `git diff --stat -- src/components/GemReward/gem-bloom.js` is empty.
- `tiers.json`: `bloom_scale` = 1 and `msaa` = 4 for **entry, mid and high**; `bloom_scale_b` = 0.5 on all three (the shipped B target on HEAD — see note below).
- `gem-perf.js` `tierTable`: `bloomScale: 1`, `msaa: 4` for all three rows. The field is kept as policy metadata that now reads the shipped truth; no consumer thins anything.

**Wording recorded in `tiers.json` (`bloom_thinning_rejected`):**

> **decision:** "The bloom A target stays 1.0x the drawing buffer with samples 4 on EVERY tier. The plan's rim gate rejects 0.75 and 0.5, and bloom+comp is 0.1-0.3 ms of a 12.4 ms frame (~2 %), so thinning cannot buy resolvable time."
>
> **measured_against_desktop_halo:** 0.75 → 32.95 %, 0.5 → 38.09 % (both "rejected"), 1.0 + samples 2 → 10.85 % ("rejected — MSAA thinning alone; never drop samples to buy a scale"), limit 0.05 % each.
>
> **bloom_scale_b_note:** "bloom_scale_b reads 0.5 on every tier: that is the shipped B target on HEAD (0.25 only under ?gemphone). mid/entry match high exactly — no tier-specific B thinning — and 1 would misrecord gem-bloom.js."

**Deviation from the lane brief, declared.** The brief asked for `bloom_scale_b` = 1 "matching high", but high is 0.5 in both this file and `gem-bloom.js` on HEAD (`RES = PHONE ? 0.25 : 0.5`). Writing 1 would be a false record in a file whose purpose is truth, so every tier carries 0.5 and the intent (no tier-specific B thinning, mid/entry identical to high) is recorded in `bloom_scale_b_note` above.

---

## F2.2 — `gem-perf.js` and `gem-perf-hud.js` were over the 100-line gate

**Defect.** `npm run lint:tokens` exited 1 with `gem-perf.js 140 >100` and `gem-perf-hud.js 102 >100`.

**Action taken — split, not shrink.**
- New classic script `src/components/GemReward/gem-perf-ext.js` (39 lines): renderer **family table** (`FAM`: `Mali-G(\d+)` edge 57, `Adreno …(\d{3})` edge 640, `PowerVR` entry), the one-shot 1×1 WebGL `probe()`, `env(quality)` → `{gpu, coarse, vw}` and `classify(env, quality)`. One global: `window.GEM_PERF_EXT = { env, classify, table }`.
- `gem-perf.js` (100 lines) keeps its frozen public API exactly — `tick`, `config`, `set`, `pr`, `cap`, `tier`, `tierTable`, `phone` — and reads the ext defensively: `const X = window.GEM_PERF_EXT` … `X && X.classify ? X.classify(ENV, QUAL) : (ENV.coarse ? 'mid' : 'high')`. Absent the global it never throws and falls back to the pointer alone.
- `gem-perf-hud.js` (100 lines): comment trims only (`probe`, `done`); no behaviour change, the `tier` line and the JSON `tier` field are untouched.
- Tag order on every page that carries the pair: `gem-perf-timer-ext.js` → **`gem-perf-ext.js`** → `gem-perf.js` → `gem-perf-hud.js` → `gem3d.js`. Added to `gallery.html` and `pitch.html`.
- `scripts/vite/gem-boot.mjs`: `index.html` is not edited (it has no bloom and is out of this lane), so the manifest injects `src/components/GemReward/gem-perf-ext.js` immediately before `gem-perf.js` in `gemSources()`. Count comment and guard bumped 32 → 33; the built bundle verifiably carries 33 sources with `ext`(26) < `perf`(27) < `hud`(28) < `gem3d`(31).

**Line budget after the split** (`split('\n').length`, gate ≤ 100):

| file | lines |
|---|---|
| `gem-perf.js` | 100 |
| `gem-perf-ext.js` | 39 |
| `gem-perf-hud.js` | 100 |
| `gem-bloom.js` | 92 (HEAD, unchanged) |
| `scripts/vite/gem-boot.mjs` | 100 |

`npm run lint:tokens` → exit 0, `0 raw leaks, 0 over-limit`.

---

## F2.3 — Tier matrix re-proved after the split

`node /Users/irfan/.hermes/cache/scratch/gemrad-r1/tier/tier-matrix2.mjs` against a private static server on 127.0.0.1:5184 (started and killed by the harness), headless Chrome `--headless=new --use-angle=metal --enable-gpu --ignore-gpu-blocklist`:

- **16 of 16** rows pass (tier, ratio, `setDrawingBufferSize` call count, bloom row, HUD tier line).
- **6 of 6** HEAD-parity rows identical (dpr 1/2/3, `?gemquality=full`, `?gemphone=1.5`, `?gemdpr=2`) — the `high` path still issues zero reallocations and reproduces HEAD's ceiling exactly.
- The harness's `expect.bloom` constants were stale by construction (0.75 / 0.5 from the rejected Task 6 policy); they now read 1, the shipped value, and the change is commented in the harness. The **row assertions themselves** (tier/ratio/calls/HUD) are untouched.

---

## Open / carried forward

- `bloom_scale` 0.5 and MSAA 2 are dead as tier levers unless a future composite re-fit clears 0.05 % of rim pixels; do not re-attempt without a new rim measurement.
- The A target, B target and gain are now identical to HEAD on every tier, so the remaining mobile lever is the dpr ceiling (`mid`/`entry` 1.5) plus the phase 3 radiance bake.
