"""One-off look at how last year's doubles sit in the feeds the data job already reads. Same honest user agent."""
import json, urllib.request, time
UA = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
def g(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r: return json.loads(r.read())
    except Exception as e: print('FAIL', u, str(e)[:100])
E = 'https://site.api.espn.com/apis/site/v2/sports/tennis/%s/scoreboard?dates=%s'
for t in ('atp', 'wta'):
    for d in ('20260122', '20260130'):
        j = g(E % (t, d)) or {}
        for e in j.get('events', []):
            for x in e.get('groupings', []):
                print('ESPN', t, d, e.get('name'), x['grouping'].get('displayName'), len(x['competitions']))
                if 'oubles' in x['grouping'].get('displayName', '') and x['competitions']: print('  ONE', json.dumps(x['competitions'][0])[:1700])
        time.sleep(.5)
B = 'https://prod-scores-api.ausopen.com'
from collections import Counter
for k in range(3, 16, 2):
    for kind in ('schedule', 'results'):
        d = g(f'{B}/year/2026/period/MD/day/{k}/{kind}') or {}; M = d.get('matches') or []
        print('AO', k, kind, Counter((m.get('match_id') or '')[:2] for m in M)); time.sleep(.4)
        X = [m for m in M if (m.get('match_id') or '')[:2] in ('MD', 'WD', 'XD')]
        if X and k in (5, 7): print('  KEYS', list(d), 'M', json.dumps(X[0])[:1800])
c = g(B + '/match-centre/MD701') or g(B + '/match-centre/WD101') or {}
print('MC', list(c), json.dumps(c.get('teams'))[:1500], [x for x in (c.get('commentary') or [])[:6]])
print('MCS', json.dumps(c.get('stats'))[:700])
