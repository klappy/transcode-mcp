#!/usr/bin/env python3
"""Interactive lane plot with a playable sample behind every dot.

Reads a lanes JSON written by lane-report.py and the kept encodes of each pair folder.
For every cell it cuts the first SAMPLE_SECONDS of that exact encode by stream copy (no
re-encode; the encodes have one keyframe, at the start, so the window must start there)
and writes a page folder: index.html plus samples/*.mp4.

Usage: lane-plot.py --lanes LANES.json --variant x264-candidate --ffmpeg FFMPEG --out DIR PAIR_DIR ...
   or: lane-plot.py --clips CLIPS.json --ffmpeg FFMPEG --out DIR   (several source clips on one page; see build())
"""
import json, os, subprocess, sys

SAMPLE_SECONDS = 10


def sample_seconds(kbps):
    """Shorter samples at high bitrates: one version of the hosted page may hold 256 MiB in all."""
    return 10 if kbps < 512 else 8 if kbps < 1024 else 6 if kbps < 2048 else 4 if kbps < 4096 else 2


def arg(name, default=None):
    return sys.argv[sys.argv.index('--' + name) + 1] if '--' + name in sys.argv else default


# Combined score: weighted average of fingers (frames present), text (frames present), blocking, blur, and fingers with motion penalty.
WEIGHTS = dict(f=40, t=25, b=15, r=10, m=10)
# Floors: fingers >=, text >=, blocking <= x original, blur <= x original. Options for the operator; none is locked.
BANDS = {'strict': (85, 80, 1.4, 1.10), 'middle': (80, 70, 1.6, 1.15), 'lenient': (65, 50, 1.8, 1.20)}


DANIEL = dict(block=[1.551, 1.674, 1.926], blur=[6.583, 7.557])  # hands-area baselines of the unencoded Daniel 1 references


def build(clip, variant, ff, out):
    """One clip: cut samples, attach crops and ratios. clip = {id, name, lanes, folders, block:[544p,1080p,2160p], blur:[960 view,1920 view]}."""
    pre = clip['id'] + '-' if clip['id'] else ''
    folders, lanes = clip['folders'], json.load(open(clip['lanes']))
    b5, b10, b21 = clip['block']
    crops_path = os.path.join(out, 'crops', f"crops{'-' + clip['id'] if clip['id'] else ''}.json")
    crops = json.load(open(crops_path)) if os.path.exists(crops_path) else {}  # written by lane-crops.py
    data, total = cut(clip, lanes, folders, variant, ff, out, pre, crops)
    d = dict(id=clip['id'], name=clip['name'], lanes=data)
    if clip.get('size_lanes'):  # the same sizes scored at one viewing size across bitrates, for the by-picture-size tab
        d['size'], t2 = cut(clip, json.load(open(clip['size_lanes'])), clip['size_folders'] + folders, variant, ff, out, pre, crops)
        total += t2
    return d, total


def cut(clip, lanes, folders, variant, ff, out, pre, crops):
    b5, b10, b21 = clip['block']
    data, total = [], 0
    for kbps in sorted(lanes, key=int):
        cells = sorted(lanes[kbps]['cells'], key=lambda c: (c['h'], c['fps']))
        for c in cells:
            name = f"{variant}_{c['w']}x{c['h']}@{c['fps']}fps@{c['kbps']}k.mp4"
            src = next(p for p in (os.path.join(f, 'enc', name) for f in folders) if os.path.exists(p))
            cid = pre + f"{c['kbps']}k-{c['w']}x{c['h']}-{c['fps']}fps"
            sample = f"samples/{cid}.mp4"
            dst = os.path.join(out, sample)
            if not os.path.exists(dst):
                subprocess.run([ff, '-v', 'error', '-y', '-i', src, '-t', str(sample_seconds(c['kbps'])), '-c', 'copy', '-an', '-movflags', '+faststart', dst], check=True)
            total += os.path.getsize(dst)
            bh = c.get('block_hands'); base = b5 if c['h'] <= 544 else b5 + (c['h'] - 544) / 536 * (b10 - b5) if c['h'] <= 1080 else b10 + (c['h'] - 1080) / 1080 * (b21 - b10)
            c['block_x'] = round(bh / base, 3) if bh else None  # hands-area blockdetect relative to the unencoded original at that size
            c['blur_x'] = round(c['blur_hands'] / clip['blur'][0 if lanes[kbps]['view_s'].startswith('960') else 1], 3) if c.get('blur_hands') else None  # hands-area blurdetect at view size, relative to the original
            c['crops'] = crops.get(cid)
            fl = c.pop('flat', None)
            if fl:  # shirt and bottom-right background against the original, every frame (lane-flat.py)
                c.update(psnr_s=fl['psnr_S'], psnr_b=fl['psnr_B'], psnr_w=fl['psnr_W'], cambi=fl['cambi'],
                         bb=round(max(0, min(100, (fl['sb_psnr'] - 25) * 4)), 1))  # Blocks and banding: 0 at 25 dB, 100 at 50 dB
            c.pop('enc', None)
            c.update(sample=sample, bytes=os.path.getsize(dst))
        data.append(dict(kbps=int(kbps), view=lanes[kbps]['view_s'], cells=cells))
    return data, total


def main():
    variant, ff, out = arg('variant', 'x264-candidate'), arg('ffmpeg'), arg('out')
    os.makedirs(os.path.join(out, 'samples'), exist_ok=True)
    if arg('clips'):
        clips = json.load(open(arg('clips')))
    else:
        clips = [dict(id='', name='Daniel 1', lanes=arg('lanes'), folders=[a for a in sys.argv[1:] if os.path.isdir(os.path.join(a, 'enc'))], **DANIEL)]
    built = [build(c, variant, ff, out) for c in clips]
    total = sum(t for _, t in built)
    if len(built) > 1:  # one crop-sheet file per cell, not per cell and clip: the clips' sheets stacked, each cell told which part is its own
        groups = {}
        for i, (d, _) in enumerate(built):
            for l in d['lanes']:
                for c in l['cells']:
                    if c.get('crops'):
                        groups.setdefault(f"{c['kbps']}k-{c['w']}x{c['h']}-{c['fps']}fps", []).append(c)
        for cid, cs in groups.items():
            if len(cs) < 2:
                continue
            srcs, pair = [os.path.join(out, c['crops']['sheet']) for c in cs], f'crops/pair-{cid}.jpg'
            dst = os.path.join(out, pair)
            if not os.path.exists(dst) or os.path.getmtime(dst) < max(os.path.getmtime(p) for p in srcs):
                subprocess.run([ff, '-v', 'error', '-y', *sum((['-i', p] for p in srcs), []), '-filter_complex', f'vstack=inputs={len(srcs)}', '-frames:v', '1', '-q:v', '2', dst], check=True)
            for i, c in enumerate(cs):
                c['crops'] = dict(c['crops'], sheet=pair, sheet_i=i)
    for d, _ in built:  # size-tab cells share the crop sheets of the same encode in the lanes; new encodes have none
        have = {c['sample']: c.get('crops') for l in d['lanes'] for c in l['cells']}
        for l in d.get('size', []):
            for c in l['cells']:
                c['crops'] = have.get(c['sample'])
    if len(built) > 1:  # an "average of all clips" view: the same encode's scores averaged across clips; a cell must exist in every clip
        key = lambda c: (c['w'], c['h'], c['fps'])

        def average(which):
            lanes = []
            for l0 in built[0][0][which]:
                others = [next(l for l in d[which] if l['kbps'] == l0['kbps']) for d, _ in built[1:]]
                cells = []
                for c in l0['cells']:
                    same = [c] + [next((x for x in o['cells'] if key(x) == key(c)), None) for o in others]
                    if None in same:
                        continue
                    m = dict(c)
                    for k in ('sign', 'text', 'sign_pf', 'text_pf', 'sign_ssim', 'text_ssim', 'block_x', 'blur_x', 'got', 'bb', 'psnr_s', 'psnr_b', 'psnr_w', 'cambi'):
                        if all(x.get(k) is not None for x in same):
                            m[k] = round(sum(x[k] for x in same) / len(same), 3)
                    m['gate'] = all(x['gate'] for x in same)
                    m['src_name'] = built[0][0]['name']
                    cells.append(m)
                lanes.append(dict(kbps=l0['kbps'], view=l0['view'], cells=cells))
            return lanes
        avg = dict(id='avg', name='Average of both' if len(built) == 2 else 'Average', lanes=average('lanes'))
        if all('size' in d for d, _ in built):
            avg['size'] = average('size')
        built.insert(0, (avg, 0))
    page = TEMPLATE.replace('/*SPLITJS*/', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'split-view.js')).read()).replace('/*DATA*/', json.dumps(dict(variant=variant, seconds=SAMPLE_SECONDS, clips=[d for d, _ in built], durations=json.load(open(arg('durations'))) if arg('durations') else None)))
    open(os.path.join(out, 'index.html'), 'w').write(page)
    print(f'{sum(len(l["cells"]) for d, _ in built for l in d["lanes"])} cells, samples {total / 1e6:.1f} MB, page {len(page) / 1e3:.0f} KB')


TEMPLATE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lane-plot.html')).read()


main()
