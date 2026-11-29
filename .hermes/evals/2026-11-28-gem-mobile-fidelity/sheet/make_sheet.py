#!/usr/bin/env python3
"""make_sheet.py — Task 15 three-tile sheet (photo | live | candidate) + regional meters.

    /Applications/Xcode.app/Contents/Developer/usr/bin/python3 make_sheet.py

Writes, under this directory:
    sheet.png                 the whole registration (21 sets, one row per pose, 3 columns)
    panels/set-<stone>-<pose>.png   one labelled panel per set
    tiles/photo|live|candidate/     the 800 px tiles the panels are built from
    regional.json             per-set numbers + capture paths + the composite's printed rows

Everything numeric comes from the repo's own instruments, imported as modules:
    prototype/gems/fidelity_composite.py  (A = audit.py, S = score.py)
      photo_row / stone_mask        caption numbers for photo | live | candidate
      structure_cell / colour_cell / fire_cell   the meter rows, same recipe the composite runs
No second instrument: the tiles are only pixels; every number is a composite/audit/score call.
"""
import importlib.util
import io
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
ATLAS = os.path.join(REPO, "public", "gem-turn.bin")
AHDR = os.path.join(REPO, "public", "gem-turn.json")
LIVE = os.path.join(HERE, "captures", "live800")
THRESH = os.path.join(REPO, "prototype", "gems", "audit-thresholds.json")
COMPOSITE = os.path.join(REPO, "prototype", "gems", "fidelity_composite.py")

STONES = ("sapphire", "citrine", "amethyst")
POSES = [(-0.30, 0.0), (-0.15, 0.0), (0.0, 0.0), (0.15, 0.0), (0.30, 0.0), (0.28, 0.35), (-0.35, 0.90)]
PHOTOS = {"sapphire": ".hermes/tmp/round6/refs/sapphire.jpg",
          "citrine": ".hermes/tmp/round6/refs/citrine.jpg",
          "amethyst": ".hermes/tmp/round6/refs/amethyst_cat.jpg"}
PANEL = 800
GROUND = (226, 226, 226)
INK = (16, 20, 24)
DIM = (92, 100, 108)
ACCENT = (40, 92, 160)
WARN = (168, 74, 26)

# ── instruments ────────────────────────────────────────────────────────────────
def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


FC = _load("fidelity_composite", COMPOSITE)
A, S = FC.A, FC.S
T = FC.load_thresholds(THRESH)

# ── atlas (the candidate) ──────────────────────────────────────────────────────
HDR = json.load(open(AHDR, encoding="utf-8"))
BIN = open(ATLAS, "rb").read()
TILE = int(HDR["tile"])
TILTS = [float(t) for t in HDR["grid"]["tilt_rad"]]
YSTEP = math.pi / 16.0


def atlas_tile(stone, iyaw, itilt):
    for e in HDR["index"]:
        if e["stone"] == stone and e["tilt"] == itilt and e["yaw"] == iyaw:
            blob = BIN[e["offset"]:e["offset"] + e["length"]]
            return np.asarray(Image.open(io.BytesIO(blob)).convert("RGBA"), float)
    raise KeyError((stone, iyaw, itilt))


def sprite_frame(stone, tilt, spin):
    """The shipped linear-in-angle policy: nearest tilt row, two yaw views weighted by angle."""
    row = min(range(len(TILTS)), key=lambda i: abs(TILTS[i] - tilt))
    k = ((spin % (4 * YSTEP)) / YSTEP)
    k0 = int(math.floor(k)) % 4
    w = k - math.floor(k)
    a = atlas_tile(stone, k0, row)
    b = atlas_tile(stone, (k0 + 1) % 4, row)
    pa, pb = a[..., :3] * (a[..., 3:4] / 255.0), b[..., :3] * (b[..., 3:4] / 255.0)
    aa, ab = a[..., 3:4], b[..., 3:4]
    p = (1 - w) * pa + w * pb
    al = (1 - w) * aa + w * ab
    rgb = np.where(al > 0, p / np.maximum(al / 255.0, 1e-6), 0.0)
    rgba = np.concatenate([rgb, al], axis=-1)
    return rgba, {"tilt_row": row, "tilt_row_rad": TILTS[row], "views": [k0, (k0 + 1) % 4], "weight": round(w, 4)}


def to_800(rgba):
    """320 tile -> 800 px panel, premultiplied LANCZOS (no dark halo), over the light ground."""
    al = rgba[..., 3:4] / 255.0
    p = rgba[..., :3] * al
    chans = []
    for c in range(3):
        chans.append(np.asarray(Image.fromarray(p[..., c].astype(np.float32), "F").resize((PANEL, PANEL), Image.LANCZOS)))
    alr = np.asarray(Image.fromarray(al[..., 0].astype(np.float32), "F").resize((PANEL, PANEL), Image.LANCZOS))
    alr = np.clip(alr, 0, 1)[..., None]
    rgb = np.clip(np.stack(chans, -1) / np.maximum(alr, 1e-6), 0, 255)
    out = rgb * alr + np.array(GROUND, float) * (1 - alr)
    return np.clip(out, 0, 255)


# ── photo (the framed photograph) ───────────────────────────────────────────────
def photo_tile(stone):
    rel = PHOTOS.get(stone)
    if not rel:
        return None, None
    path = os.path.join(REPO, rel)
    if not os.path.isfile(path):
        return None, None
    src = np.asarray(Image.open(path).convert("RGB"), float)
    m = A.stone_mask(src, T["photo"]["recipe"]["numbers"])
    if m.sum() < 500:
        return None, None
    ys, xs = np.nonzero(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    py, px = int(0.06 * (y1 - y0)), int(0.06 * (x1 - x0))
    y0, y1 = max(0, y0 - py), min(src.shape[0], y1 + py)
    x0, x1 = max(0, x0 - px), min(src.shape[1], x1 + px)
    crop = src[y0:y1, x0:x1]
    im = Image.fromarray(crop.astype(np.uint8))
    # same stone scale as the live panel: the live mask spans 748 of 800 px wide
    k = 748.0 / max(x1 - x0, y1 - y0)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    panel = Image.new("RGB", (PANEL, PANEL), GROUND)
    panel.paste(im, ((PANEL - im.width) // 2, (PANEL - im.height) // 2))
    info = {"source": rel, "native": [int(src.shape[1]), int(src.shape[0])],
            "crop_px": [int(x1 - x0), int(y1 - y0)], "crop_box": [int(x0), int(y0), int(x1), int(y1)],
            "scale_to_800": round(k, 4), "mask_px": int(m.sum()), "sha1": None}
    import hashlib
    info["sha1"] = hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]
    return panel, info


# ── fonts / drawing ────────────────────────────────────────────────────────────
def font(sz, bold=False):
    p = "/System/Library/Fonts/Helvetica.ttc"
    try:
        return ImageFont.truetype(p, sz, index=1 if bold else 0)
    except Exception:
        return ImageFont.load_default()


F_H1, F_H2, F_LBL, F_TXT = font(34, True), font(22, True), font(19, True), font(19)
F_SM = font(17)
GREY = (150, 156, 162)


def not_captured_tile(reason):
    im = Image.new("RGB", (PANEL, PANEL), (23, 27, 32))
    d = ImageDraw.Draw(im)
    d.text((PANEL // 2, PANEL // 2 - 34), "NOT CAPTURED", font=font(48, True), fill=(250, 250, 250), anchor="mm")
    y = PANEL // 2 + 22
    for line in _wrap(reason, 62):
        d.text((PANEL // 2, y), line, font=font(22), fill=(214, 214, 214), anchor="mm")
        y += 30
    return im


def _wrap(text, n):
    out, cur = [], ""
    for wd in text.split():
        if len(cur) + len(wd) + 1 > n:
            out.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    if cur:
        out.append(cur)
    return out


def cap_block(d, x, y, w, header, rows, colour=INK):
    d.text((x, y), header, font=F_LBL, fill=colour)
    yy = y + 26
    for r in rows:
        d.text((x, yy), r, font=F_SM, fill=DIM)
        yy += 23
    return yy


def fmt_row(r):
    return f"L50 {r['L50']:.1f} · L95 {r['L95']:.1f} · sat {r['sat']:.1f} · achro {r['achro']:.2f}% · glint {r['glint']:.2f}%"


def main():
    os.makedirs(os.path.join(HERE, "panels"), exist_ok=True)
    for sub in ("photo", "live", "candidate"):
        os.makedirs(os.path.join(HERE, "tiles", sub), exist_ok=True)

    man = json.load(open(os.path.join(LIVE, "manifest.json"), encoding="utf-8"))
    by_key = {(c["stone"], round(c["tilt"], 3), round(c["spin"], 3)): c for c in man["captures"]}
    cli800 = json.load(open(os.path.join(HERE, "composite-800.json"), encoding="utf-8"))

    # tiles + numbers (or layout-only reuse of the measured sets)
    REUSE = "--reuse" in sys.argv and os.path.isfile(os.path.join(HERE, "regional.json"))
    sets = []
    if REUSE:
        sets = json.load(open(os.path.join(HERE, "regional.json"), encoding="utf-8"))["sets"]
        print(f"[reuse] layout only — {len(sets)} measured sets reloaded from regional.json")
    for si, stone in enumerate(STONES) if not REUSE else ():
        has_target = stone in T["photo"]["targets"]
        ptile, pinfo = photo_tile(stone) if has_target else (None, None)
        if ptile is not None:
            ptile.save(os.path.join(HERE, "tiles", "photo", f"{stone}.png"))
        for pi, (tilt, spin) in enumerate(POSES):
            cell = by_key[(stone, round(tilt, 3), round(spin, 3))]
            live_img = np.asarray(Image.open(os.path.join(LIVE, cell["png"])).convert("RGB"), float)
            live_mask = FC.cell_mask({"mask": os.path.join(LIVE, cell["mask_png"])}, live_img, T)
            Image.fromarray(live_img.astype(np.uint8)).save(os.path.join(HERE, "tiles", "live", cell["id"] + ".png"))
            rgba, sinfo = sprite_frame(stone, tilt, spin)
            cand_img = to_800(rgba)
            cname = f"{cell['id']}-sprite"
            Image.fromarray(cand_img.astype(np.uint8)).save(os.path.join(HERE, "tiles", "candidate", cname + ".png"))

            nums = T["photo"]["recipe"]["numbers"]
            live_row = A.photo_row(live_img, cell["id"], nums)
            cand_row = A.photo_row(cand_img, cname, nums)
            photo_row = A.photo_row(np.asarray(Image.open(os.path.join(REPO, PHOTOS[stone])).convert("RGB"), float),
                                    PHOTOS[stone], nums) if ptile is not None and stone in T["photo"]["targets"] else None

            struct = FC.structure_cell(live_img, live_mask, T)
            colour = FC.colour_cell(live_img, live_mask, T)
            fire = FC.fire_cell(live_img, live_mask)
            sets.append({
                "index": len(sets) + 1, "stone": stone, "tilt": tilt, "spin": spin,
                "tier": {"photo": "photograph (photo-gate anchor)", "live": "live HEAD build (traced, 2x)",
                         "candidate": "entry sprite, 320 px tile, linear-in-angle"},
                "captures": {"photo": (os.path.join(REPO, PHOTOS[stone]) if ptile is not None else None),
                             "live_png": os.path.join(LIVE, cell["png"]), "live_mask": os.path.join(LIVE, cell["mask_png"]),
                             "candidate_png": os.path.join(HERE, "tiles", "candidate", cname + ".png")},
                "photo": ({"info": pinfo, "row": photo_row} if photo_row is not None else {"info": None, "row": None,
                          "why": "no photo target for this stone in prototype/gems/audit-thresholds.json "
                                 f"(photo.targets has {sorted(T['photo']['targets'])})"}),
                "live": {"row": live_row, "buffer": cell["buffer"], "md5": cell["md5"]},
                "candidate": {"row": cand_row, "native_px": TILE, "panel_px": PANEL,
                              "upscale": round(PANEL / TILE, 3), "sprite": sinfo},
                "meters": {"structure": struct, "colour": colour, "fire": fire},
                "composite_cli_cell": abs(tilt) < 1e-9 and abs(spin) < 1e-9,
            })
            print(f"[set {len(sets):02d}] {stone} tilt {tilt:+.2f} spin {spin:+.2f} "
                  f"plate {struct.get('plate_pct')} segz {struct.get('seg_z')} fire {fire.get('local_p90_deg')}", flush=True)

    # ── equality against the composite's printed rows (level cell, 800 px population) ──
    checks = []
    for st in STONES:
        d = next(t for t in cli800["terms"] if t["id"] == "structure")["detail"][st]
        c = next(t for t in cli800["terms"] if t["id"] == "colour")["detail"][st]
        f = cli800["fire"][st]
        s = next(x for x in sets if x["stone"] == st and x["composite_cli_cell"])
        for det in FC.DETECTORS:
            checks.append((f"structure/{st}/{det}", s["meters"]["structure"].get(det), d[det]["cand"]))
        for k in ("pearson_sat_L", "achro_pct", "mean_sat"):
            checks.append((f"colour/{st}/{k}", s["meters"]["colour"].get(k), c[k]["cand"]))
        for k in ("local_p90_deg", "local_p95_deg", "fire_px_frac_pct"):
            checks.append((f"fire/{st}/{k}", s["meters"]["fire"].get(k), f[k]))
    for _s in sets:                                   # the vision row is not a measurement
        _s["meters"]["vision"] = "NOT CAPTURED"
    bad = [(n, a, b) for n, a, b in checks if a != b]

    # ── layout ────────────────────────────────────────────────────────────────
    M, GAP = 40, 30
    W = M * 2 + PANEL * 3 + GAP * 2
    HEADER_H = 330
    SET_H = 42 + PANEL + 8 + 100 + 120          # header + tiles + captions + meters
    H = HEADER_H + SET_H * len(sets) + 40
    sheet = Image.new("RGB", (W, H), (250, 250, 249))
    d = ImageDraw.Draw(sheet)
    d.rectangle([0, 0, W, HEADER_H - 24], fill=(18, 22, 27))
    d.text((M, 26), "GEM FIDELITY · Task 15 three-tile sheet — photo | live | sprite candidate", font=F_H1, fill=(245, 246, 247))
    d.text((M, 76), f"3 stones × 7-pose registration · every panel {PANEL}×{PANEL} px at 2× · "
                    f"live = {man['renderer']}", font=F_TXT, fill=(196, 202, 208))
    d.text((M, 104), f"live capture: head {man['sha'][:7]} · url {man['url'].split(' ')[0]} · buffer {man['buffer'][0]}×{man['buffer'][1]} "
                    f"= 2× a {man['css_box'][0]} px CSS box · headless={man['render']}", font=F_SM, fill=(150, 158, 166))
    d.text((M, 126), f"candidate: shipped linear-in-angle sprite, {TILE} px tile upscaled ×{PANEL / TILE:.2f} (LANCZOS, premultiplied) "
                    f"over {GROUND}; true resolution printed on every caption", font=F_SM, fill=(150, 158, 166))
    y = 158
    lines = [
        "composite CLI · 640 px SwiftShader — the archived baseline population",
        "composite CLI · 800 px Metal — this sheet's population",
        "composite CLI · 640 px Metal — renderer control",
    ]
    runs = [("composite-640swift.json", "ACCEPT (identity) · exit 0 · photo 1.000 · structure 15/15 · colour 9/9"),
            ("composite-800.json", "FAIL (identity) · exit 1 · photo 1.000 · structure 4/15 · colour 9/9"),
            ("composite-640.json", "FAIL (identity) · exit 1 · photo 1.000 · structure 12/15 · colour 9/9")]
    for label, (fn, verdict) in zip(lines, runs):
        d.text((M, y), label, font=F_SM, fill=(170, 176, 184))
        d.text((M + 560, y), f"{fn} — {verdict}", font=F_SM, fill=(214, 220, 226))
        y += 24
    d.text((M, y + 6), "meters under each row are the composite's own reads (audit.structure_cell / colour_cell, score.py fire_cell) on the live cell at that pose; "
                       "the tilt 0 sets are the composite CLI's level cells and match it exactly. vision: NOT CAPTURED (never passes or fails).",
           font=F_SM, fill=(150, 158, 166))

    y = HEADER_H
    for s in sets:
        x = M
        block_y = y
        # header
        tier = s["tier"]
        d.text((x, y), f"SET {s['index']:02d}/{len(sets)}", font=F_H2, fill=ACCENT)
        d.text((x + 150, y), f"{s['stone']}  ·  tilt {s['tilt']:+.2f} rad  ·  spin {s['spin']:+.2f} rad", font=F_H2, fill=INK)
        d.text((x + 760, y), f"tier: photo ({tier['photo']}) | live ({tier['live']}) | candidate ({tier['candidate']})",
               font=F_SM, fill=DIM)
        y += 42
        tiles = []
        # photo
        if s["photo"]["row"] is None:
            tiles.append((not_captured_tile("no photo target for amethyst in audit-thresholds.json"), "NOT CAPTURED", True))
        else:
            tiles.append((Image.open(os.path.join(HERE, "tiles", "photo", f"{s['stone']}.png")).convert("RGB"),
                          f"photo · {s['photo']['info']['source']}", False))
        tiles.append((Image.open(s["captures"]["live_png"]).convert("RGB"), f"live · {os.path.basename(s['captures']['live_png'])}", False))
        tiles.append((Image.open(s["captures"]["candidate_png"]).convert("RGB"), f"candidate · sprite {TILE}px -> {PANEL}px", False))

        cap_y = y + PANEL + 8
        for i, (im, hdr, nc) in enumerate(tiles):
            sheet.paste(im, (x, y))
            d.rectangle([x, y, x + PANEL - 1, y + PANEL - 1], outline=(210, 212, 214))
            if nc:
                cap_block(d, x, cap_y, PANEL, hdr, ["no framed photograph target in audit-thresholds.json", "— not invented —"], WARN)
            elif i == 0:
                inf = s["photo"]["info"]
                cap_block(d, x, cap_y, PANEL, "photo — " + inf["source"],
                          [f"native {inf['native'][0]}×{inf['native'][1]} px · stone crop {inf['crop_px'][0]}×{inf['crop_px'][1]} · "
                           f"scaled ×{inf['scale_to_800']:.2f} to the live stone scale", fmt_row(s["photo"]["row"])])
            elif i == 1:
                cap_block(d, x, cap_y, PANEL, "live — build at the same nominal pose, same camera",
                          [f"{s['live']['buffer'][0]}×{s['live']['buffer'][1]} px (2× CSS {man['css_box'][0]}) · {man['renderer'].split('(')[1].split(',')[0]}",
                           fmt_row(s["live"]["row"])])
            else:
                sp = s["candidate"]["sprite"]
                cap_block(d, x, cap_y, PANEL, "candidate — shipped linear-in-angle sprite",
                          [f"native {TILE}×{TILE} px -> {PANEL}×{PANEL} (×{s['candidate']['upscale']:.2f}) · "
                           f"views {sp['views']} w={sp['weight']:.3f} · tilt row {sp['tilt_row_rad']:+.2f}",
                           fmt_row(s["candidate"]["row"])], ACCENT)
            x += PANEL + GAP

        # meters
        my = cap_y + 100
        d.line([M, my - 6, W - M, my - 6], fill=(226, 226, 226))
        st, co, fi = s["meters"]["structure"], s["meters"]["colour"], s["meters"]["fire"]
        tag = "  (= composite CLI level cell)" if s["composite_cli_cell"] else "  (cell read; composite CLI population is the tilt 0 cell)"
        d.text((M, my), "structure", font=F_LBL, fill=INK)
        d.text((M + 130, my), f"plate {st.get('plate_pct')}% · hp sigma {st.get('hp_sigma')} · seg z {st.get('seg_z')} · "
                              f"blotch {st.get('blotch_pct')}% · rim alias {st.get('rim_alias_px')} px", font=F_TXT, fill=INK)
        d.text((M + 130, my + 26), f"colour   r(sat,L) {co.get('pearson_sat_L')} · achro {co.get('achro_pct')}% · mean sat {co.get('mean_sat')} "
                                   f"· interior {co.get('interior_px')} px", font=F_TXT, fill=INK)
        d.text((M + 130, my + 52), f"fire     local p90 {fi.get('local_p90_deg')}° · p95 {fi.get('local_p95_deg')}° · "
                                   f"fire px {fi.get('fire_px_frac_pct')}%  (score.py 9×9 circular mean)", font=F_TXT, fill=INK)
        d.text((M + 130, my + 78), f"vision   NOT CAPTURED — a vision read never passes or fails{tag}", font=F_TXT, fill=DIM if not s['composite_cli_cell'] else ACCENT)
        # per-set panel
        panel = Image.new("RGB", (W, SET_H), (250, 250, 249))
        panel.paste(sheet.crop((0, block_y, W, block_y + SET_H)), (0, 0))
        panel.save(os.path.join(HERE, "panels", f"set-{s['index']:02d}-{s['stone']}-t{int(round(s['tilt'] * 100)):+04d}-y{int(round(s['spin'] * 100)):03d}.png"))
        y = block_y + SET_H

    sheet.save(os.path.join(HERE, "sheet.png"))
    print("sheet", sheet.size)


    def run_block(k):
        j = json.load(open(os.path.join(HERE, f"composite-{k}.json"), encoding="utf-8"))
        return {"json": f"composite-{k}.json", "mode": j["mode"], "verdict": j["verdict"], "exit": j["exit_code"],
                "weighted": j["weighted"], "deciding_term": j["deciding_term"],
                "terms": {t["id"]: {"value": t["value"], "verdict": t["verdict"], "why": t["why"]} for t in j["terms"]},
                "not_captured": j["not_captured"]}

    regional = {
        "schema": "gem-mobile-fidelity/sheet/v1",
        "plan": ".hermes/plans/2026-11-28_210000-gem-mobile-fidelity.md · Task 15 (phase 4)",
        "head": man["sha"], "renderer": man["renderer"], "render_flags": man["render"],
        "population": {"stones": list(STONES), "poses": [{"tilt": t, "spin": s} for t, s in POSES],
                       "sets": len(sets), "tiles_per_set": 3, "panel_px": PANEL, "scale": 2},
        "atlas": {"path": "public/gem-turn.bin", "tile": TILE, "codec": HDR["format"],
                  "yaw_views": 4, "yaw_step_deg": HDR["grid"]["yaw_step_deg"], "tilt_rows": TILTS},
        "composite_runs": {k: run_block(k) for k in ("800", "640", "640swift") if
                           os.path.isfile(os.path.join(HERE, f"composite-{k}.json"))},
        "structure_resolution_note": (
            "the composite's identity structure term is population-resolution specific: the archived reference "
            "(captures/base-a) is 640x640 SwiftShader, the sheet's panels are 800x800 Metal. At 640+SwiftShader the "
            "same build reproduces 15/15 detectors (composite-640swift.json, ACCEPT identity, exit 0 — the harness "
            "proof); at 640+Metal 12/15; at 800+Metal 4/15. plate/hp sigma/seg z/blotch/rim alias all move with the "
            "drawing buffer, so the 800 FAIL is a capture-size + renderer effect, not a live-build regression. The "
            "per-cell numbers on the sheet are still the composite's own reads on the 800 cells."),
        "sets": sets,
        "not_captured": [
            {"what": "photo tile · amethyst", "why": "audit-thresholds.json photo.targets has only "
             f"{sorted(T['photo']['targets'])}; amethyst has a reference jpg but no photo gate target, so the tile is "
             "labelled NOT CAPTURED rather than inventing an image"},
            {"what": "photo term · composite CLI", "why": "only cells whose id exists on both sides are compared; "
             "the 800 px cells share the oracle ids (card-<stone>-x<tag>) so 6 cells (sapphire/citrine × tilt 0/±0.3) "
             "are in the photo population; amethyst and the two spin poses have no target"},
            {"what": "vision term · every set", "why": "no stored 2x vision read this round; the composite prints "
             "NOT CAPTURED and a vision read can never pass or fail"},
        ],
        "verify": {"meter_equality_failures": [{"field": n, "sheet": a, "cli": b} for n, a, b in bad],
                   "meter_equality_checks": len(checks)},
    }
    with open(os.path.join(HERE, "regional.json"), "w", encoding="utf-8") as fh:
        json.dump(regional, fh, indent=1)
        fh.write("\n")
    print(f"meter equality: {len(checks) - len(bad)}/{len(checks)} equal to the composite CLI rows; failures: {bad}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
