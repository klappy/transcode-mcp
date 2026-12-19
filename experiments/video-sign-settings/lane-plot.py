#!/usr/bin/env python3
"""Interactive lane plot with a playable sample behind every dot.

Reads a lanes JSON written by lane-report.py and the kept encodes of each pair folder.
For every cell it cuts the first SAMPLE_SECONDS of that exact encode by stream copy (no
re-encode; the encodes have one keyframe, at the start, so the window must start there)
and writes a page folder: index.html plus samples/*.mp4.

Usage: lane-plot.py --lanes LANES.json --variant x264-candidate --ffmpeg FFMPEG --out DIR PAIR_DIR ...
"""
import json, os, subprocess, sys

SAMPLE_SECONDS = 10


def arg(name, default=None):
    return sys.argv[sys.argv.index('--' + name) + 1] if '--' + name in sys.argv else default


# Combined score: weighted average of fingers (frames present), text (frames present), blocking, blur, and fingers with motion penalty.
WEIGHTS = dict(f=40, t=25, b=15, r=10, m=10)
# Floors: fingers >=, text >=, blocking <= x original, blur <= x original. Options for the operator; none is locked.
BANDS = {'strict': (85, 80, 1.4, 1.10), 'middle': (80, 70, 1.6, 1.15), 'lenient': (65, 50, 1.8, 1.20)}


def main():
    lanes_path, variant, ff, out = arg('lanes'), arg('variant', 'x264-candidate'), arg('ffmpeg'), arg('out')
    folders = [a for a in sys.argv[1:] if os.path.isdir(os.path.join(a, 'enc'))]
    os.makedirs(os.path.join(out, 'samples'), exist_ok=True)
    lanes = json.load(open(lanes_path))
    data, total = [], 0
    crops_path = os.path.join(out, 'crops', 'crops.json')
    crops = json.load(open(crops_path)) if os.path.exists(crops_path) else {}  # written by lane-crops.py
    for kbps in sorted(lanes, key=int):
        cells = sorted(lanes[kbps]['cells'], key=lambda c: (c['h'], c['fps']))
        ok = [c for c in cells if c['gate']] or cells
        best_text = max(c['text'] for c in ok)
        pick = max((c for c in ok if c['text'] >= best_text - 5), key=lambda c: c['sign'])
        best_text_pf = max(c['text_pf'] for c in ok)
        pick_pf = max((c for c in ok if c['text_pf'] >= best_text_pf - 5), key=lambda c: c['sign_pf'])
        for c in cells:
            name = f"{variant}_{c['w']}x{c['h']}@{c['fps']}fps@{c['kbps']}k.mp4"
            src = next(p for p in (os.path.join(f, 'enc', name) for f in folders) if os.path.exists(p))
            sample = f"samples/{c['kbps']}k-{c['w']}x{c['h']}-{c['fps']}fps.mp4"
            dst = os.path.join(out, sample)
            if not os.path.exists(dst):
                subprocess.run([ff, '-v', 'error', '-y', '-i', src, '-t', str(SAMPLE_SECONDS), '-c', 'copy', '-an', '-movflags', '+faststart', dst], check=True)
            total += os.path.getsize(dst)
            bh = c.get('block_hands'); base = 1.551 if c['h'] <= 544 else 1.551 + (c['h'] - 544) / 536 * 0.123 if c['h'] <= 1080 else 1.674 + (c['h'] - 1080) / 1080 * 0.252
            c['block_x'] = round(bh / base, 3) if bh else None  # hands-area blockdetect relative to the unencoded original at that size
            c['blur_x'] = round(c['blur_hands'] / (6.583 if lanes[kbps]['view_s'].startswith('960') else 7.557), 3) if c.get('blur_hands') else None  # hands-area blurdetect at view size, relative to the original
            if c.get('block_x') and c.get('blur_x'):
                parts = dict(f=c['sign_pf'], t=c['text_pf'], b=max(0, 100 - (c['block_x'] - 1) * 100), r=max(0, 100 - (c['blur_x'] - 1) * 100), m=c['sign'])
                c['comb'] = round(sum(parts[k] * WEIGHTS[k] for k in WEIGHTS) / sum(WEIGHTS.values()), 1)
                c['surv'] = {n: bool(c['gate'] and c['sign_pf'] >= F and c['text_pf'] >= T and c['block_x'] <= B and c['blur_x'] <= R) for n, (F, T, B, R) in BANDS.items()}
            c['crops'] = crops.get(f"{c['kbps']}k-{c['w']}x{c['h']}-{c['fps']}fps")
            c.update(sample=sample, pick=c is pick, pick_pf=c is pick_pf, bytes=os.path.getsize(dst))
        data.append(dict(kbps=int(kbps), view=lanes[kbps]['view_s'], cells=cells))
    page = TEMPLATE.replace('/*SPLITJS*/', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'split-view.js')).read()).replace('/*DATA*/', json.dumps(dict(variant=variant, seconds=SAMPLE_SECONDS, lanes=data)))
    open(os.path.join(out, 'index.html'), 'w').write(page)
    print(f'{sum(len(l["cells"]) for l in data)} cells, samples {total / 1e6:.1f} MB, page {len(page) / 1e3:.0f} KB')


TEMPLATE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lane-plot.html')).read()


main()
