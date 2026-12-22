#!/usr/bin/env python3
"""Build a clean, static background plate for a signer-on-gradient clip. ffmpeg and plain Python only.

  python3 mask-plate.py --ffmpeg FF --source CLIP.mkv --out PLATE.ppm

The ISLV background is a smooth colour gradient. The plate is the per-pixel median, at 320x180,
of every sampled frame of the first 31 seconds (the tested part)'s background-looking pixels (bright blue, low red). Pixels the signer
always covers are filled from their neighbours; they are never shown. The plate is written as a
16-bit PPM so the upscale to the clip's size stays smooth.
"""
import json, subprocess, sys

W, H, EVERY = 320, 180, 10
arg = lambda n: sys.argv[sys.argv.index('--' + n) + 1]


def main():
    raw = subprocess.run(['nice', '-n', '19', arg('ffmpeg'), '-v', 'error', '-threads', '1', '-t', '31', '-i', arg('source'), '-vf',
                          f"select='not(mod(n,{EVERY}))',scale={W}:{H}:flags=area,format=rgb24", '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'],
                         capture_output=True, check=True).stdout
    n = len(raw) // (W * H * 3)
    # Signer extent: columns where any sampled frame has at least 3 non-background pixels, outside the verse label box.
    isbg = lambda p: p[2] >= 235 and p[0] < 160 and p[1] > 120
    cols = set()
    for f in range(n):
        for x in range(W):
            if sum(1 for y in range(H) if not (x / W > 0.72 and y / H < 0.16) and not isbg(raw[(f * H + y) * W * 3 + x * 3:(f * H + y) * W * 3 + x * 3 + 3])) >= 3:
                cols.add(x)
    bbox = dict(x0=round(min(cols) / W, 4), x1=round((max(cols) + 1) / W, 4), frames=n)
    json.dump(bbox, open(arg('out') + '.json', 'w'))
    print('signer extent', bbox)
    plate, hole = [None] * (W * H), []
    for i in range(W * H):
        s = [raw[f * W * H * 3 + i * 3: f * W * H * 3 + i * 3 + 3] for f in range(n)]
        s = [p for p in s if p[2] >= 235 and p[0] < 160 and p[1] > 120]  # background: strong blue, little red
        if len(s) >= max(3, n // 10):
            plate[i] = tuple(sorted(p[c] for p in s)[len(s) // 2] for c in range(3))
        else:
            hole.append(i)
    while hole:  # grow the plate into the signer's permanent area from its edge
        fill = {}
        for i in hole:
            x, y = i % W, i // W
            nb = [plate[j] for j in (i - 1 if x else -1, i + 1 if x < W - 1 else -1, i - W if y else -1, i + W if y < H - 1 else -1) if j >= 0 and plate[j]]
            if nb:
                fill[i] = tuple(sum(p[c] for p in nb) / len(nb) for c in range(3))
        for i, v in fill.items():
            plate[i] = v
        hole = [i for i in hole if i not in fill]
    with open(arg('out'), 'wb') as f:
        f.write(b'P6\n%d %d\n65535\n' % (W, H))
        f.write(b''.join(int(round(v * 257)).to_bytes(2, 'big') for p in plate for v in p))
    print(f'{n} frames sampled, plate {W}x{H} -> {arg("out")}')


main()
