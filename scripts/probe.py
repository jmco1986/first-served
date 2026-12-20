"""One-off: Wikipedia infobox ranking fields."""
import json, re, urllib.request, urllib.parse
H={'User-Agent':'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
out=[]
for t in ['Alexander Zverev','Qinwen Zheng','Victoria Mboko']:
    q=urllib.parse.urlencode({'action':'parse','page':t,'prop':'wikitext','section':0,'format':'json','formatversion':2,'redirects':1})
    try:
        b=urllib.request.urlopen(urllib.request.Request('https://en.wikipedia.org/w/api.php?'+q,headers=H),timeout=25).read().decode()
        j=json.loads(b);w=(j.get('parse') or {}).get('wikitext') or ''
        out.append(f'## {t} len {len(w)} err {j.get("error")}')
        out+= [l for l in w.split('\n') if re.search(r'rank|plays|weight|coach|turned',l,re.I)][:20]
    except Exception as e: out.append(f'## {t} FAIL {e}')
open('data/probe.txt','w').write('\n'.join(out))
