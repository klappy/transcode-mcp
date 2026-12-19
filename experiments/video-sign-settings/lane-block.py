#!/usr/bin/env python3
"""Add a macroblocking score (FFmpeg blockdetect, no reference) to every cell of a lanes file.

Usage: lane-block.py --lanes LANES.json --ffmpeg FFMPEG [--ref NAME=FILE ...] PAIR_DIR...
Measured at the encode's own size (where the block grid is), per frame, averaged over the clip:
whole frame, and the hands area cropped on 16-pixel boundaries. Higher is blockier. One thread, nice 19.
Results are cached beside each encode folder in lane-block-cache.json. --ref adds baselines of unencoded references.
"""
import json, os, re, subprocess, sys, tempfile
arg = lambda n, d=None: sys.argv[sys.argv.index('--' + n) + 1] if '--' + n in sys.argv else d
HANDS = 'crop=floor(iw*0.6/16)*16:floor(ih*0.6/16)*16:floor(iw*0.2/16)*16:floor(ih*0.38/16)*16'


def measure(ff, src):
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'a'), os.path.join(t, 'b')
        subprocess.run(['nice', '-n', '19', ff, '-v', 'error', '-threads', '1', '-i', src, '-filter_complex',
                        f'[0:v]split[x][y];[x]blockdetect,metadata=print:key=lavfi.block:file={a}[o1];[y]{HANDS},blockdetect,metadata=print:key=lavfi.block:file={b}[o2]',
                        '-map', '[o1]', '-f', 'null', '-', '-map', '[o2]', '-f', 'null', '-'], check=True)
        r = []
        for f in (a, b):
            v = [float(x) for x in re.findall(r'lavfi\.block=([0-9.]+)', open(f).read())]
            r.append(round(sum(v) / len(v), 3))
        return r


def measure_blur(ff, src, view):
    """Blur (FFmpeg blurdetect, no reference) after scaling to the viewing size, so softness from upscaling counts."""
    w, h = view.split('x')
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'a'), os.path.join(t, 'b')
        subprocess.run(['nice', '-n', '19', ff, '-v', 'error', '-threads', '1', '-i', src, '-filter_complex',
                        f'[0:v]scale={w}:{h}:flags=lanczos,split[x][y];[x]blurdetect,metadata=print:key=lavfi.blur:file={a}[o1];[y]{HANDS},blurdetect,metadata=print:key=lavfi.blur:file={b}[o2]',
                        '-map', '[o1]', '-f', 'null', '-', '-map', '[o2]', '-f', 'null', '-'], check=True)
        r = []
        for f in (a, b):
            v = [float(x) for x in re.findall(r'lavfi\.blur=([0-9.]+)', open(f).read())]
            r.append(round(sum(v) / len(v), 3))
        return r


def main():
    ff, lanes_file = arg('ffmpeg'), arg('lanes')
    dirs = [d for d in sys.argv[1:] if os.path.isdir(os.path.join(d, 'enc'))]
    lanes = json.load(open(lanes_file))
    for lane in lanes.values():
        for c in lane['cells']:
            name = f"x264-candidate_{c['w']}x{c['h']}@{c['fps']}fps@{c['kbps']}k.mp4"
            d = next(d for d in dirs if os.path.exists(os.path.join(d, 'enc', name)))
            cf = os.path.join(d, 'lane-block-cache.json'); cache = json.load(open(cf)) if os.path.exists(cf) else {}
            if name not in cache:
                cache[name] = measure(ff, os.path.join(d, 'enc', name)); json.dump(cache, open(cf, 'w'), indent=1)
                print(name, cache[name], flush=True)
            c['block'], c['block_hands'] = cache[name]
            bk = name + '|blur@' + lane['view_s'].replace('×', 'x')
            if bk not in cache:
                cache[bk] = measure_blur(ff, os.path.join(d, 'enc', name), lane['view_s'].replace('×', 'x')); json.dump(cache, open(cf, 'w'), indent=1)
                print(bk, cache[bk], flush=True)
            c['blur'], c['blur_hands'] = cache[bk]
    json.dump(lanes, open(lanes_file, 'w'), indent=1)
    for i, a in enumerate(sys.argv):
        if a == '--ref':
            n, f = sys.argv[i + 1].split('=', 1); print('ref', n, measure(ff, f), 'blur', measure_blur(ff, f, 'iwxih'), flush=True)


main()
