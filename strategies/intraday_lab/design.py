from lab import *; import pickle,time
if __name__=='__main__':
    t=time.time(); R=everything('2018-06-01','2024-01-01'); pickle.dump(R,open('design.pkl','wb')); print(time.time()-t)
    T=lambda x:x.mean()/x.std()*len(x)**.5 if x.std()>0 else 0
    rows=[]
    for k,(d,tr) in R[1.].items():
        x=d.mean(axis=1); h=len(x)//2; x5=R[1.5][k][0].mean(axis=1); g=(tr.r+tr.cost)
        rows.append((*k,len(tr)/d.shape[1]/len(d),(tr.r>0).mean(),g.mean(),tr.r.mean(),T(x),T(x[:h]),T(x[h:]),T(x5),x.mean()/x.std()*252**.5))
    z=pd.DataFrame(rows,columns='fam sess per_day win gross net t t1 t2 t_cost15 sharpe'.split()); z.to_csv('design.csv',index=False)
    print(len(z),'trials; expected best t from luck ~2.7'); print(z.sort_values('t',ascending=False).head(28).round(3).to_string())
    print(z.pivot(index='fam',columns='sess',values='t').round(1).to_string())
