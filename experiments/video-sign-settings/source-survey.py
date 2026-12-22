#!/usr/bin/env python3
"""Survey downloaded masters for how much real detail they carry.

Usage: source-survey.py --ffmpeg FFMPEG --out RESULTS.tsv [--jobs 6] FILE_OR_DIR...
Per file: stream facts, then on the signer box (60% x 90% of the frame) of 9 frames spread over 16 s from the
middle: luma PSNR of a half-size round trip (lanczos down and up) at native size and again from a 1080-high
copy, FFmpeg blockdetect and blurdetect at native size. A high native round-trip PSNR means little detail
above half the native size. One thread per ffmpeg, nice 19.
"""
import glob, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
arg = lambda n, d=None: sys.argv[sys.argv.index('--' + n) + 1] if '--' + n in sys.argv else d
FF = arg('ffmpeg')
BOX = 'crop=iw*0.6:ih*0.9:iw*0.2:ih*0.1'


def survey(f):
    p = subprocess.run([FF, '-hide_banner', '-i', f], capture_output=True, text=True).stderr
    dur = re.search(r'Duration: (\d+):(\d+):([\d.]+)', p); secs = int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3])
    v = re.search(r'Video: (\w+).*?, (\d{3,4})x(\d{3,4}).*?, ([\d.]+) fps', p)
    codec, w, h, fps = v[1], int(v[2]), int(v[3]), float(v[4])
    info = f[:-4] + '.info.json'; vbr = date = ''
    if os.path.exists(info):
        d = json.load(open(info)); vbr, date = d.get('vbr') or d.get('tbr') or '', d.get('upload_date', '')
    step = max(1, round(fps * 2))
    rt = lambda s: f"split[a{s}][b{s}];[a{s}]scale=iw/2:ih/2:flags=lanczos,scale=iw*2:ih*2:flags=lanczos[c{s}];[c{s}][b{s}]psnr[o{s}]"
    g = (f"[0:v]select='not(mod(n\\,{step}))',{BOX},split=4[n][m][k][l];[n]{rt(1)};"
         f"[m]scale=-2:972:flags=lanczos,{rt(2)};[k]blockdetect,metadata=print:key=lavfi.block:file=-[o3];[l]blurdetect,metadata=print:key=lavfi.blur:file=-[o4]")
    r = subprocess.run(['nice', '-n', '19', FF, '-hide_banner', '-nostats', '-threads', '1', '-filter_complex_threads', '1', '-ss', f'{max(0, secs / 2 - 8):.1f}', '-t', '16', '-i', f,
                        '-filter_complex', g, *sum((['-map', f'[o{i}]', '-f', 'null', '-'] for i in (1, 2, 3, 4)), [])], capture_output=True, text=True)
    ps = re.findall(r'Parsed_psnr_(\d+).*?PSNR y:([\d.]+)', r.stderr); ps = [float(x[1]) for x in sorted(ps, key=lambda x: int(x[0]))]
    mean = lambda k: (lambda a: round(sum(a) / len(a), 3) if a else '')([float(x) for x in re.findall(rf'lavfi\.{k}=([\d.]+)', r.stdout)])
    row = [os.path.basename(f)[:-4], date, f'{w}x{h}', fps, codec, vbr, round(float(vbr) * 1000 / (w * h * fps), 4) if vbr else '', ps[0] if ps else '', ps[1] if len(ps) > 1 else '', mean('block'), mean('blur')]
    print('\t'.join(map(str, row)), flush=True)
    return row


files = []
for a in sys.argv[1:]:
    files += sorted(glob.glob(os.path.join(a, '*.mkv'))) if os.path.isdir(a) else ([a] if a.endswith('.mkv') else [])
with ThreadPoolExecutor(int(arg('jobs', '6'))) as ex:
    rows = list(ex.map(survey, files))
with open(arg('out'), 'w') as o:
    o.write('video\tuploaded\tsize\tfps\tcodec\tvideo_kbps\tbits_per_pixel\tpsnr_roundtrip_native\tpsnr_roundtrip_1080\tblock\tblur\n')
    for r in sorted(rows, key=lambda r: r[7] if r[7] != '' else 99):
        o.write('\t'.join(map(str, r)) + '\n')
print('SURVEY-DONE')
