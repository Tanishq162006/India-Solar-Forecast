"""Read-only access to the saved results described in docs/data_dictionary.md."""
import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
RULES = {  # simple rules: (name, plain description)
    "persistence": ("Repeat the last known day", "the reading at the same hour on the last known day"),
    "median7": ("Middle of the last 7 days", "the middle value of the last seven known days at each hour"),
    "scaled_persistence": ("Last 7 days, rescaled", "the middle value of the last seven known days at each hour, scaled by how "
                                                    "the last known day compared with that week"),
}
MODELS = {
    "ridge_lag": "Linear model, past output only",
    "ridge_wx": "Linear model + NOAA weather",
    "hgb_lag": "Boosted trees, past output only",
    "hgb_wx": "Boosted trees + NOAA weather",
    "hgb_wx8": "Boosted trees + weather at 8 places",
    "winner": "Chosen model",
    "winner_monthly": "Chosen model, refitted monthly",
}
QUANTILES = {"10": 0.1, "20": 0.2, "33": 1 / 3, "50": 0.5, "90": 0.9}
FLAGS = {
    "negative": "Below zero",
    "night_implausible": "Far too high for night",
    "stuck": "Stuck (repeats its neighbour exactly)",
    "spike": "Spike far above recent days",
}
REQUIRED = ["target_ts", "target_date", "hour", "issue_ts", "daylight", "y_raw", "eligible"]


class Halt(Exception):
    """Ends a page after its message has been shown; app.py catches it."""


def art_dir():
    """Results with corrected timing; the original run stays in artifacts/ and is not displayed."""
    return Path(os.environ.get("ISF_ARTIFACTS") or ROOT / "artifacts" / "corrected")


def blind_dir():
    """The blind test's folder, or None until its summary, which is written last, exists."""
    p = art_dir().parent / "blind"
    return p if (p / "summary.json").is_file() else None


def weather_dir():
    return Path(os.environ.get("ISF_WEATHER") or ROOT / "data" / "weather")


def docs_dir():
    return Path(os.environ.get("ISF_DOCS") or ROOT / "docs")


# ---- loading
@st.cache_data(show_spinner=False)
def _read(path, mtime_ns, size):
    p = Path(path)
    if p.suffix == ".parquet":
        return pd.read_parquet(p)
    if p.suffix == ".json":
        return json.loads(p.read_text())
    return pd.read_csv(p) if p.suffix == ".csv" else p.read_text()


def _load(p):
    if not p.is_file():
        return None
    s = p.stat()
    try:
        return _read(str(p), s.st_mtime_ns, s.st_size)
    except Exception as e:  # half-written or damaged file: explain it, do not crash
        st.warning(f"`{p.name}` could not be read ({type(e).__name__}), so it is treated as missing.")
        return None


def _checked(p, need):
    t = _load(p)
    if t is None or t.empty:
        return None
    lost = [c for c in need if c not in t]
    if lost:
        st.warning(f"`{p.name}` lacks {', '.join(lost)}, so it is treated as missing.")
        return None
    return t.copy()


def table(stem, need=(), blind=False):
    """A results table, or None if it is missing, empty or lacks the needed columns."""
    d = blind_dir() if blind else art_dir()
    return None if d is None else _checked(d / "tables" / f"{stem}.csv", need)


def doc(name, need=()):
    """A table or text file from docs/, or None."""
    p = docs_dir() / name
    return _checked(p, need) if p.suffix == ".csv" else _load(p)


def missing(what, file):
    st.info(f"{what}: not available yet (`{file}` is missing).", icon=":material/hourglass_empty:")


def record(name="summary", blind=False):
    """A JSON record from the results folder, or {}."""
    d = blind_dir() if blind else art_dir()
    s = None if d is None else _load(d / f"{name}.json")
    return s if isinstance(s, dict) else {}


def _tidy(df):
    df = df.copy()
    for c in df.columns:
        if c.endswith(("_ts", "_utc")):
            df[c] = pd.to_datetime(df[c], utc=c.endswith("_utc"))
    df["target_date"] = pd.to_datetime(df["target_date"]).dt.date
    for c in ["daylight", "eligible", "implausible", *FLAGS]:
        if c in df:
            df[c] = df[c].fillna(False).astype(bool)
    return df


def _thin(df, need=4):
    """Rows whose day has fewer than `need` of the seven days T-8..T-2 with seven usable daylight readings.
    Days before the first row are taken as usable. Same rule as docs/blind_test_plan.md."""
    bad = df.implausible if "implausible" in df else df.y_raw.isna()
    n = (df.daylight & ~bad & df.y_raw.notna()).groupby(df.target_date).sum()
    ok = pd.Series((n >= 7).astype(float).to_numpy(), pd.to_datetime(n.index)).asfreq("D", fill_value=0.0)
    ok = pd.concat([pd.Series(1.0, pd.date_range(end=ok.index[0] - pd.Timedelta(days=1), periods=8)), ok])
    have = ok.shift(2).rolling(7, min_periods=1).sum()
    return pd.to_datetime(df.target_date).map(have).lt(need)


def predictions(stop=True):
    """Hourly forecasts of the earlier test and, once scored, the blind test (corrected timing), told apart by `test`.
    None, or a message and the end of the page, if there are none."""
    df = _load(art_dir() / "test_predictions.parquet")
    if df is None:
        df = _load(art_dir() / "test_predictions.csv")
    parts, lost = [], []
    for name, d in (("early", df), ("blind", _load(blind_dir() / "predictions.parquet") if blind_dir() else None)):
        gone = [] if d is None else [c for c in REQUIRED if c not in d]
        lost += gone
        if d is None or d.empty or gone:
            continue
        d = _tidy(d[[c for c in d if not c.endswith("@original")]].rename(columns=lambda c: c.removesuffix("@corrected"))).assign(test=name)
        d["counts"] = d.daylight & d.eligible & d.y_raw.notna()
        if name == "blind":
            for c in ("has_weather", "availability_evidenced"):
                if c in d:
                    d["counts"] &= d[c].fillna(False).astype(bool)
            d["counts"] &= ~_thin(d)
        parts.append(d)
    if not parts:
        if not stop:
            return None
        if lost:
            st.error(f"The forecasts file lacks {', '.join(lost)}, so this page cannot be shown.")
        else:
            missing("Hourly forecasts for the test period", "test_predictions.parquet")
        raise Halt
    return pd.concat(parts, ignore_index=True).drop_duplicates("target_ts", keep="last").sort_values("target_ts").reset_index(drop=True)


@st.cache_data(show_spinner=False)
def _site_sunlight(path, mtime_ns):
    """Hourly forecast sunlight at the three main places, averaged over the hour that starts at each label."""
    from isf import ROOT as R, load_config
    from isf.features import hourly_table
    cfg = load_config(R / "config" / "experiment_corrected.yaml")
    h = hourly_table(cfg, pd.read_parquet(path))
    w = h[h.site.isin(cfg["weather"]["sites_primary"])].pivot(index="target_ts", columns="site", values="dswrf_c").add_prefix("sun_")
    w.insert(0, "sun_forecast", w.mean(axis=1, skipna=False))
    return w.reset_index()


def sunlight(day):
    """Hourly sunlight for one day: the results table, else the stored weather forecast (no satellite values), else None."""
    t = table("sunlight_hourly", ["target_date", "hour", "sun_forecast", "sun_satellite"])
    if t is not None:
        t = t[pd.to_datetime(t.target_date).dt.date == day]
    if t is None or t.empty:
        p = weather_dir() / "blind_hourly.parquet"
        if not p.is_file():
            return None
        try:
            t = _site_sunlight(str(p), p.stat().st_mtime_ns)
        except Exception as e:  # damaged or half-written file
            st.warning(f"`{p.name}` could not be read ({type(e).__name__}), so it is treated as missing.")
            return None
        t = t[t.target_ts.dt.date == day].assign(hour=lambda d: d.target_ts.dt.hour, sun_satellite=np.nan)
    return None if t.empty else t.sort_values("hour")


# ---- meaning
def baseline():
    b = record().get("baseline")
    return b.removeprefix("p__") if isinstance(b, str) else "median7"


def name(model):
    if model.endswith(("@original", "@corrected")):
        m, v = model.split("@")
        return name(m) + (", original timing" if v == "original" else "")
    if model == baseline():
        return "Simple rule"
    return RULES[model][0] if model in RULES else MODELS.get(model, str(model))


def rule_text():
    b = baseline()
    return RULES[b][1] if b in RULES else "the reference forecast"


def complete(rows, model, suffixes=("10", "90")):
    """True if the model has a point forecast and the given quantiles for every daylight hour in rows."""
    cols = [f"p__{model}", *(f"q__{model}__{s}" for s in suffixes)]
    d = rows[rows.daylight]
    return len(d) > 0 and all(c in rows for c in cols) and bool(d[cols].notna().all(axis=None))


def headline(rows):
    """Weather model if it covers the rows, else past output only, else None."""
    return next((m for m in ("hgb_wx", "hgb_lag") if complete(rows, m)), None)


def scored(df):
    return df[df.daylight & df.eligible & df.y_raw.notna()]


def flag_text(row):
    t = "; ".join(t for c, t in FLAGS.items() if bool(row.get(c, False)))
    return t or ("No usable reading" if pd.isna(row["y_raw"]) else "" if row["eligible"] else "Left out of scoring")


def typical_day(df):
    """The day whose forecast error is the median one, so the page does not open on a flattering example."""
    s = df[df.counts & (df.test == df.test.iloc[-1])]
    p = s.p__hgb_wx if "p__hgb_wx" in s else s.get("p__hgb_lag")
    if p is None or s.empty:
        return None
    g = (p - s.y_raw).abs().groupby(s.target_date).agg(["mean", "count"])
    g = g[g["count"] == g["count"].max()]["mean"].dropna()
    return None if g.empty else (g - g.median()).abs().idxmin()


def pick_day(df, key):
    """Date picker limited to the stored days; the choice follows the reader between pages."""
    days = sorted(df.target_date.unique())
    start = st.session_state.get("day") or typical_day(df)
    if start not in days:
        start = days[-1]
    d = st.date_input("Day", start, min_value=days[0], max_value=days[-1], key=key, format="YYYY-MM-DD")
    if d not in days:
        st.warning("No saved forecast exists for that date.")
        raise Halt
    st.session_state["day"] = d
    return d


def interval(boot, a, b, block=7):
    """Paired comparison a -> b as a dict (positive = b has the lower error), or None."""
    if boot is None:
        return None
    r = boot[(boot.a == a) & (boot.b == b) & (boot.block_days == block)].dropna(subset=["mean_diff_mw", "lo", "hi"])
    return None if r.empty else r.iloc[0].to_dict()


def differs(t, by):
    """True if the 'all' and 'common' rows of a results table disagree for a model present in both."""
    w = t.pivot_table(index=["model", *by], columns="rows_set", values="mae", observed=True)
    return {"all", "common"} <= set(w) and not np.allclose(*w[["all", "common"]].dropna().to_numpy().T)


# ---- one shape for either test
@dataclass
class Test:
    """The test that leads every page: the blind test once it is scored, before that January-June 2025."""
    blind: bool
    span: str
    rows: pd.DataFrame | None  # scored daylight hours
    boot: pd.DataFrame | None
    points: pd.DataFrame | None
    quant: pd.DataFrame | None

    @property
    def name(self):
        return "blind test" if self.blind else "test"


def dates(d):
    a, b = d.target_date.min(), d.target_date.max()
    return f"{a:%-d %B}{'' if a.year == b.year else f' {a.year}'} to {b:%-d %B %Y}"


def _corrected(t, *cols):
    """Rows about corrected timing only, with the marker removed from model names."""
    if t is None:
        return None
    t = t[~t[list(cols)].apply(lambda s: s.str.endswith("@original")).any(axis=1)].copy()
    for c in cols:
        t[c] = t[c].str.removesuffix("@corrected")
    return t


BOOT, POINT, QUANT = ["a", "b", "block_days", "mean_diff_mw", "lo", "hi", "skill"], ["rows_set", "model", "mae"], ["model", "calibrated", "coverage80", "width80_mean", "pinball_mean"]


def test(df, which=None):
    """Results of the leading test, or of the one named by `which` ('blind' or 'early')."""
    blind = which == "blind" if which else blind_dir() is not None
    d = None if df is None else df[df.test == ("blind" if blind else "early")]
    d = None if d is None or d.empty else d
    boot, pts, q = (table(n, c, blind) for n, c in (("bootstrap", BOOT), ("point_metrics", POINT), ("quantile_metrics", QUANT)))
    if blind:
        boot, pts = _corrected(boot, "a", "b"), _corrected(pts, "model")
        q = q[q.variant == "corrected"] if q is not None and "variant" in q else q
    elif pts is not None and "hours" in pts:
        pts = pts[pts.hours == "daylight"]
    return Test(blind, "" if d is None else dates(d), None if d is None else d[d.counts], boot, pts, q)


def quarters(points):
    """Lead over the simple rule by quarter, for the chosen model as fixed on 2024 data and refitted monthly; None if not stored."""
    if points is None or not {"skill", "n_days"} <= set(points):
        return None
    t = points[points.rows_set.str.fullmatch(r"\d{4}Q[1-4]") & points.model.isin(["winner", "winner_monthly"])]
    if not {"winner", "winner_monthly"} <= set(t.model):
        return None
    w = t.pivot_table(index="rows_set", columns="model", values="skill").dropna().join(t.drop_duplicates("rows_set").set_index("rows_set").n_days)
    span = pd.PeriodIndex(w.index, freq="Q")
    w["partial"] = w.n_days < 0.75 * (span.end_time - span.start_time).days
    w["label"] = [f"Q{p.quarter} {p.year}" for p in span]
    return w.reset_index(drop=True)


def refit_skill(points):
    """Overall lead of the monthly-refitted model over the simple rule, or None."""
    if points is None or "skill" not in points:
        return None
    s = points[(points.rows_set == "all") & (points.model == "winner_monthly")].skill
    return None if s.empty else float(s.iloc[0])


def reliability(rows, model):
    """Share of scored readings below each stated level, before and after adjustment."""
    out = []
    for pre, k in (("qraw", False), ("q", True)):
        for q, t in QUANTILES.items():
            c = f"{pre}__{model}__{q}"
            if c in rows and rows[c].notna().any():
                x = rows.dropna(subset=[c])
                out.append(dict(model=model, calibrated=k, nominal=t, empirical=float((x.y_raw <= x[c]).mean())))
    return pd.DataFrame(out) if out else None


def errors_by(rows, key, models):
    """Average error by hour or month, in the shape of the stored tables."""
    k = rows.hour if key == "hour" else pd.to_datetime(rows.target_date).dt.strftime("%Y-%m")
    return pd.concat([(rows[f"p__{m}"] - rows.y_raw).abs().groupby(k).mean().rename("mae").rename_axis(key).reset_index().assign(model=m, rows_set="common")
                      for m in models if f"p__{m}" in rows], ignore_index=True)
