# Findings — gem-mobile-fidelity

Phase 1 (measure the real target) closed 3/3, gate green. These five findings are the
measured record; the plan carries the same text under its phase-1 REF GATE.

- **F1.1 — re-scope.** budget.json refit: gem fixed 1.83 ms plus 5.96 ns/px (R2 1.000). At the mid buffer 465x608 = 282 720 px the fill is 1.69 ms; 1.69 x 7 + 3.2 = 15.0 ms, at or under 16.7. Mid passes on the current build, so phase 3 is re-scoped to entry only and phase 5 leads. Tasks 8-14 are deferred pending the sprite verdict, not cancelled.
- **F1.2 — timer labels collapse.** On ANGLE/Metal the gemtimer=1 gem, bloom and comp labels all report the whole frame (within 1 percent of each other at all three buffers). budget.json prices bloom from the blur-resolution delta (0.5x vs 0.02x), not from labels. Bloom plus comp measure 0.1-0.3 ms at 1.77 Mpx (about 2 percent), not 33 percent; bloom-off is not faster, matching the plan's own pitfall.
- **F1.3 — gate CLI.** gate.mjs has no --gate flag; the frozen gate is scored by scratch/gemrad-r1/gate/score.mjs, which imports gate.mjs's decode and pngDiff and reads every threshold from gate.json. Identical pair: 0.0003 percent above 2/255, max delta 3, exit 0 (one named capture-noise row). Falsification of plus 0.10 rad: 95.90 percent changed, exit 1.
- **F1.4 — perf model is sensitive.** The plan fit 6.85 ns/px puts mid at 16.76 ms (fail by 0.056); this round's refit 5.82 ns/px puts it at 14.72 (pass). gate.json keeps the plan fit as primary; the re-scope uses the ledger fit and both are recorded.
- **F1.5 — tiers rounding.** mid proxy_budget_ms = 16.7/7 = 2.3857, 0.60 percent under the plan's literal 'at least 2.4' (2.4 x 7 = 16.8). Recorded in tiers.json, not adjusted.

## Evidence

All paths under `.hermes/evals/2026-11-28-gem-mobile-fidelity/`:

- `tiers.json` — three tiers, buffer, target_ms, mult, derived proxy_budget_ms (F1.5).
- `proxy-protocol.md` — the agent-run proxy gate that replaces the handset run.
- `budget.json` — per-pass ledger, three buffers × bloom on/off, two-size slope (F1.1, F1.2).
- `gate.json` — frozen threshold set, both fits recorded (F1.3, F1.4).
- `captures/` — base-a, base-b, base-c, diag-c, perceptual, fals-p010.
- `captures/capture-r1.json` — capture notes for this round.

## Phase 2

Phase 2 (tier policy) closed 4/4 with one recorded miss. Same text as the plan's phase-2 REF GATE.

- **F2.1 — bloom thinning rejected.** The rim gate (at most 0.05 percent of rim pixels above 2/255 against the desktop halo) fails for every tiered chain: A at 0.75 of buffer = 32.95 percent (max delta 41), A at 0.5 = 38.09 percent (max 42), and MSAA 2 alone = 10.85 percent (max 19). Bloom plus comp measures 0.1-0.3 ms of a 12.4 ms frame (about 2 percent), so thinning buys no resolvable time. gem-bloom.js is restored byte-identical to HEAD (blob 18b64b4); tiers.json records the rejected scales and ships bloom_scale 1 and msaa 4 on every tier.
- **F2.2 — line budgets.** gem-perf.js (140 lines) and gem-perf-hud.js (102) exceeded the 100-line gate; classification moved to the new gem-perf-ext.js (39 lines) tagged before gem-perf.js on gallery, pitch and the index manifest (32 to 33 sources). gem-perf.js is 100 lines, gem-perf-hud.js 100; lint:tokens exits 0 with 0 over-limit.
- **F2.3 — browser verify.** 6/6 checks pass in two full runs: high tier zero boot-path drawing-buffer calls, mid spoof ratio 1.5 (414x181 real rig), stored bloomOn 0 survives reload in 3/3 runs, tune header 325/325 px at 390 px with no clipping, pitch boots with all five scripts 200 and zero console errors, high bloom targets A 1.00x samples 4 and B 0.50x gain 1 identical to HEAD.

## Phase 4

Full record in `FINDINGS-phase4.md`; the composite judges a candidate against the live build's own deltas (the frozen absolute bars are unreachable at reference), and the byte-identical candidate scores 1.000 ACCEPT with exit 0 while the blurred fixture scores 0.429 REJECT with exit 1, structure deciding.

## Phase 5-6

Phase 5 (entry-class sprite) closed 3/3 with the sprite gate PASS and the composite REJECT; phase 6 (ship) closed 3/3 on the gates with the entry tier PARTIAL. Same text as the plan's phase-5 and phase-6 records.

- **F19.1 — atlas final.** The shipped atlas is the minimal lossless grid: 4 yaw at 0/11.25/22.5/33.75 degrees on the 45 degree period x 5 tilt x 4 stones, WebP lossless exact, 80 frames, 3 159 772 bytes, alpha bit-identical, pose parity 0.0000 percent at all 16 sampled cells.
- **F19.2 — sprite gate PASS.** Exact camera-projected quad span 320.000 px; 54 pose cells draw the decoded tile with max delta 0 (0.0000 pp over floor); linear-in-angle is the shipped weight (idle 0.458x live, drag 1.035x live, both under 1.10x; near-frame rejected at 2.767x idle). Cost 0.042 ms at 465x608, 0.064 ms at 620x810.
- **F19.3 — quantization.** 32 views per turn at 11.25 degrees; off-lattice poses measure 89.21/90.84/89.73 percent above 2/255 versus the baked views. The composite REJECT (F16.5) keeps the sprite opt-in only; entry defaults to live.
- **F22.1 — proxy re-measure.** Entry live 3.628 ms proxy at 465x608, fill 1.685 ms x 89 plus 3.2 = 153.14 ms against 33 (120.1 ms short, PARTIAL). Mid 14.99 ms against 16.7 (PASS). High 6.19 ms against 8 (PASS, control predicted 4.936 vs measured 5.125, +3.8 percent). The sprite opt-in projects 27.41 ms (0.272 ms whole-frame pass) and would meet entry budget, but it is not the default because the composite rejected it on fidelity.
- **Defaults.** high dpr 2 live bloom 1; mid dpr 1.5 live bloom 1; entry dpr 1.5 live bloom 1, sprite only under gemsprite=1. Entry is PARTIAL: the live path is 153.14 ms against the 33 ms target.
