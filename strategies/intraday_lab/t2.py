from lab import *; from multiprocessing import Pool
def job(seed):
    rng=np.random.default_rng(seed); mk=M('ndx',start='2021-01-01'); n=len(mk.c)
    if seed==0:
        r=pd.Series(np.abs(np.log(mk.c/mk.o))).groupby(mk.loc[NY]).mean(); print('top NY minutes',r.nlargest(4).round(6).to_dict())
    v=np.abs(np.r_[0,np.diff(np.log(mk.c))])/40**.5; X=np.cumsum(rng.standard_normal((n,40)).astype('f4')*v[:,None],axis=1,dtype='f8'); e=np.cumsum(X[:,-1]); b0=np.r_[0,e[:-1]]; mk.o=7000*np.exp(b0); mk.c=7000*np.exp(e); mk.h=np.maximum(mk.o,7000*np.exp(b0+X.max(1))); mk.l=np.minimum(mk.o,7000*np.exp(b0+X.min(1))); del X; mk.half=mk.half*0
    dc=pd.Series(mk.c).groupby(mk.day).last(); mk.pc=dc.shift(1).reindex(mk.day).to_numpy(); mk.sig=np.log(dc).diff().rolling(20).std().shift(1).reindex(mk.day).to_numpy(); mk.D=mk.pc*mk.sig
    g=pd.DataFrame(dict(h=mk.h,l=mk.l)).groupby(mk.day).agg(dict(h='max',l='min')).shift(1); mk.ph,mk.pl=g.h.reindex(mk.day).to_numpy(),g.l.reindex(mk.day).to_numpy()
    s=S(mk,'ndx_NY'); o={}
    for k,f in FAM.items():
        R=pd.concat([d for _,d,_ in f(s)],axis=1).mean(axis=1); o[k]=R.mean()/R.std()*len(R)**.5
    return o
if __name__=='__main__':
    with Pool(4) as p: r=pd.DataFrame(p.map(job,range(16),chunksize=1))
    print(pd.DataFrame({'mean_t':r.mean(),'sd_t':r.std()}).round(2).T.to_string())
