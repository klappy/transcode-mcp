// Local one-at-a-time screen of sign-language x264 settings. Resumable:
// results append to <out>/results.jsonl and finished ids are skipped.
// node run.mjs --source hi.mkv --reference fit60.mkv --out DIR [--seconds 30 --kbps 450 --fps 60 --width 960 --height 544 --ffmpeg PATH --only key,key]
import { spawnSync } from 'node:child_process';
import { readFileSync, appendFileSync, existsSync, mkdirSync, statSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { buildJob, ffmpegArgs, rateGate, jobId } from './policy.mjs';

const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const ctx = { source: arg('source'), seconds: Number(arg('seconds', 30)), kbps: Number(arg('kbps', 450)), fps: Number(arg('fps', 60)), width: Number(arg('width', 960)), height: Number(arg('height', 544)) };
const reference = arg('reference'), out = arg('out'), ff = arg('ffmpeg', 'ffmpeg'), only = arg('only')?.split(',');
if (!ctx.source || !reference || !out) throw Error('--source, --reference and --out are required');
mkdirSync(out, { recursive: true });
const catalog = JSON.parse(readFileSync(new URL('./catalog.json', import.meta.url)));
const resultsPath = join(out, 'results.jsonl');
const done = new Set(existsSync(resultsPath) ? readFileSync(resultsPath, 'utf8').trim().split('\n').filter(Boolean).map(l => JSON.parse(l).id) : []);

// Regions are fractions of the fit raster: signer box and verse label.
const REGIONS = { full: 'null', sign: 'crop=iw*0.6:ih*0.9:iw*0.2:ih*0.1', text: 'crop=iw*0.25:ih*0.1:iw*0.75:ih*0.03,scale=iw*4:ih*4' };
function vmaf(file, region) {
  const lavfi = `[0:v]scale=${ctx.width}:${ctx.height}:flags=lanczos,${REGIONS[region]}[d];[1:v]trim=duration=${ctx.seconds},${REGIONS[region]}[r];[d][r]libvmaf=n_threads=8:log_fmt=json:log_path=/dev/stdout`;
  const r = spawnSync(ff, ['-v', 'error', '-i', file, '-i', reference, '-lavfi', lavfi, '-f', 'null', '-'], { encoding: 'utf8', maxBuffer: 1 << 28 });
  return Math.round(JSON.parse(r.stdout).pooled_metrics.vmaf.mean * 100) / 100;
}
function run(args) { const r = spawnSync(ff, args, { encoding: 'utf8' }); if (r.status !== 0) throw Error(r.stderr.slice(-500)); }

function measure(id, file, encodeMs, extra) {
  const bytes = statSync(file).size;
  const row = { id, ...extra, bytes, encodeMs, ...rateGate(bytes, ctx.seconds, ctx.kbps), vmaf: { full: vmaf(file, 'full'), sign: vmaf(file, 'sign'), text: vmaf(file, 'text') }, ctx: { ...ctx, source: undefined }, at: new Date().toISOString() };
  appendFileSync(resultsPath, JSON.stringify(row) + '\n');
  console.log(id.padEnd(34), String(row.achievedKbps).padStart(6), 'kbps', row.withinGate ? ' ' : '!', 'sign', row.vmaf.sign, 'text', row.vmaf.text, 'full', row.vmaf.full, `${(encodeMs / 1000).toFixed(1)}s`);
  rmSync(file, { force: true });
}

function x264Job(override) {
  const id = jobId(override);
  if (done.has(id)) return;
  const job = buildJob(catalog, ctx, override), file = join(out, id + '.mp4'), passlog = join(out, 'pl_' + id);
  const t = Date.now();
  try { run(ffmpegArgs(job, ctx, { pass: 1, passlog })); run(ffmpegArgs(job, ctx, { pass: 2, passlog, output: file })); }
  catch (e) { appendFileSync(resultsPath, JSON.stringify({ id, error: String(e.message).slice(0, 300) }) + '\n'); console.log(id, 'FAILED'); return; }
  finally { for (const s of ['-0.log', '-0.log.mbtree', '-0.log.temp', '-0.log.mbtree.temp']) rmSync(passlog + s, { force: true }); }
  measure(id, file, Date.now() - t, { codec: 'h264', job });
}

// HEVC baselines: comparison only; H.264 remains the compatibility target.
function hevcBaseline(name, pixFmt) {
  const id = 'baseline:' + name;
  if (done.has(id)) return;
  const file = join(out, name + '.mp4'), stats = join(out, 'pl_' + name + '.log'), k = ctx.kbps;
  const t = Date.now();
  for (const pass of [1, 2]) run(['-v', 'error', '-y', '-i', ctx.source, '-t', String(ctx.seconds), '-an', '-vf', `scale=${ctx.width}:${ctx.height}:flags=lanczos`, '-r', String(ctx.fps), '-c:v', 'libx265', '-preset', 'medium', '-pix_fmt', pixFmt, '-b:v', `${k}k`,
    '-x265-params', `pass=${pass}:stats=${stats}:keyint=${ctx.fps * 30}:min-keyint=1:scenecut=60:rc-lookahead=${Math.round(1.333 * ctx.fps)}:vbv-maxrate=${k * 2}:vbv-bufsize=${k * 4}:log-level=error`, '-tag:v', 'hvc1', ...(pass === 1 ? ['-f', 'null', '/dev/null'] : [file])]);
  for (const s of ['', '.cutree']) rmSync(stats + s, { force: true });
  measure(id, file, Date.now() - t, { codec: 'hevc', pixFmt });
}

x264Job(undefined);
const combos = arg('combos');
if (combos) { for (const c of JSON.parse(readFileSync(combos, 'utf8'))) x264Job(c); process.exit(0); }
if (!only) { hevcBaseline('hevc-main', 'yuv420p'); hevcBaseline('hevc-main10', 'yuv420p10le'); }
for (const s of catalog.settings) if (!only || only.includes(s.key)) for (const value of s.values) x264Job({ key: s.key, value });
