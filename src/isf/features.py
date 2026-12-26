"""As-of features. For target day T (issue 18:00 IST on T-1) the newest usable day is T-2."""
import numpy as np, pandas as pd
from . import WX

DAY = pd.Timedelta(days=1)


class LeakageError(AssertionError):
    pass


def issue_time(target_date, cfg):
    return pd.Timestamp(target_date) - DAY + pd.Timedelta(hours=cfg["issue_hour_ist"])


def latest_usable_day(target_date, cfg):
    """Last *complete* local day whose readings are all at least the reporting lag old at issue."""
    cutoff = issue_time(target_date, cfg) - pd.Timedelta(hours=cfg["reporting_lag_hours"])
    return cutoff.normalize() - DAY  # day d is complete once d+1 00:00 <= cutoff


def assert_asof(source_ts, issue_ts, lag_hours):
    late = pd.Series(source_ts).reset_index(drop=True) > pd.Series(issue_ts).reset_index(drop=True) - pd.Timedelta(hours=lag_hours)
    if late.any():
        raise LeakageError(f"{int(late.sum())} rows use observations newer than issue minus {lag_hours} h")


def cos_zenith(ts_ist, lat, lon):
    """Deterministic solar geometry at IST instants; no atmosphere, no observations."""
    t = pd.DatetimeIndex(ts_ist) - pd.Timedelta(hours=5.5)
    g = 2 * np.pi * (t.dayofyear.to_numpy() - 1 + (t.hour.to_numpy() - 12) / 24) / 365
    eot = 229.18 * (0.000075 + 0.001868*np.cos(g) - 0.032077*np.sin(g) - 0.014615*np.cos(2*g) - 0.040849*np.sin(2*g))
    dec = 0.006918 - 0.399912*np.cos(g) + 0.070257*np.sin(g) - 0.006758*np.cos(2*g) + 0.000907*np.sin(2*g) - 0.002697*np.cos(3*g) + 0.00148*np.sin(3*g)
    ha = np.radians((t.hour * 60 + t.minute + eot + 4 * lon) / 4 - 180)
    p = np.radians(lat)
    return np.sin(p) * np.sin(dec) + np.cos(p) * np.cos(dec) * np.cos(np.asarray(ha))


def _day_matrix(tgt):
    """dates x hours of cleaned history: implausible -> NaN, negatives -> 0."""
    v = tgt.solar_mw.where(~tgt.implausible).clip(lower=0)
    return pd.DataFrame({"v": v.to_numpy(), "d": tgt.index.normalize(), "h": tgt.index.hour}).pivot(index="d", columns="h", values="v")


def day_level(day, ref, min_hours=7):
    """Daylight level of one day relative to `ref` (hourly means), over the hours that day actually has.
    Comparing the same hours stops a half-missing day from looking dark or bright. NaN if too few hours."""
    ok = day.notna() & ref.notna()
    return day[ok].mean() / ref[ok].mean() if ok.sum() >= min_hours else np.nan


def build_lag_features(tgt, cfg, first=None, last=None):
    Y = _day_matrix(tgt)
    dl, fc = cfg["daylight_hours"], cfg["features"]
    sites = cfg["weather"]["sites_primary"].values()
    mid = pd.Timedelta(minutes=30 if corrected(cfg) else 0)     # solar position at the middle of the hour
    dates = pd.date_range(first or Y.index[0] + 15 * DAY, last or Y.index[-1])
    out = []
    for T in dates:
        end = latest_usable_day(T, cfg)
        k0 = (T - end).days
        H = Y.loc[:end]                      # everything after `end` is invisible below this line
        w = {n: H.iloc[-n:] for n in (3, 7, 14)}
        lvl = {n: w[n][dl].mean().mean() for n in w}
        S = lvl[fc["scale_days"]]
        med7 = w[7].median()
        today = H.iloc[-1]
        ref = w[7][dl].mean()
        rel = w[7][dl].apply(day_level, axis=1, ref=ref)      # equals daily mean / S when no hour is missing
        f = pd.DataFrame({"hour": range(24)})
        f.insert(0, "target_ts", T + pd.to_timedelta(f.hour, unit="h"))
        f["target_date"], f["issue_ts"], f["scale"] = T, issue_time(T, cfg), S
        f["latest_obs_ts"] = end + pd.Timedelta(hours=23)
        f["med7"] = med7.to_numpy()
        f["b_persistence"] = today.fillna(med7).to_numpy()
        f["b_median7"] = med7.to_numpy()
        f["b_scaled_persistence"] = med7.to_numpy() * (rel.iloc[-1] if np.isfinite(rel.iloc[-1]) else 1.0)   # no usable day: 7-day median
        for q in cfg["quantiles"]:
            f[f"night_q{q}"] = w[14].quantile(cfg["quantiles"][q]).to_numpy()
        for k in fc["lag_days"]:
            assert k >= k0
            f[f"x_lag{k}"] = Y.loc[T - k * DAY].to_numpy() / S if T - k * DAY in H.index else np.nan
        for n in fc["roll_days"]:
            f[f"x_mean{n}"] = w[n].mean().to_numpy() / S
        f["x_med7"] = med7.to_numpy() / S
        f["x_min7"], f["x_max7"] = w[7].min().to_numpy() / S, w[7].max().to_numpy() / S
        f["x_day_last"], f["x_day_prev"] = rel.iloc[-1], rel.iloc[-2]
        f["x_level_3_14"], f["x_level_sd7"] = lvl[3] / lvl[14], rel.std()
        doy = 2 * np.pi * T.dayofyear / 365.25
        f["c_doy_sin"], f["c_doy_cos"] = np.sin(doy), np.cos(doy)      # computed, not modelled: see docs/decisions.md
        f["x_hour_sin"], f["x_hour_cos"] = np.sin(2*np.pi*f.hour/24), np.cos(2*np.pi*f.hour/24)
        f["x_cosz"] = np.mean([np.maximum(cos_zenith(f.target_ts + mid, *s), 0) for s in sites], axis=0)
        out.append(f)
    F = pd.concat(out, ignore_index=True)
    assert_asof(F.latest_obs_ts, F.issue_ts, cfg["reporting_lag_hours"])
    return F


def corrected(cfg): return cfg["weather"]["target_window"] == "hour_beginning"


def hourly_table(cfg, hourly=None):
    """Forecast fields per label and site. The stored table is centred on each label; if labels mark the start of
    the hour, each value becomes the mean of label h and h+1 (sunlight bins either side, or values at h:00 and h+1:00)."""
    h = hourly if hourly is not None else pd.read_parquet(WX / "hourly.parquet")
    if not corrected(cfg): return h
    v = ["dswrf_c", "dswrf_prev", "dswrf_next", "tcdc", "t2m_c"]
    h = h.sort_values(["site", "target_ts"]).reset_index(drop=True)
    n = h[["site", "target_ts", *v]].assign(target_ts=h.target_ts - pd.Timedelta(hours=1))
    m = h[["site", "target_ts"]].merge(n, on=["site", "target_ts"], how="left", validate="1:1")     # row of label h+1
    out = h.copy()
    m["dswrf_c"] = m.dswrf_c.fillna(h.dswrf_next)                       # last label of the day: its own next bin
    for c in v: out[c] = (h[c] + m[c].fillna(h[c])) / 2
    return out


def weather_features(cfg, sites, prefix, hourly=None):
    """Forecast fields for the target hour plus their departure from the same-lead forecasts issued
    for days T-2..T-8 (all runs already published), which removes slow GFS bias and seasonality."""
    h = hourly_table(cfg, hourly)
    h = h[h.site.isin(sites)]
    out = {}
    for v in ("dswrf_c", "tcdc", "t2m_c"):
        p = h.pivot(index="target_ts", columns="site", values=v)
        for s in sites:
            out[f"{prefix}{v}_{s}"] = p[s]
    m = h.groupby("target_ts")[["dswrf_c", "dswrf_prev", "dswrf_next", "tcdc", "t2m_c"]].mean()
    for v in m:
        out[f"{prefix}{v}_mean"] = m[v]
    W = pd.DataFrame(out)
    day, hr = W.index.normalize(), W.index.hour
    W[f"{prefix}day_dswrf"] = m.dswrf_c.groupby(day).transform("mean")
    g = m.dswrf_c.groupby([day, hr]).first().unstack()
    g = g.reindex(pd.date_range(g.index[0], g.index[-1]))
    base = g.shift(2).rolling(7, min_periods=4).mean()          # rows T-2 .. T-8
    dbase = g.mean(axis=1, skipna=False).shift(2).rolling(7, min_periods=4).mean()
    ref = base.stack(future_stack=True)
    W[f"{prefix}dswrf_rel"] = m.dswrf_c - ref.reindex(pd.MultiIndex.from_arrays([day, hr])).to_numpy()
    W[f"{prefix}day_rel"] = W[f"{prefix}day_dswrf"] / dbase.reindex(day).to_numpy()
    return W.reset_index()
