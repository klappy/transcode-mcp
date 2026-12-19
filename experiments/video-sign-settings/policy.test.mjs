import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { toFrames, toMerange, h264Level, buildJob, x264Params, ffmpegArgs, roiFilters, rateGate, jobId } from './policy.mjs';
import { pool } from './pool.mjs';

const catalog = JSON.parse(readFileSync(new URL('./catalog.json', import.meta.url)));

test('seconds convert to frames per fps', () => {
  assert.equal(toFrames(30, 30), 900);
  assert.equal(toFrames(30, 60), 1800);
  assert.equal(toFrames(1.333, 60), 80);
  assert.equal(toFrames(0.1, 25), 3);
});

test('merange scales with height and inversely with fps, floor 16', () => {
  assert.equal(toMerange(960, 60, 544), 16);
  assert.equal(toMerange(960, 30, 912), 54);
  assert.equal(toMerange(100, 60, 544), 16);
});

test('phone-class levels and ref caps', () => {
  assert.deepEqual(h264Level(960, 544, 60), { level: '4.1', maxRefs: 16 });
  assert.deepEqual(h264Level(1280, 720, 60), { level: '4.1', maxRefs: 9 });
  assert.equal(h264Level(1616, 912, 60).level, '4.2');
});

test('control doubles frame counts at double fps', () => {
  const a = buildJob(catalog, { fps: 30, width: 960, height: 544 });
  const b = buildJob(catalog, { fps: 60, width: 960, height: 544 });
  assert.equal(a.x264.keyint * 2, b.x264.keyint);
  assert.equal(a.x264['rc-lookahead'] * 2, b.x264['rc-lookahead']);
  assert.equal(b.x264.ref, 6);
});

test('override changes exactly one field', () => {
  const ctx = { fps: 60, width: 960, height: 544 };
  const c = buildJob(catalog, ctx), o = buildJob(catalog, ctx, { key: 'aq-mode', value: 3 });
  assert.equal(x264Params(o), x264Params(c) + ':aq-mode=3');
  assert.equal(buildJob(catalog, ctx, { key: 'preset', value: 'slow' }).preset, 'slow');
});

test('ref is clamped to the level', () => {
  const j = buildJob(catalog, { fps: 60, width: 1616, height: 912 }, { key: 'ref', value: 0.27 });
  assert.ok(j.x264.ref <= h264Level(1616, 912, 60).maxRefs && j.clamped);
});

test('every catalog value builds', () => {
  const ctx = { fps: 60, width: 960, height: 544 };
  for (const s of catalog.settings) for (const value of s.values) buildJob(catalog, ctx, { key: s.key, value });
});

test('rate gate and ids', () => {
  assert.equal(rateGate(450000 * 30 / 8, 30, 450).withinGate, true);
  assert.equal(rateGate(500000 * 30 / 8, 30, 450).withinGate, false);
  assert.equal(jobId({ key: 'psy-rd', value: '1.0,0.15' }), 'psy-rd=1.0_0.15');
});

test('combo applies every override', () => {
  const ctx = { fps: 60, width: 960, height: 544 };
  const j = buildJob(catalog, ctx, [{ key: 'aq-strength', value: 0.2 }, { key: 'qcomp', value: 0.4 }, { key: 'preset', value: 'slow' }]);
  assert.equal(j.x264['aq-strength'], 0.2); assert.equal(j.x264.qcomp, 0.4); assert.equal(j.preset, 'slow');
  assert.ok(jobId([{ key: 'a', value: 1 }]).startsWith('combo:'));
});

test('roi lists label first, then signer, then backdrop, in QP/51 units', () => {
  const f = roiFilters('L-2_S-6_B2');
  assert.equal(f.length, 3);
  assert.match(f[0], /x=iw\*0.75.*qoffset=-0.0392/);
  assert.match(f[1], /x=iw\*0.2.*qoffset=-0.1176/);
  assert.match(f[2], /w=iw\*1.*qoffset=0.0392/);
  const ctx = { source: 's', seconds: 1, kbps: 450, fps: 60, width: 960, height: 544 };
  const job = buildJob(catalog, ctx, [{ key: 'roi', value: 'L-2_S-6_B2' }, { key: 'aq-strength', value: 0 }]);
  assert.match(ffmpegArgs(job, ctx, { pass: 1, passlog: 'p' }).join(' '), /scale=960:544:flags=lanczos,addroi=/);
  assert.throws(() => roiFilters('S-6'));
});

test('conflicting settings are noted on the job', () => {
  const ctx = { fps: 60, width: 960, height: 544 };
  const note = o => (buildJob(catalog, ctx, o).conflicts ?? []).join('; ');
  assert.match(note({ key: 'aq-mode', value: 0 }), /rewrites it to aq-mode=1 strength 0/);
  assert.match(note([{ key: 'roi', value: 'L0_S-6_B0' }, { key: 'aq-mode', value: 0 }]), /FFmpeg drops the ROI/);
  assert.match(note({ key: 'rc-lookahead', value: 5 }), /capped/);
  assert.match(note(undefined), /psy lowers chroma-qp-offset by 2: effective -2/);
  assert.match(note([{ key: 'psy-rd', value: '0.0,0.0' }, { key: 'chroma-qp-offset', value: 4 }]), /^$/);
});

test('combined overrides are level-clamped after merging; grid cells stay within level 4.2', () => {
  for (const [width, height] of [[576, 320], [960, 544], [1280, 720], [1616, 912]]) for (const fps of [30, 60]) {
    const job = buildJob(catalog, { fps, width, height }, [{ key: 'ref', value: 0.2 }, { key: 'qcomp', value: 0.4 }]);
    assert.ok(['4.1', '4.2'].includes(job.level));
    assert.ok(job.x264.ref <= h264Level(width, height, fps).maxRefs);
  }
  assert.equal(buildJob(catalog, { fps: 60, width: 1616, height: 912 }, [{ key: 'ref', value: 0.2 }]).x264.ref, 6);
});

test('pooling reports mean, harmonic mean and low percentiles', () => {
  const p = pool([...Array(95).fill(80), ...Array(5).fill(20)]);
  assert.equal(p.mean, 77);
  assert.equal(p.p5, 20);
  assert.equal(p.p10, 80);
  assert.ok(p.hmean < p.mean);
});

test('a later override in a combination does not reset an earlier top-level one', () => {
  const job = buildJob(catalog, { fps: 60, width: 960, height: 544 }, [{ key: 'preset', value: 'veryslow' }, { key: 'qcomp', value: 0.4 }]);
  assert.equal(job.preset, 'veryslow');
  assert.equal(job.x264.qcomp, 0.4);
});
