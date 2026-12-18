"""One-off: map the AO match-centre stats and the day results feed."""
import json, urllib.request
H={'User-Agent':'FirstServedDataJob/1.0 (private AO app; github.com/jmco1986/first-served)','Accept':'application/json'}
g=lambda u:json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=20).read())
out=[]
m=g('https://prod-scores-api.ausopen.com/match-centre/MS701')
json.dump(m,open('data/probe-ms701.json','w'),separators=(',',':'))
st=m.get('stats') or {}
for grp,L in st.items():
    if not isinstance(L,list): out.append(f'{grp}: {str(L)[:200]}');continue
    for blk in L:
        sets=blk.get('sets',[])
        out.append(f"{grp} / {blk.get('name')} : sets {[s.get('set') for s in sets]}")
        if sets: out.append('   stats: '+' | '.join(x.get('name','?')+'='+str(x.get('teamA',{}).get('primary'))+'/'+str(x.get('teamB',{}).get('primary')) for x in sets[-1].get('stats',[])))
out.append('TEAMS: '+json.dumps(m.get('teams'))[:1500])
d=g('https://prod-scores-api.ausopen.com/year/2026/period/MD/day/3/results')
x=d['matches'][0]
out.append('DAY3 match[0]: '+json.dumps({k:x.get(k) for k in ['match_id','id','uuid','event_uuid','round_name','match_state','teams','court_id']})[:2000])
out.append('DAY3 players[0]: '+json.dumps(d.get('players',[None])[0])[:800])
out.append('DAY3 teams[0]: '+json.dumps(d.get('teams',[None])[0])[:500])
out.append('DAY3 events: '+json.dumps(d.get('events'))[:800])
out.append('DAY3 n matches: %d'%len(d['matches']))
open('data/probe.txt','w').write('\n'.join(out))
