"""Whole-tournament match stats for a finished Australian Open, from the same AO feed the data job uses.
Writes data/aostats-<year>.json: {"year", "m": [{t, a, b, w, s: {stat: [a, b]}}]} for the Stats page and serve speeds on profiles."""
import json, sys
YEAR = sys.argv[1] if len(sys.argv) > 1 else '2026'
sys.argv = ['fetch.py', YEAR]
sys.path.insert(0, 'scripts')
import fetch
for path in ('/year/2026/period/MD/day/3/results', '/year/2026/period/MD/day/3/schedule', '/year/2026/period/MD/day/14/results', '/match-centre/MS701', '/match-centre/WS701', '/match-centre/MS101', '/year/2025/period/MD/day/3/results'):
    try:
        d = fetch.ao(path); print('feed', path, json.dumps(d)[:420])
    except Exception as e: print('feed fail', path, e)
st = fetch.ao_stats(15, {}, cap=400)
out = []
for k, v in st.items():
    a = (v.get('ps') or {}).get('All')
    if not a: continue
    out.append(dict(t=k.split('|')[0], a=v['n'][0], b=v['n'][1], w=v['w'], s=a))
json.dump(dict(year=int(YEAR), m=out), open(f'data/aostats-{YEAR}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('matches', len(st), 'with stats', len(out), 'with speeds', sum('fs' in m['s'] for m in out), 'with averages', sum('a1' in m['s'] for m in out))
