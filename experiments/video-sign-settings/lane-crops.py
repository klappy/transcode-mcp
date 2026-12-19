#!/usr/bin/env python3
"""Pixel-peep crops that explain each cell's four scores, each beside the matching crop of the original.

Usage: lane-crops.py --lanes LANES.json --ffmpeg FFMPEG --refs DIR --out PAGE_DIR [--jobs 6] [--prefix ID-] PAIR_DIR...

For every cell, per-frame scores are taken on every 10th source frame (150 of the 1500): VMAF of the signer
box and of the 4x label crop at the lane's view size (frames present), blockdetect of the hands area at the
encode's own size, blurdetect of the hands area at view size. For each score the frame shown is the sampled
frame closest to the cell's median for that score, skipping frames where the hands are not found. The hands
window (20% of the width, 4:3) is placed by a skin-colour search on the original frame. Crops:
  fingers, sharpness: encode scaled to view size (lanczos), as scored;  blocks and banding: encode at its own size,
  enlarged with nearest neighbour so block edges stay visible;  text: the label box at view size.
Writes PAGE_DIR/crops/*.jpg and crops.json. One thread per ffmpeg, nice 19, --jobs processes at once.
"""
import json, os, re, statistics, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
arg = lambda n, d=None: sys.argv[sys.argv.index('--' + n) + 1] if '--' + n in sys.argv else d
FF, OUT, REFS = arg('ffmpeg'), arg('out'), arg('refs')
PRE = arg('prefix', '')  # e.g. 'rev7-' for a second clip in the same page folder
STEP, REF_FPS = 10, 50
SIGN = 'crop=iw*0.6:ih*0.9:iw*0.2:ih*0.1'
LABEL = dict(x=0.75, y=0.03, w=0.25, h=0.1)
HANDS = 'crop=floor(iw*0.6/16)*16:floor(ih*0.6/16)*16:floor(iw*0.2/16)*16:floor(ih*0.38/16)*16'
WF, HF = 0.2, 0.2 * 0.75 * 16 / 9
SW, SH = 160, 90


def ff(*a, capture=False):
    r = subprocess.run(['nice', '-n', '19', FF, '-v', 'error', '-filter_complex_threads', '1', *a], capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[-600:])
    return r.stdout


def hand_windows(ref):
    """For every sampled source frame: (skin pixel count, x fraction, y fraction) of the best hands window."""
    raw = ff('-threads', '1', '-i', ref, '-vf', f"select='not(mod(n\\,{STEP}))',scale={SW}:{SH}", '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-')
    ww, wh, out = round(WF * SW), round(HF * SH), []
    for i in range(len(raw) // (SW * SH * 3)):
        fr = raw[i * SW * SH * 3:(i + 1) * SW * SH * 3]
        sk = [[1 if fr[(y * SW + x) * 3] > fr[(y * SW + x) * 3 + 2] + 20 and fr[(y * SW + x) * 3] > 90 else 0 for x in range(SW)] for y in range(SH)]
        best = (-1, 0, 0)
        for y in range(round(.38 * SH), SH - wh + 1):
            for x in range(round(.2 * SW), round(.8 * SW) - ww + 1):
                s = sum(sum(r[x:x + ww]) for r in sk[y:y + wh])
                if s > best[0]:
                    best = (s, x, y)
        out.append((best[0], best[1] / SW, best[2] / SH))
    return out


def per_frame(enc, ref, view, fps):
    se = STEP // (REF_FPS // fps)
    with tempfile.TemporaryDirectory() as t:
        p = {k: os.path.join(t, k) for k in 'fgbr'}
        samp = lambda s: f"select='not(mod(n\\,{s}))',settb=1/5,setpts=N,trim=end_frame=150"
        g = (f"[0:v]{samp(se)},split[o][v0];[v0]scale={view[0]}:{view[1]}:flags=lanczos,split=3[d1][d2][d3];"
             f"[1:v]{samp(STEP)},split[r1][r2];"
             f"[d1]{SIGN}[ds];[r1]{SIGN}[rs];[ds][rs]libvmaf=n_threads=1:log_fmt=json:log_path={p['f']}[x1];"
             f"[d2]crop=iw*{LABEL['w']}:ih*{LABEL['h']}:iw*{LABEL['x']}:ih*{LABEL['y']},scale=iw*4:ih*4[dt];[r2]crop=iw*{LABEL['w']}:ih*{LABEL['h']}:iw*{LABEL['x']}:ih*{LABEL['y']},scale=iw*4:ih*4[rt];[dt][rt]libvmaf=n_threads=1:log_fmt=json:log_path={p['g']}[x2];"
             f"[o]{HANDS},blockdetect,metadata=print:key=lavfi.block:file={p['b']}[x3];[d3]{HANDS},blurdetect,metadata=print:key=lavfi.blur:file={p['r']}[x4]")
        ff('-threads', '1', '-i', enc, '-threads', '1', '-i', ref, '-filter_complex', g, *sum((['-map', f'[x{i}]', '-f', 'null', '-'] for i in (1, 2, 3, 4)), []))
        vm = lambda f: [fr['metrics']['vmaf'] for fr in json.load(open(f))['frames']]
        md = lambda f, k: [float(x) for x in re.findall(rf'lavfi\.{k}=([0-9.]+)', open(f).read())]
        return dict(f=vm(p['f']), t=vm(p['g']), b=md(p['b'], 'block'), r=md(p['r'], 'blur'))


def grab(src, n, fps, vf, dst):
    if not os.path.exists(dst):
        t = max(0, (n // (REF_FPS // fps)) / fps - 0.002)
        ff('-threads', '1', '-ss', f'{t:.4f}', '-i', src, '-vf', vf, '-frames:v', '1', '-q:v', '3', '-y', dst)


def main():
    lanes = json.load(open(arg('lanes')))
    dirs = [d for d in sys.argv[1:] if os.path.isdir(os.path.join(d, 'enc'))]
    cd = os.path.join(OUT, 'crops'); os.makedirs(cd, exist_ok=True)
    cache_f = os.path.join(cd, f'per-frame{PRE and "-" + PRE.strip("-")}.json'); cache = json.load(open(cache_f)) if os.path.exists(cache_f) else {}
    if 'hands' not in cache:
        cache['hands'] = hand_windows(os.path.join(REFS, 'u50_1080.mkv')); json.dump(cache, open(cache_f, 'w'))
    hands = cache['hands']
    cells = []
    for kbps, lane in lanes.items():
        view = [int(v) for v in re.split('[x×]', lane['view_s'])]
        for c in lane['cells']:
            name = f"x264-candidate_{c['w']}x{c['h']}@{c['fps']}fps@{c['kbps']}k.mp4"
            enc = next(p for p in (os.path.join(d, 'enc', name) for d in dirs) if os.path.exists(p))
            cells.append((PRE + f"{c['kbps']}k-{c['w']}x{c['h']}-{c['fps']}fps", enc, view, c))

    def score(job):
        cid, enc, view, c = job
        if cid not in cache:
            cache[cid] = per_frame(enc, os.path.join(REFS, f'u50_{view[1]}.mkv'), view, c['fps'])
            print('scored', cid, flush=True)
    with ThreadPoolExecutor(int(arg('jobs', '6'))) as ex:
        list(ex.map(score, cells))
    json.dump(cache, open(cache_f, 'w'))

    def crops(job):
        cid, enc, view, c = job
        ref = os.path.join(REFS, f'u50_{view[1]}.mkv'); W, H = view; z = 1920 // W; out = {}
        for k, vals in cache[cid].items():
            med = statistics.median(vals)
            order = sorted(range(len(vals)), key=lambda i: abs(vals[i] - med))
            i = order[0] if k == 't' else next((i for i in order if hands[i][0] >= 180), order[0])
            n = i * STEP
            if k == 't':
                box = f"crop={round(W * LABEL['w'])}:{round(H * LABEL['h'])}:{round(W * LABEL['x'])}:{round(H * LABEL['y'])}"
                e_vf = f"scale={W}:{H}:flags=lanczos,{box},scale=iw*{z}:ih*{z}:flags=neighbor"; tag = 'text'
            else:
                cw, ch, cx, cy = round(W * WF), round(H * HF), round(W * hands[i][1]), round(H * hands[i][2])
                box = f"crop={cw}:{ch}:{cx}:{cy}"; tag = 'hands'
                if k == 'b':
                    # Blocks and banding is scored on the shirt and the bottom-right background (lane-flat.py), so show those:
                    # left half a shirt window (measured part outlined), right half the bottom-right corner (all of it measured).
                    ww, wh = round(W * 0.1), round(H * 0.26667); top = round((0.82 - 0.73333) * H) * z
                    pair = (f"split[a][b];[a]crop={ww}:{wh}:{round(W * 0.45)}:{H - wh},scale=iw*{z}:ih*{z}:flags=neighbor,drawbox=x=0:y={top}:w=iw:h=ih-{top}:color=yellow@0.9:t=2[l];"
                            f"[b]crop={ww}:{wh}:{W - ww}:{H - wh},scale=iw*{z}:ih*{z}:flags=neighbor,drawbox=color=yellow@0.9:t=2[r];[l][r]hstack")
                    e_vf = f"scale={W}:{H}:flags=lanczos,{pair}"; box = None; tag = 'flat'
                else:
                    e_vf = f"scale={W}:{H}:flags=lanczos,{box},scale=iw*{z}:ih*{z}:flags=neighbor"
            img, src = f"crops/{cid}-{'b2' if k == 'b' else k}.jpg", f'crops/src-{PRE}{H}-{n}-{tag}.jpg'
            grab(enc, n, c['fps'], e_vf, os.path.join(OUT, img))
            grab(ref, n, REF_FPS, pair if box is None else f"{box},scale=iw*{z}:ih*{z}:flags=neighbor", os.path.join(OUT, src))
            out[k] = dict(img=img, src=src, frame=n, t=round(n / REF_FPS, 1), val=round(vals[i], 2))
        return cid, out
    with ThreadPoolExecutor(int(arg('jobs', '6'))) as ex:
        res = dict(ex.map(crops, cells))
    # One sheet per cell (8 tiles of 480x288 stacked: encode and original for f, t, b, r) so a page needs one file per cell.
    def sheet(item):
        cid, out = item
        files = [os.path.join(OUT, out[k][x]) for k in 'ftbr' for x in ('img', 'src')]
        g = ';'.join(f"[{i}:v]crop='min(iw,480)':'min(ih,288)':0:0,pad=480:288:0:0:black,format=yuvj420p[p{i}]" for i in range(8)) + ';' + ''.join(f'[p{i}]' for i in range(8)) + 'vstack=8[o]'
        ff(*sum((['-i', f] for f in files), []), '-filter_complex', g, '-map', '[o]', '-frames:v', '1', '-q:v', '2', '-y', os.path.join(cd, f'sheet-{cid}.jpg'))
        out['sheet'] = f'crops/sheet-{cid}.jpg'
    with ThreadPoolExecutor(int(arg('jobs', '6'))) as ex:
        list(ex.map(sheet, res.items()))
    json.dump(res, open(os.path.join(cd, f'crops{PRE and "-" + PRE.strip("-")}.json'), 'w'), indent=1)
    size = sum(os.path.getsize(os.path.join(cd, f)) for f in os.listdir(cd) if f.startswith('sheet-' + PRE))
    print(f'{len(res)} cells, {sum(1 for f in os.listdir(cd) if f.startswith("sheet-" + PRE))} sheets, {size / 1e6:.1f} MB')


main()
