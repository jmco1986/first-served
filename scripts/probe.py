"""One-off: can the data job read ATP name recordings?"""
import urllib.request
H={'User-Agent':'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
out=[]
for u in ['https://www.atptour.com/-/media/player-names/jannik-sinner-pronunciation.mp3','https://www.atptour.com/-/media/player-names/alexander-zverev-player-name-2021.mp3','https://www.atptour.com/-/media/player-names/carlos-alcaraz-pronunciation.mp3']:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25);b=r.read();out.append(f'OK {len(b)} {r.headers.get("content-type")} {u}')
    except Exception as e: out.append(f'FAIL {e} {u}')
open('data/probe.txt','w').write('\n'.join(out))
