import sys, warnings, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
a = pd.read_parquet(sys.argv[1], columns=["item_id","store_id","w","y"]); a["s"] = a.groupby(["item_id","store_id"]).ngroup()
N = a.s.max()+1; Y = np.full((N, 278), np.nan); Y[a.s, a.w] = a.y; Y[:, 266:] = np.nan
keep = (~np.isnan(Y[:, 150:266])).all(1); Y = Y[keep]; N = len(Y); print("series with full history since wk150:", N)
L = 2; H = L+1; z = 1.645; first, last = 242, 265
F = np.full_like(Y, np.nan)
for o in range(154, 266): F[:, o] = Y[:, o-3:o+1].mean(1)           # 4-wk mean made at end of week o
e1 = np.full_like(Y, np.nan); eH = e1.copy()
for o in range(154, 265): e1[:, o] = Y[:, o+1]-F[:, o]
for o in range(154, 266-H): eH[:, o] = Y[:, o+1:o+1+H].sum(1)-H*F[:, o]
zero = (Y[:, 190:242] == 0).mean(1)
def ss(kind, o):
    h1 = e1[:, o-52:o]; hh = eH[:, o-H-51:o-H+1]
    return {"z x sd(1wk) x sqrt(H)": z*h1.std(1)*H**.5, "z x sd(cumulative error)": z*hh.std(1), "empirical 95% quantile": np.quantile(hh, .95, 1)}[kind]
for kind in ("z x sd(1wk) x sqrt(H)", "z x sd(cumulative error)", "empirical 95% quantile"):
    o = first-1; inv = np.ceil(np.maximum(H*F[:, o]+ss(kind, o), 0)); pipe = [np.zeros(N)]*(L+1)
    lost = np.zeros(N); dem = lost.copy(); so = lost.copy(); held = lost.copy(); n = 0
    for w in range(first, last+1):
        inv = inv+pipe[0]; d = Y[:, w]; s = np.minimum(inv, d)
        if w >= first+L: lost += d-s; dem += d; so += d > inv; held += inv-s; n += 1
        inv = inv-s; pipe = pipe[1:]
        pos = inv+sum(pipe); pipe = pipe+[np.ceil(np.maximum(H*F[:, w]+ss(kind, w)-pos, 0))]
    out = lambda m: f"fill {1-lost[m].sum()/dem[m].sum():.3f} wks without stockout {1-so[m].mean()/n:.3f} avg stock/wk demand {held[m].sum()/dem[m].sum():.2f}"
    print(kind, "| all:", out(np.ones(N, bool)));
    for lab, m in (("zero<10%", zero < .1), ("10-50%", (zero >= .1) & (zero < .5)), (">=50%", zero >= .5)): print("   ", lab, m.sum(), out(m))
