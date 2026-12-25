"""Probe 12: where the AO feed keeps the draw, and what an order of play looks like."""
import json, urllib.request, time
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'application/json'}
B = 'https://prod-scores-api.ausopen.com'
out = ['probe 12']
def get(p):
    time.sleep(0.6)
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + p, headers=H), timeout=40); b = r.read().decode('utf-8', 'replace')
        out.append(f'OK {r.status} {len(b)} {p} :: {b[:700]}'); return json.loads(b)
    except Exception as e: out.append(f'FAIL {e} {p}')
M, W = 'c495773f-74c9-44aa-bd9f-99fb97119882', '8bda53a6-80ad-459d-9b7e-5e7415ca633a'
for p in (f'/event/{M}/draws', f'/event/{M}/draw', f'/events/{M}/draws', f'/draws/{M}', '/year/2027/draws', '/year/2027/events', '/year/2026/events', '/year/2027/period/MD/day/1/schedule', '/year/2027/period/Q/day/1/schedule', '/year/2027/period/MD/day/1/results', '/year/2027'): get(p)
open('data/probe.txt', 'w').write('\n'.join(out))
