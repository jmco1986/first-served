"""How each team in the doubles here has done together before this season: tour level wins, losses and titles by year, from Wikipedia's draw pages.
Past years don't change, so this only runs when the teams do. It shares its page reading with doubles.py. Writes data/pairs.json"""
import json, re, sys
src = open('scripts/doubles.py').read()
a = src.index('# ---------- 2026 matches'); head = src[:a]; fns = src[src.index('def link(x):', a):src.index("RN = ['F', 'SF'", a)]
exec(head); exec(fns)
MO = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
PAIR = {tuple(sorted(p)): t for t in ('women', 'men') for p in D[t]}
who = {n for p in PAIR for n in p}; OUT = {}; seenY = {}
dash = '[–-]'
for Y in range(2010, 2026):
    st = [f'{Y} ATP World Tour', f'{Y} ATP Tour', f'{Y} WTA Tour']; sea = pages(st); EV = {}
    for x in st:
        if x not in sea: continue
        t = sea[x][1]; tour = 'women' if 'WTA' in x else 'men'; mm = "Women's" if tour == 'women' else "Men's"
        for l in re.findall(r'\[\[(' + str(Y) + r' [^\]|#]+?)\s*(?:\||\]\])', t):
            l = l.strip()
            m = re.match(r'(.*?) ' + dash + r" (?:(Men|Women)['’]s )?doubles$", l, re.I)
            if m:
                if m.group(2) and m.group(2).lower() + "'s" != mm.lower(): continue
                EV.setdefault((tour, re.sub(r' \(tennis\)$', '', m.group(1))), []).insert(0, l)
            elif not re.search(r' ' + dash + r' |Tour|Cup|Race|season|Rankings', l): EV.setdefault((tour, re.sub(r' \(tennis\)$', '', l)), [])
    C = {}
    for (tour, b), L in EV.items():
        mm = "Women's" if tour == 'women' else "Men's"; C[(tour, b)] = list(dict.fromkeys(L + [b + f" – {mm} doubles", b + ' – Doubles', b + f" – {mm} Doubles"]))
    dp = pages(list(dict.fromkeys(c for L in C.values() for c in L))); used = set(); got_ = 0
    for (tour, b), L in C.items():
        w = next((dp[c] for c in L if c in dp and 'RD1' in dp[c][1] and dp[c][0] not in used), None)
        if not w: continue
        used.add(w[0]); ms = draw(w[1]); got_ += bool(ms)
        if not ms: continue
        fin = min(ms, key=lambda m: m['pos'])['pos']; fr = max(m['R'] for m in ms if m['pos'] == fin); seen = set()
        for m in ms:
            k = (tuple(sorted(m['w'])), tuple(sorted(m['l'])))
            if k in seen: continue
            seen.add(k)
            for side, q in ((0, k[0]), (1, k[1])):
                if q not in PAIR or PAIR[q] != tour: continue
                r = OUT.setdefault('|'.join(q), {}).setdefault(str(Y), [0, 0, 0])
                r[side] += 1
                if side == 0 and m['pos'] == fin and m['r'] == fr: r[2] += 1
    seenY[Y] = got_; print(Y, 'events with a draw', got_, 'of', len(C), 'pairs seen', sum(1 for v in OUT.values() if str(Y) in v), flush=True)
json.dump({'from': 2010, 'n': seenY, 'p': OUT}, open('data/pairs.json', 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
print('pairs', len(OUT), 'of', len(PAIR))
for k in list(OUT): print(k, OUT[k])
