#!/usr/bin/env python3
"""Signer-only arm of the masked-signer test: put each encoded strip back over the clean plate and score it.

  python3 mask-crop.py --ffmpeg FF --plan head-to-head-x264-maskcrop.json --run RAW_RUN_DIR \\
      --base CLEAN_912.mkv --ref ORIGINAL_960x544.mkv --out OUT_DIR [--jobs 3]

RAW_RUN_DIR is the runner's output for the strip source. For every encode there, this script:
  1. scales the decoded strip back to its place (source geometry) over CLEAN_912.mkv, the clip with a clean
     plate and the original verse label, which stands in for what the app would draw, then scales the
     whole frame to 960x544 and stores it losslessly as OUT_DIR/enc/<plain cell name>.mp4;
  2. measures the runner's two VMAF scores (signer box, label, frame-doubled against the 50 fps original);
  3. writes OUT_DIR/results.jsonl with the strip's real size and bitrate under the name of the plain
     encode of the same height, so lane-report.py, lane-block.py and lane-flat.py work unchanged.
The label and the area outside the strip are not encoded at all in this arm: their scores show what
app-drawn graphics would give, not a codec result.
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

BOXES = {'label': dict(x=0.75, y=0.03, w=0.25, h=0.1), 'sign': dict(x=0.2, y=0.1, w=0.6, h=0.9)}
crop = lambda b: f"crop=iw*{b['w']}:ih*{b['h']}:iw*{b['x']}:ih*{b['y']}"
REGIONS = {'sign': crop(BOXES['sign']), 'text': crop(BOXES['label']) + ',scale=iw*4:ih*4'}
arg = lambda n, d=None: sys.argv[sys.argv.index('--' + n) + 1] if '--' + n in sys.argv else d
name = lambda rid: re.sub(r'[^A-Za-z0-9.@-]+', '_', rid) + '.mp4'


def run(args):
    r = subprocess.run(['nice', '-n', '19', *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return r.stderr


def one(ff, plan, rec, raw, base, ref, out):
    c, cr = rec['cell'], plan['crop']
    pw, ph = (int(v) for v in cr['plain_sizes'][f"{c['width']}x{c['height']}"].split('x'))
    rid = f"{rec['variant']}|{pw}x{ph}@{c['fps']}fps@{c['kbps']}k"
    dst = os.path.join(out, 'enc', name(rid))
    frames = plan['seconds'] * c['fps']
    if not os.path.exists(dst):
        g = (f"[0:v]settb=1/{c['fps']},setpts=N,scale={cr['w']}:{cr['source_h']}:flags=lanczos[s];"
             f"[1:v]select='not(mod(n\\,{50 // c['fps']}))',settb=1/{c['fps']},setpts=N,trim=end_frame={frames}[b];"
             f"[b][s]overlay={cr['x']}:0:shortest=1,scale=960:544:flags=lanczos,format=yuv420p[o]")
        run([ff, '-v', 'error', '-y', '-threads', '1', '-i', os.path.join(raw, 'enc', name(rec['id'])), '-threads', '1', '-i', base,
             '-filter_complex_threads', '1', '-filter_complex', g, '-map', '[o]', '-r', str(c['fps']), '-c:v', 'libx264', '-qp', '0', '-preset', 'ultrafast',
             '-threads', '2', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', dst + '.tmp.mp4'])
        os.rename(dst + '.tmp.mp4', dst)
    vmaf = {}
    for reg, f in REGIONS.items():
        g = (f"[0:v]fps=50,settb=1/50,setpts=N,trim=end_frame={plan['seconds'] * 50},scale=960:544:flags=lanczos,{f}[d];"
             f"[1:v]settb=1/50,setpts=N,trim=end_frame={plan['seconds'] * 50},{f}[r];[d][r]libvmaf=n_threads=2")
        err = run([ff, '-hide_banner', '-threads', '1', '-i', dst, '-threads', '1', '-i', ref, '-filter_complex_threads', '1', '-lavfi', g, '-f', 'null', '-'])
        vmaf[reg] = {'mean': round(float(re.search(r'VMAF score: ([0-9.]+)', err).group(1)), 2)}
    new = dict(rec, id=rid, cell=dict(c, key=f"{pw}x{ph}@{c['fps']}fps@{c['kbps']}k", width=pw, height=ph),
               encodedAs=f"{c['width']}x{c['height']}", composited=True, views={'960x544': {'vmaf': vmaf}})
    return new


def main():
    ff, plan, raw, out = arg('ffmpeg'), json.load(open(arg('plan'))), arg('run'), arg('out')
    os.makedirs(os.path.join(out, 'enc'), exist_ok=True)
    latest = {}
    for line in open(os.path.join(raw, 'results.jsonl')):
        r = json.loads(line)
        latest[r['id']] = r
    recs = [r for r in latest.values() if r['status'] == 'ok']
    with ThreadPoolExecutor(int(arg('jobs', '3'))) as ex:
        done = list(ex.map(lambda r: one(ff, plan, r, raw, arg('base'), arg('ref'), out), recs))
    with open(os.path.join(out, 'results.jsonl'), 'w') as f:
        for r in done:
            f.write(json.dumps(r) + '\n')
    print(f'COMPOSITE-DONE {len(done)}')


main()
