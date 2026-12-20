"""One-off: AO player objects and WTA player ids + name audio."""
import json, re, urllib.request
H={'User-Agent':'FirstServedDataJob/1.0 (private AO app; github.com/jmco1986/first-served)','Accept':'text/html,application/json,*/*'}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25);return r.status,r.read().decode('utf-8','replace')
    except Exception as e: return 'ERR',str(e)
out=[]
st,b=g('https://prod-scores-api.ausopen.com/year/2026/period/MD/day/3/results')
try:
    d=json.loads(b);out.append('AO PLAYER: '+json.dumps(d['players'][0])[:3000]);out.append('AO n players day3: %d'%len(d['players']))
except Exception as e: out.append('AO fail '+str(e))
for u in ['https://prod-scores-api.ausopen.com/year/2027/period/MD/day/1/schedule','https://prod-scores-api.ausopen.com/year/2027/period/Q/day/1/schedule']:
    st,b=g(u);out.append(f'### {u} -> {st} len {len(b)} :: {b[:500]}')
for u in ['https://api.wtatennis.com/tennis/players/ranked?page=0&pageSize=5&type=rankSingles&sort=asc&metric=SINGLES',
          'https://api.wtatennis.com/tennis/players/?page=0&pageSize=5&name=Mboko']:
    st,b=g(u);out.append(f'### {u} -> {st} len {len(b)} :: {b[:1500]}')
st,b=g('https://www.wtatennis.com/players/320760/victoria-mboko')
out.append('WTA mp3s: '+' | '.join(dict.fromkeys(re.findall(r'https://[^"\'\s<>]*\.mp3',b))))
open('data/probe.txt','w').write('\n'.join(out))
