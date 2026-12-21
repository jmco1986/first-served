"""Probe 2: favourite surface/shot (WTA bios), backhand gaps (Tennis Abstract), ATP ids (Wikidata) for the whole field."""
import json, re, time, urllib.request, urllib.parse, os
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
def get(u, t=25):
    return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=t).read().decode('utf-8', 'replace')
txt = lambda h: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', h))
names = sorted(set(json.load(open('data/names.json')).values()))
P = {p['name']: p for p in json.load(open('data/players-field.json'))} if os.path.exists('data/players-field.json') else {}
bh = json.load(open('data/probe-bh.json'))
out = {'wta': {}, 'ta_bh': {}, 'atp_id': {}, 'log': []}
log = out['log'].append

# 1 WTA player pages: every sentence mentioning favourite surface or shot
wb = json.load(open('data/wtabio.json'))
for n, v in wb.items():
    if not v.get('id'): continue
    try: h = get(f"https://www.wtatennis.com/players/{v['id']}/x")
    except Exception as e: log(f'wta fail {n} {e}'); continue
    t = txt(h)
    hits = sorted(set(m.strip() for m in re.findall(r'[^.<>]{0,160}favou?rite (?:surface|shot|stroke)[^.<>]{0,120}', t, re.I)))
    bhm = re.search(r'(one|two|single|double)[- ]handed backhand', t, re.I)
    out['wta'][n] = {'fav': hits, 'bh': bhm.group(0) if bhm else None}
    time.sleep(0.35)
log(f"wta pages {len(out['wta'])}, with surface {sum(1 for v in out['wta'].values() if any(re.search('surface', x, re.I) for x in v['fav']))}, with shot {sum(1 for v in out['wta'].values() if any(re.search('shot|stroke', x, re.I) for x in v['fav']))}, with backhand {sum(1 for v in out['wta'].values() if v['bh'])}")

# 2 Tennis Abstract: backhand for players Wikipedia missed (and a cross-check sample)
for n in names:
    if n in bh and len(out['ta_bh']) > 40: continue
    slug = re.sub(r'[^A-Za-z]', '', n)
    for cgi in ('player', 'wplayer'):
        try: t = get(f'https://www.tennisabstract.com/cgi-bin/{cgi}.cgi?p={slug}')
        except Exception: continue
        m = re.search(r'Plays:\s*(\w+)\s*\(([^)]*)\)', txt(t))
        if m: out['ta_bh'][n] = m.group(0); break
    time.sleep(0.4)
log(f"tennis abstract plays found {len(out['ta_bh'])}")

# 3 Wikidata: ATP player id (P536) and WTA id (P597) via the Wikipedia title
for n in names:
    for t in (n + ' (tennis)', n):
        try:
            q = urllib.parse.urlencode({'action': 'wbgetentities', 'sites': 'enwiki', 'titles': t, 'props': 'claims', 'format': 'json', 'redirects': 'yes'})
            j = json.loads(get('https://www.wikidata.org/w/api.php?' + q))
            ent = next(iter(j.get('entities', {}).values()), {})
            c = ent.get('claims') or {}
            a = c.get('P536', [{}])[0].get('mainsnak', {}).get('datavalue', {}).get('value')
            if a: out['atp_id'][n] = a; break
            if c: break
        except Exception: pass
    time.sleep(0.12)
log(f"atp ids {len(out['atp_id'])}")
json.dump(out, open('data/probe-fav.json', 'w'), ensure_ascii=False, indent=0, sort_keys=True)
open('data/probe.txt', 'w').write('\n'.join(out['log']))
