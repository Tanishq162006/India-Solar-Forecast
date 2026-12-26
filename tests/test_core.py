import json, subprocess, sys
import numpy as np, pandas as pd, pytest
from conftest import ROOT
from isf import load_config
from isf.data import flag_targets, load_raw, parse_rows
from isf.evaluate import block_indices, paired_bootstrap, pinball
from isf.features import LeakageError, assert_asof, build_lag_features, cos_zenith, issue_time, latest_usable_day, weather_features
from isf.models import calibration_shift, rearrange
from isf.scheduling import allocate, loss_components, optimal_quantile

CFG = load_config()
HDR = ("Timestamp", "Demand (MW)", "Wind (MW)", "Solar (MW)", "Total Generation (MW)")


def synth(days=40, start="2024-01-01"):
    ix = pd.date_range(start, periods=24 * days, freq="h")
    rng = np.random.default_rng(0)
    y = 40000 * np.clip(np.sin((ix.hour - 5.5) / 13.5 * np.pi), 0, None) * rng.uniform(.8, 1, len(ix)) + rng.uniform(1, 50, len(ix))
    t = pd.DataFrame({"solar_mw": np.asarray(y)}, index=ix)
    return t.join(flag_targets(t.solar_mw, CFG))


# --- parsing and audit
def test_workbook():
    d = load_raw()
    assert len(d) == 12984 and d.attrs["footer_rows"] == 6
    assert (d.solar_mw < 0).sum() == 499 and (d.solar_mw == 0).sum() == 202
    assert d.solar_mw.min() == -69.76 and d.solar_mw.max() == 64701.19

def test_parser_is_strict():
    ok = ("01-02-2024 00:00:00", 1, 2, 3, 4)
    d, foot = parse_rows([HDR, ok, ("Minimum", 0, 0, 0, 0)])
    assert d.index[0] == pd.Timestamp("2024-02-01") and len(foot) == 1      # day first
    for bad in [("2024/02/01", 1, 2, 3, 4), ("Median", 1, 2, 3, 4), (None, 1, 2, 3, 4)]:
        with pytest.raises(ValueError): parse_rows([HDR, bad])
    with pytest.raises(ValueError): parse_rows([HDR, ("Sum", 0, 0, 0, 0), ok])

def test_flags_are_causal_and_catch_faults():
    t = synth(); y = t.solar_mw.copy()
    y["2024-01-30 02:00"] = 49000; y["2024-01-31 11:00"] = y["2024-01-31 12:00"] = 1365.25; y["2024-02-01 06:00"] = 30000
    f = flag_targets(y, CFG)
    assert f.night_implausible["2024-01-30 02:00"] and f.stuck["2024-01-31 11:00"] and f.spike["2024-02-01 06:00"]
    assert f.implausible.sum() == 4 + t.implausible.sum()
    cut = flag_targets(y[:"2024-01-30"], CFG)
    pd.testing.assert_frame_equal(cut, f[:"2024-01-30"])


# --- timing and leakage
def test_issue_and_latest_day():
    assert issue_time("2024-07-02", CFG) == pd.Timestamp("2024-07-01 18:00")
    assert latest_usable_day("2024-07-02", CFG) == pd.Timestamp("2024-06-30")
    assert latest_usable_day("2024-07-02", {**CFG, "reporting_lag_hours": 19}) == pd.Timestamp("2024-06-29")

def test_future_data_cannot_change_features():
    t = synth(); a = build_lag_features(t, CFG, first="2024-02-05", last="2024-02-05")
    u = t.copy(); u.loc["2024-02-04":, "solar_mw"] = 1e9                     # day D and later
    b = build_lag_features(u, CFG, first="2024-02-05", last="2024-02-05")
    pd.testing.assert_frame_equal(a, b)
    u = t.copy(); u.loc["2024-02-03", "solar_mw"] *= .5                      # day D-1 must matter
    assert not a.x_lag2.equals(build_lag_features(u, CFG, first="2024-02-05", last="2024-02-05").x_lag2)

def test_injected_leak_is_rejected():
    f = build_lag_features(synth(), CFG, first="2024-02-05", last="2024-02-06")
    leaky = f.latest_obs_ts + pd.Timedelta(hours=13)          # a reading from day D itself, before issue but unpublished
    with pytest.raises(LeakageError): assert_asof(leaky, f.issue_ts, CFG["reporting_lag_hours"])

def test_rolling_feature_values():
    t = synth(); f = build_lag_features(t, CFG, first="2024-02-05", last="2024-02-05").set_index("hour")
    y = t.solar_mw; want = np.median([y[pd.Timestamp("2024-02-05 12:00") - pd.Timedelta(days=k)] for k in range(2, 9)])
    assert f.med7[12] == pytest.approx(want)
    assert f.x_lag2[12] * f.scale[12] == pytest.approx(y["2024-02-03 12:00"])
    assert f.b_persistence[12] == pytest.approx(y["2024-02-03 12:00"])

def test_missing_or_partial_last_day():
    t = synth(); full = build_lag_features(t, CFG, first="2024-02-05", last="2024-02-05")
    u = t.copy(); u.loc["2024-02-03", "implausible"] = True                  # whole day D-1 unusable
    f = build_lag_features(u, CFG, first="2024-02-05", last="2024-02-05")
    assert f.b_scaled_persistence.notna().all() and np.allclose(f.b_scaled_persistence, f.b_median7)
    u = t.copy(); u.loc["2024-02-03 13:00":"2024-02-03 17:00", "implausible"] = True   # afternoon lost
    f = build_lag_features(u, CFG, first="2024-02-05", last="2024-02-05")
    assert f.x_day_last[0] == pytest.approx(full.x_day_last[0], abs=.08)     # naive mean of the morning would be far off

def test_weather_reference_uses_only_past_runs():
    ts = [d + pd.Timedelta(hours=h) for d in pd.date_range("2024-03-01", periods=20) for h in range(5, 20)]
    h = pd.concat([pd.DataFrame(dict(target_ts=ts, site=s, dswrf_c=np.arange(len(ts), dtype=float), dswrf_prev=0., dswrf_next=0., tcdc=50., t2m_c=30.)) for s in ("a", "b")])
    A = weather_features(CFG, ["a", "b"], "w_", h).set_index("target_ts")
    h2 = h.copy(); h2.loc[h2.target_ts >= "2024-03-15", "dswrf_c"] = 9e9
    B = weather_features(CFG, ["a", "b"], "w_", h2).set_index("target_ts")
    pd.testing.assert_frame_equal(A[:"2024-03-14"], B[:"2024-03-14"])
    T = pd.Timestamp("2024-03-12 12:00")
    ref = np.mean([h[(h.site == "a") & (h.target_ts == T - pd.Timedelta(days=k))].dswrf_c.iloc[0] for k in range(2, 9)])
    assert A.w_dswrf_rel[T] == pytest.approx(A.w_dswrf_c_mean[T] - ref)

def test_solar_geometry():
    ts = pd.date_range("2024-06-21", periods=24 * 60, freq="min")
    z = cos_zenith(ts, 23.0, 72.6)
    assert abs((ts[np.argmax(z)] - pd.Timestamp("2024-06-21 12:41")).total_seconds()) < 180   # solar noon at 72.6E
    assert z.max() > .999 and z[0] < 0


# --- metrics
def test_pinball_and_rearrangement():
    assert pinball([10], [8], .9)[0] == pytest.approx(1.8) and pinball([8], [10], .9)[0] == pytest.approx(.2)
    q = rearrange([[3, 1, 2]]); assert q.tolist() == [[1, 2, 3]]

def test_quantile_minimises_scheduling_loss():
    y = np.random.default_rng(1).gamma(3, 100, 20001)
    grid = np.linspace(0, 1500, 3001)
    for r in (1, 2, 4):
        L = [sum(loss_components(s, y, r, 1)).mean() for s in grid]
        assert optimal_quantile(r, 1) == pytest.approx(1 / (1 + r))
        assert grid[np.argmin(L)] == pytest.approx(np.quantile(y, 1 / (1 + r)), abs=2)
    s, e = loss_components(10, 7, 4, 1); assert (s, e) == (12, 0)           # scheduled more than delivered = shortfall

def test_allocation():
    s, e = np.array([3., 0]), np.array([0., 5])
    for a, b in [(0, 0), (1, 1), (.5, .5), (.3, .9)]:
        z = allocate(s, e, a, b); np.testing.assert_allclose(z["developer"] + z["buyer_grid"], s + e)
    assert allocate(s, e, 0, 0)["developer"].sum() == 0 and allocate(s, e, 1, 1)["buyer_grid"].sum() == 0
    with pytest.raises(ValueError): allocate(s, e, 1.1, 0)

def test_calibration_shift():
    y = np.arange(1., 100.); assert calibration_shift(y, np.zeros(99), np.ones(99), .9) == 90

def test_bootstrap():
    d = np.repeat(pd.date_range("2025-01-01", periods=60), 13); r = np.random.default_rng(0); a, b = r.random(780) + .2, r.random(780)
    x, y = [paired_bootstrap(d, a, b, 7, 500, 5) for _ in range(2)]
    assert x == y and x["lo"] < x["mean_diff_mw"] < x["hi"] and x["n_days"] == 60
    ix = block_indices(30, 7, 50, np.random.default_rng(0)); assert ix.shape == (50, 30) and (np.diff(ix[:, :7]) == 1).all() and ix.max() < 30


# --- frozen artifacts and CLI
def test_cli_rejects_unknown_step():
    r = subprocess.run([sys.executable, ROOT / "scripts/run_pipeline.py", "nope"], capture_output=True, text=True); assert r.returncode != 0 and "unknown step" in r.stderr

ART = ROOT / "artifacts"
frozen = pytest.mark.skipif(not (ART / "summary.json").exists(), reason="pipeline not run")

@frozen
def test_frozen_predictions():
    P, fr, s = pd.read_parquet(ART / "test_predictions.parquet"), json.load(open(ART / "freeze.json")), json.load(open(ART / "summary.json"))
    assert P.target_date.min() == pd.Timestamp("2025-01-01") and P.target_date.max() == pd.Timestamp("2025-06-24") and len(P) == 175 * 24
    assert pd.Timestamp(fr["fit_dates"][1]) < pd.Timestamp("2024-11-01") and pd.Timestamp(fr["calibration_dates"][1]) < pd.Timestamp("2025-01-01")
    assert_asof(P.latest_obs_ts, P.issue_ts, CFG["reporting_lag_hours"]); assert s["models_sha256"] == fr["models_sha256"]
    raw = load_raw().solar_mw; np.testing.assert_array_equal(P.y_raw, raw[P.target_ts])
    for m in ("hgb_lag", "hgb_wx"):
        if f"q__{m}__10" in P:
            q = P[P[f"q__{m}__10"].notna()][[f"q__{m}__{k}" for k in (10, 20, 33, 50, 90)]].to_numpy(); assert (np.diff(q) >= 0).all() and (q >= 0).all()

@frozen
def test_metrics_reproduce_from_predictions():
    P, M = pd.read_parquet(ART / "test_predictions.parquet"), pd.read_csv(ART / "tables/point_metrics.csv")
    for _, r in M[M.hours == "daylight"].iterrows():
        d = P[P.eligible & P.daylight & (P.has_weather if r.rows_set == "common" else True)]
        assert r.n == len(d) and r.mae == pytest.approx((d["p__" + r.model] - d.y_raw).abs().mean())
    c = M[(M.rows_set == "common") & (M.hours == "daylight")]; assert c.n.nunique() <= 1


# ---------- sunlight chain and model experiment ----------
def test_satellite_hour_alignment():
    """The satellite series must line up with the forecast hours: any one-hour shift has to fit worse."""
    from isf import WX
    p = WX / "satellite.parquet"
    if not p.exists(): pytest.skip("satellite data not fetched")
    s, h = pd.read_parquet(p), pd.read_parquet(WX / "hourly.parquet")
    c = {k: (lambda x: x.dswrf_c.corr(x.sun_satellite))(h.merge(s.assign(target_ts=s.target_ts + pd.Timedelta(hours=k)), on=["target_ts", "site"])) for k in (-1, 0, 1)}
    assert c[0] > max(c[-1], c[1]) + .03 and not s.duplicated(["site", "target_ts"]).any()


def test_satellite_is_never_a_model_input():
    from isf import WX
    from isf.pipeline import columns, dataset
    F = dataset(load_config())
    assert not any("satellite" in c for cols in columns(F).values() for c in cols)


def test_experiment_table_is_consistent():
    from isf import ART
    p = ART / "tables/experiment_leaderboard.csv"
    if not p.exists(): pytest.skip("experiment not run")
    L = pd.read_csv(p); w = L[L.selected]
    assert len(w) == 1 and w.valid_mae.iloc[0] == L.valid_mae.min()          # chosen on validation only
    P = pd.read_parquet(ART / "experiment_predictions.parquet"); old = pd.read_parquet(ART / "test_predictions.parquet").set_index("target_ts")
    assert len(P) == L.n_test.iloc[0] and P.target_ts.is_unique and P.target_ts.min() >= pd.Timestamp("2025-01-01")
    for r in L.itertuples(): assert np.isclose((P[f"{r.model}__{r.features}"] - P.y).abs().mean(), r.test_mae)
    # same data and settings as the frozen study, so these two must reproduce it
    for new, frozen in (("ridge__weather3", "p__ridge_wx"), ("hgb__weather3", "p__hgb_wx")):
        assert np.allclose(P[new], old.loc[P.target_ts, frozen], rtol=1e-6)
