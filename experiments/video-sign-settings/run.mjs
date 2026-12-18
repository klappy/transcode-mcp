// Local screen of sign-language encoder settings. Resumable: results append to
// <out>/results.jsonl and finished ids are skipped.
// node run.mjs --source hi.mkv --reference view.mkv --out DIR [--seconds 30 --kbps 450 --fps 60 --width 960 --height 544
//   --view-width W --view-height H --ref-fps 60 --dist-filter F --ffmpeg PATH --only key,key --combos file.json --baselines file.json --keep DIR --cpu N]
// --cpu N keeps each ffmpeg process to about N cores (decoder, encoder and scorer threads are capped).
// Scores are taken at the view size (default: the encode size) against a lossless
// reference of that size. --dist-filter maps the encode's frames onto the reference's
// frames (default fps=<ref-fps>, which repeats frames of a lower-rate encode).
// Both streams are then renumbered, so frames pair by index. Pairing by timestamp
// is wrong here: Matroska rounds timestamps to 1 ms, and libvmaf then compares one
// frame in three with the previous reference frame.
import { spawnSync } from 'node:child_process';
import { readFileSync, appendFileSync, writeFileSync, existsSync, mkdirSync, statSync, rmSync, copyFileSync } from 'node:fs';
import { join } from 'node:path';
import { buildJob, ffmpegArgs, rateGate, jobId, BOXES } from './policy.mjs';
import { pool } from './pool.mjs';

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const ctx = { source: arg('source'), seconds: Number(arg('seconds', 30)), kbps: Number(arg('kbps', 450)), fps: Number(arg('fps', 60)), width: Number(arg('width', 960)), height: Number(arg('height', 544)) };
ctx.viewWidth = Number(arg('view-width', ctx.width)); ctx.viewHeight = Number(arg('view-height', ctx.height)); ctx.refFps = Number(arg('ref-fps', 60));
const distFilter = arg('dist-filter', `fps=${ctx.refFps}`), frames = Math.round(ctx.seconds * ctx.refFps);
const cpu = Number(arg('cpu', 0)), enc = cpu ? Math.max(1, cpu - 2) : 0;
const reference = arg('reference'), out = arg('out'), ff = arg('ffmpeg', 'ffmpeg'), only = arg('only')?.split(','), keep = arg('keep');
if (!ctx.source || !reference || !out) throw Error('--source, --reference and --out are required');
mkdirSync(out, { recursive: true });
if (keep) mkdirSync(keep, { recursive: true });
const catalog = JSON.parse(readFileSync(new URL('./catalog.json', import.meta.url)));
const resultsPath = join(out, 'results.jsonl');
const done = new Set(existsSync(resultsPath) ? readFileSync(resultsPath, 'utf8').trim().split('\n').filter(Boolean).map(l => JSON.parse(l)).filter(r => !r.error).map(r => r.id) : []);

const crop = b => `crop=iw*${b.w}:ih*${b.h}:iw*${b.x}:ih*${b.y}`;
const REGIONS = { full: 'null', sign: crop(BOXES.sign), text: `${crop(BOXES.label)},scale=iw*4:ih*4` };
const byIndex = `settb=1/${ctx.refFps},setpts=N,trim=end_frame=${frames}`;
const toView = `${distFilter},${byIndex},scale=${ctx.viewWidth}:${ctx.viewHeight}:flags=lanczos`;
function libvmaf(file, distFilters, region, extra = '') {
  const lavfi = `[0:v]${distFilters},${REGIONS[region]}[d];[1:v]${byIndex},${REGIONS[region]}[r];[d][r]libvmaf=n_threads=${cpu ? Math.max(1, cpu - 2) : 10}:log_fmt=json:log_path=/dev/stdout${extra}`;
  const r = spawnSync(ff, ['-v', 'error', ...(cpu ? ['-filter_complex_threads', '1', '-threads', '1'] : []), '-i', file, ...(cpu ? ['-threads', '1'] : []), '-i', reference, '-lavfi', lavfi, '-f', 'null', '-'], { encoding: 'utf8', maxBuffer: 1 << 29 });
  if (r.status !== 0) throw Error(r.stderr.slice(-300));
  const scored = JSON.parse(r.stdout).frames.map(f => f.metrics);
  if (Math.abs(scored.length * (extra.includes('n_subsample=6') ? 6 : 1) - frames) > 6) throw Error(`scored ${scored.length} frames, expected ${frames}: encode and reference do not line up`);
  return scored;
}
const vmaf = (file, region) => pool(libvmaf(file, toView, region).map(m => m.vmaf));
// CAMBI banding (0 = none; visible from about 5) on the whole frame, every 6th frame.
const cambiOf = (file, filters) => { const p = pool(libvmaf(file, filters, 'full', ':feature=name=cambi:n_subsample=6').map(m => m.cambi), 3); return { mean: p.mean, p95: p.p95, max: p.max }; };
const refCambiPath = join(out, 'reference-cambi.json');
const refCambi = existsSync(refCambiPath) ? JSON.parse(readFileSync(refCambiPath)) : cambiOf(reference, byIndex);
writeFileSync(refCambiPath, JSON.stringify(refCambi));

function run(args) { const r = spawnSync(ff, args, { encoding: 'utf8' }); if (r.status !== 0) throw Error(r.stderr.slice(-500)); }
// x264 writes the settings it actually used into the stream; record the ones that get rewritten.
function effective(file) {
  const m = /options: ([ -~]+)/.exec(readFileSync(file).subarray(0, 1 << 16).toString('latin1'));
  if (!m) return undefined;
  const o = Object.fromEntries(m[1].split(' ').map(kv => kv.split('=')));
  return Object.fromEntries(['ref', 'bframes', 'keyint', 'rc_lookahead', 'mbtree', 'qcomp', 'aq', 'psy_rd', 'chroma_qp_offset', 'me', 'subme', 'trellis', 'deblock'].map(k => [k, o[k]]));
}

function measure(id, file, encodeMs, extra) {
  const bytes = statSync(file).size;
  const cambi = cambiOf(file, toView);
  const row = { id, ...extra, bytes, encodeMs, fpsEncoded: Math.round((ctx.seconds * ctx.fps) / (encodeMs / 1000)), ...rateGate(bytes, ctx.seconds, ctx.kbps),
    vmaf: { full: vmaf(file, 'full'), sign: vmaf(file, 'sign'), text: vmaf(file, 'text') }, cambi: { ...cambi, reference: refCambi.mean, added: Math.round((cambi.mean - refCambi.mean) * 1000) / 1000 },
    effective: extra.codec === 'h264' ? effective(file) : undefined, ctx: { ...ctx, source: undefined, cpu: cpu || undefined }, at: new Date().toISOString() };
  appendFileSync(resultsPath, JSON.stringify(row) + '\n');
  const v = row.vmaf;
  console.log(id.padEnd(40), String(row.achievedKbps).padStart(6), 'kbps', row.withinGate ? ' ' : '!', 'sign', v.sign.mean, `p5 ${v.sign.p5}`, 'text', v.text.mean, `p5 ${v.text.p5}`, 'full', v.full.mean, 'cambi', cambi.mean, `${(encodeMs / 1000).toFixed(1)}s`);
  if (keep) copyFileSync(file, join(keep, id.replace(/[^A-Za-z0-9=.+_-]/g, '_') + '.mp4'));
  rmSync(file, { force: true });
}
const fail = (id, e) => { appendFileSync(resultsPath, JSON.stringify({ id, error: String(e.message).slice(0, 300) }) + '\n'); console.log(id, 'FAILED', String(e.message).slice(0, 200)); };

// Cap one encode command: 2 decoder threads before the input, the rest for the encoder.
function capped(args, encoderArgs = ['-threads', String(enc)]) {
  if (!cpu) return args;
  const i = args.indexOf('-i'), o = args.length - (args.at(-2) === 'null' ? 3 : 1);
  return [...args.slice(0, i), '-threads', '2', '-filter_threads', '1', ...args.slice(i, o), ...encoderArgs, ...args.slice(o)];
}

function x264Job(override) {
  const id = jobId(override);
  if (done.has(id)) return;
  const job = buildJob(catalog, ctx, override), file = join(out, 'enc.mp4'), passlog = join(out, 'pl');
  const t = Date.now();
  try { for (const pass of [1, 2]) run(capped(ffmpegArgs(job, ctx, { pass, passlog, output: file }))); measure(id, file, Date.now() - t, { codec: 'h264', job }); }
  catch (e) { fail(id, e); }
  finally { for (const s of ['-0.log', '-0.log.mbtree', '-0.log.temp', '-0.log.mbtree.temp']) rmSync(passlog + s, { force: true }); }
}

// Other-codec baselines: comparison only; H.264 remains the delivery codec.
// Each entry: { name, codec, args: [...ffmpeg args], params: 'x265 params', passes: 1|2 }.
function baseline(b) {
  const id = 'baseline:' + b.name;
  if (done.has(id)) return;
  const file = join(out, 'enc.mp4'), stats = join(out, 'pl_base.log'), k = ctx.kbps, passes = b.passes ?? 2;
  const common = ['-v', 'error', '-y', '-i', ctx.source, '-t', String(ctx.seconds), '-an', '-vf', `scale=${ctx.width}:${ctx.height}:flags=lanczos`, '-r', String(ctx.fps), '-b:v', `${k}k`, ...b.args.map(a => a === '{keyint}' ? String(ctx.fps * 30) : a)];
  const t = Date.now();
  try {
    for (let pass = 1; pass <= passes; pass++) {
      const x265 = b.codec === 'hevc' ? ['-x265-params', `${passes === 2 ? `pass=${pass}:stats=${stats}:` : ''}keyint=${ctx.fps * 30}:min-keyint=1:scenecut=60:rc-lookahead=${Math.min(250, Math.round(1.333 * ctx.fps))}:vbv-maxrate=${k * 2}:vbv-bufsize=${k * 4}:log-level=error${cpu ? `:pools=${enc}:frame-threads=2` : ''}${b.params ? ':' + b.params : ''}`, '-tag:v', 'hvc1'] : [];
      const limit = !cpu ? [] : b.codec === 'hevc' ? [] : b.codec === 'av1' ? ['-svtav1-params', `lp=${enc}`] : ['-threads', String(enc)];
      run(capped([...common, ...x265, ...(pass < passes ? ['-f', 'null', '/dev/null'] : [file])], limit));
    }
    measure(id, file, Date.now() - t, { codec: b.codec, baseline: b });
  } catch (e) { fail(id, e); }
  finally { for (const s of ['', '.cutree', '.temp', '.cutree.temp']) rmSync(stats + s, { force: true }); }
}
const DEFAULT_BASELINES = [
  { name: 'hevc-main', codec: 'hevc', args: ['-c:v', 'libx265', '-preset', 'medium', '-pix_fmt', 'yuv420p'] },
  { name: 'hevc-main10', codec: 'hevc', args: ['-c:v', 'libx265', '-preset', 'medium', '-pix_fmt', 'yuv420p10le'] },
];

x264Job(undefined);
const combos = arg('combos'), baselines = arg('baselines');
if (baselines) for (const b of JSON.parse(readFileSync(baselines, 'utf8'))) baseline(b);
if (combos) for (const c of JSON.parse(readFileSync(combos, 'utf8'))) x264Job(c);
if (combos || baselines) process.exit(0);
if (!only) DEFAULT_BASELINES.forEach(baseline);
for (const s of catalog.settings) if (!only || only.includes(s.key)) for (const value of s.values) x264Job({ key: s.key, value });
