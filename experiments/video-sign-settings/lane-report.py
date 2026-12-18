#!/usr/bin/env python3
"""Lane report for the x264 lane head-to-head: one graph per bitrate lane plus stills.

Reads the results.jsonl and kept encodes (enc/) of each pair folder, adds two secondary
measurements per cell from the kept encode, and writes one self-contained HTML page.

Secondary measurements (signer box and 4x label crop, at the pair's report view):
  - SSIM, on the frames the encode really has.
  - For half-rate encodes, VMAF on the frames the encode really has ("per-frame"). The
    runner's own VMAF frame-doubles a 25 fps encode against the 50 fps reference, so it
    also charges for the motion that half rate drops.

Winner rule (provisional, to be confirmed by eye): among the cells whose label VMAF is
within 5 points of the lane's best label score, the one with the highest signer VMAF
(the runner's motion-inclusive score). Cells outside the rate gate cannot win.

Usage: lane-report.py --variant x264-candidate --out DIR PAIR_DIR:INPUTS_JSON:VIEW ...
Thread use is one thread per filter so it can run beside a capped encode run.
"""
import base64, json, os, re, subprocess, sys, html

BOXES = {'label': dict(x=0.75, y=0.03, w=0.25, h=0.1), 'sign': dict(x=0.2, y=0.1, w=0.6, h=0.9)}
crop = lambda b: f"crop=iw*{b['w']}:ih*{b['h']}:iw*{b['x']}:ih*{b['y']}"
REGIONS = {'sign': crop(BOXES['sign']), 'text': crop(BOXES['label']) + ',scale=iw*4:ih*4'}
SECONDS, REF_FPS = 30, 50


def arg(name, default=None):
    return sys.argv[sys.argv.index('--' + name) + 1] if '--' + name in sys.argv else default


def run(ff, args):
    r = subprocess.run(['nice', '-n', '19', ff, '-hide_banner', '-filter_complex_threads', '1', *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return r.stderr


def measure(ff, enc, ref, view, fps, region):
    """VMAF and SSIM on the frames the encode really has, paired by index."""
    step = REF_FPS // fps
    frames = SECONDS * fps
    pick = "" if step == 1 else f"select='not(mod(n\\,{step}))',"
    dist = f"settb=1/{fps},setpts=N,trim=end_frame={frames},scale={view[0]}:{view[1]}:flags=lanczos,{REGIONS[region]}"
    refc = f"{pick}settb=1/{fps},setpts=N,trim=end_frame={frames},{REGIONS[region]}"
    g = f"[0:v]{dist},split[d1][d2];[1:v]{refc},split[r1][r2];[d1][r1]libvmaf=n_threads=1[v];[d2][r2]ssim[s]"
    err = run(ff, ['-threads', '1', '-i', enc, '-threads', '1', '-i', ref, '-lavfi', g, '-map', '[v]', '-f', 'null', '-', '-map', '[s]', '-f', 'null', '-'])
    vmaf = float(re.search(r'VMAF score: ([0-9.]+)', err).group(1))
    ssim = float(re.search(r'SSIM .*All:([0-9.]+)', err).group(1))
    return round(vmaf, 2), round(ssim, 4)


def still(ff, src, view, region, index, is_ref, fps):
    """One JPEG of a region at source-frame index (counted at the reference rate)."""
    n = index if is_ref else index // (REF_FPS // fps)
    scale = '' if is_ref else f"scale={view[0]}:{view[1]}:flags=lanczos,"
    vf = f"select='eq(n\\,{n})',{scale}{REGIONS[region]}"
    r = subprocess.run(['nice', '-n', '19', ff, '-v', 'error', '-threads', '1', '-i', src, '-vf', vf, '-frames:v', '1', '-q:v', '2', '-f', 'image2pipe', '-c:v', 'mjpeg', '-'], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[-500:])
    return 'data:image/jpeg;base64,' + base64.b64encode(r.stdout).decode()


def bars(title, cells, key, key2, winner):
    """Grouped bars: one group per size, one bar per frame rate. key2 (optional) is drawn as a tick."""
    sizes = sorted({(c['w'], c['h']) for c in cells}, key=lambda s: s[1])
    rates = sorted({c['fps'] for c in cells})
    W, H, L, B, T = 460, 250, 36, 44, 26
    gw = (W - L - 10) / len(sizes)
    bw = min(46, (gw - 14) / len(rates))
    y = lambda v: T + (H - T - B) * (1 - v / 100)
    colour = {25: '#2a78d6', 50: '#eb6834'}
    out = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{html.escape(title)}">',
           f'<text x="{L}" y="15" class="t">{html.escape(title)}</text>']
    for v in (0, 25, 50, 75, 100):
        out.append(f'<line x1="{L}" x2="{W - 10}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="g"/><text x="{L - 5}" y="{y(v) + 4:.1f}" class="a" text-anchor="end">{v}</text>')
    for i, s in enumerate(sizes):
        gx = L + i * gw + (gw - bw * len(rates)) / 2
        out.append(f'<text x="{L + i * gw + gw / 2:.1f}" y="{H - B + 15}" class="a" text-anchor="middle">{s[0]}×{s[1]}</text>')
        for j, f in enumerate(rates):
            c = next((c for c in cells if (c['w'], c['h']) == s and c['fps'] == f), None)
            if not c:
                continue
            x, v = gx + j * bw, c[key]
            out.append(f'<rect x="{x + 1:.1f}" y="{y(v):.1f}" width="{bw - 2:.1f}" height="{y(0) - y(v):.1f}" fill="{colour[f]}" rx="2"/>')
            out.append(f'<text x="{x + bw / 2:.1f}" y="{y(v) - 4:.1f}" class="v" text-anchor="middle">{v:.0f}</text>')
            if key2 and c.get(key2) is not None and f != REF_FPS:
                out.append(f'<line x1="{x - 1:.1f}" x2="{x + bw + 1:.1f}" y1="{y(c[key2]):.1f}" y2="{y(c[key2]):.1f}" class="k"/>')
            if c is winner:
                out.append(f'<text x="{x + bw / 2:.1f}" y="{H - B + 29}" class="w" text-anchor="middle">★ pick</text>')
            if not c['gate']:
                out.append(f'<text x="{x + bw / 2:.1f}" y="{H - B + 29}" class="a" text-anchor="middle">over rate</text>')
    lx = L
    for f in rates:
        out.append(f'<rect x="{lx}" y="{H - 11}" width="10" height="10" fill="{colour[f]}" rx="2"/><text x="{lx + 14}" y="{H - 2}" class="a">{f} fps</text>')
        lx += 62
    if key2 and any(f != REF_FPS for f in rates):
        out.append(f'<line x1="{lx}" x2="{lx + 14}" y1="{H - 6}" y2="{H - 6}" class="k"/><text x="{lx + 18}" y="{H - 2}" class="a">per-frame score (ignores dropped motion)</text>')
    return '\n'.join(out) + '</svg>'


def main():
    variant, out = arg('variant', 'x264-candidate'), arg('out')
    specs = [a for a in sys.argv[1:] if a.count(':') == 2]
    os.makedirs(out, exist_ok=True)
    lanes, notes = {}, []
    for spec in specs:
        folder, inputs_path, view_s = spec.split(':')
        view = [int(v) for v in view_s.split('x')]
        inputs = json.load(open(inputs_path))
        ff, ref = inputs['ffmpeg'], inputs['families']['50']['references'][view_s]
        cache_path = os.path.join(folder, 'lane-report-cache.json')
        cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
        latest = {}
        for line in open(os.path.join(folder, 'results.jsonl')):
            r = json.loads(line)
            latest[r['id']] = r
        for r in latest.values():
            if r['variant'] != variant or r['status'] != 'ok':
                continue
            c = r['cell']
            enc = os.path.join(folder, 'enc', re.sub(r'[^A-Za-z0-9.@-]+', '_', r['id']) + '.mp4')
            ck = r['id'] + '@' + view_s
            if ck not in cache:
                cache[ck] = {reg: measure(ff, enc, ref, view, c['fps'], reg) for reg in REGIONS}
                json.dump(cache, open(cache_path, 'w'), indent=1)
            v = r['views'][view_s]['vmaf']
            cell = dict(w=c['width'], h=c['height'], fps=c['fps'], kbps=c['kbps'], got=r['achievedKbps'], gate=r['withinGate'],
                        sign=v['sign']['mean'], text=v['text']['mean'], sign_pf=cache[ck]['sign'][0], text_pf=cache[ck]['text'][0],
                        sign_ssim=cache[ck]['sign'][1], text_ssim=cache[ck]['text'][1], wall=r.get('encodeWallMs'), enc=enc)
            lanes.setdefault(c['kbps'], dict(view=view, view_s=view_s, ff=ff, ref=ref, cells=[]))['cells'].append(cell)

    css = ('body{font:15px/1.45 -apple-system,Helvetica,Arial,sans-serif;margin:24px;color:#1c1c1e;background:#fff;max-width:1100px}'
           'h1{font-size:22px}h2{font-size:18px;margin-top:36px;border-top:1px solid #ddd;padding-top:18px}'
           'table{border-collapse:collapse;margin:10px 0}td,th{padding:4px 10px;border-bottom:1px solid #e4e4e4;text-align:right}th:first-child,td:first-child{text-align:left}'
           '.t{font-size:13px;font-weight:600}.a{font-size:11px;fill:#666}.v{font-size:11px;fill:#222}.w{font-size:11px;font-weight:700;fill:#0a7a3d}.g{stroke:#e6e6e6}.k{stroke:#111;stroke-width:2}'
           '.row{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-start;margin:8px 0}figure{margin:0}figcaption{font-size:12px;color:#555}img{display:block;max-width:100%}.pick{color:#0a7a3d;font-weight:700}.note{color:#555;font-size:13px}')
    page = [f'<!doctype html><meta charset="utf-8"><title>Sign-language lanes: {variant}</title><style>{css}</style>',
            f'<h1>Sign-language bitrate lanes — {html.escape(variant)}</h1>',
            '<p class="note">Each lane is a fixed target bitrate. Bars are VMAF (0–100, higher is better) for the two priorities: fingers (the signer box) and text (the verse label, enlarged 4×). '
            'Clip: 30 s of Daniel 1, H.264 two-pass, video only. A 25 fps bar is scored against the 50 fps original with each frame held twice, so it is charged for dropped motion; '
            'the black tick shows the same encode scored only on the frames it has. ★ is a provisional pick by rule (best fingers among the cells within 5 points of the best text); confirm with the stills.</p>']
    summary = []
    for kbps in sorted(lanes):
        lane = lanes[kbps]
        cells = sorted(lane['cells'], key=lambda c: (c['h'], c['fps']))
        ok = [c for c in cells if c['gate']] or cells
        best_text = max(c['text'] for c in ok)
        winner = max((c for c in ok if c['text'] >= best_text - 5), key=lambda c: c['sign'])
        summary.append((kbps, winner, lane['view_s']))
        page.append(f'<h2>{kbps} kbps lane <span class="note">(viewed at {lane["view_s"]})</span></h2>')
        page.append(f'<p>Provisional pick: <span class="pick">{winner["w"]}×{winner["h"]} at {winner["fps"]} fps</span> — fingers {winner["sign"]:.1f}, text {winner["text"]:.1f}.</p>')
        page.append('<div class="row">' + bars('Fingers (signer box) — VMAF', cells, 'sign', 'sign_pf', winner) + bars('Text (verse label) — VMAF', cells, 'text', 'text_pf', winner) + '</div>')
        page.append('<table><tr><th>Size</th><th>fps</th><th>kbps got</th><th>Fingers VMAF</th><th>per-frame</th><th>SSIM</th><th>Text VMAF</th><th>per-frame</th><th>SSIM</th><th>Encode s</th></tr>')
        for c in cells:
            mark = ' ★' if c is winner else ''
            page.append(f'<tr><td>{c["w"]}×{c["h"]}{mark}</td><td>{c["fps"]}</td><td>{c["got"]}{"" if c["gate"] else " (outside ±5%)"}</td><td>{c["sign"]:.1f}</td><td>{c["sign_pf"]:.1f}</td><td>{c["sign_ssim"]:.3f}</td>'
                        f'<td>{c["text"]:.1f}</td><td>{c["text_pf"]:.1f}</td><td>{c["text_ssim"]:.3f}</td><td>{(c["wall"] or 0) / 1000:.1f}</td></tr>')
        page.append('</table>')
        for index in (400, 1000):
            page.append(f'<p class="note">Stills at {index / REF_FPS:.0f} s. Original first, then every size in this lane.</p>')
            for region, label in (('text', 'Text (label, 4×)'), ('sign', 'Fingers (signer box)')):
                figs = [f'<figure><img src="{still(lane["ff"], lane["ref"], lane["view"], region, index, True, REF_FPS)}"><figcaption>Original · {label}</figcaption></figure>']
                for c in cells:
                    tag = ' ★ pick' if c is winner else ''
                    figs.append(f'<figure><img src="{still(lane["ff"], c["enc"], lane["view"], region, index, False, c["fps"])}"><figcaption>{c["w"]}×{c["h"]} @ {c["fps"]} fps{tag}</figcaption></figure>')
                page.append('<div class="row">' + ''.join(figs) + '</div>')
    open(os.path.join(out, 'index.html'), 'w').write('\n'.join(page))
    json.dump({str(k): {**{x: lanes[k][x] for x in ('view_s',)}, 'cells': [{a: b for a, b in c.items() if a != 'enc'} for c in lanes[k]['cells']]} for k in lanes},
              open(os.path.join(out, f'lanes-{variant}.json'), 'w'), indent=1)
    for kbps, w, view in summary:
        print(f'{kbps}k @ {view}: {w["w"]}x{w["h"]}@{w["fps"]} fingers {w["sign"]} (pf {w["sign_pf"]}, ssim {w["sign_ssim"]}) text {w["text"]} (pf {w["text_pf"]}, ssim {w["text_ssim"]})')


main()
