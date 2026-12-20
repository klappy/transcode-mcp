import fs from 'fs';
const html = fs.readFileSync(process.argv[2], 'utf8');
const line = html.split('\n').find(l => l.startsWith('const DATA = '));
const DATA = JSON.parse(line.slice('const DATA = '.length).replace(/;\s*$/, ''));
const inv = x => Math.max(0, Math.min(100, 100 - (x - 1) * 100));
const W = [40,25,15,10,10], thr=[65,50,20,80];
const comb = c => (c.sign_pf*40 + c.text_pf*25 + c.bb*15 + inv(c.blur_x)*10 + c.sign*10)/100;
const fails = c => { const r=[]; if(!c.gate) r.push('rate'); if(c.sign_pf<thr[0]) r.push('f'); if(c.text_pf<thr[1]) r.push('t'); if(c.bb<thr[2]) r.push('b'); if(inv(c.blur_x)<thr[3]) r.push('r'); return r; };
const out = {};
for (const clip of DATA.clips) {
  out[clip.id] = clip.lanes.map(l => {
    const cells = l.cells.map(c => ({w:c.w,h:c.h,fps:c.fps,got:c.got,gate:c.gate,f:+c.sign_pf.toFixed(1),t:+c.text_pf.toFixed(1),b:+c.bb.toFixed(1),r:+inv(c.blur_x).toFixed(1),m:+c.sign.toFixed(1),c:+comb(c).toFixed(1),cx:comb(c),fail:fails(c)}));
    const ranked = cells.filter(c=>!c.fail.length).sort((a,b)=>b.cx-a.cx);
    return {kbps:l.kbps, view:l.view, win: ranked[0]?{h:ranked[0].h,w:ranked[0].w,fps:ranked[0].fps,c:ranked[0].c, f:ranked[0].f,t:ranked[0].t,b:ranked[0].b}:null, runner: ranked[1]?{h:ranked[1].h,fps:ranked[1].fps,c:ranked[1].c}:null, npass:ranked.length, n:cells.length, cells};
  });
}
fs.writeFileSync(process.argv[3], JSON.stringify({lanes:out.avg, durations:DATA.durations}, null, 0));
for (const l of out.avg) console.log(l.kbps, l.view, l.win ? `${l.win.w}x${l.win.h}@${l.win.fps} ${l.win.c} f${l.win.f} t${l.win.t} b${l.win.b}` : 'none', l.runner? `ru ${l.runner.h}p ${l.runner.c}`:'', `${l.npass}/${l.n}`);
console.log(JSON.stringify(DATA.durations).slice(0,1500));
console.log(Object.keys(out));
