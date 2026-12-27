from lib import *
import sys,os,matplotlib.dates as md
import matplotlib.patheffects as pe
ST=[pe.withStroke(linewidth=3,foreground='white')]
from matplotlib.ticker import FuncFormatter,MaxNLocator
T=pd.read_pickle('T.pkl')
D={1:'long (buy)',-1:'short (sell)'}
def hr(h): return f'{h*60:.0f} minutes' if h<1 else (f'{h:.0f} hours' if h<72 else f'{h/24:.1f} days')
def trade(i,out,title,notes=(),price=True,small=False):
    t=T.loc[i]; m=t.market; h=H[m]; d=t.direction; R=2*t.n
    w,lv,pk=path(t)
    a=h.index.get_loc(w.index[0]); b=h.index.get_loc(w.index[-1]); n=b-a+1
    pre=57; post=max(6,int(n*.12)); s=h.iloc[a-pre:b+1+post]
    x0=a-pre; X=np.arange(len(s))
    f=(lambda p:p) if price else (lambda p:(np.asarray(p)-t.entry)/R)
    fig,ax=plt.subplots(figsize=(11,5.9),dpi=130)
    o,hi,lo,c=(np.asarray(f(s[k].to_numpy())) for k in('open','high','low','close'))
    up=c>=o; wd=min(.7,.7)
    ax.vlines(X,lo,hi,color='#9a9a9a',lw=.9 if n<150 else .6,zorder=2)
    ax.bar(X,np.maximum(abs(c-o),1e-9),bottom=np.minimum(o,c),width=wd,color=np.where(up,'#ffffff','#9a9a9a'),edgecolor='#9a9a9a',lw=.8 if n<150 else .4,zorder=3)
    e=pre
    lev=f(h.eh.iloc[a] if d==1 else h.el.iloc[a])
    ax.plot([e-55-.5,e+.5],[lev]*2,color=CH,lw=2,zorder=4)
    ax.annotate('55-hour high' if d==1 else '55-hour low',(e-55,lev),xytext=(0,6 if d==1 else -6),textcoords='offset points',color=CH,va='bottom' if d==1 else 'top',fontsize=11,path_effects=ST)
    sx=np.arange(e,e+len(lv)+1)-.5; sy=[f(v) for _,v in lv]
    ax.step(sx,sy+[sy[-1]],where='post',color=LOSE,lw=1.8,zorder=4)
    runs=[];g0=0
    for g in range(1,len(sy)+1):
        if g==len(sy) or abs(sy[g]-sy[g0])>1e-9: runs.append((g-g0,g0)); g0=g
    k0=max(runs)[1]
    if len(lv)<=2: ax.annotate('stop',(sx[k0],sy[k0]),xytext=(-6,-9 if d==1 else 9),textcoords='offset points',color=LOSE,ha='right',va='center',fontsize=11,path_effects=ST,zorder=9)
    else: ax.annotate('stop',(sx[k0]+.2,sy[k0]),xytext=(0,-7 if d==1 else 7),textcoords='offset points',color=LOSE,va='top' if d==1 else 'bottom',fontsize=11,path_effects=ST)
    span=max(hi.max(),max(sy))-min(lo.min(),min(sy))
    ps=[p for _,p in t.fills]; merged=len(ps)>1 and abs(ps[-1]-ps[0])/(1 if price else R)/span<.075
    if merged:
        xs=[h.index.searchsorted(pd.Timestamp(ts),side='right')-1-x0 for ts,_ in t.fills]
        ax.scatter(xs,[f(p) for p in ps],s=70,color=WIN,edgecolor='white',lw=1,zorder=6)
        ax.annotate(f'units 1 to {len(ps)}',(np.mean(xs),f(ps[-1])),xytext=(-8,10 if d==1 else -10),textcoords='offset points',ha='right',va='bottom' if d==1 else 'top',color=WIN,weight='bold',zorder=7)
    for q,(ts,p) in enumerate([] if merged else t.fills,1):
        ts=pd.Timestamp(ts); xx=h.index.searchsorted(ts,side='right')-1-x0+(ts.minute/60-.5)*.7
        ax.scatter([xx],[f(p)],s=150,color=WIN,edgecolor='white',lw=1.3,zorder=6)
        ax.annotate(str(q),(xx,f(p)),color='white',ha='center',va='center',fontsize=9,weight='bold',zorder=7)
    xe=b-x0; ax.scatter([xe],[f(t.exit)],s=130,marker='X',color=INK,edgecolor='white',lw=1.2,zorder=8)
    ax.annotate(f'exit {t.r_net:+.1f}R'.replace('-','−'),(xe,f(t.exit)),xytext=(4,-13 if d==1 else 13),textcoords='offset points',weight='bold',va='top' if d==1 else 'bottom',zorder=9,path_effects=ST)
    ax.set_xlim(-1,len(s)+max(3,len(s)*.07)); ax.margins(y=.08)
    tk=[j for j in range(len(s)) if j>0 and s.index[j].date()!=s.index[j-1].date()]
    st=max(1,int(np.ceil(len(tk)/9))); tk=tk[::st]
    ax.set_xticks(tk,[f'{s.index[j]:%a} {s.index[j].day} {s.index[j]:%b}' for j in tk])
    if price: ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:,.2f}' if m=='brent' else f'{v:,.0f}')); ax.set_ylabel('Price in dollars')
    else: ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:+.0f}R'.replace('-','−') if abs(v)>1e-6 else '0')); ax.set_ylabel('Move from the first entry, in R'); ax.yaxis.set_major_locator(MaxNLocator(8,integer=True))
    ax.grid(axis='y',color=GRID,lw=.8); ax.set_axisbelow(True)
    for k in('top','right'): ax.spines[k].set_visible(False)
    fig.suptitle(title,x=.012,y=.985,ha='left',fontsize=15,weight='bold').set_in_layout(False)
    fig.text(.012,.905,f"{NAME[m]}, {D[d]}, opened {t.time:%H:%M} on {t.time.day} {t.time:%b %Y}, held {hr(t.hours)}, {t.units} unit{'s' if t.units>1 else ''}",color=INK2,fontsize=11.5)
    fig.tight_layout(rect=(0,0,1,.9)); fig.savefig(out); plt.close(fig)
def yearmap(m,y,out,price=True):
    h=H[m]; x=T[(T.market==m)&(T.time.dt.year==y)]
    fig,axs=plt.subplots(4,1,figsize=(13,15),dpi=120)
    for q,ax in enumerate(axs):
        a=pd.Timestamp(y,3*q+1,1); b=a+pd.DateOffset(months=3)
        k=x[(x.time>=a)&(x.time<b)]; e=max(b,k.exit_time.max()) if len(k) else b
        s=h[(h.index>=a)&(h.index<b)]
        ax.plot(s.index,s.close,color='#b5b5b5',lw=1,zorder=1)
        for won,col in((False,LOSE),(True,WIN)):
            z=k[(k.r_net>0)==won]
            ax.add_collection(LineCollection([[(md.date2num(r.time),r.entry),(md.date2num(r.exit_time),r.exit)] for r in z.itertuples()],colors=col,lw=2.6 if won else 1.5,zorder=3 if won else 2))
            for d,mk in((1,'^'),(-1,'v')):
                u=z[z.direction==d]; ax.scatter(u.time,u.entry,marker=mk,s=34 if won else 22,color=col,edgecolor='white',lw=.4,zorder=5 if won else 4)
        for r in k.nlargest(3,'r_net').itertuples():
            if r.r_net>5: ax.annotate(f'+{r.r_net:.0f}R',(r.exit_time,r.exit),xytext=(5,8 if r.direction==1 else -8),textcoords='offset points',color=WIN,weight='bold',fontsize=11,va='bottom' if r.direction==1 else 'top',zorder=6,path_effects=ST)
        ax.set_xlim(a,max(b,a+pd.Timedelta(days=92))); ax.margins(y=.12)
        ax.xaxis.set_major_locator(md.WeekdayLocator(byweekday=0,interval=2)); ax.xaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{md.num2date(v).day} {md.num2date(v):%b}'))
        ax.grid(axis='y',color=GRID,lw=.8); ax.set_axisbelow(True)
        for c in('top','right'): ax.spines[c].set_visible(False)
        if price: ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:,.0f}'))
        else: ax.set_yticks([])
        W=(k.r_net>0).sum()
        ax.set_title(f"{['January to March','April to June','July to September','October to December'][q]}: {len(k)} trades, {W} won, {round(k.r_net.sum()):+d}R".replace('-','−').replace('+0R','0R'),loc='left',fontsize=12.5,weight='bold')
    fig.suptitle(f"{NAME[m]} {y}: {len(x)} trades, {(x.r_net>0).sum()} won, {x.r_net.sum():+.0f}R after costs".replace('-','−'),x=.012,y=.992,ha='left',fontsize=17,weight='bold').set_in_layout(False)
    fig.text(.012,.957,'Each line joins an entry to its exit. ▲ buy, ▼ sell.',color=INK2,fontsize=12.5)
    fig.text(.40,.957,'Blue: won',color=WIN,fontsize=12.5,weight='bold'); fig.text(.49,.957,'Orange: lost',color=LOSE,fontsize=12.5,weight='bold'); fig.text(.60,.957,'Grey: price' if price else 'Grey: price (scale left out)',color=INK2,fontsize=12.5)
    fig.tight_layout(rect=(0,0,1,.95),h_pad=1.4); fig.savefig(out); plt.close(fig)
def clean(ax):
    for k in('top','right'): ax.spines[k].set_visible(False)
    ax.grid(axis='y',color=GRID,lw=.8); ax.set_axisbelow(True)
def growth(out):
    fig,ax=plt.subplots(figsize=(11,5.4),dpi=130)
    C={'gold':WIN,'btc':'#f47230','brent':'#00a586'}
    for m in NAME:
        z=T[T.market==m].sort_values('exit_time'); ax.plot(z.exit_time,z.r_net.cumsum(),color=C[m],lw=2)
        v=z.r_net.sum(); ax.annotate(f'{NAME[m]} {v:+.0f}R'.replace('-','−'),(z.exit_time.iloc[-1],v),xytext=(8,{'gold':7,'btc':-7}.get(m,0)),textcoords='offset points',va='center',weight='bold')
    ax.axhline(0,color='#999999',lw=1); clean(ax); ax.set_xlim(pd.Timestamp('2023-01-01'),pd.Timestamp('2027-05-20'))
    ax.set_xticks([pd.Timestamp(y,1,1) for y in range(2023,2028)],[f'Jan {y}' for y in range(2023,2028)])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:+.0f}R'.replace('-','−') if v else '0'))
    fig.suptitle('Gold made most of the profit; Brent lost money',x=.012,y=.985,ha='left',fontsize=15,weight='bold').set_in_layout(False)
    fig.text(.012,.905,'Running total of closed trades after costs, in R',color=INK2); fig.tight_layout(rect=(0,0,1,.9)); fig.savefig(out); plt.close(fig)
def hist(out):
    fig,ax=plt.subplots(figsize=(11,5.2),dpi=130)
    r=T.r_net; lab=['worse\nthan −3','−3 to −2','−2 to −1','−1 to 0','0 to 5','5 to 10','10 to 20','20 to 30','over 30']
    c=pd.cut(r,[-99,-3,-2,-1,0,5,10,20,30,99]); n=c.value_counts(sort=False).to_numpy(); s=r.groupby(c,observed=False).sum().to_numpy()
    b=ax.bar(lab,n,color=[LOSE]*4+[WIN]*5,width=.8)
    for i,(k,v) in enumerate(zip(n,s)): ax.annotate(f'{k:,} trades\n'+f'{v:+,.0f}R'.replace('-','−'),(i,k),xytext=(0,5),textcoords='offset points',ha='center',fontsize=10.5)
    clean(ax); ax.set_yticks([]); ax.grid(False); ax.spines['left'].set_visible(False); ax.margins(y=.16); ax.set_xlabel('Result of one trade after costs, in R')
    fig.suptitle('Four in five trades lose a little; a few big ones pay for them',x=.012,y=.985,ha='left',fontsize=15,weight='bold').set_in_layout(False)
    fig.text(.012,.905,'Number of trades by result, and what each group added up to',color=INK2); fig.tight_layout(rect=(0,0,1,.9)); fig.savefig(out); plt.close(fig)
EX=[(879,'trade-01-anatomy','A normal win: +7.7R'),(119,'trade-02-one-unit-loss','The false start: −1.0R'),(991,'trade-03-four-unit-loss','Full position, then a reversal: −2.6R'),
 (3,'trade-04-gave-it-back','A big open profit that slipped away: −0.3R'),(1804,'trade-05-worst-loss','The worst loss, a weekend gap: −9.6R'),
 (1748,'trade-06-best-gold','Gold’s best trade: +44.4R'),(18,'trade-07-best-bitcoin','Bitcoin’s best trade: +39.2R'),(1741,'trade-08-best-brent','Brent’s best trade: +56.5R')]
if __name__=='__main__':
    for price,o in((True,'doc'),(False,'git')):
        os.makedirs(o,exist_ok=True)
        for i,n,ti in EX: trade(i,f'{o}/{n}.png',ti,price=price)
        for m in NAME:
            for y in range(2023,2027): yearmap(m,y,f'{o}/{m}-{y}.png',price)
        growth(f'{o}/results-growth.png'); hist(f'{o}/results-spread.png')
