// Zoom: wheel or pinch, drag to pan, presets; both clips share one zoom and position; pixels are shown unsmoothed when zoomed.
// Split view: two clips stacked on the same frame, A shown left of a draggable divider and B right of it, played in step.
function openSplit(srcA, labelA, srcB, labelB) {
  const mk = (t, css, txt) => { const e = document.createElement(t); if (css) e.style.cssText = css; if (txt != null) e.textContent = txt; return e; };
  const ov = mk('div', 'position:fixed;inset:0;z-index:1000;background:#000;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;font:13px -apple-system,BlinkMacSystemFont,Segoe UI,sans-serif');
  const stage = mk('div', 'position:relative;width:min(100vw,calc((100vh - 110px)*16/9));aspect-ratio:16/9;touch-action:none;user-select:none;-webkit-user-select:none;overflow:hidden');
  const vcss = 'position:absolute;inset:0;width:100%;height:100%;object-fit:fill;background:#000';
  const a = mk('video', vcss), b = mk('video', vcss);
  for (const [v, s] of [[a, srcA], [b, srcB]]) { v.src = s; v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'auto'; v.setAttribute('playsinline', ''); }
  const zoomer = mk('div', 'position:absolute;inset:0;transform-origin:0 0;will-change:transform');
  const line = mk('div', 'position:absolute;top:0;bottom:0;width:44px;margin-left:-22px;cursor:ew-resize;background:linear-gradient(90deg,transparent 21px,#fff 21px,#fff 23px,transparent 23px)');
  const knob = mk('div', 'position:absolute;top:50%;left:50%;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;background:#fff;color:#000;display:flex;align-items:center;justify-content:center;font-size:15px', '◀▶'); line.append(knob);
  const tag = 'position:absolute;top:6px;padding:3px 7px;border-radius:6px;background:rgba(0,0,0,.65);font-weight:600;max-width:46%';
  const la = mk('div', tag + ';left:6px', 'A · ' + labelA), lb = mk('div', tag + ';right:6px;text-align:right', 'B · ' + labelB);
  let P = 50, Z = 1, TX = 0, TY = 0, zlabel;
  const apply = () => {
    const r = stage.getBoundingClientRect(), W = r.width || 1, H = r.height || 1;
    TX = Math.min(0, Math.max(W - W * Z, TX)); TY = Math.min(0, Math.max(H - H * Z, TY));
    zoomer.style.transform = `translate(${TX}px,${TY}px) scale(${Z})`;
    a.style.imageRendering = b.style.imageRendering = Z > 1.01 ? 'pixelated' : 'auto';
    b.style.clipPath = `inset(0 0 0 ${Math.max(0, Math.min(100, (P / 100 * W - TX) / Z / W * 100))}%)`;
    line.style.left = P + '%'; if (zlabel) zlabel.textContent = `Zoom ${Z >= 10 ? Z.toFixed(0) : Z.toFixed(1)}×`;
  };
  const set = p => { P = Math.max(0, Math.min(100, p)); apply(); };
  const zoomAt = (z, cx, cy) => { z = Math.max(1, Math.min(16, z)); TX = cx - (cx - TX) * z / Z; TY = cy - (cy - TY) * z / Z; Z = z; apply(); };
  const zoomTo = (z, fx, fy) => { const r = stage.getBoundingClientRect(); Z = z; TX = r.width / 2 - fx * r.width * z; TY = r.height / 2 - fy * r.height * z; apply(); };
  const pts = new Map(); let mode = null, last = null;
  const local = e => { const r = stage.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top, r]; };
  stage.addEventListener('pointerdown', e => {
    stage.setPointerCapture(e.pointerId); pts.set(e.pointerId, local(e));
    if (pts.size === 1) { mode = (e.target === line || e.target === knob) ? 'div' : 'pan'; last = local(e); }
    else if (pts.size === 2) { mode = 'pinch'; const [p, q] = [...pts.values()]; last = [Math.hypot(p[0] - q[0], p[1] - q[1]), (p[0] + q[0]) / 2, (p[1] + q[1]) / 2]; }
  });
  stage.addEventListener('pointermove', e => {
    if (!pts.has(e.pointerId)) return; const l = local(e); pts.set(e.pointerId, l);
    if (mode === 'div') set(l[0] / l[2].width * 100);
    else if (mode === 'pan') { TX += l[0] - last[0]; TY += l[1] - last[1]; last = l; apply(); }
    else if (mode === 'pinch' && pts.size === 2) { const [p, q] = [...pts.values()]; const d = Math.hypot(p[0] - q[0], p[1] - q[1]), cx = (p[0] + q[0]) / 2, cy = (p[1] + q[1]) / 2; TX += cx - last[1]; TY += cy - last[2]; zoomAt(Z * d / (last[0] || d), cx, cy); last = [d, cx, cy]; }
  });
  const up = e => { pts.delete(e.pointerId); mode = pts.size === 1 ? 'pan' : null; if (pts.size === 1) last = [...pts.values()][0]; };
  stage.addEventListener('pointerup', up); stage.addEventListener('pointercancel', up);
  stage.addEventListener('wheel', e => { e.preventDefault(); const l = local(e); zoomAt(Z * Math.exp(-e.deltaY * (e.ctrlKey ? 0.02 : 0.004)), l[0], l[1]); }, { passive: false });
  addEventListener('resize', apply);
  zoomer.append(a, b); stage.append(zoomer, line, la, lb); set(50);
  const bar = mk('div', 'display:flex;flex-wrap:wrap;gap:6px;justify-content:center');
  const btn = (t, f) => { const x = mk('button', 'font:inherit;padding:7px 12px;border-radius:8px;border:1px solid #555;background:#222;color:#fff', t); x.onclick = f; bar.append(x); return x; };
  const play = btn('Pause', () => { if (a.paused) { b.currentTime = a.currentTime; a.play().catch(() => {}); b.play().catch(() => {}); play.textContent = 'Pause'; } else { a.pause(); b.pause(); b.currentTime = a.currentTime; play.textContent = 'Play'; } });
  let rate = 1; const slow = btn('Speed 1×', () => { rate = rate === 1 ? 0.5 : rate === 0.5 ? 0.25 : 1; a.playbackRate = b.playbackRate = rate; slow.textContent = `Speed ${rate}×`; });
  const step = d => { a.pause(); b.pause(); play.textContent = 'Play'; const t = Math.max(0, Math.round(a.currentTime * 25 + d) / 25) + 0.001; a.currentTime = b.currentTime = t; };
  btn('◀ Step', () => step(-1)); btn('Step ▶', () => step(1));
  btn('Restart', () => { a.currentTime = b.currentTime = 0; });
  btn('50/50', () => set(50));
  for (const z of [1, 2, 4, 8]) btn(z + '×', () => { const r = stage.getBoundingClientRect(); zoomAt(z, r.width / 2, r.height / 2); });
  btn('Hands', () => zoomTo(2.5, 0.5, 0.62));
  zlabel = mk('span', 'align-self:center;opacity:.8;min-width:70px', 'Zoom 1.0×'); bar.append(zlabel);
  const sync = setInterval(() => { if (!a.paused && Math.abs(a.currentTime - b.currentTime) > 0.06) b.currentTime = a.currentTime; }, 400);
  a.addEventListener('seeked', () => { if (a.paused) return; });
  btn('Close', () => { clearInterval(sync); a.pause(); b.pause(); ov.remove(); });
  ov.append(stage, bar); document.body.append(ov); apply();
  a.play().catch(() => {}); b.play().catch(() => {});
}
