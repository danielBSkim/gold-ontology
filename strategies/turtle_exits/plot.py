import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
D=[('Current exit',581,434),('Stall: tighten after\n24 hours without a new best',474,457),('Keep half of the\nbest profit from 8R',455,287),('Break-even stop',380,485),('Sell half at 8R',376,254),('Closer stop (3 ATR)',371,455)]
fig,ax=plt.subplots(figsize=(11,5.2),dpi=130);y=range(len(D))[::-1]
ax.barh(list(y),[d[1] for d in D],color=['#257de0']+['#b5b5b5']*5,height=.62)
for i,d in zip(y,D): ax.annotate(f'+{d[1]}R',(d[1],i),xytext=(7,0),textcoords='offset points',va='center',weight='bold',fontsize=12)
ax.set_yticks(list(y),[d[0] for d in D],fontsize=11.5);ax.set_xticks([]);ax.set_xlim(0,650)
for k in('top','right','bottom'):ax.spines[k].set_visible(False)
ax.spines['left'].set_color('#bbbbbb');ax.tick_params(length=0)
fig.suptitle('Every way of locking in profit sooner made less overall',x=.012,y=.98,ha='left',fontsize=15,weight='bold').set_in_layout(False)
fig.text(.012,.895,'Total after costs, 24-hour Turtle on gold, Bitcoin and Brent, trades opened 2023 to 2026',color='#666666',fontsize=11.5)
fig.tight_layout(rect=(0,0,1,.89));fig.savefig('results/test6_turtle/exit_ideas/exit-ideas-compared.png')
