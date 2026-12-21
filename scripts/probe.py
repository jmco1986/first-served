"""Discovery probe: which public sources carry backhand style, favourite surface and favourite shot."""
import json, re, time, urllib.request, urllib.parse, os
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
out = []
def get(u, t=25):
    r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=t)
    return r.read().decode('utf-8', 'replace')
def kw(txt, words=('backhand', 'favou?rite', 'surface', 'shot', 'plays', 'handed')):
    hits = []
    for w in words:
        for m in re.finditer(w, txt, re.I):
            s = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', txt[max(0, m.start() - 120):m.end() + 160]))
            hits.append(s.strip()[:260])
            if len(hits) > 40: return hits
    return hits
def log(*a): out.append(' '.join(str(x) for x in a))

# 1 AO feed: keys of a player object
try:
    j = json.loads(get('https://prod-scores-api.ausopen.com/year/2026/period/MD/day/1/results'))
    p = (j.get('players') or [{}])[0]
    log('AO player keys:', sorted(p.keys()))
    log('AO sample:', json.dumps({k: p[k] for k in p if re.search('hand|back|surf|shot|style|play', k, re.I)})[:600])
except Exception as e: log('AO fail', e)

# 2 WTA: api player json + page keywords
for pid, nm in [(324166, 'rybakina'), (320760, 'sabalenka')]:
    for u in [f'https://api.wtatennis.com/tennis/players/{pid}', f'https://api.wtatennis.com/tennis/players/{pid}/bio', f'https://www.wtatennis.com/players/{pid}/{nm}']:
        try:
            t = get(u)
            if t.lstrip().startswith('{'):
                d = json.loads(t); log('WTA json', u, 'keys', sorted(d.keys())[:80])
                log('  ', json.dumps({k: d[k] for k in d if re.search('hand|back|surf|shot|style|play|fav', k, re.I)})[:600])
            else:
                log('WTA page', u, len(t)); [log('   ~', h) for h in kw(t)[:25]]
        except Exception as e: log('WTA fail', u, e)
        time.sleep(0.5)

# 3 ATP: hero/bio api and overview page
for pid, slug in [('s0ag', 'jannik-sinner'), ('a0e2', 'carlos-alcaraz')]:
    for u in [f'https://www.atptour.com/en/-/www/players/hero/{pid}?v=1', f'https://www.atptour.com/en/-/www/players/bio/{pid}?v=1', f'https://www.atptour.com/en/players/{slug}/{pid}/bio', f'https://www.atptour.com/en/players/{slug}/{pid}/overview']:
        try:
            t = get(u)
            if t.lstrip().startswith('{'):
                d = json.loads(t); log('ATP json', u, 'keys', sorted(d.keys())[:80])
                log('  ', json.dumps({k: d[k] for k in d if re.search('hand|back|surf|shot|style|play|fav', k, re.I)})[:600])
            else:
                log('ATP page', u, len(t)); [log('   ~', h) for h in kw(t)[:25]]
        except Exception as e: log('ATP fail', u, e)
        time.sleep(0.5)
try:
    t = get('https://www.atptour.com/en/-/www/site-search/players/zverev')
    log('ATP search', t[:400])
except Exception as e: log('ATP search fail', e)

# 4 Wikipedia infobox 'plays' across the whole field
names = sorted(set(json.load(open('data/names.json')).values())) if os.path.exists('data/names.json') else []
one = two = none = 0; miss = []
res = {}
for n in names:
    txt = ''
    for t in (n + ' (tennis)', n):
        try:
            q = urllib.parse.urlencode({'action': 'parse', 'page': t, 'prop': 'wikitext', 'section': 0, 'format': 'json', 'formatversion': 2, 'redirects': 1})
            jj = json.loads(get('https://en.wikipedia.org/w/api.php?' + q))
            txt = (jj.get('parse') or {}).get('wikitext') or ''
            if 'Infobox tennis' in txt or 'plays' in txt: break
        except Exception: pass
    m = re.search(r'\|\s*plays\s*=\s*([^\n]*)', txt)
    v = m.group(1) if m else ''
    if re.search(r'one[- ]handed|single[- ]handed', v, re.I): one += 1; res[n] = 1
    elif re.search(r'two[- ]handed|double[- ]handed', v, re.I): two += 1; res[n] = 2
    else: none += 1; miss.append(n)
    time.sleep(0.15)
log(f'WIKI backhand: field {len(names)}, one-handed {one}, two-handed {two}, unknown {none}')
log('WIKI unknown sample:', miss[:40])
json.dump(res, open('data/probe-bh.json', 'w'), ensure_ascii=False, sort_keys=True)

# 5 ESPN athlete keys
try:
    d = json.loads(get('https://sports.core.api.espn.com/v2/sports/tennis/athletes/3782'))
    log('ESPN keys', sorted(d.keys()))
    log('  ', json.dumps({k: d[k] for k in d if re.search('hand|back|surf|shot|style|play|fav', k, re.I)})[:400])
except Exception as e: log('ESPN fail', e)

# 6 Tennis Abstract
for u in ['https://www.tennisabstract.com/cgi-bin/player.cgi?p=JannikSinner', 'https://www.tennisabstract.com/cgi-bin/wplayer.cgi?p=ElenaRybakina']:
    try: t = get(u); log('TA', u, len(t)); [log('   ~', h) for h in kw(t, ('backhand', 'Plays', 'handed'))[:8]]
    except Exception as e: log('TA fail', u, e)

open('data/probe.txt', 'w').write('\n'.join(out))
