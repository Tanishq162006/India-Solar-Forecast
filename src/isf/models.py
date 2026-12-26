"""Model ladder: ridge per hour and gradient-boosted quantiles, both on the target scaled by the
trailing 7-day daylight mean, with identical grids for lag-only and weather variants."""
import itertools
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

RIDGE_GRID = [{"alpha": a} for a in (1, 3, 10, 30, 100, 300, 1000, 3000)]
HGB_GRID = [dict(learning_rate=0.05, max_iter=n, max_leaf_nodes=l, min_samples_leaf=m)
            for n, l, m in itertools.product((100, 200), (4, 7, 15), (60, 150))]


class HourlyRidge:
    """min ||y/S - Xb||^2 + alpha ||b||^2, one regression per hour, predictors standardised on training rows."""
    def __init__(self, alpha): self.alpha = alpha

    def fit(self, X, z, hour, weight=None):
        self.cols_ = [c for c in X if not c.startswith("x_hour")]
        self.m_ = {}
        for h in np.unique(hour):
            i = hour == h
            self.m_[h] = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(), Ridge(self.alpha)).fit(X.loc[i, self.cols_], z[i])
        return self

    def predict(self, X, hour):
        out = np.full(len(X), np.nan)
        for h, m in self.m_.items():
            i = hour == h
            if i.any(): out[i] = m.predict(X.loc[i, self.cols_])
        return out


class QuantileHGB:
    def __init__(self, q, seed, **p): self.q, self.seed, self.p = q, seed, p

    def fit(self, X, z, hour, weight=None):
        self.cols_ = list(X)
        self.m_ = HistGradientBoostingRegressor(loss="quantile", quantile=self.q, early_stopping=False, random_state=self.seed, **self.p).fit(X, z, sample_weight=weight)
        return self

    def predict(self, X, hour): return self.m_.predict(X[self.cols_])


def fit(model, D, cols):
    """D: training rows. Weight = scale, so the scaled absolute loss equals the MW loss."""
    return model.fit(D[cols], (D.y / D.scale).to_numpy(), D.hour.to_numpy(), (D.scale / D.scale.mean()).to_numpy())


def predict_mw(model, D):
    return model.predict(D, D.hour.to_numpy()) * D.scale.to_numpy()


def rearrange(Q):
    """Monotone rearrangement: sort quantile forecasts within each row (columns in increasing level)."""
    return np.sort(np.asarray(Q, float), axis=1)


def local_width(D):
    """Normaliser for calibration residuals; small at the edges of the day."""
    return np.maximum(D.med7, 0.05 * D.scale).to_numpy()


def calibration_shift(y, qhat, width, tau):
    """Split-conformal one-sided shift: the ceil((n+1)tau)-th smallest normalised residual."""
    r = np.sort((np.asarray(y) - np.asarray(qhat)) / width)
    k = int(np.ceil((len(r) + 1) * tau)) - 1
    return float(r[min(max(k, 0), len(r) - 1)])
