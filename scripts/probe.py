"""One-off look at where United Cup 2027 sits in the feeds the data job already reads. Same honest user agent."""
import json, urllib.request, urllib.parse, time, re
UA = {'User-Agent': 'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
def g(u, raw=False):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30) as r: b = r.read(); return b.decode() if raw else json.loads(b)
    except Exception as e: print('FAIL', u, str(e)[:100])
E = 'https://site.api.espn.com/apis/site/v2/sports/tennis/%s/scoreboard?dates=%s'
for t in ('atp', 'wta'):
    for d in ('20270101', '20270102'):
        j = g(E % (t, d)) or {}
        for e in j.get('events', []):
            print('ESPN', t, d, e.get('name'), [(x['grouping'].get('displayName'), len(x['competitions'])) for x in e.get('groupings', [])], len(e.get('competitions') or []))
        time.sleep(.5)
T = (g('https://api.wtatennis.com/tennis/tournaments/?page=0&pageSize=50&from=2026-12-27&to=2027-01-16') or {}).get('content', [])
for t in T: print('WTA', t['tournamentGroup']['id'], t.get('title'), t['startDate'], t.get('status'))
j = g('https://api.wtatennis.com/tennis/tournaments/2084/2027/matches') or {}
M = j.get('matches') or []; print('UC', list(j), len(M)); print('  ONE', json.dumps(M[:1])[:1500])
W = 'https://en.wikipedia.org/w/api.php?action=parse&page=%s&prop=wikitext&format=json&redirects=1'
w = g(W % urllib.parse.quote('2027 United Cup')) or {}
x = ((w.get('parse') or {}).get('wikitext') or {}).get('*', ''); print('WIKI', len(x))
i = x.find('TeamBracket'); k = re.search(r'\n==+ *Group', x); print(x[(k.start() if k else 0):][:5000])
