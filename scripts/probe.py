"""One-off: ESPN athlete bio fields."""
import json, urllib.request, urllib.parse
H={'User-Agent':'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
def g(u):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25).read().decode()
    except Exception as e: return 'ERR '+str(e)
out=[]
for n in ['Victoria Mboko','Elena Rybakina']:
    b=g('https://site.web.api.espn.com/apis/search/v2?'+urllib.parse.urlencode({'query':n,'limit':3,'type':'player'}));out.append('SEARCH '+n+' :: '+b[:1500])
    try:
        j=json.loads(b);ids=[]
        def walk(x):
            if isinstance(x,dict):
                if x.get('type')=='player' or 'uid' in x: ids.append((x.get('id'),x.get('uid'),x.get('link',{}) if isinstance(x.get('link'),dict) else x.get('link'),x.get('displayName')))
                for v in x.values(): walk(v)
            elif isinstance(x,list):
                for v in x: walk(v)
        walk(j);out.append('IDS '+json.dumps(ids[:6]))
    except Exception as e: out.append('parse '+str(e))
for lg in ['wta','atp']:
    out.append(lg+' core list :: '+g(f'https://sports.core.api.espn.com/v2/sports/tennis/leagues/{lg}/athletes?limit=3')[:600])
open('data/probe.txt','w').write('\n'.join(out))
