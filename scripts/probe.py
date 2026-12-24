"""Probe 10: which past AO years the AO scores feed still serves, and how a past match is asked for."""
import json, urllib.request, time
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'application/json'}
B = 'https://prod-scores-api.ausopen.com'
out = []
def get(p, save=None):
    time.sleep(0.5)
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + p, headers=H), timeout=40); b = r.read().decode('utf-8', 'replace')
        out.append(f'OK {r.status} {len(b)} {p}')
        if save: open(save, 'w').write(b[:400000])
        return json.loads(b)
    except Exception as e: out.append(f'FAIL {e} {p}')
for y in range(2018, 2027):
    d = get(f'/year/{y}/period/MD/day/2/results') or {}
    M = [m for m in d.get('matches', []) if str(m.get('match_id', ''))[:2] in ('MS', 'WS')]
    out.append(f'  {y}: {len(M)} singles, ' + json.dumps([(m.get('match_id'), m.get('uuid'), m.get('match_centre_link')) for m in M[:2]]))
    if M:
        m = M[0]; u, i = m.get('uuid'), m.get('match_id')
        for p in (f'/year/{y}/match-centre/{i}', f'/match-centre/{y}/{i}', f'/match-centre/{u}', f'/match-centre/{i}?year={y}'):
            c = get(p) or {}
            ks = ((c.get('stats') or {}).get('key_stats') or [{}])[0].get('sets') or []
            out.append(f'     date {c.get("date")} id {c.get("match_id")} sets {len(ks)} points {len(c.get("commentary") or [])} ' + str([t.get('players', [{}])[0].get('full_name') for t in c.get('teams') or []]))
        if y == 2025: open('data/probe-y2025.json', 'w').write(json.dumps(M[:2]))
open('data/probe.txt', 'w').write('\n'.join(out))
