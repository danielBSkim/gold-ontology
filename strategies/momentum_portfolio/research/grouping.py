"""Settings searched, and the t-statistic used to judge a group."""
import os; WORK=os.environ.get('MOMENTUM_WORK','data/momentum_portfolio/work')   # broker prices and results stay here, never on GitHub
import sys; from families import *; import itertools
MS='ustec us500 us30 us2000 de40 uk100 stoxx50 jp225 gold silver brent xti btc eth usdjpy eurusd gbpjpy'.split(); FI=['none','with_20d_trend','after_quiet_day','low_vol']
def shp(x): return x.mean()/x.std()*len(x)**.5 if x.std()>0 else 0.
def job(m):
    f=Flat(m,'2018-06-01','2024-01-01'); ND=int(f.day[-1])+1; dd=np.unique(f.day); G={}
    for k in sorted(f.S):
        if famk(k[0]) in JN:
            for fi,w,st,tr in itertools.product(FI,['home','home_first2h'],[.25,.4,.6,1.],[0.,.5]):
                c=dict(sig=k[0],tf=k[1],flip=-1 if famk(k[0]) in FADEB else 1,filt=fi,win=w,stp=st,tgt=0.,trl=tr,hold=300,mx=1); r=run(f,c,ND)
                if r is not None: G.setdefault((famk(k[0]),k[1],fi,w),[]).append((c,r[0][dd],r[1][dd]))
    rows=[]
    for g,v in G.items():
        a=np.mean([x[1] for x in v],axis=0); n=np.mean([x[2].sum() for x in v]); h=len(a)//2
        if n<120: continue
        rows.append((m,*g,len(v),n/len(a),shp(a),min(shp(a[:h]),shp(a[h:]))))
    q=pd.DataFrame(rows,columns='m fam tf filt win nset perday t worse'.split()).sort_values('worse',ascending=False); out=None
    for _,x in q[(q.t>=2.5)&(q.worse>0)].head(5).iterrows():
        v=G[(x.fam,x.tf,x.filt,x.win)]; a15=np.mean([run(f,c,ND,1.5)[0][dd] for c,_,_ in v],axis=0)
        if a15.mean()<=0: continue
        a=np.mean([y[1] for y in v],axis=0); cr=[np.corrcoef(y[1],a)[0,1] if y[1].std()>0 else -1 for y in v]; b=v[int(np.argmax(cr))]; out=dict(x,cfg=b[0],t_rule=shp(b[1]),corr=max(cr)); break
    return m,q.head(3),out,len(rows)
if __name__=='__main__':
    with Pool(4) as p: R=p.map(job,MS,chunksize=1)
    print('groups tried',sum(r[3] for r in R)); S=[]
    for m,q,o,_ in R: print(m,'best group t %.2f worse half %.2f'%(q.t.iloc[0],q.worse.iloc[0]) if len(q) else 'none','| TAKEN' if o else '| no'); S+= [o] if o else []
    pd.to_pickle(S,WORK+'/practical.pkl')
    for o in S: print(o['m'],o['fam'],o['tf'],o['filt'],o['win'],'group t %.2f worse %.2f rule t %.2f trades/day %.2f'%(o['t'],o['worse'],o['t_rule'],o['perday']),{k:o['cfg'][k] for k in('sig','stp','trl')})
