"""One-off: map where per-match stats sit in the AO match-centre feed."""
import json, urllib.request
H={'User-Agent':'FirstServedDataJob/1.0 (private AO app; github.com/jmco1986/first-served)','Accept':'application/json'}
g=lambda u:json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=20).read())
out=[]
m=g('https://prod-scores-api.ausopen.com/match-centre/MS701')
def walk(o,p=''):
    if isinstance(o,dict):
        for k,v in o.items(): walk(v,p+'.'+k)
    elif isinstance(o,list):
        for i,v in enumerate(o[:3]): walk(v,f'{p}[{i}]')
    else:
        if any(w in p.lower() for w in ['stat','ace','fault','break','serve']): out.append(f'{p} = {str(o)[:80]}')
walk(m);out.insert(0,'TOP KEYS: '+', '.join(m.keys()))
d=g('https://prod-scores-api.ausopen.com/year/2026/period/MD/day/15/results')
out.insert(1,'DAY KEYS: '+', '.join(d.keys())+' | match keys: '+', '.join(d['matches'][0].keys()))
for u in ['https://prod-scores-api.ausopen.com/year/2026/period/MD/day/3/schedule','https://prod-scores-api.ausopen.com/year/2026/period/MD/day/3/results']:
    try: x=g(u);out.append(f'{u}: keys {list(x.keys())}, {len(x.get("matches",[]))} matches, sample court {json.dumps(x.get("matches",[{}])[0].get("court",""))[:200]}')
    except Exception as e: out.append(f'{u}: {e}')
open('data/probe.txt','w').write('\n'.join(out[:400]))
