"""Probe 9: CoreTennis tournament search (robots.txt allows; 3s between requests)."""
import urllib.request, urllib.parse, time
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'text/html'}
B = 'https://www.coretennis.net/majic/pageServer/0p0100000b/en/Search-Tournaments.html?'
out = []
for org, f in [('101', 'atp'), ('201', 'wta')]:
    q = urllib.parse.urlencode({'search': 1, 'ktn': '', 'ddfked': 1, 'dmfked': 5, 'dyfked': 2026, 'korg': org})
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + q, headers=H), timeout=40); b = r.read().decode('utf-8', 'replace')
        open(f'data/probe-ct-s{f}.html', 'w').write(b); out.append(f'OK {r.status} {len(b)} {q}')
    except Exception as e: out.append(f'FAIL {e} {q}')
    time.sleep(3)
open('data/probe.txt', 'w').write('\n'.join(out))
