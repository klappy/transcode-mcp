// Pure helpers for the sign-language settings screen. No I/O.
// Every frame-counted control is declared in seconds and derived per output fps,
// so changing frame rate never silently changes temporal reach.

export const toFrames = (seconds, fps) => Math.max(0, Math.round(seconds * fps));
export const toMerange = (pxPerSecond, fps, height) => Math.max(16, Math.ceil((pxPerSecond * height) / 544 / fps));

// H.264 DPB limits (MaxDpbMbs) for levels phones decode in hardware.
// Level 5.2 is needed only for 3840x2160 at 50 fps; not every phone decodes it.
const MAX_DPB_MBS = { '4.1': 32768, '4.2': 34816, '5.1': 184320, '5.2': 184320 };
const MAX_MBPS = { '4.1': 245760, '4.2': 522240, '5.1': 983040, '5.2': 2073600 };
export function h264Level(width, height, fps) {
  const mbs = Math.ceil(width / 16) * Math.ceil(height / 16);
  for (const level of ['4.1', '4.2', '5.1', '5.2']) if (mbs * fps <= MAX_MBPS[level]) return { level, maxRefs: Math.min(16, Math.floor(MAX_DPB_MBS[level] / mbs)) };
  throw Error(`No phone-class H.264 level for ${width}x${height}@${fps}`);
}

// Scored and ROI regions as fractions of the frame: signer box and verse label.
export const BOXES = { label: { x: 0.75, y: 0.03, w: 0.25, h: 0.1 }, sign: { x: 0.2, y: 0.1, w: 0.6, h: 0.9 } };
const TOP_LEVEL = ['preset', 'tune', 'scaleFlags', 'vbvMaxMult', 'vbvBufMult', 'roi'];

// ROI value 'L<qp>_S<qp>_B<qp>': QP offsets for label, signer box and backdrop.
// FFmpeg gives the first region listed priority where regions overlap, so the
// order is label, signer, whole frame. addroi's qoffset is a fraction of the
// 8-bit QP range (51). libx264 ignores ROI when aq-mode is 0, so an ROI job
// must run with aq-mode >= 1 (strength 0 is allowed).
export function roiFilters(value) {
  const m = /^L(-?[\d.]+)_S(-?[\d.]+)_B(-?[\d.]+)$/.exec(value);
  if (!m) throw Error('Bad roi value ' + value);
  const f = (b, qp) => `addroi=x=iw*${b.x}:y=ih*${b.y}:w=iw*${b.w}:h=ih*${b.h}:qoffset=${(Number(qp) / 51).toFixed(4)}`;
  return [f(BOXES.label, m[1]), f(BOXES.sign, m[2]), f({ x: 0, y: 0, w: 1, h: 1 }, m[3])];
}

// Settings that silently cancel or rewrite each other. Returned as notes on the job.
export function conflicts(job, ctx) {
  const x = job.x264, notes = [];
  const mbtree = x.mbtree !== 0, aqMode = x['aq-mode'] ?? 1;
  if (aqMode === 0 && mbtree) notes.push('aq-mode=0 with mbtree on: x264 rewrites it to aq-mode=1 strength 0');
  if (job.roi && aqMode === 0) notes.push('roi with aq-mode=0: FFmpeg drops the ROI; use aq-mode=1:aq-strength=0');
  if (x['rc-lookahead'] > 250) notes.push('rc-lookahead above 250 frames is capped by x264');
  if (x['rc-lookahead'] > x.keyint) notes.push('rc-lookahead longer than keyint: reach is limited to the GOP');
  if (x.bframes > 16) notes.push('bframes above 16 is capped by x264');
  const psy = String(x['psy-rd'] ?? '1.0,0.0').split(',').map(Number);
  const shift = (psy[0] > 0 ? (psy[0] < 0.25 ? 1 : 2) : 0) + (psy[1] > 0 && x.trellis !== 0 ? (psy[1] < 0.25 ? 1 : 2) : 0);
  if (shift) notes.push(`psy lowers chroma-qp-offset by ${shift}: effective ${(x['chroma-qp-offset'] ?? 0) - shift}`);
  if (x.qcomp === 1 && mbtree) notes.push('qcomp=1 gives mbtree strength 0');
  return notes;
}

// Resolve one catalog value into concrete encoder fields.
function resolve(setting, value, ctx) {
  if (setting.unit === 'seconds') return toFrames(value, ctx.fps);
  if (setting.unit === 'pxPerSecond') return toMerange(value, ctx.fps, ctx.height);
  return value;
}

// Build the job for control (override undefined) or control + one override.
export function buildJob(catalog, ctx, override) {
  if (Array.isArray(override)) {
    // Each override is diffed against the control, so a later override never resets an earlier one.
    const control = buildJob(catalog, ctx), base = buildJob(catalog, ctx);
    for (const o of override) {
      const j = buildJob(catalog, ctx, o);
      for (const k of TOP_LEVEL) if (j[k] !== control[k]) base[k] = j[k];
      for (const [k, v] of Object.entries(j.x264)) if (v !== control.x264[k]) base.x264[k] = v;
    }
    return finish(base, ctx);
  }
  const x264 = {};
  for (const [k, v] of Object.entries(catalog.control.x264)) x264[k] = typeof v === 'object' ? toFrames(v.seconds, ctx.fps) : v;
  const job = { preset: catalog.control.preset, tune: null, scaleFlags: 'lanczos', vbvMaxMult: catalog.control.vbvMaxMult, vbvBufMult: catalog.control.vbvBufMult, x264 };
  if (override) {
    const setting = catalog.settings.find(s => s.key === override.key);
    if (!setting) throw Error('Unknown setting ' + override.key);
    const v = resolve(setting, override.value, ctx);
    if (TOP_LEVEL.includes(setting.key)) job[setting.key] = v;
    else x264[setting.key] = v;
  }
  return finish(job, ctx);
}

// Level clamp and conflict notes; applied after every override is merged.
function finish(job, ctx) {
  const { level, maxRefs } = h264Level(ctx.width, ctx.height, ctx.fps);
  delete job.clamped;
  if (job.x264.ref > maxRefs) { job.clamped = `ref ${job.x264.ref} clamped to ${maxRefs} at level ${level}`; job.x264.ref = maxRefs; }
  if (job.x264.ref < 1) job.x264.ref = 1;
  job.level = level;
  const notes = conflicts(job, ctx);
  if (notes.length) job.conflicts = notes; else delete job.conflicts;
  return job;
}

export function x264Params(job) {
  return Object.entries(job.x264).map(([k, v]) => `${k}=${v}`).join(':');
}

export function ffmpegArgs(job, ctx, { pass, passlog, output }) {
  const k = ctx.kbps;
  // The frame rate is set with the fps filter, not the -r output option: with FFmpeg 9.0, -r passes the first four
  // source frames before it starts dropping, so a half-rate encode runs three source frames late against its reference.
  const vf = [`fps=${ctx.fps}`, `scale=${ctx.width}:${ctx.height}:flags=${job.scaleFlags}`, ...(job.roi ? roiFilters(job.roi) : [])].join(',');
  return ['-v', 'error', '-y', '-i', ctx.source, '-t', String(ctx.seconds), '-an', '-vf', vf,
    '-c:v', 'libx264', '-preset', job.preset, ...(job.tune ? ['-tune', job.tune] : []), '-profile:v', 'high', '-level:v', job.level, '-pix_fmt', 'yuv420p',
    '-b:v', `${k}k`, '-maxrate', `${Math.round(k * job.vbvMaxMult)}k`, '-bufsize', `${Math.round(k * job.vbvBufMult)}k`,
    '-x264-params', x264Params(job), '-pass', String(pass), '-passlogfile', passlog,
    ...(pass === 1 ? ['-f', 'null', '/dev/null'] : [output])];
}

// Canon rate gate: achieved video rate within ±5% of target, else diagnostic only.
export function rateGate(bytes, seconds, kbps) {
  const achieved = (bytes * 8) / seconds / 1000;
  return { achievedKbps: Math.round(achieved * 10) / 10, withinGate: Math.abs(achieved - kbps) <= kbps * 0.05 };
}

export const jobId = override => Array.isArray(override) ? 'combo:' + override.map(o => `${o.key}=${o.value}`).join('+').replace(/[^A-Za-z0-9=.+:_-]/g, '_') : (override ? `${override.key}=${override.value}` : 'control').replace(/[^A-Za-z0-9=.+:_-]/g, '_');
