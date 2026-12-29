"""Doubles only: career record, titles, rankings and Grand Slam bests from each player's Wikipedia infobox, their AO doubles by year,
and every 2026 tour doubles match from Wikipedia's draw pages. Writes data/dbl.json. All through the Wikipedia API, 50 pages a request."""
import json, re, time, urllib.parse, urllib.request, unicodedata, datetime as dt, os
UA = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
Y = 2026
D = json.load(open('data/doubles.json'))
T = {n: t for t in ('women', 'men') for p in D[t] for n in p}
DB = json.load(open('data/dobs.json')) if os.path.exists('data/dobs.json') else {}
def get(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r: return json.loads(r.read())
        except Exception as e:
            if i == 2: print('fail', e); return {}
            time.sleep(5)
def pages(titles):
    out = {}
    for i in range(0, len(titles), 20):
        L = titles[i:i + 20]
        q = {'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main', 'redirects': 1, 'titles': '|'.join(L), 'format': 'json', 'formatversion': 2}
        cont = {}
        for _ in range(8):
            j = get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode({**q, **cont})); Q = j.get('query') or {}
            mp = {x['from']: x['to'] for x in (Q.get('normalized') or []) + (Q.get('redirects') or [])}
            tx = {p['title']: p['revisions'][0]['slots']['main'].get('content') or '' for p in Q.get('pages') or [] if p.get('revisions')}
            for t in L:
                u = t
                for _k in range(4): u = mp.get(u, u)
                if u in tx: out[t] = (u, tx[u])
            cont = j.get('continue') or {}
            if not cont: break
        time.sleep(1)
    return out
norm = lambda s: ' '.join(re.sub(r'[^a-z ]', ' ', unicodedata.normalize('NFKD', s.replace('ł', 'l').replace('ø', 'o').replace('đ', 'd').replace('ü', 'ue') if 0 else unicodedata.normalize('NFKD', s.replace('ł', 'l').replace('ø', 'o').replace('đ', 'd').replace('Đ', 'D')).encode('ascii', 'ignore').decode().lower())).split())
key = lambda s: ' '.join(sorted(norm(re.sub(r'\s*\(.*?\)', '', s)).split()))
clean = lambda v: re.sub(r'\s+', ' ', re.sub(r"'''?|<[^>]*>", ' ', re.sub(r'\{\{[^{}]*\}\}', '', re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', v, flags=re.S))))).replace('&nbsp;', ' ').strip()
def field(t, k):
    m = re.search(r'\|[ \t]*' + k + r'[ \t]*=(.*?)(?=\n[ \t]*\|[ \t]*[\w ]+[ \t]*=|\n[ \t]*\}\}|\Z)', t, re.S | re.I); return m.group(1).strip() if m else ''
# ---------- who each page is
left = list(T); got = {}
for pat in ('{n} (tennis)', '{n} (tennis player)', '{n}'):
    pg = pages([pat.format(n=n) for n in left])
    for n in list(left):
        w = pg.get(pat.format(n=n))
        if not w or not re.search(r'doubles_?titles|doubles_?record|highest_?doubles', w[1], re.I): continue
        b = re.search(r'birth_?date[^\n]*?\|\s*((?:19|20)\d\d)\s*\|', w[1], re.I)
        if b and DB.get(n) and abs(int(b.group(1)) - int(DB[n][:4])) > 1: continue
        got[n] = w; left.remove(n)
swap = {n: {'Mariia Kozyreva': 'Maria Kozyreva', 'Aleksandr Shevchenko': 'Alexander Shevchenko (tennis)'}.get(n) or ' '.join(n.split()[-1:] + n.split()[:-1]) for n in left}   # Hsieh Su-wei order
pg = pages(list(swap.values()))
for n in list(left):
    w = pg.get(swap[n])
    if w and re.search(r'highest_?doubles|doubles_?titles', w[1], re.I): got[n] = w; left.remove(n)
print('pages', len(got), 'of', len(T), 'missing', left)
CAN = {key(w[0]): n for n, w in got.items()}; CAN.update({key(n): n for n in T})
RES = r"(?:W|F|SF|QF|[1-4]R|RR|A|Q\d|NH|LQ|DNQ)"
def rk(v):
    m = re.search(r'(?:No\.?|#)?\s*(\d{1,4})\b\s*(.*)', clean(v)); 
    if not m: return None, None
    d = re.search(r'(\d{1,2} \w+ \d{4}|\w+ \d{1,2},? \d{4})', clean(v)); return int(m.group(1)), d.group(1) if d else None
def aorow(t, NM='Australian Open'):
    """One Slam's line in the doubles results table, matched to that table's year headings."""
    for m in re.finditer(r'\n(={2,5})([^=\n]*)\1', t):
        if not re.search(r'doubles', m.group(2), re.I) or re.search(r'mixed|finals|junior|singles', m.group(2), re.I): continue
        rows = t[m.end(): m.end() + 14000].split('\n|-')
        k = next((q for q, r in enumerate(rows) if NM in r[:260] and '[[' in r[:260]), None)
        if k is None: continue
        hd = '\n|-'.join(rows[:k]); ys = [int(y) for y in re.findall(r'(?:\[\[|\||!)\s*(?:(?:19|20)\d\d[^\]|\n]{0,60}\|)?((?:19|20)\d\d)\b', hd)]
        ys = list(dict.fromkeys(ys)); row = rows[k]
        if os.environ.get('DUMP') and NM == 'Australian Open' and globals().setdefault('DN', [0])[0] < 14: DN[0] += 1; print('DUMP', json.dumps([hd[-900:], row[:900], ys]))
        cells = re.split(r'\|\||\n\s*[|!]', '\n' + row[row.find(NM):])[1:]
        out = {}; c = 0
        for x in cells:
            sp = re.search(r'colspan\s*=\s*"?(\d+)', x); v = clean(x.split('|')[-1] if '[[' not in x else x[x.find('[['):])
            m2 = re.match(RES + r'\b', v)
            if c < len(ys) and m2 and m2.group(0) not in ('A', 'NH', 'DNQ'): out[str(ys[c])] = m2.group(0)
            c += int(sp.group(1)) if sp else 1
            if c >= len(ys): break
        if out: return out
    return {}
O = {}
for n, (ti, t) in got.items():
    f0 = field(t, r'doubles_?record'); m = re.search(r'won\s*=\s*(\d+)\s*\|\s*lost\s*=\s*(\d+)', f0) or re.search(r'(\d+)\s*(?:[–−\-]|&ndash;)\s*(\d+)', clean(f0))
    r, rd = rk(field(t, r'highest_?doubles_?ranking')); c, cd = rk(field(t, r'current_?doubles_?ranking'))
    tt = re.search(r'\d+', clean(field(t, r'doubles_?titles')))
    S = {}
    for a, ks in (('ao', r'australian_?open_?doubles(?:_?result)?'), ('rg', r'french_?open_?doubles(?:_?result)?'), ('wi', r'wimbledon_?doubles(?:_?result)?'), ('us', r'us_?open_?doubles(?:_?result)?')):
        v = clean(field(t, ks)); v = re.sub(r"^'+", '', v)
        q = re.match(r'(W|F|SF|QF|[1-4]R|Q\d)\b(.*)', v)
        if q: S[a] = [q.group(1), re.findall(r'(?:19|20)\d\d', q.group(2))]
    pl = clean(field(t, 'plays')).lower(); hd = 'Left' if pl.startswith('left') else 'Right' if pl.startswith('right') else None
    bd = re.search(r'birth_?date[^\n]*?\|\s*((?:19|20)\d\d)\s*\|\s*(\d+)\s*\|\s*(\d+)', t, re.I)
    ht = re.search(r'([\d.]+)\s*\|?\s*(m|cm)\b', field(t, 'height')); h = round(float(ht.group(1)) * (100 if ht.group(2) == 'm' else 1)) if ht else None
    O[n] = dict(p=ti, rec=[int(m.group(1)), int(m.group(2))] if m else None, ti=int(tt.group(0)) if tt else None, hi=r, hid=rd, cur=c, curd=cd, gs=S, yr={k: aorow(t, m_) for k, m_ in (('ao', 'Australian Open'), ('rg', 'French Open'), ('wi', 'Wimbledon'), ('us', 'US Open'))}, hd=hd, dob='%04d-%02d-%02d' % tuple(int(x) for x in bd.groups()) if bd else None, h=h if h and 150 <= h <= 215 else None)
# ---------- 2026 matches
sea = pages([f'{Y} ATP Tour', f'{Y} WTA Tour'])
EV = []
MO = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
for tour, ti in (('men', f'{Y} ATP Tour'), ('women', f'{Y} WTA Tour')):
    t = sea.get(ti, ('', ''))[1]; wk = None; mm = "Men's" if tour == 'men' else "Women's"
    for m in re.finditer(r'\|\s*(?:rowspan\s*=\s*"?\d+"?[^|\n]*\|)?\s*((?:(?:\d{1,2} (?:' + '|'.join(MO) + r')|(?:' + '|'.join(MO) + r') \d{1,2})\b(?:\s*<br\s*/?>\s*)?)+)(?=\s*(?:\|\||\n))|\[\[(' + str(Y) + r' [^\]|#]+)\|([^\]]+)\]\](.{0,420}?)\{\{dl2\|([^}]*)\}\}', t, re.S):
        if m.group(1):
            d = re.findall(r'(\d{1,2}) ([A-Z][a-z]{2})|([A-Z][a-z]{2}) (\d{1,2})', m.group(1))[0 if 'Dec' not in m.group(1) else -1]
            dd, mo = (d[0], d[1]) if d[0] else (d[3], d[2]); wk = '%d-%02d-%02d' % (Y, MO.index(mo) + 1, int(dd)); continue
        if not re.search(r'(?:^|\|)(?:D|MD|WD)=1', m.group(5)): continue
        sf = re.search(r'\b(Hard|Clay|Grass)\b', m.group(4)); lv = re.search(r'\b(Grand Slam|ATP (?:Masters )?1000|WTA 1000|ATP 500|WTA 500|ATP 250|WTA 250|ATP Finals|WTA Finals)\b', m.group(4))
        gen = re.search(r'(?:MD|WD)=1', m.group(5)); b = m.group(2); b = re.sub(r' \(tennis\)$', '', b)
        EV.append(dict(tour=tour, t=b, nm=clean(m.group(3)), c=[b + f" – {mm} doubles", b + ' – Doubles'] if gen else [b + ' – Doubles', b + f" – {mm} doubles"], wk=wk, sf=sf.group(1) if sf else None, lv=lv.group(1) if lv else None))
print('events', len(EV), [(e['nm'], e['wk'], e['sf'], e['lv']) for e in EV][:5], [(e['nm'], e['wk'], e['sf']) for e in EV if e['tour'] == 'women'][-4:])
dp = pages(list(dict.fromkeys(c for e in EV for c in e['c'])))
def link(x):
    L = re.findall(r'\[\[([^\]|]+)(?:\|([^\]]*))?\]\]', x); return [CAN.get(key(a)) or re.sub(r'\s*\(.*?\)', '', a) for a, b in L if not re.search(r'^(File|Image|Flag)', a)]
def draw(txt):
    out = []
    i = 0; B = []
    for m in re.finditer(r'\{\{\s*([^{}|\n]*[Bb]racket[^{}|\n]*)', txt):
        d = 0; k = m.start()
        while k < len(txt):
            if txt[k:k+2] == '{{': d += 1; k += 2
            elif txt[k:k+2] == '}}':
                d -= 1; k += 2
                if d == 0: break
            else: k += 1
        hq = [h.group(2) for h in re.finditer(r'\n(=+)\s*([^=\n]+?)\s*\1', txt[:m.start()])]
        if any(re.search(r'qualif', h, re.I) for h in hq): continue
        B.append((m.start(), m.group(1), txt[m.start():k]))
    main = [b for b in B if len(re.findall(r'RD1-team', b[2])) > 4 or len(B) == 1]; sec = len(main)
    for pos, nm, b in B:
        F = {}
        for m in re.finditer(r'\|\s*RD(\d)-(team|score|seed)(\d+)(?:-(\d+|tb))?\s*=\s*(.*?)(?=\n\s*\||\|\s*RD\d-|\n?\}\}\s*$)', b, re.S): F[(int(m.group(1)), m.group(2), int(m.group(3)), m.group(4) or '')] = m.group(5).strip()
        if not F: continue
        R = max(k[0] for k in F); small = len([k for k in F if k[0] == 1 and k[1] == 'team'])
        for r in range(1, R + 1):
            ts = sorted(k[2] for k in F if k[0] == r and k[1] == 'team')
            for a in range(0, len(ts) - 1, 2):
                A, C = F[(r, 'team', ts[a], '')], F[(r, 'team', ts[a+1], '')]; pa, pc = link(A)[:2], link(C)[:2]
                if len(pa) < 2 or len(pc) < 2: continue
                sa = [F.get((r, 'score', ts[a], str(s)), '') for s in range(1, 6)] + [F.get((r, 'score', ts[a], 'tb'), '')]; sc = [F.get((r, 'score', ts[a+1], str(s)), '') for s in range(1, 6)] + [F.get((r, 'score', ts[a+1], 'tb'), '')]
                wa, wc = "'''" in A, "'''" in C
                if wa == wc: continue
                num = lambda x: re.match(r'\d+', re.sub(r'<sup>.*', '', clean(re.sub(r'<sup>.*?</sup>', '', x)).replace('[', '').replace(']', '')).strip())
                st = []
                for x, y in zip(sa, sc):
                    X, Z = num(x), num(y)
                    if X and Z: st.append([int(X.group(0)), int(Z.group(0))] if wa else [int(Z.group(0)), int(X.group(0))])
                raw = ' '.join(sa + sc); en = 'Ret.' if re.search(r"\br\b|'r'|<sup>r", raw) else 'W/O' if re.search(r'w/o', raw, re.I) else ''
                out.append(dict(pos=pos, r=r, R=R, n=small, w=pa if wa else pc, l=pc if wa else pa, sc=st, en=en))
    return out
RN = ['F', 'SF', 'QF', 'R16', 'R32', 'R64']
ML = []
for i, e in enumerate(EV):
    w = next((dp[c] for c in e['c'] if c in dp and 'RD1' in dp[c][1]), None)
    if not w: print('no page', e['c'], [c for c in e['c'] if c in dp]); continue
    ms = draw(w[1])
    if not ms: print('no matches', e['t'], w[1][:300].replace('\n', ' ')); continue
    # a big draw is a finals bracket plus sections that end where it starts
    big = max(ms, key=lambda m: m['n'])['n']; fin = min(ms, key=lambda m: m['pos'])['pos']; two = len({m['pos'] for m in ms}) > 1; seen = set()
    fr = max(m['R'] for m in ms if m['pos'] == fin)
    for m in ms:
        fromend = m['R'] - m['r'] if m['pos'] == fin or not two else None
        if fromend is None: # section: its last round feeds the finals bracket's first
            secs = len({x['pos'] for x in ms if x['pos'] != fin}); fromend = {2: 1, 4: 2, 8: 3}.get(secs, 1) + m['R'] - m['r']
        rd = RN[min(fromend, 5)]; k = (tuple(sorted(m['w'])), tuple(sorted(m['l'])))
        if k in seen: continue
        seen.add(k)
        if not (set(m['w'] + m['l']) & set(T)): continue
        ML.append(dict(i=i, g=e['tour'], t=e['nm'], lv=e['lv'], wk=e['wk'], sf=e['sf'], rd=rd, w=m['w'], l=m['l'], s=m['sc'], **({'e': m['en']} if m['en'] else {})))
ML.sort(key=lambda m: (m['g'], m['wk'] or '', m['i'], -RN.index(m['rd'])))
# AO by year has to agree with the infobox's best year and with this year's draw. A row that's out by one is moved; one that never agrees is dropped
ex = {'R64': '1R', 'R32': '2R', 'R16': '3R', 'QF': 'QF', 'SF': 'SF', 'F': 'F'}
SL = {'ao': 'Australian Open', 'rg': 'French Open', 'wi': 'Wimbledon', 'us': 'US Open'}; fixed = dropped = 0
for sk, sn in SL.items():
    now = {}
    for m in ML:
        if m['lv'] == 'Grand Slam' and m['t'].startswith(sn):
            for n in m['l']: now[n] = ex[m['rd']]
            if m['rd'] == 'F':
                for n in m['w']: now[n] = 'W'
    for n, v in O.items():
        a = v['yr'][sk]; b = v['gs'].get(sk); best = None
        for sh in (0, 1, -1, 2):
            A = {str(int(y) + sh): x for y, x in a.items()}
            if a and (not b or all(A.get(y) == b[0] for y in b[1])) and (n not in now or A.get(str(Y), now[n]) == now[n]) and all(int(y) <= Y for y in A) and (b and b[1] or str(Y) in A and n in now): best = A; fixed += sh != 0; break
        dropped += bool(a) and best is None
        F = dict(best or {})
        if n in now: F[str(Y)] = now[n]
        if b:
            for y in b[1]: F.setdefault(y, b[0])
        v['yr'][sk] = F; v.setdefault('fl', {})[sk] = 1 if best is not None else 0
for v in O.values(): v['aoy'] = v['yr']['ao']; v['full'] = bool(v['fl']['ao'])
print('slam rows moved', fixed, 'dropped', dropped, {k: sum(v['fl'][k] for v in O.values()) for k in SL})
# current doubles ranks: WTA's own ranking, and live-tennis.eu for the men (its robots.txt allows it). Wikipedia's can be months old, so it is never used
RK = {'men': {}, 'women': {}}
def text(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r: return r.read().decode('utf-8', 'replace')
    except Exception as e: print('rank fail', u, e); return ''
for pgn in range(12):
    try: L = json.loads(text(f'https://api.wtatennis.com/tennis/players/ranked?page={pgn}&pageSize=100&type=rankDoubles&sort=asc&metric=DOUBLES') or '[]')
    except Exception: L = []
    if not L: break
    for r in L:
        k = CAN.get(key((r.get('player') or {}).get('fullName') or '')); v = r.get('ranking') or r.get('rank')
        if k and str(v).isdigit(): RK['women'].setdefault(k, int(v))
    time.sleep(.3)
for tour, u in (('men', 'atp'), ('women', 'wta')):
    if len(RK[tour]) > 60: continue
    ht = text(f'https://live-tennis.eu/en/{u}-doubles-live-ranking'); cell = lambda c: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', c)).replace('&nbsp;', ' ').strip()
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>', ht, re.S):
        td = [cell(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
        if len(td) < 3 or not re.match(r'^\d{1,4}$', td[0]): continue
        for c in td[1:6]:
            k = CAN.get(key(c))
            if k and T[k] == tour: RK[tour].setdefault(k, int(td[0])); break
old = json.load(open('data/dbl.json')).get('p', {}) if os.path.exists('data/dbl.json') else {}
for n, v in O.items(): v['cur'] = RK[T[n]].get(n) if len(RK[T[n]]) > 60 else (old.get(n) or {}).get('cur') if (old.get(n) or {}).get('rk') else None; v['rk'] = 1; v.pop('curd', None)
for v in O.values():
    if v['cur'] and (not v['hi'] or v['cur'] < v['hi']): v['hi'], v['hid'] = v['cur'], None
print('ranks', {t: len(x) for t, x in RK.items()}, 'no rank', [n for n in T if T[n] in RK and n not in RK[T[n]]][:40])
json.dump({'v': 1, 'at': dt.date.today().isoformat(), 'p': O, 'm': ML}, open('data/dbl.json', 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
print('matches', len(ML), 'with record', sum(1 for v in O.values() if v['rec']), 'rank', sum(1 for v in O.values() if v['cur']), 'aoy', sum(1 for v in O.values() if v['aoy']), 'slams', sum(1 for v in O.values() if v['gs']))
for n in ('Henry Patten', 'Taylor Townsend', 'Su-Wei Hsieh', 'Ellen Perez'): print(n, json.dumps(O.get(n), ensure_ascii=False), len([1 for m in ML if n in m['w']]), len([1 for m in ML if n in m['l']]))
