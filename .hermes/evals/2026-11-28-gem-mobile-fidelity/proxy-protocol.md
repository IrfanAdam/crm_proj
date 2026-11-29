# Proxy protocol — the gate the agent runs itself

*Task 1 of `.hermes/plans/2026-11-28_210000-gem-mobile-fidelity.md`. Companion data: `tiers.json` in this directory.*

## Why a proxy at all

No Adreno/Mali GPU is reachable from this machine (`adb devices` lists nothing, no farm credentials). Every phone
millisecond in the plan is a projection. So the only self-run gate is the **M1 proxy frame time at the tier's drawing
buffer, divided by the tier multiplier** — measured here, printed with the multiplier beside it, labelled a projection
wherever it is quoted.

`proxy_budget_ms = target_ms / mult`

At the tier's buffer, ratio 1, bloom on:

| tier | css box | dpr | drawing buffer | px | target_ms | mult | proxy_budget_ms |
|---|---|---|---|---|---|---|---|
| entry | 310×405 | 1.5 | 465×608 | 282 720 | 33 | 89 | **0.3708** (33/89) |
| mid | 310×405 | 1.5 | 465×608 | 282 720 | 16.7 | 7 | **2.3857** (16.7/7) |
| high | 310×405 | 2 | 620×810 | 502 200 | 8 | 1 | **8.0** (8/1) |

`mid` reads 2.3857, not 2.4: `2.4 × 7 = 16.8`, and 16.7 is 1000/60 rounded up. The 0.6 % gap is recorded in
`tiers.json.note` and is not rounded away anywhere.

Entry and mid are one buffer (465×608) — there is no separate tile size for either class. High is the same CSS box at
dpr 2, which is the ceiling the page already applies.

## The instrument

`prototype/gems/mobile-cost.mjs` — headless Chrome (`--headless=new`, `--use-angle=metal`), one CDP session.

What it already does, so the protocol does not re-implement it:

| fact | where | consequence |
|---|---|---|
| parks the rig: cancels `rig.raf`, `vis=false`, `spin=0`, pose `(-0.15, 0, 0)` | `:66` | the frame cost is the render, not the animation |
| `renderer.setPixelRatio(1)` | `:67` | **ratio 1**, as the budget rule requires |
| 6 warm frames per buffer before timing | `:71` | first-frame compile is excluded |
| 40 frames per batch, 3 batches per buffer, median (sorted, `runs[1]`), plus a `gl.readPixels` sync per batch | `:21, :74-81` | throughput per frame, not latency |
| bloom toggled from the page (`GEM_BLOOM.on()`) | `:63` | bloom on/off is a launch flag, not a shader rebuild |
| `--cpu N` (default 4) CPU throttle | `:17` | recorded in the report; the throttle rate is part of the number |
| `--out <dir>` writes `mobile-cost.json` | `:18, :94` | one JSON per launch, the row source |
| **`SIZES` is hard-coded to three desktop buffers, no `--sizes` flag** | `:20` | the tier run needs a per-tier copy — see the step below |

### Serving the page

The harness loads a real page, so a lane server is required on the capture host. Never `npm run dev` (hard-wired to
:5173, the owner's Safari). One lane server, bound to loopback, `--strictPort`, killed when the last capture lands:

```
npx vite --host 127.0.0.1 --port 5188 --strictPort
```

The harness default URL is already a lane port (`:5240`); pass `--url` explicitly.

## Procedure — one tier at a time

Work dir: `/Users/irfan/.hermes/cache/scratch/gemrad-r1/tiers/run-<tier>/`. Nothing in the repo is modified by a tier
run; the only copy is a scratch harness whose `SIZES` line names the tier's buffer.

**1 — scratch copy with the tier buffer** (`465,608` for entry and mid; `620,810` for high). A `node_modules` symlink
keeps `import WebSocket from 'ws'` resolvable from outside the repo:

```
REPO="/Users/irfan/Documents/Portfolio Redo/crm_proj"
W="/Users/irfan/.hermes/cache/scratch/gemrad-r1/tiers/run-mid"
mkdir -p "$W" && ln -sfn "$REPO/node_modules" "$W/node_modules"
sed 's/^const SIZES = .*/const SIZES = [[465, 608]];/' "$REPO/prototype/gems/mobile-cost.mjs" > "$W/mobile-cost-465x608.mjs"
grep -n '^const SIZES' "$W/mobile-cost-465x608.mjs"        # must read [[465, 608]]
```

If a later task adds a `--sizes` flag to the harness, use it and delete this copy step — do not keep a fork alive.

**2 — four launches, A,B,B,A.** The harness measures **both** arms inside every launch (`rows.full` = bloom on,
`rows["no-bloom"]` = bloom off, `:89-90`), so the A,B,B,A interleave is the *read order* across four launches, not a
flag: launch L1 supplies arm A, L2 arm B, L3 arm B, L4 arm A. Each launch runs the harness's own 3 repeats × 40 frames
per buffer; the arm's number is `out[0].ms` with `out[0].runs` kept beside it (`out[0]` because the scratch copy carries
exactly one size).

```
cd "$W"
for n in 1 2 3 4; do
  la=$(node -e "console.log(require('os').loadavg().map(v=>v.toFixed(2)).join('-'))")
  node "mobile-cost-465x608.mjs" --url "http://127.0.0.1:5188/gallery.html" --cpu 4 --out "cap-L$n-la$la" \
    > "cap-L$n-la$la/stdout.json"
  lb=$(node -e "console.log(require('os').loadavg().map(v=>v.toFixed(2)).join('-'))")
  echo "launch=L$n loadavg_before=$la loadavg_after=$lb"
done
```

Read order: **A = L1, B = L2, B = L3, A = L4.** Nothing is averaged across the two B launches or the two A launches
until the drift test below passes. Every launch also yields the other arm; that copy is kept in the JSON and not used
in the verdict, which is how a discarded round stays auditable.

**3 — the row.** One row per (tier, arm, launch), aggregated per tier as below. Every row carries, in this order:

```
tier | buffer WxH | px | arm (A=bloom on, B=bloom off) | launch # | med_ms | runs[3] | loadavg_before | loadavg_after | proxy_budget_ms | verdict
```

`loadavg` is `os.loadavg()` on the capture host, sampled immediately before and after each launch — the machine is
shared and the same state has read 8.5 ms and 17–21 ms minutes apart. A row without both load averages is not a row.

**4 — drift rule.** With the two A launches and the two B launches:

- `drift = |med(A1) − med(A2)| / min(med(A1), med(A2))`.
- `drift > 20 %` → **discard the whole round** (all four launches) and re-run it. Never average across a discarded
  round, never keep the faster arm.
- Otherwise report `med(A) = median(med(A1), med(A2))` and `med(B)` the same way.

Aggregation, printing the table the gate is read from (run from `$W` after the four launches):

```
python3 - <<'PY'
import json, glob, statistics
rows = []
for f in sorted(glob.glob('cap-*/mobile-cost.json')):
    d = json.load(open(f))
    on  = d['rows']['full']['out'][0]
    off = d['rows']['no-bloom']['out'][0]
    la  = f.split('-')[-2:]
    rows.append({'dir': f.split('/')[0], 'on': on['ms'], 'on_runs': on['runs'],
                 'off': off['ms'], 'off_runs': off['runs'], 'load': ' '.join(la)})
for r in rows:
    print(r['dir'], 'on', r['on'], r['on_runs'], 'off', r['off'], r['off_runs'], 'load', r['load'])
a = [r['on'] for r in rows[:1] + rows[-1:]]
drift = abs(a[0] - a[1]) / min(a)
print('arm A drift %.1f%%' % (100 * drift), 'medA', statistics.median(a),
      'medB', statistics.median([rows[1]['off'], rows[2]['off']]))
PY
```

**5 — the verdict, per tier.**

```
PASS  iff  med(A) <= proxy_budget_ms        # bloom on, tier buffer, ratio 1, load average printed
```

- `entry` PASS iff `med(A) ≤ 0.3708 ms` at 465×608.
- `mid` PASS iff `med(A) ≤ 2.3857 ms` at 465×608.
- `high` PASS iff `med(A) ≤ 8.0 ms` at 620×810 **and** 24/24 cells are `0.000 % >2/255` with zero
  `setDrawingBufferSize` calls — the multiplier is 1, so the proxy IS the tier measurement.
- `med(B)` is recorded on every row and **never** used as a performance lever: bloom-off has measured *slower* at card
  sizes (4.64 → 5.18 ms at 812×356) and the sign flips with area.

**6 — comparability.** Numbers are only comparable within one instrument and one throttle rate. `mobile-cost.mjs`
today reads 14.8 ms at 1.77 Mpx while `perf.mjs`'s archive reads 10.1 ms at 0.16 Mpx — different rig state, floor
state and batch shape. Re-baseline, never cross-compare, and quote the throttle rate (`--cpu 4` unless stated)
in the same sentence as the millisecond figure.

## Optional — device note (non-blocking)

This is **optional**. The plan closes on the proxy row above; nothing downstream waits for a handset.

If a phone is ever on the LAN and someone feels like it: open `gallery.html?gemperf=1&gemtimer=1`, screenshot the HUD,
and paste the five numbers it prints — `frame.med`, `frame.p95`, `frame.fps`, `js`, `gpu~` (the HUD's inferred GPU ms)
— with the screenshot and `dpr` visible. Same page, same build; the numbers land in this directory as
`hud-<device>-<date>.json`.

If nobody ever runs it, nothing in this plan changes: the acceptance line for every tier is the proxy row, the
multiplier is always printed beside it, and a HUD reading would be an *added* data point, not a gate. No step above
this heading requires a person.

## What this protocol deliberately does not do

- It does not model thermal throttling, GPU driver differences, or browser-internal JS on the phone; those are folded
  into `mult` and into `phone_fixed_ms = 3.2 ms`, and are labelled projections wherever used.
- It does not price the bloom chain per pass — that is Task 2's `budget.json`, on the same instrument.
- It does not measure the phone's `js` term; the 3.2 ms figure is the prior handset HUD reading and is applied only in
  the fill-only form (`fill × mult + 3.2`), never to the proxy row.
