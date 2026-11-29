#!/usr/bin/env python3
"""proxy_verify.py — Task 22 proxy re-measure on the resolved tier configs.

Runs the existing prototype/gems/mobile-cost.mjs on an isolated headless Chrome
at the two tier drawing buffers (465x608 for entry and mid, 620x810 for the high
control), splits each proxy median into a marginal fill term and a per-render
fixed term, and projects each row onto the phone:

    phone_ms = fill_ms * mult + 3.2 ms

The 3.2 ms is the measured handset `js` reading (plan Task 22); the multiplier
comes from tiers.json (entry 89, mid 7, high 1).  A row prints PASS or the exact
"X ms short" against 33 / 16.7 / 8 ms.  The entry row is expected to miss.

The sprite opt-in (?gemsprite=1) is measured at the entry buffer and reported
separately.  It never changes the entry verdict: the Task 16 composite rejected
the sprite and the entry tier ships the live march.

    python3 prototype/gems/proxy_verify.py [--work DIR] [--out FILE]

The script starts its own Vite lane server on 127.0.0.1:5196 --strictPort, never
touches :5173, and kills the server and every Chrome it spawned before exiting.
Exit 0 once the table is printed (even if a verdict is FAIL); 2 on setup failure.
"""
import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TIERS = REPO / '.hermes/evals/2026-11-28-gem-mobile-fidelity/tiers.json'
BUDGET = REPO / '.hermes/evals/2026-11-28-gem-mobile-fidelity/budget.json'
OUT_DEFAULT = REPO / '.hermes/evals/2026-11-28-gem-mobile-fidelity/proxy.json'
WORK_DEFAULT = Path('/Users/irfan/.hermes/cache/scratch/gemrad-r1/proxy22')
HARNESS = REPO / 'prototype/gems/mobile-cost.mjs'
PORT = 5196
URL = 'http://127.0.0.1:%d/gallery.html' % PORT
PHONE_FIXED_MS = 3.2
CPU = 4
DRIFT_LIMIT = 0.20
SIZES_ANCHOR = 'const SIZES = [[812, 356], [786, 1000], [1179, 1500]];'
RENDER_ANCHOR = 'planes: m.uniforms.uCount.value, out };'
RENDER_PATCH = ("planes: m.uniforms.uCount.value, sprite: (window.GEM_SPRITE && GEM_SPRITE.stat) "
                "? GEM_SPRITE.stat() : null, renderer: (() => { const e = gl.getExtension("
                "'WEBGL_debug_renderer_info'); return e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) "
                ": gl.getParameter(gl.RENDERER); })(), out };")


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')


def loadavg():
    return [round(x, 2) for x in os.getloadavg()]


def port_open(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.3)
    try:
        return s.connect_ex(('127.0.0.1', port)) == 0
    finally:
        s.close()


def http_ok(url, timeout=1.0):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def chrome_pids():
    out = subprocess.run(['ps', '-axo', 'pid=,command='], capture_output=True, text=True).stdout
    pids = set()
    for line in out.splitlines():
        line = line.strip()
        if not line or 'gem-cost-' not in line:
            continue
        try:
            pids.add(int(line.split(None, 1)[0]))
        except (ValueError, IndexError):
            pass
    return pids


def stop_group(proc, name, verbose=True):
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=6)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=4)
    if verbose:
        print('  stopped %s (exit %s)' % (name, proc.returncode))


def run_harness(script, url, capdir, timeout=300):
    """One mobile-cost launch; returns the parsed report plus timing metadata."""
    capdir.mkdir(parents=True, exist_ok=True)
    cmd = ['node', str(script), '--url', url, '--cpu', str(CPU), '--out', str(capdir)]
    la0 = loadavg()
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=str(script.parent), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise RuntimeError('harness timeout after %ss: %s' % (timeout, ' '.join(cmd)))
    la1 = loadavg()
    dur = time.time() - t0
    if proc.returncode != 0:
        raise RuntimeError('harness exit %s: %s\n%s' % (proc.returncode, ' '.join(cmd), stderr[-1500:]))
    report = json.loads((capdir / 'mobile-cost.json').read_text())
    return report, {'cmd': cmd, 'command': ' '.join(cmd), 'exit': proc.returncode,
                    'loadavg_before': la0, 'loadavg_after': la1, 'seconds': round(dur, 1),
                    'stdout_tail': stdout[-600:]}


def pick(report):
    row = report['rows']['full']['out'][0]
    runs = sorted(row['runs'])
    span = (runs[-1] - runs[0]) / runs[0] if runs[0] > 0 else 0.0
    return {'size': row['size'], 'ms': row['ms'], 'runs': runs, 'span': span,
            'bloom': report['rows']['full'].get('bloom'),
            'renderer': report['rows']['full'].get('renderer') or 'unreported',
            'sprite_state': report['rows']['full'].get('sprite'),
            'fold': report['rows']['full'].get('fold')}


def measure(script, url, capdir, label, drift_check=True):
    """Measure one config; discard and repeat once if the batch span exceeds 20 %."""
    attempts = []
    for attempt in (1, 2):
        rep, meta = run_harness(script, url, capdir / ('try%d' % attempt))
        got = pick(rep)
        attempts.append({'attempt': attempt, 'ms': got['ms'], 'runs': got['runs'],
                         'span': round(got['span'], 4), 'loadavg_before': meta['loadavg_before'],
                         'loadavg_after': meta['loadavg_after']})
        if not drift_check:
            return got, meta, attempts, False
        if got['span'] <= DRIFT_LIMIT:
            if attempt == 2:
                print('  %s: repeat kept (span %.1f %% inside limit)' % (label, 100 * got['span']))
            return got, meta, attempts, False
        if attempt == 1:
            print('  %s: batch span %.1f %% > 20 %%, discarding and repeating once'
                  % (label, 100 * got['span']))
    print('  %s: repeat span still %.1f %% > 20 %%; recording the repeat and saying so'
          % (label, 100 * got['span']))
    return got, meta, attempts, True


def build_scripts(work, sizes):
    src = HARNESS.read_text()
    if SIZES_ANCHOR not in src:
        raise RuntimeError('SIZES anchor not found in %s' % HARNESS)
    if RENDER_ANCHOR not in src:
        raise RuntimeError('renderer anchor not found in %s' % HARNESS)
    nm = work / 'node_modules'
    if not nm.exists():
        nm.symlink_to(REPO / 'node_modules', target_is_directory=True)
    scripts = {}
    for w, h in sizes:
        body = src.replace(SIZES_ANCHOR, 'const SIZES = [[%d, %d]];' % (w, h))
        body = body.replace(RENDER_ANCHOR, RENDER_PATCH)
        path = work / ('mobile-cost-%dx%d.mjs' % (w, h))
        path.write_text(body)
        if 'const SIZES = [[%d, %d]];' % (w, h) not in body:
            raise RuntimeError('scratch harness SIZES patch failed for %dx%d' % (w, h))
        scripts[(w, h)] = path
    return scripts


def ledger_fit():
    """Fallback slope from Task 2's budget ledger (bloom-on gem pass, all 3 buffers)."""
    data = json.loads(BUDGET.read_text())
    for f in data.get('fits', []):
        if f.get('pass') == 'gem@bloom-on' and f.get('pair') == 'all':
            return {'fixed_ms': f['fixed_ms'], 'ns_px': f['ns_px'], 'r2': f.get('r2'),
                    'source': 'budget.json fits gem@bloom-on all (fallback)'}
    return None


def settle_fit(t465, px1, t620, px2):
    ns_run = (t620 - t465) * 1e6 / (px2 - px1)
    fixed_run = t465 - ns_run * px1 / 1e6
    two_point = {'fixed_ms': round(fixed_run, 3), 'ns_px': round(ns_run, 3)}
    fb = ledger_fit()
    if fb and fb['ns_px'] > 1.0:
        ns = fb['ns_px']
        anchor = t465 - ns * px1 / 1e6          # per-render submission, from today's 465x608 median
        pred620 = anchor + ns * px2 / 1e6
        resid = (t620 - pred620) / pred620 if pred620 else 1.0
        if -1.0 <= anchor <= t465 and abs(resid) <= 0.10:
            return {'fixed_ms': round(anchor, 3), 'ns_px': round(ns, 3),
                    'method': ('marginal ns/px from budget.json 3-buffer bloom-on fit '
                               '(R2 %s), fixed term anchored to this run at 465x608' % fb.get('r2')),
                    'run_two_point': two_point,
                    'high_control': {'measured_ms': t620, 'predicted_ms': round(pred620, 3),
                                     'residual_pct': round(100 * resid, 1)}}
    if ns_run > 1.0 and -1.0 <= fixed_run <= t465:
        return {'fixed_ms': round(fixed_run, 3), 'ns_px': round(ns_run, 3),
                'method': 'two-point solve on this run (ledger slope unusable)',
                'run_two_point': two_point,
                'high_control': {'measured_ms': t620, 'predicted_ms': t620, 'residual_pct': 0.0}}
    raise RuntimeError('no usable fit: run two-point %.2f ns/px fixed %.2f ms; ledger %s'
                       % (ns_run, fixed_run, fb))


def row(tier, got, px, fill_ms, mult, target, fixed_ms=PHONE_FIXED_MS):
    projected = fill_ms * mult + fixed_ms
    short = projected - target
    return {'tier': tier, 'buffer': got['size'], 'px': px, 'proxy_ms': got['ms'],
            'proxy_runs': got['runs'], 'fill_ms': round(fill_ms, 3), 'mult': mult,
            'fixed_phone_ms': fixed_ms, 'projected_ms': round(projected, 2),
            'target_ms': target, 'verdict': 'PASS' if projected <= target else 'FAIL',
            'ms_short': round(short, 1) if short > 0 else 0.0,
            'drift_span_pct': round(100 * got['span'], 1),
            'renderer': got['renderer'], 'bloom': got['bloom']}


def fmt_row(r, note=''):
    verdict = r['verdict']
    if r['verdict'] == 'FAIL':
        verdict = 'FAIL — %.1f ms short' % r['ms_short']
    return ('  %-7s %-9s %8.3f %5s %8.3f %7.2f %9.2f %8s  %-22s %s'
            % (r['tier'], r['buffer'], r['proxy_ms'], r['mult'], r['fill_ms'],
               r['fixed_phone_ms'], r['projected_ms'], r['target_ms'], verdict, note))


def main(argv):
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n')[0])
    ap.add_argument('--work', default=str(WORK_DEFAULT))
    ap.add_argument('--out', default=str(OUT_DEFAULT))
    ns = ap.parse_args(argv)
    work = Path(ns.work)
    out = Path(ns.out)
    work.mkdir(parents=True, exist_ok=True)

    tiers = json.loads(TIERS.read_text())['tiers']
    ebb, hbb = tiers['entry']['drawing_buffer'], tiers['high']['drawing_buffer']
    px_entry = ebb['w'] * ebb['h']
    px_high = hbb['w'] * hbb['h']
    size_entry, size_high = (ebb['w'], ebb['h']), (hbb['w'], hbb['h'])
    head = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=str(REPO),
                          capture_output=True, text=True).stdout.strip()
    if port_open(PORT):
        print('proxy_verify: 127.0.0.1:%d is already in use; refusing to touch it' % PORT)
        return 2

    print('proxy_verify — Task 22 re-measure')
    print('  repo      %s (%s)' % (REPO, head))
    print('  python    %s' % sys.executable)
    print('  work      %s' % work)
    print('  load avg  %s (1m 5m 15m before capture)' % ' '.join('%.2f' % x for x in loadavg()))

    pre_chrome = chrome_pids()
    server = None
    passed = False
    rows = []
    sprite = None
    fit = None
    measurements = {}
    try:
        scripts = build_scripts(work, [size_entry, size_high])
        log_path = work / 'vite-5196.log'
        log = open(log_path, 'w')
        server = subprocess.Popen([str(REPO / 'node_modules/.bin/vite'), '--host', '127.0.0.1',
                                   '--port', str(PORT), '--strictPort'], cwd=str(REPO),
                                  stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        ready = False
        for _ in range(120):
            if server.poll() is not None:
                break
            if http_ok(URL):
                ready = True
                break
            time.sleep(0.5)
        if not ready:
            log.close()
            tail = log_path.read_text()[-1200:]
            raise RuntimeError('vite :%d did not serve %s\n%s' % (PORT, URL, tail))
        print('  server    127.0.0.1:%d --strictPort (pid %d), gallery.html 200' % (PORT, server.pid))

        load_start = loadavg()
        entry_got, entry_meta, entry_tries, entry_noisy = measure(
            scripts[size_entry], URL, work / ('cap-entry-%dx%d' % size_entry), 'entry %dx%d' % size_entry)
        high_got, high_meta, high_tries, high_noisy = measure(
            scripts[size_high], URL, work / ('cap-high-%dx%d' % size_high), 'high %dx%d' % size_high)
        sprite_got, sprite_meta, sprite_tries, sprite_noisy = measure(
            scripts[size_entry], URL + '?gemsprite=1', work / ('cap-sprite-%dx%d' % size_entry),
            'sprite %dx%d' % size_entry)
        load_end = loadavg()

        measurements = {'entry': {'got': entry_got, 'meta': entry_meta, 'tries': entry_tries,
                                  'noisy': entry_noisy},
                        'high': {'got': high_got, 'meta': high_meta, 'tries': high_tries,
                                 'noisy': high_noisy},
                        'sprite': {'got': sprite_got, 'meta': sprite_meta, 'tries': sprite_tries,
                                   'noisy': sprite_noisy}}

        fit = settle_fit(entry_got['ms'], px_entry, high_got['ms'], px_high)
        fill_entry = fit['ns_px'] * px_entry / 1e6
        fill_high = fit['ns_px'] * px_high / 1e6

        rows.append(row('entry', entry_got, px_entry, fill_entry, tiers['entry']['mult'],
                        tiers['entry']['target_ms']))
        rows.append(row('mid', entry_got, px_entry, fill_entry, tiers['mid']['mult'],
                        tiers['mid']['target_ms']))
        rows.append(row('high', high_got, px_high, fill_high, tiers['high']['mult'],
                        tiers['high']['target_ms']))

        # Sprite opt-in: the pass is a 2-triangle quad, not a marginal fill.  Report the
        # measured pass and the same multiplicative projection, but never as the entry row.
        sprite_mult = tiers['entry']['mult']
        sprite_fill_proj = sprite_got['ms'] * sprite_mult
        sprite_phone = sprite_fill_proj + PHONE_FIXED_MS
        sprite = {'buffer': sprite_got['size'], 'proxy_ms': sprite_got['ms'],
                  'proxy_runs': sprite_got['runs'], 'mult': sprite_mult,
                  'fill_projected_ms': round(sprite_fill_proj, 2),
                  'fixed_phone_ms': PHONE_FIXED_MS,
                  'projected_ms': round(sprite_phone, 2),
                  'target_ms': tiers['entry']['target_ms'],
                  'cost_verdict': 'PASS' if sprite_got['ms'] <= 1.0 else 'FAIL',
                  'role': 'opt-in only; NOT the entry verdict (composite rejected the sprite)',
                  'pass_note': 'whole-frame renderer.render with the stone replaced; Task 18 '
                               'measured the isolated overlay pass at 0.04-0.14 ms at 620x810',
                  'sprite_state': sprite_got['sprite_state'],
                  'drift_span_pct': round(100 * sprite_got['span'], 1),
                  'bloom': sprite_got['bloom'], 'renderer': sprite_got['renderer'],
                  'capture': str(work / ('cap-sprite-%dx%d' % size_entry))}

        renderer = entry_got['renderer']
        if high_got['renderer'] != renderer or sprite_got['renderer'] != renderer:
            renderer = '%s (entry) / %s (high) / %s (sprite)' % (
                entry_got['renderer'], high_got['renderer'], sprite_got['renderer'])

        print('  renderer  %s' % renderer)
        print('  fit       fixed %.3f ms + %.2f ns/px (%s)'
              % (fit['fixed_ms'], fit['ns_px'], fit['method']))
        print('  fit/run   two-point this run: fixed %.3f ms + %.2f ns/px'
              % (fit['run_two_point']['fixed_ms'], fit['run_two_point']['ns_px']))
        hc = fit['high_control']
        print('  control   620x810 predicted %.3f ms vs measured %.3f ms (%+.1f %%)'
              % (hc['predicted_ms'], hc['measured_ms'], hc['residual_pct']))
        print('  load end  %s (1m 5m 15m after capture)' % ' '.join('%.2f' % x for x in load_end))
        print('')
        print('  %-7s %-9s %8s %5s %8s %7s %9s %8s  %-22s %s'
              % ('row', 'buffer', 'proxy ms', 'mult', 'fill ms', 'fixed', 'projected', 'target',
                 'verdict', 'note'))
        for r in rows:
            print(fmt_row(r, ''))
        print(fmt_row({'tier': 'sprite', 'buffer': sprite['buffer'], 'proxy_ms': sprite['proxy_ms'],
                       'mult': sprite['mult'], 'fill_ms': sprite['fill_projected_ms'],
                       'fixed_phone_ms': sprite['fixed_phone_ms'], 'projected_ms': sprite['projected_ms'],
                       'target_ms': sprite['target_ms'], 'verdict': 'COST-ONLY',
                       'ms_short': 0.0},
                      'opt-in; entry stays live (composite REJECT)'))
        print('')
        for r in rows:
            if r['verdict'] == 'FAIL':
                print('  %s: %.1f ms short (fill %.3f ms x %d + %.1f ms fixed vs %s ms)'
                      % (r['tier'], r['ms_short'], r['fill_ms'], r['mult'],
                         r['fixed_phone_ms'], r['target_ms']))
            else:
                print('  %s: PASS (fill %.3f ms x %d + %.1f ms fixed = %.2f ms <= %s ms)'
                      % (r['tier'], r['fill_ms'], r['mult'], r['fixed_phone_ms'],
                         r['projected_ms'], r['target_ms']))
        print('  sprite opt-in: %.3f ms whole-frame pass (stone replaced) at %s; projection '
              '%.2f x %d + %.1f = %.2f ms — reported only, entry stays %s (composite rejected the sprite)'
              % (sprite['proxy_ms'], sprite['buffer'], sprite['proxy_ms'], sprite['mult'],
                 PHONE_FIXED_MS, sprite['projected_ms'], rows[0]['verdict']))
        print('  overall   entry %s · mid %s · high control %s'
              % (rows[0]['verdict'], rows[1]['verdict'], rows[2]['verdict']))

        payload = {
            'probe': 'proxy_verify/1',
            'plan': '2026-11-28_210000-gem-mobile-fidelity.md#phase-6',
            'task': 'Task 22 — Proxy re-measure',
            'generated_at': now_iso(),
            'repo_head': head,
            'instrument': {
                'harness': 'prototype/gems/mobile-cost.mjs (scratch copy: SIZES per buffer, '
                           'renderer field added)',
                'renderer': renderer,
                'chrome': 'headless=new, --use-angle=metal, --enable-gpu --ignore-gpu-blocklist',
                'cpu_throttle': CPU,
                'frames_per_batch': 40,
                'batches_per_buffer': 3,
                'pixel_ratio': 1,
                'url': URL,
                'server': 'vite 127.0.0.1:%d --strictPort (owner :5173 untouched)' % PORT,
            },
            'formula': 'phone_ms = fill_ms * mult + 3.2 ms; fill_ms = ns_px * px / 1e6',
            'loadavg': {'start': load_start, 'end': load_end},
            'fit': fit,
            'buffers': {'entry_mid': {'w': 465, 'h': 608, 'px': px_entry},
                        'high': {'w': 620, 'h': 810, 'px': px_high}},
            'rows': rows,
            'sprite': sprite,
            'verdicts': {r['tier']: (r['verdict'] if r['verdict'] == 'PASS'
                                     else 'FAIL — %.1f ms short' % r['ms_short']) for r in rows},
            'captures': {k: {'dir': str(work / ('cap-%s-%s' % (k, v['got']['size']))),
                             'commands': [v['meta']['command']], 'exit': v['meta']['exit'],
                             'seconds': v['meta']['seconds'], 'tries': v['tries'],
                             'loadavg_before': v['meta']['loadavg_before'],
                             'loadavg_after': v['meta']['loadavg_after'],
                             'sprite_state': v['got'].get('sprite_state'),
                             'batch_span_pct': round(100 * v['got']['span'], 1),
                             'discarded_and_repeated': len(v['tries']) > 1,
                             'repeat_still_over_20pct': v['noisy']}
                         for k, v in measurements.items()},
            'notes': [
                'Entry is expected to miss: the tier ships the live march at dpr 1.5 and the '
                'sprite was rejected by the Task 16 composite (weighted 0.4723, vetoes '
                'girdle_band + rim_aliasing). The sprite row is opt-in evidence only.',
                'The 3.2 ms fixed term is the measured handset js reading and is added after '
                'the multiplier; the multiplier acts on fill only.',
                'Every number is an M1 proxy projection, not a handset measurement.',
            ],
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(payload, indent=1) + '\n')
        os.replace(tmp, out)
        print('  wrote     %s' % out)
        passed = True
        return 0
    except Exception as exc:
        print('proxy_verify: FAILED — %s' % exc)
        return 2
    finally:
        stop_group(server, 'vite :%d' % PORT)
        new_chrome = chrome_pids() - pre_chrome
        for pid in sorted(new_chrome):
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if new_chrome:
            time.sleep(0.5)
            for pid in sorted(new_chrome):
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            print('  cleanup   killed %d leftover Chrome process(es)' % len(new_chrome))
        if not port_open(PORT):
            print('  cleanup   127.0.0.1:%d closed' % PORT)
        else:
            print('  cleanup   WARNING 127.0.0.1:%d still listening' % PORT)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
