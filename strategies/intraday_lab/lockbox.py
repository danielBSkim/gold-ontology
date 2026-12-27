from lab import *; import pickle
MEM=[('noise','ndx_NY'),('noise','btc_NY'),('orb','btc_NY')]
def j(a):
    (f,s),c=a; mk=M(SESS[s][0],'2018-06-01','2026-12-19',c); L=list(fam(f,S(mk,s)))
    t=pd.concat([b for _,_,b in L],keys=[k for k,_,_ in L]); i,k=t.i.astype(int).to_numpy(),t.j.astype(int).to_numpy(); t['open']=mk.t.to_numpy()[i]; t['close']=mk.t.to_numpy()[k]; t['px']=mk.o[i]; t['D']=mk.D[i]
    return (f+' '+s,c),(pd.concat([d for _,d,_ in L],axis=1,keys=[k for k,_,_ in L]),t)
if __name__=='__main__':
    from multiprocessing import get_context
    with get_context('spawn').Pool(3) as p: R=dict(p.map(j,[(m,c) for m in MEM for c in(1.,1.5)],chunksize=1))
    pickle.dump(R,open('lock.pkl','wb'))
