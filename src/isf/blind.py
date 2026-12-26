"""Blind test on 25 June 2025 - 2 November 2026, following docs/blind_test_plan.md. Scored once; chooses nothing."""
import hashlib, json, os
import joblib, numpy as np, pandas as pd
from . import RAW, ROOT, WX, evaluate as ev, load_config
from .data import flag_targets, load_target, sha256
from .experiment import FEATURES, GRID, fit_predict
from .features import DAY
from .paths import LABEL as PATHS, LEVELS, Process, scores, simulate
from .pipeline import BASE, between, columns, dataset, dump, predict_frame

SOURCE = RAW / "blind/grid_india_15min.csv"
SHA = "7e40f6aa0ff7dd2149d18ddb98a68d4cb69d56dce0e8d434af628bc8289949af"
START, FIRST, LAST = pd.Timestamp("2025-06-01"), pd.Timestamp("2025-06-25"), pd.Timestamp("2026-11-02")
OUT = ROOT / "artifacts/blind"
CFG = {"original": "experiment.yaml", "corrected": "experiment_corrected.yaml"}
HOME = {"original": ROOT / "artifacts", "corrected": ROOT / "artifacts/corrected"}


def screen(s):
    """15-minute screening: (cleaned series, counts). Unusable values become NaN."""
    bad = {"missing": s.isna()}
    med = s.rolling(5, center=True, min_periods=3).median(); bad["spike"] = (s - med).abs() > 10000
    bad["night"] = s.index.hour.isin([20, 21, 22, 23, 0, 1, 2, 3, 4]) & (s > 1000)
    run = (s != s.shift()).cumsum(); bad["frozen"] = (s.groupby(run).transform("size") >= 3) & (s > 200)
    b = pd.DataFrame(bad); return s.where(~b.any(axis=1)), {k: int(v) for k, v in b.sum().items()}


def hourly_mean(s):
    """Trapezoidal mean over [h:00, h+1:00]; NaN unless all five readings are usable."""
    ix = s.index[s.index.minute == 0]
    return pd.Series(sum(w * s.reindex(ix + pd.Timedelta(minutes=k)).to_numpy() for k, w in ((0, .125), (15, .25), (30, .25), (45, .25), (60, .125))), ix)


def new_target(cfg, start=START, end=LAST):
    if sha256(SOURCE) != SHA: raise ValueError("15-minute source checksum mismatch")
    d = pd.read_csv(SOURCE, usecols=["period_start", "solar_mw"]); s = pd.Series(d.solar_mw.to_numpy(float), pd.to_datetime(d.period_start))
    s = s[~s.index.duplicated()].reindex(pd.date_range(start, end + DAY - pd.Timedelta(minutes=15), freq="15min"))
    s, n = screen(s); h = hourly_mean(s).rename("solar_mw"); h.index.name = "ts"
    t = h.to_frame().join(flag_targets(h, cfg)); miss = t.solar_mw.isna()
    t["eligible"] &= ~miss; t["implausible"] |= miss
    return t, dict(screened=n, hours=len(t), hours_missing=int(miss.sum()), negative=int(t.negative.sum()), stuck=int(t.stuck.sum()), spike=int(t.spike.sum()))


def usable_history(tgt, cfg, need=4):
    """Target days with at least `need` of the seven days T-8..T-2 usable (seven or more daylight readings)."""
    e = tgt[tgt.index.hour.isin(cfg["daylight_hours"])]; ok = ((~e.implausible).groupby(e.index.normalize()).sum() >= 7).astype(float).asfreq("D")
    n = ok.shift(2).rolling(7, min_periods=1).sum(); return set(n[n >= need].index)


def frames(cfg, tgt, hourly, runs, first, last):
    return between(dataset(cfg, tgt, hourly, runs, first - 15 * DAY if first - 15 * DAY >= tgt.index[0] + 15 * DAY else first, last), first, last).reset_index(drop=True)


def experiment_forecasts(cfg, home, F, monthly=False):
    """Refit the selected settings on 2024 data to the pre-validation cut-off and predict F; optionally also with monthly refits."""
    D = dataset(cfg); U = D[D.eligible & D.hour.isin(cfg["model_hours"]) & D.has_weather]; cut = pd.Timestamp(cfg["splits"]["calib"][0]) - DAY; tr = U[U.target_date < cut]
    L = pd.read_csv(home / "tables/experiment_leaderboard.csv"); L = L[L.model.isin(GRID)]; C = columns(D)
    win = pd.read_csv(home / "tables/experiment_leaderboard.csv").query("selected").iloc[0]
    if win.model != "average": raise RuntimeError(f"winner is {win.model}; plan assumes the refit logic below is reviewed")
    cols = C[FEATURES[win.features][0]]; P = L[L.features == win.features].set_index("model").params
    T = F[F.hour.isin(cfg["model_hours"]) & F.has_weather]; J = joblib.delayed
    jobs = [J(fit_predict)(k, json.loads(P[k]), tr, T, cols) for k in GRID]; ms = []
    if monthly:
        E = pd.concat([U, F[F.eligible & F.hour.isin(cfg["model_hours"]) & F.has_weather]], ignore_index=True); E = E.drop_duplicates("target_ts")
        ms = sorted(T.target_date.dt.to_period("M").unique()); parts = [T[T.target_date.dt.to_period("M") == m] for m in ms]
        jobs += [J(fit_predict)(k, json.loads(P[k]), E[E.target_date < m.start_time - DAY], q, cols) for m, q in zip(ms, parts) for k in GRID]
    with joblib.parallel_config(backend="loky", inner_max_num_threads=1): R = joblib.Parallel(n_jobs=6)(jobs)
    g = len(GRID); out = {"fixed": pd.Series(np.mean(R[:g], axis=0), T.target_ts.to_numpy())}
    if monthly: out["monthly"] = pd.concat([pd.Series(np.mean(R[g * (i + 1):g * (i + 2)], axis=0), q.target_ts.to_numpy()) for i, q in enumerate(parts)])
    return out, win


def forecasts(tgt, hourly, runs, first, last, monthly=True):
    """One row per hour with every system's forecast (p__*) and the quantiles of the boosted trees."""
    base, wins = None, {}
    for v in ("original", "corrected"):
        cfg = load_config(ROOT / "config" / CFG[v]); fr = json.load(open(HOME[v] / "freeze.json")); mp = HOME[v] / "models/models.joblib"
        if fr["models_sha256"] != sha256(mp) or fr["config_sha256"] != sha256(ROOT / "config" / CFG[v]): raise RuntimeError(f"{v}: models or config changed since the freeze")
        F = frames(cfg, tgt, hourly, runs, first, last); P = predict_frame(cfg, fr, joblib.load(mp), F, strict=False)
        if base is None: base = P[[c for c in P if not c.startswith(("p__", "u__", "q", "crossed"))]].copy(); [base.__setitem__("p__" + b, P["p__" + b]) for b in BASE]
        for c in P:
            if c.startswith(("p__", "q__", "qraw__")) and c.split("__")[1] not in BASE: base[c + ("" if c.startswith("p__") else "") + "@" + v] = P[c]
        X, w = experiment_forecasts(cfg, HOME[v], F, monthly and v == "corrected"); wins[v] = dict(model=w.model, features=w.features)
        for k, s in X.items(): base[f"p__winner{'_monthly' if k == 'monthly' else ''}@{v}"] = s.reindex(base.target_ts).to_numpy()
    return base, wins


def comparisons():
    s = "scaled_persistence"; out = []
    for v in ("original", "corrected"):
        out += [("a", f"{k}_lag@{v}", f"{k}_wx@{v}") for k in ("ridge", "hgb")] + [("b", s, f"{m}@{v}") for m in ("ridge_lag", "hgb_lag", "ridge_wx", "hgb_wx", "hgb_wx8", "winner")]
    return out + [("c", f"{m}@original", f"{m}@corrected") for m in ("ridge_wx", "hgb_wx", "hgb_wx8", "winner")] + [("secondary", "winner@corrected", "winner_monthly@corrected")]


def score(P, tgt, cfg, out, reps=None):
    hist = usable_history(tgt, cfg); D = P[P.eligible & P.daylight & P.has_weather & P.availability_evidenced & P.target_date.isin(hist)].copy()
    ps = [c for c in P if c.startswith("p__")]; ref = "p__scaled_persistence"
    if D[ps].isna().any().any(): raise RuntimeError("missing forecasts on scored rows")
    mon = D.target_date.dt.month; sets = {"all": D, "monsoon (June-September)": D[mon.between(6, 9)], "other months": D[~mon.between(6, 9)], **{f"{q}": x for q, x in D.groupby(D.target_date.dt.to_period("Q").astype(str))}}
    rows = []
    for n, x in sets.items():
        for c in ps:
            r = ev.point_metrics(x, c); rows.append(dict(rows_set=n, model=c[3:], **r, skill=1 - r["mae"] / (x[ref] - x.y_raw).abs().mean(), mae_share=r["mae"] / x.y_raw.mean(), mean_output=x.y_raw.mean()))
    pd.DataFrame(rows).to_csv(out / "point_metrics.csv", index=False)
    b, B = cfg["bootstrap"], []
    for g, x, y in comparisons():
        for k in (b["block_days"], *b["sensitivity_blocks"]):
            B.append(dict(group=g, a=x, b=y, **ev.paired_bootstrap(D.target_date, (D["p__" + x] - D.y_raw).abs(), (D["p__" + y] - D.y_raw).abs(), k, reps or b["reps"], cfg["seed"], b["level"])))
    pd.DataFrame(B).to_csv(out / "bootstrap.csv", index=False)
    Q = []
    for v in ("original", "corrected"):
        for m in ("hgb_lag", "hgb_wx"):
            for pre in ("qraw", "q"):
                q = {k: D[f"{pre}__{m}__{k}@{v}"] for k in cfg["quantiles"]}; pb = [ev.pinball(D.y_raw, q[k], t).mean() for k, t in cfg["quantiles"].items()]
                Q.append(dict(variant=v, model=m, calibrated=pre == "q", pinball_mean=np.mean(pb), coverage80=((D.y_raw >= q["10"]) & (D.y_raw <= q["90"])).mean(), width80_mean=(q["90"] - q["10"]).mean(), below10=(D.y_raw < q["10"]).mean(), above90=(D.y_raw > q["90"]).mean(), n=len(D)))
    pd.DataFrame(Q).to_csv(out / "quantile_metrics.csv", index=False)
    return D


def run_paths(cfg, F, days, out):
    from . import paths
    C = paths.centre_and_quantiles(cfg, extra=F); C = C[(C.block == "extra") | ~C.target_ts.isin(C[C.block == "extra"].target_ts)]; H = cfg["daylight_hours"]; P = Process(C[C.block.isin(["fold", "valid"])], H)
    g = C[(C.block == "extra") & C.eligible & C.target_date.isin(days)].groupby("target_date").size(); full = list(g[g == len(H)].index)
    S = simulate(P, C, full, cfg["seed"]); Y = C.pivot(index="target_date", columns="hour", values="y").loc[full, H].to_numpy(); R = {k: scores(S[k], Y) for k in ("independent", "ou", "copula", "ou_adaptive")}
    pd.DataFrame([dict(model=k, label=PATHS[k], n_days=len(full), **r.mean()) for k, r in R.items()]).to_csv(out / "paths_scores.csv", index=False)
    pd.DataFrame([dict(model=k, score=m, **ev.paired_bootstrap(pd.Series(full), R["independent"][m], R[k][m], 7, cfg["bootstrap"]["reps"], cfg["seed"], .95)) for k in ("ou", "copula", "ou_adaptive") for m in ("energy", "variogram", "mean_crps", "ramp_crps")]).to_csv(out / "paths_vs_independent.csv", index=False)


def weather():
    h = pd.concat([pd.read_parquet(WX / f) for f in ("hourly.parquet", "blind_hourly.parquet")], ignore_index=True); r = pd.concat([pd.read_parquet(WX / f) for f in ("runs.parquet", "blind_runs.parquet")], ignore_index=True)
    if h.duplicated(["target_ts", "site"]).any() or r.target_date.duplicated().any(): raise ValueError("overlapping weather periods")
    return h, r


def run():
    """Freeze record first, then one scoring. Refuses to overwrite an existing result."""
    if (OUT / "summary.json").exists(): raise SystemExit("blind test already scored; a rerun needs a reason recorded in docs/decisions.md")
    (OUT / "tables").mkdir(parents=True, exist_ok=True); cfg = load_config(ROOT / "config" / CFG["corrected"])
    fp = dict(frozen_at_utc=str(pd.Timestamp.now("UTC")), plan_sha256=sha256(ROOT / "docs/blind_test_plan.md"), source_sha256=SHA, code_sha256={f: sha256(ROOT / "src/isf" / f) for f in ("blind.py", "features.py", "pipeline.py", "models.py", "experiment.py", "paths.py", "data.py")},
              models_sha256={v: sha256(HOME[v] / "models/models.joblib") for v in HOME}, leaderboard_sha256={v: sha256(HOME[v] / "tables/experiment_leaderboard.csv") for v in HOME})
    dump(fp, OUT / "freeze.json")
    tgt, quality = new_target(cfg); h, r = weather(); P, wins = forecasts(tgt, h, r, FIRST, LAST)
    P.to_parquet(OUT / "predictions.parquet", index=False); D = score(P, tgt, cfg, OUT / "tables")
    run_paths(cfg, frames(cfg, tgt, h, r, FIRST, LAST), set(D.target_date), OUT / "tables")
    dl = P[P.daylight]; dump(dict(first=str(FIRST.date()), last=str(LAST.date()), days=int(P.target_date.nunique()), days_scored=int(D.target_date.nunique()), hours_scored=len(D), daylight_rows=len(dl), dropped=dict(reading_unusable=int((~dl.eligible).sum()), no_weather=int((~dl.has_weather).sum()), weather_not_proven_before_issue=int((dl.has_weather & ~dl.availability_evidenced).sum()), thin_history=int((~dl.target_date.isin(usable_history(tgt, cfg))).sum())),
              winners=wins, quality=quality, mean_output_mw=float(D.y_raw.mean()), max_output_mw=float(D.y_raw.max()), **fp), OUT / "summary.json"); print("scored", len(D), "hours on", D.target_date.nunique(), "days")
