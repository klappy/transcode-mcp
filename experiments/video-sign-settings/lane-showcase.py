#!/usr/bin/env python3
"""Showcase page for one lane: 25 vs 50 fps side by side at the same size, with matched stills.

Usage: lane-showcase.py --lanes LANES.json --lane 512 --heights 720,912,1088 --samples SAMPLES_DIR
       --pair PAIR_DIR --ref REF_AT_VIEW.mkv --view 1920x1080 --ffmpeg FFMPEG --out DIR
Samples are the stream-copied first seconds written by lane-plot.py. Stills are taken at even
source-frame indices, which both frame rates contain, from the hands area of the frame.
"""
import json, os, shutil, subprocess, sys
arg = lambda n, d=None: sys.argv[sys.argv.index('--' + n) + 1] if '--' + n in sys.argv else d
CROP = 'crop=iw*0.6:ih*0.6:iw*0.2:ih*0.38'
FRAMES = [30, 102, 170, 334]  # the highest-motion even frames of the first 10 s, at least 60 apart, skipping the wipe near frame 284


def still(ff, src, vf, dst):
    if not os.path.exists(dst):
        subprocess.run(['nice', '-n', '19', ff, '-v', 'error', '-y', '-threads', '1', '-i', src, '-vf', vf, '-frames:v', '1', '-q:v', '2', dst], check=True)


def main():
    lane, out, ff, view = arg('lane'), arg('out'), arg('ffmpeg'), arg('view')
    heights = [int(h) for h in arg('heights').split(',')]
    cells = [c for c in json.load(open(arg('lanes')))[lane]['cells'] if c['h'] in heights]
    os.makedirs(os.path.join(out, 'samples'), exist_ok=True); os.makedirs(os.path.join(out, 'stills'), exist_ok=True)
    w, h = view.split('x')
    for n in FRAMES:
        still(ff, arg('ref'), f"select='eq(n\\,{n})',{CROP}", os.path.join(out, 'stills', f'src-{n}.jpg'))
    for c in cells:
        name = f"{c['kbps']}k-{c['w']}x{c['h']}-{c['fps']}fps"
        shutil.copyfile(os.path.join(arg('samples'), name + '.mp4'), os.path.join(out, 'samples', name + '.mp4'))
        enc = os.path.join(arg('pair'), 'enc', f"x264-candidate_{c['w']}x{c['h']}@{c['fps']}fps@{c['kbps']}k.mp4")
        for n in FRAMES:
            still(ff, enc, f"select='eq(n\\,{n // (50 // c['fps'])})',scale={w}:{h}:flags=lanczos,{CROP}", os.path.join(out, 'stills', f'{name}-{n}.jpg'))
        c['name'] = name
    page = TEMPLATE.replace('/*SPLITJS*/', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'split-view.js')).read()).replace('/*DATA*/', json.dumps(dict(lane=int(lane), view=view, heights=heights, frames=FRAMES, cells=cells)))
    open(os.path.join(out, 'index.html'), 'w').write(page)
    print(len(cells), 'cells', sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(out) for f in fs) // 1000, 'KB')


TEMPLATE = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>512k showcase: 25 vs 50 fps</title>
<meta name="claude:search" content="Side-by-side comparison of sign-language test encodes at one bitrate, 25 against 50 frames per second at the same picture size. Play both in step, slow them down or step frame by frame, and compare matched still frames of the hands with the original.">
<style>
:root{--bg:#fff;--fg:#1b1c1f;--mut:#63666d;--line:#e3e4e8;--card:#f6f7f9;--a:#1f6fd0;--b:#d9541e}
@media (prefers-color-scheme:dark){:root{--bg:#141517;--fg:#eceef1;--mut:#9da2ab;--line:#2c2e33;--card:#1c1e21;--a:#6aa9ff;--b:#ff8a5c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
main{max-width:1180px;margin:0 auto;padding:18px 12px 60px}h1{font-size:21px;margin:0 0 6px}h2{font-size:17px;margin:28px 0 6px;border-top:1px solid var(--line);padding-top:16px}
.mut{color:var(--mut);font-size:13px}.pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}.pair>div{min-width:0}
video,img{width:100%;display:block;border-radius:6px;background:#000}
.tag{font-size:13px;font-weight:700;margin:0 0 4px}.t25{color:var(--a)}.t50{color:var(--b)}
.nums{font-size:12.5px;color:var(--mut);margin-top:5px;font-variant-numeric:tabular-nums}.nums b{color:var(--fg)}
.bar{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
button{font:inherit;font-size:13px;padding:6px 11px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}
button[aria-pressed=true]{border-color:var(--fg);font-weight:700}
.tri{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:6px 0 14px}.tri>div{min-width:0}.cap{font-size:12px;color:var(--mut);margin-top:2px}
.warn{color:#b3261e;font-weight:600}
</style></head><body><main>
<h1 id="h"></h1>
<p class="mut" id="sub"></p>
<div id="body"></div>
</main>
<script>
const D = /*DATA*/;
const $ = id => document.getElementById(id), mk = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
$('h').textContent = `${D.lane}k: 25 fps against 50 fps, same size, same bitrate`;
$('sub').textContent = `Each pair is the same picture size at ${D.lane} kbps. 25 fps spends the bits on half as many frames, so each frame is sharper; 50 fps keeps all the motion. The fingers score is VMAF against the 50 fps original: for 25 fps each frame is held twice, so the score is charged for the motion it drops. "Per-frame" scores only the frames the encode has. Viewed at ${D.view.replace('x', '×')}. Videos are the first 10 s of each exact encode.`;
/*SPLITJS*/
const cell = (h, f) => D.cells.find(c => c.h === h && c.fps === f);
const nums = c => `Fingers <b>${c.sign.toFixed(1)}</b> · per-frame <b>${c.sign_pf.toFixed(1)}</b> · Text <b>${c.text.toFixed(1)}</b>${c.block_hands ? ` · Blocking, hands <b>${c.block_hands.toFixed(2)}</b> (original 1.67)` : ''}${c.blur_hands ? ` · Blur, hands <b>${c.blur_hands.toFixed(2)}</b> (original 7.56)` : ''} · ${c.got} kbps` + (c.gate ? '' : ' <span class="warn">over budget (outside ±5%)</span>');
for (const h of D.heights) {
  const a = cell(h, 25), b = cell(h, 50), sec = mk('section');
  sec.append(mk('h2', '', `${a.w}×${a.h}`));
  const bar = mk('div', 'bar'), pair = mk('div', 'pair'), vids = [];
  for (const c of [a, b]) {
    const d = mk('div'); d.append(mk('p', 'tag t' + c.fps, `${c.fps} fps`));
    const v = mk('video'); v.src = `samples/${c.name}.mp4`; v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'auto'; v.controls = false;
    const n = mk('div', 'nums'); n.innerHTML = nums(c); d.append(v, n); pair.append(d); vids.push(v);
  }
  const btn = (t, f) => { const x = mk('button', '', t); x.onclick = f; bar.append(x); return x; };
  const sync = () => { vids[1].currentTime = vids[0].currentTime; };
  const play = btn('Play', () => { if (vids[0].paused) { sync(); vids.forEach(v => v.play().catch(() => {})); play.textContent = 'Pause'; } else { vids.forEach(v => v.pause()); sync(); play.textContent = 'Play'; } });
  const speeds = [1, 0.5, 0.25].map(s => btn(s === 1 ? 'Full speed' : `${s}× slow`, () => { vids.forEach(v => v.playbackRate = s); speeds.forEach((x, i) => x.setAttribute('aria-pressed', [1, 0.5, 0.25][i] === s)); }));
  speeds[0].setAttribute('aria-pressed', true);
  const step = d => { vids.forEach(v => v.pause()); play.textContent = 'Play'; const t = Math.max(0, Math.round(vids[0].currentTime * 25 + d) / 25); vids.forEach(v => v.currentTime = t + 0.001); };
  btn('◀ Step back', () => step(-1)); btn('Step ▶', () => step(1)); btn('Restart', () => { vids.forEach(v => v.currentTime = 0); });
  btn('Split view 25 | 50', () => { vids.forEach(v => v.pause()); play.textContent = 'Play'; openSplit(`samples/${a.name}.mp4`, `25 fps · ${a.w}×${a.h}`, `samples/${b.name}.mp4`, `50 fps · ${b.w}×${b.h}`); });
  sec.append(bar, pair);
  sec.append(mk('p', 'mut', 'Matched stills of the hands: original, 25 fps, 50 fps. Tap to open full size.'));
  for (const n of D.frames) {
    const tri = mk('div', 'tri');
    for (const [src, cap] of [[`stills/src-${n}.jpg`, `Original · ${(n / 50).toFixed(1)} s`], [`stills/${a.name}-${n}.jpg`, '25 fps'], [`stills/${b.name}-${n}.jpg`, '50 fps']]) {
      const d = mk('div'), i = mk('img'); i.src = src; i.loading = 'lazy'; i.alt = cap; d.append(i, mk('div', 'cap', cap)); tri.append(d);
    }
    sec.append(tri);
  }
  $('body').append(sec);
}
</script></body></html>
'''
main()
