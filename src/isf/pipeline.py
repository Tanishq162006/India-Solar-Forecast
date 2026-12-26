"""audit -> train (development data only, then freeze) -> evaluate (locked test)."""
import hashlib, json, time
import joblib, numpy as np, pandas as pd
from . import ART, CONFIG, ROOT, WX, load_config
from .data import load_target, sha256
from .features import DAY, assert_asof, build_lag_features, weather_features
from .models import HGB_GRID, RIDGE_GRID, HourlyRidge, QuantileHGB, calibration_shift, fit, local_width, predict_mw, rearrange
from . import evaluate as ev
from .scheduling import allocate, loss_components, optimal_quantile

BASE = ["persistence", "median7", "scaled_persistence"]
CODE = ["data.py", "features.py", "models.py", "pipeline.py"]


def dump(obj, path):
    path.write_text(json.dumps(obj, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o)))


def audit(cfg):
    t = load_target(cfg)
    s = t.solar_mw
    flags = ["negative", "night_implausible", "stuck", "spike", "implausible", "eligible"]
    dl = t.index.hour.isin(cfg["daylight_hours"])
    out = dict(rows=len(t), first=t.index[0], last=t.index[-1], footer_rows=6, negative=(s < 0).sum(), negative_pct=100 * (s < 0).mean(),
               zero=(s == 0).sum(), min_mw=s.min(), max_mw=s.max(), workbook_sha256=sha256(ROOT / "data/raw/raw_2024_2025.xlsx"),
               flags={f: int(t[f].sum()) for f in flags}, flags_daylight={f: int(t.loc[dl, f].sum()) for f in flags},
               max_night_reading_mw=s[t.index.hour.isin(cfg["eligibility"]["night_hours"])].max(), daylight_rows=int(dl.sum()))
    dump(out, ART / "audit.json")
    by = t.assign(hour=t.index.hour, season=t.index.month.map(lambda m: {12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJAS", 7: "JJAS", 8: "JJAS", 9: "JJAS"}.get(m, "ON")))
    by.groupby(["season", "hour"]).agg(n=("solar_mw", "size"), negative=("negative", "sum"), night_implausible=("night_implausible", "sum"), stuck=("stuck", "sum"), spike=("spike", "sum"), median_mw=("solar_mw", "median"), min_mw=("solar_mw", "min")).reset_index().to_csv(ART / "tables/audit_hour_season.csv", index=False)
    t.loc[t.implausible, ["solar_mw", "night_implausible", "stuck", "spike"]].to_csv(ART / "tables/flagged_readings.csv")
    return out


def dataset(cfg, tgt=None, hourly=None, runs=None, first=None, last=None):
    """Feature table; the optional arguments supply another period's readings and weather."""
    tgt = load_target(cfg) if tgt is None else tgt
    F = build_lag_features(tgt, cfg, first, last)
    F = F.merge(tgt[["solar_mw", "negative", "night_implausible", "stuck", "spike", "implausible", "eligible"]].rename(columns={"solar_mw": "y"}), left_on="target_ts", right_index=True, validate="1:1")
    F["daylight"] = F.hour.isin(cfg["daylight_hours"])
    F["has_weather"] = False
    if (WX / "hourly.parquet").exists():
        W3, W8 = list(cfg["weather"]["sites_primary"]), list(cfg["weather"]["sites_primary"]) + list(cfg["weather"]["sites_extended"])
        F = F.merge(weather_features(cfg, W3, "w3_", hourly), on="target_ts", how="left", validate="1:1").merge(weather_features(cfg, W8, "w8_", hourly), on="target_ts", how="left", validate="1:1")
        r = (pd.read_parquet(WX / "runs.parquet") if runs is None else runs).copy()
        r["target_date"] = pd.to_datetime(r.target_date)
        F = F.merge(r[["target_date", "run_utc", "complete", "max_last_modified_utc", "availability_evidenced"]].rename(columns={"run_utc": "weather_run_utc", "max_last_modified_utc": "weather_available_utc"}), on="target_date", how="left", validate="m:1")
        F["has_weather"] = F.complete.eq(True)
        F["availability_evidenced"] = F.availability_evidenced.eq(True)
        run = pd.to_datetime(F.weather_run_utc, utc=True).dt.tz_localize(None)
        want = F.issue_ts.dt.normalize()                                    # 00 UTC on day D
        if (run[F.has_weather] != want[F.has_weather]).any(): raise AssertionError("weather run is not 00 UTC of day D")
    return F


def columns(F):
    lag = [c for c in F if c.startswith("x_")]
    C = {"lag": lag}
    if F.has_weather.any():
        C["wx"] = lag + [c for c in F if c.startswith("w3_")]
        C["wx8"] = lag + [c for c in F if c.startswith("w8_")]
    return C


def between(F, a, b): return F[(F.target_date >= pd.Timestamp(a)) & (F.target_date <= pd.Timestamp(b))]


def make(kind, p, cfg, q=0.5):
    return HourlyRidge(**p) if kind == "ridge" else QuantileHGB(q, cfg["seed"], **p)


def _cv_error(kind, p, cfg, tr, va, cols):
    dl = va[va.daylight]
    pr = np.maximum(predict_mw(fit(make(kind, p, cfg), tr, cols), dl), 0)
    return len(dl), float(np.abs(pr - dl.y).sum())


def train(cfg):
    t0 = time.time()
    F = dataset(cfg)
    test_start = pd.Timestamp(cfg["splits"]["test"][0])
    dev = F[F.target_date < test_start].copy()                 # nothing below may touch F again
    del F
    wx = bool(dev.has_weather.any())
    C = columns(dev)
    usable = dev[dev.eligible & dev.hour.isin(cfg["model_hours"]) & (dev.has_weather if wx else True)]
    folds = []
    for m in cfg["cv_fold_months"]:
        a = pd.Timestamp(m + "-01"); b = a + pd.offsets.MonthEnd(0)
        folds.append((m, usable[usable.target_date < a - DAY], between(usable, a, b)))   # 1-day embargo: T-1 is unpublished at issue
    cv = []
    for m, tr, va in folds:
        dl = va[va.daylight]
        for b in BASE:
            cv.append(dict(model=b, params="{}", fold=m, n=len(dl), abs_err=(dl["b_" + b] - dl.y).abs().sum()))
    for kind, grid in (("ridge", RIDGE_GRID), ("hgb", HGB_GRID)):
        for v, cols in C.items():
            if kind == "ridge" and v == "wx8": continue
            jobs = [(p, m, tr, va) for p in grid for m, tr, va in folds]
            with joblib.parallel_config(backend="loky", n_jobs=4, inner_max_num_threads=2):
                errs = joblib.Parallel()(joblib.delayed(_cv_error)(kind, p, cfg, tr, va, cols) for p, m, tr, va in jobs)
            cv += [dict(model=f"{kind}_{v}", params=json.dumps(p), fold=m, n=n, abs_err=e) for (p, m, _, _), (n, e) in zip(jobs, errs)]
            print(kind, v, f"{time.time()-t0:.0f}s", flush=True)
    cv = pd.DataFrame(cv); cv["mae"] = cv.abs_err / cv.n
    cv.to_csv(ART / "tables/cv_folds.csv", index=False)
    s = cv.groupby(["model", "params"]).agg(n=("n", "sum"), abs_err=("abs_err", "sum"))
    s["mae"] = s.abs_err / s.n; s = s.reset_index()
    s.sort_values(["model", "mae"]).to_csv(ART / "tables/cv_summary.csv", index=False)
    best = s.loc[s.groupby("model").mae.idxmin()].set_index("model")
    baseline = best.loc[BASE].mae.idxmin()
    # refit on train + tune, calibrate on Nov-Dec (one-day embargo each side)
    cal_a, cal_b = map(pd.Timestamp, cfg["splits"]["calib"])
    fit_rows = usable[usable.target_date < cal_a - DAY]
    cal = usable[(usable.target_date >= cal_a) & (usable.target_date < test_start - DAY) & usable.daylight]
    models, shifts = {}, {}
    for v in ("lag", "wx"):
        if v not in C: continue
        models[f"ridge_{v}"] = fit(make("ridge", json.loads(best.loc[f"ridge_{v}"].params), cfg), fit_rows, C[v])
        p = json.loads(best.loc[f"hgb_{v}"].params)
        models[f"hgb_{v}"] = {q: fit(make("hgb", p, cfg, t), fit_rows, C[v]) for q, t in cfg["quantiles"].items()}
        Q = rearrange(np.column_stack([np.maximum(predict_mw(m, cal), 0) for m in models[f"hgb_{v}"].values()]))
        shifts[f"hgb_{v}"] = {q: calibration_shift(cal.y, Q[:, i], local_width(cal), t) for i, (q, t) in enumerate(cfg["quantiles"].items())}
    if "wx8" in C:
        models["hgb_wx8"] = {"50": fit(make("hgb", json.loads(best.loc["hgb_wx8"].params), cfg), fit_rows, C["wx8"])}
    joblib.dump(models, ART / "models/models.joblib", compress=3)
    fr = dict(frozen_at_utc=pd.Timestamp.now("UTC"), config_sha256=sha256(CONFIG), models_sha256=sha256(ART / "models/models.joblib"),
              code_sha256={c: sha256(ROOT / "src/isf" / c) for c in CODE}, weather=wx, baseline=baseline,
              cv_mae={m: float(best.loc[m].mae) for m in best.index}, params={m: json.loads(best.loc[m].params) for m in best.index}, calibration_shift=shifts,
              n_fit_rows=len(fit_rows), fit_dates=[fit_rows.target_date.min(), fit_rows.target_date.max()], n_calibration_rows=len(cal), calibration_dates=[cal.target_date.min(), cal.target_date.max()],
              weather_days_dev=[int(dev[dev.has_weather].target_date.nunique()), int(dev.target_date.nunique())])
    dump(fr, ART / "freeze.json")
    print(s.loc[s.groupby("model").mae.idxmin(), ["model", "params", "mae"]].to_string())
    return fr


def predict_test(cfg):
    fr = json.load(open(ART / "freeze.json"))
    if fr["config_sha256"] != sha256(CONFIG) or fr["models_sha256"] != sha256(ART / "models/models.joblib"):
        raise RuntimeError("config or models changed since the freeze; rerun train")
    models = joblib.load(ART / "models/models.joblib")
    P = predict_frame(cfg, fr, models, between(dataset(cfg), *cfg["splits"]["test"]))
    P.to_parquet(ART / "test_predictions.parquet", index=False); P.to_csv(ART / "test_predictions.csv", index=False, float_format="%.4f")
    return P


def predict_frame(cfg, fr, models, T, strict=True):
    """Forecasts of every frozen model for the rows of T, with raw and calibrated quantiles.
    strict: every row must have a forecast; otherwise the caller checks the rows it scores."""
    T = T.copy().reset_index(drop=True)
    assert_asof(T.latest_obs_ts, T.issue_ts, cfg["reporting_lag_hours"])
    keep = ["target_ts", "target_date", "hour", "issue_ts", "daylight", "y", "negative", "night_implausible", "stuck", "spike", "implausible", "eligible", "has_weather", "latest_obs_ts", "scale"]
    keep += [c for c in ("weather_run_utc", "weather_available_utc", "availability_evidenced") if c in T]
    P = T[keep].rename(columns={"y": "y_raw"})
    for b in BASE: P["p__" + b] = T["b_" + b]
    mh = T.hour.isin(cfg["model_hours"]).to_numpy()
    raw_unclipped = {}
    for name, m in models.items():
        ok = mh & (True if name.endswith("_lag") else T.has_weather.to_numpy())
        night = ~mh & (True if name.endswith("_lag") else T.has_weather.to_numpy())
        R = T[ok]
        if name.startswith("ridge"):
            x = predict_mw(m, R); raw_unclipped[name] = (ok, x)
            col = np.full(len(T), np.nan); col[ok] = np.maximum(x, 0); col[night] = T.med7[night]; P["p__" + name] = col
            continue
        U = np.column_stack([predict_mw(k, R) for k in m.values()])
        col = np.full(len(T), np.nan); mid = U[:, list(m).index("50")]
        col[ok] = np.maximum(mid, 0); col[night] = T.med7[night]; P["p__" + name] = col; raw_unclipped[name] = (ok, mid)
        if name == "hgb_wx8": continue
        P.loc[ok, f"crossed__{name}"] = (np.diff(U, axis=1) < 0).any(1).astype(float)
        Q = rearrange(np.maximum(U, 0)); w = local_width(R)
        K = rearrange(np.maximum(Q + np.array([fr["calibration_shift"][name][q] for q in m]) * w[:, None], 0))
        for i, q in enumerate(m):
            for pre, M in (("qraw", Q), ("q", K)):
                c = np.full(len(T), np.nan); c[ok] = M[:, i]; c[night] = T.loc[night, f"night_q{q}"]; P[f"{pre}__{name}__{q}"] = c
    for n, (ok, x) in raw_unclipped.items():
        c = P["p__" + n].copy(); c[ok] = x; P["u__" + n] = c
    for c in [c for c in P if c.startswith(("p__", "q__", "qraw__"))]:
        need = T.has_weather if c.split("__")[1].endswith(("_wx", "_wx8")) else pd.Series(True, index=T.index)
        if strict and P.loc[need, c].isna().any(): raise RuntimeError(f"{c}: {int(P.loc[need, c].isna().sum())} missing forecasts")
    return P


def evaluate(cfg):
    fr = json.load(open(ART / "freeze.json"))
    P = predict_test(cfg)
    TB, bs = ART / "tables", cfg["bootstrap"]
    base = "p__" + fr["baseline"]
    models = [c for c in P if c.startswith("p__")]
    wx = "p__hgb_wx" in P
    allr = P[P.eligible]; com = allr[allr.has_weather] if wx else allr
    sets = {"all": allr, "common": com} if wx else {"all": allr}
    def cols(s): return [c for c in models if s == "common" or not c.endswith(("_wx", "_wx8"))]
    pm, bh, bm = [], [], []
    for s, d in sets.items():
        for hrs, x in (("daylight", d[d.daylight]), ("all", d)):
            ref = (x[base] - x.y_raw).abs().mean()
            for c in cols(s):
                r = ev.point_metrics(x, c); pm.append(dict(rows_set=s, hours=hrs, model=c[3:], **r, skill=1 - r["mae"] / ref))
        dl = d[d.daylight]
        for c in cols(s):
            e = dl[c] - dl.y_raw
            for key, out, g in (("hour", bh, dl.hour), ("month", bm, dl.target_date.dt.strftime("%Y-%m"))):
                for k, i in e.groupby(g): out.append(dict(rows_set=s, model=c[3:], **{key: k}, n=len(i), mae=i.abs().mean(), bias=i.mean()))
    pm = pd.DataFrame(pm); pm.to_csv(TB / "point_metrics.csv", index=False)
    pd.DataFrame(bh).to_csv(TB / "metrics_by_hour.csv", index=False); pd.DataFrame(bm).to_csv(TB / "metrics_by_month.csv", index=False)
    pairs = [(fr["baseline"], "ridge_lag", "all"), (fr["baseline"], "hgb_lag", "all"), ("ridge_lag", "hgb_lag", "all")]
    if wx: pairs = [("hgb_lag", "hgb_wx", "common"), ("ridge_lag", "ridge_wx", "common"), (fr["baseline"], "hgb_wx", "common"), (fr["baseline"], "ridge_wx", "common"), ("ridge_wx", "hgb_wx", "common"), ("hgb_wx", "hgb_wx8", "common"), ("hgb_lag", "hgb_wx8", "common")] + pairs
    B, H = [], []
    for a, b, s in pairs:
        d = sets[s]; d = d[d.daylight]; la, lb = [(d["p__" + m] - d.y_raw).abs().to_numpy() for m in (a, b)]
        for k in [bs["block_days"], *bs["sensitivity_blocks"]]:
            B.append(dict(a=a, b=b, rows_set=s, **ev.paired_bootstrap(d.target_date, la, lb, k, bs["reps"], cfg["seed"], bs["level"])))
        H.append(dict(a=a, b=b, rows_set=s, **ev.dm_hac(d.target_date, la, lb)))
    B = pd.DataFrame(B); B.to_csv(TB / "bootstrap.csv", index=False); pd.DataFrame(H).to_csv(TB / "dm_hac.csv", index=False)
    # quantiles
    qs = cfg["quantiles"]; qm, rel, cov = [], [], []
    for m in ("hgb_lag", "hgb_wx"):
        if f"q__{m}__10" not in P: continue
        for s, d in sets.items():
            if s == "all" and m == "hgb_wx": continue
            dl = d[d.daylight]
            for pre in ("qraw", "q"):
                pb = {f"pinball_{q}": ev.pinball(dl.y_raw, dl[f"{pre}__{m}__{q}"], t).mean() for q, t in qs.items()}
                lo, hi = dl[f"{pre}__{m}__10"], dl[f"{pre}__{m}__90"]; ins = (dl.y_raw >= lo) & (dl.y_raw <= hi)
                qm.append(dict(rows_set=s, model=m, calibrated=pre == "q", **pb, pinball_mean=np.mean(list(pb.values())), coverage80=ins.mean(), width80_mean=(hi - lo).mean(), crossings_raw=int(dl[f"crossed__{m}"].sum()), n=len(dl)))
                if s == ("common" if wx else "all"):
                    rel += [dict(model=m, calibrated=pre == "q", nominal=t, empirical=(dl.y_raw <= dl[f"{pre}__{m}__{q}"]).mean(), n=len(dl)) for q, t in qs.items()]
                    if pre == "q":
                        for by, g in (("hour", dl.hour), ("month", dl.target_date.dt.strftime("%Y-%m"))):
                            cov += [dict(model=m, by=by, key=k, coverage80=ins[i.index].mean(), width80=(hi - lo)[i.index].mean(), n=len(i)) for k, i in dl.groupby(g)]
    pd.DataFrame(qm).to_csv(TB / "quantile_metrics.csv", index=False); pd.DataFrame(rel).to_csv(TB / "reliability.csv", index=False); pd.DataFrame(cov).to_csv(TB / "coverage_by.csv", index=False)
    # scheduling (daylight, common rows)
    s = "common" if wx else "all"; dl = sets[s]; dl = dl[dl.daylight]; sch, alo = [], []
    qname = {1: "50", 2: "33", 4: "20"}
    for r in cfg["scheduling_ratios"]:
        tau = optimal_quantile(r, 1); S = {f"baseline ({fr['baseline']})": dl[base]}
        for m in ("hgb_lag", "hgb_wx"):
            if f"q__{m}__50" in P: S[f"{m} median"] = dl[f"q__{m}__50"]; S[f"{m} optimal quantile"] = dl[f"q__{m}__{qname[r]}"]
        L0 = sum(loss_components(dl[base], dl.y_raw, r, 1))
        for name, sc in S.items():
            a, b = loss_components(sc, dl.y_raw, r, 1); L = a + b
            bt = ev.paired_bootstrap(dl.target_date, L0, L, bs["block_days"], bs["reps"], cfg["seed"], bs["level"])
            sch.append(dict(ratio=r, tau=tau, schedule=name, rows_set=s, mean_loss=L.mean(), short_loss=a.mean(), excess_loss=b.mean(), reduction_vs_baseline=bt["skill"], lo=bt["skill_lo"], hi=bt["skill_hi"], n=len(dl)))
            for x, y in [(0, 0), (.5, .5), (1, 1), (1, 0), (0, 1)]:
                z = allocate(a.mean(), b.mean(), x, y); alo.append(dict(ratio=r, schedule=name, alpha_short=x, alpha_excess=y, **{k: float(v) for k, v in z.items()}))
    pd.DataFrame(sch).to_csv(TB / "scheduling.csv", index=False); pd.DataFrame(alo).to_csv(TB / "allocation.csv", index=False)
    # sensitivity
    sen, src = [], (P[P.has_weather] if wx else P)
    susp = P[P.night_implausible].groupby("target_date").size(); susp = set(susp[susp >= 3].index)
    checks = {"primary (daylight, eligible)": (src[src.eligible & src.daylight], "", "p__"),
              "negatives excluded, all hours": (src[src.eligible], "primary target policy, 24 h", "p__"),
              "negatives retained, all hours": (src[~src.implausible], "raw negative readings scored as observed", "p__"),
              "implausible readings retained, daylight": (src[src.daylight], "stuck and spike flags ignored in scoring", "p__"),
              "days with 3+ impossible night readings dropped": (src[src.eligible & src.daylight & ~src.target_date.isin(susp)], "possible telemetry offset days", "p__"),
              "core hours 08-16": (src[src.eligible & src.hour.between(8, 16)], "", "p__"),
              "no clipping at zero": (src[src.eligible & src.daylight], "", "u__")}
    if "availability_evidenced" in src: checks["archive timestamp proves run published before issue"] = (src[src.eligible & src.daylight & src.availability_evidenced], "", "p__")
    for k, (d, note, pre) in checks.items():
        if d.empty: continue
        ref = (d[base] - d.y_raw).abs().mean()
        for c in models:
            cc = pre + c[3:] if pre + c[3:] in P else c
            mae = (d[cc] - d.y_raw).abs().mean(); sen.append(dict(check=k, model=c[3:], n=len(d), mae=mae, skill=1 - mae / ref, note=note))
    pd.DataFrame(sen).to_csv(TB / "sensitivity.csv", index=False)
    td = P.target_date.nunique()
    out = dict(baseline=fr["baseline"], weather_gate="passed" if wx else "not available", frozen_at_utc=fr["frozen_at_utc"], models_sha256=fr["models_sha256"], config_sha256=fr["config_sha256"],
               test_days=td, test_hours=len(P), test_daylight_rows=int(P.daylight.sum()), test_eligible_daylight=int((P.eligible & P.daylight).sum()), test_weather_days=int(P[P.has_weather].target_date.nunique()),
               test_flags={f: int(P[f].sum()) for f in ("negative", "night_implausible", "stuck", "spike", "implausible")}, missing_weather_dates=[str(x.date()) for x in sorted(P[~P.has_weather].target_date.unique())] if wx else None,
               mean_daylight_mw=float(sets[s][sets[s].daylight].y_raw.mean()),
               primary=B[(B.block_days == bs["block_days"])].to_dict("records"))
    dump(out, ART / "summary.json")
    return out
