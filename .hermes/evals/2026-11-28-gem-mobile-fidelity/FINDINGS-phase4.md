# Phase 4 findings — the frozen bars reject a byte-identical candidate (Task 16)

**Measured:** 2026-11-28, head `d19a60a`, captures `captures/base-a` (live reference) and
`captures/base-b` (the same build, captured twice), 24 cells, 640×640, stones
sapphire / citrine / amethyst. Every number below is printed by
`prototype/gems/fidelity_composite.py` and stored in `composite.json`
(`terms`, `reference_values`, `fire`, `findings`).

The defect: with the metric written down by Task 16 *as absolute bars*, a
candidate that is byte-identical to the live build scores photo **0.00 / 0.40**
and trips the fire veto. A gate that fails its own reference is measuring the
build's known standing, not the candidate. Three findings, one resolution.

---

## F16.1 — the photo-anchored absolute bars are unreachable at reference

| axis | live cells clearing the photo gate | frozen band (`photo.gates`) |
|---|---|---|
| L50 | 2/12 | ±15 levels |
| L95 | 2/12 | ±25 levels |
| sat | 12/12 | ±30 |
| hue | 12/12 | ±12 deg |

**0/12 cells clear all four gates**, so the frozen `≥ 0.75 of cells` bar is
unreachable: the maximum any faithful candidate can score is 0. The misses are
brightness only — L50 runs 24–64 levels high on 10/12 cells (e.g.
`card-citrine-xn030` +61.5, `ceremony-citrine-xn030` +63.6) and L95 sits at
215–255 against 171–180 targets (`card-citrine-x030` +83.2). Sat and hue pass
everywhere, so the stone is the right colour at the wrong light level — a
photograph-versus-render exposure gap, not a defect the bake can close.

## F16.2 — three absolute colour bars fail on the live build

Masked interior, `audit-thresholds` colour recipe (bars in parentheses):

| stone | r(sat,L) (≤ −0.5) | achro-bright % (≤ 5) | mean sat (≥ 110) | fails |
|---|---|---|---|---|
| sapphire | −0.729 ✓ | **5.93 ✗** | 169.7 ✓ | achro +0.93 pp |
| citrine | −0.516 ✓ | 4.92 ✓ | 204.1 ✓ | — |
| amethyst | −0.599 ✓ | **10.72 ✗** | **79.0 ✗** | achro +5.72 pp, sat −31.0 |

Three of nine checks fail at reference. Applied literally the colour term
contributes 2/3 of its 0.15 for a perfect candidate.

## F16.3 — the absolute fire veto fires on the live build

`score.py` criterion-3 local hue deviation, 9×9 circular mean, p90 in degrees
(veto line 12°):

| stone | live p90 | line | margin |
|---|---|---|---|
| sapphire | 6.91 | 12.0 | −5.09 |
| citrine | 10.65 | 12.0 | −1.35 |
| amethyst | 11.81 | 12.0 | −0.19 |

Every stone is under the line, so a byte-identical candidate is vetoed. The
12° line is **not attainable on this population** — it is a property of the
render (saturated highlights compress the local hue spread), not of a candidate.

---

## Resolution — judge reproduction of the live build, keep printing the absolutes

Changed in `prototype/gems/fidelity_composite.py`:

1. **Flags.** `--run` and `--reference` are explicit; the positional single-arg
   form and the `--live` alias still work. `auto` mode keeps identity detection
   by manifest sha for the single-arg form, and treats an explicit
   `--run`/`--reference` pair as a comparison (that is the byte-identical
   self-test). Identity mode additionally prints a note when the two shas match.
2. **Photo term → reproduction.** A cell×axis check passes when
   |candidate delta from the photo anchor − live delta on the same axis| is
   inside the noise band: L50 ≤ 2 levels, L95 ≤ 2, sat ≤ 1, hue ≤ 1 deg. A cell
   is reproduced when all four axes are. The term value is the fraction of the
   48 cell×axis checks (scored per axis rather than per cell because at cell
   granularity one saturated axis sinks the whole cell and the 0.40-weight term
   becomes near-binary; both counts are printed — 12/12 cells, 48/48 axes at
   identity). Every candidate delta, every live delta and the residual are
   printed per cell, with the candidate's and the live build's absolute cell
   verdicts beside them.
3. **Colour term → reproduction**, same tolerances the identity run already
   used (pearson ±0.05, achro ±0.5 pp, mean sat ±5). The absolute bars
   (`r(sat,L) ≤ −0.5`, achro ≤ 5 %, mean sat ≥ 110) remain measured and printed
   for candidate and live with their pass/fail (F16.2).
4. **Fire veto → relative.** Veto when candidate p90 < live p90 − 2.0° **or**
   < 0.75 × live p90 (equivalently < max(live − 2.0, 0.75 × live), printed as the
   floor). The absolute 12° line is printed on every fire row and marked
   unattainable at reference (F16.3). All other vetoes stay absolute: girdle
   band > 8/255 over > 2.0 % of band pixels, direction banding, rim aliasing
   > 1.10× live, cross-fade ghosting.
5. **Weights and mapping unchanged:** photo 0.40, structure 0.30, colour 0.15,
   vision 0.15; vision stays NOT CAPTURED and excluded from the measured weight
   (coverage 0.85). Weighted ≥ 0.85 with no veto → ACCEPT; below → ITERATE
   (ladder open) / REJECT (ladder exhausted); any veto → REJECT.

### Self-test — identity accepted, degraded build still rejected

| # | command | exit | verdict |
|---|---|---|---|
| 1 | `fidelity_composite.py --run captures/base-b --reference captures/base-a` | 0 | `ACCEPT`, weighted 1.000, no veto — photo 12/12 cells (48/48 axes), structure 15/15, colour 9/9 |
| 2 | `fidelity_composite.py --run blur-r2 --reference captures/base-a` (GaussianBlur r2 fixture) | 1 | `REJECT (veto)`, weighted 0.429, deciding term **structure** (2/15 detectors; photo 25/48 axes, colour 7/9; girdle 63.6 % of band > 8/255, fire p90 2.56/3.48/3.79 vs live 6.91/10.65/11.81) |
| 3 | `fidelity_composite.py captures/base-b` (single-arg, auto identity) | 0 | `ACCEPT (identity)`, weighted 1.000 |

So the gate no longer punishes a faithful candidate and still bites on a
degraded one: the blurred fixture loses structure first (hp σ −82 %,
seg_z −2.7…−3.5 z, blotch −98 %), which is exactly the term the damage belongs
to.
