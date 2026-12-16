import sys,numpy as np,pandas as pd,warnings
warnings.filterwarnings("ignore")
a=pd.read_parquet(sys.argv[1],columns=["item_id","dept_id","store_id","w","y","price"]);a=a[a.w<=241]
a["s"]=a.groupby(["item_id","store_id"]).ngroup();N=a.s.max()+1
P=np.full((N,242),np.nan);Y=P.copy();P[a.s,a.w]=a.price;Y[a.s,a.w]=a.y
for mx in (4,8):
  ev=0;ratio=[];ser=set();wk=0
  for i in range(N):
    p=P[i];ok=np.where(~np.isnan(p))[0]
    if len(ok)<20: continue
    ch=[w for w in ok[1:] if p[w]!=p[w-1]]
    for j,w in enumerate(ch[:-1]):
      r=p[w-1]; e=ch[j+1]
      if p[w]<=.95*r and e-w<=mx and p[e]>=.98*r:
        ev+=1;ser.add(i);wk+=e-w
        b=Y[i,max(1,w-4):w].mean()
        if b>=1: ratio.append(Y[i,w:e].mean()/b)
  print("temporary cuts <=",mx,"wks: events",ev,"series",len(ser),"share of series-weeks",round(wk/(~np.isnan(P)).sum(),4),"median uplift",round(np.median(ratio),2),"n",len(ratio))
low=a[a.price<.5].groupby("s").size();print("series with price<0.50:",len(low))
r=a.groupby("s").price.agg(["min","median"]);print("series with a price below 20% of own median:",int((r["min"]<.2*r["median"]).sum()))
