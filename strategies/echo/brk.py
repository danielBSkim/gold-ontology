import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from mm import *
k=sys.argv[1]; b,days,I=inputs('work/design.pkl',k,'2021-04-01' if k=='btc' else '2018-09-01')
C,O,H,L,sp,ex,v,go,fp=[I[q] for q in('C','O','H','L','sp','ex','v','go','fairp')]
yr=b.index.year.to_numpy()
for K in (3.,5.,7.,10.):
    a=np.maximum(fp+K*v,C+sp); q=np.minimum(fp-K*v,C)
    n=len(C); i=np.arange(n-70); i=i[go[i]&~np.isnan(H[i+1])]
    up=H[i+1]+sp[i]>=a[i]; dn=L[i+1]<=q[i]; amb=up&dn
    res={}
    for h in (1,2,5,15,60):
        x=O[i+1+h]; pu=x-np.maximum(a[i],O[i+1]+sp[i]); pdn=np.minimum(q[i],O[i+1])-x-sp[i]
        g=np.concatenate([pu[up&~amb],pdn[dn&~amb]]); w=np.concatenate([v[i][up&~amb],v[i][dn&~amb]]); c=np.concatenate([ex[i][up&~amb],ex[i][dn&~amb]]); y=np.concatenate([yr[i][up&~amb],yr[i][dn&~amb]])
        ok=~np.isnan(g); r=pd.Series(g[ok]); z=r-c[ok]
        res[h]=f'{r.mean():+.2f}/{z.mean():+.2f} (sd-units {np.mean(g[ok]/w[ok]):+.2f}; yrs {z.groupby(y[ok]).mean().round(1).tolist()})'
    print(k,'K',K,'n/day %.1f amb %.0f%% v %.2f'%((up^dn).sum()/days,100*amb.sum()/max(1,(up|dn).sum()),np.mean(w)),'gross/net bps after min:',res)
