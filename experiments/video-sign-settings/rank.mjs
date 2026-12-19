// Rank one results.jsonl by value against a base row (default: control).
// node rank.mjs <results.jsonl> [--base <id>] [--top N] [--match text]
// Columns: change in signer VMAF (mean and worst-5% frames), label VMAF, CAMBI,
// and encode time as a multiple of the base. Rows outside the rate gate are marked '!'.
import { readFileSync } from 'node:fs';
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i > 0 ? process.argv[i + 1] : d; };
const rows = readFileSync(process.argv[2], 'utf8').trim().split('\n').map(l => JSON.parse(l)).filter(r => !r.error);
const base = rows.find(r => r.id === arg('base', 'control'));
if (!base) throw Error('base row not found');
const d = (a, b) => Math.round((a - b) * 100) / 100, match = arg('match');
export const ranked = rows.filter(r => r !== base && (!match || r.id.includes(match))).map(r => ({
  id: r.id, gate: r.withinGate, sign: d(r.vmaf.sign.mean, base.vmaf.sign.mean), signP5: d(r.vmaf.sign.p5, base.vmaf.sign.p5),
  text: d(r.vmaf.text.mean, base.vmaf.text.mean), cambi: d(r.cambi.mean, base.cambi.mean), time: Math.round((r.encodeMs / base.encodeMs) * 10) / 10,
  notes: [r.job?.clamped, ...(r.job?.conflicts ?? [])].filter(Boolean).join('; '),
})).sort((a, b) => b.sign + b.signP5 - (a.sign + a.signP5));
const s = v => (v > 0 ? '+' : '') + v.toFixed(2);
console.log(`base ${base.id}: signer ${base.vmaf.sign.mean} (p5 ${base.vmaf.sign.p5}), label ${base.vmaf.text.mean}, CAMBI ${base.cambi.mean}, ${base.achievedKbps} kbps, ${(base.encodeMs / 1000).toFixed(1)} s`);
console.log('| Change | Signer | Signer p5 | Label | CAMBI | Time | Notes |\n| --- | ---: | ---: | ---: | ---: | ---: | --- |');
for (const r of ranked.slice(0, Number(arg('top', 1e9)))) console.log(`| ${r.id}${r.gate ? '' : ' !'} | ${s(r.sign)} | ${s(r.signP5)} | ${s(r.text)} | ${s(r.cambi)} | ${r.time}× | ${r.notes} |`);
