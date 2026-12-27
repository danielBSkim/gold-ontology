from report2 import *; import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from pathlib import Path as _P; O=str(_P(__file__).resolve().parents[2]/'results'/'intraday_lab')+'/'; B,OR,AQ,G='#257de0','#f47230','#00b894','#666666'
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#cccccc','xtick.color':G,'ytick.color':G,'grid.color':'#e6e6e6','axes.axisbelow':True})
f,(a,b)=plt.subplots(1,2,figsize=(14,7.6),width_ratios=[1.15,1]); f.subplots_adjust(.05,.08,.98,.80,wspace=.42)
f.text(.02,.97,'The rules did not carry over to new markets',fontsize=17,weight='bold',va='top'); f.text(.02,.915,'Same two strategies, nothing changed, after costs. Shaded: 2025-26, not used for choosing.',color=G,va='top')
for x,c,n in((OLD,B,'Round 1 system (3 parts)'),(P,AQ,'With the S&P 500 added'),(AL,OR,'All 22 new tests together')):
    e=(1+x).cumprod(); a.plot(e.index,e,color=c,lw=2,label=n)
a.set_yscale('log'); a.set_yticks([.25,.5,1,2,4,8]); a.set_yticklabels(['0.25','0.5','1','2','4','8']); a.minorticks_off(); a.grid(axis='y'); a.axvspan(pd.Timestamp('2025-01-01'),P.index[-1],color='#999999',alpha=.15,lw=0); a.legend(frameon=False,loc='upper left'); a.set_title('Account growth from 1, typical day about 1% (log scale)',loc='left',fontsize=12)
NM=dict(us500='S&P 500',us30='Dow',us2000='Russell 2000',de40='DAX',stoxx50='Euro Stoxx 50',f40='CAC 40',uk100='FTSE 100',jp225='Nikkei',hk50='Hang Seng',eth='Ether',xti='US crude')
z=[]
for (s,m,c),(d,t) in A.items():
    if c==1.: q=t[t.day>='2025-01-01']; o=t[t.day<'2024-01-01']; z.append((NM[m]+(', noise area' if s=='noise' else ', opening range'),o.r.mean()*100,q.r.mean()*100))
z=pd.DataFrame(z,columns=['n','o','q']).sort_values('q'); y=np.arange(len(z)); b.barh(y+.2,z.o,.36,color=AQ,label='2018-2023'); b.barh(y-.2,z.q,.36,color=B,label='2025-26'); b.set_yticks(y); b.set_yticklabels(z.n,color='#191919',fontsize=10); b.axvline(0,color=G,lw=1); b.grid(axis='x'); b.legend(frameon=False,loc='lower right'); b.set_title("Average result per trade, % of a normal day's move",loc='left',fontsize=12)
f.savefig(O+'round2.png',dpi=120); print((z.q>0).sum(),len(z),st(OLD['2025':])); print(z.round(2).to_string()); t=table(A); print('gross>0 in design',(t.gross>0).sum())
