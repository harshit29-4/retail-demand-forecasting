import sys, time, warnings, numpy as np, pandas as pd, lightgbm as lgb, ctypes
warnings.filterwarnings("ignore")
t0 = time.time()
def log(*a): print(f"[{time.time()-t0:5.0f}s]", *a, flush=True)
a = pd.read_parquet(sys.argv[1], columns=["item_id","dept_id","store_id","w","y","price"])
a["s"] = a.groupby(["item_id","store_id"], sort=True).ngroup()
N, W = a.s.max()+1, 277
Y = np.full((N, W+1), np.nan, np.float32); P = Y.copy()
Y[a.s, a.w] = a.y; P[a.s, a.w] = a.price
m = a.drop_duplicates("s").sort_values("s")
dept = m.dept_id.astype("category").cat.codes.values; store = m.store_id.astype("category").cat.codes.values
item = m.item_id.astype("category").cat.codes.values
launch = np.array([np.argmax(~np.isnan(r)) for r in Y])
Y[:, 266:] = np.nan  # test weeks are hidden on purpose
log("matrix", Y.shape)
VAL = [241,245,249,253,257,261]
def nm(x, f=np.nanmean): return f(x, axis=1)
def feats(o, h):
    """features known at end of week o, for target week o+h"""
    t = o+h; c = [launch*0+((t-1) % 52), t-launch, dept, store, item]
    L = lambda k: Y[:, o+1-k] if o+1-k >= 1 else np.full(N, np.nan, np.float32)
    c += [L(k) for k in (1,2,3,4,8,13)]
    c.append(Y[:, t-52] if t-52 >= 1 else np.full(N, np.nan, np.float32))
    for r in (4,13,26):
        x = Y[:, max(1,o+1-r):o+1]; c += [nm(x), nm(x, np.nanstd), nm(np.where(np.isnan(x), np.nan, x == 0))]
    ref = np.nanmax(P[:, max(1,o-12):o+1], axis=1)
    c += [P[:, t], ref, P[:, t]/ref]
    return np.column_stack(c).astype(np.float32)
def score(F, T):
    k = ~np.isnan(T) & ~np.isnan(F); f, y = F[k], T[k]
    return dict(wape=abs(f-y).sum()/y.sum(), bias=(f-y).sum()/y.sum(), rmse=((f-y)**2).mean()**.5, mae=abs(f-y).mean(), n=int(k.sum()))
def croston(o, kind, al=.1, be=.1):
    z = np.full(N, np.nan); p = z.copy(); q = np.ones(N); pr = np.full(N, np.nan)
    for w in range(1, o+1):
        y = Y[:, w]; ok = ~np.isnan(y); pos = ok & (y > 0); new = pos & np.isnan(z)
        pr = np.where(ok & np.isnan(pr), pos, np.where(ok, pr+be*(pos-pr), pr))
        upd = pos & ~new
        p = np.where(new, q, np.where(upd, p+al*(q-p), p)); z = np.where(new, y, np.where(upd, z+al*(y-z), z))
        q = np.where(pos, 1, np.where(ok, q+1, q))
    r = {"croston": z/p, "sba": (1-al/2)*z/p, "tsb": pr*z}[kind]
    return np.where(np.isnan(r), 0, r)
def hold(x): return np.repeat(np.asarray(x, np.float32)[:, None], 4, 1)
T = np.concatenate([Y[:, o+1:o+5] for o in VAL]); R = {}
seen = lambda f: np.concatenate([np.where(np.isnan(x), 0, x) for x in map(f, VAL)])
R["zero"] = seen(lambda o: hold(np.zeros(N)))
R["last week"] = seen(lambda o: hold(Y[:, o]))
R["4-wk mean"] = seen(lambda o: hold(nm(Y[:, o-3:o+1])))
R["13-wk mean"] = seen(lambda o: hold(nm(Y[:, o-12:o+1])))
R["same week last year"] = seen(lambda o: np.where(np.isnan(Y[:, o-51:o-47]), hold(nm(Y[:, o-3:o+1])), Y[:, o-51:o-47]))
R["series mean"] = seen(lambda o: hold(nm(Y[:, 1:o+1])))
for k in ("croston","sba","tsb"): R[k] = seen(lambda o: hold(croston(o, k)))
for k, f in R.items(): log(k, {a: round(float(b), 4) for a, b in score(f, T).items()})
base = dict(learning_rate=.05, num_leaves=127, min_data_in_leaf=100, feature_fraction=.8, bagging_fraction=.8, bagging_freq=1, seed=42, verbose=-1, num_threads=0)
def fit(obj, o, h, rows=None, rounds=400, **kw):
    orig = list(range(52, o-h+1))
    X = np.concatenate([feats(q, h) for q in orig]); y = np.concatenate([Y[:, q+h] for q in orig]); k = ~np.isnan(y)
    d = lgb.Dataset(X[k], y[k], categorical_feature=[2,3,4], free_raw_data=True)
    return lgb.train({**base, "objective": obj, **kw}, d, rounds), int(k.sum())
objs = {"lgb tweedie": ("tweedie", dict(tweedie_variance_power=1.2)), "lgb L1 (median)": ("regression_l1", {})}
for name, (obj, kw) in objs.items():
    out = []
    for o in (VAL if name == "lgb tweedie" else VAL[:2]):
        cols = []
        for h in (1,2,3,4):
            s = time.time(); g, n = fit(obj, o, h, **kw); cols.append(np.maximum(g.predict(feats(o, h)), 0))
            if o == VAL[0]: log(name, "h", h, "rows", n, "fit+features sec", round(time.time()-s, 1))
        out.append(np.column_stack(cols))
    F = np.concatenate(out); TT = T[:len(F)]
    log(name, {a: round(float(b), 4) for a, b in score(F, TT).items()})
    if name != "lgb tweedie":
        for k in ("13-wk mean","tsb"): log("  same windows", k, {a: round(float(b), 4) for a, b in score(R[k][:len(F)], TT).items()})
        log("  same windows lgb tweedie", {a: round(float(b), 4) for a, b in score(FT[:len(F)], TT).items()})
    else:
        FT = F
        for i, o in enumerate(VAL):
            s = slice(i*N, (i+1)*N); log("  origin", o, "lgb", round(float(score(F[s], T[s])["wape"]), 4), "13wk", round(float(score(R["13-wk mean"][s], T[s])["wape"]), 4), "bias lgb", round(float(score(F[s], T[s])["bias"]), 4))
        for h in range(4): log("  horizon", h+1, "lgb", round(float(score(F[:, h], T[:, h])["wape"]), 4), "13wk", round(float(score(R["13-wk mean"][:, h], T[:, h])["wape"]), 4))
        z = np.nanmean(np.where(np.isnan(Y[:, 190:242]), np.nan, Y[:, 190:242] == 0), axis=1); z = np.tile(z, 6)
        for lab, q in (("zero share <10%", z < .1), ("10-50%", (z >= .1) & (z < .5)), (">=50%", z >= .5)):
            log("  ", lab, "share of units", round(float(np.nansum(T[q])/np.nansum(T)), 3), {k: round(float(score(v[q], T[q])["wape"]), 4) for k, v in (("lgb", F), ("13wk", R["13-wk mean"]), ("sba", R["sba"]), ("tsb", R["tsb"]), ("zero", R["zero"]))})
        np.save(sys.argv[2], F)
class M(ctypes.Structure): _fields_ = [("cb", ctypes.c_ulong), ("pf", ctypes.c_ulong)] + [(x, ctypes.c_size_t) for x in "peak ws a b c d e pk".split()]
mm = M(); mm.cb = ctypes.sizeof(M); k32 = ctypes.windll.kernel32; k32.GetCurrentProcess.restype = ctypes.c_void_p
k32.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(mm), mm.cb); log("peak memory GB", round(mm.peak/1e9, 2))
