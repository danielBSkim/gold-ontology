from lib import *
T=pd.read_pickle('T.pkl')
def f(t):
    h=H[t.market];d=t.direction;R=2*t.n
    w=h[(h.index>t.time.floor('h'))&(h.index<t.exit_time.floor('h'))]
    ps=[p for _,p in t.fills];op=lambda x:sum(d*(x-p) for p in ps)/R
    best=0;worst=1
    pk=t.peak
    for a,b in zip(*( (w.high,w.low) if d==1 else (w.low,w.high))):
        if best>=8: worst=min(worst,op(b)/best)       # low of this hour against best so far
        best=max(best,op(a))
        if best>=pk-1e-6: break
    return worst
B=T[T.r_net>=20];x=B.apply(f,axis=1)
print(len(B),'fell below half after 8R',(x<.5).sum(),'below 2/3',(x<2/3).sum(),'below 1/3',(x<1/3).sum())
