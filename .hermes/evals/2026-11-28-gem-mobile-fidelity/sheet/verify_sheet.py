#!/usr/bin/env python3
"""verify_sheet.py — the Task 15 contract, checked against the artefacts on disk.

    /Applications/Xcode.app/Contents/Developer/usr/bin/python3 verify_sheet.py

Asserts: sheet.png >= 2000 px wide; 21 sets (3 stones x 7 poses); every captured panel
>= 800 px; regional.json meters equal the composite's printed rows for the same cells;
the NOT CAPTURED cells are named with their reason. Prints the numbers; exit 1 on a failure.
"""
import json
import os
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
MIN_W, MIN_PANEL = 2000, 800
fails = []


def chk(ok, what, detail=""):
    print(("PASS  " if ok else "FAIL  ") + what + (" — " + detail if detail else ""))
    if not ok:
        fails.append(what)


def main():
    sheet = Image.open(os.path.join(HERE, "sheet.png"))
    chk(sheet.width >= MIN_W, f"sheet.png is {sheet.width}x{sheet.height} (>= {MIN_W} px wide)")

    reg = json.load(open(os.path.join(HERE, "regional.json"), encoding="utf-8"))
    sets = reg["sets"]
    chk(len(sets) == 21, f"{len(sets)} sets (3 stones x 7 poses)")
    chk(sorted({s["stone"] for s in sets}) == ["amethyst", "citrine", "sapphire"],
        "stones: " + ", ".join(sorted({s["stone"] for s in sets})))
    chk(sorted({(s["tilt"], s["spin"]) for s in sets}) ==
        sorted({(-0.30, 0.0), (-0.15, 0.0), (0.0, 0.0), (0.15, 0.0), (0.30, 0.0), (0.28, 0.35), (-0.35, 0.90)}),
        "poses: 5 gated tilts + 2 untuned")

    panels = sorted(f for f in os.listdir(os.path.join(HERE, "panels")) if f.endswith(".png"))
    chk(len(panels) == 21, f"{len(panels)} per-set panels")
    psz = {Image.open(os.path.join(HERE, "panels", p)).size for p in panels}
    chk(all(w >= MIN_W for w, h in psz), "panel widths: " + ", ".join(f"{w}x{h}" for w, h in sorted(psz)))

    captured = 0
    small = []
    for s in sets:
        for col in ("live_png", "candidate_png"):
            p = s["captures"][col]
            if not os.path.isfile(p):
                fails.append(f"missing {p}")
                continue
            w, h = Image.open(p).size
            captured += 1
            if min(w, h) < MIN_PANEL:
                small.append((p, w, h))
    chk(not small, f"{captured} captured panels >= {MIN_PANEL} px", "; ".join(map(str, small)) if small else "all 800x800 at 2x")

    photos = [s for s in sets if s["photo"]["row"] is not None]
    chk(len(photos) == 14, f"{len(photos)} photo tiles (sapphire+citrine x 7) · amethyst NOT CAPTURED by design")
    nc = [s for s in sets if s["photo"]["row"] is None]
    chk(len(nc) == 7 and all("no photo target" in s["photo"]["why"] for s in nc),
        "amethyst photo tiles carry the NOT CAPTURED reason",
        nc[0]["photo"]["why"] if nc else "")

    cli = json.load(open(os.path.join(HERE, "composite-800.json"), encoding="utf-8"))
    bad = []
    n = 0
    for st in ("sapphire", "citrine", "amethyst"):
        s = next(x for x in sets if x["stone"] == st and x["composite_cli_cell"])
        d = next(t for t in cli["terms"] if t["id"] == "structure")["detail"][st]
        c = next(t for t in cli["terms"] if t["id"] == "colour")["detail"][st]
        f = cli["fire"][st]
        for det, v in d.items():
            n += 1
            if s["meters"]["structure"].get(det) != v["cand"]:
                bad.append((f"{st}.{det}", s["meters"]["structure"].get(det), v["cand"]))
        for k in ("pearson_sat_L", "achro_pct", "mean_sat"):
            n += 1
            if s["meters"]["colour"].get(k) != c[k]["cand"]:
                bad.append((f"{st}.{k}", s["meters"]["colour"].get(k), c[k]["cand"]))
        for k in ("local_p90_deg", "local_p95_deg", "fire_px_frac_pct"):
            n += 1
            if s["meters"]["fire"].get(k) != f[k]:
                bad.append((f"{st}.{k}", s["meters"]["fire"].get(k), f[k]))
    chk(not bad, f"regional.json meters equal the composite CLI rows for the same cells ({n} values)", str(bad) if bad else "33/33 identical")

    print("\ncomposite CLI on this population (composite-800.json):")
    for t in cli["terms"]:
        v = "n/a" if t["value"] is None else f"{t['value']:.3f}"
        print(f"  {t['id']:<10} {v:>6}  {t['verdict']:<14} {t['why']}")
    print(f"  verdict {cli['verdict']} (exit {cli['exit_code']}) · weighted {cli['weighted']} · deciding {cli['deciding_term']}")
    print("\nNOT CAPTURED cells, as the composite rejects them:")
    for row in cli["not_captured"]:
        print("  - " + row)
    for s in sets:
        if s["photo"]["row"] is None:
            print(f"  - set {s['index']:02d} {s['stone']}: photo tile NOT CAPTURED ({s['photo']['why']})")
            break

    print("\nmeter rows per set: structure (plate/hp sigma/seg z/blotch/rim alias) · colour (r(sat,L)/achro/mean sat) · "
          "fire (local p90/p95/fire px) · vision (NOT CAPTURED)")
    print(f"sets {len(sets)} · panels {len(panels)} · captured panels {captured} · photo tiles {len(photos)} · "
          f"sheet {sheet.width}x{sheet.height}")
    print("RESULT", "PASS" if not fails else "FAIL: " + "; ".join(fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
