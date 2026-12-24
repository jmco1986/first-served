"""Probe 11: match pages by id and by feed uuid, and each player's own AO match list."""
import json, urllib.request, time
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'application/json'}
B = 'https://prod-scores-api.ausopen.com'
out = ['probe 11']
def get(p, save=None):
    time.sleep(0.5)
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + p, headers=H), timeout=40); b = r.read().decode('utf-8', 'replace')
        out.append(f'OK {r.status} {len(b)} {p} :: {b[:160]}')
        if save: open(save, 'w').write(b[:600000])
        return json.loads(b)
    except Exception as e: out.append(f'FAIL {e} {p}')
for i in ('MS701', 'WS701', 'MS101', 'WS101', 'MS164', '258364'):
    c = get(f'/match-centre/{i}') or {}
    out.append(f'   date {c.get("date")} points {len(c.get("commentary") or [])} stats {bool(c.get("stats"))}')
for k in (1, 3, 15): get(f'/year/2026/period/MD/day/{k}/results')
get('/players/73021/matches', 'data/probe-pm.json')
get('/players/5959/matches')
for y in (2025, 2024): get(f'/players/73021/matches?year={y}')
open('data/probe.txt', 'w').write('\n'.join(out))
