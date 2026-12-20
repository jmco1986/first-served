"""One-off: WTA current coach block, ESPN athlete fields."""
import re, json, urllib.request
H={'User-Agent':'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
g=lambda u:urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25).read().decode('utf-8','replace')
out=[]
for u in ['https://www.wtatennis.com/players/320760/x','https://www.wtatennis.com/players/324166/x']:
    try:
        b=g(u);i=b.find('current-coach');out.append('## '+u);out.append(re.sub(r'\s+',' ',b[i-200:i+1500]))
        i=b.find('profile-bio__info-container');out.append('BIO '+re.sub(r'\s+',' ',re.sub(r'<[^>]+>','|',b[i:i+4000])))
    except Exception as e: out.append('FAIL '+str(e))
try:
    a=json.loads(g('https://sports.core.api.espn.com/v2/sports/tennis/athletes/3126'));out.append('ESPN keys '+json.dumps({k:v for k,v in a.items() if not isinstance(v,(dict,list))})[:1500])
except Exception as e: out.append('ESPN FAIL '+str(e))
open('data/probe.txt','w').write('\n'.join(out))
