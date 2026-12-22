"""Challenger, WTA 125 and Australian ITF results from CoreTennis tournament pages, for the players we track.
CoreTennis's robots.txt allows these pages (Crawl-delay: 2); we wait 3 seconds between requests and send our real name.
Writes data/ct.json: {"events": {tid: {...}}, "matches": [...]} and only adds events it hasn't fully read yet."""
import json, re, os, sys, time, html, urllib.request, urllib.parse, datetime as dt, unicodedata
H = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)', 'Accept': 'text/html'}
B = 'https://www.coretennis.net/majic/pageServer/'
OUT = 'data/ct.json'
SINCE = os.environ.get('CT_SINCE', '2026-05-25')
def get(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40) as r: return r.read().decode('utf-8', 'replace')
        except Exception as e:
            if i == 2: raise
            time.sleep(10)
        finally: time.sleep(3)
def norm(s): return re.sub(r'[^a-z]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
NAMES = json.load(open('data/names.json'))
D = json.load(open(OUT)) if os.path.exists(OUT) else {'events': {}, 'matches': []}
if D.get('v') != 2:  # v2 keeps every match, not just the ones our name list recognised: re-read each draw once
    for e in D['events'].values(): e['final'] = False; e['keep_info'] = True
    D['matches'] = []; D['v'] = 2
LV = lambda t: 'CH' if re.search(r'Challenger', t) else '125' if re.search(r'WTA 125|WTA125', t) else 'ITF' if re.search(r'\b[WM]\d{2,3}\b', t) else None
def search(**k):
    q = urllib.parse.urlencode({'search': 1, 'ktn': '', 'ddfked': int(SINCE[8:]), 'dmfked': int(SINCE[5:7]) - 1, 'dyfked': int(SINCE[:4]), **k})
    s = get(B + '0p0100000b/en/Search-Tournaments.html?' + q)
    for row in re.findall(r'<tr onmouseover.*?</tr>', s, re.S):
        c = [html.unescape(re.sub(r'<[^>]+>', '', x)).replace('\xa0', ' ').strip() for x in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
        t = re.search(r'tid/(\d+)/', row)
        if t and len(c) >= 6: yield dict(tid=t.group(1), name=c[1], tier=c[2], d=c[3], city=c[4], cc=c[5].strip('[]'))
CC = 'ITA ESP FRA GER USA CHN ARG BRA CHI COL PER BOL ECU MEX AUS JPN KOR IND THA TUR POR CZE SVK POL AUT SUI NED BEL GBR CAN ROU BUL SRB CRO BIH SLO HUN FIN SWE DEN NOR KAZ UZB TPE HKG PHI INA VIE URU PAR DOM GUA ESA TUN EGY MAR CIV RSA NZL ISR GRE CYP LTU LAT EST IRL MON LUX UAE QAT KSA BAH GEO ARM AZE MDA UKR MKD MNE ALB JAM PUR CRC PAN VEN'.split()
today = dt.date.today().isoformat()
T0 = time.time()
found = {}
cache = D.get('found') or {}
if cache.get('day') and (dt.date.fromisoformat(today) - dt.date.fromisoformat(cache['day'])).days < 7: found = cache['ev']
for cc in ([] if found else CC):
    for org, kw in (('101', 'Challenger'), ('201', '')):
        try:
            for e in search(korg=org, kcntry=cc, ktn=kw):
                if SINCE <= e['d'] <= today and LV(e['tier']): found[e['tid']] = e
        except Exception as ex: print('search fail', cc, org, ex)
D['found'] = {'day': today, 'ev': found}
if not found or not cache.get('itf'):
    seen = []
    for cc, kw in [('AUS', '')] + [(c, k) for c in CC for k in ('W100', 'W75')]:
        try:
            for e in search(kcntry=cc, ktn=kw):
                seen.append(e['tier'])
                if SINCE <= e['d'] <= today and LV(e['tier']) == 'ITF' and not re.search(r'\bJ\d|Junior|Boys|Girls', e['tier']): found[e['tid']] = e
        except Exception as ex: print('search fail ITF', cc, kw, ex)
    print('ITF tiers seen', sorted(set(seen))[:40], flush=True)
    D['found'] = {'day': today, 'ev': found, 'itf': 1}
D['found'] = {'day': today, 'ev': found}
print('events found', len(found), flush=True)
def parse_rounds(s):
    labs = re.findall(r'rel="(tcontent\d+)">([^<]+)<', s)
    RN = {'Finals': 'F', 'Semi-Finals': 'SF', 'Quarter-Finals': 'QF'}
    n = len(labs); out = []
    for k, (tc, lab) in enumerate(labs):
        i = s.find('id="%s"' % tc)
        if i < 0: continue
        j = s.find('<div id="tcontent', i + 10)
        body = s[i:j if j > 0 else len(s)]
        P = re.findall(r'<td class="player[^"]*">(.*?)</td>', body, re.S)
        W = re.findall(r'<td class="winner[^"]*">(.*?)</td>', body, re.S)
        R = re.findall(r'<td class="res[^"]*">(.*?)</td>', body, re.S)
        nm = lambda x: (lambda a: (a.group(2).strip() + ' ' + a.group(1).strip()) if a else None)(re.search(r'<b>([^<]+)</b>,\s*([^<]+)</a>', x))
        rd = RN.get(lab.strip()) or ('R%d' % (k + 1) if n <= 7 else lab.strip())
        if n - k > 3: rd = 'R%d' % (k + 1 - max(0, n - 7))
        for j in range(min(len(W), len(P) // 2)):
            a, b, w = nm(P[2 * j]), nm(P[2 * j + 1]), nm(W[j])
            sc = html.unescape(re.sub(r'<[^>]+>', '', R[j] if j < len(R) else '')).replace('\xa0', ' ').strip()
            if not a or not b or not w or 'bye' in (a + b).lower(): continue
            out.append(dict(rd=rd, w=w, l=b if w == a else a, sc=sc))
    return out
done = 0
for tid, e in sorted(found.items(), key=lambda x: x[1]['d']):
    old = D['events'].get(tid)
    if old and old.get('final') and old.get('n') and old.get('sf'): continue
    try:
        if old and old.get('final') and old.get('n'):  # only the surface was missing
            info = get(B + f'0t0100000d/en/tid/{tid}/Tournament-Info.html')
            sm = re.search(r'<b>Surface</b></td>\s*<td[^>]*>([^<]+)<', info); old['sf'] = html.unescape(sm.group(1)).strip() if sm else 'Hard'
            for m in D['matches']:
                if m['tid'] == tid: m['sf'] = old['sf']
            done += 1
            if done % 20 == 0: json.dump(D, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
            if time.time() - T0 > float(os.environ.get('CT_BUDGET', 2400)): print('time budget reached; the next run carries on'); break
            continue
        if old and old.get('keep_info') and old.get('sf'): sf, end = old['sf'], old.get('end', e['d'])
        else:
            info = get(B + f'0t0100000d/en/tid/{tid}/Tournament-Info.html')
            sm = re.search(r'<b>Surface</b></td>\s*<td[^>]*>([^<]+)<', info); sf = html.unescape(sm.group(1)).strip() if sm else ''
            dm = re.search(r'(\d{4}-\d\d-\d\d)\s*/\s*(\d{4}-\d\d-\d\d)', info); end = dm.group(2) if dm else e['d']
        ms = parse_rounds(get(B + f'0r0100000c/en/tid/{tid}/Tournament-Rounds.html'))
    except Exception as ex: print('event fail', tid, e['name'], ex); continue
    D['matches'] = [m for m in D['matches'] if m['tid'] != tid]
    keep = 0
    for m in ms:
        cw, cl = NAMES.get(norm(m['w'])), NAMES.get(norm(m['l']))
        D['matches'].append(dict(tid=tid, d=e['d'], t=e['name'], lv=LV(e['tier']), tier=e['tier'], sf=sf, rd=m['rd'], w=cw or m['w'], l=cl or m['l'], sc=m['sc']))
        keep += 1
    D['events'][tid] = dict(name=e['name'], tier=e['tier'], d=e['d'], end=end, sf=sf, n=len(ms), final=end < today and any(m['rd'] == 'F' for m in ms))
    done += 1
    print(e['d'], e['tier'], e['name'], sf, len(ms), 'kept', keep, flush=True)
    if done % 10 == 0: json.dump(D, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    if time.time() - T0 > float(os.environ.get('CT_BUDGET', 2400)): print('time budget reached; the next run carries on'); break
json.dump(D, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
print('read', done, 'events; matches kept', len(D['matches']))
