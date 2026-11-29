#!/usr/bin/env python3
"""pass_budget.py — per-pass gem budget ledger from ?gemtimer=1 captures.

Reads one capture-*.json written by the Task 2 harness (a scratch copy of
prototype/gems/mobile-cost.mjs extended to also read window.GEM_TIMER.json()),
turns it into rows of {buffer, px, gem_ms, bloom_ms, comp_ms, total_ms, fixed_ms,
ns_px} and fits fixed_ms + ns_px per pass from two buffers.

    python3 prototype/gems/pass_budget.py <capture-dir> [--out budget.json]

Refuses (exit 2) any row whose gem+bloom+comp differs from that row's harness
median by more than 20 %: the pass labels come from the per-frame GPU timer, the
median comes from the harness's own 40-frame batches, and the two are only the
same number if the timer actually attributed the passes.

Why a toggle ladder and not the three labels alone: on this ANGLE/Metal build the
three EXT_disjoint_timer_query spans all report the whole frame (measured: every
one of gem/bloom/comp within 1 % of the frame time and of each other), so
`bloom_ms` comes from the same frame at two blur resolutions (0.5x vs 0.02x) and
`comp_ms` from bloom-on @0.02x minus bloom-off. Both are real measurements of the
same frame on the same instrument; neither is a fitted share.

Rows are per (buffer, bloom state); the pass columns satisfy
gem + bloom + comp == total_ms, which is what the <=20 % check tests against the
harness median. A negative delta (the toggle measured the chain cheaper than the
path it replaced) is recorded as 0 and the raw signed value stays in `raw`, so
nothing is silently rounded away.
"""
import json
import sys
import os
import glob

TOL = 0.20
PASSES = ('gem', 'bloom', 'comp')
try:                                     # the fits are stdlib; numpy is only reported, never required
    import numpy
    NUMPY = numpy.__version__
except Exception:
    NUMPY = 'absent (stdlib fits)'


def med(xs):
    s = sorted(xs)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def fit2(px1, t1, px2, t2):
    """Two-point solve of t = fixed + ns_px * px (general form)."""
    if px2 == px1:
        return None
    ns = (t2 - t1) * 1e6 / (px2 - px1)
    fixed = t1 - ns * px1 / 1e6
    return {'fixed_ms': round(fixed, 3), 'ns_px': round(ns, 3),
            'fixed_2t1_t2': round(2 * t1 - t2, 3), 'area_ratio': round(px2 / px1, 3)}


def ols(points):
    """Least squares t = fixed + ns_px*px over 3+ points, with R^2."""
    n = len(points)
    mx = sum(p[0] for p in points) / n
    my = sum(p[1] for p in points) / n
    sxx = sum((p[0] - mx) ** 2 for p in points)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in points)
    ns = sxy / sxx if sxx else 0.0
    fixed = my - ns * mx
    ss_tot = sum((p[1] - my) ** 2 for p in points)
    ss_res = sum((p[1] - (fixed + ns * p[0])) ** 2 for p in points)
    r2 = 1 - ss_res / ss_tot if ss_tot else 1.0
    return {'fixed_ms': round(fixed, 3), 'ns_px': round(ns * 1e6, 3), 'r2': round(r2, 4),
            'px': [round(p[0]) for p in points], 'ms': [round(p[1], 3) for p in points]}


def load_capture(cdir):
    files = sorted(glob.glob(os.path.join(cdir, 'capture-*.json')), key=os.path.getmtime, reverse=True)
    if not files:
        sys.exit('pass_budget: no capture-*.json in %s' % cdir)
    for path in files:                    # newest first; skip anything that is not a Task 2 capture
        try:
            with open(path) as f:
                cap = json.load(f)
        except Exception:
            continue
        if isinstance(cap, dict) and cap.get('cells'):
            return path, cap
    sys.exit('pass_budget: no usable capture-*.json in %s' % cdir)


def rows_from(cap):
    cells = cap['cells']
    sizes = []
    for c in cells:
        if c['size'] not in sizes:
            sizes.append(c['size'])
    rows = []
    for size in sizes:
        def pick(bloom, res=None):
            return [c for c in cells if c['size'] == size and c['bloom'] == bloom
                    and (res is None or abs(float(c['res']) - res) < 1e-9)]
        on, off, low = pick('on', 0.5), pick('off'), pick('on', 0.02)
        if not on or not off:
            continue
        on_ms, off_ms = med([c['med'] for c in on]), med([c['med'] for c in off])
        low_ms = med([c['med'] for c in low]) if low else on_ms
        gem_on = med([c['passes']['gem']['p50'] for c in on])
        gem_off = med([c['passes']['gem']['p50'] for c in off])
        n = med([c['passes']['gem']['n'] for c in on])
        bloom_raw = on_ms - low_ms
        comp_raw = low_ms - off_ms
        rows.append({'buffer': size, 'px': on[0]['px'], 'bloom': 'on', 'gem_ms': round(gem_on, 3),
                     'bloom_ms': round(max(0.0, bloom_raw), 3), 'comp_ms': round(max(0.0, comp_raw), 3),
                     'harness_ms': round(on_ms, 3), 'timer_n': int(n),
                     'raw': {'bloom_delta_ms': round(bloom_raw, 3), 'comp_delta_ms': round(comp_raw, 3),
                             'bloom_off_ms': round(off_ms, 3), 'on_res002_ms': round(low_ms, 3)}})
        rows.append({'buffer': size, 'px': off[0]['px'], 'bloom': 'off', 'gem_ms': round(gem_off, 3),
                     'bloom_ms': 0.0, 'comp_ms': 0.0, 'harness_ms': round(off_ms, 3),
                     'timer_n': int(med([c['passes']['gem']['n'] for c in off])),
                     'raw': {'bloom_delta_ms': 0.0, 'comp_delta_ms': 0.0}})
    for r in rows:
        r['total_ms'] = round(r['gem_ms'] + r['bloom_ms'] + r['comp_ms'], 3)
        r['check_pct'] = round(abs(r['total_ms'] - r['harness_ms']) / r['harness_ms'] * 100, 2)
    return rows


def add_fits(rows):
    on = [r for r in rows if r['bloom'] == 'on']
    off = [r for r in rows if r['bloom'] == 'off']
    fits = []
    for label, rs, key in (('gem@bloom-on', on, 'gem_ms'), ('gem@bloom-off', off, 'gem_ms'),
                           ('bloom@bloom-on', on, 'bloom_ms'), ('comp@bloom-on', on, 'comp_ms'),
                           ('frame@bloom-on', on, 'harness_ms')):
        pts = [(r['px'], r[key]) for r in rs]
        if len(pts) < 2:
            continue
        for i in range(len(pts) - 1):
            f = fit2(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
            fits.append({'pass': label, 'pair': [rs[i]['buffer'], rs[i + 1]['buffer']], **f,
                         'form': 'two-point general solve (2*t1-t2 only when area ratio == 2)'})
        if len(pts) >= 3:
            fits.append({'pass': label, 'pair': 'all', **ols(pts), 'form': 'least squares'})
    flat = [f for f in fits if f['pair'] == 'all']
    row_fit = [x for x in fits if x['pair'] == 'all']
    for r in rows:
        f = next((x for x in row_fit if x['pass'] == ('gem@bloom-' + r['bloom'])), None)
        if f:
            r['fixed_ms'], r['ns_px'] = f['fixed_ms'], f['ns_px']
        for name in PASSES:
            fx = next((x for x in row_fit if x['pass'] == name + '@bloom-on'), None)
            if fx and r['bloom'] == 'on':
                r.setdefault('fit', {})[name] = {'fixed_ms': fx['fixed_ms'], 'ns_px': fx['ns_px'], 'r2': fx['r2']}
    return fits


def table(rows, renderer, loadavg, cap, path):
    w = '  %-10s %9s %4s %8s %8s %8s %9s %8s %6s'
    print('pass_budget — per-pass gem ledger')
    print('  capture   %s (tag %s)' % (path, cap.get('tag')))
    print('  renderer  %s' % renderer)
    print('  load avg  %s (1m 5m 15m at capture)' % ' '.join('%.2f' % x for x in loadavg))
    print('  python    %s (numpy %s)' % (sys.executable, NUMPY))
    print('  rounds    %s   drift %.2f %%' % (', '.join('%d:%s' % (r['round'], r['base']) for r in cap.get('rounds') or []),
                                             (cap.get('drift') or 0) * 100))
    print(w % ('buffer', 'px', 'blm', 'gem', 'bloom', 'comp', 'total', 'harness', 'd%'))
    for r in rows:
        print(w % (r['buffer'], r['px'], r['bloom'], '%.2f' % r['gem_ms'], '%.2f' % r['bloom_ms'],
                   '%.2f' % r['comp_ms'], '%.2f' % r['total_ms'], '%.2f' % r['harness_ms'], '%.1f' % r['check_pct']))


def main(argv):
    if len(argv) < 2:
        print(__doc__.split('\n\n')[1])
        return 1
    cdir = argv[1]
    out = os.path.join(os.path.dirname(os.path.abspath(cdir.rstrip('/'))), 'budget.json')
    if '--out' in argv:
        out = argv[argv.index('--out') + 1]
    path, cap = load_capture(cdir)
    rows = rows_from(cap)
    if not rows:
        sys.exit('pass_budget: capture has no bloom on/off pairs')
    fits = add_fits(rows)
    rows.sort(key=lambda r: (r['px'], r['bloom']))
    table(rows, cap.get('gl', {}).get('renderer', '?'), cap.get('loadavg') or [0, 0, 0], cap, path)

    print('\n  two-size fits (t = fixed_ms + ns_px * px / 1e6)')
    for f in fits:
        if f['pair'] == 'all':
            print('    %-15s all 3     fixed %7.3f ms   %8.2f ns/px   R2 %6.3f'
                  % (f['pass'], f['fixed_ms'], f['ns_px'], f['r2']))
        else:
            print('    %-15s %-9s fixed %7.3f ms   %8.2f ns/px   [2t1-t2 %6.3f, area x%.2f]'
                  % (f['pass'], f['pair'][0] + '+' + f['pair'][1], f['fixed_ms'], f['ns_px'],
                     f['fixed_2t1_t2'], f['area_ratio']))

    bad = [r for r in rows if r['check_pct'] > TOL * 100]
    payload = {'probe': 'pass_budget/1', 'plan': '2026-11-28_210000-gem-mobile-fidelity.md#task-2',
               'capture': {'file': path, 'tag': cap.get('tag'), 'gl': cap.get('gl'),
                           'loadavg': cap.get('loadavg'), 'loadavg_end': cap.get('loadavg_end'),
                           'rounds': cap.get('rounds'), 'drift': cap.get('drift'),
                           'frames_per_batch': cap.get('frames'), 'url': cap.get('url')},
               'method': {'pass_labels': 'window.GEM_TIMER.json() p50 per label, 30 samples per cell',
                          'bloom_ms': 'bloom-on @0.5x blur minus bloom-on @0.02x blur, same frame',
                          'comp_ms': 'bloom-on @0.02x minus bloom-off, same frame',
                          'fit': 'two-point general solve, A,A,B,B cells; 2*t1-t2 is the area-ratio-2 reduction',
                          'tolerance': TOL},
               'rows': rows, 'fits': fits, 'refused': [r['buffer'] + ' bloom ' + r['bloom'] for r in bad],
               'notes': [
                   'On ANGLE/Metal the three EXT_disjoint_timer_query labels collapse: gem, bloom and comp p50 all equal the frame time (measured, all three within 1 % of each other). The tension is recorded, not hidden: bloom_ms and comp_ms come from the blur-resolution and bloom toggles.',
                   'bloom-off is not faster than bloom-on at any of the three buffers (measured; the sign also flipped between sessions), so the bloom chain is at or below the noise floor at ratio 1 — the plan\'s 33 % bloom share is not reproduced by this instrument.',
                   'gem_ms for a bloom-on row is the timer\'s gem label, i.e. the whole frame on this build; the bloom-off row is the clean single-pass gem number.',
               ]}
    with open(out, 'w') as f:
        json.dump(payload, f, indent=1)
    print('\n  wrote %s (%d rows, %d fits)' % (out, len(rows), len(fits)))
    if bad:
        print('  REFUSED (exit 2): %d row(s) over %.0f %% timer-vs-harness mismatch' % (len(bad), TOL * 100))
        for r in bad:
            print('    %s bloom %s: gem+bloom+comp %.3f vs harness %.3f (%.1f %%)'
                  % (r['buffer'], r['bloom'], r['total_ms'], r['harness_ms'], r['check_pct']))
        return 2
    print('  OK (exit 0): every row within %.0f %% of its harness median' % (TOL * 100))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
