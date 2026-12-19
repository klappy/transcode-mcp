#!/usr/bin/env python3
"""Score the shirt and background of every cell in a lanes file, where a viewer notices blocks and banding.

Usage: lane-flat.py --lanes LANES.json --ffmpeg FFMPEG --refs DIR [--jobs 3] PAIR_DIR...
Measured areas (fractions of the frame; hands, face and verse label are outside them, bar an occasional reach):
  L  left background   x 0-0.16,    y 0-1
  R  right background  x 0.84-1,    y 0.15-1
  S  shirt             x 0.42-0.58, y 0.82-1
  B  bottom-right background gradient  x 0.8-1, y 0.6-1 (operator, 2026-12-19: at 128k the largest sizes look terrible there)
  W  whole frame (includes hands, face and label)
Each encode is scaled to its lane's viewing size and compared with the unencoded reference REFS/u50_<view height>.mkv,
frame for frame (a 25 fps encode against every second reference frame, so missing frames are not penalised):
  psnr_*, ssim_*  luma PSNR (dB) and SSIM per area. PSNR is pooled over frames from the mean squared error.
  flat_psnr       PSNR of L, R and S together, each area weighted equally (mean of the three MSEs).
  sb_psnr         PSNR of S and B together, weighted equally: what the page shows as Blocks and banding.
  cambi           Netflix CAMBI banding index on the whole frame at viewing size, every 5th frame (0 = none, above ~5 = annoying).
blockdetect is not used here: on the flat background it has almost no gradient to normalise by and swings from 3 to 3000.
Two threads per job, nice 19. Cached beside each encode folder in lane-flat-cache.json. Adds c['flat'] to each cell.
"""
import json, math, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
arg = lambda n, d=None: sys.argv[sys.argv.index('--' + n) + 1] if '--' + n in sys.argv else d
AREAS = {'L': 'crop=floor(iw*0.16/2)*2:ih:0:0', 'R': 'crop=floor(iw*0.16/2)*2:floor(ih*0.85/2)*2:floor(iw*0.84/2)*2:floor(ih*0.15/2)*2',
         'S': 'crop=floor(iw*0.16/2)*2:floor(ih*0.18/2)*2:floor(iw*0.42/2)*2:floor(ih*0.82/2)*2',
         'B': 'crop=floor(iw*0.2/2)*2:floor(ih*0.4/2)*2:floor(iw*0.8/2)*2:floor(ih*0.6/2)*2', 'W': 'crop=iw:ih:0:0'}


def measure(ff, src, ref, view, fps):
    w, h = view
    step = 50 // fps
    norm = f'settb=1/50,setpts=N,trim=end_frame={30 * fps}'  # the scored 30 s only: Daniel 1's files run 0.5 s past it and diverge there
    pick = '' if step == 1 else f"select='not(mod(n\\,{step}))',"
    with tempfile.TemporaryDirectory() as t:
        fc = [f"[0:v]scale={w}:{h}:flags=lanczos,format=yuv420p,{norm},split=6[e0][e1][e2][e3][e4][e5]", f"[1:v]{pick}format=yuv420p,{norm},split=5[r0][r1][r2][r3][r4]"]
        maps = []
        for i, (k, crop) in enumerate(AREAS.items()):
            fc.append(f"[e{i}]{crop},split[ea{i}][eb{i}];[r{i}]{crop},split[ra{i}][rb{i}];[ea{i}][ra{i}]psnr=stats_file={t}/p{k}[op{i}];[eb{i}][rb{i}]ssim=stats_file={t}/s{k}[os{i}]")
            maps += [f'[op{i}]', f'[os{i}]']
        fc.append(f"[e5]select='not(mod(n\\,5))',split[c1][c2];[c1][c2]libvmaf=feature=name=cambi:log_fmt=json:log_path={t}/c.json:n_threads=2[oc]")
        maps.append('[oc]')
        cmd = ['nice', '-n', '19', ff, '-v', 'fatal', '-threads', '2', '-filter_complex_threads', '2', '-i', src, '-i', ref, '-filter_complex', ';'.join(fc)]
        for m in maps:
            cmd += ['-map', m, '-f', 'null', '-']
        subprocess.run(cmd, check=True)
        out, mses = {}, []
        for k in AREAS:
            mse = [float(x) for x in re.findall(r'mse_y:([0-9.]+)', open(f'{t}/p{k}').read())]
            m = sum(mse) / len(mse); mses.append(m)
            out['psnr_' + k] = round(10 * math.log10(255 * 255 / max(m, 1e-6)), 2)
            s = [float(x) for x in re.findall(r' Y:([0-9.]+)', open(f'{t}/s{k}').read())]
            out['ssim_' + k] = round(sum(s) / len(s), 4)
            out['frames'] = len(mse)
        out['flat_psnr'] = round(10 * math.log10(255 * 255 / max(sum(mses[:3]) / 3, 1e-6)), 2)
        out['sb_psnr'] = round(10 * math.log10(255 * 255 / max((mses[2] + mses[3]) / 2, 1e-6)), 2)  # shirt + bottom-right gradient: the page's Blocks and banding score
        out['cambi'] = round(json.load(open(f'{t}/c.json'))['pooled_metrics']['cambi']['mean'], 3)
        return out


def main():
    ff, lanes_file, refs, jobs = arg('ffmpeg'), arg('lanes'), arg('refs'), int(arg('jobs', '3'))
    dirs = [d for d in sys.argv[1:] if os.path.isdir(os.path.join(d, 'enc'))]
    lanes = json.load(open(lanes_file))
    todo = []
    for lane in lanes.values():
        view = tuple(int(x) for x in lane['view_s'].replace('×', 'x').split('x'))
        for c in lane['cells']:
            name = f"x264-candidate_{c['w']}x{c['h']}@{c['fps']}fps@{c['kbps']}k.mp4"
            d = next(d for d in dirs if os.path.exists(os.path.join(d, 'enc', name)))
            todo.append((c, d, name, view))
    caches = {d: (json.load(open(os.path.join(d, 'lane-flat-cache.json'))) if os.path.exists(os.path.join(d, 'lane-flat-cache.json')) else {}) for d in dirs}

    def one(item):
        c, d, name, view = item
        key = f'{name}|{view[0]}x{view[1]}|v3'
        if key not in caches[d]:
            caches[d][key] = measure(ff, os.path.join(d, 'enc', name), os.path.join(refs, f'u50_{view[1]}.mkv'), view, c['fps'])
            json.dump(caches[d], open(os.path.join(d, 'lane-flat-cache.json'), 'w'), indent=1)
            print(key, caches[d][key], flush=True)
        c['flat'] = caches[d][key]
    with ThreadPoolExecutor(jobs) as ex:
        list(ex.map(one, todo))
    json.dump(lanes, open(lanes_file, 'w'), indent=1)
    print('FLAT-DONE', len(todo), flush=True)


main()
