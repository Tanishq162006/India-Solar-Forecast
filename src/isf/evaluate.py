"""Point, quantile and scheduling metrics; paired moving-block bootstrap over days."""
import numpy as np, pandas as pd


def pinball(y, q, tau):
    d = np.asarray(y, float) - np.asarray(q, float)
    return np.maximum(tau * d, (tau - 1) * d)


def point_metrics(d, col):
    e = d[col] - d.y_raw
    o = d.sort_values("target_ts")
    step = (o.target_ts.diff() == pd.Timedelta(hours=1)) & (o.target_date == o.target_date.shift())
    ramp = (o[col].diff() - o.y_raw.diff())[step]
    return dict(n=len(d), n_days=d.target_date.nunique(), mae=e.abs().mean(), rmse=np.sqrt((e**2).mean()), bias=e.mean(), ramp_mae=ramp.abs().mean())


def block_indices(n, block, reps, rng):
    """Moving-block bootstrap day indices, shape (reps, n)."""
    if not 1 <= block <= n: raise ValueError("bad block length")
    k = int(np.ceil(n / block))
    s = rng.integers(0, n - block + 1, size=(reps, k))
    return (s[:, :, None] + np.arange(block)).reshape(reps, -1)[:, :n]


def paired_bootstrap(dates, loss_a, loss_b, block, reps, seed, level=0.95):
    """CI for mean(loss_a) - mean(loss_b) and skill 1 - mean_b/mean_a. Whole days are resampled, so
    within-day dependence is kept. Dates are calendar-sorted; missing days are simply absent."""
    g = pd.DataFrame({"d": np.asarray(dates), "a": np.asarray(loss_a, float), "b": np.asarray(loss_b, float)}).groupby("d").agg(a=("a", "sum"), b=("b", "sum"), n=("a", "size"))
    a, b, n = (g[c].to_numpy(float) for c in "abn")
    ix = block_indices(len(g), block, reps, np.random.default_rng(seed))
    A, B, N = a[ix].sum(1), b[ix].sum(1), n[ix].sum(1)
    q = [(1 - level) / 2, (1 + level) / 2]
    dlo, dhi = np.quantile((A - B) / N, q)
    slo, shi = np.quantile(1 - B / A, q)
    return dict(block_days=block, mean_diff_mw=(a.sum() - b.sum()) / n.sum(), lo=dlo, hi=dhi, skill=1 - b.sum() / a.sum(), skill_lo=slo, skill_hi=shi, reps=reps, n_days=len(g))


def dm_hac(dates, loss_a, loss_b, lags=7):
    """Diebold-Mariano statistic on daily mean loss differences with Newey-West variance."""
    d = pd.Series(np.asarray(loss_a) - np.asarray(loss_b)).groupby(np.asarray(dates)).mean().to_numpy()
    n, u = len(d), d - d.mean()
    v = u @ u / n + 2 * sum((1 - l / (lags + 1)) * (u[l:] @ u[:-l]) / n for l in range(1, lags + 1))
    from scipy.stats import norm
    t = d.mean() / np.sqrt(v / n)
    return dict(dm_t=t, dm_p=2 * norm.sf(abs(t)), hac_lags=lags)
