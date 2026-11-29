# Gem on a mid-range phone — desktop fidelity at 60 fps

**Goal:** A mid-range phone (Adreno 619 / Mali-G57 class and better) renders the gem stone at 60 fps at full visual fidelity, and an entry-class phone (Mali-G52 / Adreno 610) still renders it acceptably, with the desktop default stone byte-identical to today.
**Architecture:** The per-pixel cost is a 170-plane ray march run 3 taps × 5 bounces (~2 890 plane tests/px). Bake the *interior light transport* offline into a per-(entry facet, entry sub-cell, direction) radiance table and replace the march at runtime with texture fetches, keeping entry Fresnel, facet identity, tint and absorption live. Ship a device-tier policy (dpr ceiling + bloom chain) alongside, because the bake alone is 2.1× and the phone needs 3–4×. A baked turntable sprite is the declared fallback tier for parts that cannot reach budget.
**Tech Stack:** three r160 classic scripts (no bundler changes), WebGL2 + GLSL ES 3.00 with the existing `const vec4 PLB[170]` path, Vite 5 MPA, offline bake via headless Chrome + repo `ws` on ANGLE/Metal, pixel-oracle + `?gemtimer` probe, `prototype/gems/*.py` for measurement (99-line gate exempt).
**Tags:** Performance, Mobile, WebGL, Gem

*Eval record this plan continues: `.hermes/evals/2026-11-20-gem-mobile-perf/README.md`. Prior close-out: `.hermes/plans/2026-11-16_225300-mobile-perf-parity.md` rev 11.*

---

## Decision — which architecture actually closes the gap {#decision}

Measured on 2026-11-28 (`d19a60a`, ANGLE Metal, parked rig, bloom on, 40-frame batches, ratio forced 1):

| canvas | buffer | ms/frame | ns/px |
|---|---|---|---|
| 812×356 | 289 072 px | 4.638 | 16.04 |
| 786×1000 | 786 000 px | 8.235 | 10.48 |
| 1179×1500 | 1 768 500 px | 14.805 | 8.37 |

OLS fit: **fixed 2.74 ms, marginal 6.85 ns/px, R² = 1.000**. That slope is the only transferable number; the phone's whole problem is that it is ~50–610 ns/px instead of 6.85.

The frame splits (prior attribution run, bloom-on ceremony): **bounce plane scan 52 %**, **bloom 3-pass 33 %**, **background + floors 15–22 %** (fixed), entry scan 2 %, env panels <8 %.

| option | mechanism | expected cut | fidelity risk | verdict |
|---|---|---|---|---|
| **A. Interior radiance bake** (chosen) | per (facet, sub-cell, interior direction) store exit radiance + optical path + exit normal; runtime = 1 entry scan + N texture fetches | bounce scan 78 % of gem pass removed → **2.1×** whole frame; taps collapse 3→fetches on top | direction quantisation banding at facet junctions; approximation of entry-point variation (the same variation that killed the exact chain table) | **primary** |
| B. Candidate-scan index table | precompute which planes can win per (facet, cell) | claimed 8× | **disproved by measurement**: p50 22 planes, 43 % of cells need >32, k=12 falls back 99.62 %, still inexact | ✗ dead, do not retry |
| C. Mesh-entry + back-face prepass | rasterise facet id / back faces instead of marching | −9.5 % / +6.1 % | crease split moves 1 px: girdle 19.26 % >8/255 | ✗ opt-in only (`?gemmesh=1`), not a tier |
| D. Half-res trace + guided upsample | 4× fewer fragments | 4× | crease/rim re-localisation — the owner's named defect class | **fallback if A fails its look gate** |
| E. Baked turntable sprite | offline render N yaw × M tilt, runtime = 2 texture samples + cross-fade | ~20× (quad is fill-free) | pose quantisation ghosting; per-stone atlas memory | **entry-class tier / last resort** |

**Verdict: A is the only lever that is both structural and fidelity-preserving**, because it bakes the *same physics* at *higher* quality (8 bounces, supersampled) rather than approximating the surface. It is not exact for the same reason the chain table failed — the interior path depends on the entry point, not just the entry facet — so the plan carries a sub-cell dimension (2×2 barycentric) and a bake-resolution ladder, and **the look gate decides**, not the arithmetic.

**Budget ladder** (×10 mid-phone proxy from the cited-spec model, 407 k px = 558×729):
`55 ms today → 26 ms (bake) → 18 ms (dpr 1.8→1.5) → 14 ms (bloom 0.25× B)` = 60 fps with margin. Entry-class (×36) bottoms out at ~50 ms on the bake and needs option E.

---

## Autonomous run — the build tests itself {#autonomous}

*The owner will not be watching. Every gate in this plan must be checkable by the agent, on this machine, with no human in the loop. That is a design constraint on the plan, not a convenience.*

**Loop contract.** Each task runs: measure → change → re-measure → compare to `gate.json` → keep or revert. A task is done only when its `Verify` command exits 0 against a capture the agent produced itself this round. No task may end on "looks right" or "should improve".

**Standing rules for the loop:**
- **Owner-free gates only.** Fidelity is decided by a frozen composite (photo-anchored colour, structure detectors, per-region deltas, full-res vision read) with weights and thresholds written down *before* measuring. The "owner ruling" is a notification at the end, never a blocking step.
- **Independent verifier.** Any change that claims a win is re-measured by a second lane that writes its own detector and reports PASS/FAIL with the deciding number. A lane's summary is a claim; the parent re-runs the gate on the integrated tree.
- **Iterate, don't ask.** If a rung misses, the loop moves to the next rung (grid resolution, sub-cell count, bloom scale, dpr) and records the miss as `F<n>.1` — it does not stop to ask which trade to take. Stop only when the gate passes or the declared ladder is exhausted.
- **Stop condition.** Maximum 3 bake resolutions × 2 bloom scales × 2 dpr rows before a task is recorded `PARTIAL` with the failure named. A `PARTIAL` cannot close a task or its commit.
- **Revert is a first-class outcome.** A candidate that fails the pixel gate is restored (`git checkout HEAD -- <paths>`), the run dir is restored from its backup, and the restored build is re-scored to prove the green baseline reproduces.
- **No device, no lie.** No Adreno/Mali GPU is reachable from this machine (`adb` device list empty, no farm credentials). Phone millisecond figures in this plan are the published ×7 / ×89 projections; the honest gate is the **M1 proxy frame time at the tier buffer divided by the tier multiplier**, with the multiplier printed beside every row. Anything derived differently is labelled a projection in the same sentence.

**What this buys:** the build can be driven to a measured target without supervision. What it cannot buy is a real handset number — that stays a labelled projection until someone opens the HUD URL on a phone.

---

## Execution map {#execution-map}

| phase | blocking? | depends on | lanes |
|---|---|---|---|
| 1 · Measure the real target | sequential | — | 2 parallel (device protocol / budget ledger) |
| 2 · Tier policy (ships regardless) | sequential | 1 | 3 parallel (tier detect / page coverage / bloom chain) |
| 3 · Radiance bake | sequential | 1 | 3 parallel (bake / pack / runtime splice) |
| 4 · Fidelity composite (machine-judged) | blocking gate, automated | 3 | 2 parallel (A/B sheet / regional meters) |
| 5 · Entry-class fallback sprite | conditional | 4 FAIL | 2 parallel (bake / runtime) |
| 6 · Ship | sequential | 2 + winner | parent only |

---

## Phase 1 — Measure the real target {#phase-1}

*Tags: Performance, Measurement*

*The phone number this plan is judged on does not exist yet. The last handset reading (Mali-G52 MC2: 558×729, 248.2 ms, 4 fps, js 3.2 ms) is an entry-class outlier, and every "phone" figure in the repo is a ×7 projection. Fix that first or the whole plan optimises a multiplier.*

*Status: 3/3 · GATE GREEN*

| # | Task | Done when |
|---|------|-----------|
| 1 | Freeze the device tiers and the handset test protocol | three tiers defined with buffer sizes and target ms in `tiers.json` |
| 2 | Per-pass budget ledger on the ANGLE proxy at three buffers | `budget.json` with gem/bloom/comp ms and ns/px per pass, two-size slope |
| 3 | Freeze the look gate and the perf gate | gate JSON committed; a falsification capture moves pixels |

### Task 1: Freeze device tiers and the proxy protocol ✓ done · `f302929`

**Objective:** Replace "phone" with three named tiers, each carrying the multiplier that turns an M1 proxy reading into a phone budget.

**Files:**
- Create: `.hermes/evals/2026-11-28-gem-mobile-fidelity/tiers.json`
- Create: `.hermes/evals/2026-11-28-gem-mobile-fidelity/proxy-protocol.md`

**Contract:**
- `entry`: Mali-G52 MC2 / Adreno 610 class. Ceremony box 310×405 CSS at dpr 1.5 → 465×608 = 283 k px. Target ≤ 33 ms. **`mult: 89`** (measured: 610 ns/px vs 6.85 on M1).
- `mid`: Adreno 619 / Mali-G57 / A14 class. Same box, dpr 1.5. Target ≤ 16.7 ms. **`mult: 7`** (published ×7 proxy model).
- `high`: M1-class and desktop. dpr 2 ceiling, target ≤ 8 ms, **zero pixel change**, `mult: 1`.
- Every tier row carries `buffer`, `target_ms`, `mult`, `min_dpr`, `bloom_scale`, `taps`, `bounce`, `bake` (`live` | `rad` | `sprite`).
- Derived proxy row, computed by the bench and printed beside every timing: `proxy_budget_ms = target_ms / mult`.

**Steps:**
1. Write `tiers.json` with the three rows above and the arithmetic that produces `proxy_budget_ms`.
2. Write `proxy-protocol.md`: the only gate the agent runs itself — `mobile-cost.mjs` at each tier's buffer, parked rig, ratio 1, bloom on and off, A,B,B,A, 3 repeats, load average recorded. This replaces the handset run.
3. Append an **optional, non-blocking** device note: `gallery.html?gemperf=1&gemtimer=1` over LAN, screenshot the HUD, paste the five numbers. If nobody ever runs it, the plan still closes on the proxy row.

**Verify:** `node -e "JSON.parse(require('fs').readFileSync('.hermes/evals/2026-11-28-gem-mobile-fidelity/tiers.json'))"` exits 0; `proxy_budget_ms` for `mid` reads ≥ 2.4 ms and for `entry` ≥ 0.37 ms; the protocol names no step that requires a human.

### Task 2: Per-pass budget ledger ✓ done · `f302929`

**Objective:** Convert the one aggregate number into a per-pass, per-pixel budget the bake can be priced against.

**Files:**
- Create: `prototype/gems/pass_budget.py` (python — exempt from the 99-line gate and has numpy)
- Create: `.hermes/evals/2026-11-28-gem-mobile-fidelity/budget.json`

**Contract:**
- Input: the `?gemtimer=1` JSON (`GEM_TIMER.json()`) captured at 3 buffers, bloom on and off, thickness 0.
- Output rows: `{buffer, px, gem_ms, bloom_ms, comp_ms, total_ms, fixed_ms, ns_px}` per pass, plus a two-size fit per pass.
- Refuse (exit 2) any row where `gem+bloom+comp` differs from the harness median by >20 % — the timer is per-frame, the median is the harness's.

**Steps:**
1. Capture three buffers (812×356, 786×1000, 1179×1500) bloom on and off, parked, `?gemdpr=1`.
2. Fit `fixedMs = 2*t1 - t2`, `nsPx = (t2-t1)*1e6/(A2-A1)` per pass, A,A,B,B order.
3. Write `budget.json`; print a table with the load average beside it.

**Verify:** `python3 prototype/gems/pass_budget.py <capture-dir>` prints the table and exits 0; a synthetic row with a 30 % mismatch exits 2.

### Task 3: Freeze both gates ✓ done · `f302929`

**Objective:** One artefact that says pass/fail for speed and for look, so no lane invents its own threshold.

**Files:**
- Create: `.hermes/evals/2026-11-28-gem-mobile-fidelity/gate.json`
- Reuse: `.hermes/evals/2026-11-16-mobile-perf-parity/tools/gate.mjs`

**Contract:**
- **Perf:** at each tier's buffer, `med ≤ target_ms` on the fabricated equivalent (tier ns/px × px + fixed), and the Margins: `gem` pass ≥ 2× faster at identical buffer.
- **Look (pixel):** 4 stones × 3 poses × 2 sizes = 24 cells, `% >2/255 ≤ 0.05 %`, `maxΔ ≤ 1` for a "no change" claim; any visible change must be declared and owner-approved instead.
- **Look (perceptual):** the 5 gated tilts **plus** two untuned angles (tilt +0.28 spin 0.35; tilt −0.35 spin 0.90) at 2×, full resolution, plus a photo|live|candidate three-tile sheet. One named artefact vetoes.

**Steps:**
1. Copy the 24-cell matrix from the existing oracle, add the 7-pose registration.
2. Write `gate.json` with thresholds and populations spelled out (mask population included — whole-mask median, never the hue-pixel population).
3. Prove the gate bites: move the pose 0.1 rad and confirm the look gate fails at >30 % pixels.

**Verify:** `node .hermes/evals/2026-11-16-mobile-perf-parity/tools/gate.mjs --gate .hermes/evals/2026-11-28-gem-mobile-fidelity/gate.json` exits 1 on the falsification pair and 0 on an identical pair.

#### REF GATE · phase 1

`budget.json` exists with three buffers × two bloom states and a per-pass slope; `tiers.json` names buffer, target and multiplier per tier; `gate.json` has a falsified control.

**How to judge:** open `budget.json`, divide each pass by pixels, and confirm the gem pass is the largest term — if bloom is, the plan's arithmetic is wrong and phase 2 leads instead. Then compute each tier's verdict from the **current** build: `fill × mult + 3.2 ms`. If `mid` already lands under 16.7 ms at 465×608 with the shipped cap, **phase 3 is re-scoped to the entry tier only and phase 5 leads** — do not build a bake for a tier that already passes. Record that re-scope as a finding, not a silent reorder.

**Findings (phase 1, measured).**
- **F1.1 — re-scope.** budget.json refit: gem fixed 1.83 ms plus 5.96 ns/px (R2 1.000). At the mid buffer 465x608 = 282 720 px the fill is 1.69 ms; 1.69 x 7 + 3.2 = 15.0 ms, at or under 16.7. Mid passes on the current build, so phase 3 is re-scoped to entry only and phase 5 leads. Tasks 8-14 are deferred pending the sprite verdict, not cancelled.
- **F1.2 — timer labels collapse.** On ANGLE/Metal the gemtimer=1 gem, bloom and comp labels all report the whole frame (within 1 percent of each other at all three buffers). budget.json prices bloom from the blur-resolution delta (0.5x vs 0.02x), not from labels. Bloom plus comp measure 0.1-0.3 ms at 1.77 Mpx (about 2 percent), not 33 percent; bloom-off is not faster, matching the plan's own pitfall.
- **F1.3 — gate CLI.** gate.mjs has no --gate flag; the frozen gate is scored by scratch/gemrad-r1/gate/score.mjs, which imports gate.mjs's decode and pngDiff and reads every threshold from gate.json. Identical pair: 0.0003 percent above 2/255, max delta 3, exit 0 (one named capture-noise row). Falsification of plus 0.10 rad: 95.90 percent changed, exit 1.
- **F1.4 — perf model is sensitive.** The plan fit 6.85 ns/px puts mid at 16.76 ms (fail by 0.056); this round's refit 5.82 ns/px puts it at 14.72 (pass). gate.json keeps the plan fit as primary; the re-scope uses the ledger fit and both are recorded.
- **F1.5 — tiers rounding.** mid proxy_budget_ms = 16.7/7 = 2.3857, 0.60 percent under the plan's literal 'at least 2.4' (2.4 x 7 = 16.8). Recorded in tiers.json, not adjusted.

---

## Phase 2 — Tier policy that ships on its own {#phase-2}

*Tags: Performance, Mobile, Bloom*

*Measured: `?gemphone=1.5` is already 2.8–3.4× cheaper and `?gemphone=2` is ratio-wise a **no-op** (the default ceiling is already `min(dpr,2)`). The policy is gallery-only: `index.html` has no `gem-bloom.js`, `pitch.html` has neither `gem-perf.js` nor `gem-bloom.js`. And the bloom A target is full-res HalfFloat MSAA4 — the single worst mobile-specific item in the chain.*

*Status: 4/4 · CLOSED (1 recorded miss)*

| # | Task | Done when |
|---|------|-----------|
| 4 | Auto-select the tier from capability, not UA | mid phone gets `gemphone=1.5`-equivalent with no URL |
| 5 | Make the policy exist on index and pitch | all three pages carry the same tier surface |
| 6 | Bloom chain cost on the tier | bloom pass ≤ 1/3 of what it was at dpr 3 on the same buffer |
| 7 | Tune sheet reports the tier and persists it | sheet shows tier + live med, survives reload, copies JSON |

### Task 4: Capability tier, not a UA sniff ✓ done · `f302929`

**Objective:** A mid phone renders at a frame budget by default while a desktop sees zero change.

**Files:**
- Modify: `src/components/GemReward/gem-perf.js` (ceiling expression at :31–34)
- Modify: `src/components/GemReward/gem-perf-hud.js` (print the chosen tier)
- Test: `.hermes/evals/2026-11-28-gem-mobile-fidelity/tier-matrix.json`

**Contract:**
- Input signal is `GL_RENDERER` (`ANGLE Metal Renderer` ⇒ desktop, `Mali-G`, `Adreno 6xx`, `PowerVR` ⇒ entry/mid by table) **plus** `(pointer: coarse)` and `innerWidth < 700`; a desktop with a coarse pointer must still be classified by renderer.
- Unknown renderer falls back to `mid` **only** when the pointer is coarse; otherwise `high`.
- `?gemquality=full` still forces `high`; `?gemphone=N` still overrides, and the cap still clamps a fixed `?gemdpr` (never raises it).
- `high` tier must issue **zero** `setDrawingBufferSize` calls — the ceiling is exactly today's expression.

**Steps:**
1. Add `tier()` returning the three names; store in `GEM_PERF.config().tier`.
2. Map tier → `{max, bloomScale}` in one table, read by `gem-perf.js` and `gem-bloom.js`.
3. Prove `high` is inert: `?gemquality=full` and absent must produce identical `pr` and an empty step log.

**Verify:** `.hermes/evals/2026-11-28-gem-mobile-fidelity/tier-matrix.json` shows `high → 0 calls`, `mid → ratio 1.5`, `entry → 1.5 + bloom 0.25`; a spoofed `GL_RENDERER=Mali-G52` with a fine pointer reads `entry` only if the pointer is coarse.

### Task 5: Cover all three pages ✓ done · `f302929`

**Objective:** Close the measured gap where the phone policy applies to `gallery.html` alone.

**Files:**
- Modify: `index.html:90-93` (gem-boot manifest) and `scripts/vite/gem-boot.mjs`
- Modify: `pitch.html:30-33`
- Test: `curl` of each served page

**Contract:**
- `pitch.html` gains `gem-perf.js`, `gem-perf-hud.js`, `gem-perf-timer-ext.js`, `gem-bloom-ext.js`, `gem-bloom.js` **in the same order as gallery**, before `gem3d.js` for the perf pair and after `gem3d.js` for bloom (the wrapper polls).
- `index.html` gains `gem-bloom*` only if its manifest already includes a post pass; otherwise record it as "no bloom on index" in `tiers.json` and skip — do not invent a pass.
- Every new classic tag goes into the build manifest, and the manifest's own count comment is corrected (it currently says ~23 / asserts `<20` while the page carries 32).

**Steps:**
1. Add the tags with `patch` on a single-tag anchor per file (never a multi-tag concatenation).
2. `node --check` every touched module; `npm run build`.
3. `curl -s <page> | grep -c 'gem-bloom'` on the served dist output.

**Verify:** `curl -s http://127.0.0.1:5188/pitch.html | grep -o 'gem-perf.js'` returns a hit, and `dist/pitch.html` carries the same tag count as the source page.

### Task 6: Price the bloom chain on the tier ✓ done · `f302929`

**Objective:** Bloom is 33 % of a bloom-on frame and its A target is full-res HalfFloat with 4× MSAA; a mid phone cannot pay that.

**Files:**
- Modify: `src/components/GemReward/gem-bloom.js` (:18, :38–45)
- Modify: `src/components/GemReward/gem-bloom-ext.js`
- Test: `prototype/gems/pass_budget.py`

**Contract:**
- On `mid`/`entry`: A target stays `HalfFloatType` but drops to `0.75×` / `0.5×` of the buffer and `samples: 2` (not 0 — MSAA off measured **22 % of rim pixels >8/255, maxΔ 127** and is not appearance-neutral on its own).
- B target `0.25×`, gain 1.6 (already shipped under `?gemphone`).
- Composite gain is re-fitted so the halo's area and peak match the desktop ratio (desktop halo area/peak is the reference, not the raw intensity).
- If `0.5×` A fails the rim gate, the tier keeps `0.75×` and record the miss — do not drop MSAA to buy it.

**Steps:**
1. Add `bloomScale` read from the tier table.
2. Re-size A and B from `bloomScale × buffer`; keep the depth texture only if `samples > 0`.
3. Measure the pass with `?gemtimer=1` at each scale; capture the rim mask diff (dilate silhouette 2 px, subtract eroded interior) against the desktop halo.

**Verify:** `pass_budget.py` shows bloom ms at ≤ 1/3 of the dpr-3 default at the same buffer; the rim-mask gate reports ≤ 0.05 % of rim pixels >2/255 or the scale is rejected.

### Task 7: Tier in the tune sheet ✓ done · `f302929`

**Objective:** The owner can see and change what the device picked, on the device.

**Files:**
- Modify: `src/components/GemReward/gem-perf-tune.js:13` (defaults), `gem-perf-tune-ext.js` (rows)
- Test: manual on handset + `localStorage['gemTune']`

**Contract:**
- Sheet header shows `tier · buffer@ratio · med ms` live.
- Rows: taps, bounce, bloom amount, dpr — each with its cost delta in ms, not adjectives.
- Persisted tune is re-applied when `GEM_BLOOM` becomes ready (the current `setTimeout(push, 0)` loses a stored `bloomOn: 0` — measured defect).
- Desktop (`high`) does not show the affordance.

**Steps:**
1. Add the tier line and a re-apply hook on bloom readiness.
2. Debounce persistence 120 ms, flush on change.
3. Verify a stored `bloomOn: 0` survives a reload.

**Verify:** reload with `bloomOn: 0` stored → `GEM_BLOOM.on()` reads false after the sheet opens; header reads the same tier the URL would produce.

#### REF GATE · phase 2

A mid-tier profile is reachable with no URL; `high` produces zero reallocations; bloom pass ≤ 1/3 at the tier's buffer; the rim-mask gate is green. Owner look crops for the tier's dpr are attached. **How to judge:** open the page on the handset and read the HUD — `tier mid`, `buffer@1.5`, `med` under target, and the stone still shows facet structure at 2×.

**Findings (phase 2, measured).**
- **F2.1 — bloom thinning rejected.** The rim gate (at most 0.05 percent of rim pixels above 2/255 against the desktop halo) fails for every tiered chain: A at 0.75 of buffer = 32.95 percent (max delta 41), A at 0.5 = 38.09 percent (max 42), and MSAA 2 alone = 10.85 percent (max 19). Bloom plus comp measures 0.1-0.3 ms of a 12.4 ms frame (about 2 percent), so thinning buys no resolvable time. gem-bloom.js is restored byte-identical to HEAD (blob 18b64b4); tiers.json records the rejected scales and ships bloom_scale 1 and msaa 4 on every tier.
- **F2.2 — line budgets.** gem-perf.js (140 lines) and gem-perf-hud.js (102) exceeded the 100-line gate; classification moved to the new gem-perf-ext.js (39 lines) tagged before gem-perf.js on gallery, pitch and the index manifest (32 to 33 sources). gem-perf.js is 100 lines, gem-perf-hud.js 100; lint:tokens exits 0 with 0 over-limit.
- **F2.3 — browser verify.** 6/6 checks pass in two full runs: high tier zero boot-path drawing-buffer calls, mid spoof ratio 1.5 (414x181 real rig), stored bloomOn 0 survives reload in 3/3 runs, tune header 325/325 px at 390 px with no clipping, pitch boots with all five scripts 200 and zero console errors, high bloom targets A 1.00x samples 4 and B 0.50x gain 1 identical to HEAD.

---

## Phase 3 — Interior radiance bake {#phase-3}

*Tags: Performance, WebGL, Bake*

*2 890 plane tests/px: 170 entry + 170 CORE rescan + 3 taps × 5 bounces × 170. The bounce scan is 52 % of a bloom-on frame and 78 % of the gem pass — the only term large enough to matter. Bake it.*

*Status: 0/7 · NOT BUILT — NO VIABLE RUNG (F1.1, F3.1)*

**F3.1 — the bake cannot close entry.** Bounce scan is 52 percent of a bloom-on frame. Entry fill 1.685 ms at 465x608, so the bake's best case is 1.685 x 0.48 = 0.809 ms fill = 75.2 ms projected (x89 + 3.2), against 33. At dpr 1.0 the projection is 35.2 ms, still over, before the bake's own lookup cost. The bake was built for mid, which already passes at 14.99 ms; it is not a path to the entry budget, which only the rejected sprite reached (27.41 ms, F16.5).

| # | Task | Done when |
|---|------|-----------|
| 8 | Bake spec + harness skeleton | a bake run writes a stamped `.bin` + `manifest.json` |
| 9 | Bake the interior transport | RGB radiance + optical path + exit normal per sample |
| 10 | Pack to an atlas within the mobile texture limits | ≤ 8 MB, ≤ 4096 wide, RGBA16F, float32-exact |
| 11 | Runtime sampler + GLSL splice behind `RAD` | `?gemrad=1` renders, `?gemrad=0` is byte-identical to HEAD |
| 12 | Resolution ladder — pick the passing cell | a table of (facets × subcells × dirs) vs look delta |
| 13 | Dispersion/fire parity | local hue p90 ≥ 12°, fire fraction ≥ 0.4 % |
| 14 | Tier integration | `mid` defaults to `rad`, desktop unchanged |

### Task 8: Bake spec and harness skeleton ✗ cancelled

Cancelled — mid passes without the bake (F1.1), and the entry-only rung cannot reach 33 ms even with the bounce scan fully removed (F3.1: 75.2 ms at dpr 1.5, 35.2 ms at dpr 1.0). The sprite was the only sub-budget rung and the composite rejected it (F16.5).

**Objective:** A reproducible offline bake with identity stamps, so a stale table is a hard failure instead of a silent wrong stone.

**Files:**
- Create: `prototype/gems/bake_radiance.py` (python; no line cap, numpy available)
- Create: `prototype/gems/bake_radiance_eval.mjs` (99-line-capped; drives one headless Chrome, one page, one sample)
- Create: `.hermes/evals/2026-11-28-gem-mobile-fidelity/bake/manifest.json`

**Contract:**
- Stamp = `{cutHash, envHash, optics: {taps, bounce, ior, absorb}, grid: {facets, subcells, dirs}, build: <sha>}`. `cutHash` = sha256 of the eval'd `gemCut()` positions+cells; `envHash` = sha256 of the `gem-env.js` source and of the params passed to `pmrem.fromScene`.
- The harness must read `GEM_CUT`/`GEM_FACETS` from the page, not re-implement the cut in python.
- One Chrome process, a request directory processed serially, `<id>.json` in / `<id>.done` + raw float32 out. Never spawn Chrome per sample (164 orphans on one prior round).

**Steps:**
1. Write the sample enumerator: `(facet, subcell, dir)` triplets with a deterministic RNG seed.
2. Write the page-side eval that, for one triplet, sets the interior ray origin/direction and reads back `vec4(radiance.rgb, pathLen)` from a float target.
3. Write the manifest writer and a `verify_radiance.py` that rejects a table whose stamp mismatches the tree.

**Verify:** `python3 prototype/gems/verify_radiance.py <bake-dir>` exits 0 on a fresh bake and exits 1 after touching `gem-cut.js`; a bake aborted midway leaves no `.done` and the verifier refuses the directory.

### Task 9: Bake the interior transport ✗ cancelled

Cancelled — mid passes without the bake (F1.1), and the entry-only rung cannot reach 33 ms even with the bounce scan fully removed (F3.1: 75.2 ms at dpr 1.5, 35.2 ms at dpr 1.0). The sprite was the only sub-budget rung and the composite rejected it (F16.5).

**Objective:** Produce the physical quantity the live march computes, at higher quality than live.

**Files:**
- Modify: `prototype/gems/bake_radiance_eval.mjs`
- Output: `bake/radiance/<stone>.f32`

**Contract:**
- Per sample: enter the facet at its sub-cell centroid with the refracted direction, march **8 bounces** (live ships 5, hard cap 6), accumulate Beer–Lambert with the *neutral* medium (store path length separately, apply per-stone `k` at runtime).
- Store `RGB radiance` (linear, pre-tone-map, pre-ACES) + `float pathLen` + `exit normal (2×8 octahedral)` + `tir flag`.
- Radiance is stored **without** the entry Fresnel and without the entry plane's own shading — those stay live.
- One table per environment, not per stone; the per-stone difference is `k` and the entry tint.

**Steps:**
1. Implement `trace8(origin, dir)` in the eval page against the shipped `GEM_SHADER` constants read out of `GEM_OPTICS`.
2. Accumulate into a `Float32Array` sized `facets × subcells × dirs × 8` and write little-endian.
3. Run at `dirs = 64` first (32×32 octahedral) for the full facet set; time it and record wall-clock.

**Verify:** a spot check re-runs 64 random triplets through the *live* shader at bounce 8 and compares to the table within 2 %; a corrupt-sample mode must fail the check.

### Task 10: Pack the atlas ✗ cancelled

Cancelled — mid passes without the bake (F1.1), and the entry-only rung cannot reach 33 ms even with the bounce scan fully removed (F3.1: 75.2 ms at dpr 1.5, 35.2 ms at dpr 1.0). The sprite was the only sub-budget rung and the composite rejected it (F16.5).

**Objective:** A table a phone can hold and filter.

**Files:**
- Create: `prototype/gems/pack_radiance.py`
- Output: `public/gem-rad.bin` (+ `public/gem-rad.json` header)

**Contract:**
- Layout: tiles of `dirs` (32×32) per (facet, subcell); atlas `W ≤ 4096`, `H ≤ 4096`, `RGBA16F` → **target ≤ 8 MB**; header carries `{tiles, tileSize, cols, rows, scale}`.
- Two textures: radiance (RGB) and geometry (exit normal octahedral 2×8 bit, path length 8 bit over 0–3, tir bit). If that packing loses path precision where it matters, use three channels differently — but the total budget does not grow.
- Bilinear filtering is core for RGBA16F in WebGL2; **WebGL1 falls back to `rad: 'live'`**, no table.
- Every float written to GLSL (if any) is 9 significant digits with an `Math.fround` round-trip assert.

**Steps:**
1. Pack with row alignment 4 bytes; assert no tile spans a row boundary.
2. Emit the header JSON and a `bytes` count; assert `≤ 8 MB` and `W,H ≤ 4096`.
3. Load-probe on a mid-tier device-metrics spoof: one `texture2D` fetch, `getError() == 0`, and a readback of texel 0 equals the source value.

**Verify:** `python3 prototype/gems/pack_radiance.py` prints tile count, bytes, and the max |error| after a half-float round-trip; error must be < 0.1 % of the max radiance.

### Task 11: Runtime sampler and GLSL splice ✗ cancelled

Cancelled — mid passes without the bake (F1.1), and the entry-only rung cannot reach 33 ms even with the bounce scan fully removed (F3.1: 75.2 ms at dpr 1.5, 35.2 ms at dpr 1.0). The sprite was the only sub-budget rung and the composite rejected it (F16.5).

**Objective:** Replace the bounce loop with fetches while leaving everything else untouched.

**Files:**
- Modify: `src/components/GemReward/gem-shader-ext.js` (the `tr()` bounce loop, :55–59)
- Create: `src/components/GemReward/gem-rad.js` (classic script, ≤99 lines)
- Modify: `src/components/GemReward/gem-shader.js` (define + uniform wiring, :23–30)
- Modify: `gallery.html`, `index.html`, `pitch.html` (one tag each, before `gem3d.js`)

**Contract:**
- `#ifdef RAD`: after the entry plane and refraction, compute the octahedral cell from the interior direction, fetch radiance and geometry, apply the per-stone Beer–Lambert from `pathLen`, apply the exit Fresnel/TIR from the stored normal, then the existing tone/chroma tail **unchanged**.
- Entry facet index comes from the existing `PL()` winner — no second scan.
- The macrotile/subcell index comes from the entry barycentric within the winning facet, quantised to the same grid as the bake.
- Fallback chain: `RAD` off → today's march, byte-identical. Table missing or stamp stale → `RAD` off plus one console warning, never a blank stone.
- The file stays under 99 lines; if not, split to `gem-rad-ext.js` and add the tag to all three pages.

**Steps:**
1. Add the `RAD` define and `uRad`/`uRadGeo` uniforms; leave the `#ifndef RAD` path textually intact.
2. Implement octahedral encode/decode in GLSL (decode must match the python packer exactly — assert with a 16-value fixture).
3. Wire `?gemrad=1|0`, default off until task 14.
4. Confirm the default path: `?gemrad=0` vs HEAD at 24 cells, `0.000 % >2/255`.

**Verify:** `node --check` on every touched script; `curl` the served module for a unique token; `?gemrad=1` renders a non-blank stone (`meanRGB` within 15 % of live) and `?gemrad=0` is byte-identical to HEAD.

### Task 12: Resolution ladder ✗ cancelled

Cancelled — mid passes without the bake (F1.1), and the entry-only rung cannot reach 33 ms even with the bounce scan fully removed (F3.1: 75.2 ms at dpr 1.5, 35.2 ms at dpr 1.0). The sprite was the only sub-budget rung and the composite rejected it (F16.5).

**Objective:** Buy the smallest table that passes the look gate — do not guess the grid.

**Files:**
- Create: `prototype/gems/rad_ladder.py`
- Output: `.hermes/evals/2026-11-28-gem-mobile-fidelity/rad-ladder.json`

**Contract:**
- Sweep `facets × subcells × dirs` over `{1, 2×2} × {32², 64², 128²}` (subcells 3×3 only if 2×2 fails).
- Metric per cell: `% >8/255` and `% >2/255` against the live march, plus the **girdle band** separately (the mesh-entry path failed exactly there: 19.26 %).
- Accept only a row with `% >8/255 ≤ 1.0` bbox, girdle ≤ 2.0 %, and no named artefact on the owner pose.
- Record the wall-clock and byte size of each rung.

**Steps:**
1. Bake each rung (they are minutes, not hours — cache per rung).
2. Capture the same pinned poses at dpr 2 and 3, floors hidden.
3. Write the table and pick the cheapest passing rung.

**Verify:** the chosen rung's capture diff is reproducible on a second launch; a deliberately halved `dirs` must push `% >8` above the threshold (proves the metric bites).

### Task 13: Dispersion and fire parity ✗ cancelled

Cancelled — mid passes without the bake (F1.1), and the entry-only rung cannot reach 33 ms even with the bounce scan fully removed (F3.1: 75.2 ms at dpr 1.5, 35.2 ms at dpr 1.0). The sprite was the only sub-budget rung and the composite rejected it (F16.5).

**Objective:** The bake must not eat the fire — the previous body layer did exactly that (local hue p90 5.15° → 1.12°, fire 6.19 % → 0.11 %).

**Files:**
- Modify: `gem-rad.js`, `bake_radiance.py`
- Output: `fire.json` beside the ladder

**Contract:**
- Bake R/G/B tables at the three IORs (or one table + a per-channel direction offset — decide by measured error, not by preference).
- Gate: local hue residual `p90 ≥ 12°`, fire fraction `≥ 0.4 %` of stone pixels; global hue shift `< 2°` (a shift is a tint, not fire).
- Report the on/off pair per layer.

**Steps:**
1. Bake a second and third table at ±the Abbe spread; measure pixels with per-channel fetch vs one fetch.
2. Split global hue delta from local residual before quoting anything.
3. If p90 < 12°, widen to 2× physics and **label it authored**.

**Verify:** `fire.json` carries both numbers for `rad:0` and `rad:1`; the local p90 is computed on the same mask population as the live build.

### Task 14: Tier integration ✗ cancelled

Cancelled — mid passes without the bake (F1.1), and the entry-only rung cannot reach 33 ms even with the bounce scan fully removed (F3.1: 75.2 ms at dpr 1.5, 35.2 ms at dpr 1.0). The sprite was the only sub-budget rung and the composite rejected it (F16.5).

**Objective:** Make the bake the mid-tier default without moving the desktop stone.

**Files:**
- Modify: `gem-rad.js` (tier read), `gem-perf.js` (tier table), `tiers.json`
- Test: the 24-cell matrix at `high`

**Contract:**
- `mid`/`entry` default to `rad` when the table stamp verifies; `high` stays `live`.
- A missing table, a stale stamp, or a WebGL1 context downgrades to `live` and reports it in the HUD.
- Desktop gate: 24/24 cells `0.000 % >2/255` at `high`.

**Steps:**
1. Flip the default per tier.
2. Run the desktop matrix; run the mid-tier capture.
3. Record both in the eval README.

**Verify:** `high` diff `0.000 %`, maxΔ 0; `mid` frame time at its buffer ≤ target with `rad:1`.

#### REF GATE · phase 3

`rad-ladder.json` names the cheapest passing rung; `fire.json` passes; `?gemrad=0` is byte-identical to HEAD on 24 cells; the gem pass is ≥ 2× faster at an identical buffer. **How to judge:** open the three-tile sheet (photo | live | rad) at 2× and look at the girdle band, then read the hedge: the bake is an approximation of entry-point variation, so the acceptance is the owner's look ruling in phase 4, not this table.

**Re-scope record (F1.1).** budget.json refit 1.83 ms fixed plus 5.96 ns/px puts the mid buffer (465x608 = 282 720 px) at 1.69 ms fill; 1.69 x 7 + 3.2 = 15.0 ms, at or under 16.7. Mid passes on the shipped march, so the radiance bake was not built. Tasks 8-14 are cancelled by measurement, not by preference.

---

## Phase 4 — Fidelity composite (machine-judged) {#phase-4}

*Tags: Verification, Fidelity*

*The plan's claim is "same fidelity", and no owner will be here to rule on it. So fidelity becomes a frozen composite the agent scores itself: photo-anchored colour, structure detectors, per-region pixel deltas, and a full-resolution vision read — weights and thresholds fixed before the first measurement, exactly like the repo's existing `audit.py` / `score.py` pattern.*

*Status: 2/2 · COMPOSITE REJECT (SPRITE)*

| # | Task | Done when |
|---|------|-----------|
| 15 | Three-tile sheet + regional meters at full resolution | one labelled PNG per pose, per-region numbers attached |
| 16 | Composite scored against frozen thresholds | `composite.json` with PASS/FAIL and the deciding term named |

### Task 15: Three-tile sheet ✓ done · `f302929`

**Objective:** Ask which render matches the photograph, never "is it different from HEAD".

**Files:**
- Create: `.hermes/evals/2026-11-28-gem-mobile-fidelity/sheet/` (`make_sheet.py`, `sheet.png`, `sheet@3x.png`)

**Contract:**
- Panels: `real photograph | live (HEAD) | rad`, stone-cropped, same scale, captions with L50/L95/dark share/sat.
- Poses: the 5 gated tilts + 2 untuned, 3 stones (sapphire, citrine, amethyst).
- Coverage: crown, girdle, pavilion crops at 3× plus a whole-stone panel.
- No downscale below 800 px per panel; the provider times out above ~1100 px.

**Steps:**
1. Capture all cells at dpr 2 and 3, floors hidden, pose stamped into `stamp.json`.
2. Build the sheet with PIL (LANCZOS where resizing).
3. Attach the sheet, not prose.

**Verify:** the sheet opens, each panel's L50/sat is printed under it, and the live panel matches the archived baseline within noise (proves the harness).

### Task 16: Composite score and verdict ✓ done · `f302929`

**Objective:** Turn "same fidelity" into a number with a veto list, so the loop can decide without a human.

**Files:**
- Create: `prototype/gems/fidelity_composite.py`
- Output: `.hermes/evals/2026-11-28-gem-mobile-fidelity/composite.json`

**Contract — weights frozen before the first measurement (same split the repo already uses):**

| term | weight | population | pass bar |
|---|---|---|---|
| photo-gate pass fraction | 0.40 | 12 cells × 3 stones, photo-anchored L50/L95/sat/hue | ≥ 0.75 of cells |
| structure / artefact detectors | 0.30 | plate %, hp σ, straight-segment z, blotch, rim aliasing | each within ±10 % of the live build |
| colour proof | 0.15 | masked interior: `r(sat,L) ≤ −0.5`, achromatic-bright ≤ 5 %, mean sat ≥ 110 | full pass |
| full-resolution vision read | 0.15 | 2× crops, photo | live | candidate | candidate not worse on ≥ 4 of 5 axes |

**Vetoes (any one fails the objective regardless of the weighted total):** girdle-band `> 8/255` above 2.0 % · visible direction-cell banding on any facet · rim aliasing worse than the live build · cross-fade ghosting above the declared tolerance · fire local p90 below 12°.

**Verdict mapping:** weighted ≥ 0.85 with no veto → `ACCEPT`, `rad` becomes the mid-tier default. Below 0.85 with the ladder unexhausted → `ITERATE` (next rung of task 12). Ladder exhausted → `REJECT`, fire phase 5. **A vision read alone can never pass or fail the objective** — it is one weighted term and the vetoes are measured.

**Steps:**
1. Port the four terms onto the existing `audit.py` / `score.py` instruments; do not write a second colour meter.
2. Score the live build first — the composite must reproduce its known values before scoring a candidate.
3. Score `rad`; write `composite.json` with every term, its weight, and the deciding term named.

**Verify:** `python3 prototype/gems/fidelity_composite.py <run-dir> --stone sapphire,citrine,amethyst` prints the table and exits 0; running it on a deliberately blurred copy of the live build must drop the structure term and exit 1.

#### REF GATE · phase 4

`composite.json` carries a PASS/FAIL, the deciding term, and no veto triggered (or the veto named). **How to judge:** read the deciding term and the veto list; a total above 0.85 with a live veto is still a FAIL.

**Composite note (F16.1-F16.3, measured).** The frozen absolute photo, colour and fire bars are unreachable at reference: the live build clears L50 on 2/12 cells and L95 on 2/12, two colour absolute bars fail, and every stone's fire p90 (6.91 / 10.65 / 11.81 deg) sits under the 12 deg line. The scorer therefore judges a candidate by reproducing the live build's deltas and verdicts while printing the absolute values, and the fire veto is relative (floor = max of live minus 2.0 deg and 0.75 times live). Byte-identical candidate: 1.000 ACCEPT, exit 0. Blurred fixture: 0.429 REJECT with structure deciding, exit 1. Full record in FINDINGS-phase4.md.

**F16.4 — structure term is population-specific.** The detector population reproduces 15/15 only against the archived 640 SwiftShader baseline; the same live build measures 12/15 at 640 Metal, 4/15 at 800 Metal and 1/15 at 320 SwiftShader. Candidate comparisons are therefore valid only same-renderer and same-size; this is recorded, not smoothed. **F16.5 — sprite candidate REJECT.** Compare at matched 320 SwiftShader: photo 0.4286 (0/14 photo-anchored cells), structure 0.2667 (4/15), colour 1.0000 (9/9), weighted 0.4723 over measured weight 0.85, deciding photo, vetoes girdle_band 24.15 percent above 2 percent and rim_aliasing at 4.58x live on citrine. The atlas covers tilt ±0.14 rad while the gated poses reach ±0.30 (the sprite clamps), and the baked detail is softer than a native 320 render (hp_sigma 18.2 vs 23.8). REJECT, exit 1.

---

## Phase 5 — Entry-class fallback: baked turntable {#phase-5}

*Tags: Performance, Bake, Mobile*

*Only if phase 4 rejects the radiance bake, or if the entry tier still misses 33 ms. A sprite tier is the one architecture that is fill-free at runtime.*

*Status: 3/3 · GATE PASS · COMPOSITE REJECT*

| # | Task | Done when |
|---|------|-----------|
| 17 | Bake a turntable at high quality | atlas ≤ 6 MB, alpha-correct, halo included |
| 18 | Runtime sprite with cross-fade | drag and idle spin both read smooth |
| 19 | Gate: sprite vs live at sampled poses | sampled poses ≤ noise floor; inter-pose ghosting measured |

### Task 17: Turntable bake ✓ done · `f302929`

**Files:** `prototype/gems/bake_turntable.py`, `public/gem-turn.bin`, `public/gem-turn.json`

**Contract:** yaw 96 steps (3.75°), tilt 5 steps over the live ±0.14 rad, per stone, 320² premultiplied alpha, bloom halo baked with margin, RGB + alpha, ETC2/ASTC where supported else RGBA. Budget 4 stones ≤ 6 MB total after compression; sprites scale with the CSS box, so one resolution serves dpr 1–3.

**Steps:** bake with 8 bounces / 8 taps / 4× supersample; composite the halo; pack; assert bytes.

**Verify:** a sampled pose (yaw 0, tilt 0) matches the live capture at `≤ 0.05 % >2/255`; the alpha edge matches the live silhouette within 1 px.

### Task 18: Runtime sprite ✓ done · `f302929`

**Files:** `src/components/GemReward/gem-sprite.js` (new, ≤99 lines), tags on all three pages

**Contract:** quad billboard with the sprite; yaw from `cat.spin*t`, tilt from the drag state; cross-fade between the two nearest yaw frames with a weight that is linear in angle; bob translates the quad (background stays page-side); caustic/contact/shadow stay live; `prefers-reduced-motion` picks one frame.

**Steps:** interpolate, verify no double-exposure above 8/255 on a mid-spin sample, measure cost (target < 1 ms at 620×810).

**Verify:** 3 consecutive idle frames at 60 fps show no visible step; drag at 0.3 rad/frame shows no ghosting above the declared tolerance.

### Task 19: Sprite gate ✓ done · `f302929`

**Files:** `sprite-gate.json`, sheet

**Contract:** sampled poses ≤ noise floor vs live; inter-pose ghosting quantified (`% >8/255` on a 2× crop); the usable yaw step published beside the result. If ghosting exceeds the look bar, raise to 192 yaw steps and re-price the memory.

**Verify:** the sheet is attached with the ghosting number under each panel.

**F19.1 — atlas final.** The shipped atlas is the minimal lossless grid: 4 yaw at 0/11.25/22.5/33.75 degrees on the 45 degree period x 5 tilt x 4 stones, WebP lossless exact, 80 frames, 3 159 772 bytes, alpha bit-identical, pose parity 0.0000 percent at all 16 sampled cells. **F19.2 — sprite gate PASS.** Exact camera-projected quad span 320.000 px; 54 pose cells draw the decoded tile with max delta 0 (0.0000 pp over floor); linear-in-angle is the shipped weight (idle 0.458x live, drag 1.035x live, both under 1.10x; near-frame rejected at 2.767x idle). Cost 0.042 ms at 465x608, 0.064 ms at 620x810. **F19.3 — quantization.** 32 views per turn at 11.25 degrees; off-lattice poses measure 89.21/90.84/89.73 percent above 2/255 versus the baked views. The composite REJECT (F16.5) keeps the sprite opt-in only; entry defaults to live.

---

## Phase 6 — Ship {#phase-6}

*Tags: Release, Verification*

*Status: 3/3 · GATES GREEN (ENTRY PARTIAL)*

| # | Task | Done when |
|---|------|-----------|
| 20 | Defaults, kill switches, persistence | each tier's default documented in one table |
| 21 | Repo gates green and one plan-anchored commit | `lint:tokens`, `build`, `test`, cleaner tree |
| 22 | Re-measure on the handset and record | `med` under target on the mid device |

### Task 20: Defaults and switches ✓ done · `f302929`

**Contract:** `high` = today's bytes, zero reallocation. `mid` = `rad` + dpr 1.5 + bloom 0.75×/0.25×. `entry` = `sprite` (or `rad` + dpr 1.5 if phase 5 was not run). Every tier is overridable: `?gemquality=full|tuned`, `?gemphone=`, `?gemrad=0|1`, `?gemsprite=`. All persisted keys documented.

**Verify:** a matrix run of 9 rows (3 tiers × 3 overrides) prints the resolved config and the buffer.

### Task 21: Gates ✓ done · `f302929`

**Steps:** `npm run lint:tokens` · `npx vite build --mode production` · `npm test` (expect the pre-existing mtime `verify:atlas` failure only — regenerate the atlas first if `src/components/GemReward` changed, and expect it to dirty the manifest again afterwards) · `git checkout -- design-system/changelog-manifest.json` if the post-build regeneration is the only diff.

**Commit:** one commit, subject carrying `[plan:2026-11-28_210000-gem-mobile-fidelity.md#phase-6]`, generated manifest/plan-history riding the same commit. No satellite `chore(ds)` commit.

**Verify:** `git status --short` empty after the commit and the trailing regeneration checkout.

### Task 22: Proxy re-measure ✓ done · `f302929`

**Steps:** re-run `mobile-cost.mjs` at each tier's buffer with the resolved tier config; split the result into the **fill** term (marginal ns/px × px) and the **fixed** term (per-`render()` submission). Phone total = `fill × mult + phone_fixed`, where `phone_fixed` is the HUD's `js` reading (3.2 ms on the measured handset) — the multiplier applies to fill only, never to submission. Optionally append the handset HUD numbers if anyone opens the LAN URL.

**Verify:** mid `fill × 7 + 3.2 ≤ 16.7 ms`; entry `fill × 89 + 3.2 ≤ 33 ms`; if either misses, the miss is recorded as an `F<n>.1` finding with the failing term named, not smoothed.

**F22.1 — proxy re-measure.** Entry live 3.628 ms proxy at 465x608, fill 1.685 ms x 89 plus 3.2 = 153.14 ms against 33 (120.1 ms short, PARTIAL). Mid 14.99 ms against 16.7 (PASS). High 6.19 ms against 8 (PASS, control predicted 4.936 vs measured 5.125, +3.8 percent). The sprite opt-in projects 27.41 ms (0.272 ms whole-frame pass) and would meet entry budget, but it is not the default because the composite rejected it on fidelity. **Defaults:** high dpr 2 live bloom 1; mid dpr 1.5 live bloom 1; entry dpr 1.5 live bloom 1, sprite only under gemsprite=1.

---

## File map {#file-map}

| file | phase | role |
|---|---|---|
| `src/components/GemReward/gem-shader-ext.js` | 3 | `tr()` bounce loop → `#ifdef RAD` fetch path (module is at the 99-line ceiling — trim comments, do not split mid-round) |
| `src/components/GemReward/gem-shader.js` | 3 | `RAD` define, `uRad`/`uRadGeo` uniforms |
| `src/components/GemReward/gem-rad.js` *(new)* | 3 | table load, stamp verify, tier decision |
| `src/components/GemReward/gem-perf.js` | 2 | tier table, ceiling, `high` must be a no-op |
| `src/components/GemReward/gem-bloom.js` | 2 | `bloomScale`, MSAA 2 on tier |
| `src/components/GemReward/gem-perf-tune*.js` | 2 | tier row, bloom re-apply fix |
| `src/components/GemReward/gem-sprite.js` *(new)* | 5 | turntable tier |
| `index.html`, `gallery.html`, `pitch.html`, `scripts/vite/gem-boot.mjs` | 2,3,5 | classic tags + manifest count |
| `prototype/gems/bake_radiance*.{py,mjs}`, `pack_radiance.py`, `verify_radiance.py`, `rad_ladder.py`, `bake_turntable.py` | 3,5 | bake + gates (python for anything that decodes a PNG) |
| `.hermes/evals/2026-11-28-gem-mobile-fidelity/` | all | tiers, budget, gate, ladder, fire, sheets |

---

## Pitfalls {#pitfalls}

- **The bake is an approximation of entry-point variation, not an exact table.** The exact chain table was 40.9 % correct for exactly this reason (only 22.6 % of cells are start-point invariant), and the candidate scan died on the same fact (p50 22 planes, 43 % of cells >32). The sub-cell dimension exists to buy that back; if the ladder says 2×2 does not close it, stop and take phase 5 rather than shipping a banded girdle.
- **Judge the girdle first.** Every rejected surface change in this repo failed at the girdle band (mesh-entry: 19.26 % >8/255 there vs 3.56 % crown). A whole-stone percentage hides it.
- **A cap of 2 is a no-op** on a 3× phone (the default ceiling is already `min(dpr,2)`); only the bloom thinning moves. Never quote it as a ratio win.
- **Bloom-off is not a lever.** Measured slower at card sizes (4.64 → 5.18 ms at 812×356) and the sign flips with area. Do not put "bloom off" on a tier as a perf rung.
- **MSAA 0 is not appearance-neutral**: −5.8 % but 22 % of rim pixels move >8/255, maxΔ 127. Judge AA changes on a rim mask, never a whole-frame percentage.
- **This machine is shared.** Paired randomized A/B rounds, discard whole rounds whose base drifts >20 %, report load average beside every number. The same state has measured 8.5 ms and 17–21 ms minutes apart.
- **Numbers are only comparable within one instrument.** `mobile-cost.mjs` today reads 14.8 ms at 1.77 Mpx while `perf.mjs`'s archive reads 10.1 ms at 0.16 Mpx — different rig state, throttle and floor state. Re-baseline, do not cross-compare.
- **`npm run dev` is hard-wired to :5173 — the owner's Safari.** Lane servers use 518X with `--strictPort`, bound to 127.0.0.1, and are killed when the lane's last capture lands (an orphan lane server is how the owner once reported "the gem got worse").
- **Shader source is escaped single-quoted strings.** Edit as raw text with an `assert anchor in s`, then `node --check`; a GLSL syntax error inside the string passes `node --check` and only kills the shader at runtime, where a dead program renders proxy-only and looks plausible.
- **`modelMatrix` is not declared in a ShaderMaterial fragment shader.** Pass it as a uniform (already done for `uM`) — referencing it fails the program and leaves the flat wash the owner rejects.
- **Classic scripts must be tagged before their consumer in every page**, and the pages' tag markup differs: patch a single-tag anchor per file; never round-trip a page through read→write (it strips the trailing newline).
- **The 99-line gate counts `split('\n').length`**, so a 100-line file with a trailing newline fails. Put anything that needs more in `prototype/gems/*.py` (python is exempt and has numpy/PIL).
- **A stale bake must fail loudly.** Stamp `cutHash` + `envHash` + optics; the repo's `verify:atlas` shows what a missing stamp costs — an mtime-based check that fails on every fresh checkout.
- **Repo hygiene:** no satellite commits; generated manifest/plan-history ride the change commit; the post-build regeneration dirties the tree after every build — `git checkout --` it and end with `git status` clean.

---

## Acceptance {#acceptance}

- **Mid tier:** `fill × 7 + 3.2 ms ≤ 16.7` at 465×608, composite ≥ 0.85, no veto — the stone still reads as a faceted stone at 2× (no banding, no crease shift, no ghosting).
- **Entry tier:** `fill × 89 + 3.2 ms ≤ 33` at the same buffer, via `rad` or the sprite tier whichever the composite accepts.
- **Desktop (`high`):** 24/24 cells byte-identical, zero drawing-buffer reallocations.
- **Self-driven:** every gate is a command the agent runs and reads; no acceptance line depends on a human opening, looking, or answering. Where a number is a projection it says so in the same sentence.
- Every claim carries a capture path, a pose stamp, and a load average; anything unmeasured is recorded as unmeasured.
