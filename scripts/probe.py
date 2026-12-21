"""Probe 7: CoreTennis player results page structure (robots.txt allows; crawl-delay 2) and WTA API match endpoints."""
import urllib.request, re, json, time
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'text/html,application/json'}
def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30); return r.status, r.read().decode('utf-8', 'replace')
out = []
for u, f in [('https://www.coretennis.net/tennis-player/dane-sweeny/81610/results.html', 'data/probe-ct.html'),
             ('https://www.coretennis.net/majic/pageServer/0r0100000c/en/tid/127154/Tournament-Rounds.html', 'data/probe-ct2.html')]:
    try:
        st, b = get(u); open(f, 'w').write(b); out.append(f'OK {st} {len(b)} {u}')
    except Exception as e: out.append(f'FAIL {e} {u}')
    time.sleep(3)
W = json.load(open('data/wtabio.json'))
for n, i in [('Mia Pohankova', 334183), ('Maddison Inglis', None)]:
    i = i or (W.get(n) or {}).get('id')
    if not i: continue
    for u in [f'https://api.wtatennis.com/tennis/players/{i}/matches/?page=0&pageSize=20', f'https://api.wtatennis.com/tennis/players/{i}/matches?page=0&pageSize=20&sort=desc',
              f'https://api.wtatennis.com/tennis/players/{i}/results', f'https://api.wtatennis.com/tennis/players/{i}/matches/2026']:
        try:
            st, b = get(u); out.append(f'OK {st} {len(b)} {u}\n   {b[:1500]}')
        except Exception as e: out.append(f'FAIL {e} {u}')
        time.sleep(1)
open('data/probe.txt', 'w').write('\n'.join(out))
