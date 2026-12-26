"""Solar output and the IEX day-ahead price, following docs/market_plan.md."""
import json
import numpy as np, pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from . import ART, ROOT, WX
from .data import load_raw, load_target
from .evaluate import block_indices, paired_bootstrap
from .features import DAY, hourly_table

SOLAR, EVE = range(10, 16), range(18, 24)
PRICES = ROOT / "data/prices/dam_hourly.parquet"


def rel(s, first=2):
    """log ratio to the mean of days T-first .. T-first-6 on a complete daily calendar."""
    s = s.asfreq("D"); return np.log(s / s.shift(first).rolling(7, min_periods=5).mean())


def daily(cfg):
    p = pd.read_parquet(PRICES); p["d"], p["h"] = p.ts.dt.normalize(), p.ts.dt.hour
    full = p.groupby("d").mcp_rs_per_mwh.agg(["mean", "size"]); full = full[full["size"] == 24]["mean"]
    m = lambda hs: p[p.h.isin(hs)].groupby("d").mcp_rs_per_mwh.mean().reindex(full.index)
    D = pd.DataFrame({"price_solar": m(SOLAR), "price_evening": m(EVE), "price_day": full}); D["discount"] = D.price_solar / D.price_day
    h = hourly_table(cfg); h["d"] = h.target_ts.dt.normalize()
    x = h[h.target_ts.dt.hour.isin(cfg["daylight_hours"])].groupby("d")
    three = h[h.site.isin(cfg["weather"]["sites_primary"]) & h.target_ts.dt.hour.isin(cfg["daylight_hours"])].groupby("d").dswrf_c.mean()
    D = D.join(pd.DataFrame({"sun": three, "sun8": x.dswrf_c.mean(), "cloud8": x.tcdc.mean(), "temp8": x.t2m_c.mean()}))
    g = load_target(cfg).rename_axis("ts").reset_index(); g["d"] = g.ts.dt.normalize(); g["hh"] = g.ts.dt.hour
    e = g[g.hh.isin(SOLAR) & g.eligible]; n = e.groupby("d").size()
    D["solar"] = e.groupby("d").solar_mw.mean().where(n >= 4)
    r = load_raw(); r = r[r.index.hour.isin(SOLAR)]
    for k in ("demand", "wind"): D[k] = r[f"{k}_mw"].where(r[f"{k}_mw"] > 0).groupby(r.index.normalize()).mean()
    return D.asfreq("D")


def boot_corr(x, y, cfg):
    d = pd.concat([x, y], axis=1).replace([np.inf, -np.inf], np.nan).dropna(); a, b = d.to_numpy().T
    ix = block_indices(len(d), 7, cfg["bootstrap"]["reps"], np.random.default_rng(cfg["seed"]))
    r = [np.corrcoef(a[i], b[i])[0, 1] for i in ix]
    return dict(n_days=len(d), corr=np.corrcoef(a, b)[0, 1], lo=np.quantile(r, .025), hi=np.quantile(r, .975))


def hac_ols(y, X, lags=7):
    X = np.column_stack([np.ones(len(X)), X]); B = np.linalg.pinv(X.T @ X); b = B @ X.T @ y; u = (y - X @ b)[:, None] * X
    S = u.T @ u
    for l in range(1, lags + 1): G = u[l:].T @ u[:-l]; S += (1 - l / (lags + 1)) * (G + G.T)
    return b, np.sqrt(np.diag(B @ S @ B)), 1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()


def run(cfg):
    TB = ART / "tables"; D = daily(cfg); D = D[D.index >= "2024-01-08"]; t0 = pd.Timestamp("2025-01-01"); start = pd.Timestamp("2024-01-16")
    p = pd.read_parquet(PRICES); p = p[p.ts >= start]
    prof = p.groupby([p.ts.dt.year.rename("year"), p.ts.dt.hour.rename("hour")]).mcp_rs_per_mwh.agg(["mean", "median"]).reset_index(); prof.to_csv(TB / "market_profile.csv", index=False)
    R = pd.DataFrame({k: rel(D[k]) for k in ("price_solar", "price_evening", "discount", "sun", "solar", "demand", "wind")}); R = R[R.index >= start]
    out = []
    for per, q in (("2024", R[R.index < t0]), ("2025", R[R.index >= t0]), ("all", R)):
        for y in ("price_solar", "price_evening", "discount"):
            for x in ("sun", "solar"): out.append(dict(period=per, price=y, driver=x, **boot_corr(q[x], q[y], cfg)))
    pd.DataFrame(out).to_csv(TB / "market_association.csv", index=False)
    reg = []
    for y in ("price_solar", "price_evening"):
        z = R[[y, "sun", "demand", "wind"]].replace([np.inf, -np.inf], np.nan).dropna(); X = np.column_stack([z.sun, z.demand, z.wind, z.index.dayofweek >= 5])
        b, se, r2 = hac_ols(z[y].to_numpy(), X.astype(float))
        reg += [dict(price=y, term=t, coef=c, se=s, lo=c - 1.96 * s, hi=c + 1.96 * s, n_days=len(z), r2=r2) for t, c, s in zip(("intercept", "sunlight", "demand", "wind", "weekend"), b, se)]
    pd.DataFrame(reg).to_csv(TB / "market_regression.csv", index=False)
    # part B: prediction with information available before bids close
    P = np.log(D.price_solar); ref = np.log(D.price_solar.shift(1).rolling(7, min_periods=5).mean())
    F = pd.DataFrame({f"p{k}": P.shift(k) - ref for k in (1, 2, 3, 7)}); F["e1"] = np.log(D.price_evening.shift(1)) - ref
    for k in range(6): F[f"dow{k}"] = (F.index.dayofweek == k).astype(float)
    W = pd.DataFrame({"sun": rel(D.sun8), "cloud": D.cloud8 - D.cloud8.shift(2).rolling(7, min_periods=5).mean(), "temp": D.temp8 - D.temp8.shift(2).rolling(7, min_periods=5).mean()})
    A = F.join(W).assign(y=P - ref, ref=ref, actual=D.price_solar).replace([np.inf, -np.inf], np.nan).dropna(); A = A[A.index >= start]
    tr, te = A[A.index < t0], A[A.index >= t0]; sets = {"Past prices": list(F), "Past prices + forecast sunlight": list(F) + list(W)}
    mk = lambda a: make_pipeline(StandardScaler(), Ridge(alpha=a)); pred = {"Last known price": np.exp(te.ref + te.p1), "7-day mean price": np.exp(te.ref)}; al = {}
    for n, c in sets.items():
        def cv(a):
            e = []
            for m in cfg["cv_fold_months"]:
                s = pd.Timestamp(m + "-01"); u, v = tr[tr.index < s - DAY], tr[(tr.index >= s) & (tr.index < s + pd.offsets.MonthBegin(1))]
                e.append(np.abs(np.exp(v.ref + mk(a).fit(u[c], u.y).predict(v[c])) - v.actual))
            return pd.concat(e).mean()
        al[n] = min((3, 10, 30, 100, 300, 1000), key=cv); pred[n] = np.exp(te.ref + mk(al[n]).fit(tr[c], tr.y).predict(te[c]))
    err = {n: (v - te.actual).abs() for n, v in pred.items()}; last = "Past prices + forecast sunlight"; rows = []
    for n, e in err.items():
        r = dict(model=n, n_days=len(te), mae_rs_per_mwh=e.mean(), mean_price=te.actual.mean(), alpha=al.get(n))
        if n != last: z = paired_bootstrap(te.index, e, err[last], 7, cfg["bootstrap"]["reps"], cfg["seed"], .95); r.update(minus_sunlight_model=z["mean_diff_mw"], lo=z["lo"], hi=z["hi"])
        rows.append(r)
    pd.DataFrame(rows).to_csv(TB / "market_prediction.csv", index=False)
    r = pd.read_parquet(WX / "runs.parquet"); a = pd.to_datetime(r.max_last_modified_utc, utc=True).dt.tz_localize(None) + pd.Timedelta(hours=5.5); lead = (a - (pd.to_datetime(r.target_date).dt.tz_localize(None) - DAY)) / pd.Timedelta(hours=1)
    ok = r.complete & r.availability_evidenced
    json.dump(dict(days_checked=int(ok.sum()), weather_ready_by_10_ist=float((lead[ok] <= 10).mean()), weather_ready_by_12_ist=float((lead[ok] <= 12).mean()), median_ready_hour_ist=float(lead[ok].median()), first_day=str(R.index.min().date()), last_day=str(D.price_solar.last_valid_index().date())), open(ART / "market.json", "w"), indent=1)
    Q = R.join(D[["price_solar", "price_evening", "discount"]].add_suffix("_level")).join(D[["sun", "solar"]].add_suffix("_level")); Q.index.name = "date"; Q.reset_index().to_csv(TB / "market_daily.csv", index=False, float_format="%.5f")
