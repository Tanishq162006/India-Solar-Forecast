"""Model comparison following docs/experiment_plan.md: tune on Jul-Oct 2024, choose on Nov-Dec 2024, report 2025."""
import json, os, time
os.environ.setdefault("PYTHONWARNINGS", "ignore")
import joblib, numpy as np, pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Lasso
from sklearn.neighbors import KNeighborsRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from . import ART
from .evaluate import paired_bootstrap
from .models import HourlyRidge, QuantileHGB
from .pipeline import BASE, DAY, between, columns, dataset

SEED = 20261226
FEATURES = {"lags": ("lag", "Past output only"), "weather3": ("wx", "+ weather at 3 places"), "weather8": ("wx8", "+ weather at 8 places")}
GRID = {
    "ridge": [dict(alpha=a) for a in (3, 10, 30, 100, 300, 1000)],
    "lasso": [dict(alpha=a) for a in (.001, .003, .01, .03, .06, .1)],
    "knn": [dict(n_neighbors=k, weights=w) for k in (5, 10, 20, 40) for w in ("uniform", "distance")],
    "svr": [dict(C=c, gamma=g, epsilon=.02) for c in (.3, 1, 3, 10) for g in (.003, .01)],
    "forest": [dict(min_samples_leaf=l, max_features=m) for l in (2, 5, 10, 20) for m in (.33, .7)],
    "extra": [dict(min_samples_leaf=l, max_features=m) for l in (2, 5, 10, 20) for m in (.33, .7)],
    "hgb": [dict(learning_rate=.05, max_iter=n, max_leaf_nodes=l, min_samples_leaf=m) for n in (100, 200) for l in (4, 7) for m in (60, 150)],
    "mlp": [dict(hidden_layer_sizes=h, alpha=a) for h in ((16,), (32,), (32, 16)) for a in (.1, 1.)],
}
LABEL = {"persistence": "Persistence", "median7": "7-day median", "scaled_persistence": "Scaled persistence", "sun_rule": "Sunlight rule (1 parameter)", "ridge": "Ridge regression", "lasso": "Lasso regression",
         "knn": "Similar past days (nearest neighbours)", "svr": "Support vector regression", "forest": "Random forest", "extra": "Extremely randomised trees", "hgb": "Boosted trees", "mlp": "Neural network", "average": "Average of all learned models"}


class HourlyLasso(HourlyRidge):
    """Same per-hour design as ridge with an L1 penalty."""
    def fit(self, X, z, hour, weight=None):
        self.cols_ = [c for c in X if not c.startswith("x_hour")]
        self.m_ = {h: make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(), Lasso(self.alpha, max_iter=20000)).fit(X.loc[hour == h, self.cols_], z[hour == h]) for h in np.unique(hour)}
        return self


class Pooled:
    """One model for all hours on imputed, standardised inputs."""
    def __init__(self, kind, p): self.kind, self.p = kind, p

    def fit(self, X, z, hour, weight=None):
        mk = {"knn": lambda s: KNeighborsRegressor(**self.p), "svr": lambda s: SVR(**self.p),
              "forest": lambda s: RandomForestRegressor(200, random_state=s, n_jobs=1, **self.p), "extra": lambda s: ExtraTreesRegressor(200, random_state=s, n_jobs=1, **self.p),
              "mlp": lambda s: MLPRegressor(max_iter=300, early_stopping=False, learning_rate_init=.003, batch_size=128, random_state=s, **self.p)}[self.kind]
        self.pre = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler()).fit(X)
        A = self.pre.transform(X); kw = {"sample_weight": weight} if self.kind in ("svr", "forest", "extra") else {}
        self.m = [mk(SEED + i).fit(A, z, **kw) for i in range(5 if self.kind == "mlp" else 1)]
        return self

    def predict(self, X, hour=None):
        A = self.pre.transform(X); return np.mean([m.predict(A) for m in self.m], axis=0)


def build(kind, p):
    if kind == "ridge": return HourlyRidge(**p)
    if kind == "lasso": return HourlyLasso(**p)
    if kind == "hgb": return QuantileHGB(.5, SEED, **p)
    return Pooled(kind, p)


def fit_predict(kind, p, tr, te, cols):
    import warnings; warnings.filterwarnings("ignore")
    m = build(kind, p).fit(tr[cols], (tr.y / tr.scale).to_numpy(), tr.hour.to_numpy(), (tr.scale / tr.scale.mean()).to_numpy())
    return np.maximum(m.predict(te[cols], te.hour.to_numpy()) * te.scale.to_numpy(), 0)


def sun_ratio(D, prefix):
    now = D[f"{prefix}dswrf_c_mean"]; ref = now - D[f"{prefix}dswrf_rel"]
    return (now / ref).where((ref > 20) & now.notna()).fillna(1).clip(.2, 3)


def sun_rule(b, D, prefix): return D.med7 * sun_ratio(D, prefix) ** b


def run(cfg):
    t0 = time.time(); F = dataset(cfg); C = columns(F); base = json.load(open(ART / "freeze.json"))["baseline"]
    U = F[F.eligible & F.hour.isin(cfg["model_hours"]) & F.has_weather].copy()
    va_a, va_b = map(pd.Timestamp, cfg["splits"]["calib"]); te_a = pd.Timestamp(cfg["splits"]["test"][0])
    folds = [(U[U.target_date < pd.Timestamp(m + "-01") - DAY], between(U, m + "-01", pd.Timestamp(m + "-01") + pd.offsets.MonthEnd(0))) for m in cfg["cv_fold_months"]]
    folds = [(a, b[b.daylight]) for a, b in folds]
    fitw = U[U.target_date < va_a - DAY]; V = between(U, va_a, te_a - 2 * DAY); V = V[V.daylight]; T = U[(U.target_date >= te_a) & U.daylight]
    months = sorted(T.target_date.dt.strftime("%Y-%m").unique())
    refits = [(U[U.target_date < pd.Timestamp(m + "-01") - DAY], T[T.target_date.dt.strftime("%Y-%m") == m]) for m in months]
    mae = lambda p, D: float(np.abs(np.asarray(p) - D.y).mean())
    pool = joblib.Parallel(n_jobs=6, backend="loky"); J = joblib.delayed
    par = lambda jobs: pool(jobs)
    keys = [(k, f, p) for k in GRID for f in FEATURES for p in GRID[k]]
    with joblib.parallel_config(backend="loky", inner_max_num_threads=1):
        P = par(J(fit_predict)(k, p, a, b, C[FEATURES[f][0]]) for k, f, p in keys for a, b in folds)
    nf = len(folds); N = sum(len(b) for _, b in folds)
    cv = [sum(np.abs(P[i * nf + j] - folds[j][1].y).sum() for j in range(nf)) / N for i in range(len(keys))]
    S = pd.DataFrame([dict(model=k, features=f, params=json.dumps(p), cv_mae=c) for (k, f, p), c in zip(keys, cv)])
    S.to_csv(ART / "tables/experiment_tuning.csv", index=False); print(f"tuned {len(keys)} settings {time.time()-t0:.0f}s", flush=True)
    best = S.loc[S.groupby(["model", "features"]).cv_mae.idxmin()].reset_index(drop=True)
    bi = [next(i for i, (k, f, p) in enumerate(keys) if k == r.model and f == r.features and json.dumps(p) == r.params) for r in best.itertuples()]
    with joblib.parallel_config(backend="loky", inner_max_num_threads=1):
        R = par(J(fit_predict)(r.model, json.loads(r.params), a, b, C[FEATURES[r.features][0]]) for r in best.itertuples() for a, b in [(fitw, V), (fitw, T), *refits])
    k = 2 + len(refits); rows, tp, vp, rp, cvp = [], {}, {}, {}, {}
    for i, r in enumerate(best.itertuples()):
        key = (r.model, r.features); vp[key], tp[key] = R[i * k], R[i * k + 1]; rp[key] = np.concatenate(R[i * k + 2:(i + 1) * k]); cvp[key] = [P[bi[i] * nf + j] for j in range(nf)]
        rows.append(dict(model=r.model, features=r.features, params=r.params, cv_mae=r.cv_mae, n_configs=len(GRID[r.model])))
    for f in FEATURES:                                                    # equal weights, fixed in the plan
        key = ("average", f); mem = [(m, f) for m in GRID]
        for d in (vp, tp, rp): d[key] = np.mean([d[m] for m in mem], axis=0)
        cvp[key] = [np.mean([cvp[m][j] for m in mem], axis=0) for j in range(nf)]
        rows.append(dict(model="average", features=f, params="{}", cv_mae=sum(np.abs(q - b.y).sum() for q, (_, b) in zip(cvp[key], folds)) / N, n_configs=1))
    bs = np.round(np.arange(.1, .9, .1), 1)
    for f, px in (("weather3", "w3_"), ("weather8", "w8_")):
        e = [sum(np.abs(sun_rule(b, d, px) - d.y).sum() for _, d in folds) / N for b in bs]; b = float(bs[int(np.argmin(e))]); key = ("sun_rule", f)
        vp[key], tp[key] = sun_rule(b, V, px).to_numpy(), sun_rule(b, T, px).to_numpy(); rp[key] = tp[key]
        rows.append(dict(model="sun_rule", features=f, params=json.dumps(dict(b=b)), cv_mae=min(e), n_configs=len(bs)))
    for m in BASE:
        key = (m, "none"); vp[key], tp[key] = V["b_" + m].to_numpy(), T["b_" + m].to_numpy(); rp[key] = tp[key]
        rows.append(dict(model=m, features="none", params="{}", cv_mae=sum(np.abs(d["b_" + m] - d.y).sum() for _, d in folds) / N, n_configs=0))
    L = pd.DataFrame(rows); K = list(zip(L.model, L.features))
    L["label"] = L.model.map(LABEL); L["features_label"] = L.features.map({**{f: v[1] for f, v in FEATURES.items()}, "none": "Simple rule"})
    L["valid_mae"] = [mae(vp[q], V) for q in K]; L["valid_rank"] = L.valid_mae.rank().astype(int); L["selected"] = L.valid_mae == L.valid_mae.min()
    order = pd.concat([d for _, d in refits]); assert (order.target_ts.to_numpy() == T.target_ts.to_numpy()).all()
    L["test_mae"] = [mae(tp[q], T) for q in K]; L["test_rank"] = L.test_mae.rank().astype(int)
    L["test_skill"] = 1 - L.test_mae / mae(T["b_" + base], T); L["test_mae_refit"] = [mae(rp[q], T) for q in K]
    L["n_valid"], L["n_test"] = len(V), len(T)
    L.sort_values("valid_mae").to_csv(ART / "tables/experiment_leaderboard.csv", index=False)
    w = next(q for q, s in zip(K, L.selected) if s); lw = np.abs(tp[w] - T.y); B = cfg["bootstrap"]; X = []
    for q in K:
        if q != w:
            z = paired_bootstrap(T.target_date, np.abs(tp[q] - T.y), lw, 7, B["reps"], cfg["seed"], B["level"]); X.append(dict(model=q[0], features=q[1], other_minus_winner_mw=z["mean_diff_mw"], lo=z["lo"], hi=z["hi"]))
    pd.DataFrame(X).to_csv(ART / "tables/experiment_vs_winner.csv", index=False)
    Z = T[["target_ts", "y"]].copy()
    for q in K: Z[f"{q[0]}__{q[1]}"] = tp[q]
    Z.to_parquet(ART / "experiment_predictions.parquet", index=False)
    print(f"done {time.time()-t0:.0f}s; winner {w}")
