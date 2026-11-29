#!/usr/bin/env python3
"""fidelity_composite.py — Task 16 composite score and verdict (phase 4).

    python3 prototype/gems/fidelity_composite.py <run-dir> --stone sapphire,citrine,amethyst

Fidelity becomes one number with a veto list, so the loop can decide without a
human. The four terms and their weights are frozen *before* the first
measurement (plan Task 16, same 0.40 / 0.30 / 0.15 / 0.15 split audit.py has
used since round 10):

    photo-gate pass fraction   0.40   photo-anchored L50/L95/sat/hue,  bar >= 0.75 of cells
    structure / artefact       0.30   plate %, hp sigma, straight-segment z,
                                      blotch, rim aliasing — each within +-10 % of live
    colour proof               0.15   r(sat,L) <= -0.5, achro-bright <= 5 %, mean sat >= 110
    full-res vision read       0.15   2x crops, candidate not worse on >= 4 of 5 axes

This file is a *port*, not a second colour meter. Every measurement comes from
the repo's own instruments, imported as modules:

    audit.py   photo_row / photo gates (the photo-anchored population), stone_mask
               and the structure recipe primitives (lab_l8, box, tensor, gradmag,
               nms, support_blocks, count_segments, shuffle_blocks, jaggedness,
               largest, disk) and the colour recipe (sat255, erosion, pearson).
    score.py   hue_deg / luma / highpass — the fire population (local hue
               deviation against a 9x9 circular mean, exactly criterion 3).
    audit-thresholds.json   every recipe number and every gate. Nothing numeric
               about the measurement lives in this file; only the Task-16
               contract constants (weights, bars, veto lines) below.

Both modes score *reproduction of the live build*, because the frozen absolute
bars are unreachable at reference on this population and are therefore not a
candidate signal (F16.1/F16.2/F16.3, .hermes/evals/.../FINDINGS-phase4.md):

  photo      per cell x axis: |candidate delta from the photo anchor - live
             delta on the same axis| <= band (L50/L95 2 levels, sat 1 level,
             hue 1 degree). A cell is reproduced when all four axes are.
             Absolute cell verdicts are still measured and printed for both
             sides; the 0.75-of-cells absolute bar is recorded, not applied.
  colour     reproduced masked-interior values (pearson +-0.05, achro +-0.5
             pp, mean sat +-5). The absolute bars (r(sat,L) <= -0.5, achro
             <= 5 %, mean sat >= 110) are printed with their pass/fail as
             measured, and are not scored.
  structure  each detector within +-10 % of the live build (unchanged).
  fire veto  relative: veto when the candidate p90 < live p90 - 2.0 deg OR
             < 0.75 x live p90. The absolute 12 deg line is printed and is
             *not applied*, because every stone on this population sits under
             it at reference (max 11.8 deg, F16.3).

  identity  the run dir is a capture of the *live* build (same sha, auto-
            detected for the single-argument form). Same reproduction measure,
            stricter verdict: every measured term must be a perfect
            reproduction; the label is ACCEPT (identity).
  compare   a candidate build named with --run against the live reference
            named with --reference (or the positional form). An explicit pair
            is always a comparison, even when both manifests carry the same
            build sha - that is the byte-identical self-test.

VETOES (compare mode; a reference run has no candidate to guard):
  girdle band > 8/255 over > 2.0 % of the band; visible direction-cell banding
  on any facet; rim aliasing worse than live (> 10 %); cross-fade ghosting
  above tolerance; fire local p90 below the live-relative floor. All stay
  absolute except the fire line, which is relative for the reason above. Two
  of the five need captures that do not exist yet and report NOT CAPTURED.

VERDICT  weighted >= 0.85 and no veto -> ACCEPT; < 0.85 with the ladder open ->
ITERATE; ladder exhausted or a veto -> REJECT. A vision read alone can never
pass or fail: it is 0.15 of the weight, it is excluded when absent (coverage is
printed), and it can never clear a veto.

Exit 0 only on ACCEPT / ACCEPT(identity); 1 on ITERATE / REJECT / identity
failure; 2 on a harness error (missing directory, unreadable manifest).
"""

from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import math
import os
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
EVALS = os.path.join(REPO, ".hermes", "evals", "2026-11-28-gem-mobile-fidelity")
DEFAULT_LIVE = os.path.join(EVALS, "captures", "base-a")
DEFAULT_OUT = os.path.join(EVALS, "composite.json")
DEFAULT_THRESHOLDS = os.path.join(HERE, "audit-thresholds.json")
NOT_CAPTURED = "NOT CAPTURED"

# --------------------------------------------------------------------------- #
# Task-16 contract constants — frozen before the first measurement
# --------------------------------------------------------------------------- #

WEIGHTS: Dict[str, float] = {"photo": 0.40, "structure": 0.30, "colour": 0.15, "vision": 0.15}
PHOTO_BAR = 0.75              # >= 0.75 of the population
PHOTO_GATES = ("L50", "L95", "sat", "hue")   # the contract names these four
# reproduction bands: measurement noise on the delta-from-anchor, not a gate.
# The absolute photo anchors are unreachable at reference (F16.1), so the photo
# term measures whether the candidate moves the same way the live build does.
PHOTO_REPRO_BANDS = {"L50": 2.0, "L95": 2.0, "sat": 1.0, "hue": 1.0}
STRUCT_TOL = 0.10             # each detector within +-10 % of the live build
COLOUR_BARS = {"pearson_max": -0.5, "achro_max_pct": 5.0, "mean_sat_min": 110.0}
VISION_MIN_AXES = 4           # of 5
ACCEPT_AT = 0.85
VETO_GIRDLE_DELTA = 8.0       # /255
VETO_GIRDLE_PCT = 2.0         # percent of the girdle band
VETO_RIM_FACTOR = 1.10        # rim aliasing worse than live
VETO_FIRE_P90 = 12.0          # degrees — printed, NOT applied: unattainable at reference (F16.3)
VETO_FIRE_DROP_DEG = 2.0      # applied: candidate p90 below live p90 - 2 deg
VETO_FIRE_RATIO = 0.75        # applied: candidate p90 below 0.75 x live p90
# colour reproduction tolerances: measurement noise, not gates
COLOUR_REPRO = {"pearson_sat_L": 0.05, "achro_pct": 0.5, "mean_sat": 5.0}

DETECTORS = ("plate_pct", "hp_sigma", "seg_z", "blotch_pct", "rim_alias_px")
DETECTOR_UNIT = {"plate_pct": "%", "hp_sigma": "L*", "seg_z": "z", "blotch_pct": "%", "rim_alias_px": "px"}


# --------------------------------------------------------------------------- #
# instruments — audit.py and score.py, loaded as modules (never re-implemented)
# --------------------------------------------------------------------------- #

def _load(name: str, path: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


A = _load("gem_audit", os.path.join(HERE, "audit.py"))
S = _load("gem_score", os.path.join(HERE, "score.py"))


def load_thresholds(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def read_rgb(path: str) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)


def read_mask(path: str) -> Optional[np.ndarray]:
    if not path or not os.path.isfile(path):
        return None
    m = np.asarray(Image.open(path).convert("L"))
    return m > 127


# --------------------------------------------------------------------------- #
# population — the capture manifest is the population, never a glob guess
# --------------------------------------------------------------------------- #

def load_cells(run_dir: str, T: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Cells of one capture run: manifest captures, else PNGs beside a manifest."""
    notes: List[str] = []
    man_p = os.path.join(run_dir, "manifest.json")
    cells: List[Dict[str, Any]] = []
    if os.path.isfile(man_p):
        try:
            with open(man_p, "r", encoding="utf-8") as fh:
                man = json.load(fh)
        except Exception as exc:  # noqa: BLE001
            return [], [f"manifest.json unreadable ({type(exc).__name__})"]
        for c in man.get("captures", []):
            png = c.get("png") or f"{c.get('id')}.png"
            p = png if os.path.isabs(png) else os.path.join(run_dir, png)
            mask = c.get("mask_png")
            mp = (mask if os.path.isabs(mask) else os.path.join(run_dir, mask)) if mask else None
            cells.append({
                "id": c.get("id") or os.path.basename(p)[:-4],
                "stone": (c.get("stone") or "").lower(),
                "surface": c.get("surface") or "",
                "tilt": float(c.get("tilt") or 0.0),
                "spin": float(c.get("spin") or 0.0),
                "png": p, "mask": mp,
            })
        notes.append(f"population: {os.path.relpath(man_p, REPO)} ({len(cells)} cells)")
    if not cells:
        pngs = sorted(p for p in glob.glob(os.path.join(run_dir, "*.png"))
                      if not os.path.basename(p).endswith("-mask.png"))
        for p in pngs:
            base = os.path.basename(p)[:-4]
            parts = base.split("-")
            mp = os.path.join(run_dir, base + "-mask.png")
            cells.append({"id": base, "stone": parts[1] if len(parts) > 1 else "",
                          "surface": parts[0], "tilt": 0.0, "spin": 0.0,
                          "png": p, "mask": mp if os.path.isfile(mp) else None})
        if cells:
            notes.append(f"population: PNG fallback, {len(cells)} cells (no manifest)")
    return cells, notes


def level_cell(cells: Sequence[Dict[str, Any]], stone: str) -> Optional[Dict[str, Any]]:
    """Deterministic per-stone reference cell: card surface, |tilt| smallest, spin 0."""
    mine = [c for c in cells if c["stone"] == stone and os.path.isfile(c["png"])]
    if not mine:
        return None
    mine.sort(key=lambda c: (c["surface"] != "card", abs(c["tilt"]), abs(c["spin"]), c["id"]))
    return mine[0]


def cell_mask(cell: Dict[str, Any], img: np.ndarray, T: Dict[str, Any]) -> np.ndarray:
    """Mask of the stone: the capture's own mask PNG (pixel-oracle rule, stamped in
    the manifest), else audit.stone_mask on the cell — same recipe, named fallback."""
    m = read_mask(cell.get("mask") or "")
    if m is not None and m.shape == img.shape[:2] and m.sum() >= 20000:
        return A.largest(ndi.binary_fill_holes(m))
    return A.stone_mask(img, T["photo"]["recipe"]["numbers"])


# --------------------------------------------------------------------------- #
# term 1 — photo gate (audit.photo_row + audit-thresholds gates)
# --------------------------------------------------------------------------- #

def photo_cell(img: np.ndarray, name: str, T: Dict[str, Any], stone: str) -> Dict[str, Any]:
    pt = T["photo"]
    row = A.photo_row(img, name, pt["recipe"]["numbers"])
    tg = pt["targets"].get(stone)
    if tg is None:
        return {"id": name, "measured": row, "verdict": NOT_CAPTURED,
                "why": f"no photo target for {stone} in audit-thresholds.json"}
    g = pt["gates"]
    dhue = abs(row["hue"] - tg["hue"]) % 360.0
    dhue = min(dhue, 360.0 - dhue)
    gates = {
        "L50": abs(row["L50"] - tg["L50"]) <= g["L50"]["abs"],
        "L95": abs(row["L95"] - tg["L95"]) <= g["L95"]["abs"],
        "sat": abs(row["sat"] - tg["sat"]) <= g["sat"]["abs"],
        "hue": dhue <= g["hue"]["abs_deg"],
    }
    extra = {"achro": row["achro"] <= g["achro_max"][stone],
             "glint": g["glints_band"][stone][0] <= row["glint"] <= g["glints_band"][stone][1]}
    named = {k: gates[k] for k in PHOTO_GATES}
    return {"id": name, "measured": row,
            "delta": {"L50": round(row["L50"] - tg["L50"], 2), "L95": round(row["L95"] - tg["L95"], 2),
                      "sat": round(row["sat"] - tg["sat"], 2), "hue": round(dhue, 2)},
            "gates": named, "extra_gates": extra,
            "verdict": "PASS" if all(named.values()) else "FAIL"}


# --------------------------------------------------------------------------- #
# term 2 — structure / artefact detectors (audit.py recipe, cell population)
# --------------------------------------------------------------------------- #

def structure_cell(img: np.ndarray, mask_bool: np.ndarray, T: Dict[str, Any]) -> Dict[str, Any]:
    """The five Task-16 detectors, computed with audit.py's own primitives.

    plate %      audit recipe: fraction of interior with box7 sd < 6 and L8 in the window
    hp sigma     std of (L8 - box5 L8) over the interior — the same high-pass
                 audit uses for speckle and score.py uses for its hp field
    seg z        audit's straight-segment count vs its block-shuffle null
    blotch %     audit's speckle detector: |hp| > 12 and coherence < 0.25
    rim alias    audit.jaggedness (p90 |d2 p| of the parabolic sub-pixel edge),
                 restricted to the rim band = interior minus an erosion by 9 px
    """
    cfg = T["structure"]["recipe"]
    num = cfg["numbers"]
    m = A.largest(ndi.binary_fill_holes(mask_bool))
    interior = ndi.binary_erosion(m, A.disk(int(num["erode_radius"])))
    npx = int(interior.sum())
    if npx < 2000:
        return {"error": f"interior only {npx} px"}
    rim = interior & ~ndi.binary_erosion(interior, A.disk(9))
    Lf = A.lab_l8(img)
    sd7 = np.sqrt(np.maximum(A.box(Lf * Lf, 7) - A.box(Lf, 7) ** 2, 0.0))
    hp = Lf - A.box(Lf, 5)
    coh = A.tensor(Lf, cfg["coherence"]["sigma_pre"], cfg["coherence"]["sigma_t"])
    gx, gy, G = A.gradmag(Lf, cfg["coherence"]["sigma_pre"])
    ridge = A.nms(gx, gy, G, cfg["segments"]["grad_thr"])
    lo, hi = cfg["plate_windows"][0]
    plate = 100.0 * float(((sd7 < num["plate_sd"]) & (Lf >= lo) & (Lf <= hi) & interior).sum() / npx)
    blotch = 100.0 * float(((np.abs(hp) > num["speckle_hp"]) & (coh < num["speckle_coh"]) & interior).sum() / npx)
    sup = A.support_blocks(interior, cfg["segments"]["null_block"])
    nseg, _ = A.count_segments(ridge, interior, cfg["segments"])
    nseg_s, _ = A.count_segments(ridge, sup & interior, cfg["segments"])
    rng = np.random.default_rng(cfg["segments"]["null_seed"])
    nulls = []
    for _ in range(cfg["segments"]["null_draws"]):
        Ln = A.shuffle_blocks(Lf, sup & interior, rng, cfg["segments"]["null_block"])
        gxn, gyn, gn = A.gradmag(Ln, cfg["coherence"]["sigma_pre"])
        cn, _ = A.count_segments(A.nms(gxn, gyn, gn, cfg["segments"]["grad_thr"]), sup & interior,
                                 cfg["segments"])
        nulls.append(cn)
    nulls = np.asarray(nulls, float)
    z = float((nseg_s - nulls.mean()) / (nulls.std(ddof=1) + 1e-9))
    _, jag = A.jaggedness(ridge, G, rim if rim.sum() > 500 else interior)
    return {
        "plate_pct": round(plate, 2),
        "hp_sigma": round(float(hp[interior].std()), 3),
        "seg_z": round(z, 2),
        "blotch_pct": round(blotch, 2),
        "rim_alias_px": round(float(jag), 4) if np.isfinite(jag) else None,
        "support": {"interior_px": npx, "rim_px": int(rim.sum()), "segments": nseg,
                    "segments_supported": nseg_s, "null_mean": round(float(nulls.mean()), 2),
                    "null_sd": round(float(nulls.std(ddof=1)), 2)},
    }


# --------------------------------------------------------------------------- #
# term 3 — colour proof (audit colour recipe, Task-16 bars)
# --------------------------------------------------------------------------- #

def colour_cell(img: np.ndarray, mask_bool: np.ndarray, T: Dict[str, Any]) -> Dict[str, Any]:
    cn = T["colour"]["recipe"]["numbers"]
    m = A.largest(ndi.binary_fill_holes(mask_bool))
    mi = ndi.binary_erosion(m, np.ones((int(cn["erode_px"]), int(cn["erode_px"]))),
                            iterations=int(cn["erode_iter"]))
    if mi.sum() < 500:
        return {"error": f"masked interior only {int(mi.sum())} px"}
    L = img @ A.W
    sat = A.sat255(img)
    r = float(np.corrcoef(L[mi], sat[mi])[0, 1])
    achro = 100.0 * float((mi & (sat < cn["achro_sat_max"]) & (L > cn["achro_L_min"])).sum() / mi.sum())
    mean_sat = float(sat[mi].mean())
    checks = {
        "pearson_sat_L": r <= COLOUR_BARS["pearson_max"],
        "achro_pct": achro <= COLOUR_BARS["achro_max_pct"],
        "mean_sat": mean_sat >= COLOUR_BARS["mean_sat_min"],
    }
    return {"pearson_sat_L": round(r, 3), "achro_pct": round(achro, 2),
            "mean_sat": round(mean_sat, 1), "interior_px": int(mi.sum()), "pass": checks}


# --------------------------------------------------------------------------- #
# fire — score.py criterion 3's local hue deviation (used by the veto only)
# --------------------------------------------------------------------------- #

def fire_cell(img: np.ndarray, mask_bool: np.ndarray) -> Dict[str, Any]:
    m = A.largest(ndi.binary_fill_holes(mask_bool))
    interior = ndi.binary_erosion(m, A.disk(2))
    rgb = img.astype(np.float32)
    H, Ssat = S.hue_deg(rgb)
    w = (interior & (Ssat > 51.0)).astype(np.float32)
    if float(w.sum()) < 100:
        return {"error": "fewer than 100 interior px with sat>0.2"}
    th = np.deg2rad(H)
    size = 9
    c = ndi.uniform_filter(np.cos(th) * w, size=size, mode="nearest")
    s = ndi.uniform_filter(np.sin(th) * w, size=size, mode="nearest")
    ww = ndi.uniform_filter(w, size=size, mode="nearest")
    valid = ww > 1e-6
    local = np.where(valid, np.degrees(np.arctan2(s, np.where(valid, c, 1.0))) % 360.0, 0.0)
    dev = np.abs((H - local + 180.0) % 360.0 - 180.0)
    sel = w > 0
    return {"local_p90_deg": round(float(np.percentile(dev[sel], 90)), 2),
            "local_p95_deg": round(float(np.percentile(dev[sel], 95)), 2),
            "fire_px_frac_pct": round(100.0 * float((dev[sel] > 15.0).mean()), 2),
            "pool_px": int(sel.sum())}


# --------------------------------------------------------------------------- #
# veto measurement — girdle band
# --------------------------------------------------------------------------- #

def girdle_band(cand: np.ndarray, ref: np.ndarray, mask_bool: np.ndarray) -> Dict[str, Any]:
    """Girdle band = interior minus a 9 px erosion (the rim annulus of the stone).

    Measured as the fraction of band pixels whose max-channel |candidate - live|
    exceeds 8/255 — the Task-16 veto line, same 8/255 the gate and the ladder use.
    """
    m = A.largest(ndi.binary_fill_holes(mask_bool))
    band = ndi.binary_erosion(m, A.disk(2)) & ~ndi.binary_erosion(m, A.disk(9))
    if band.sum() < 200:
        return {"error": f"girdle band only {int(band.sum())} px"}
    d = np.abs(cand - ref).max(axis=-1)[band]
    return {"band_px": int(band.sum()), "pct_gt8": round(100.0 * float((d > VETO_GIRDLE_DELTA).mean()), 3),
            "max_delta": round(float(d.max()), 1), "mean_delta": round(float(d.mean()), 2)}


# --------------------------------------------------------------------------- #
# scoring helpers
# --------------------------------------------------------------------------- #

def rel_delta(cand: Optional[float], ref: Optional[float]) -> Optional[float]:
    if cand is None or ref is None:
        return None
    den = max(abs(ref), 1e-9)
    return (cand - ref) / den


def within(cand: Optional[float], ref: Optional[float], tol: float = STRUCT_TOL) -> Optional[bool]:
    d = rel_delta(cand, ref)
    if d is None:
        return None
    return abs(d) <= tol


def fmt(x: Any, spec: str = ".2f", unit: str = "") -> str:
    if x is None:
        return "n/a"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, str):
        return x
    return f"{x:{spec}}{unit}"


def pct_label(x: Optional[float]) -> str:
    return "n/a" if x is None else ("+" if x >= 0 else "") + f"{100.0 * x:.1f}%"


# --------------------------------------------------------------------------- #
# orchestration
# --------------------------------------------------------------------------- #

def measure_run(run_dir: str, stones: Sequence[str], T: Dict[str, Any],
                quiet: bool = True) -> Dict[str, Any]:
    cells, notes = load_cells(run_dir, T)
    out: Dict[str, Any] = {"dir": os.path.abspath(run_dir), "cells": cells, "notes": notes,
                           "photo": [], "structure": {}, "colour": {}, "fire": {},
                           "girdle": {}}
    if not cells:
        return out
    for stone in stones:
        lc = level_cell(cells, stone)
        if lc is None:
            out["structure"][stone] = {"error": "no cell for this stone"}
            out["colour"][stone] = {"error": "no cell for this stone"}
            continue
        img = read_rgb(lc["png"])
        mask = cell_mask(lc, img, T)
        out["structure"][stone] = {**structure_cell(img, mask, T), "cell": lc["id"]}
        out["colour"][stone] = {**colour_cell(img, mask, T), "cell": lc["id"]}
        out["fire"][stone] = {**fire_cell(img, mask), "cell": lc["id"]}
        out["girdle"][stone] = {"img": img, "mask": mask, "cell": lc["id"]}
        if not quiet:
            print(f"[measure] {os.path.basename(run_dir)} {stone} {lc['id']}", file=sys.stderr)
    for c in cells:
        if c["stone"] not in T["photo"]["targets"]:
            out["photo"].append({"id": c["id"], "stone": c["stone"], "verdict": NOT_CAPTURED,
                                 "why": f"no photo target for {c['stone']}"})
            continue
        out["photo"].append({"stone": c["stone"], **photo_cell(read_rgb(c["png"]), c["id"], T, c["stone"])})
    return out


def score(ref: Dict[str, Any], cand: Dict[str, Any], stones: Sequence[str], T: Dict[str, Any],
          mode: str, ladder: str, vision: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    terms: List[Dict[str, Any]] = []
    nc: List[str] = list(cand.get("notes", []))

    # ---- term 1: photo -----------------------------------------------------
    # Reproduction, not the frozen absolute bar: the anchors are unreachable at
    # reference (2/12 cells, F16.1), so a candidate is judged on whether it
    # reproduces the *live* per-axis delta from the anchor inside a noise band.
    ref_photo = {p["id"]: p for p in ref["photo"]}
    cand_photo = {p["id"]: p for p in cand["photo"]}
    common = [cid for cid in cand_photo
              if cid in ref_photo and cand_photo[cid]["verdict"] != NOT_CAPTURED
              and "delta" in cand_photo[cid] and "delta" in ref_photo[cid]]
    cells_detail: List[Dict[str, Any]] = []
    axis_hits: Dict[str, int] = {k: 0 for k in PHOTO_GATES}
    n_axis = n_axis_ok = 0
    n_cell_hits = n_abs = ref_abs = 0
    for cid in common:
        cp, rp = cand_photo[cid], ref_photo[cid]
        repro: Dict[str, Any] = {}
        cell_ok = True
        for k in PHOTO_GATES:
            band = PHOTO_REPRO_BANDS[k]
            conly, lonly = float(cp["delta"][k]), float(rp["delta"][k])
            diff = abs(conly - lonly)
            ok = diff <= band
            repro[k] = {"cand": round(conly, 2), "live": round(lonly, 2),
                        "diff": round(diff, 2), "band": band, "ok": ok}
            axis_hits[k] += 1 if ok else 0
            n_axis += 1
            n_axis_ok += 1 if ok else 0
            cell_ok = cell_ok and ok
        n_cell_hits += 1 if cell_ok else 0
        n_abs += 1 if cp["verdict"] == "PASS" else 0
        ref_abs += 1 if rp["verdict"] == "PASS" else 0
        cells_detail.append({**cp, "live_delta": rp["delta"], "live_gates": rp["gates"],
                             "live_verdict": rp["verdict"], "repro": repro,
                             "repro_verdict": "PASS" if cell_ok else "FAIL"})
    if not common:
        terms.append({"id": "photo", "weight": WEIGHTS["photo"], "value": None,
                      "population": "0 cells", "bar": f">= {PHOTO_BAR:.2f} of cells",
                      "pass": None, "verdict": NOT_CAPTURED,
                      "why": "no cell with a photo anchor for the requested stones"})
    else:
        n_cells = len(common)
        value = n_axis_ok / n_axis
        ok = value >= PHOTO_BAR
        bands = ", ".join(f"{k}<={PHOTO_REPRO_BANDS[k]:g}" for k in PHOTO_GATES)
        terms.append({
            "id": "photo", "weight": WEIGHTS["photo"], "value": round(value, 4),
            "population": (f"{n_cells} cells x {len({cand_photo[c]['stone'] for c in common})} stones "
                           f"x {len(PHOTO_GATES)} axes ({n_axis} checks)"),
            "bar": (f">= {PHOTO_BAR:.2f} of {n_axis} cell x axis checks reproduce the live "
                    f"per-axis delta from the photo anchor (bands {bands} deg/levels)"),
            "absolute": round(n_abs / n_cells, 4), "reference_absolute": round(ref_abs / n_cells, 4),
            "absolute_bar": PHOTO_BAR,
            "cells_absolute": f"{n_abs}/{n_cells}", "reference_cells_absolute": f"{ref_abs}/{n_cells}",
            "cells_reproduced": f"{n_cell_hits}/{n_cells}",
            "axes_reproduced": f"{n_axis_ok}/{n_axis}",
            "axes": {k: f"{axis_hits[k]}/{n_cells}" for k in PHOTO_GATES},
            "pass": bool(ok), "verdict": "PASS" if ok else "FAIL",
            "why": (f"{n_cell_hits}/{n_cells} cells and {n_axis_ok}/{n_axis} axes reproduce the live "
                    f"delta; absolute standing (not scored, F16.1): candidate {n_abs}/{n_cells} cells, "
                    f"live {ref_abs}/{n_cells}"),
            "cells": cells_detail,
        })

    # ---- term 2: structure -------------------------------------------------
    pairs, detail = [], {}
    for stone in stones:
        r = ref["structure"].get(stone, {})
        c = cand["structure"].get(stone, {})
        if "error" in r or "error" in c:
            detail[stone] = {"error": r.get("error") or c.get("error")}
            continue
        detail[stone] = {}
        for det in DETECTORS:
            ok = within(c.get(det), r.get(det))
            if ok is None:
                detail[stone][det] = {"ref": r.get(det), "cand": c.get(det), "delta": None, "within": None}
                continue
            pairs.append(ok)
            detail[stone][det] = {"ref": r.get(det), "cand": c.get(det),
                                  "delta": round(float(rel_delta(c.get(det), r.get(det)) or 0.0), 4),
                                  "within": ok}
    if pairs:
        s_score = sum(pairs) / len(pairs)
        terms.append({"id": "structure", "weight": WEIGHTS["structure"], "value": round(s_score, 4),
                      "population": f"{len(pairs)} stone x detector pairs (level card cell)",
                      "bar": "each detector within +-10 % of the live build",
                      "pass": bool(all(pairs)), "verdict": "PASS" if all(pairs) else "FAIL",
                      "why": f"{sum(pairs)}/{len(pairs)} detectors within +-10 %", "detail": detail})
    else:
        terms.append({"id": "structure", "weight": WEIGHTS["structure"], "value": None,
                      "population": "0 pairs", "bar": "each detector within +-10 % of the live build",
                      "pass": None, "verdict": NOT_CAPTURED,
                      "why": "no stone with both a reference and a candidate level cell", "detail": detail})

    # ---- term 3: colour ----------------------------------------------------
    # Reproduction of the live masked-interior values in both modes. The absolute
    # bars stay measured and printed (F16.2: the live build itself fails three of
    # them), but they are not a candidate signal.
    c_checks, c_detail = [], {}
    for stone in stones:
        r = ref["colour"].get(stone, {})
        c = cand["colour"].get(stone, {})
        if "pass" not in r or "pass" not in c:
            c_detail[stone] = {"error": r.get("error") or c.get("error")}
            continue
        d_stone: Dict[str, Any] = {}
        for k, tol in COLOUR_REPRO.items():
            cv = float(c.get(k) if c.get(k) is not None else 0.0)
            rv = float(r.get(k) if r.get(k) is not None else 0.0)
            delta = cv - rv
            ok = abs(delta) <= tol
            d_stone[k] = {"ref": rv, "cand": cv, "delta": round(delta, 3), "tol": tol, "within": ok}
            c_checks.append(ok)
        d_stone["absolute"] = {
            "cand": {k: bool(c["pass"][k]) for k in c["pass"]},
            "live": {k: bool(r["pass"][k]) for k in r["pass"]},
            "bars": COLOUR_BARS,
        }
        c_detail[stone] = d_stone
    if c_checks:
        c_score = sum(1 for x in c_checks if x) / len(c_checks)
        terms.append({"id": "colour", "weight": WEIGHTS["colour"], "value": round(c_score, 4),
                      "population": f"{len(c_checks)} checks ({len(stones)} stones, masked interior)",
                      "bar": ("values reproduce the live build (pearson +-0.05, achro +-0.5 pp, "
                              "sat +-5); the absolute bars are printed, not scored (F16.2)"),
                      "pass": bool(all(c_checks)), "verdict": "PASS" if all(c_checks) else "FAIL",
                      "why": f"{sum(1 for x in c_checks if x)}/{len(c_checks)} checks", "detail": c_detail})
    else:
        terms.append({"id": "colour", "weight": WEIGHTS["colour"], "value": None,
                      "population": "0 checks", "bar": "reproduction of the live values", "pass": None,
                      "verdict": NOT_CAPTURED, "why": "no stone with a masked interior on both sides",
                      "detail": c_detail})

    # ---- term 4: vision ----------------------------------------------------
    if vision is None:
        terms.append({"id": "vision", "weight": WEIGHTS["vision"], "value": None,
                      "population": "2x crops: photo | live | candidate",
                      "bar": f"not worse on >= {VISION_MIN_AXES} of 5 axes",
                      "pass": None, "verdict": NOT_CAPTURED,
                      "why": ("no photo crops and no candidate build this round: the perceptual tiles "
                              "are 640 px whole-stone renders with no photograph, and captures/ holds "
                              "live baselines only")})
    else:
        axes = vision.get("axes", [])
        wins = sum(1 for a in axes if a.get("candidate") in ("better", "equal"))
        v_ok = wins >= VISION_MIN_AXES
        terms.append({"id": "vision", "weight": WEIGHTS["vision"],
                      "value": round(wins / max(len(axes), 1), 4),
                      "population": f"{len(axes)} axes", "bar": f">= {VISION_MIN_AXES} of 5 axes",
                      "pass": bool(v_ok), "verdict": "PASS" if v_ok else "FAIL",
                      "why": f"candidate not worse on {wins}/{len(axes)} axes", "axes": axes})

    captured = [t for t in terms if t["value"] is not None]
    cov = sum(t["weight"] for t in captured)
    total = round(sum(t["weight"] * t["value"] for t in captured) / cov, 4) if cov > 0 else None
    total_full = round(sum(t["weight"] * (t["value"] or 0.0) for t in terms), 4)

    # ---- vetoes ------------------------------------------------------------
    vetoes: List[Dict[str, Any]] = []

    def veto(vid: str, rule: str, value: Any, thr: Any, triggered: Optional[bool],
             why: str) -> Dict[str, Any]:
        row = {"id": vid, "rule": rule, "value": value, "threshold": thr,
               "triggered": triggered,
               "state": NOT_CAPTURED if triggered is None else ("VETO" if triggered else "clear"),
               "why": why}
        vetoes.append(row)
        return row

    if mode == "identity":
        for vid, rule in (("girdle_band", "girdle band > 8/255 over > 2.0 %"),
                          ("direction_banding", "visible direction-cell banding on any facet"),
                          ("rim_aliasing", "rim aliasing worse than live"),
                          ("crossfade_ghosting", "cross-fade ghosting above the declared tolerance"),
                          ("fire_local_p90", "fire local p90 < 12 deg")):
            vetoes.append({"id": vid, "rule": rule, "value": None, "threshold": None,
                           "triggered": None, "reference_run": True, "state": "n/a (reference run)",
                           "why": "reference run: vetoes guard a candidate, and there is none"})
    else:
        g_vals = []
        for stone in stones:
            g = cand.get("girdle", {}).get(stone, {})
            r = ref.get("girdle", {}).get(stone, {})
            if not g or "img" not in r or "error" in g:
                continue
            gb = girdle_band(g["img"], r["img"], r["mask"])
            gb["stone"] = stone
            g_vals.append(gb)
        if g_vals:
            worst = max(g_vals, key=lambda x: x.get("pct_gt8", 0.0))
            veto("girdle_band", f"girdle band > {VETO_GIRDLE_DELTA:.0f}/255 over > {VETO_GIRDLE_PCT:.1f} %",
                 {"pct_gt8": worst["pct_gt8"], "max_delta": worst["max_delta"], "stone": worst["stone"],
                  "per_stone": g_vals},
                 {"pct_gt8_max": VETO_GIRDLE_PCT, "delta": VETO_GIRDLE_DELTA},
                 bool(worst["pct_gt8"] > VETO_GIRDLE_PCT),
                 "band = interior minus a 9 px erosion; fraction of band px with max-channel |cand-live| > 8/255")
        else:
            veto("girdle_band", "girdle band > 8/255 over > 2.0 %", None, VETO_GIRDLE_PCT, None,
                 "no stone with a measurable girdle band")

        veto("direction_banding", "visible direction-cell banding on any facet", None, None, None,
             "no radiance bake exists this round: the detector needs a direction-cell table and its capture")

        rim_pairs = []
        for stone in stones:
            r = ref["structure"].get(stone, {})
            c = cand["structure"].get(stone, {})
            if r.get("rim_alias_px") and c.get("rim_alias_px"):
                rim_pairs.append((stone, r["rim_alias_px"], c["rim_alias_px"],
                                  c["rim_alias_px"] / r["rim_alias_px"]))
        if rim_pairs:
            worst = max(rim_pairs, key=lambda x: x[3])
            veto("rim_aliasing", f"rim aliasing worse than live (> {VETO_RIM_FACTOR:.2f}x)",
                 {"stone": worst[0], "ref_px": worst[1], "cand_px": worst[2], "ratio": round(worst[3], 3),
                  "per_stone": [{"stone": s, "ref_px": a, "cand_px": b, "ratio": round(c_, 3)}
                                for s, a, b, c_ in rim_pairs]},
                 f"ratio <= {VETO_RIM_FACTOR:.2f}", bool(worst[3] > VETO_RIM_FACTOR),
                 "rim-aliasing p90 (audit jaggedness on the rim band) vs the live build")
        else:
            veto("rim_aliasing", "rim aliasing worse than live", None, None, None,
                 "rim-aliasing p90 not measurable on both sides")

        veto("crossfade_ghosting", "cross-fade ghosting above the declared tolerance", None, None, None,
             "no sprite cross-fade frames exist this round (phase 5 not run)")

        fr = cand.get("fire", {})
        fv: List[Dict[str, Any]] = []
        for s in stones:
            cv = fr.get(s, {}).get("local_p90_deg")
            rv = ref.get("fire", {}).get(s, {}).get("local_p90_deg")
            if cv is None or rv is None:
                continue
            floor = max(rv - VETO_FIRE_DROP_DEG, VETO_FIRE_RATIO * rv)
            fv.append({"stone": s, "cand_p90_deg": cv, "ref_p90_deg": rv,
                       "drop_deg": round(rv - cv, 2), "floor_deg": round(floor, 2),
                       "ratio": round(cv / rv, 3) if rv else None,
                       "triggered": bool(cv < floor)})
        if fv:
            worst = min(fv, key=lambda x: x["cand_p90_deg"] - x["floor_deg"])
            attainable = bool(max(x["ref_p90_deg"] for x in fv) >= VETO_FIRE_P90)
            f_row = veto("fire_local_p90",
                         (f"candidate local p90 < live - {VETO_FIRE_DROP_DEG:.1f} deg "
                          f"or < {VETO_FIRE_RATIO:.2f} x live"),
                         {"stone": worst["stone"], "cand_p90_deg": worst["cand_p90_deg"],
                          "ref_p90_deg": worst["ref_p90_deg"], "drop_deg": worst["drop_deg"],
                          "floor_deg": worst["floor_deg"], "ratio": worst["ratio"],
                          "absolute_line_deg": VETO_FIRE_P90,
                          "absolute_line_attainable_at_reference": attainable,
                          "per_stone": fv},
                         {"drop_deg": VETO_FIRE_DROP_DEG, "ratio": VETO_FIRE_RATIO},
                         any(x["triggered"] for x in fv),
                         ("relative to the live build: score.py criterion-3 local hue deviation "
                          "(9x9 circular mean) p90, floor = max(live - 2.0, 0.75 x live). The "
                          f"absolute {VETO_FIRE_P90:.0f} deg line is printed, not applied: "
                          + ("no stone reaches it at reference (F16.3)" if not attainable
                             else "the reference does reach it")))
            f_row["discriminating"] = True
        else:
            veto("fire_local_p90", f"fire local p90 < {VETO_FIRE_P90:.0f} deg", None, VETO_FIRE_P90, None,
                 "fire population not measurable")

    triggered = [v["id"] for v in vetoes if v["triggered"] is True]

    # ---- deciding term -----------------------------------------------------
    # Every measured term is scored as reproduction of the live build, so the
    # deficit is always against a perfect reproduction (1.0).
    deficits = [(t["weight"] * max(1.0 - t["value"], 0.0), t["weight"] * (1.0 - t["value"]), t["id"])
                for t in captured]
    deficits.sort(reverse=True)
    deciding = deficits[0][2] if deficits and deficits[0][0] > 1e-9 else None

    # ---- verdict -----------------------------------------------------------
    if mode == "identity":
        ok = total is not None and total >= 0.9999 and not triggered
        verdict = "ACCEPT (identity)" if ok else "FAIL (identity)"
        code = 0 if ok else 1
    elif triggered:
        verdict, code = "REJECT (veto)", 1
    elif total is None:
        verdict, code = "REJECT (no measurable term)", 1
    elif total >= ACCEPT_AT:
        verdict, code = "ACCEPT", 0
    elif ladder == "exhausted":
        verdict, code = "REJECT", 1
    else:
        verdict, code = "ITERATE", 1

    return {
        "mode": mode,
        "terms": terms,
        "coverage": round(cov, 4),
        "weighted": total,
        "weighted_full": total_full,
        "vetoes": vetoes,
        "vetoes_triggered": triggered,
        "deciding_term": deciding,
        "verdict": verdict,
        "exit_code": code,
        "notes": nc,
    }


def reason_not_captured(out: Dict[str, Any]) -> List[str]:
    rows = []
    for t in out["terms"]:
        if t["value"] is None:
            rows.append(f"{t['id']}: {t['why']}")
    for v in out["vetoes"]:
        if v["triggered"] is None and not v.get("reference_run"):
            rows.append(f"veto {v['id']}: {v['why']}")
    return rows


def print_table(payload: Dict[str, Any], ref_dir: str, run_dir: str, T: Dict[str, Any]) -> None:
    W = 128
    print("=" * W)
    print(f"gem fidelity composite · mode {payload['mode'].upper()} · stones "
          f"{','.join(payload['stones'])}")
    print(f"  reference {os.path.relpath(ref_dir, REPO)}   run {os.path.relpath(run_dir, REPO)}"
          f"   thresholds audit-thresholds.json ({T.get('version')})   head {(payload.get('head') or '?')[:7]}")
    print("=" * W)
    print(f"{'term':<11}{'wt':>5}{'value':>8}  {'verdict':<14}detail")
    print("-" * W)
    for t in payload["terms"]:
        val = "n/a" if t["value"] is None else f"{t['value']:.3f}"
        print(f"{t['id']:<11}{t['weight']:>5.2f}{val:>8}  {t['verdict']:<14}{t['why']}")
        print(f"{'':<11}{'':>5}{'':>8}  bar: {t['bar']}  [{t['population']}]")
    print("-" * W)

    # per-term detail
    ph = next((t for t in payload["terms"] if t["id"] == "photo"), None)
    if ph and ph.get("cells"):
        print("photo cells — delta vs the photo anchor, candidate/live (reproduction residual), "
              "reproduction band")
        print(f"  {'cell':<26}" + "".join(f"{k:>16}" for k in ("L50 c/l~d", "L95 c/l~d", "sat c/l~d",
                                                               "hue c/l~d"))
              + "  axes  cand/live absolute")
        for c in ph["cells"]:
            if not c.get("repro"):
                print(f"  {c['id']:<26}{NOT_CAPTURED:>64}  {c.get('why', '')}")
                continue
            row = f"  {c['id']:<26}"
            for k in PHOTO_GATES:
                r = c["repro"][k]
                row += f"{r['cand']:>+6.1f}/{r['live']:<+6.1f}{r['diff']:>4.1f}"
            n_ok = sum(1 for k in PHOTO_GATES if c["repro"][k]["ok"])
            row += f"{n_ok:>5}/4  {c['verdict']}/{c['live_verdict']}"
            print(row)
        print(f"  cells reproduced {ph['cells_reproduced']} (all four axes) · axes reproduced "
              f"{ph['axes_reproduced']} · per axis: "
              + " · ".join(f"{k} {ph['axes'][k]}" for k in PHOTO_GATES))
        print(f"  absolute standing (printed, not scored — F16.1): candidate {ph['cells_absolute']} cells · "
              f"live {ph['reference_cells_absolute']} cells · bar >= {ph['absolute_bar']:.2f} of cells")
    st = next((t for t in payload["terms"] if t["id"] == "structure"), None)
    if st and st.get("detail"):
        print("structure detectors (level card cell, live -> run, relative delta)")
        print(f"  {'stone':<10}{'detector':<14}{'live':>9}{'run':>9}{'delta':>9}  within +-10%")
        for stone, dets in st["detail"].items():
            if "error" in dets:
                print(f"  {stone:<10}{NOT_CAPTURED:<14}  {dets['error']}")
                continue
            for det in DETECTORS:
                v = dets.get(det)
                if not v:
                    continue
                print(f"  {stone:<10}{det:<14}{fmt(v['ref'], '.3f'):>9}{fmt(v['cand'], '.3f'):>9}"
                      f"{(pct_label(v['delta']) if v['delta'] is not None else 'n/a'):>9}  "
                      f"{'PASS' if v['within'] else ('FAIL' if v['within'] is False else 'n/a')}")
    co = next((t for t in payload["terms"] if t["id"] == "colour"), None)
    if co and co.get("detail"):
        print("colour proof (masked interior) — reproduction of live, absolute bars beside it")
        print(f"  {'stone':<10}{'r(sat,L) c/l':>17}{'d':>7}{'achro% c/l':>15}{'d':>7}"
              f"{'mean sat c/l':>16}{'d':>7}  repro  abs cand/live")
        for stone, dets in co["detail"].items():
            if "error" in dets:
                print(f"  {stone:<10}{NOT_CAPTURED:>10}  {dets['error']}")
                continue
            ab = dets.get("absolute") or {}
            row = f"  {stone:<10}"
            n_ok = 0
            for k, spec in (("pearson_sat_L", ".3f"), ("achro_pct", ".2f"), ("mean_sat", ".1f")):
                v = dets[k]
                row += f"{format(v['cand'], spec):>8}/{format(v['ref'], spec):<8}{v['delta']:>+7.2f}"
                n_ok += 1 if v["within"] else 0
            ca, lv = ab.get("cand", {}), ab.get("live", {})
            bars = (" ".join(f"{k.split('_')[0]}={'P' if ca[k] else 'F'}/{('P' if lv.get(k) else 'F')}"
                             for k in ca) if ca else "")
            print(f"{row}{n_ok:>5}/3  {bars}")
        print("  bars: r(sat,L) <= -0.5 · achro-bright <= 5 % · mean sat >= 110   "
              "(candidate/live; not scored — F16.2: the live build fails three of them)")

    fire = payload.get("fire", {})
    if fire:
        ref_fire = (payload.get("reference_values") or {}).get("fire", {})
        print("fire (score.py local hue deviation, 9x9 circular mean) — veto is relative to live; "
              "the absolute 12 deg line is printed, not applied (F16.3)")
        print(f"  {'stone':<10}{'live p90':>9}{'cand p90':>9}{'drop':>7}{'floor':>8}{'ratio':>7}"
              f"{'p95':>7}{'fire px %':>10}  state")
        for stone, v in fire.items():
            if "error" in v:
                print(f"  {stone:<10} {NOT_CAPTURED}: {v['error']}")
                continue
            live = ref_fire.get(stone)
            floor = (max(live - VETO_FIRE_DROP_DEG, VETO_FIRE_RATIO * live)
                     if live is not None else None)
            state = "clear" if (floor is None or v["local_p90_deg"] >= floor) else "VETO"
            print(f"  {stone:<10}{fmt(live, '.2f'):>9}{v['local_p90_deg']:>9.2f}"
                  f"{(live - v['local_p90_deg']) if live is not None else float('nan'):>7.2f}"
                  f"{fmt(floor, '.2f'):>8}"
                  f"{(v['local_p90_deg'] / live) if live else float('nan'):>7.2f}"
                  f"{v['local_p95_deg']:>7.1f}{v['fire_px_frac_pct']:>10.2f}"
                  f"  {state}  < veto line 12 deg at reference too: "
                  f"{(live is not None and live < VETO_FIRE_P90)}  ({v['cell']})")

    print("-" * W)
    print(f"{'veto':<20}{'state':<21}value")
    for v in payload["vetoes"]:
        val = v["value"]
        if isinstance(val, dict):
            val = ", ".join(f"{k}={val[k]}" for k in list(val)[:3])
        print(f"{v['id']:<20}{v['state']:<21}{val if val is not None else v['why'][:50]}")
    print("-" * W)
    cov = payload["coverage"]
    print(f"weighted (measured weight {cov:.2f})  {fmt(payload['weighted'], '.3f')}"
          f"   [missing terms as 0: {payload['weighted_full']:.3f}]")
    print(f"deciding term         {payload['deciding_term'] or 'none'}")
    print(f"VERDICT               {payload['verdict']}   (exit {payload['exit_code']})")
    missing = reason_not_captured(payload)
    if missing:
        print(f"{NOT_CAPTURED} ({len(missing)}):")
        for row in missing:
            print(f"  - {row}")
    if payload.get("identity"):
        print("identity condition:")
        for row in payload["identity"]["checks"]:
            tag = "n/a " if row["pass"] is None else ("PASS" if row["pass"] else "FAIL")
            print(f"  {tag}  {row['name']}: {row['detail']}")
        print(f"  -> {payload['identity']['verdict']}")
    print("=" * W)


def _same_sha(run_dir: str, ref_dir: str) -> bool:
    """True when both manifests are stamped with the same build sha."""
    try:
        with open(os.path.join(run_dir, "manifest.json"), "r", encoding="utf-8") as fh:
            sha_run = json.load(fh).get("sha")
        with open(os.path.join(ref_dir, "manifest.json"), "r", encoding="utf-8") as fh:
            sha_ref = json.load(fh).get("sha")
    except Exception:  # noqa: BLE001 - a missing manifest means "unknown build"
        return False
    return bool(sha_run and sha_ref and sha_run == sha_ref)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Task 16 composite: photo gate 0.40 + structure 0.30 + colour 0.15 + vision 0.15, "
                    "with the veto list and the ACCEPT/ITERATE/REJECT mapping.")
    ap.add_argument("run_dir", nargs="?", default=None,
                    help="candidate capture run directory (manifest.json + <id>.png + <id>-mask.png); "
                         "same as --run")
    ap.add_argument("--run", default=None, help="explicit candidate run directory (alias of the positional form)")
    ap.add_argument("--reference", default=None,
                    help=f"explicit live reference build (default {DEFAULT_LIVE})")
    ap.add_argument("--live", default=None, help="alias of --reference, kept for existing invocations")
    ap.add_argument("--stone", default="sapphire,citrine,amethyst")
    ap.add_argument("--mode", choices=("auto", "identity", "compare"), default="auto",
                    help="identity = the run dir is a capture of the live build; compare = candidate vs "
                         "live. auto: an explicit --run/--reference pair is always a comparison; otherwise "
                         "identity when the run dir's manifest sha equals the reference's")
    ap.add_argument("--thresholds", default=DEFAULT_THRESHOLDS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--ladder", choices=("open", "exhausted"), default="open",
                    help="Task-12 resolution ladder state, for the ITERATE/REJECT split")
    ap.add_argument("--vision", default=None,
                    help="JSON of a stored 2x vision read: {\"axes\": [{\"axis\":..., \"candidate\":...}]}")
    ap.add_argument("--quiet", action="store_true", help="write the JSON only")
    args = ap.parse_args(argv)

    T = load_thresholds(args.thresholds)
    stones = [s.strip().lower() for s in args.stone.split(",") if s.strip()]
    run_arg = args.run or args.run_dir
    if not run_arg:
        print("error: no run directory (pass it positionally or with --run)", file=sys.stderr)
        return 2
    ref_arg = args.reference or args.live or DEFAULT_LIVE
    explicit_pair = bool(args.run and (args.reference or args.live))
    run_dir = os.path.abspath(os.path.expanduser(run_arg))
    ref_dir = os.path.abspath(os.path.expanduser(ref_arg))
    for d, label in ((run_dir, "run"), (ref_dir, "live reference")):
        if not os.path.isdir(d):
            print(f"error: {label} directory not found: {d}", file=sys.stderr)
            return 2

    mode = args.mode
    if mode == "auto":
        same_sha = _same_sha(run_dir, ref_dir)
        if explicit_pair:
            # A caller who names both sides has declared a comparison. That is the
            # byte-identical self-test: same build, candidate judged against live.
            mode = "compare"
            if same_sha:
                print("note: candidate manifest sha equals the reference sha — byte-identical candidate, "
                      "judged in compare mode as declared by --run/--reference", file=sys.stderr)
        elif same_sha:
            mode = "identity"
        else:
            mode = "compare"

    vision = None
    if args.vision:
        try:
            with open(args.vision, "r", encoding="utf-8") as fh:
                vision = json.load(fh)
        except Exception as exc:  # noqa: BLE001
            print(f"error: cannot read --vision {args.vision}: {exc}", file=sys.stderr)
            return 2

    ref = measure_run(ref_dir, stones, T)
    cand = measure_run(run_dir, stones, T)
    if not ref["cells"] or not cand["cells"]:
        print(f"error: no cells found ({ref_dir if not ref['cells'] else run_dir})", file=sys.stderr)
        return 2

    scored = score(ref, cand, stones, T, mode, args.ladder, vision)
    scored["stones"] = stones

    # findings — what the frozen bars do to this population, stated as measured
    findings: List[Dict[str, Any]] = []
    ph = next((t for t in scored["terms"] if t["id"] == "photo"), None)
    if ph and ph.get("reference_absolute") is not None and ph["reference_absolute"] < PHOTO_BAR:
        gates: Dict[str, List[int]] = {}
        for c in ph.get("cells", []):
            for k, ok in (c.get("gates") or {}).items():
                gates.setdefault(k, [0, 0])
                gates[k][0] += 1 if ok else 0
                gates[k][1] += 1
        findings.append({
            "id": "F16.1", "term": "photo",
            "finding": (f"the live build clears {ph['reference_cells_absolute']} photo-anchored cells — "
                        f"every cell misses at least one axis (per axis: "
                        + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in gates.items()) + f"), so the "
                        f"{PHOTO_BAR:.2f} absolute bar is not reachable by any candidate that "
                        f"reproduces the live look: applied literally it scores photo 0.00 for a "
                        f"byte-identical candidate and zeroes 0.40 of the weight"),
            "per_gate": {k: f"{v[0]}/{v[1]}" for k, v in gates.items()},
            "detail": ("sat and hue pass every cell; the misses are brightness — L50 runs 24-64 levels "
                       "high on 10/12 cells and L95 reaches 215-255 against 171-180 targets"),
            "resolution": ("photo term now scores reproduction of the live per-axis delta from the photo "
                           "anchor (bands L50/L95 2 levels, sat 1, hue 1 deg); the absolute cell verdicts "
                           "and the 0.75 bar stay measured and printed for both sides"),
        })
    co = next((t for t in scored["terms"] if t["id"] == "colour"), None)
    if co and co.get("detail"):
        failing, values = [], {}
        for stone, d in co["detail"].items():
            ab = (d.get("absolute") or {}).get("live") or {}
            for k, ok in ab.items():
                if not ok:
                    failing.append(f"{stone}.{k}")
            if "pearson_sat_L" in d and "cand" in d["pearson_sat_L"]:
                values[stone] = {k: d[k]["cand"] for k in COLOUR_REPRO}
        if failing:
            findings.append({
                "id": "F16.2", "term": "colour",
                "finding": (f"{len(failing)} absolute colour checks fail on the live build "
                            f"({', '.join(failing)}); bars r(sat,L) <= -0.5, achro-bright <= 5 %, "
                            f"mean sat >= 110"),
                "values": values,
                "resolution": ("colour term now scores reproduction of the live masked-interior values "
                               "(pearson +-0.05, achro +-0.5 pp, mean sat +-5); the absolute bars are "
                               "printed with their pass/fail for candidate and live, and are not scored"),
            })
    fire_vals = {s: v.get("local_p90_deg") for s, v in cand.get("fire", {}).items()
                 if v.get("local_p90_deg") is not None}
    if fire_vals and min(fire_vals.values()) < VETO_FIRE_P90:
        findings.append({
            "id": "F16.3", "term": "veto fire_local_p90",
            "finding": (f"every stone's fire local p90 is under the {VETO_FIRE_P90:.0f} deg veto line "
                        f"on this population (sapphire {fire_vals.get('sapphire')}, citrine "
                        f"{fire_vals.get('citrine')}, amethyst {fire_vals.get('amethyst')}; max "
                        f"{max(fire_vals.values()):.2f} deg), so the absolute line fires on a "
                        f"byte-identical candidate and is not attainable at reference"),
            "values": fire_vals,
            "resolution": ("fire veto is now relative to live: veto when the candidate p90 < live p90 "
                           "- 2.0 deg OR < 0.75 x live p90. The absolute 12 deg line is still printed "
                           "and recorded as unattainable at reference (F16.3)"),
        })

    # identity block: only meaningful when the run is a capture of the same build
    checks = []
    if mode == "identity":
        ph = next(t for t in scored["terms"] if t["id"] == "photo")
        if ph.get("cells"):
            a_, b_ = ph["cells_reproduced"].split("/")
            checks.append({"name": "photo verdicts", "pass": int(a_) == int(b_),
                           "detail": f"{ph['cells_reproduced']} cells ({ph['axes_reproduced']} cell x axis "
                                     f"checks) reproduce the live per-axis delta"})
        stt = next(t for t in scored["terms"] if t["id"] == "structure")
        if stt["value"] is not None:
            checks.append({"name": "structure", "pass": stt["value"] >= 0.9999,
                           "detail": f"{stt['why']} of {stt['population']}"})
        co = next(t for t in scored["terms"] if t["id"] == "colour")
        if co["value"] is not None:
            checks.append({"name": "colour", "pass": co["value"] >= 0.9999, "detail": co["why"]})
        checks.append({"name": "vision", "pass": None,
                       "detail": f"{NOT_CAPTURED} — excluded from the identity total, coverage "
                                 f"{scored['coverage']:.2f}"})
        ok = all(c["pass"] for c in checks if c["pass"] is not None)
        scored["identity"] = {"checks": checks, "verdict": "PASS" if ok else "FAIL"}
        if not ok:
            scored["verdict"], scored["exit_code"] = "FAIL (identity)", 1

    scored["reference_values"] = {
        "structure": {s: {k: v.get(k) for k in DETECTORS} for s, v in ref["structure"].items()},
        "colour": {s: {k: v.get(k) for k in COLOUR_REPRO} for s, v in ref["colour"].items()},
        "fire": {s: v.get("local_p90_deg") for s, v in ref["fire"].items()},
        "photo_absolute": {c["id"]: c["verdict"] for c in ref["photo"]},
    }
    scored["frozen_reference"] = {
        "source": "prototype/gems/audit-thresholds.json",
        "population_note": ("the frozen structure/colour numbers in audit-thresholds.json are the "
                            "round-10 rubric front.png population at 510x223; captures/base-* hold "
                            "640x640 oracle cells, so those values cannot be reproduced from these "
                            "inputs — the identity check below is the live-vs-live reproduction"),
        "structure_sapphire": T["structure"]["frozen"].get("sapphire"),
        "colour_sapphire": T["colour"]["frozen"].get("sapphire"),
        "photo_frozen_summary": T["photo"].get("frozen_summary"),
    }
    scored["fire"] = cand.get("fire", {})
    scored["girdle"] = {s: {k: v for k, v in g.items() if k not in ("img", "mask")}
                        for s, g in cand.get("girdle", {}).items()}
    payload = {
        "schema": "gem-mobile-fidelity/composite/v2",
        "plan": ".hermes/plans/2026-11-28_210000-gem-mobile-fidelity.md · Task 16 · REF GATE phase 4",
        "head": _git_head(),
        "generated_by": os.path.relpath(os.path.abspath(__file__), REPO),
        "reference": ref_dir,
        "run": run_dir,
        "thresholds": os.path.abspath(args.thresholds),
        "mode_reason": ("explicit --run/--reference pair: a named candidate is judged against the live "
                        "build in compare mode" if explicit_pair else
                        "single-argument form: identity when the run manifest sha equals the reference's, "
                        "else compare"),
        "contract": {
            "weights": WEIGHTS,
            "photo_basis": ("reproduction of the live build's per-axis delta from the photo anchor; a cell "
                            "is reproduced when all four axes are inside the band"),
            "photo_repro_bands": PHOTO_REPRO_BANDS,
            "photo_bar": PHOTO_BAR,
            "photo_bar_scope": "fraction of cell x axis checks (the absolute 0.75-of-cells bar is printed, not applied: F16.1)",
            "photo_identity_bar": 1.0,
            "structure_tol": STRUCT_TOL,
            "colour_basis": ("reproduction of the live masked-interior values; the absolute bars are "
                             "printed with their pass/fail, not scored (F16.2)"),
            "colour_bars": COLOUR_BARS,
            "colour_repro": COLOUR_REPRO,
            "vision_min_axes": VISION_MIN_AXES,
            "accept_at": ACCEPT_AT,
            "ladder": args.ladder,
            "vetoes": {"girdle": f"> {VETO_GIRDLE_DELTA:.0f}/255 over {VETO_GIRDLE_PCT:.1f} %",
                       "banding": "visible direction-cell banding on any facet",
                       "rim": f"worse than live (> {VETO_RIM_FACTOR:.2f}x)",
                       "ghosting": "above the declared tolerance",
                       "fire": (f"candidate local p90 < live - {VETO_FIRE_DROP_DEG:.1f} deg or < "
                                f"{VETO_FIRE_RATIO:.2f} x live "
                                f"(absolute {VETO_FIRE_P90:.0f} deg line printed, not applied: F16.3)")},
            "fire_absolute_line_deg": VETO_FIRE_P90,
            "deciding_term_rule": ("largest weighted deficit against perfect reproduction (1.0) of the live "
                                   "build; every measured term is scored as reproduction, so the deciding "
                                   "term names what the candidate failed to reproduce, not what the frozen "
                                   "absolute bars already fail at reference"),
        },
        **{k: v for k, v in scored.items() if k != "terms"},
        "findings": findings,
        "terms": scored["terms"],
    }
    if "identity" in scored:
        payload["identity"] = scored["identity"]
    payload["not_captured"] = reason_not_captured(scored)

    out_path = os.path.abspath(os.path.expanduser(args.out))
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, sort_keys=False, default=_json_default)
        fh.write("\n")

    if not args.quiet:
        print_table(payload, ref_dir, run_dir, T)
        print(f"wrote {os.path.relpath(out_path, REPO)}")
    return int(scored["exit_code"])


def _json_default(o: Any) -> Any:
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def _git_head() -> Optional[str]:
    """HEAD sha from .git without invoking git (read-only, no subprocess)."""
    try:
        with open(os.path.join(REPO, ".git", "HEAD"), "r", encoding="utf-8") as fh:
            head = fh.read().strip()
        if head.startswith("ref: "):
            ref = head.split(":", 1)[1].strip()
            with open(os.path.join(REPO, ".git", ref), "r", encoding="utf-8") as fh:
                return fh.read().strip()
        return head or None
    except Exception:  # noqa: BLE001
        return None


if __name__ == "__main__":
    raise SystemExit(main())
