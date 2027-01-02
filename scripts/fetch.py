"""First Served data job (name audio and player bios cached locally).: real draws, order of play and results for the Australian Open.
Runs on GitHub Actions. Sources: Wikipedia (draw order, seeds, results) and ESPN's public
scoreboard feed (courts, start times, live status, scores). Writes data/live.json."""
import json, re, sys, time, unicodedata, urllib.request, urllib.parse, datetime as dt, os

YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get('AO_YEAR') or 2027)
OUT = os.environ.get('AO_OUT') or ('data/live.json' if YEAR == 2027 else f'data/test-{YEAR}.json')
UA = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
# Day 1 of the main draw (a Sunday) for each year we care about
DAY1 = {2026: dt.date(2026, 1, 18), 2027: dt.date(2027, 1, 17)}
MEL = dt.timezone(dt.timedelta(hours=11))  # AEDT all tournament

def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode('utf-8')
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(3 * (i + 1))

def norm(s):
    s = s.replace('æ', 'ae').replace('Æ', 'Ae').replace('ø', 'o').replace('Ø', 'O').replace('ß', 'ss').replace('đ', 'd').replace('ł', 'l')
    return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())

NAMES = json.load(open('data/names.json')) if os.path.exists('data/names.json') else {}
TOUR = json.load(open('data/tour.json')) if os.path.exists('data/tour.json') else {}
SUR = {}
UNK = {}
for full in set(NAMES.values()):
    parts = full.split()
    for i in range(1, len(parts)):  # every possible surname split, keyed with first initial
        SUR.setdefault((norm(' '.join(parts[i:])), norm(parts[0])[:1]), set()).add(full)
def canon(n):
    if not n: return n
    n = re.sub(r'\s*\((?:tennis|tennis player|born \d{4})\)\s*$', '', n).strip()
    k = norm(n)
    if k in NAMES: return NAMES[k]
    parts = n.split()
    if len(parts) >= 2:
        r = norm(' '.join(parts[1:] + parts[:1]))  # family-name-first order (Zhang Zhizhen)
        if r in NAMES: return NAMES[r]
        for i in range(1, len(parts)):
            hit = SUR.get((norm(' '.join(parts[i:])), norm(parts[0])[:1]))
            if hit and len(hit) == 1: return next(iter(hit))
    return UNK.setdefault(k, n)  # same spelling for a name both sources share, accents or not

# ---------------- Wikipedia draw ----------------
def wiki_raw(title):
    q = urllib.parse.urlencode({'action': 'parse', 'page': title, 'prop': 'wikitext', 'format': 'json', 'formatversion': 2, 'redirects': 1})
    j = json.loads(get('https://en.wikipedia.org/w/api.php?' + q))
    if 'error' in j: return None
    return j['parse']['wikitext']

def strip_team(v):
    v = v.strip()
    won = "'''" in v
    m = re.search(r'\[\[([^\]|]+)(?:\|[^\]]*)?\]\]', v)
    if m: name = m.group(1).strip()
    else:
        t = re.sub(r'\{\{[^}]*\}\}', '', v).replace("'''", '').strip()
        name = t or None
    if name and name.lower() in ('bye', ''): name = None
    cc = re.search(r'\{\{\s*flag(?:icon|athlete)?\s*\|\s*([A-Z]{3})', v)
    return name, won, cc.group(1) if cc else None

def score_val(v):
    v = re.sub(r'<sup>(\d+)</sup>', r'(\1)', v).replace("'''", '').strip()
    m = re.match(r'(\d+)(?:\((\d+)\))?', v)
    return (int(m.group(1)), int(m.group(2)) if m.group(2) else None) if m else None

def brackets(text):
    """Yield (template name, params dict) for every bracket template, in page order."""
    i = 0
    while True:
        m = re.search(r'\{\{\s*(\d+TeamBracket[^|\n]*)', text[i:])
        if not m: return
        start = i + m.start(); depth = 0; j = start
        while j < len(text):
            if text.startswith('{{', j): depth += 1; j += 2; continue
            if text.startswith('}}', j):
                depth -= 1; j += 2
                if depth == 0: break
                continue
            j += 1
        body = text[start + 2:j - 2]
        # split top-level pipes
        parts, d, cur = [], 0, ''
        k = 0
        while k < len(body):
            if body.startswith('{{', k) or body.startswith('[[', k): d += 1; cur += body[k:k + 2]; k += 2; continue
            if body.startswith('}}', k) or body.startswith(']]', k): d -= 1; cur += body[k:k + 2]; k += 2; continue
            if body[k] == '|' and d == 0: parts.append(cur); cur = ''; k += 1; continue
            cur += body[k]; k += 1
        parts.append(cur)
        P = {}
        for p in parts[1:]:
            if '=' in p:
                a, b = p.split('=', 1); P[a.strip()] = b.strip()
        yield parts[0].strip(), P
        i = j

def draw(tour):
    title = f"{YEAR} Australian Open – {'Men' if tour == 'men' else 'Women'}'s singles"
    t = wiki_raw(title)
    if not t: return None, []
    B = list(brackets(t))
    finals = [b for b in B if b[0].startswith('8TeamBracket')]
    sects = [b for b in B if b[0].startswith('16TeamBracket')]
    if len(sects) != 8: return None, []
    lines, results = [], []
    def g(P, pre, k, suf=''):
        return P.get(f'{pre}{k:02d}{suf}', P.get(f'{pre}{k}{suf}', ''))
    def matches(P, rnd_off, size):
        """Walk a bracket: per round r, teams come in pairs."""
        out = []; r = 1; n = size
        while n >= 2:
            for k in range(1, n + 1, 2):
                a = g(P, f'RD{r}-team', k); b = g(P, f'RD{r}-team', k + 1)
                na, wa, ca = strip_team(a); nb, wb, cb = strip_team(b)
                sa = [score_val(g(P, f'RD{r}-score', k, f'-{s}')) for s in range(1, 6)]
                sb = [score_val(g(P, f'RD{r}-score', k + 1, f'-{s}')) for s in range(1, 6)]
                sets = [[x[0], y[0]] for x, y in zip(sa, sb) if x and y]
                tb = [[x[1], y[1]] for x, y in zip(sa, sb) if x and y]
                w = 0 if wa and not wb else 1 if wb and not wa else None
                out.append(dict(round=rnd_off + r - 1, a=canon(na) if na else None, b=canon(nb) if nb else None, w=w, sets=sets, tb=tb if any(a or b for a, b in tb) else None,
                                seeds=[g(P, f'RD{r}-seed', k).strip(), g(P, f'RD{r}-seed', k + 1).strip()], cc=[ca, cb]))
            n //= 2; r += 1
        return out
    for name, P in sects:
        ms = matches(P, 0, 16)
        for m in ms[:8]:
            for side in (0, 1):
                n_ = m['a'] if side == 0 else m['b']
                lines.append(dict(name=n_, seed=m['seeds'][side], cc=m['cc'][side]))
        results += ms
    if finals: results += matches(finals[0][1], 4, 8)
    print(tour, 'templates', [b[0] for b in B], 'finals keys', list(finals[0][1])[:6] if finals else None)
    return lines, [r for r in results if r['a'] and r['b']]

def ddraw(ev):
    """The doubles draw as a list of teams, top to bottom. Results come from the scoreboard, this is only who sits where."""
    t = wiki_raw(f"{YEAR} Australian Open – " + {'men': "Men's doubles", 'women': "Women's doubles", 'mixed': 'Mixed doubles'}[ev])
    if not t: return None
    out = []
    for name, P in brackets(t):
        if not name.startswith('16TeamBracket'): continue
        for k in range(1, 17):
            v = P.get(f'RD1-team{k:02d}', P.get(f'RD1-team{k}', ''))
            n = [canon(re.sub(r'\s*\([^)]*\)$', '', x.strip())) for x in re.findall(r'\[\[([^\]|]+)(?:\|[^\]]*)?\]\]', v)]
            if len(n) != 2: n = [canon(re.sub(r"'''|<[^>]+>|\{\{[^}]*\}\}|\[\[(?:[^\]|]*\|)?|\]\]", '', x).strip()) for x in re.split(r'<br\s*/?>', v)]
            out.append(n if len(n) == 2 and all(n) else None)
    want = 32 if ev == 'mixed' else 64
    print('doubles draw', ev, len(out), 'teams', sum(1 for x in out if x), out[:2])
    return out if len(out) == want and sum(1 for x in out if x) >= want * .8 else None

# ---------------- ESPN order of play ----------------
def espn_day(tour, d):
    url = f"https://site.api.espn.com/apis/site/v2/sports/tennis/{'atp' if tour == 'men' else 'wta'}/scoreboard?dates={d:%Y%m%d}"
    try: j = json.loads(get(url))
    except Exception as e: print('espn fail', url, e); return []
    out = []
    for e in j.get('events', []):
        if 'Australian Open' not in e.get('name', ''): continue
        for g in e.get('groupings', []):
            if g['grouping'].get('displayName') != ("Men's Singles" if tour == 'men' else "Women's Singles"): continue
            for c in g['competitions']:
                cs = sorted(c['competitors'], key=lambda x: x.get('order', 0))
                if len(cs) != 2: continue
                st = c['status']['type']
                start = dt.datetime.fromisoformat(c['date'].replace('Z', '+00:00')).astimezone(MEL)
                sets = [[int(a.get('value', 0)), int(b.get('value', 0))] for a, b in zip(cs[0].get('linescores', []), cs[1].get('linescores', []))]
                tb = [[a.get('tiebreak'), b.get('tiebreak')] for a, b in zip(cs[0].get('linescores', []), cs[1].get('linescores', []))]
                w = 0 if cs[0].get('winner') else 1 if cs[1].get('winner') else None
                out.append(dict(id=c['id'], tour=tour, a=canon(cs[0]['athlete']['displayName']), b=canon(cs[1]['athlete']['displayName']),
                                court=(c.get('venue') or {}).get('court', ''), start=start.isoformat(), timeValid=c.get('timeValid', True),
                                status={'pre': 'next', 'in': 'live', 'post': 'done'}.get(st.get('state'), 'next'), detail=st.get('shortDetail', ''),
                                round=(c.get('round') or {}).get('displayName', ''), sets=sets, w=w, tb=tb if any(a or b for a, b in tb) else None))
    return out


EVD = {"Men's Doubles": 'men', "Women's Doubles": 'women', 'Mixed Doubles': 'mixed'}
def espn_dbl(d):
    """Men's, women's and mixed doubles from the same scoreboard. Each side is a pair of names, with its seed."""
    try: j = json.loads(get(f"https://site.api.espn.com/apis/site/v2/sports/tennis/atp/scoreboard?dates={d:%Y%m%d}"))
    except Exception as e: print('espn doubles fail', d, e); return []
    out = []
    for e in j.get('events', []):
        if 'Australian Open' not in e.get('name', ''): continue
        for g in e.get('groupings', []):
            ev = EVD.get(g['grouping'].get('displayName'))
            if not ev: continue
            for c in g['competitions']:
                cs = sorted(c['competitors'], key=lambda x: x.get('order', 0))
                P = [[a for a in ((x.get('roster') or {}).get('athletes') or [])] for x in cs]
                if len(cs) != 2 or any(len(p) != 2 for p in P): continue
                st = c['status']['type']; start = dt.datetime.fromisoformat(c['date'].replace('Z', '+00:00')).astimezone(MEL)
                L = list(zip(cs[0].get('linescores', []), cs[1].get('linescores', [])))
                tb = [[a.get('tiebreak'), b.get('tiebreak')] for a, b in L]
                cc = lambda a: (re.search(r'/([a-z]{3})\.png', ((a.get('flag') or {}).get('href') or '')) or [None, ''])[1].upper()
                out.append(dict(id=c['id'], ev=ev, a=[canon(a['displayName']) for a in P[0]], b=[canon(a['displayName']) for a in P[1]], cc=[[cc(a) for a in p] for p in P],
                                sd=[(x.get('curatedRank') or {}).get('current') for x in cs], court=(c.get('venue') or {}).get('court', ''), start=start.isoformat(), timeValid=c.get('timeValid', True),
                                status={'pre': 'next', 'in': 'live', 'post': 'done'}.get(st.get('state'), 'next'), round=(c.get('round') or {}).get('displayName', ''),
                                sets=[[int(a.get('value', 0)), int(b.get('value', 0))] for a, b in L], w=0 if cs[0].get('winner') else 1 if cs[1].get('winner') else None, tb=tb if any(a or b for a, b in tb) else None))
    return out


# ---------------- AO match-centre stats (aces, double faults, breaks, retirements) ----------------
AO = 'https://prod-scores-api.ausopen.com'
def ao(path):
    return json.loads(get(AO + path))

def ao_side(st, name):
    for x in st:
        if x.get('name') == name: return x
    return None

# how a point ended, one letter each. Capital letter: the winner of the point ended it; the rest are the loser's mistakes
HOW = [('an Ace', 'A'), ('Service Winner', 'S'), ('Double Fault', 'd'), ('Forehand Winner', 'F'), ('Backhand Winner', 'B'), ('Winner', 'W'),
       ('Forehand Unforced', 'f'), ('Backhand Unforced', 'b'), ('Unforced', 'u'), ('Forced', 'o')]
def ao_points(c, who):
    """Every point of a match from the feed's commentary, by set and game: [server, '0A1f...'] where 0/1 won the point and the letter is how.
    Returns None unless the games add up to the scoreboard, so a gap in the feed is never shown as fact."""
    C = sorted((x for x in c.get('commentary') or [] if x.get('id')), key=lambda x: x['id'])
    sn = [[p.get('short_name') for p in (t.get('players') or []) if p.get('short_name')] for t in c.get('teams') or []]  # one name a side, or two in doubles
    sets, start, end = {}, {}, {}
    for x in C:
        try: _, st, gm, pt = x['id'].rsplit('-', 3); st, gm, pt = int(st), int(gm), int(pt)
        except ValueError: continue
        G = sets.setdefault(st, {}).setdefault(gm, [None, ''])
        t = x.get('commentary') or ''
        if x.get('type') == 'serve':
            i = next((i for i, N in enumerate(sn) if any(t.startswith(n) for n in N)), None)
            if i is not None: G[0] = i
        elif x.get('winner') in (1, 2):
            G[1] += str(x['winner'] - 1) + next((k for w, k in HOW if w in t), 'x')
            if x.get('timestamp'): start.setdefault(st, x['timestamp']); end[st] = x['timestamp']
    out = [[sets[k][j] for j in sorted(sets[k])] for k in sorted(sets)]
    if not out: return None
    score = [[int(v.get('game') or 0) for v in (t.get('score') or [])] for t in c.get('teams') or []]
    for i, L in enumerate(out):
        w = [sum(1 for s_, p_ in L[:-1] if p_ and p_[-2] == str(k)) for k in (0, 1)]
        last = L[-1][1]
        try: want = [score[0][i], score[1][i]]
        except IndexError: return None
        if want != w and last: w[int(last[-2])] += 1
        if want != w: return None
    return dict(n=who, s=out, d=[max(1, round((end[k] - start[k]) / 60)) if k in start else None for k in sorted(sets)])

PTS = {}
def pts_path(): return 'data/pts.json' if YEAR == 2027 else f'data/pts-{YEAR}.json'

def ao_stats(last, prev, cap=320):
    """Per-match player stats for Deuce Bags, keyed 'tour|player a|player b' (names sorted).
    Finished matches are kept from the last run, so only live and new ones are fetched."""
    out = dict(prev or {})
    if os.path.exists(pts_path()):
        try: PTS.update(json.load(open(pts_path())))
        except Exception: pass
    fetched = 0
    for k in range(1, last + 1):
        for kind in ('results', 'schedule'):
            try: d = ao(f'/year/{YEAR}/period/MD/day/{k}/{kind}')
            except Exception as e: print('ao day fail', k, kind, e); continue
            names = {p['uuid']: canon(p.get('full_name') or '') for p in d.get('players', [])}
            teams = {t['uuid']: [names.get(u) for u in t.get('players', [])] for t in d.get('teams', [])}
            for m in d.get('matches', []):
                mid = m.get('match_id') or ''
                kind2 = {'MS': 'men', 'WS': 'women', 'MD': 'men', 'WD': 'women', 'XD': 'mixed'}.get(mid[:2])
                if not kind2: continue
                T = m.get('teams') or []
                if len(T) != 2 or not any(t.get('score') for t in T): continue
                who = [teams.get(t.get('team_id')) or [None] for t in T]
                if any(not n for w in who for n in w) or len({len(w) for w in who}) != 1: continue
                who = [' / '.join(w) for w in who]  # a pair reads 'A / B'; the app matches it whichever name comes first
                tour = kind2
                key = tour + '|' + '|'.join(sorted(who))
                # last year's matches are read once more if they were saved before the full stats were kept
                if (out.get(key, {}).get('done') and (YEAR == 2027 or out[key].get('full'))) or fetched >= cap: continue
                try: c = ao(f'/match-centre/{mid}'); fetched += 1; time.sleep(0.25)
                except Exception as e: print('ao match fail', mid, e); continue
                try:
                    P_ = ao_points(c, who)
                    if P_: PTS[key] = P_
                except Exception as e: print('points fail', mid, e)
                ks = ((c.get('stats') or {}).get('key_stats') or [{}])[0].get('sets') or []
                allset = next((x for x in ks if str(x.get('set')) == 'All'), None)
                st = allset.get('stats', []) if allset else []
                def pair(name, f=lambda v: int(float(v))):
                    x = ao_side(st, name)
                    if not x: return None
                    try: return [f(x['teamA'].get('secondary') if f is bkf else x['teamA']['primary']),
                                 f(x['teamB'].get('secondary') if f is bkf else x['teamB']['primary'])]
                    except Exception: return None
                bkf = lambda v: int(str(v).split('/')[0])
                state = (c.get('match_status') or {}).get('name') or c.get('match_state') or ''
                win = next((i for i, t in enumerate(c.get('teams') or T) if t.get('status') == 'Winner'), None)
                SK = {'Aces': 'ace', 'Double faults': 'df', '1st serve in': 's1', 'Win 1st serve': 'w1', 'Win 2nd serve': 'w2',
                      'Break points won': 'bp', 'Winners': 'win', 'Unforced errors': 'ue', 'Total points won': 'tp', 'Fastest serve': 'fs',
                      '1st Serve Average': 'a1', '2nd serve average': 'a2'}
                # won/played counts, so a tournament percentage can be worked out properly across matches
                NK = {'1st serve in': 'n1', 'Win 1st serve': 'nw1', 'Win 2nd serve': 'nw2', 'Receiving points won': 'nr', 'Net points won': 'nn'}
                def setstats(L, full=False):
                    o = {}
                    for x in L:
                        if full and x.get('name') in NK:
                            try: o[NK[x['name']]] = [[int(v) for v in str((x.get(t) or {}).get('secondary', '0/0')).split('/')] for t in ('teamA', 'teamB')]
                            except Exception: pass
                        k = SK.get(x.get('name'))
                        if not k: continue
                        try:
                            A, B = x.get('teamA') or {}, x.get('teamB') or {}
                            if k == 'bp': o[k] = [[int(v) for v in str(A.get('secondary', '0/0')).split('/')], [int(v) for v in str(B.get('secondary', '0/0')).split('/')]]
                            else: o[k] = [int(float(A.get('primary'))), int(float(B.get('primary')))]
                        except Exception: pass
                    return o
                ps = {str(x.get('set')): setstats(x.get('stats') or [], str(x.get('set')) == 'All') for x in ks}
                tbk = [[(s0 or {}).get('tie_break') or (s0 or {}).get('tiebreak'), (s1_ or {}).get('tie_break') or (s1_ or {}).get('tiebreak')] for s0, s1_ in zip((T[0].get('score') or []), (T[1].get('score') or []))] if len(T) == 2 else []
                rec = dict(n=who, ps=ps, dur=c.get('duration') or None, tb=tbk if any(a or b for a, b in tbk) else None, aces=pair('Aces'), df=pair('Double faults'), bk=pair('Break points won', bkf),
                           w=win, state=state, ret=bool(re.search(r'retir|walk ?over|w/o|default', state, re.I)),
                           done=state.lower().startswith(('complete', 'retir', 'walk', 'default')))
                if YEAR != 2027: rec['full'] = 1
                out[key] = rec
    if PTS and fetched: json.dump(PTS, open(pts_path(), 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('ao stats', len(out), 'fetched', fetched, 'point by point', len(PTS))
    return out


# ---------------- Player profiles (AO feed) and name pronunciation (WTA) ----------------
def fresh(path, hours):
    return os.path.exists(path) and time.time() - os.path.getmtime(path) < hours * 3600

def ao_profiles():
    """Bio fields for every player in the AO feed. Uses this year's feed once it has players, else last year's."""
    path = 'data/players.json'
    old = json.load(open(path)) if os.path.exists(path) else {}
    if old and fresh(path, 20) and any('ig' in v for v in old.values()): return
    out = {}
    for yr in (2027, 2026):
        for per, days in (('MD', range(1, 16)), ('Q', range(1, 5))):
            for k in days:
                try: d = ao(f'/year/{yr}/period/{per}/day/{k}/results')
                except Exception: continue
                for p in d.get('players', []) or []:
                    n = canon(p.get('full_name') or '')
                    if not n or n in out: continue
                    num = lambda v: int(float(v)) if str(v or '').strip() not in ('', '0') else None
                    h, w = num(p.get('player_height')), num(p.get('player_weight'))
                    out[n] = dict(yr=yr, bp=p.get('birth_place') or None, dob=p.get('dob') or None, tp=num(p.get('turned_pro')),
                                  coach=p.get('coach') or None, res=p.get('resident_of') or None,
                                  h=round(h * 2.54) if h and h < 100 else h, w=round(w * 0.4536) if w and w > 120 else w,
                                  ct=num(p.get('career_titles')), cw=num(p.get('career_wins')), cl=num(p.get('career_loses')),
                                  pm=num(p.get('career_prize_money')), id=p.get('player_id'), link=p.get('profile_link'),
                                  ig=((p.get('social_handles') or {}).get('Instagram') or [None])[0], rk=next((num(r.get('ranking')) for r in (p.get('rankings') or []) if num(r.get('ranking'))), None))
                time.sleep(0.2)
        if len(out) > 150: break
    if out:
        json.dump(out, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('ao profiles', len(out))

def wta_say(cap=90):
    """Player-recorded name pronunciations from wtatennis.com, cached in data/say.json."""
    path = 'data/say.json'
    say = json.load(open(path)) if os.path.exists(path) else {}
    field = set(NAMES.values())
    ids = {}
    for pg in range(6):
        try: L = json.loads(get(f'https://api.wtatennis.com/tennis/players/ranked?page={pg}&pageSize=100&type=rankSingles&sort=asc&metric=SINGLES'))
        except Exception as e: print('wta ranked fail', e); break
        if not L: break
        for r in L:
            pl = r.get('player') or {}
            n = canon(pl.get('fullName') or '')
            if n in field: ids[n] = pl.get('id')
        time.sleep(0.3)
    done = 0
    for n, i in ids.items():
        if n in say or done >= cap: continue
        try: html = get(f'https://www.wtatennis.com/players/{i}/x')
        except Exception: continue
        m = re.search(r'https://[^"\'\s<>]*\.mp3', html)
        say[n] = m.group(0) if m else ''
        done += 1; time.sleep(0.5)
    # coach and bio facts from the same player pages, cached in data/wtabio.json
    bpath = 'data/wtabio.json'
    bio = json.load(open(bpath)) if os.path.exists(bpath) else {}
    bdone = 0
    for n, i in ids.items():
        if n in bio or bdone >= 60: continue
        try: html = get(f'https://www.wtatennis.com/players/{i}/x')
        except Exception: continue
        co = [re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', c)).strip() for c in re.findall(r'current-coach__name[^>]*>(.*?)</span>', html, re.S)]
        bio[n] = dict(id=i, coach=', '.join(c for c in co if c) or None)
        if n not in say:
            m = re.search(r'https://[^"\'\s<>]*\.mp3', html); say[n] = m.group(0) if m else ''
        bdone += 1; time.sleep(0.4)
    json.dump(bio, open(bpath, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('wta bios', sum(1 for v in bio.values() if v.get('coach')), 'of', len(bio))
    # keep a local copy so the app can play it anywhere (offline, sandboxed previews)
    os.makedirs('data/say', exist_ok=True)
    got = 0
    for n, u in say.items():
        if not u or got >= 150: continue
        f = f'data/say/{norm(n)}.mp3'
        if os.path.exists(f): continue
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r: b = r.read()
            if len(b) > 1000: open(f, 'wb').write(b); got += 1
        except Exception as e: print('say dl fail', n, e)
        time.sleep(0.3)
    json.dump(say, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('wta say', len([v for v in say.values() if v]), 'of', len(ids), 'new', done)

MON3 = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
MONRE = r'(January|February|March|April|May|June|July|August|September|October|November|December)[^0-9]{0,3}(?:\d{1,2}\D{1,3})?(\d{4})'
def parse_high(v):
    v = re.sub(r"<ref.*?(</ref>|/>)|<!--.*?-->", '', v)
    v = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', v)
    v = re.sub(r'\{\{(?:abbr|nowrap)\|([^}|]*)(?:\|[^}]*)?\}\}', r'\1', v).replace("'''", '')
    r = re.search(r'No\.?\s*(\d+)', v) or re.search(r'(\d+)', v)
    dm = re.search(MONRE, v)
    d = dm.group(1)[:3] + ' ' + dm.group(2) if dm else None
    if not d:
        im = re.search(r'(\d{4})\|(\d{1,2})', v) or re.search(r'(\d{4})-(\d{2})-\d{2}', v)
        if im and 1 <= int(im.group(2)) <= 12: d = MON3[int(im.group(2)) - 1] + ' ' + im.group(1)
    return (int(r.group(1)) if r else None), d

def quali_2026():
    """Last year's qualifying draws, once, to compare fields."""
    path = 'data/quali2026.json'
    if os.path.exists(path): return
    out = {}
    for tour, w in (('men', "Men's"), ('women', "Women's")):
        out[tour] = wiki_raw(f"2026 Australian Open \u2013 {w} singles qualifying")
    if all(out.values()): json.dump(out, open(path, 'w'), ensure_ascii=False)
    print('quali 2026', {k: len(v or '') for k, v in out.items()})

def wiki_clean(v):
    """Plain text from one infobox value."""
    v = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<ref[^>]*>.*$|<!--.*?-->', '', v, flags=re.S)
    v = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', v)
    v = re.sub(r'\{\{(?:convert|cvt)\|([\d.]+)\|(\w+)[^}]*\}\}', r'\1 \2', v, flags=re.I)
    v = re.sub(r'\{\{nowrap\|([^}]*)\}\}', r'\1', v, flags=re.I)
    v = re.sub(r'\{\{[^}]*\}\}', '', v)
    v = re.sub(r'<[^>]*>', ' ', v).replace('&nbsp;', ' ').replace("\'\'\'", '').replace("\'\'", '')
    v = re.sub(r'\s+', ' ', v).strip(' ,;*|')
    return None if not v or re.search(r'[|={}\[\]<>]', v) else v

def wiki_field(txt, k):
    """One infobox value as written. It ends at the next field, so an empty field stays empty."""
    m = re.search(r'\|[ \t]*' + k + r'[ \t]*=(.*?)(?=\n[ \t]*\|[ \t]*[\w ]+[ \t]*=|\n[ \t]*\}\}[ \t]*(?:\n|$)|\Z)', txt, re.S | re.I)
    return m.group(1).strip() if m else ''

def wiki_coach(raw, year):
    """Current coaches only: anyone whose dates have an end year before this one is left out."""
    raw = re.sub(r'<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->', '', raw, flags=re.S)
    raw = re.sub(r'\{\{(?:plain ?list|ubl|unbulleted list|flatlist)\s*\|', '\n', raw, flags=re.I)
    raw = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', raw)
    out = []
    for x in re.split(r'<br\s*/?>|\n|\*|,(?![^(]*\))|\|', raw):
        par = ' '.join(re.findall(r'\(([^)]*)\)', x)); ys = [int(y) for y in re.findall(r'\b(?:19|20)\d\d\b', x)]
        if ys and not re.search(r'present|current|since|[-\u2013]\s*(?:</small>)?\s*\)', x, re.I) and max(ys) < year: continue
        if re.search(r'\b(former|until|till)\b', x, re.I): continue
        n = wiki_clean(re.sub(r'\([^)]*\)', '', x.replace('}}', '')))
        if n and re.search(r'[A-Za-z]{2}', n) and not re.search(r'\d', n) and n not in out: out.append(n)
    return ', '.join(out[:3]) or None

def wiki_bio(txt, year):
    f = lambda k: wiki_clean(wiki_field(txt, k))
    tp = f(r'turned_?pro'); tp = int(re.search(r'(?:19|20)\d\d', tp).group(0)) if tp and re.search(r'(?:19|20)\d\d', tp) else None
    wt = f('weight') or ''; mk = re.search(r'([\d.]+)\s*kg', wt); ml = re.search(r'([\d.]+)\s*lb', wt)
    wkg = round(float(mk.group(1))) if mk else (round(float(ml.group(1)) * 0.4536) if ml else None)
    ht = f('height') or ''; mc = re.search(r'([\d.]+)\s*(cm|m)\b', ht); hcm = round(float(mc.group(1)) * (100 if mc.group(2) == 'm' else 1)) if mc else None
    bd = wiki_field(txt, r'birth_?date'); dob = None
    m = re.search(r'\{\{\s*(?:birth[^|}]*|bda|dob[^|}]*)\|([^}]*)\}\}', bd, re.I)
    if m:
        d = [int(x) for x in m.group(1).split('|') if re.fullmatch(r'\s*\d+\s*', x)]
        if len(d) >= 3 and 1900 < d[0] < 2015: dob = '%04d-%02d-%02d' % tuple(d[:3])
    pl = (f('plays') or '').lower()
    hand = 'Left' if re.match(r'left', pl) else 'Right' if re.match(r'right', pl) else None
    return dict(coach=wiki_coach(wiki_field(txt, 'coach'), year), tp=tp, w=wkg, h=hcm if hcm and 150 <= hcm <= 215 else None, bp=f(r'birth_?place') or f('placeofbirth'), dob=dob, hand=hand)

def wiki_pages(titles):
    """Lead wikitext for many pages at once, 50 a request: {asked title: text}."""
    out = {}
    for i in range(0, len(titles), 50):
        q = urllib.parse.urlencode({'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main', 'redirects': 1, 'titles': '|'.join(titles[i:i + 50]), 'format': 'json', 'formatversion': 2})
        cont = {}
        for _ in range(6):
            try: j = json.loads(get('https://en.wikipedia.org/w/api.php?' + q + ('&' + urllib.parse.urlencode(cont) if cont else '')))
            except Exception as e: print('  wiki batch fail', e); break
            Q = j.get('query') or {}; mp = {x['from']: x['to'] for x in (Q.get('normalized') or []) + (Q.get('redirects') or [])}
            txt = {}
            for pg in Q.get('pages') or []:
                rv = pg.get('revisions') or []
                if rv: txt[pg['title']] = rv[0]['slots']['main'].get('content') or ''
            for t0 in titles[i:i + 50]:
                u = t0
                for _k in range(4): u = mp.get(u, u)
                if u in txt: out[t0] = txt[u][:12000]
            cont = j.get('continue') or {}
            if not cont: break
        time.sleep(1)
    return out

def wiki_highs():
    """Career-high ranking and bio facts from each player's Wikipedia infobox. Cached in data/highs.json, refreshed weekly."""
    path = 'data/highs.json'
    H = json.load(open(path)) if os.path.exists(path) else {}
    DB = json.load(open('data/dobs.json')) if os.path.exists('data/dobs.json') else {}
    today = dt.date.today(); week = today.isocalendar()[1]
    todo = [n for n in sorted(set(NAMES.values())) if n not in H or H[n].get('v') != 4 or H[n].get('wk') != week]
    if not todo: return
    left, got = list(todo), {}
    for pat in ('{n} (tennis, born {y})', '{n} (tennis)', '{n} (tennis player)', '{n}'):
        ask = {n: pat.format(n=n, y=(DB.get(n) or '')[:4]) for n in left if '{y}' not in pat or DB.get(n)}
        pg = wiki_pages(sorted(set(ask.values())))
        for n, t in ask.items():
            w = pg.get(t) or ''
            if not re.search(r'highest_?singles_?ranking', w): continue
            # a namesake (Martin Damm's father, say) is a different person: birth years must agree
            b, by = wiki_bio(w, today.year)['dob'], (DB.get(n) or '')[:4]
            if by and b and abs(int(b[:4]) - int(by)) > 1: print('  namesake skipped', t, b); continue
            got[n] = w
        left = [n for n in left if n not in got]
    if len(got) < len(todo) * .3: print('wiki highs: too few pages came back, keeping what we have', len(got)); return
    for n in todo:
        txt = got.get(n)
        if not txt: H[n] = dict(wk=week, v=4); continue
        r, d = parse_high(wiki_field(txt, r'highest_?singles_?ranking'))
        cr, cd = parse_high(wiki_field(txt, r'current_?singles_?ranking'))
        H[n] = dict(wk=week, v=4, v3=1, r=r, d=d, cr=cr, cd=cd, **wiki_bio(txt, today.year))
    json.dump(H, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('wiki highs', sum(1 for v in H.values() if v.get('r')), 'of', len(H), 'fetched', len(got), 'no page', left[:60])

def espn_bios(cap=110):
    """Weight (and ESPN id) for every player in the field, from ESPN's public athlete API. Cached in data/espn.json."""
    path = 'data/espn.json'
    E = json.load(open(path)) if os.path.exists(path) else {}
    done = 0
    for n in sorted(set(NAMES.values())):
        if (n in E and ('tp' in E[n] or not E[n])) or done >= cap: continue
        done += 1
        try:
            aid = str(E[n]['id']) if E.get(n, {}).get('id') else None
            j = {} if aid else json.loads(get('https://site.web.api.espn.com/apis/search/v2?' + urllib.parse.urlencode({'query': n, 'limit': 3, 'type': 'player'})))
            for grp in j.get('results') or []:
                for c in grp.get('contents') or []:
                    if c.get('sport') == 'tennis' and norm(c.get('displayName') or '') == norm(n):
                        m = re.search(r'~a:(\d+)', c.get('uid') or '')
                        if m: aid = m.group(1); break
                if aid: break
            if not aid: E[n] = {}; continue
            a = json.loads(get(f'https://sports.core.api.espn.com/v2/sports/tennis/athletes/{aid}'))
            w = a.get('weight'); h = a.get('height')
            E[n] = dict(id=int(aid), w=round(float(w) * 0.4536) if w else None, h=round(float(h) * 2.54) if h else None, tp=a.get('debutYear'))
        except Exception as e: print('espn bio fail', n, e)
        time.sleep(0.3)
    json.dump(E, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('espn bios', sum(1 for v in E.values() if v.get('w')), 'of', len(E), 'fetched', done)

def atp_say(cap=50):
    """Player-recorded name pronunciations from atptour.com media, cached as data/say/{name}.mp3 with an index in data/sayatp.json."""
    path = 'data/sayatp.json'
    A = json.load(open(path)) if os.path.exists(path) else {}
    men = sorted(n for n, p in json.load(open('data/players.json')).items() if (p.get('id') or '').startswith('ATP')) if os.path.exists('data/players.json') else []
    field = set(NAMES.values())
    men = [n for n in men if n in field] or [n for n in field]
    os.makedirs('data/say', exist_ok=True)
    done = 0
    for n in men:
        if n in A or done >= cap: continue
        done += 1
        slug = re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()).strip('-')
        cands = [f'{slug}-pronunciation'] + [f'{slug}-player-name-{y}' for y in range(2026, 2016, -1)] + [f'{slug}-player-name']
        A[n] = ''
        for c in cands:
            u = f'https://www.atptour.com/-/media/player-names/{c}.mp3'
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r: b = r.read()
                if len(b) > 1000:
                    open(f'data/say/{norm(n)}.mp3', 'wb').write(b); A[n] = u; break
            except Exception: pass
            time.sleep(0.15)
    json.dump(A, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('atp say', sum(1 for v in A.values() if v), 'of', len(A), 'tried', done)

def ta_get(u, tries=4):
    for k in range(tries):
        try: return get(u)
        except Exception as e:
            if '429' in str(e) and k < tries - 1: time.sleep(20 * (k + 1)); continue
            raise

def ta_elo(pages=False):
    """Surface Elo (hard, clay, grass) for the whole field from Tennis Abstract.
    Leader tables cover the top of each tour (data job, weekly). Everyone else comes from their own
    player page: the latest surface-specific Elo (sElo) in their match-by-match Elo table. That slow pass
    runs from the probe workflow and is kept in data/elo-pages.json. data/elo.json = both merged."""
    path, ppath = 'data/elo.json', 'data/elo-pages.json'
    field = set(NAMES.values())
    cell = lambda c: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', c)).replace('&nbsp;', ' ').replace('&#9660;', '').strip()
    num = lambda v: float(v) if re.match(r'^\d{3,4}(\.\d+)?$', v or '') else None
    def table(html):
        head = None
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S):
            th = re.findall(r'<th[^>]*>(.*?)</th>', row, re.S)
            if th and not head: head = [cell(c) for c in th]; continue
            td = [cell(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
            if head and len(td) >= len(head) - 1: yield dict(zip(head, td))
    def rec(h, c, g, src):
        S = {k: v for k, v in (('Hard', h), ('Clay', c), ('Grass', g)) if v}
        return dict(h=h, c=c, g=g, best=max(S, key=S.get), src=src) if S else None
    old = json.load(open(path)) if os.path.exists(path) else {}
    P = json.load(open(ppath)) if os.path.exists(ppath) else {}
    L = {k: v for k, v in old.items() if k != '_v' and v.get('src') == 'list'}
    if pages:
        for n in sorted(n for n in field - set(L) if n not in P or sum(1 for k in 'hcg' if P[n].get(k)) < 3 and not P[n].get('full')):
            base = re.sub(r"[^A-Za-z -]", '', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode())
            parts = re.split(r'[ -]', base)
            slugs = list(dict.fromkeys(s for s in [''.join(parts), ''.join(p[:1].upper() + p[1:] for p in parts), ''.join(base.split()[:1] + base.split()[-1:]).replace('-', ''), ''.join(parts[-1:] + parts[:-1])] if s))
            cgi = 'player' if TOUR.get(n) == 'men' else 'wplayer'
            slugs = {"Christopher O'Connell": ['ChristopherOconnell', 'ChrisOconnell'], 'Irina-Camelia Begu-Crivoi': ['IrinaCameliaBegu', 'IrinaBegu'], 'Aleksandr Shevchenko': ['AlexanderShevchenko', 'AleksandrShevchenko2'], 'Clement Chidekh': ['ClementChidekh', 'ClementChidekh1'], 'Yafan Wang': ['YaFanWang', 'YafanWang', 'Wangyafan']}.get(n, []) + slugs
            for sl in slugs:
                # robots.txt bars the classic pages with f= or q=, so only the plain player page is read
                full = False
                try: html = ta_get(f'https://www.tennisabstract.com/cgi-bin/{cgi}.cgi?p={sl}')
                except Exception as e: print('ta page fail', n, sl, e); time.sleep(3); continue
                time.sleep(2.5)
                m = re.search(r'<table id="elo-odds".*?</table>', html, re.S)
                if not m: continue
                S = {}
                for r in table(m.group(0)):
                    sf = r.get('Surface', '').capitalize(); v = num(r.get('sElo'))
                    if sf in ('Hard', 'Clay', 'Grass') and v and sf not in S: S[sf] = v
                x = rec(S.get('Hard'), S.get('Clay'), S.get('Grass'), 'page')
                if x and full: x['full'] = 1
                if x:
                    P[n] = x; json.dump(P, open(ppath, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True); break
        print('ta elo pages', len(P), 'full', sum(1 for v in P.values() if v.get('full')), 'surfaces', __import__('collections').Counter(sum(1 for k in 'hcg' if v.get(k)) for v in P.values()), 'missing', sorted(field - set(L) - set(P)))
        return
    if old and fresh(path, 24 * 6) and old.get('_v') == 4 and all(old.get(k) == v for k, v in P.items()): return
    for tour in ('atp', 'wta'):
        for u in (f'https://www.tennisabstract.com/cgi-bin/elo-ratings.cgi?t={tour}', f'https://tennisabstract.com/reports/{tour}_elo_ratings.html'):
            try: html = ta_get(u)
            except Exception as e: print('ta elo fail', u, e); continue
            for r in table(html):
                n = canon(r.get('Player', ''))
                x = rec(num(r.get('hElo')), num(r.get('cElo')), num(r.get('gElo')), 'list') if n in field else None
                if x: x['a'] = num(r.get('Elo')); L[n] = x
            time.sleep(2)
    out = {**P, **L}
    if out:
        out['_v'] = 4
        json.dump(out, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('ta elo', len(out) - 1, 'of', len(field), 'missing', sorted(field - set(out)))

def rankings():
    """Current singles rankings, straight from the ATP and WTA rankings, cached in data/ranks.json. Not seedings, not entry-list ranks."""
    path = 'data/ranks.json'
    old = json.load(open(path)) if os.path.exists(path) else {}
    try: age = (dt.datetime.now(MEL) - dt.datetime.fromisoformat(old['updated'])).total_seconds() / 3600
    except Exception: age = 99
    # a fresh checkout makes every file look new, so go by when the ranks were last fetched
    if age < 6 and len(old.get('men') or {}) > 300 and len(old.get('women') or {}) > 100 and not any(TOUR.get(n) in ('men', 'women') and n not in old[TOUR[n]] and n not in (old.get('ta') or {}) for n in set(NAMES.values())): return
    out = dict(updated=dt.datetime.now(MEL).isoformat(timespec='minutes'), men={}, women={}, ids={})
    try:
        html = get('https://www.atptour.com/en/rankings/singles?rankRange=0-5000')
        for row in re.split(r'<tr[\s>]', html)[1:]:
            m = re.search(r'/en/players/([a-z0-9-]+)/([a-z0-9]{4})/overview', row)
            r = re.search(r'class="[^"]*\brank\b[^"]*"[^>]*>(?:\s*<[^>]+>)*\s*T?(\d{1,4})\b', row)
            if not m or not r: continue
            pid, rk = m.group(2).upper(), int(r.group(1))
            out['ids']['ATP' + pid] = rk
            out['men'][canon(m.group(1).replace('-', ' '))] = rk
    except Exception as e: print('atp rankings fail', e)
    if len(out['men']) < 200:  # atptour.com refuses the job, so take the same ATP ranking from ESPN
        for lim in ('?limit=1000', ''):
            try: J = json.loads(get('https://site.api.espn.com/apis/site/v2/sports/tennis/atp/rankings' + lim))
            except Exception as e: print('espn atp rankings fail', e); continue
            R = ((J.get('rankings') or [{}])[0].get('ranks')) or []
            for r in R:
                a = r.get('athlete') or {}
                n = canon(a.get('displayName') or '')
                if n and r.get('current'): out['men'][n] = int(r['current'])
            print('espn atp ranks', len(R))
            if R: break
    # the full official ATP ranking (2,000+ places) from live-tennis.eu, whose robots.txt allows it
    try:
        html = get('https://live-tennis.eu/en/official-atp-ranking')
        cell = lambda c: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', c)).replace('&nbsp;', ' ').strip()
        k = 0
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S):
            td = [cell(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
            if len(td) < 3 or not re.match(r'^\d{1,4}$', td[0]): continue
            rk = int(td[0])
            nm = next((c for c in td[1:5] if re.search(r'[A-Za-z\u00C0-\u024F]{2,}\s+[A-Za-z\u00C0-\u024F]', c) and not re.match(r'^[A-Z]{3}$', c)), None)
            if not nm: continue
            n = canon(nm)
            if n and n not in out['men']: out['men'][n] = rk; k += 1
        print('live-tennis atp ranks added', k)
        if k < 300: open('data/probe-lt.html', 'w').write(html[:60000])
    except Exception as e: print('live-tennis atp rankings fail', e)
    if len(out['men']) < 400:  # ESPN stops at 150, so fill the rest of the ATP ranking from Tennis Abstract's weekly report
        cell = lambda c: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', c)).replace('&nbsp;', ' ').strip()
        for u in ('https://tennisabstract.com/reports/atp_elo_ratings.html', 'https://www.tennisabstract.com/cgi-bin/elo-ratings.cgi?t=atp'):
            try: html = ta_get(u)
            except Exception as e: print('ta atp ranks fail', e); continue
            head, k = None, 0
            for row in re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S):
                th = re.findall(r'<th[^>]*>(.*?)</th>', row, re.S)
                if th and not head: head = [cell(c) for c in th]; continue
                td = [cell(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
                if not head: continue
                r = dict(zip(head, td)); n = canon(r.get('Player', '')); rk = next((r[h] for h in head if re.match(r'^ATP ?Rank$', h, re.I)), '')
                if n and n not in out['men'] and re.match(r'^\d+$', rk or ''): out['men'][n] = int(rk); k += 1
            print('ta atp ranks added', k, 'head', head)
            if k: break
    for pg in range(10):
        try: L = json.loads(get(f'https://api.wtatennis.com/tennis/players/ranked?page={pg}&pageSize=100&type=rankSingles&sort=asc&metric=SINGLES'))
        except Exception as e: print('wta rankings fail', e); break
        if not L: break
        for r in L:
            pl = r.get('player') or {}
            rk = r.get('ranking') or r.get('rank')
            try: rk = int(rk)
            except Exception: continue
            if pl.get('id'): out['ids'][f"WTA{pl['id']}"] = rk
            n = canon(pl.get('fullName') or '')
            if n: out['women'][n] = rk
        time.sleep(0.3)
    for t in ('men', 'women'):
        if len(out[t]) < 100 and old.get(t): out[t] = old[t]; print(t, 'rankings kept from last run')
    # below the feeds' cut-off: the ranking on each player's ausopen.com profile (it matches the ATP ranking where both exist)
    AOP = json.load(open('data/players.json')) if os.path.exists('data/players.json') else {}
    k = {'men': 0, 'women': 0}
    for n, v in AOP.items():
        t = 'men' if str(v.get('id') or '').startswith('ATP') else 'women' if str(v.get('id') or '').startswith('WTA') else None
        if t and v.get('rk') and n not in out[t]: out[t][n] = int(v['rk']); k[t] += 1
    print('ao profile ranks added', k)
    # still none (a wildcard with no profile yet): the current rank on the player's Tennis Abstract page, kept for a week
    tc = old.get('ta') or {}
    out['ta'] = {}
    for n in sorted(set(NAMES.values())):
        t = TOUR.get(n)
        if t not in ('men', 'women') or n in out[t]: continue
        c = tc.get(n)
        if c and (dt.datetime.now(MEL) - dt.datetime.fromisoformat(c['at'])).days < 7:
            out['ta'][n] = c
            if c.get('rk'): out[t][n] = c['rk']
            continue
        base = re.sub(r"[^A-Za-z ]", '', unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode())
        cgi = 'player' if t == 'men' else 'wplayer'
        rk = None
        try:
            html = ta_get(f'https://www.tennisabstract.com/cgi-bin/{cgi}.cgi?p={base.replace(" ", "")}')
            m = re.search(r'var\s+currentrank\s*=\s*(\d+)', html) or re.search(r'Current rank:\s*(?:<[^>]*>\s*)*(\d+)', html)
            rk = int(m.group(1)) if m else None
        except Exception as e: print('ta rank fail', n, e)
        time.sleep(2.5)
        out['ta'][n] = dict(rk=rk, at=dt.datetime.now(MEL).isoformat(timespec='minutes'))
        if rk: out[t][n] = rk
    print('ta page ranks', {n: v.get('rk') for n, v in out['ta'].items()})
    json.dump(out, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('rankings', {t: len(out[t]) for t in ('men', 'women')}, 'top', sorted(out['men'].items(), key=lambda x: x[1])[:5], sorted(out['women'].items(), key=lambda x: x[1])[:5])

def tt_heights():
    """Heights for players the other feeds lack, from their Tennis Temple player page (robots.txt allows /player/)."""
    need = json.load(open('data/need_height.json')) if os.path.exists('data/need_height.json') else []
    path = 'data/heights.json'
    out = json.load(open(path)) if os.path.exists(path) else {}
    todo = [n for n in need if n not in out or (not out[n].get('h') and out[n].get('tries', 0) < 2)][:60]
    if not todo: return
    for n in todo:
        base = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()
        parts = re.sub(r"[^a-z -]", '', base).replace('-', ' ').split()
        slugs = list(dict.fromkeys(['-'.join(parts), '-'.join(parts[-1:] + parts[:-1]), ''.join(parts)]))
        h = None
        for sl in slugs:
            try: html = get(f'https://en.tennistemple.com/player/{sl}')
            except Exception: time.sleep(2); continue
            time.sleep(2)
            txt = re.sub(r'<[^>]+>', ' ', html)
            if not re.search(re.escape(parts[-1]), txt, re.I): continue
            m = re.search(r'\b(1[4-9]\d|2[0-2]\d)\s*cm\b', txt)
            if m: h = int(m.group(1)); break
        prev = out.get(n, {})
        out[n] = dict(h=h, src='tennistemple' if h else None, tries=prev.get('tries', 0) + 1)
        json.dump(out, open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print('tt heights', sum(1 for v in out.values() if v.get('h')), 'of', len(need), 'missing', [n for n in need if not out.get(n, {}).get('h')])

def ao_news():
    """Latest AO stories for the app: headline, tag, picture, summary and link. The article stays on ausopen.com (robots.txt allows these pages)."""
    import html as H
    path = 'data/news.json'
    old = json.load(open(path)) if os.path.exists(path) else {}
    known = {a['url']: a for a in old.get('items', [])}
    page = get('https://ausopen.com/news')
    found = []
    m = re.search(r'data-vue-component="VideoCampaignCarousel"[^>]*data-vue-component-props="([^"]*)"', page)
    if m:
        for sl in json.loads(H.unescape(m.group(1))).get('slides', []):
            u = next((b.get('url') for b in sl.get('buttons') or [] if '/articles/' in (b.get('url') or '')), None)
            if u: found.append(dict(url=u, title=sl.get('title'), tag=sl.get('tagline'), img=(sl.get('image') or {}).get('imageSrc')))
    for u in dict.fromkeys(re.findall(r'https://ausopen\.com/articles/[a-z-]+/[a-z0-9-]+', page)):
        if u not in [f['url'] for f in found]: found.append(dict(url=u))
    # the site's own news list (the "Latest news" grid), for the full list and real publish times
    try:
        J = json.loads(get('https://ausopen.com/api/news.json?items_per_page=50'))
        if not os.path.exists('data/probe-aonewsapi.json'): open('data/probe-aonewsapi.json', 'w').write(json.dumps(J)[:20000])
        def walk(o):
            if isinstance(o, dict):
                vals = {k: v for k, v in o.items() if isinstance(v, (str, int))}
                u = next((v for v in vals.values() if isinstance(v, str) and '/articles/' in v), None)
                t = o.get('title') or o.get('name')
                if u and isinstance(t, str):
                    u = u if u.startswith('http') else 'https://ausopen.com' + u
                    img = next((v for k, v in vals.items() if isinstance(v, str) and re.search(r'\.(jpe?g|png|webp)', v) and 'image' in k.lower() or isinstance(v, str) and '/sites/default/files/' in v), None)
                    when = next((v for k, v in vals.items() if re.search(r'date|time|created|published', k, re.I) and v), None)
                    yield dict(url=u, title=H.unescape(re.sub('<[^>]+>', '', t)).strip(), img=o.get('480x') or (img if not img or img.startswith('http') else 'https://ausopen.com' + img), api_at=when, tag=o.get('field_news_topic') or None)
                for v in o.values(): yield from walk(v)
            elif isinstance(o, list):
                for v in o: yield from walk(v)
        api = list(walk(J))
        print('ao news api', len(api))
        for x in api:
            hit = next((f for f in found if f['url'] == x['url']), None)
            if hit: hit.update({k: v for k, v in x.items() if v and not hit.get(k)})
            else: found.append({k: v for k, v in x.items() if v})
    except Exception as e: print('ao news api fail', e)
    items = []
    for f in found[:20]:
        a = dict(known.get(f['url']) or {}, **{k: v for k, v in f.items() if v})
        if a.get('api_at') and not a.get('at'): a['at'] = a['api_at']
        if not a.get('sum') or not a.get('at') and not a.get('tried'):
            try:
                art = get(a['url']); time.sleep(1)
                meta = lambda p: (re.search(r'<meta[^>]+(?:property|name)="' + p + r'"[^>]+content="([^"]*)"', art) or [None, None])[1]
                a['title'] = a.get('title') or H.unescape(meta('og:title') or '').replace(' | AO', '')
                a['sum'] = H.unescape(meta('og:description') or meta('description') or '')
                a['img'] = a.get('img') or meta('og:image')
                t = meta('article:published_time') or (re.search(r'<time[^>]+datetime="([^"]+)"', art) or [None, None])[1]
                at = a.get('api_at')
                if isinstance(at, int) or (isinstance(at, str) and at.isdigit()): at = dt.datetime.fromtimestamp(int(at), MEL).isoformat(timespec='minutes')
                a['at'] = t or at or a.get('at')
            except Exception as e: print('ao news article fail', a['url'], e); continue
            a['tried'] = 1
        if a.get('title'): items.append(a)
    for a in old.get('items', []):
        if a['url'] not in [x['url'] for x in items]: items.append(a)
    items.sort(key=lambda a: a.get('at') or '', reverse=True)
    json.dump(dict(updated=dt.datetime.now(MEL).isoformat(timespec='minutes'), items=items[:20]), open(path, 'w'), ensure_ascii=False, separators=(',', ':'))
    print('ao news', len(items), [a['title'] for a in items[:3]])
    # where the full "Latest news" list loads from: note the API paths in the site's main script
    if not os.path.exists('data/probe-aojs.txt'):
        js = re.search(r'src="(/themes/custom/ausopen_official/main\.[a-z0-9]+\.js)', page)
        if js:
            src = get('https://ausopen.com' + js.group(1))
            hits = sorted(set(re.findall(r'["\'`]((?:https://[a-z0-9.-]+)?/[a-zA-Z0-9_/.{}$-]*(?:api|news|content|articles)[a-zA-Z0-9_/.{}$?=&-]*)["\'`]', src)))
            ctx = [src[max(0, i.start() - 200):i.start() + 300] for i in re.finditer('NewsComponent', src)][:3]
            open('data/probe-aojs.txt', 'w').write('\n'.join(hits) + '\n\n----\n' + '\n\n'.join(ctx))

def ao_news_probe():
    """One-off: keep a copy of the AO news page so we can see where its article list loads from."""
    if os.path.exists('data/probe-aonews.html'): return
    html = get('https://ausopen.com/news')
    open('data/probe-aonews.html', 'w').write(html)
    print('ao news page saved', len(html))

def insta():
    """Instagram handles from Wikidata, matched on name and date of birth. Cached in data/insta.json, refreshed weekly."""
    path = 'data/insta.json'
    if os.path.exists(path) and json.load(open(path)).get('wk') == dt.date.today().isocalendar()[1]: return
    import unicodedata
    fold = lambda t: re.sub(r'[^a-z]+', ' ', unicodedata.normalize('NFKD', t.replace('ø', 'o').replace('Ø', 'O').replace('ł', 'l').replace('Ł', 'L').replace('đ', 'd').replace('Đ', 'D')).encode('ascii', 'ignore').decode().lower()).split()
    q = """SELECT ?p ?ig ?dob ?l WHERE { ?p wdt:P106 wd:Q10833314; wdt:P2003 ?ig; wdt:P569 ?dob. FILTER(YEAR(?dob) >= 1980)
      { ?p rdfs:label ?l } UNION { ?p skos:altLabel ?l } FILTER(LANG(?l) IN ("en", "mul")) }"""
    j = json.loads(get('https://query.wikidata.org/sparql?format=json&query=' + urllib.parse.quote(q)))
    R = {}
    for b in j['results']['bindings']:
        x = R.setdefault(b['p']['value'], dict(ig=set(), dob=set(), n=[]))
        x['ig'].add(b['ig']['value']); x['dob'].add(b['dob']['value'][:10]); x['n'].append(fold(b['l']['value']))
    DB = json.load(open('data/dobs.json')) if os.path.exists('data/dobs.json') else {}
    out, multi, nodob = {}, [], []
    for n in sorted(set(NAMES.values())):
        f = fold(n); dob = DB.get(n) or ''
        same = [x for x in R.values() if any(sorted(k) == sorted(f) for k in x['n'])]
        if dob:
            hit = [x for x in same if dob in x['dob']] or [x for x in R.values() if dob in x['dob'] and any(len(set(k) & set(f)) >= 2 or (k and k[-1] == f[-1] and k[0][0] == f[0][0]) for k in x['n'])] \
                or [x for x in same if any(d[:4] == dob[:4] for d in x['dob'])]
        else:
            hit = same; 
            if same: nodob.append(n)
        if len(hit) == 1:
            if len(hit[0]['ig']) > 1: multi.append((n, sorted(hit[0]['ig'])))
            out[n] = sorted(hit[0]['ig'])[0]
    print('insta', len(out), 'of', len(set(NAMES.values())), 'wikidata players', len(R), 'several handles', multi, 'no dob', nodob)
    if len(out) > 50: json.dump(dict(wk=dt.date.today().isocalendar()[1], ig=out), open(path, 'w'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)

def quali_live():
    """Qualifying scores and order of play for Opening Week, from the same ESPN feed as the main draw.
    2027 goes to data/quali-live.json; a 2026 run writes the test copy the app can replay."""
    d1 = DAY1[YEAR]; now = dt.datetime.now(MEL)
    if YEAR == 2027 and not (d1 - dt.timedelta(days=8) <= now.date() <= d1 + dt.timedelta(days=1)): return
    seen, rounds = {}, {}
    for k in range(-8, 1):
        day = d1 + dt.timedelta(days=k)
        for t in ('men', 'women'):
            for m in espn_day(t, day):
                rounds[m['round']] = rounds.get(m['round'], 0) + 1
                if 'qualif' in m['round'].lower(): seen[m['id']] = m
        time.sleep(0.4)
    out = 'data/quali-live.json' if YEAR == 2027 else f'data/quali-test-{YEAR}.json'
    L = sorted(seen.values(), key=lambda m: (m['start'], m['court'], m['id']))
    print('quali', len(L), 'rounds seen', rounds)
    if not L: return
    old = json.load(open(out)) if os.path.exists(out) else {}
    if old.get('m') != L:
        json.dump(dict(year=YEAR, updated=now.isoformat(timespec='minutes'), m=L), open(out, 'w'), ensure_ascii=False, separators=(',', ':'))

# ---------------- Lead-up season: every finished singles match before the Australian Open ----------------
LU_EV = [('united cup', 'United Cup', '500', '500'), ('brisbane', 'Brisbane', '250', '500'), ('hong kong', 'Hong Kong', '250', '250'), ('auckland', 'Auckland', '250', '250'), ('asb classic', 'Auckland', '250', '250'),
         ('adelaide', 'Adelaide', '250', '500'), ('hobart', 'Hobart', '250', '250'), ('canberra', 'Canberra', 'Challenger', 'Challenger')]
def lu_ev(name, tour):
    l = name.lower()
    for k, n, lm, lw in LU_EV:
        if k in l: return n, lm if tour == 'men' else lw
    return re.sub(r'\s*(presented by|powered by).*$', '', name, flags=re.I).strip(), 'Tour'
def lu_round(r):
    l = str(r).lower()
    if 'qualif' in l: return 'Q1' if '1st' in l else 'Q3' if '3rd' in l else 'Q2'
    for k, v in (('quarter', 'QF'), ('semi', 'SF'), ('final', 'F'), ('round robin', 'RR'), ('group', 'RR')):
        if k in l: return v
    m = re.search(r'(\d+)', l); return 'R' + m.group(1) if m else 'RR'
def lu_won(sets, tail=None):
    """Who won, from the sets themselves. The feeds' winner flags are only used when a match stopped early."""
    a = sum(1 for x in sets if x[0] > x[1] and (x[0] >= 6)); b = sum(1 for x in sets if x[1] > x[0] and (x[1] >= 6))
    return 0 if a > b and a >= 2 else 1 if b > a and b >= 2 else tail
def leadup_espn(tour, d):
    try: j = json.loads(get(f"https://site.api.espn.com/apis/site/v2/sports/tennis/{'atp' if tour == 'men' else 'wta'}/scoreboard?dates={d:%Y%m%d}"))
    except Exception as e: print('leadup espn fail', tour, d, e); return []
    out = []
    for e in j.get('events', []):
        nm = e.get('name', '')
        if 'Australian Open' in nm: continue
        ev, lv = lu_ev(nm, tour)
        for g in e.get('groupings', []):
            gn = g['grouping'].get('displayName', '')
            if gn != ("Men's Singles" if tour == 'men' else "Women's Singles"): continue
            for c in g['competitions']:
                cs = sorted(c['competitors'], key=lambda x: x.get('order', 0)); st = c['status']['type']
                if len(cs) != 2 or st.get('state') != 'post' or not all(x.get('athlete') for x in cs): continue
                L = list(zip(cs[0].get('linescores', []), cs[1].get('linescores', [])))
                sets = [[int(a.get('value', 0)), int(b.get('value', 0))] for a, b in L]
                det = (st.get('detail', '') + ' ' + st.get('shortDetail', '') + ' ' + st.get('description', '')).lower()
                end = 'wo' if 'walk' in det or not sets else 'ret' if 'retire' in det else None
                flag = 0 if cs[0].get('winner') else 1 if cs[1].get('winner') else None
                w = flag if end else lu_won(sets, flag)
                if w is None: continue
                out.append(dict(k='e' + str(c['id']), t=tour, ev=ev, lv=lv, sd=str(e.get('date', ''))[:10], d=dt.datetime.fromisoformat(c['date'].replace('Z', '+00:00')).astimezone(MEL).strftime('%Y-%m-%d'),
                                r=lu_round((c.get('round') or {}).get('displayName', '')), a=canon(cs[0]['athlete']['displayName']), b=canon(cs[1]['athlete']['displayName']),
                                w=w, s=sets, tb=[[a.get('tiebreak'), b.get('tiebreak')] for a, b in L], e=end))
    return out
def leadup_wta(prev, cap=60):
    """The WTA's own results: scores, match time and match stats. Each match's stats are fetched once."""
    try: T = json.loads(get('https://api.wtatennis.com/tennis/tournaments/?page=0&pageSize=50&from=2026-12-27&to=2027-01-16'))['content']
    except Exception as e: print('leadup wta list fail', e); return []
    out, got = [], 0; today = dt.datetime.now(MEL).date()
    for t in T:
        gid = t['tournamentGroup']['id']
        if gid == 901 or dt.date.fromisoformat(t['startDate']) - dt.timedelta(days=3) > today: continue
        try: M = json.loads(get(f'https://api.wtatennis.com/tennis/tournaments/{gid}/2027/matches')).get('matches') or []
        except Exception as e: print('leadup wta fail', gid, e); continue
        ev, lv = lu_ev(t.get('title', ''), 'women'); n = 0
        for m in M:
            if m.get('MatchState') != 'F' or m.get('DrawMatchType', 'S') != 'S': continue
            sets, tb = [], []
            for i in range(1, 6):
                x, y = m.get(f'ScoreSet{i}A') or '', m.get(f'ScoreSet{i}B') or ''
                if str(x) == '' or str(y) == '': break
                x, y = int(x), int(y); q = str(m.get(f'ScoreTbSet{i}') or ''); sets.append([x, y]); tb.append([int(q) if q.isdigit() and x < y else None, int(q) if q.isdigit() and y < x else None])
            rs = str(m.get('ResultString') or ''); l = (rs + ' ' + str(m.get('ScoreString') or '')).lower()
            end = 'wo' if 'w/o' in l or 'walk' in l or not sets else 'ret' if 'ret' in l.split(' d ')[-1] else None
            flag = {'2': 0, '3': 1}.get(str(m.get('Winner')))
            w = flag if end else lu_won(sets, flag)
            if w is None: continue
            rid = str(m.get('RoundID')); q = m.get('DrawLevelType') == 'Q'
            r = ('Q' + rid) if q else {'Q': 'QF', 'S': 'SF', 'F': 'F'}.get(rid, 'R' + rid if rid.isdigit() and len(rid) == 1 else 'RR')
            if ev == 'United Cup' and r not in ('QF', 'SF', 'F'): r = 'RR'
            k = f"w{gid}{m['MatchID']}"; a = canon(f"{m['PlayerNameFirstA']} {m['PlayerNameLastA']}"); b = canon(f"{m['PlayerNameFirstB']} {m['PlayerNameLastB']}")
            when = dt.datetime.fromisoformat(re.sub(r'\.\d+', '', m['MatchTimeStamp'])).astimezone(MEL).strftime('%Y-%m-%d')
            o = dict(k=k, t='women', ev=ev, lv=lv, sd=t['startDate'], d=when, r=r, a=a, b=b, w=w, s=sets, tb=tb, e=end, sa=m.get('SeedA') or '', sb=m.get('SeedB') or '', du=m.get('MatchTimeTotal') or '')
            old = prev.get(k)
            if old and old.get('st'): o['st'] = old['st']
            elif end != 'wo' and got < cap and (a in TOUR or b in TOUR):
                try:
                    J = json.loads(get(f"https://api.wtatennis.com/tennis/tournaments/{gid}/2027/matches/{m['MatchID']}/stats")); got += 1; time.sleep(0.4)
                    f = next((x for x in J if x.get('setnum') == 0), None)
                    if f and f.get('totservplayeda'): o['st'] = [[f.get(c + x) for c in ('aces', 'dblflt', 'ptswon1stserv', 'ptsplayed1stserv', 'ptstotwonserv', 'totservplayed', 'breakptsconv', 'breakptsplayed', 'servgamesplayed')] for x in 'ab']
                except Exception as e: print('leadup stats fail', k, e)
            out.append(o); n += 1
        print('leadup wta', gid, ev, lv, 'finished', n); time.sleep(0.4)
    return out
def lu_cells(t):
    """Set scores from one side of a Wikipedia match box: games, tiebreak points if shown, and whether they stopped."""
    out, stop = [], False
    for c in t.split('|'):
        c = c.replace("'", ''); stop |= bool(re.search(r'(?i)\d\s*(<sup>)?\s*r(et)?\b|retired', c))
        tb = re.search(r'<sup>\s*(\d+)', c); m = re.search(r'\d+', re.sub(r'<sup>.*?</sup>|<[^>]*>', '', c))
        if m: out.append((int(m.group()), int(tb.group(1)) if tb else None))
    return out, stop
def leadup_ucup():
    """United Cup singles from Wikipedia. ESPN does not carry the event, and the WTA lists it without any matches."""
    x = json.loads(get('https://en.wikipedia.org/w/api.php?action=parse&page=2027_United_Cup&prop=wikitext&format=json&redirects=1'))['parse']['wikitext']['*']
    today = dt.datetime.now(MEL).date(); out = []; unk = set(); rd = 'RR'; day = None
    done = lambda a, b: max(a, b) >= 6 and (abs(a - b) >= 2 or max(a, b) == 7)
    nm = lambda t: canon(re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', t.replace("'''", '')).strip())
    for ln in x.split('\n'):
        h = re.match(r'=+\s*(.*?)\s*=+\s*$', ln)
        if h:
            l = h.group(1).lower()
            rd = 'QF' if 'quarter' in l else 'SF' if 'semi' in l else 'F' if l in ('final', 'the final') else 'RR' if 'group' in l else rd
        d = re.match(r'\|\s*date\s*=\s*(\d+ \w+ 202\d)', ln)
        if d: day = dt.datetime.strptime(d.group(1), '%d %B %Y').date()
        m = re.match(r'\|\s*R\d\s*=\s*\{\{TennisMatch\d\s*(.*)\}\}', ln)
        if not m or 'T1P2' in ln or not day or day > today: continue
        q = re.match(r'\|\s*T1P1\s*=\s*((?:\[\[.*?\]\]|[^|])*)\|(.*?)\|\s*T2P1\s*=\s*((?:\[\[.*?\]\]|[^|])*)\|?(.*)$', m.group(1))
        if not q: continue
        a, b = nm(q.group(1)), nm(q.group(3)); (A, ra), (B, rb) = lu_cells(q.group(2)), lu_cells(q.group(4))
        if not A or len(A) != len(B): continue
        sets = [[i[0], j[0]] for i, j in zip(A, B)]; end = 'ret' if ra != rb else None
        w = (1 if ra else 0) if end else lu_won(sets) if all(done(*z) for z in sets) else None
        if w is None: continue
        t = TOUR.get(a) or TOUR.get(b)
        if not t: unk.add(a + ' v ' + b); continue
        tb = [[i[1] if z[0] < z[1] else None, j[1] if z[1] < z[0] else None] for i, j, z in zip(A, B, sets)]
        out.append(dict(k=f"u{day:%m%d}{re.sub('[^a-z]', '', (a + b).lower())}", t=t, ev='United Cup', lv='500' if t == 'women' else 'Tour', sd='2027-01-01', d=f'{day}', r=rd, a=a, b=b, w=w, s=sets, tb=tb, e=end))
    print('leadup united cup', len(out), 'unknown', unk); return out
def leadup():
    """Brisbane, United Cup, Adelaide and the rest, into data/leadup.json. Runs from 27 Dec until the main draw starts, and never drops a result it already has."""
    today = dt.datetime.now(MEL).date()
    if YEAR != 2027 or not (dt.date(2026, 12, 27) <= today <= dt.date(2027, 1, 18)): return
    path = 'data/leadup.json'; J = json.load(open(path)) if os.path.exists(path) else {}
    prev = {m['k']: m for m in J.get('m', [])}
    full = not prev or dt.datetime.now(MEL).minute < 20
    new = {m['k']: m for m in leadup_wta(prev)}
    for back in range(-1, (today - dt.date(2026, 12, 28)).days + 1 if full else 3):
        for t in ('men', 'women'):
            for m in leadup_espn(t, today - dt.timedelta(days=back)): new.setdefault(m['k'], m)
        time.sleep(0.3)
    try:
        for m in leadup_ucup(): new[m['k']] = m
    except Exception as e: print('leadup united cup fail', e)
    ours = lambda m: m['a'] in TOUR or m['b'] in TOUR
    A = {**prev, **new}; W = {(m['ev'], *sorted((m['a'], m['b']))) for k, m in A.items() if k[0] == 'w'}
    L = [m for k, m in A.items() if ours(m) and not (k[0] in 'eu' and m['t'] == 'women' and (m['ev'], *sorted((m['a'], m['b']))) in W)]
    L.sort(key=lambda m: (m['d'], m['ev'], m['t'], m['k']))
    evs = {}
    for m in L: evs[(m['ev'], m['t'])] = evs.get((m['ev'], m['t']), 0) + 1
    print('leadup', len(L), 'matches', evs, 'with stats', sum(1 for m in L if m.get('st')))
    if L and L != J.get('m'): json.dump(dict(updated=dt.datetime.now(MEL).isoformat(timespec='minutes'), m=L), open(path, 'w'), ensure_ascii=False, separators=(',', ':'))

def main():
    for f in (leadup, quali_live, insta, quali_2026, tt_heights, ao_news, rankings, ao_profiles, wiki_highs, espn_bios, wta_say, atp_say, ta_elo):
        try: f()
        except Exception as e: print(f.__name__, 'failed', e)
    data = dict(year=YEAR, updated=dt.datetime.now(MEL).isoformat(timespec='minutes'), draws={}, results=[], days={})
    for tour in ('men', 'women'):
        lines, res = draw(tour)
        if lines: data['draws'][tour] = lines
        data['results'] += [dict(tour=tour, **r) for r in res]
    d1 = DAY1[YEAR]
    today = dt.datetime.now(MEL).date()
    last = min(15, max(0, (today - d1).days + 2)) if YEAR == 2027 else 15
    seen, sd = {}, {}
    for k in range(0, last + 2):  # ESPN files matches by US date, so sweep a day either side
        day = d1 + dt.timedelta(days=k - 1)
        for m in espn_day('men', day) + espn_day('women', day): seen[m['id']] = m
        for m in espn_dbl(day): sd[m['id']] = m
        time.sleep(0.4)
    for m in seen.values():
        k = (dt.date.fromisoformat(m['start'][:10]) - d1).days + 1
        if 1 <= k <= last: data['days'].setdefault(str(k), []).append(m)
    data['dbl'] = {}
    for m in sorted(sd.values(), key=lambda m: (m['start'], m['court'], m['id'])):
        k = (dt.date.fromisoformat(m['start'][:10]) - d1).days + 1
        if 1 <= k <= 15: data['dbl'].setdefault(str(k), []).append(m)
    print('doubles', {k: len(v) for k, v in data['dbl'].items()}, sorted({(m['ev'], m['round']) for m in sd.values()}))
    old_ = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if not data['dbl'] and old_.get('dbl'): data['dbl'] = old_['dbl']
    data['ddraw'] = {}
    for ev in ('women', 'men', 'mixed'):
        try: L = ddraw(ev)
        except Exception as e: print('doubles draw failed', ev, e); L = None
        L = L or (old_.get('ddraw') or {}).get(ev)
        if L: data['ddraw'][ev] = L
    old = open(OUT).read() if os.path.exists(OUT) else ''
    try: prev = json.loads(old).get('stats') if old else None
    except Exception: prev = None
    data['stats'] = ao_stats(last, prev)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    same = old and json.loads(old) | {'updated': ''} == data | {'updated': ''}
    if not same:
        open(OUT, 'w').write(body)
    print('draws', {t: len(v) for t, v in data['draws'].items()}, 'results', len(data['results']), 'days', {k: len(v) for k, v in data['days'].items()}, 'changed', not same)

if __name__ == '__main__':
    main()
