import sys, time, duckdb
raw, db = sys.argv[1], sys.argv[2]
t0 = time.time()
c = duckdb.connect(db)
c.execute("SET memory_limit='6GB'")
q = lambda s: c.execute(s).fetchall()
def show(label, s): print(f"[{time.time()-t0:5.0f}s] {label}:", q(s), flush=True)

c.execute(f"create or replace table cal as select *, row_number() over(order by date) dn from read_csv('{raw}/calendar.csv')")
c.execute(f"create or replace table price as select * from read_csv('{raw}/sell_prices.csv')")
c.execute(f"create or replace table wide as select * from read_csv('{raw}/sales_train_evaluation.csv')")
print([r[0] for r in q("describe cal")])
show("calendar rows/min/max", "select count(*),min(date),max(date) from cal")
show("calendar gaps", "select max(date)-min(date)+1-count(*) from cal")
show("series/products/stores", "select count(*),count(distinct item_id),count(distinct store_id) from wide")
show("by cat", "select cat_id,count(distinct item_id),count(*) from wide group by 1 order by 1")
show("stores with >1 state", "select count(*) from (select store_id from wide group by 1 having count(distinct state_id)>1)")
show("price rows, dup keys, nulls, min, max", "select count(*),count(*)-count(distinct (store_id,item_id,wm_yr_wk)),count(*) filter(sell_price is null),min(sell_price),max(sell_price) from price")
c.execute("create or replace table daily as select item_id,dept_id,store_id,state_id,cast(substr(d,3) as int) dn,units from (unpivot (select * from wide where cat_id='FOODS') on columns('^d_') into name d value units)")
show("daily FOODS rows, units, min, max, null", "select count(*),sum(units),min(units),max(units),count(*) filter(units is null) from daily")
import csv
tot=0
with open(raw+"/sales_train_evaluation.csv") as f:
    r=csv.reader(f); h=next(r); k=h.index("d_1"); ci=h.index("cat_id")
    for row in r:
        if row[ci]=="FOODS": tot+=sum(map(int,row[k:]))
print("raw csv FOODS total:",tot)
show("low prices", "select count(*) filter(sell_price<0.1), count(*) filter(sell_price<0.5) from price where item_id like 'FOODS%'")
show("Christmas units per year", "select cal.date,sum(units) from daily join cal using(dn) where month(cal.date)=12 and day(cal.date)=25 group by 1 order by 1")
show("other very low days", "with t as (select cal.date d,sum(units) u from daily join cal using(dn) group by 1) select d,u from t where u<(select median(u)*0.6 from t) order by d")
# walmart weeks
c.execute("create or replace table wk as select wm_yr_wk, row_number() over(order by wm_yr_wk) w, count(*) ndays, min(date) s, max(date) e, max(dn) maxdn, sum(snap_CA) sca,sum(snap_TX) stx,sum(snap_WI) swi, count(event_name_1) ev from cal group by 1")
show("weeks without 7 days", "select w,wm_yr_wk,ndays,s,e from wk where ndays<>7")
show("weeks 1,241,277", "select w,s,e from wk where w in (1,241,265,277)")
c.execute("""create or replace table weekly as
 select d.item_id,d.dept_id,d.store_id,d.state_id,wk.w,sum(units) y, any_value(p.sell_price) price
 from daily d join cal using(dn) join wk using(wm_yr_wk)
 left join price p on p.store_id=d.store_id and p.item_id=d.item_id and p.wm_yr_wk=cal.wm_yr_wk
 where wk.w<=277 group by all""")
show("weekly rows, no price, sales with no price", "select count(*),count(*) filter(price is null),sum(y) filter(price is null) from weekly")
c.execute("""create or replace table active as select * from (select *, min(w) filter(price is not null) over(partition by item_id,store_id) w0 from weekly) where w>=w0""")
show("active rows, series, zero share, missing price after launch", "select count(*),count(distinct (item_id,store_id)),avg((y=0)::int),count(*) filter(price is null) from active")
show("launch wk quantiles; series with <52 wks by 241; launched after 241", "select quantile_cont(w0,[.25,.5,.75,.9]),count(*) filter(w0>190),count(*) filter(w0>241),max(w0) from (select distinct item_id,store_id,w0 from active)")
# promotions
c.execute("""create or replace table pr as select *, max(price) over(partition by item_id,store_id order by w rows between 13 preceding and 1 preceding) ref from active""")
for th in (0.02, 0.05, 0.10):
    show(f"promo share at {th}", f"select avg((price<=ref*(1-{th}))::int) from pr where ref is not null and w<=241")
show("price changes per series/year", "with a as (select *,lag(price) over(partition by item_id,store_id order by w) lp from active where w<=241) select avg((price<>lp)::int)*52 from a where lp is not null")
c.execute("""create or replace table pr2 as with b as (select *, (price<=ref*0.95) promo, (lag(price) over(partition by item_id,store_id order by w) > price*1.05) newdrop from pr where w<=241) select * from b""")
show("promo runs: count, median len, share >=13 wks", """with r as (select item_id,store_id,w,w-row_number() over(partition by item_id,store_id order by w) g from pr2 where promo)
 ,l as (select item_id,store_id,g,count(*) n from r group by all) select count(*),median(n),avg((n>=12)::int) from l""")
show("median uplift, promo vs regular, series mean ratio", """with s as (select item_id,store_id,avg(y) filter(promo) a,avg(y) filter(not promo) b,count(*) filter(promo) n from pr2 group by all)
 select count(*),median(a/b) from s where n>=4 and b>0.5""")
# zero runs
show("zero runs (train): n, median len, p90, max", """with z as (select item_id,store_id,w,w-row_number() over(partition by item_id,store_id order by w) g from active where y=0 and w<=241)
 ,l as (select item_id,store_id,g,count(*) n from z group by all) select count(*),median(n),quantile_cont(n,.9),max(n) from l""")
show("series inactive: zero for all of last 13 wks before 241", "select count(*) from (select item_id,store_id from active where w between 229 and 241 group by all having sum(y)=0 and count(*)=13)")
show("suspicious zero runs >=3wk in series that sold >=10/wk avg in prior 8", """with a as (select *,avg(y) over(partition by item_id,store_id order by w rows between 8 preceding and 1 preceding) m, sum(y) over(partition by item_id,store_id order by w rows between current row and 2 following) s3 from active where w<=241)
 select count(*),count(distinct (item_id,store_id)) from a where m>=10 and s3=0""")
show("Pareto: share units from top 20% series", "with s as (select sum(y) u from active where w<=241 group by item_id,store_id), r as (select u,percent_rank() over(order by u desc) p from s) select sum(u) filter(p<=.2)/sum(u) from r")
c.execute("copy active to '" + sys.argv[3] + "' (format parquet)")
print("done", round(time.time()-t0))
