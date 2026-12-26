import json, os, subprocess, sys
import numpy as np, pandas as pd, pytest
from conftest import ROOT
from isf import WX, blind, load_config
from isf.data import load_target, sha256
from isf.features import build_lag_features, hourly_table

COR = load_config(ROOT / "config/experiment_corrected.yaml")
source = pytest.mark.skipif(not blind.SOURCE.exists(), reason="15-minute source not present")


def test_configs_differ_only_in_timing():
    a = load_config(ROOT / "config/experiment.yaml"); b = json.loads(json.dumps(COR))
    assert b["weather"].pop("target_window") == "hour_beginning" and a["weather"].pop("target_window") == "centered" and a == b


def test_hourly_table_centred_is_untouched_and_corrected_averages_two_bins():
    h = pd.read_parquet(WX / "hourly.parquet"); one = h[(h.site == "gujarat") & (h.target_ts.dt.normalize() == "2024-05-05")].sort_values("target_ts")
    assert hourly_table(load_config(ROOT / "config/experiment.yaml"), one) is one
    c = hourly_table(COR, one).set_index("target_ts"); o = one.set_index("target_ts"); t = pd.Timestamp("2024-05-05 11:00"); n = t + pd.Timedelta(hours=1)
    assert np.isclose(c.dswrf_c[t], (o.dswrf_c[t] + o.dswrf_next[t]) / 2) and np.isclose(c.tcdc[t], (o.tcdc[t] + o.tcdc[n]) / 2)
    assert np.isclose(c.dswrf_next[t], (o.dswrf_c[n] + o.dswrf_next[n]) / 2) and not c.isna().any().any()


def test_screen_and_hourly_mean():
    ix = pd.date_range("2025-07-01", periods=96 * 2, freq="15min"); s = pd.Series(np.arange(192.) * 10 + 300, ix).where(ix.hour.isin(range(5, 20)), 0.)
    s["2025-07-01 12:15"] += 30000; s["2025-07-01 09:30"] = np.nan; s["2025-07-01 22:00"] = 5000; s["2025-07-02 10:00":"2025-07-02 10:30"] = 40000.
    c, n = blind.screen(s); h = blind.hourly_mean(c)
    assert n["missing"] == 1 and n["spike"] >= 1 and n["night"] == 1 and n["frozen"] == 3
    assert h[["2025-07-01 12:00", "2025-07-01 09:00", "2025-07-02 10:00"]].isna().all()
    assert np.isclose(h["2025-07-01 14:00"], s["2025-07-01 14:30"])          # linear ramp: the mean is the mid value


@source
def test_new_source_agrees_with_the_workbook_where_they_overlap():
    t, _ = blind.new_target(COR, pd.Timestamp("2024-11-04"), pd.Timestamp("2025-06-24")); o = load_target(COR)
    ok = t.eligible & o.eligible.reindex(t.index) & t.index.hour.isin(COR["daylight_hours"])
    assert ok.sum() > 2800 and (t.solar_mw - o.solar_mw.reindex(t.index))[ok].abs().median() < 100


@source
def test_blind_inputs_cannot_see_the_issue_day_or_later():
    t, _ = blind.new_target(COR, pd.Timestamp("2024-11-04"), pd.Timestamp("2025-01-10")); T = pd.Timestamp("2025-01-08"); u = t.copy()
    u.loc[u.index >= T - pd.Timedelta(days=1), "solar_mw"] *= 5
    a, b = (build_lag_features(x, COR, T, T) for x in (t, u)); pd.testing.assert_frame_equal(a, b)
    u.loc[u.index.normalize() == T - pd.Timedelta(days=2), "solar_mw"] *= 5
    assert not a.equals(build_lag_features(u, COR, T, T))


def test_thin_history_rule():
    ix = pd.date_range("2025-07-01", periods=24 * 20, freq="h"); t = pd.DataFrame({"implausible": False}, ix); t.loc["2025-07-08":"2025-07-11", "implausible"] = True
    ok = blind.usable_history(t, COR); assert pd.Timestamp("2025-07-13") not in ok and pd.Timestamp("2025-07-19") in ok


@pytest.mark.skipif(not (blind.OUT / "summary.json").exists(), reason="blind test not scored yet")
def test_blind_result_matches_its_freeze_record():
    s, f = (json.load(open(blind.OUT / k)) for k in ("summary.json", "freeze.json"))
    assert s["models_sha256"] == f["models_sha256"] == {v: sha256(blind.HOME[v] / "models/models.joblib") for v in blind.HOME}
    assert f["plan_sha256"] == sha256(ROOT / "docs/blind_test_plan.md")
    P = pd.read_parquet(blind.OUT / "predictions.parquet"); assert P.target_date.min() == blind.FIRST and P.target_date.max() == blind.LAST
    assert (P.latest_obs_ts <= P.issue_ts - pd.Timedelta(hours=18)).all()
    with pytest.raises(SystemExit): blind.run()
