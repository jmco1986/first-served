"""Probe 6: can the data job read Sportsbet's AO27 mens winner market (honest UA, no workarounds)?"""
import urllib.request, re, json
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'text/html,application/json'}
out = []
for u in ['https://www.sportsbet.com.au/betting/tennis/mens-australian-open/mens-australian-open-winner-2027-10110704']:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30); b = r.read().decode('utf-8', 'replace')
        out.append(f'OK {r.status} {len(b)} bytes {u}')
        for k in ('Alcaraz', 'Zverev', 'Popyrin'):
            i = b.find(k); out.append(f'  {k}: {i} {re.sub(r"\\s+"," ",b[max(0,i-200):i+300]) if i>=0 else ""}'[:600])
        m = re.findall(r'"(?:price|winPrice|decimal)[^"]*"\s*:\s*\{?[^}]{0,80}', b)[:5]; out.append(f'  price keys: {m}')
        out.append(f'  scripts with state: {[s[:80] for s in re.findall(r"window\.__[A-Z_]+__\s*=", b)][:5]}')
    except Exception as e:
        out.append(f'FAIL {e} {u}')
open('data/probe.txt', 'w').write('\n'.join(out))
