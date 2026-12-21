"""Probe 4: why surface Elo misses players; check TA report coverage and player pages."""
import json, re, time, urllib.request, sys
sys.path.insert(0, 'scripts')
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30).read().decode('utf-8', 'replace')
import fetch
out = []; log = out.append
elo = json.load(open('data/elo.json'))
field = sorted(set(fetch.NAMES.values()))
miss = [n for n in field if n not in elo]
log(f'missing {len(miss)}: {miss}')
cell = lambda c: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', c)).replace('&nbsp;', ' ').strip()
for tour in ('atp', 'wta'):
    h = get(f'https://tennisabstract.com/reports/{tour}_elo_ratings.html')
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', h, re.S)
    head = [cell(c) for c in re.findall(r'<th[^>]*>(.*?)</th>', rows[0], re.S)] if rows else []
    names = []
    for r in rows:
        td = [cell(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)]
        if len(td) > 2: names.append(dict(zip(head, td)).get('Player', ''))
    log(f'{tour}: header {head}; rows {len(names)}; sample {names[:3]} last {names[-3:]}')
    for n in miss:
        sn = n.split()[-1].lower()
        hits = [x for x in names if sn in x.lower()]
        if hits: log(f'  {n} ~ {hits[:3]} canon->{[fetch.canon(x) for x in hits[:3]]}')
    time.sleep(1)
# player page sample
for slug, cgi in [('MiomirKecmanovic', 'player'), ('AdamWalton', 'player')]:
    try:
        t = get(f'https://www.tennisabstract.com/cgi-bin/{cgi}.cgi?p={slug}')
        for m in re.finditer(r'(?i)elo', t):
            seg = re.sub(r'\s+', ' ', t[max(0, m.start()-100):m.end()+160])
            log(f'  {slug} ~ {seg}')
            if len([o for o in out if slug in o]) > 25: break
        js = re.findall(r'var\s+(\w*elo\w*)\s*=\s*([^;]{0,200});', t, re.I)
        log(f'  {slug} js elo vars: {js[:10]}')
    except Exception as e: log(f'{slug} fail {e}')
open('data/probe.txt', 'w').write('\n'.join(out))
