"""One-off look at what the AO scores feed still holds for 2026. Same honest user agent as the data job."""
import json, urllib.request, time
UA = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
B = 'https://prod-scores-api.ausopen.com'
def g(p):
    try:
        with urllib.request.urlopen(urllib.request.Request(B + p, headers=UA), timeout=30) as r: return r.status, json.loads(r.read())
    except Exception as e: return str(e)[:120], None
out = []
for p in ('/year/2026/period/MD/day/1/results', '/year/2026/period/MD/day/5/schedule', '/year/2026/period/MD/day/15/results', '/year/2027/period/MD/day/1/results', '/match-centre/MS701', '/match-centre/WS701', '/match-centre/WS101', '/match-centre/MS160'):
    s, d = g(p); time.sleep(0.5)
    line = [p, s]
    if isinstance(d, dict):
        line += [{k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in list(d.items())[:14]}]
        if d.get('matches'): line.append(str(d['matches'][0])[:500])
        if 'commentary' in d or 'stats' in d: line.append([d.get('date'), d.get('match_id'), len(d.get('commentary') or []), d.get('match_centre_link')])
    out.append(line)
open('data/probe.txt', 'w').write('\n'.join(json.dumps(x, default=str) for x in out))
print('\n'.join(str(x)[:900] for x in out))
