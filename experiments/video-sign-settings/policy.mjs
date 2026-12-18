// Pure helpers for the sign-language settings screen. No I/O.
// Every frame-counted control is declared in seconds and derived per output fps,
// so changing frame rate never silently changes temporal reach.

export const toFrames = (seconds, fps) => Math.max(0, Math.round(seconds * fps));
export const toMerange = (pxPerSecond, fps, height) => Math.max(16, Math.ceil((pxPerSecond * height) / 544 / fps));

// H.264 DPB limits (MaxDpbMbs) for levels phones decode in hardware.
const MAX_DPB_MBS = { '4.1': 32768, '4.2': 34816, '5.1': 184320 };
const MAX_MBPS = { '4.1': 245760, '4.2': 522240, '5.1': 983040 };
export function h264Level(width, height, fps) {
  const mbs = Math.ceil(width / 16) * Math.ceil(height / 16);
  for (const level of ['4.1', '4.2', '5.1']) if (mbs * fps <= MAX_MBPS[level]) return { level, maxRefs: Math.min(16, Math.floor(MAX_DPB_MBS[level] / mbs)) };
  throw Error(`No phone-class H.264 level for ${width}x${height}@${fps}`);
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
    const base = buildJob(catalog, ctx);
    for (const o of override) { const j = buildJob(catalog, ctx, o); for (const k of ['preset', 'tune', 'scaleFlags', 'vbvMaxMult', 'vbvBufMult']) if (j[k] !== base[k]) base[k] = j[k]; for (const [k, v] of Object.entries(j.x264)) if (v !== buildJob(catalog, ctx).x264[k]) base.x264[k] = v; if (j.clamped) base.clamped = j.clamped; }
    return base;
  }
  const x264 = {};
  for (const [k, v] of Object.entries(catalog.control.x264)) x264[k] = typeof v === 'object' ? toFrames(v.seconds, ctx.fps) : v;
  const job = { preset: catalog.control.preset, tune: null, scaleFlags: 'lanczos', vbvMaxMult: catalog.control.vbvMaxMult, vbvBufMult: catalog.control.vbvBufMult, x264 };
  if (override) {
    const setting = catalog.settings.find(s => s.key === override.key);
    if (!setting) throw Error('Unknown setting ' + override.key);
    const v = resolve(setting, override.value, ctx);
    if (['preset', 'tune', 'scaleFlags', 'vbvMaxMult', 'vbvBufMult'].includes(setting.key)) job[setting.key] = v;
    else x264[setting.key] = v;
  }
  const { level, maxRefs } = h264Level(ctx.width, ctx.height, ctx.fps);
  if (x264.ref > maxRefs) { x264.ref = maxRefs; job.clamped = `ref clamped to ${maxRefs} at level ${level}`; }
  if (x264.ref < 1) x264.ref = 1;
  job.level = level;
  return job;
}

export function x264Params(job) {
  return Object.entries(job.x264).map(([k, v]) => `${k}=${v}`).join(':');
}

export function ffmpegArgs(job, ctx, { pass, passlog, output }) {
  const k = ctx.kbps;
  const vf = `scale=${ctx.width}:${ctx.height}:flags=${job.scaleFlags}`;
  return ['-v', 'error', '-y', '-i', ctx.source, '-t', String(ctx.seconds), '-an', '-vf', vf, '-r', String(ctx.fps),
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
