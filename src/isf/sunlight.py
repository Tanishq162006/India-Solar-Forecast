"""The sunlight -> energy chain, analysed after the 2025 scores were seen. Descriptive; changes no frozen model."""
import json
import numpy as np, pandas as pd
from . import ART, WX
from .data import load_target
from .evaluate import block_indices
from .features import DAY, corrected, hourly_table, weather_features
from .models import fit, predict_mw
from .pipeline import columns, dataset, make


def oracle_hourly(hourly, sat):
    """GFS table with its sunlight replaced by the satellite estimate of the same hours (impossible in practice)."""
    s = sat.set_index(["site", "target_ts"]).sun_satellite
    o = hourly.copy()
    for c, sh in (("dswrf_prev", -1), ("dswrf_c", 0), ("dswrf_next", 1)):
        o[c] = s.reindex(pd.MultiIndex.from_arrays([o.site, o.target_ts + pd.Timedelta(hours=sh)])).to_numpy()
    return o


def run(cfg):
    TB, fr = ART / "tables", json.load(open(ART / "freeze.json"))
    H, sat = pd.read_parquet(WX / "hourly.parquet"), pd.read_parquet(WX / "satellite.parquet")
    W3 = list(cfg["weather"]["sites_primary"]); dl = cfg["daylight_hours"]; t0 = pd.Timestamp(cfg["splits"]["test"][0])
    raw = sat
    if corrected(cfg):                                       # satellite hours averaged the same way as the forecast
        s2 = sat.sort_values(["site", "target_ts"]); sat = s2.assign(sun_satellite=(s2.sun_satellite + s2.groupby("site").sun_satellite.shift(-1)) / 2)
    M = hourly_table(cfg, H); M = M[M.site.isin(W3)].merge(sat[["target_ts", "site", "sun_satellite"]], on=["target_ts", "site"], how="left", validate="1:1")
    M["target_date"], M["hour"] = M.target_ts.dt.normalize(), M.target_ts.dt.hour
    hr = M.groupby("target_ts").agg(target_date=("target_date", "first"), hour=("hour", "first"), sun_forecast=("dswrf_c", "mean"), sun_satellite=("sun_satellite", "mean"))
    hr = hr.join(M.pivot(index="target_ts", columns="site", values="dswrf_c").add_prefix("sun_")).reset_index()
    hr[hr.target_date >= t0].to_csv(TB / "sunlight_hourly.csv", index=False, float_format="%.2f")
    # forecast skill against the satellite estimate
    out = []
    for site, g in [*M.groupby("site"), ("mean of 3", hr.rename(columns={"sun_forecast": "dswrf_c"}))]:
        s = g.set_index("target_ts").sort_index()
        full = sat[sat.site.isin(W3 if site == "mean of 3" else [site])].groupby("target_ts").sun_satellite.mean()
        s["pers"] = full.reindex(s.index - 2 * DAY).to_numpy()
        s = s[s.hour.isin(dl) & s.pers.notna() & s.sun_satellite.notna()]
        for per, x in (("development", s[s.index < t0]), ("test", s[s.index >= t0])):
            for m, c in (("GFS forecast", "dswrf_c"), ("persistence (2 days earlier)", "pers")):
                e = x[c] - x.sun_satellite
                out.append(dict(site=site, period=per, method=m, n=len(x), mae=e.abs().mean(), bias=e.mean(), rmse=np.sqrt((e**2).mean()), corr=x[c].corr(x.sun_satellite), mean_obs=x.sun_satellite.mean()))
    pd.DataFrame(out).to_csv(TB / "sunlight_skill.csv", index=False)
    # departures from the last week, which is what the models use: does the forecast know a day will be duller?
    q = hr[hr.hour.isin(dl)].groupby("target_date")[["sun_forecast", "sun_satellite"]].mean()
    allday = sat[sat.site.isin(W3) & sat.target_ts.dt.hour.isin(dl)].groupby(sat.target_ts.dt.normalize()).sun_satellite.mean().reindex(q.index.union(q.index - 8 * DAY))
    wk = lambda v: v.shift(2).rolling(7, min_periods=7).mean()
    act = (allday - wk(allday)).reindex(q.index)
    an = pd.DataFrame({"act": act, "GFS forecast": q.sun_forecast - wk(q.sun_forecast), "persistence": (allday.shift(2) - wk(allday)).reindex(q.index)}).dropna()
    pd.DataFrame([dict(period=per, method=m, n_days=len(x), corr=x[m].corr(x.act), mae_wm2=(x[m] - x.act).abs().mean()) for per, x in (("development", an[an.index < t0]), ("test", an[an.index >= t0])) for m in ("GFS forecast", "persistence")]).to_csv(TB / "sunlight_anomaly.csv", index=False)
    # daily link between sunlight and generation, both relative to the recent past
    F = dataset(cfg); d = F[F.daylight & F.eligible]
    # like-for-like: actual over the last week's mean at the same hours, so missing hours do not distort the day
    ref = d.x_mean7 * d.scale
    day = d.assign(ref=ref).groupby("target_date").agg(gen_mw=("y", "mean"), ref=("ref", "mean"), n=("y", "size"))
    day["gen_rel"] = day.gen_mw / day.ref
    s = hr[hr.hour.isin(dl)].groupby("target_date")[["sun_forecast", "sun_satellite"]].mean()
    s["sun_rel"] = s.sun_forecast / s.sun_forecast.shift(2).rolling(7, min_periods=4).mean()
    D = s.join(day[day.n >= 10], how="inner").reset_index()
    D["period"] = np.where(D.target_date >= t0, "test", "development")
    D[["target_date", "period", "sun_forecast", "sun_satellite", "gen_mw", "gen_rel", "sun_rel"]].to_csv(TB / "sunlight_daily.csv", index=False, float_format="%.4f")
    link = []
    for per, x in D.dropna(subset=["sun_rel", "gen_rel"]).groupby("period"):
        a, b = x.sun_rel.to_numpy(), x.gen_rel.to_numpy()
        ix = block_indices(len(x), 7, cfg["bootstrap"]["reps"], np.random.default_rng(cfg["seed"]))
        r = np.array([np.corrcoef(a[i], b[i])[0, 1] for i in ix])
        link.append(dict(period=per, n_days=len(x), corr=np.corrcoef(a, b)[0, 1], slope=np.polyfit(a, b, 1)[0], lo=np.quantile(r, .025), hi=np.quantile(r, .975)))
    pd.DataFrame(link).to_csv(TB / "sunlight_link.csv", index=False)
    # error ladder with an oracle sunlight step; settings are the frozen ones
    O = F.drop(columns=[c for c in F if c.startswith("w3_")]).merge(weather_features(cfg, W3, "w3_", oracle_hourly(H, raw)), on="target_ts", how="left", validate="1:1")
    P = pd.read_parquet(ART / "test_predictions.parquet"); t = P[P.eligible & P.daylight & P.has_weather]
    mae = lambda c: (t[c] - t.y_raw).abs().mean()
    lad = [dict(step="baseline", label="Simple rule", model_family=f, mae=mae("p__" + fr["baseline"]), n=len(t), note="scaled persistence") for f in ("ridge", "hgb")]
    cut = pd.Timestamp(cfg["splits"]["calib"][0]) - DAY
    tr = O[O.eligible & O.hour.isin(cfg["model_hours"]) & O.has_weather & (O.target_date < cut)]
    te = O[O.target_ts.isin(t.target_ts)]
    for f in ("ridge", "hgb"):
        lad.append(dict(step="lags", label="Past output only", model_family=f, mae=mae(f"p__{f}_lag"), n=len(t), note=""))
        lad.append(dict(step="lags_forecast_sun", label="Plus forecast sunlight", model_family=f, mae=mae(f"p__{f}_wx"), n=len(t), note="NOAA GFS sunlight, cloud, temperature"))
        pr = np.maximum(predict_mw(fit(make(f, fr["params"][f"{f}_wx"], cfg), tr, columns(O)["wx"]), te), 0)
        lad.append(dict(step="lags_perfect_sun", label="Perfect sunlight (impossible in practice)", model_family=f, mae=np.abs(pr - te.y).mean(), n=len(te), note="satellite sunlight for the target day itself"))
    pd.DataFrame(lad).to_csv(TB / "sunlight_ladder.csv", index=False)
