"""One-off: find which sources give per-match stats (aces, double faults, breaks) for AO 2026.
Pass 1 identifies honestly as the First Served data job; pass 2 retries refusals with browser headers."""
import json, re, urllib.request
HONEST={'User-Agent':'FirstServedDataJob/1.0 (private AO app; github.com/jmco1986/first-served)','Accept':'application/json'}
BROWSER={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15','Accept':'application/json,text/html;q=0.9,*/*;q=0.8'}
def get(u,h,ref=None):
    h=dict(h)
    if ref:h['Referer']=ref
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=20);return r.status,r.headers.get('content-type',''),r.read().decode('utf-8','replace')
    except Exception as e:
        return getattr(e,'code','ERR'),'',str(e)[:200]
out=[]
def log(u,ref=None,keep=800):
    s,ct,b=get(u,HONEST);mode='honest'
    if s!=200:
        s2,ct2,b2=get(u,BROWSER,ref)
        if s2==200:s,ct,b,mode=s2,ct2,b2,'browser'
        else: mode=f'honest {s} / browser {s2}'
    hits=sorted(set(m.lower() for m in re.findall(r'(?i)(aces?|double_?faults?|doublefaults|break_?points?\w*|firstserve\w*)',b)))[:12]
    out.append(f"### {u}\n{mode} | {s} | {ct} | {len(b)} bytes | stat words: {hits}\n{b[:keep]}\n");return s,b
s,b=log('https://site.api.espn.com/apis/site/v2/sports/tennis/wta/scoreboard?dates=20260131',keep=200)
try:
    ev=json.loads(b)['events'][0];eid=ev['id'];comps=[c for g in ev.get('groupings',[]) for c in g.get('competitions',[])]
    c=next((c for c in comps if c['id']=='168468'),comps[0] if comps else None)
    out.append(f"ESPN event {eid}; competitor keys: {list(c['competitors'][0].keys()) if c else None}\n{json.dumps(c)[:1200] if c else ''}\n")
    for u in [f'https://site.api.espn.com/apis/site/v2/sports/tennis/wta/summary?event={eid}',f'https://site.api.espn.com/apis/site/v2/sports/tennis/wta/summary?event=168468',
              f'https://sports.core.api.espn.com/v2/sports/tennis/leagues/wta/events/{eid}/competitions/168468/competitors']:
        log(u)
    s,b=get(f'https://sports.core.api.espn.com/v2/sports/tennis/leagues/wta/events/{eid}/competitions/168468/competitors',HONEST)
    for it in json.loads(b).get('items',[])[:1]:
        ref=it['$ref'].split('?')[0];log(ref,keep=1000);log(ref+'/statistics',keep=2500)
except Exception as e: out.append(f'ESPN parse fail {e}\n')
for u in ['https://prod-scores-api.ausopen.com/year/2026/period/MD/day/15/results','https://prod-scores-api.ausopen.com/match-centre/MS701','https://prod-scores-api.ausopen.com/match-centre/WS701']:
    log(u,'https://ausopen.com/')
for u in ['https://www.atptour.com/-/Hawkeye/MatchStats/Complete/2026/580/MS001']: log(u,'https://www.atptour.com/')
for u in ['https://api.wtatennis.com/tennis/tournaments/901/2026/matches?states=C']: log(u,'https://www.wtatennis.com/')
log('https://api.sofascore.com/api/v1/sport/tennis/scheduled-events/2026-01-31',keep=400)
open('data/probe.txt','w').write('\n'.join(out))
