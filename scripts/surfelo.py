# Clay / grass / hard Elo for every player from our own match history, put on Tennis Abstract's scale.
import json,re,warnings,numpy as np
warnings.filterwarnings('ignore')
from collections import defaultdict
from data import load,AL
import espn as E
from engine import kf,exp
SF={'Hard':'h','Clay':'c','Grass':'g'}
def run(tour):
    d=load(tour,y0=2010,espn=True);R=defaultdict(lambda:{'a':1500.,'h':1500.,'c':1500.,'g':1500.,'na':0,'nh':0,'nc':0,'ng':0,'last':None});nm={}
    for r in d[['winner_id','loser_id','winner_name','loser_name','surface','date','tourney_level']].itertuples(index=False):
        w,l=R[r.winner_id],R[r.loser_id];nm[E.norm(r.winner_name)]=r.winner_id;nm[E.norm(r.loser_name)]=r.loser_id;w['last']=l['last']=r.date
        k=SF.get(r.surface)
        for q in ('a',k) if k else ('a',):
            e=exp(w[q],l[q]);w[q]+=kf(w['n'+q])*(1-e);l[q]-=kf(l['n'+q])*(1-e);w['n'+q]+=1;l['n'+q]+=1
    return R,nm
if __name__=='__main__':
    s=open('/home/claude/proto/index.html').read()
    P=json.JSONDecoder().raw_decode(s[re.search(r'const P0?=\[|PL=\[',s).end()-1:])[0]
    J=json.load(open('/home/claude/first-served/data/elo.json'));out={}
    for t,g in (('atp','men'),('wta','women')):
        R,nm=run(t);X={k:[] for k in 'hcg'}
        got={}
        for p in P:
            if p['tour']!=g: continue
            n=E.norm(p['name']);n=AL.get(n,n);i=nm.get(n)
            if i is None and '-' in p['name']: i=nm.get(E.norm(p['name'].rsplit('-',1)[0]))
            if i is not None: got[p['name']]=R[i]
        for k in 'hcg':
            xs=[(0.5*r['a']+0.5*r[k],J[n][k]) for n,r in got.items() if n in J and J[n].get(k) and J[n].get('src')=='list' and r['n'+k]>=5]
            x,y=np.array(xs).T;b,a=np.polyfit(x,y,1);res=y-(a+b*x);print(t,k,'n',len(xs),'slope %.2f'%b,'corr %.3f'%np.corrcoef(x,y)[0,1],'typical miss %.0f'%np.median(abs(res)))
            pg=[(a+b*(0.5*r['a']+0.5*r[k])-J[n][k]) for n,r in got.items() if n in J and J[n].get(k) and J[n].get('src')!='list']
            if pg: print('   page players: median diff %.0f, typical miss %.0f, n %d'%(np.median(pg),np.median(np.abs(pg)),len(pg)))
            for n,r in got.items(): out.setdefault(n,{})[k]=(round(float(a+b*(0.5*r['a']+0.5*r[k])),1),r['n'+k])
        print('not found',[p['name'] for p in P if p['tour']==g and p['name'] not in got and (p.get('entry_rank') is not None or p.get('ev'))])
    json.dump(out,open('surfelo.json','w'))
    for n in ('Irina-Camelia Begu-Crivoi','Yafan Wang','Thiago Seyboth Wild','Elena Micic','Laura Samson'): print(n,out.get(n),J.get(n))
