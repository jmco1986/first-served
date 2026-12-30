"""AO doubles match stats, by team, from the AO scores feed. Finished matches are kept, so each is read once. Writes data/dblao-<year>.json."""
import json, os, re, sys, time, unicodedata, urllib.request
UA = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
AO = 'https://prod-scores-api.ausopen.com'
YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
OUT = f'data/dblao-{YEAR}.json'
norm = lambda s: ' '.join(re.sub(r'[^a-z ]', ' ', unicodedata.normalize('NFKD', s.replace('ł', 'l').replace('ø', 'o').replace('đ', 'd').replace('Đ', 'D')).encode('ascii', 'ignore').decode().lower()).split())
key = lambda s: ' '.join(sorted(norm(s).split()))
D = json.load(open('data/doubles.json')); CAN = {key(n): n for t in ('women', 'men') for p in D[t] for n in p}
canon = lambda n: CAN.get(key(n), n)
def ao(p):
    with urllib.request.urlopen(urllib.request.Request(AO + p, headers=UA), timeout=30) as r: return json.loads(r.read())
out = json.load(open(OUT)) if os.path.exists(OUT) else {}
got = 0; shown = 0; seen = set()
for k in range(1, 16):
    try: d = ao(f'/year/{YEAR}/period/MD/day/{k}/results')
    except Exception as e: print('day', k, e); continue
    nm = {p['uuid']: canon(p.get('full_name') or '') for p in d.get('players', [])}
    tm = {t['uuid']: [nm.get(u) for u in t.get('players', [])] for t in d.get('teams', [])}
    for m in d.get('matches', []):
        mid = m.get('match_id') or ''; seen.add(mid[:2])
        if mid[:2] not in ('MD', 'WD', 'XD') or mid in out: continue
        T = [tm.get(t.get('team_id')) or [] for t in m.get('teams') or []]
        if len(T) != 2 or any(len(t) != 2 or not all(t) for t in T): print('no names', mid, T); continue
        try: c = ao(f'/match-centre/{mid}'); got += 1; time.sleep(.3)
        except Exception as e: print('match', mid, e); continue
        ks = ((c.get('stats') or {}).get('key_stats') or [{}])[0].get('sets') or []
        st = next((x.get('stats') or [] for x in ks if str(x.get('set')) == 'All'), [])
        win = next((i for i, t in enumerate(c.get('teams') or []) if t.get('status') == 'Winner'), None)
        if shown < 1 and st: shown += 1; print(mid, T, json.dumps(st)[:3500]); print([k2 for k2 in (c.get('stats') or {})], (c.get('match_status') or {}), c.get('duration'), [t.keys() for t in (c.get('teams') or [])][:1])
        if win is None: print('no winner', mid); continue
        S = {}
        for x in st:
            A, B = x.get('teamA') or {}, x.get('teamB') or {}
            S[x.get('name')] = [[A.get('primary'), A.get('secondary')], [B.get('primary'), B.get('secondary')]]
        out[mid] = dict(t=T, w=win, d=k, s=S, sc=[[v.get('game') for v in t.get('score') or []] for t in c.get('teams') or []])
json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
print('ids', seen, 'fetched', got, 'saved', len(out), 'with stats', sum(1 for v in out.values() if v['s']))
