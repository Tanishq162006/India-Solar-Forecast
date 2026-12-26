"""Joint daylight paths of generation from a stochastic error process, following docs/paths_plan.md."""
import json, warnings
import joblib, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.spatial.distance import cdist, pdist
from scipy.stats import norm
from . import ART
from .evaluate import paired_bootstrap
from .experiment import GRID, SEED, fit_predict
from .models import QuantileHGB, fit, local_width, predict_mw, rearrange
from .pipeline import DAY, between, columns, dataset

LEVELS, N = (.10, .20, 1 / 3, .50, .90), 1000
LABEL = {"independent": "Hours drawn independently", "ou": "Mean-reverting process", "copula": "Gaussian copula, same spreads", "tree_copula": "Gaussian copula on boosted-tree quantiles",
         "ou_adaptive": "Mean-reverting, spread updated by recent errors", "ou_regime": "Mean-reverting, calm and volatile regimes"}


def centre_and_quantiles(cfg, extra=None):
    """Out-of-sample centre and tree quantiles for Jul-Oct folds, Nov-Dec and 2025; no row is predicted by a model that saw it."""
    F = dataset(cfg); C = columns(F)["wx8"]; U = F[F.eligible & F.hour.isin(cfg["model_hours"]) & F.has_weather]
    A = F[F.daylight & F.has_weather]; va = pd.Timestamp(cfg["splits"]["calib"][0]); te = pd.Timestamp(cfg["splits"]["test"][0])
    L = pd.read_csv(ART / "tables/experiment_leaderboard.csv"); L = L[L.features == "weather8"].set_index("model").params
    blocks = [(m, U[U.target_date < pd.Timestamp(m + "-01") - DAY], between(A, m + "-01", pd.Timestamp(m + "-01") + pd.offsets.MonthEnd(0))) for m in cfg["cv_fold_months"]]
    fw = U[U.target_date < va - DAY]; blocks += [("valid", fw, between(A, va, te - 2 * DAY)), ("test", fw, A[A.target_date >= te])]
    if extra is not None: blocks.append(("extra", fw, extra[extra.daylight & extra.has_weather]))
    hp = json.loads(L["hgb"]); J = joblib.delayed
    with joblib.parallel_config(backend="loky", inner_max_num_threads=1):
        R = joblib.Parallel(n_jobs=6)([J(fit_predict)(k, json.loads(L[k]), tr, b, C) for _, tr, b in blocks for k in GRID] +
                                      [J(lambda q, tr, b: predict_mw(fit(QuantileHGB(q, SEED, **hp), tr, C), b))(q, tr, b) for _, tr, b in blocks for q in LEVELS])
    out, g, nq = [], len(GRID), len(LEVELS); off = g * len(blocks)
    for i, (n, _, b) in enumerate(blocks):
        b = b[["target_ts", "target_date", "hour", "y", "eligible", "scale", "med7", "w8_tcdc_mean"]].assign(block="fold" if n not in ("valid", "test", "extra") else n, mu=np.mean(R[i * g:(i + 1) * g], axis=0), cap=1.5 * b.x_max7 * b.scale)
        b["w"] = local_width(b); b[[f"q{j}" for j in range(nq)]] = np.maximum(rearrange(np.column_stack(R[off + i * nq:off + (i + 1) * nq])), 0); out.append(b)
    return pd.concat(out).sort_values("target_ts").reset_index(drop=True)


def tree_z(y, q):
    """Normal score of y under a distribution whose quantiles are piecewise linear in normal scores."""
    z, out = norm.ppf(LEVELS), np.empty(len(y))
    for i in range(len(y)):
        u = np.maximum.accumulate(q[i] + 1e-6 * np.arange(5)); k = np.clip(np.searchsorted(u, y[i]) - 1, 0, 3)
        out[i] = z[k] + (y[i] - u[k]) * (z[k + 1] - z[k]) / (u[k + 1] - u[k])
    return np.clip(out, -4, 4)


def tree_inv(Z, q):
    z = norm.ppf(LEVELS); k = np.clip(np.searchsorted(z, Z) - 1, 0, 3); h = np.arange(Z.shape[1])
    return q[h, k] + (Z - z[k]) * (q[h, k + 1] - q[h, k]) / (z[k + 1] - z[k])


def corr_psd(Z):
    c = pd.DataFrame(Z).corr(min_periods=20).to_numpy(); v, V = np.linalg.eigh(c); c = (V * np.maximum(v, 1e-4)) @ V.T; d = np.sqrt(np.diag(c)); return c / np.outer(d, d)


class Process:
    """Spread by hour and cloud, AR(1) link, free correlations, and the two-state day regime."""
    def __init__(self, D, hours):
        d = D[D.eligible]; x = (d.y - d.mu) / d.w; self.hours = list(hours)
        s = np.sqrt((x ** 2).groupby(d.hour).mean()).reindex(self.hours); self.s = s.rolling(3, center=True, min_periods=1).mean()
        la = np.log(np.abs(x / d.hour.map(self.s)).clip(lower=1e-3)); c = d.w8_tcdc_mean - d.groupby("hour").w8_tcdc_mean.transform("mean")
        self.g, self.c0 = float((la * c).sum() / (c ** 2).sum()), float(d.w8_tcdc_mean.mean()); self.k = 1.0
        self.k = float(np.sqrt(np.mean((x / self.sigma(d)) ** 2)))
        Z = self.z(D); a, b = Z[:, :-1].ravel(), Z[:, 1:].ravel(); ok = ~np.isnan(a + b)
        self.phi = float(np.clip((a[ok] * b[ok]).sum() / (a[ok] ** 2).sum(), 0, .995))
        n = len(self.hours); self.R_ou = self.phi ** np.abs(np.subtract.outer(range(n), range(n))); self.R_free = corr_psd(Z)
        d2 = D.assign(tz=np.where(D.eligible, tree_z(D.y.to_numpy(), D[[f"q{j}" for j in range(5)]].to_numpy()), np.nan))
        self.R_tree = corr_psd(d2.pivot(index="target_date", columns="hour", values="tz").reindex(columns=self.hours).to_numpy())
        q, m, _ = self.day_energy(D)
        nll = lambda t: -self.filter(q, m, np.exp(t[:2]), 1 / (1 + np.exp(-t[2:])))[1]
        r = min((minimize(nll, t0, method="Nelder-Mead", options=dict(maxiter=3000)) for t0 in ([-.4, .4, 2, 2], [-.2, .7, 3, 1], [-.7, .2, 1, 3])), key=lambda r: r.fun)
        self.rs, self.rp = np.exp(r.x[:2]), 1 / (1 + np.exp(-r.x[2:]))

    def sigma(self, d): return d.hour.map(self.s).to_numpy() * np.exp(self.g * (d.w8_tcdc_mean - self.c0)).to_numpy() * self.k

    def z(self, D):
        v = np.where(D.eligible, (D.y - D.mu) / D.w / self.sigma(D), np.nan)
        return D.assign(v=v).pivot(index="target_date", columns="hour", values="v").reindex(columns=self.hours).to_numpy()

    def day_energy(self, D):
        """Mean squared innovation-scaled error per day on a complete calendar; missing days carry no information."""
        Z = self.z(D); days = pd.DatetimeIndex(sorted(D.target_date.unique())); q, m, raw = [], [], []
        for r in Z:
            i = np.flatnonzero(~np.isnan(r)); m.append(len(i))
            q.append(r[i] @ np.linalg.solve(self.R_ou[np.ix_(i, i)], r[i]) if len(i) else 0.); raw.append(np.mean(r[i] ** 2) if len(i) else np.nan)
        cal = pd.date_range(days[0], days[-1]); f = lambda v, fill: pd.Series(v, days).reindex(cal).fillna(fill)
        return f(q, 0).to_numpy(), f(m, 0).to_numpy(), pd.Series(raw, days).reindex(cal)

    @staticmethod
    def filter(q, m, s, p):
        T = np.array([[p[0], 1 - p[0]], [1 - p[1], p[1]]]); pi = np.array([1 - p[1], 1 - p[0]]); pi = pi / pi.sum(); f, L, out = pi, 0., []
        for a, n in zip(q, m):
            pr = f @ T; e = -n * np.log(s) - a / (2 * s ** 2); w = pr * np.exp(e - e.max()); L += np.log(w.sum()) + e.max(); f = w / w.sum(); out.append(f)
        return np.array(out), L

    def states(self, D):
        """Per target day: adaptive multiplier and P(state), both using errors up to T-2 only."""
        q, m, raw = self.day_energy(D); cal = raw.index; lam = .5 ** (1 / 14); e, ew = 1., []
        for v in raw: e = e if np.isnan(v) else lam * e + (1 - lam) * v; ew.append(e)
        T = np.array([[self.rp[0], 1 - self.rp[0]], [1 - self.rp[1], self.rp[1]]]); f = self.filter(q, m, self.rs, self.rp)[0] @ T @ T
        return pd.Series(np.sqrt(ew), cal).shift(2).fillna(1.), pd.DataFrame(f, cal).shift(2)


def simulate(P, D, days, seed):
    """{entrant: array (days, N, hours)}; the same normal draws are shared by all entrants."""
    ad, st = P.states(D); G = dict(tuple(D[D.target_date.isin(days)].groupby("target_date"))); n = len(P.hours); I = np.eye(n)
    L = {"independent": I, "ou": np.linalg.cholesky(P.R_ou), "copula": np.linalg.cholesky(P.R_free), "tree_copula": np.linalg.cholesky(P.R_tree)}; L["ou_adaptive"] = L["ou_regime"] = L["ou"]
    out = {k: np.empty((len(days), N, n)) for k in LABEL}; rng = np.random.default_rng(seed)
    for i, d in enumerate(days):
        g = G[d].sort_values("hour"); sd = P.sigma(g) * g.w.to_numpy(); mu, cap = g.mu.to_numpy(), g.cap.fillna(np.inf).to_numpy(); E = rng.standard_normal((N, n)); u = rng.random(N)
        p0 = st[0].get(d, np.nan); reg = np.where(u < (0.5 if np.isnan(p0) else p0), *P.rs)[:, None]
        for k in LABEL:
            Z = E @ L[k].T
            Y = tree_inv(Z, g[[f"q{j}" for j in range(5)]].to_numpy()) if k == "tree_copula" else mu + sd * Z * (ad.get(d, 1.) if k == "ou_adaptive" else reg if k == "ou_regime" else 1.)
            out[k][i] = np.clip(Y, 0, cap)
    return out


def crps(x, y):
    x = np.sort(x); n = len(x); return np.abs(x - y).mean() - (x * (2 * np.arange(1, n + 1) - n - 1)).sum() / n ** 2


def scores(S, Y):
    n = Y.shape[1]; iu = np.triu_indices(n, 1); wt = 1 / (iu[1] - iu[0]); wt = wt / wt.sum(); rows = []
    for X, y in zip(S, Y):
        r = dict(energy=cdist(X, y[None]).mean() - pdist(X).sum() / len(X) ** 2,
                 variogram=(wt * (np.sqrt(np.abs(y[iu[0]] - y[iu[1]])) - np.sqrt(np.abs(X[:, iu[0]] - X[:, iu[1]])).mean(0)) ** 2).sum(), hourly_crps=np.mean([crps(X[:, h], y[h]) for h in range(n)]))
        for k, a, b in (("mean", X.mean(1), y.mean()), ("ramp", np.abs(np.diff(X, axis=1)).max(1), np.abs(np.diff(y)).max())):
            lo, hi = np.quantile(a, [.1, .9]); r.update({f"{k}_crps": crps(a, b), f"{k}_cover80": float(lo <= b <= hi), f"{k}_width80": hi - lo, f"{k}_below": float(b < lo)})
        rows.append(r)
    return pd.DataFrame(rows)


def run(cfg):
    warnings.filterwarnings("ignore"); D = centre_and_quantiles(cfg); H = cfg["daylight_hours"]; tab, cmp, info = [], [], {}
    for per, fitb in (("valid", ["fold"]), ("test", ["fold", "valid"])):
        P = Process(D[D.block.isin(fitb)], H); hist = D[D.block.isin([*fitb, per])]; g = D[(D.block == per) & D.eligible].groupby("target_date").size(); days = list(g[g == len(H)].index)
        S = simulate(P, hist, days, cfg["seed"]); Y = hist.pivot(index="target_date", columns="hour", values="y").loc[days, H].to_numpy()
        R = dict(zip(S, joblib.Parallel(n_jobs=6)(joblib.delayed(scores)(v, Y) for v in S.values())))
        for k, r in R.items():
            tab.append(dict(period=per, model=k, label=LABEL[k], n_days=len(days), **r.mean()))
            if k != "independent":
                for m in ("energy", "variogram", "hourly_crps", "mean_crps", "ramp_crps"):
                    z = paired_bootstrap(pd.Series(days), R["independent"][m], r[m], 7, cfg["bootstrap"]["reps"], cfg["seed"], .95); cmp.append(dict(period=per, model=k, score=m, gain=z["mean_diff_mw"], lo=z["lo"], hi=z["hi"], gain_share=z["mean_diff_mw"] / R["independent"][m].mean()))
        info[per] = dict(phi=P.phi, half_life_hours=float(np.log(.5) / np.log(P.phi)), cloud_effect_per_10pct=float(np.exp(10 * P.g) - 1), regime_scale=P.rs.tolist(), regime_stay=P.rp.tolist(), n_days=len(days))
        if per == "test":
            rows = [dict(target_date=d, model=k, actual_mean=Y[i].mean(), actual_ramp=np.abs(np.diff(Y[i])).max(), **{f"mean_q{q}": np.quantile(S[k][i].mean(1), q / 100) for q in (10, 50, 90)}, **{f"ramp_q{q}": np.quantile(np.abs(np.diff(S[k][i], axis=1)).max(1), q / 100) for q in (10, 50, 90)}) for i, d in enumerate(days) for k in ("independent", "ou", "copula", "ou_adaptive")]
            pd.DataFrame(rows).to_csv(ART / "tables/paths_daily.csv", index=False, float_format="%.1f")
    T = pd.DataFrame(tab); v = T[T.period == "valid"].set_index("model").energy; cand = v.drop("ou_regime") if v.ou_regime >= min(v.ou, v.ou_adaptive) else v
    T["selected"] = T.model == cand.idxmin(); T["regime_kept"] = "ou_regime" in cand; T.to_csv(ART / "tables/paths_scores.csv", index=False); pd.DataFrame(cmp).to_csv(ART / "tables/paths_vs_independent.csv", index=False)
    json.dump(dict(selected=cand.idxmin(), regime_kept="ou_regime" in cand, paths=N, **info), open(ART / "paths.json", "w"), indent=1); print("selected", cand.idxmin())
