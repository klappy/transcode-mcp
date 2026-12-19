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


def main():
    lanes_path, variant, ff, out = arg('lanes'), arg('variant', 'x264-candidate'), arg('ffmpeg'), arg('out')
    folders = [a for a in sys.argv[1:] if os.path.isdir(os.path.join(a, 'enc'))]
    os.makedirs(os.path.join(out, 'samples'), exist_ok=True)
    lanes = json.load(open(lanes_path))
    data, total = [], 0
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
            c.update(sample=sample, pick=c is pick, pick_pf=c is pick_pf, bytes=os.path.getsize(dst))
        data.append(dict(kbps=int(kbps), view=lanes[kbps]['view_s'], cells=cells))
    page = TEMPLATE.replace('/*DATA*/', json.dumps(dict(variant=variant, seconds=SAMPLE_SECONDS, lanes=data)))
    open(os.path.join(out, 'index.html'), 'w').write(page)
    print(f'{sum(len(l["cells"]) for l in data)} cells, samples {total / 1e6:.1f} MB, page {len(page) / 1e3:.0f} KB')


TEMPLATE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sign-language bitrate lanes: plot with samples</title>
<meta name="claude:search" content="Interactive plot of H.264 test encodes of a sign-language video across six bitrate lanes. Each panel plots VMAF quality for fingers and on-screen text against resolution, at 50 and 25 frames per second. Tap a dot to play a ten-second sample of that encode, or load two encodes side by side to compare them.">
<style>
:root{--bg:#fff;--fg:#1b1c1f;--mut:#63666d;--line:#e3e4e8;--card:#f6f7f9;--fing:#d9541e;--text:#1f6fd0;--pick:#0a7a3d;--blk:#7a3fb5;--blr:#0b8a8a;--sel:#111}
@media (prefers-color-scheme:dark){:root{--bg:#141517;--fg:#eceef1;--mut:#9da2ab;--line:#2c2e33;--card:#1c1e21;--fing:#ff8a5c;--text:#6aa9ff;--pick:#4fd08a;--blk:#c39bf0;--blr:#4fd0d0;--sel:#fff}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
main{max-width:1180px;margin:0 auto;padding:18px 14px 60px}
h1{font-size:21px;margin:0 0 4px}h2{font-size:15px;margin:0}
p{margin:6px 0}.mut{color:var(--mut);font-size:13px}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;margin:10px 0 14px;font-size:13px;color:var(--mut);align-items:center}
.legend svg{vertical-align:middle}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 10px 4px;min-width:0}
.panel svg{width:100%;height:auto;display:block;touch-action:manipulation}
.axis{font-size:11px;fill:var(--mut)}.gridl{stroke:var(--line)}
.dot{cursor:pointer}.dot:focus{outline:none}.dot:focus-visible circle.hit{stroke:var(--sel);stroke-width:1.5}
.hit{fill:transparent}
#player{position:sticky;bottom:0;background:var(--bg);border-top:1px solid var(--line);margin-top:18px;padding:8px 0 6px}
#player:has(.empty) .bar button:not(#modeA):not(#modeB){display:none}
.slots{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.slots.single{grid-template-columns:1fr}
.slot{min-width:0;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px}
.slot.active{border-color:var(--sel)}
.slot video{width:100%;max-height:30vh;background:#000;border-radius:6px;display:block}
.slot h3{font-size:13px;margin:0 0 6px;display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.nums{font-size:12.5px;color:var(--mut);margin-top:6px;font-variant-numeric:tabular-nums}
.nums b{color:var(--fg);font-weight:600}
.bar{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 8px;align-items:center}
button{font:inherit;font-size:13px;padding:6px 12px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--fg);cursor:pointer}
button[aria-pressed=true]{border-color:var(--sel);font-weight:600}
#tip{position:fixed;pointer-events:none;background:var(--fg);color:var(--bg);font-size:12px;padding:6px 8px;border-radius:6px;display:none;z-index:5;max-width:240px;line-height:1.35}
.picks{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;font-size:13px;margin:0 0 12px}.picks a{color:var(--pick);border:1px solid var(--line);background:var(--card);border-radius:8px;padding:5px 10px;text-decoration:none;font-weight:600}
.empty{color:var(--mut);font-size:13px;padding:4px}
</style>
</head>
<body>
<main>
<h1>Sign-language bitrate lanes</h1>
<p class="mut" id="sub"></p>
<div class="legend">
<span><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="var(--fing)"/></svg> Fingers (signer box)</span>
<span><svg width="14" height="14"><rect x="2" y="2" width="10" height="10" fill="var(--text)"/></svg> Text (verse label)</span>
<span><svg width="14" height="14"><path d="M7 2L12 11L2 11Z" fill="var(--blk)"/></svg> Blocking, hands (right axis, × original; higher on the plot is cleaner)</span>
<span><svg width="14" height="14"><path d="M7 2L12 7L7 12L2 7Z" fill="var(--blr)"/></svg> Blur, hands (same right axis, × original)</span>
<span><svg width="34" height="14"><line x1="1" x2="33" y1="7" y2="7" stroke="var(--mut)" stroke-width="2"/></svg> 50 fps</span>
<span><svg width="34" height="14"><line x1="1" x2="33" y1="7" y2="7" stroke="var(--mut)" stroke-width="2" stroke-dasharray="5 4"/></svg> 25 fps</span>
<span><svg width="16" height="16"><circle cx="8" cy="8" r="6.5" fill="none" stroke="var(--pick)" stroke-width="2"/></svg> rule's pick</span>
</div>
<div class="bar"><span class="mut">Score:</span><button id="scorePf" aria-pressed="true">Frames present</button><button id="scoreMo" aria-pressed="false">With motion penalty</button></div>
<p id="picks" class="picks"></p>
<div class="grid" id="grid"></div>
<section id="player" aria-label="Sample player">
<div class="bar">
<button id="modeA" aria-pressed="true">Tap loads A</button>
<button id="modeB" aria-pressed="false">Tap loads B (compare)</button>
<button id="play">Play both</button>
<button id="restart">Restart</button>
<button id="clearB">Close B</button>
</div>
<div class="slots single" id="slots">
<div class="slot active" id="slotA"><div class="empty">Tap a dot to play that encode.</div></div>
<div class="slot" id="slotB" hidden></div>
</div>
</section>
</main>
<div id="tip"></div>
<script>
const DATA = /*DATA*/;
const $ = id => document.getElementById(id), NS = 'http://www.w3.org/2000/svg';
const el = (n, a = {}, t) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (t != null) e.textContent = t; return e; };
$('sub').textContent = `${DATA.variant} settings, H.264 two-pass, video only. Each panel is one target bitrate; y is VMAF (0 to 100). “Frames present” scores each encode only on the frames it has; “With motion penalty” holds each 25 fps frame twice against the 50 fps original, so it is charged for dropped motion. The two are the same at 50 fps. Samples are the first ${DATA.seconds} s of each exact encode.`;
let mode = 'A', SCORE = 'pf';
const K = key => SCORE === 'pf' ? key + '_pf' : key, P = c => SCORE === 'pf' ? c.pick_pf : c.pick;
const cur = { A: null, B: null };
const label = c => `${c.w}×${c.h} · ${c.fps} fps · ${c.kbps}k`;
const numbers = c => `Fingers: frames present <b>${c.sign_pf.toFixed(1)}</b>, with motion penalty <b>${c.sign.toFixed(1)}</b>, SSIM ${c.sign_ssim.toFixed(3)} · Text: <b>${c.text_pf.toFixed(1)}</b> / ${c.text.toFixed(1)}, SSIM ${c.text_ssim.toFixed(3)}${c.block_x ? ` · Blocking <b>${c.block_x.toFixed(2)}×</b> original on hands` : ''}${c.blur_x ? ` · Blur <b>${c.blur_x.toFixed(2)}×</b>` : ''} · got ${c.got} kbps${c.gate ? '' : ' (over the ±5% rate gate)'}${P(c) ? ' · rule’s pick' : ''}`;
const tipText = c => `${label(c)}\nFingers: ${c.sign_pf.toFixed(1)} frames present, ${c.sign.toFixed(1)} with motion penalty\nText: ${c.text_pf.toFixed(1)} / ${c.text.toFixed(1)}${c.block_x ? `\nBlocking: ${c.block_x.toFixed(2)}× original on hands (${c.block_hands.toFixed(2)}; whole frame ${c.block.toFixed(2)})` : ''}${c.blur_x ? `\nBlur: ${c.blur_x.toFixed(2)}× original on hands (${c.blur_hands.toFixed(2)})` : ''}\n${c.got} kbps${c.gate ? '' : ', over rate'}${P(c) ? '\nRule’s pick' : ''}`;

function panel(lane) {
  const W = 360, H = 250, L = 30, R = 34, T = 8, B = 30;
  const sizes = [...new Map(lane.cells.map(c => [c.h, c])).values()].sort((a, b) => a.h - b.h);
  const x = h => L + (W - L - R) * (sizes.findIndex(s => s.h === h) + 0.5) / sizes.length;
  const y = v => T + (H - T - B) * (1 - v / 100);
  const div = document.createElement('div'); div.className = 'panel';
  const h2 = document.createElement('h2'); h2.textContent = `${lane.kbps} kbps`; div.append(h2);
  const note = document.createElement('p'); note.className = 'mut'; note.textContent = `viewed at ${lane.view.replace('x', '×')}`; div.append(note);
  const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'group', 'aria-label': `${lane.kbps} kbps lane` });
  for (const v of [0, 25, 50, 75, 100]) { svg.append(el('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), class: 'gridl' }), el('text', { x: L - 5, y: y(v) + 4, 'text-anchor': 'end', class: 'axis' }, v)); }
  for (const [v, t] of [[100, '1.0×'], [50, '1.5×'], [0, '2.0×']]) svg.append(el('text', { x: W - R + 5, y: y(v) + 4, class: 'axis', fill: 'var(--blk)', style: 'fill:var(--blk)' }, t));
  for (const s of sizes) svg.append(el('text', { x: x(s.h), y: H - 10, 'text-anchor': 'middle', class: 'axis' }, `${s.h}p`));
  for (const fps of [50, 25]) for (const [key, col] of [['sign', 'var(--fing)'], ['text', 'var(--text)']]) {
    const cs = lane.cells.filter(c => c.fps === fps).sort((a, b) => a.h - b.h);
    if (cs.length > 1) svg.append(el('polyline', { points: cs.map(c => `${x(c.h)},${y(c[K(key)])}`).join(' '), fill: 'none', stroke: col, 'stroke-width': 2, 'stroke-dasharray': fps === 25 ? '5 4' : '' }));
  }
  const by = c => y(Math.max(0, Math.min(100, 100 - (c.block_x - 1) * 100)));
  for (const fps of [50, 25]) {
    const cs = lane.cells.filter(c => c.fps === fps && c.block_x).sort((a, b) => a.h - b.h);
    if (cs.length > 1) svg.append(el('polyline', { points: cs.map(c => `${x(c.h)},${by(c)}`).join(' '), fill: 'none', stroke: 'var(--blk)', 'stroke-width': 1.5, 'stroke-dasharray': fps === 25 ? '5 4' : '' }));
    for (const c of cs) { const cx = x(c.h), cy = by(c); svg.append(el('path', { d: `M${cx} ${cy - 5}L${cx + 5} ${cy + 4}L${cx - 5} ${cy + 4}Z`, fill: fps === 25 ? 'var(--card)' : 'var(--blk)', stroke: 'var(--blk)', 'stroke-width': 1.5 })); }
  }
  const ry = c => y(Math.max(0, Math.min(100, 100 - (c.blur_x - 1) * 100)));
  for (const fps of [50, 25]) {
    const cs = lane.cells.filter(c => c.fps === fps && c.blur_x).sort((a, b) => a.h - b.h);
    if (cs.length > 1) svg.append(el('polyline', { points: cs.map(c => `${x(c.h)},${ry(c)}`).join(' '), fill: 'none', stroke: 'var(--blr)', 'stroke-width': 1.5, 'stroke-dasharray': fps === 25 ? '5 4' : '' }));
    for (const c of cs) { const cx = x(c.h), cy = ry(c); svg.append(el('path', { d: `M${cx} ${cy - 5}L${cx + 5} ${cy}L${cx} ${cy + 5}L${cx - 5} ${cy}Z`, fill: fps === 25 ? 'var(--card)' : 'var(--blr)', stroke: 'var(--blr)', 'stroke-width': 1.5 })); }
  }
  for (const c of lane.cells) for (const [key, col] of [['sign', 'var(--fing)'], ['text', 'var(--text)']]) {
    const off = lane.cells.some(o => o.h === c.h && o.fps !== c.fps) ? (c.fps === 50 ? -5 : 5) : 0;
    const cx = x(c.h) + off, cy = y(c[K(key)]);
    const g = el('g', { class: 'dot', tabindex: 0, role: 'button', 'aria-label': `${key === 'sign' ? 'Fingers' : 'Text'} ${c[K(key)].toFixed(1)}, ${label(c)}. Play sample.` });
    if (P(c)) g.append(el('circle', { cx, cy, r: 9, fill: 'none', stroke: 'var(--pick)', 'stroke-width': 2 }));
    g.append(key === 'sign' ? el('circle', { cx, cy, r: 5, fill: c.fps === 25 ? 'var(--card)' : col, stroke: col, 'stroke-width': 2 })
      : el('rect', { x: cx - 4.5, y: cy - 4.5, width: 9, height: 9, fill: c.fps === 25 ? 'var(--card)' : col, stroke: col, 'stroke-width': 2 }));
    g.append(el('circle', { cx, cy, r: 14, class: 'hit' }));
    g.addEventListener('click', () => load(c));
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); load(c); } });
    g.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') showTip(e, c); });
    g.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') showTip(e, c); });
    g.addEventListener('pointerleave', () => $('tip').style.display = 'none');
    svg.append(g);
  }
  div.append(svg); return div;
}
function showTip(e, c) { const t = $('tip'); t.textContent = tipText(c); t.style.whiteSpace = 'pre-line'; t.style.display = 'block'; t.style.left = Math.min(innerWidth - 250, e.clientX + 14) + 'px'; t.style.top = (e.clientY + 14) + 'px'; }

function load(c) {
  const which = mode; cur[which] = c;
  const slot = $('slot' + which); slot.hidden = false; slot.innerHTML = '';
  const h3 = document.createElement('h3'); const a = document.createElement('span'); a.textContent = `${which}: ${label(c)}`; const b = document.createElement('span'); b.className = 'mut'; b.textContent = `${(c.bytes / 1e6).toFixed(1)} MB`; h3.append(a, b);
  const v = document.createElement('video'); v.src = c.sample; v.controls = true; v.playsInline = true; v.muted = true; v.loop = true; v.preload = 'auto';
  const n = document.createElement('div'); n.className = 'nums'; n.innerHTML = numbers(c);
  v.addEventListener('error', () => { n.innerHTML = 'This device could not play this sample (large sizes at 50 fps need H.264 Level 5.1 or 5.2). ' + numbers(c); });
  slot.append(h3, v, n);
  $('slots').classList.toggle('single', !cur.B);
  v.play().catch(() => {});
}
const vids = () => [...document.querySelectorAll('.slot video')];
$('play').onclick = () => { const vs = vids(); const paused = vs.some(v => v.paused); if (paused) { const t = Math.min(...vs.map(v => v.currentTime)); vs.forEach(v => { v.currentTime = t; v.play().catch(() => {}); }); } else vs.forEach(v => v.pause()); };
$('restart').onclick = () => vids().forEach(v => { v.currentTime = 0; v.play().catch(() => {}); });
$('clearB').onclick = () => { cur.B = null; $('slotB').hidden = true; $('slotB').innerHTML = ''; $('slots').classList.add('single'); setMode('A'); };
function setMode(m) { mode = m; $('modeA').setAttribute('aria-pressed', m === 'A'); $('modeB').setAttribute('aria-pressed', m === 'B'); $('slotA').classList.toggle('active', m === 'A'); $('slotB').classList.toggle('active', m === 'B'); }
$('modeA').onclick = () => setMode('A'); $('modeB').onclick = () => setMode('B');
const draw = () => { $('grid').innerHTML = ''; for (const lane of DATA.lanes) $('grid').append(panel(lane)); };
draw();
// Views by hash: #pick-512k opens that lane's pick; #512k-1616x912-50fps opens one cell.
const all = DATA.lanes.flatMap(l => l.cells), idOf = c => c.sample.replace(/^samples\/|\.mp4$/g, '');
const picks = $('picks');
function drawPicks() { picks.innerHTML = ''; picks.append('Rule’s pick per lane:'); for (const l of DATA.lanes) { const c = l.cells.find(P), a = document.createElement('a'); a.href = `#pick-${l.kbps}k`; a.textContent = `${l.kbps}k: ${c.h}p @ ${c.fps}`; picks.append(a); } }
drawPicks();
function setScore(m) { SCORE = m; $('scorePf').setAttribute('aria-pressed', m === 'pf'); $('scoreMo').setAttribute('aria-pressed', m === 'mo'); draw(); drawPicks(); }
$('scorePf').onclick = () => setScore('pf'); $('scoreMo').onclick = () => setScore('mo');
function route() {
  const h = location.hash.slice(1), m = /^pick-(\d+)k$/.exec(h);
  const c = m ? DATA.lanes.find(l => l.kbps === +m[1])?.cells.find(P) : all.find(c => idOf(c) === h);
  if (c && cur.A !== c) { setMode('A'); load(c); $('player').scrollIntoView({ block: 'end' }); }
}
addEventListener('hashchange', route); route();
</script>
</body>
</html>
'''

main()
