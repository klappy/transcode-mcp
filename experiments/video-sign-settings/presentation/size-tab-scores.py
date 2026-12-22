import json,sys
R='/home/claude/transcode-mcp/experiments/video-sign-settings/results/'
clips={'rev7':(R+'2026-12-21-lanes-size-rev7.json',7.664),'dan':(R+'2026-12-21-lanes-size-dan.json',7.557)}
inv=lambda x:max(0,min(100,100-(x-1)*100))
def prep(c,blur):
    fl=c['flat']; return dict(w=c['w'],h=c['h'],fps=c['fps'],gate=c['gate'],f=c['sign_pf'],t=c['text_pf'],m=c['sign'],
      bb=max(0,min(100,(fl['sb_psnr']-25)*4)),bx=c['blur_hands']/blur)
D={}
for k,(p,b) in clips.items():
    d=json.load(open(p))
    for kb,l in d.items():
        assert l['view_s']=='1920x1080'
        for c in l['cells']: D.setdefault((int(kb),c['w'],c['h'],c['fps']),{})[k]=prep(c,b)
out=[]
for key,v in sorted(D.items()):
    if len(v)<2: print('missing',key,file=sys.stderr); continue
    a,b=v['rev7'],v['dan']; m={x:(a[x]+b[x])/2 for x in ('f','t','m','bb','bx')}
    r=inv(m['bx']); comb=(m['f']*40+m['t']*25+m['bb']*15+r*10+m['m']*10)/100
    ok=a['gate'] and b['gate'] and m['f']>=65 and m['t']>=50 and m['bb']>=20 and r>=80
    out.append([key[0],key[1],key[2],key[3],round(m['f'],1),round(m['t'],1),round(m['bb'],1),round(r,1),round(comb,3),ok])
json.dump(out,open('/home/user/work/full/size-avg.json','w'))
print(len(out))
for row in out:
    if row[2]==816 or (row[2]==1088 and row[3]==25): print(row)
