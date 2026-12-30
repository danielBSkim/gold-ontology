"""Choose the 18 systems on 2016-2023, then show 2024-2026.
python select_systems.py choose   writes the fixed list
python select_systems.py show     opens the later years for that list"""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import sys; mode=sys.argv[1]
from grouping import *
D=WORK+'/b16/'; INFO=pd.read_pickle(D+'info.pkl'); MS=[m for m in INFO]
def run2(m,f,c,ND,cx=1.):
    r=run(f,c,ND,cx)
    if r is None: return None
    a,n=r[0].copy(),r[1].copy()
    if c['tf']<30: z=(np.datetime64(INFO[m][1])-CAL0).astype(int); a[:z]=0; n[:z]=0
    return a,n
def job2(m):
    f=Flat(m,'2016-01-01','2024-01-01',D); ND=int(f.day[-1])+1; dd=np.unique(f.day); D5=dd>=(np.datetime64(INFO[m][1])-CAL0).astype(int); G={}
    for k in sorted(f.S):
        if famk(k[0]) in JN:
            for fi,w,st,tr in itertools.product(FI,['home','home_first2h'],[.25,.4,.6,1.],[0.,.5]):
                c=dict(sig=k[0],tf=k[1],flip=-1 if famk(k[0]) in FADEB else 1,filt=fi,win=w,stp=st,tgt=0.,trl=tr,hold=300,mx=1); r=run2(m,f,c,ND)
                if r is not None: d=dd if k[1]>=30 else dd[D5]; G.setdefault((famk(k[0]),k[1],fi,w),[]).append((c,r[0][d],r[1][d],d))
    rows=[]
    for g,v in G.items():
        a=np.mean([x[1] for x in v],axis=0); n=np.mean([x[2].sum() for x in v]); h=len(a)//2
        if n<120 or len(a)<600: continue
        rows.append((m,*g,len(v),n/len(a),shp(a),min(shp(a[:h]),shp(a[h:]))))
    if not rows: return m,0,0,[]
    q=pd.DataFrame(rows,columns='m fam tf filt win nset perday t worse'.split()).sort_values('worse',ascending=False); out=[]; K=[]
    for _,x in q[(q.t>=2)&(q.worse>0)].iterrows():
        if len(out)==2: break
        if x.fam in [o['fam'] for o in out]: continue
        v=G[(x.fam,x.tf,x.filt,x.win)]; a15=np.mean([run2(m,f,c,ND,1.5)[0][v[0][3]] for c,*_ in v],axis=0)
        if a15.mean()<=0: continue
        a=np.mean([y[1] for y in v],axis=0); s=pd.Series(a,v[0][3])
        if any(s.corr(k)>.5 for k in K): continue
        cr=[np.corrcoef(y[1],a)[0,1] if y[1].std()>0 else -1 for y in v]; b=v[int(np.argmax(cr))]; K.append(s); out.append(dict(x,cfg=b[0],t_rule=shp(b[1])))
    return m,len(rows),(q.t>=2).sum(),out
def full(o):
    m=o['m']; f=Flat(m,'2016-01-01','2027-01-01',D); ND=int(f.day[-1])+1; dd=np.unique(f.day); ix=pd.DatetimeIndex(CAL0+dd); r=run2(m,f,o['cfg'],ND); r15=run2(m,f,o['cfg'],ND,1.5)
    return pd.Series(r[0][dd],ix),pd.Series(r[1][dd],ix),pd.Series(r15[0][dd],ix),pd.Series(f.s.sig,f.s.days)
if __name__=='__main__':
    if mode=='choose':
        with Pool(4) as p: R=p.map(job2,MS,chunksize=1)
        S=[o for r in R for o in r[3]]; print('groups',sum(r[1] for r in R)); print({r[0]:int(r[2]) for r in R}); pd.to_pickle(S,WORK+'/prac2.pkl')
        for o in S: print(o['m'],o['fam'],o['tf'],o['filt'],o['win'],'group t %.2f worse %.2f rule t %.2f trades/day %.2f'%(o['t'],o['worse'],o['t_rule'],o['perday']),{k:o['cfg'][k] for k in('sig','stp','trl')})
    else:
        S=pd.read_pickle(WORK+'/prac2.pkl')
        with Pool(4) as p: Y=p.map(full,S,chunksize=1)
        pd.to_pickle((S,Y),WORK+'/prac2_full.pkl')
        for o,(y,n,y15,_) in zip(S,Y):
            z=y['2024':]; w=y[n>0]; print(o['m'],o['fam'],o['tf'],'| to 2023 t %.2f | 2024-26 t %.2f x1.5 t %.2f | all: PF %.2f trades %d'%(shp(y[:'2023']),shp(z),shp(y15['2024':]),w[w>0].sum()/-w[w<0].sum(),n.sum()),{int(a):round(b,1) for a,b in y.groupby(y.index.year).sum().items()})
