"""One-off: find player pronunciation audio + AO player profile data sources."""
import json, re, urllib.request
H={'User-Agent':'Mozilla/5.0 (FirstServedDataJob; private AO app)','Accept':'text/html,application/json,*/*'}
def g(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25);b=r.read().decode('utf-8','replace');return r.status,b
    except Exception as e: return 'ERR',str(e)
out=[]
U=['https://www.atptour.com/en/players/carlos-alcaraz/a0e2/overview',
   'https://www.atptour.com/en/-/www/players/hero/a0e2?v=1',
   'https://www.wtatennis.com/players/320760/victoria-mboko',
   'https://api.wtatennis.com/tennis/players/320760',
   'https://ausopen.com/players/germany/jan-lennard-struff',
   'https://prod-scores-api.ausopen.com/year/2026/players',
   'https://prod-scores-api.ausopen.com/year/2026/period/MD/day/3/results']
for u in U:
    st,b=g(u);out.append(f'### {u} -> {st} len {len(b)}')
    for pat in [r'[^"\'\s<>]*\.(?:mp3|m4a|wav|ogg)[^"\'\s<>]*', r'.{0,120}[Pp]ronunc.{0,200}', r'.{0,80}audio.{0,160}', r'.{0,60}(?:api|json)[^"\']{0,120}player[^"\']{0,80}']:
        for m in list(dict.fromkeys(re.findall(pat,b)))[:8]: out.append('   '+pat[:14]+' | '+m.replace('\n',' ')[:400])
    if 'json' in u or 'api' in u or 'hero' in u: out.append('   BODY: '+b[:1500].replace('\n',' '))
open('data/probe.txt','w').write('\n'.join(out))
