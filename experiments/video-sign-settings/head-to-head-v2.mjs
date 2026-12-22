// Head-to-head matrix: every codec variant in head-to-head.json across the
// size x frame-rate x bitrate matrix and the bitrate curve, scored at every view size.
// Comparison evidence only: H.264 stays the delivery codec.
//
//   node head-to-head-v2.mjs --plan head-to-head.json --inputs <inputs.json> --out <new dir> --cpu 6 [--attempts 2]
//                         [--timeout-minutes 90] [--only-variant a,b] [--break-lock] [--dry-run]
//   --cpu N is required; --no-cpu-cap runs without thread limits instead.
//
// inputs.json (machine-specific, not in the repo):
//   { "ffmpeg": "/path/ffmpeg",
//     "families": { "60": { "source": "<lossless 1616x912 60 fps>", "references": { "1616x912": "...", "960x544": "..." } },
//                   "50": { "source": "<lossless 1616x912 50 fps>", "references": { "1616x912": "...", "960x544": "..." } } } }
//
// Safety and resumption:
// - Reads the inputs; writes only inside --out. --out must be new, or a folder this tool made with the same plan.
// - One run per output folder: <out>/LOCK holds the running process id. A second run on the same folder
//   refuses to start. A lock left by a run that is no longer alive on this machine is taken over;
//   --break-lock overrides a lock that cannot be checked.
// - One ffmpeg at a time. --cpu N caps decoder, encoder and scorer threads to about N cores.
// - Every finished cell is one line in <out>/results.jsonl. A cell that fails is recorded with
//   status "failed", the stage and the error text, and the run continues with the next cell.
//   Re-running the same command skips finished cells and retries failed ones until --attempts is used up.
// - Any single ffmpeg command that runs longer than --timeout-minutes is killed and its cell recorded as failed.
// - To stop after the current cell: create the file <out>/STOP (delete it before resuming). To stop at once: kill the node
//   process and its ffmpeg child; the cell in flight is simply redone on the next run.
// - <out>/summary.md is rewritten after every cell. It always lists every variant and cell in the plan,
//   whatever --only-variant says, and its title reads PARTIAL until every cell in the plan is ok.
// - <out>/runs.jsonl gets one line per start of this tool (time, process id, filter, CPU cap).
// - Exit code 0: every cell in the plan is ok. 2: the matrix is partial (failed, not run, or filtered). 3: stopped by the STOP file.
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync, appendFileSync, writeFileSync, existsSync, mkdirSync, copyFileSync, statSync, rmSync } from 'node:fs';
import { hostname } from 'node:os';
import { join } from 'node:path';
import { buildJob, ffmpegArgs, rateGate, BOXES } from './policy.mjs';
import { pool } from './pool.mjs';

const argv = process.argv.slice(2);
const flag = k => argv.includes('--' + k);
const arg = (k, d) => { const i = argv.indexOf('--' + k); return i >= 0 && i + 1 < argv.length ? argv[i + 1] : d; };
const planPath = arg('plan'), inputsPath = arg('inputs'), out = arg('out'), dryRun = flag('dry-run');
if (!planPath || !inputsPath || !out) throw Error('--plan, --inputs and --out are required');
const cpu = Number(arg('cpu', 0)), encThreads = cpu ? Math.max(1, cpu - 2) : 0, scoreThreads = cpu ? Math.max(1, cpu - 2) : 10;
if (!cpu && !flag('no-cpu-cap')) throw Error('--cpu N is required (or pass --no-cpu-cap to run without thread limits)');
const commandTimeoutMs = Number(arg('timeout-minutes', 90)) * 60000;
const maxAttempts = Number(arg('attempts', 2)), onlyVariant = arg('only-variant')?.split(',');
const planText = readFileSync(planPath, 'utf8'), plan = JSON.parse(planText), inputs = JSON.parse(readFileSync(inputsPath, 'utf8'));
const planHash = createHash('sha256').update(planText).digest('hex');
const catalog = JSON.parse(readFileSync(new URL('./catalog.json', import.meta.url)));
const ff = inputs.ffmpeg, seconds = plan.seconds;

// ---- cells: the matrix plus the curve, each cell listed once ----
const cells = [];
function addCell(width, height, fps, kbps, set) {
  const key = `${width}x${height}@${fps}fps@${kbps}k`, found = cells.find(c => c.key === key);
  if (found) found.sets.push(set); else cells.push({ key, width, height, fps, kbps, sets: [set] });
}
// A plan with "lanes" lists its cells per target bitrate: [{ kbps, sizes: [[w, h], ...], fps: [...] }]. Otherwise matrix plus curve.
if (plan.lanes) { for (const lane of plan.lanes) for (const [w, h] of lane.sizes) for (const fps of lane.fps) addCell(w, h, fps, lane.kbps, 'lane'); }
else {
  for (const [w, h] of plan.matrix.sizes) for (const fps of plan.matrix.fps) for (const k of plan.matrix.kbps) addCell(w, h, fps, k, 'matrix');
  for (const k of plan.curve.kbps) addCell(plan.curve.size[0], plan.curve.size[1], plan.curve.fps, k, 'curve');
}
const allVariants = plan.variants;
if (onlyVariant) for (const name of onlyVariant) if (!allVariants.some(v => v.name === name)) throw Error(`--only-variant names a variant that is not in the plan: ${name}`);
const variants = allVariants.filter(v => !onlyVariant || onlyVariant.includes(v.name));
const viewKey = v => `${v[0]}x${v[1]}`;
function familyOf(fps) {
  const f = plan.families.find(f => f.fps.includes(fps));
  if (!f) throw Error(`No source family for ${fps} fps`);
  const files = inputs.families[f.name];
  if (!files) throw Error(`inputs.json has no family "${f.name}"`);
  return { ...f, ...files };
}

// ---- input checks: everything must exist before any work starts ----
const inputFiles = [ff];
for (const f of plan.families) { const files = inputs.families[f.name]; if (!files) throw Error(`inputs.json has no family "${f.name}"`); inputFiles.push(files.source, ...plan.views.map(v => files.references[viewKey(v)])); }
for (const p of inputFiles) if (!p || !existsSync(p)) throw Error(`Missing input: ${p}`);

// ---- command builders ----
// Cap one encode command: 2 decoder threads before the input, encoder limits before the output.
function capped(args, encoderArgs) {
  if (!cpu) return args;
  const i = args.indexOf('-i'), o = args.length - (args.at(-2) === 'null' ? 3 : 1);
  return [...args.slice(0, i), '-threads', '2', '-filter_threads', '1', ...args.slice(i, o), ...encoderArgs, ...args.slice(o)];
}
// The list of ffmpeg commands (one per pass) that encode one variant in one cell.
function encodeCommands(variant, cell, file, passlog) {
  const source = familyOf(cell.fps).source, ctx = { source, seconds, kbps: cell.kbps, fps: cell.fps, width: cell.width, height: cell.height };
  if (variant.codec === 'h264') {
    const job = buildJob(catalog, ctx, variant.x264 ?? undefined);
    return { job, commands: [1, 2].map(pass => capped(ffmpegArgs(job, ctx, { pass, passlog, output: file }), cpu ? ['-threads', String(encThreads)] : [])) };
  }
  const k = cell.kbps, passes = variant.passes ?? 2, keyint = String(cell.fps * 30), stats = passlog + '.x265';
  const common = ['-v', 'error', '-y', '-i', source, '-t', String(seconds), '-an', '-vf', `fps=${cell.fps},scale=${cell.width}:${cell.height}:flags=lanczos`, '-b:v', `${k}k`, ...variant.args.map(a => (a === '{keyint}' ? keyint : a))];
  const commands = [];
  for (let pass = 1; pass <= passes; pass++) {
    const x265 = variant.codec === 'hevc' ? ['-x265-params', `${passes === 2 ? `pass=${pass}:stats=${stats}:` : ''}keyint=${keyint}:min-keyint=1:scenecut=60:rc-lookahead=${Math.min(250, Math.round(1.333 * cell.fps))}:vbv-maxrate=${k * 2}:vbv-bufsize=${k * 4}:log-level=error${cpu ? `:pools=${encThreads}:frame-threads=2` : ''}${variant.params ? ':' + variant.params : ''}`, '-tag:v', 'hvc1'] : [];
    const limit = !cpu ? [] : variant.codec === 'av1' ? ['-svtav1-params', `lp=${encThreads}`] : variant.codec === 'hevc' ? [] : ['-threads', String(encThreads)];
    commands.push(capped([...common, ...x265, ...(pass < passes ? ['-f', 'null', '/dev/null'] : [file])], limit));
  }
  return { commands };
}
// Decode and scale only, with the same thread limits: the part of an encode's time that is not the encoder.
function overheadCommand(cell) {
  return capped(['-v', 'error', '-y', '-i', familyOf(cell.fps).source, '-t', String(seconds), '-an', '-vf', `fps=${cell.fps},scale=${cell.width}:${cell.height}:flags=lanczos`, '-f', 'null', '/dev/null'], []);
}

if (dryRun) {
  console.log(`plan ${planHash.slice(0, 16)}: ${variants.length} variants x ${cells.length} cells = ${variants.length * cells.length} encodes; views ${plan.views.map(viewKey).join(', ')}; cpu cap ${cpu || 'none'}${onlyVariant ? `; FILTERED to ${variants.length} of ${allVariants.length} variants, so a run of this command leaves the matrix PARTIAL` : ''}`);
  for (const variant of variants) for (const cell of cells) {
    try { for (const c of encodeCommands(variant, cell, join(out, 'enc.mp4'), join(out, 'pl')).commands) console.log(`${variant.name} | ${cell.key} | ${ff} ${c.join(' ')}`); }
    catch (e) { console.log(`${variant.name} | ${cell.key} | CANNOT BUILD: ${e.message}`); }
  }
  process.exit(0);
}

// ---- output folder: new, or one this tool made with the same plan ----
const markerPath = join(out, 'h2h.json'), resultsPath = join(out, 'results.jsonl'), stopPath = join(out, 'STOP'), lockPath = join(out, 'LOCK'), runsPath = join(out, 'runs.jsonl');
const existed = existsSync(out);
if (existed) {
  if (!existsSync(markerPath)) throw Error(`${out} exists and was not made by this tool; choose a new --out`);
  if (JSON.parse(readFileSync(markerPath, 'utf8')).planHash !== planHash) throw Error(`${out} was made with a different plan; choose a new --out`);
} else mkdirSync(out, { recursive: true });

// ---- one run per output folder ----
// The lock is created with the exclusive flag, so of two runs that start together only one gets it.
const startedAt = new Date().toISOString(), lockText = JSON.stringify({ pid: process.pid, host: hostname(), startedAt });
const takeLock = () => writeFileSync(lockPath, lockText, { flag: 'wx' });
try { takeLock(); } catch (e) {
  if (e.code !== 'EEXIST') throw e;
  let holder = {};
  try { holder = JSON.parse(readFileSync(lockPath, 'utf8')); } catch { /* unreadable lock: treated as held */ }
  // Signal 0 sends nothing; it only reports whether that process exists.
  let alive = true;
  if (holder.host === hostname() && Number.isInteger(holder.pid)) { try { process.kill(holder.pid, 0); } catch (k) { alive = k.code !== 'ESRCH'; } }
  if (alive && !flag('break-lock')) throw Error(`${out} is in use by another run (pid ${holder.pid} on ${holder.host}, started ${holder.startedAt}). If that run is gone, pass --break-lock.`);
  console.log(`Taking over the lock of an earlier run (pid ${holder.pid}, started ${holder.startedAt}) that is ${alive ? 'being overridden by --break-lock' : 'no longer alive'}.`);
  rmSync(lockPath, { force: true });
  takeLock();
}
// Runs on normal exit and on an uncaught error. A killed run leaves its lock; the next start sees that the process is gone.
process.on('exit', () => { try { if (JSON.parse(readFileSync(lockPath, 'utf8')).pid === process.pid) rmSync(lockPath, { force: true }); } catch { /* nothing to release */ } });
if (!existed) writeFileSync(markerPath, JSON.stringify({ planHash, plan: planPath, startedAt, cpu: cpu || null,
  ffmpegSha256: createHash('sha256').update(readFileSync(ff)).digest('hex'),
  inputs: inputFiles.slice(1).map(p => ({ path: p, bytes: statSync(p).size, modified: statSync(p).mtime.toISOString() })) }, null, 1));
appendFileSync(runsPath, JSON.stringify({ pid: process.pid, startedAt, cpu: cpu || null, onlyVariant: onlyVariant ?? null, attempts: maxAttempts }) + '\n');

// ---- running and scoring ----
function run(args) {
  const t = Date.now(), r = spawnSync(ff, args, { encoding: 'utf8', maxBuffer: 1 << 29, timeout: commandTimeoutMs });
  if (r.error) throw r.error;
  if (r.status !== 0) throw Error(`ffmpeg exit ${r.status}${r.signal ? ' signal ' + r.signal : ''}: ${String(r.stderr).slice(-1500)}`);
  return { ms: Date.now() - t, stdout: r.stdout };
}
const crop = b => `crop=iw*${b.w}:ih*${b.h}:iw*${b.x}:ih*${b.y}`;
const REGIONS = { full: 'null', sign: crop(BOXES.sign), text: `${crop(BOXES.label)},scale=iw*4:ih*4` };
// Per-frame libvmaf metrics for one region at one view. Frames pair by index, never by timestamp.
function frameMetrics(file, isReference, family, view, region, cambi) {
  const frames = Math.round(seconds * family.refFps), byIndex = `settb=1/${family.refFps},setpts=N,trim=end_frame=${frames}`;
  const dist = isReference ? `${byIndex},${REGIONS[region]}` : `fps=${family.refFps},${byIndex},scale=${view[0]}:${view[1]}:flags=lanczos,${REGIONS[region]}`;
  const lavfi = `[0:v]${dist}[d];[1:v]${byIndex},${REGIONS[region]}[r];[d][r]libvmaf=n_threads=${scoreThreads}:log_fmt=json:log_path=/dev/stdout${cambi ? ':feature=name=cambi:n_subsample=6' : ''}`;
  const limit = cpu ? ['-threads', '1'] : [];
  const { stdout } = run(['-v', 'error', ...(cpu ? ['-filter_complex_threads', '1'] : []), ...limit, '-i', file, ...limit, '-i', family.references[viewKey(view)], '-lavfi', lavfi, '-f', 'null', '-']);
  const scored = JSON.parse(stdout).frames.map(f => f.metrics);
  if (Math.abs(scored.length * (cambi ? 6 : 1) - frames) > 6) throw Error(`scored ${scored.length} frames, expected ${frames}${cambi ? '/6' : ''}: encode and reference do not line up`);
  return scored;
}
const cambiPool = values => { const p = pool(values, 3); return { mean: p.mean, p95: p.p95, max: p.max }; };
const referenceCambi = {};
function scoreAll(file, family) {
  const views = {};
  for (const view of plan.views) {
    const vk = viewKey(view), rk = `${family.name}:${vk}`;
    referenceCambi[rk] ??= cambiPool(frameMetrics(family.references[vk], true, family, view, 'full', true).map(m => m.cambi));
    const cambi = cambiPool(frameMetrics(file, false, family, view, 'full', true).map(m => m.cambi));
    const vmaf = {};
    for (const region of ['full', 'sign', 'text']) vmaf[region] = pool(frameMetrics(file, false, family, view, region, false).map(m => m.vmaf));
    views[vk] = { vmaf, cambi: { ...cambi, reference: referenceCambi[rk].mean, added: Math.round((cambi.mean - referenceCambi[rk].mean) * 1000) / 1000 } };
  }
  return views;
}
const overheadMs = {};
function overheadFor(cell) { return (overheadMs[`${cell.width}x${cell.height}@${cell.fps}`] ??= run(overheadCommand(cell)).ms); }

// ---- results: the latest line per id wins ----
const latest = new Map();
if (existsSync(resultsPath)) for (const line of readFileSync(resultsPath, 'utf8').split('\n').filter(Boolean)) {
  // A run killed while writing can leave one cut-off line; skip it so that cell is simply redone.
  try { const row = JSON.parse(line); latest.set(row.id, row); } catch { console.log('Skipping an unreadable line in results.jsonl'); }
}
const record = row => { latest.set(row.id, row); appendFileSync(resultsPath, JSON.stringify(row) + '\n'); writeSummary(); };

// state: 'RUN IN PROGRESS' while cells are being written, then 'FINISHED' or 'STOPPED BY THE STOP FILE'.
// The table covers every variant and cell in the plan, including variants this run was told to leave out.
function writeSummary(state = 'RUN IN PROGRESS') {
  const big = viewKey(plan.views[0]), small = viewKey(plan.views.at(-1)), n = v => (v === undefined || v === null ? '' : String(v));
  const table = [`| Variant | Cell | Sets | Status | kbps | Signer ${big} | Signer p5 | Label ${big} | Signer ${small} | Label ${small} | CAMBI | Net encode s |`, '| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |'];
  const perVariant = ['| Variant | ok | Failed | Not run | Of | State |', '| --- | ---: | ---: | ---: | ---: | --- |'];
  let ok = 0, failed = 0, missing = 0;
  for (const variant of allVariants) {
    let vOk = 0, vFailed = 0, vMissing = 0;
    for (const cell of cells) {
      const r = latest.get(`${variant.name}|${cell.key}`);
      if (!r) { vMissing++; table.push(`| ${variant.name} | ${cell.key} | ${cell.sets.join('+')} | NOT RUN | | | | | | | | |`); continue; }
      if (r.status !== 'ok') { vFailed++; table.push(`| ${variant.name} | ${cell.key} | ${cell.sets.join('+')} | FAILED at ${r.stage}, attempt ${r.attempt}: ${String(r.error).replace(/[\n|]/g, ' ').slice(0, 120)} | | | | | | | | |`); continue; }
      vOk++;
      const b = r.views[big], s = r.views[small];
      table.push(`| ${variant.name} | ${cell.key} | ${cell.sets.join('+')} | ok | ${n(r.achievedKbps)}${r.withinGate ? '' : ' !'} | ${n(b.vmaf.sign.mean)} | ${n(b.vmaf.sign.p5)} | ${n(b.vmaf.text.mean)} | ${n(s.vmaf.sign.mean)} | ${n(s.vmaf.text.mean)} | ${n(b.cambi.mean)} | ${n(Math.round(r.encodeNetMs / 100) / 10)} |`);
    }
    ok += vOk; failed += vFailed; missing += vMissing;
    const vState = vOk === cells.length ? 'complete' : vOk + vFailed === 0 ? 'NOT STARTED' : 'PARTIAL';
    perVariant.push(`| ${variant.name} | ${vOk} | ${vFailed} | ${vMissing} | ${cells.length} | ${vState}${variants.includes(variant) ? '' : ' (left out of the latest run by --only-variant)'} |`);
  }
  const total = allVariants.length * cells.length, complete = ok === total, why = [];
  if (state !== 'FINISHED') why.push(state.toLowerCase());
  if (onlyVariant) why.push(`the latest run was filtered to ${variants.map(v => v.name).join(', ')}`);
  if (failed) why.push(`${failed} cells failed`);
  if (missing) why.push(`${missing} cells not run`);
  const lines = [complete ? '# Head-to-head matrix: COMPLETE' : '# Head-to-head matrix: PARTIAL. Not a finished comparison.', '',
    `**${ok} ok, ${failed} failed, ${missing} not run, of ${total} cells in the plan.**${complete ? '' : ' Partial because: ' + why.join('; ') + '.'}`, '',
    `Plan ${planHash.slice(0, 16)}. Written ${new Date().toISOString()} by process ${process.pid}, state: ${state}. If the state reads RUN IN PROGRESS and no such process is alive, that run was interrupted.`, '',
    ...perVariant, '',
    `Scores are VMAF on the signer box and the 4x label crop, at ${big} and ${small}. Net encode time is wall time minus decode and scaling, at the CPU cap (${cpu || 'none'}). "!" marks a row outside the +/-5% rate gate.`, '',
    ...table];
  writeFileSync(join(out, 'summary.md'), lines.join('\n') + '\n');
  return { ok, failed, missing, total, complete };
}

// ---- main loop: variants in plan order (cheapest first), so a stopped run leaves whole variants finished ----
const file = join(out, 'enc.mp4'), passlog = join(out, 'pl');
const cleanTemp = () => { for (const s of ['-0.log', '-0.log.mbtree', '-0.log.temp', '-0.log.mbtree.temp', '.x265', '.x265.cutree', '.x265.temp', '.x265.cutree.temp']) rmSync(passlog + s, { force: true }); rmSync(file, { force: true }); };
let stopped = false;
outer: for (const variant of variants) for (const cell of cells) {
  if (existsSync(stopPath)) { stopped = true; console.log('STOP file found; stopping before', variant.name, cell.key); break outer; }
  const id = `${variant.name}|${cell.key}`, previous = latest.get(id);
  if (previous?.status === 'ok') continue;
  const attempt = (previous?.attempt ?? 0) + 1;
  if (attempt > maxAttempts) continue;
  const base = { id, variant: variant.name, codec: variant.codec, cell, attempt, cpu: cpu || null };
  let stage = 'build';
  try {
    const family = familyOf(cell.fps), { job, commands } = encodeCommands(variant, cell, file, passlog);
    stage = 'overhead';
    const overhead = overheadFor(cell);
    stage = 'encode';
    let wall = 0;
    for (const c of commands) wall += run(c).ms;
    const bytes = statSync(file).size;
    // Keep every encode, so stills and extra metrics can be taken later without re-encoding.
    mkdirSync(join(out, 'enc'), { recursive: true }); copyFileSync(file, join(out, 'enc', id.replace(/[^A-Za-z0-9.@-]+/g, '_') + '.mp4'));
    stage = 'score';
    const views = scoreAll(file, family);
    const row = { ...base, status: 'ok', bytes, ...rateGate(bytes, seconds, cell.kbps), passes: commands.length, encodeWallMs: wall, overheadMs: overhead, encodeNetMs: Math.max(0, wall - commands.length * overhead), job, views, at: new Date().toISOString() };
    record(row);
    const v = views[viewKey(plan.views[0])].vmaf;
    console.log(id.padEnd(62), String(row.achievedKbps).padStart(6), 'kbps', row.withinGate ? ' ' : '!', 'sign', v.sign.mean, 'text', v.text.mean, `net ${(row.encodeNetMs / 1000).toFixed(1)}s`);
  } catch (e) {
    record({ ...base, status: 'failed', stage, error: String(e.message).slice(0, 1500), at: new Date().toISOString() });
    console.log(id.padEnd(62), 'FAILED at', stage, '-', String(e.message).replace(/\n/g, ' ').slice(0, 160));
  } finally { cleanTemp(); }
}
const totals = writeSummary(stopped ? 'STOPPED BY THE STOP FILE' : 'FINISHED');
console.log(`${totals.complete ? 'COMPLETE' : 'PARTIAL'}: ${totals.ok} ok, ${totals.failed} failed, ${totals.missing} not run, of ${totals.total} cells in the plan${onlyVariant ? ' (this run was filtered by --only-variant)' : ''}. Summary: ${join(out, 'summary.md')}`);
process.exit(stopped ? 3 : totals.complete ? 0 : 2);
