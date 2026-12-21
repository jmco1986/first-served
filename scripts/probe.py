"""Probe 8: CoreTennis tournament listing pages (robots.txt allows; 3s between requests)."""
import urllib.request, time
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'text/html'}
B = 'https://www.coretennis.net/majic/pageServer/'
out = []
for p, f in [('0j01000008/en/Calendar.html', 'ct-cal'), ('0t0100009d/en/Last-Weeks-Results.html', 'ct-last'),
             ('0t0100000d/en/tid/127154/Tournament-Info.html', 'ct-info'), ('0p0100000b/en/Search-Tournaments.html', 'ct-search')]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + p, headers=H), timeout=30); b = r.read().decode('utf-8', 'replace')
        open(f'data/probe-{f}.html', 'w').write(b); out.append(f'OK {r.status} {len(b)} {p}')
    except Exception as e: out.append(f'FAIL {e} {p}')
    time.sleep(3)
open('data/probe.txt', 'w').write('\n'.join(out))
