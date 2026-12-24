# Match by match runs: every Slam and every title, for every player in the app. -> first-served/data/runs.json
import json,re,warnings;warnings.filterwarnings('ignore')
from collections import defaultdict
from data import load,AL
import espn as E
s=open('/home/claude/proto/index.html').read()
P=json.JSONDecoder().raw_decode(s[re.search(r'const P0?=\[|PL=\[',s).end()-1:])[0]
CTL=json.load(open('/home/claude/proto/ctlist.inj'))
RD={'R128':'R1','R64':'R2','R32':'R3','R16':'R4','QF':'QF','SF':'SF','F':'F','RR':'RR','BR':'Bronze'}
SL={'australian open':'AO','roland garros':'RG','french open':'RG','wimbledon':'W','us open':'USO'}
AKA={'atp finals':['tour finals','masters cup','nitto','finals'],'wta finals':['finals','championships'],'queen s club':['queen','london'],'rosmalen':['hertogenbosch'],'canada':['toronto','montreal','national bank'],'toronto':['canada','montreal','national bank'],'montreal':['canada','toronto','national bank'],'wimbledon':['wimbledon'],'cincinnati':['cincinnati','western'],'roland garros':['roland','french']}
def key(x): return re.sub(r'\s+',' ',re.sub(r'[^a-z ]',' ',__import__('unicodedata').normalize('NFKD',x).encode('ascii','ignore').decode().lower())).strip()
out={};fixed=[];miss=[];tot=hit=0
for t,g in (('atp','men'),('wta','women')):
    d=load(t,y0=2003,espn=True);d=d[(d.tier=='main')|d.tourney_level.isin(['C','G'])]
    by=defaultdict(list);nm={}
    for r in d[['tourney_id','tourney_name','tourney_level','date','round','winner_id','loser_id','winner_name','loser_name','score','loser_seed','winner_seed','ro','tier'] if 'loser_seed' in d else ['tourney_id','tourney_name','tourney_level','date','round','winner_id','loser_id','winner_name','loser_name','score','ro','tier']].itertuples(index=False):
        nm[E.norm(r.winner_name)]=r.winner_id;nm[E.norm(r.loser_name)]=r.loser_id
        by[r.winner_id].append((r,1));by[r.loser_id].append((r,0))
    TR=defaultdict(set)
    for a,b in zip(d.tourney_id,d['round']): TR[a].add(str(b))
    PRE=['R128','R64','R32','R16']
    TR={k:{r:f'R{i+1}' for i,r in enumerate([x for x in PRE if x in v])} for k,v in TR.items()}
    for p in P:
        if p['tour']!=g: continue
        n=E.norm(p['name']);i=nm.get(AL.get(n,n))
        if i is None and '-' in p['name']: i=nm.get(E.norm(p['name'].rsplit('-',1)[0]))
        if i is None: continue
        T=defaultdict(list)
        for r,w in by[i]: T[(r.tourney_id,key(r.tourney_name),(r.date.year+(1 if r.date.month==12 and r.date.day>25 else 0)))].append((r,w))
        o={}
        def rows(L,slam):
            seen=set();L=sorted(L,key=lambda x:(x[0].ro,x[0].date));R=[]
            n_main=[x for x in L if not re.match('Q[1-4]$',str(x[0].round))]
            order=['F','SF','QF','R16','R32','R64','R128']
            rs=[x[0].round for x in n_main if x[0].round in order];first=max((order.index(x) for x in rs),default=0)
            for r,w in L:
                rd=str(r.round);k=(rd,r.loser_name if w else r.winner_name)
                if k in seen: continue
                seen.add(k)
                if re.match('Q[1-4]$',rd): lab=rd
                elif rd in('QF','SF','F','RR','BR','Bronze'): lab=RD.get(rd,rd)
                elif slam: lab=RD.get(rd,rd)
                else: lab=TR.get(r.tourney_id,{}).get(rd,rd)
                R.append([lab,r.loser_name if w else r.winner_name,w,re.sub(r'\s*RET.*',' ret.',str(r.score))])
            return R
        for (tid,tn,y),L in T.items():
            if tn in SL and any(x[0].tourney_level=='G' for x in L):
                k=f'{y}|{SL[tn]}';R=rows(L,1)
                if k not in o or len(R)>len(o[k]): o[k]=R
        wonF=defaultdict(list)
        for (tid,tn,y),L in T.items():
            if all(x[1] for x in L if x[0].round!='RR') and len(L)>2 or any(x[0].round=='F' and x[1] for x in L): wonF[y].append((tn,L))
        for e in CTL.get(p['name'],[]):
            y,ev=int(e[0]),e[1];tot+=1;k0=key(ev)
            if k0 in SL and f'{y}|{SL[k0]}' in o: hit+=1;continue
            c=[x for x in wonF[y]]
            def sc(tn):
                a=[w for w in k0.split() if len(w)>2];al=AKA.get(k0,[])
                return sum(w in tn for w in a)*2+sum(w in tn for w in al)
            c.sort(key=lambda x:-sc(x[0]))
            if not(c and sc(c[0][0])>0):
                c=sorted([x for x in wonF[y+1] if min(z[0].date for z in x[1]).month==12],key=lambda x:-sc(x[0]))
                if c and sc(c[0][0])>0: y+=1;e[0]=y;fixed.append((p['name'],ev,y))
            if c and sc(c[0][0])>0:
                R=rows(c[0][1],0)
                if R[-1][0]!='F': R.append(['F','',1,'w/o'])
                o[f'{y}|{ev}']=R;hit+=1
            else: miss.append((p['name'],y,ev,[x[0] for x in c]))
        if o: out[p['name']]=o
json.dump(out,open('/home/claude/first-served/data/runs.json','w'),separators=(',',':'),ensure_ascii=False)
import os;print(len(out),'players',os.path.getsize('/home/claude/first-served/data/runs.json')//1024,'KB; titles',hit,'of',tot)
for m in miss[:40]: print(m)
print('year fixed',fixed)
for n in CTL: CTL[n].sort(key=lambda e:-int(e[0]))
json.dump(CTL,open('/home/claude/proto/ctlist.inj','w'),separators=(',',':'),ensure_ascii=False)
print(len(out['Iga Swiatek']));print(out['Novak Djokovic'].get('2014|ATP Finals'),out['Iga Swiatek'].get('2023|WTA Finals'))
