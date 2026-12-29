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
swap = {n: ' '.join(n.split()[-1:] + n.split()[:-1]) for n in left}   # Hsieh Su-wei order
pg = pages(list(swap.values()))
for n in list(left):
    w = pg.get(swap[n])
    if w and re.search(r'highest_?doubles|doubles_?titles', w[1], re.I): got[n] = w; left.remove(n)
print('pages', len(got), 'of', len(T), 'missing', left)
if os.environ.get('DUMP'):
    P9 = pages(['2026 ATP Tour', '2026 WTA Tour'])
    print('DUMP ' + json.dumps({**{n: got[n][1][:3500] + ' ###### ' + got[n][1][max(0, got[n][1].find('Australian Open]]') - 2500):][:3600] for n in ('Henry Patten', 'Taylor Townsend', 'Marcelo Arevalo') if n in got}, **{k: v[1][5000:16000] + ' ##### ' + v[1][v[1].find('oubles]]') - 3000:][:6000] for k, v in P9.items()}}, ensure_ascii=False))
CAN = {key(w[0]): n for n, w in got.items()}; CAN.update({key(n): n for n in T})
RES = r"(?:W|F|SF|QF|[1-4]R|RR|A|Q\d|NH|LQ|DNQ)"
def rk(v):
    m = re.search(r'(?:No\.?|#)?\s*(\d{1,4})\b\s*(.*)', clean(v)); 
    if not m: return None, None
    d = re.search(r'(\d{1,2} \w+ \d{4}|\w+ \d{1,2},? \d{4})', clean(v)); return int(m.group(1)), d.group(1) if d else None
def aorow(t):
    """The Australian Open line in the doubles results table, matched to that table's year headings."""
    i = -1
    for m in re.finditer(r'\n(={2,5})([^=\n]*)\1', t):
        if re.search(r'doubles', m.group(2), re.I) and not re.search(r'mixed|finals|junior|singles', m.group(2), re.I):
            j = t.find('\n==', m.end()); 
            seg = t[m.end(): m.end() + 14000]
            r = re.search(r'\|[^\n]*\[\[[^\]]*Australian Open[^\n]*(.*?)\n\|-', seg, re.S)
            if not r: continue
            hd = seg[:r.start()]; ys = [int(y) for y in re.findall(r'(?:\[\[|\||!)\s*(?:(?:19|20)\d\d[^\]|\n]{0,60}\|)?((?:19|20)\d\d)\b', hd)]
            ys = [y for k, y in enumerate(ys) if y not in ys[:k]]
            cells = re.split(r'\|\||\n\s*[|!]', '\n' + r.group(0)[r.group(0).find('Australian Open'):])[1:]
            out = {}; c = 0
            for x in cells:
                sp = re.search(r'colspan\s*=\s*"?(\d+)', x); v = clean(x.split('|')[-1] if '[[' not in x else re.sub(r'^[^\[]*?\|(?=[^\[]*\[\[)', '', x))
                m2 = re.match(RES + r'\b', v)
                n = int(sp.group(1)) if sp else 1
                if c < len(ys) and m2 and m2.group(0) not in ('A', 'NH', 'DNQ'): out[str(ys[c])] = m2.group(0)
                c += n
                if c >= len(ys): break
            if out: return out
    return {}
O = {}
for n, (ti, t) in got.items():
    m = re.search(r'(\d+)\s*[–\-]\s*(\d+)', clean(field(t, r'doubles_?record')))
    r, rd = rk(field(t, r'highest_?doubles_?ranking')); c, cd = rk(field(t, r'current_?doubles_?ranking'))
    tt = re.search(r'\d+', clean(field(t, r'doubles_?titles')))
    S = {}
    for a, ks in (('ao', r'AustralianOpenDoubles_?result'), ('rg', r'FrenchOpenDoubles_?result'), ('wi', r'WimbledonDoubles_?result'), ('us', r'USOpenDoubles_?result')):
        v = clean(field(t, ks)); v = re.sub(r"^'+", '', v)
        q = re.match(r'(W|F|SF|QF|[1-4]R|Q\d)\b(.*)', v)
        if q: S[a] = [q.group(1), re.findall(r'(?:19|20)\d\d', q.group(2))]
    pl = clean(field(t, 'plays')).lower(); hd = 'Left' if pl.startswith('left') else 'Right' if pl.startswith('right') else None
    bd = re.search(r'birth_?date[^\n]*?\|\s*((?:19|20)\d\d)\s*\|\s*(\d+)\s*\|\s*(\d+)', t, re.I)
    ht = re.search(r'([\d.]+)\s*\|?\s*(m|cm)\b', field(t, 'height')); h = round(float(ht.group(1)) * (100 if ht.group(2) == 'm' else 1)) if ht else None
    O[n] = dict(p=ti, rec=[int(m.group(1)), int(m.group(2))] if m else None, ti=int(tt.group(0)) if tt else None, hi=r, hid=rd, cur=c, curd=cd, gs=S, aoy=aorow(t), hd=hd, dob='%04d-%02d-%02d' % tuple(int(x) for x in bd.groups()) if bd else None, h=h if h and 150 <= h <= 215 else None)
# ---------- 2026 matches
sea = pages([f'{Y} ATP Tour', f'{Y} WTA Tour'])
EV = []
for tour, ti in (('men', f'{Y} ATP Tour'), ('women', f'{Y} WTA Tour')):
    t = sea.get(ti, ('', ''))[1]; seen = set(); wk = None
    for m in re.finditer(r'\|\s*(\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec))|\b(Hard|Clay|Grass)\b|\[\[(' + str(Y) + r'[^\]|#]*?[Dd]oubles[^\]|#]*)[\]|]', t):
        if m.group(1): wk = m.group(1)
        elif m.group(2): sf = m.group(2)
        elif m.group(3) not in seen and 'ixed' not in m.group(3): seen.add(m.group(3)); EV.append(dict(tour=tour, t=m.group(3), wk=wk, sf=sf if 'sf' in dir() else None))
print('events', len(EV), [e['t'] for e in EV][:6], [e['t'] for e in EV][-4:])
dp = pages(list(dict.fromkeys(e['t'] for e in EV)))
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
                sa = [F.get((r, 'score', ts[a], str(s)), '') for s in range(1, 6)]; sc = [F.get((r, 'score', ts[a+1], str(s)), '') for s in range(1, 6)]
                wa, wc = "'''" in A, "'''" in C
                if wa == wc: continue
                num = lambda x: re.match(r'\d+', clean(x))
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
    w = dp.get(e['t'])
    if not w: continue
    ms = draw(w[1])
    if not ms: print('no matches', e['t']); continue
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
        ML.append(dict(i=i, g=e['tour'], t=re.sub(r'^\d{4} | [–-] .*$', '', e['t']), wk=e['wk'], sf=e['sf'], rd=rd, w=m['w'], l=m['l'], s=m['sc'], **({'e': m['en']} if m['en'] else {})))
ML.sort(key=lambda m: (m['g'], m['i'], -RN.index(m['rd'])))
json.dump({'v': 1, 'at': dt.date.today().isoformat(), 'p': O, 'm': ML}, open('data/dbl.json', 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
print('matches', len(ML), 'with record', sum(1 for v in O.values() if v['rec']), 'rank', sum(1 for v in O.values() if v['cur']), 'aoy', sum(1 for v in O.values() if v['aoy']))
for n in ('Henry Patten', 'Taylor Townsend', 'Su-Wei Hsieh', 'Ellen Perez'): print(n, json.dumps(O.get(n), ensure_ascii=False), len([1 for m in ML if n in m['w']]), len([1 for m in ML if n in m['l']]))
