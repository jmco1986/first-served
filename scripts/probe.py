"""One-off: WTA player page bio facts."""
import re, urllib.request
H={'User-Agent':'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
out=[]
for u in ['https://www.wtatennis.com/players/320760/elena-rybakina','https://www.wtatennis.com/players/331006/victoria-mboko']:
    try:
        b=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25).read().decode('utf-8','replace')
        out.append('## '+u+' len '+str(len(b)))
        for k in ['oach','urned','Turned','Plays','Height','Weight','Birthplace','Born']:
            for m in list(re.finditer(k,b))[:3]: out.append(k+' :: '+re.sub(r'\s+',' ',b[max(0,m.start()-300):m.start()+300]))
    except Exception as e: out.append('FAIL '+u+' '+str(e))
open('data/probe.txt','w').write('\n'.join(out))
