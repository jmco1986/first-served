"""One-off: can the job reach ATP name audio?"""
import urllib.request
H={'User-Agent':'FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)'}
out=[]
for u in ['https://www.atptour.com/-/media/player-names/alexander-zverev-player-name-2021.mp3','https://www.atptour.com/-/media/player-names/jannik-sinner-player-name-2021.mp3','https://www.atptour.com/-/media/player-names/carlos-alcaraz-player-name-2022.mp3','https://www.atptour.com/en/players/alexander-zverev/z355/overview']:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=25);b=r.read();out.append(f'{u} {r.status} {len(b)} {r.headers.get("Content-Type")}')
    except Exception as e: out.append(f'{u} ERR {e}')
open('data/probe.txt','w').write('\n'.join(out))
