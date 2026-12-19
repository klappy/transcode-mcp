// Split view: two clips stacked on the same frame, A shown left of a draggable divider and B right of it, played in step.
function openSplit(srcA, labelA, srcB, labelB) {
  const mk = (t, css, txt) => { const e = document.createElement(t); if (css) e.style.cssText = css; if (txt != null) e.textContent = txt; return e; };
  const ov = mk('div', 'position:fixed;inset:0;z-index:1000;background:#000;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;font:13px -apple-system,BlinkMacSystemFont,Segoe UI,sans-serif');
  const stage = mk('div', 'position:relative;width:min(100vw,calc((100vh - 64px)*16/9));aspect-ratio:16/9;touch-action:none;user-select:none;-webkit-user-select:none;overflow:hidden');
  const vcss = 'position:absolute;inset:0;width:100%;height:100%;object-fit:fill;background:#000';
  const a = mk('video', vcss), b = mk('video', vcss);
  for (const [v, s] of [[a, srcA], [b, srcB]]) { v.src = s; v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'auto'; v.setAttribute('playsinline', ''); }
  const line = mk('div', 'position:absolute;top:0;bottom:0;width:2px;margin-left:-1px;background:#fff;box-shadow:0 0 4px #000');
  const knob = mk('div', 'position:absolute;top:50%;left:50%;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;background:#fff;color:#000;display:flex;align-items:center;justify-content:center;font-size:15px', '◀▶'); line.append(knob);
  const tag = 'position:absolute;top:6px;padding:3px 7px;border-radius:6px;background:rgba(0,0,0,.65);font-weight:600;max-width:46%';
  const la = mk('div', tag + ';left:6px', 'A · ' + labelA), lb = mk('div', tag + ';right:6px;text-align:right', 'B · ' + labelB);
  const set = p => { p = Math.max(0, Math.min(100, p)); b.style.clipPath = `inset(0 0 0 ${p}%)`; line.style.left = p + '%'; };
  const drag = e => { const r = stage.getBoundingClientRect(); set((e.clientX - r.left) / r.width * 100); };
  stage.addEventListener('pointerdown', e => { stage.setPointerCapture(e.pointerId); drag(e); stage.onpointermove = drag; });
  stage.addEventListener('pointerup', () => { stage.onpointermove = null; });
  stage.addEventListener('pointercancel', () => { stage.onpointermove = null; });
  stage.append(a, b, line, la, lb); set(50);
  const bar = mk('div', 'display:flex;flex-wrap:wrap;gap:6px;justify-content:center');
  const btn = (t, f) => { const x = mk('button', 'font:inherit;padding:7px 12px;border-radius:8px;border:1px solid #555;background:#222;color:#fff', t); x.onclick = f; bar.append(x); return x; };
  const play = btn('Pause', () => { if (a.paused) { b.currentTime = a.currentTime; a.play().catch(() => {}); b.play().catch(() => {}); play.textContent = 'Pause'; } else { a.pause(); b.pause(); b.currentTime = a.currentTime; play.textContent = 'Play'; } });
  let rate = 1; const slow = btn('Speed 1×', () => { rate = rate === 1 ? 0.5 : rate === 0.5 ? 0.25 : 1; a.playbackRate = b.playbackRate = rate; slow.textContent = `Speed ${rate}×`; });
  const step = d => { a.pause(); b.pause(); play.textContent = 'Play'; const t = Math.max(0, Math.round(a.currentTime * 25 + d) / 25) + 0.001; a.currentTime = b.currentTime = t; };
  btn('◀ Step', () => step(-1)); btn('Step ▶', () => step(1));
  btn('Restart', () => { a.currentTime = b.currentTime = 0; });
  btn('50/50', () => set(50));
  const sync = setInterval(() => { if (!a.paused && Math.abs(a.currentTime - b.currentTime) > 0.06) b.currentTime = a.currentTime; }, 400);
  a.addEventListener('seeked', () => { if (a.paused) return; });
  btn('Close', () => { clearInterval(sync); a.pause(); b.pause(); ov.remove(); });
  ov.append(stage, bar); document.body.append(ov);
  a.play().catch(() => {}); b.play().catch(() => {});
}
