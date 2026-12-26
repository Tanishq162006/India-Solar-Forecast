"""Dashboard tests on SYNTHETIC artifacts, written only to temporary folders (never to artifacts/)."""
import json
import os
import re

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app_lib import data, words
from conftest import ROOT

TITLES = {"story": "How much solar power will India generate tomorrow?", "day": "Explore a day", "evidence": "Evidence",
          "limits": "Who pays & limits", "price": "Electricity price", "extensions": "Extensions"}
VIEWS = list(TITLES)
Q = {"10": -1.28, "20": -0.84, "33": -0.43, "50": 0.0, "90": 1.28}


def write_extra(root, d):
    """Sunlight, experiment and price tables plus the two docs tables, as the contract describes them."""
    T, rng, D = root / "tables", np.random.default_rng(1), root / "docs"
    D.mkdir()
    sun = d[d.hour.between(5, 19)][["target_ts", "target_date", "hour"]].copy()
    sun["sun_forecast"] = np.clip(np.sin((sun.hour - 5.5) / 13 * np.pi), 0, None) * 900
    sun["sun_satellite"] = sun.sun_forecast * 0.92
    for k, x in (("sun_rajasthan", 1.1), ("sun_gujarat", 1.0), ("sun_tamil_nadu", 0.9)):
        sun[k] = sun.sun_forecast * x
    sun.to_csv(T / "sunlight_hourly.csv", index=False)
    day = pd.DataFrame({"target_date": pd.date_range("2024-12-01", periods=52)})
    day["period"] = np.where(day.target_date < "2025-01-01", "development", "test")
    rel = 1 + rng.normal(0, 0.1, len(day))
    day["sun_forecast"], day["sun_satellite"], day["sun_rel"] = 450 * rel, 420 * rel, rel
    day["gen_rel"] = 1 + 0.6 * (rel - 1) + rng.normal(0, 0.02, len(day))
    day["gen_mw"] = 30000 * day.gen_rel
    day.to_csv(T / "sunlight_daily.csv", index=False)
    G, P = "GFS forecast", "persistence (2 days earlier)"
    pd.DataFrame([dict(site="mean of 3", period="test", method=m, n=273, mae=a, bias=b, rmse=60, corr=.9, mean_obs=450)
                  for m, a, b in ((G, 45, 35), (P, 33, 0))]).to_csv(T / "sunlight_skill.csv", index=False)
    pd.DataFrame([dict(period="test", method=m, n_days=21, corr=r, mae_wm2=a) for m, r, a in ((G, .74, 24.5), ("persistence", .62, 28.3))]).to_csv(T / "sunlight_anomaly.csv", index=False)
    pd.DataFrame([dict(period=p, n_days=20, corr=.65, slope=.6, lo=.5, hi=.8) for p in ("development", "test")]).to_csv(T / "sunlight_link.csv", index=False)
    pd.DataFrame([dict(step=s, label=s, model_family=f, mae=v, n=200, note="") for f in ("ridge", "hgb") for s, v in
                  (("baseline", 2200), ("lags", 2300), ("lags_forecast_sun", 1950), ("lags_perfect_sun", 1500))]).to_csv(T / "sunlight_ladder.csv", index=False)
    rows = [("average", "weather8", 1900, 1950), ("lasso", "weather8", 2000, 1940), ("ridge", "weather3", 2100, 2000), ("ridge", "lags", 2300, 2350), ("median7", "none", 2400, 2500)]
    pd.DataFrame([dict(model=m, label=m.capitalize(), features=k, features_label=k, params='{"alpha": 3}', cv_mae=v, valid_mae=v, valid_rank=i + 1, selected=i == 0, test_mae=t,
                       test_rank=0, test_skill=.1, test_mae_refit=t - 10, n_configs=4) for i, (m, k, v, t) in enumerate(rows)]).to_csv(T / "experiment_leaderboard.csv", index=False)
    pd.DataFrame([dict(model=m, features=k, other_minus_winner_mw=t - 1950, lo=t - 1950 - 60, hi=t - 1950 + 60) for m, k, _, t in rows[1:]]).to_csv(T / "experiment_vs_winner.csv", index=False)
    (D / "experiment_plan.md").write_text("# Plan\n\n| Stage | Dates | Use |\n|---|---|---|\n| Train | 2023 | fit |\n| Test | 2024 | report |\n\nEnd.\n")
    pd.DataFrame([dict(theme="Solar", citation="A (2020)", year=2020, url="https://example.org/a", finding="Clouds matter.", relevance="Shows why.", checked="abstract"),
                  dict(theme="Rules", citation="B (2021)", year=2021, url="https://example.org/b", finding="Rules matter.", relevance="Context.", checked="full text")]).to_csv(D / "literature.csv", index=False)
    pd.DataFrame([dict(extension=f"Idea {k}", scale=k, what_changes="x", data_needed="y", data_status="open", evidence="z", expected_benefit="b", effort="low", rank=i)
                  for i, k in enumerate(("plant", "state", "national"))]).to_csv(D / "extensions.csv", index=False)
    pd.DataFrame([dict(period=p, model=m, label=m, n_days=20, energy=e, mean_crps=1200, mean_cover80=a, ramp_crps=900, ramp_cover80=b, selected=m == "ou")
                  for p in ("valid", "test") for m, e, a, b in (("independent", 7000, .56, .31), ("ou", 6500, .83, .75), ("copula", 6600, .9, .85))]).to_csv(T / "paths_scores.csv", index=False)
    pd.DataFrame([dict(period="test", model="ou", score=s, gain=g, lo=lo, hi=2 * g, gain_share=.07) for s, g, lo in
                  (("energy", 500, 100), ("ramp_crps", 2000, 1500), ("mean_crps", 60, -20))]).to_csv(T / "paths_vs_independent.csv", index=False)
    pd.DataFrame([dict(year=y, hour=h, mean=2500 if 10 <= h < 16 else 6000, median=3000) for y in (2024, 2025) for h in range(24)]).to_csv(T / "market_profile.csv", index=False)
    pd.DataFrame([dict(period="all", price=p, driver="sun", n_days=500, corr=.02, lo=-.1, hi=.14) for p in ("price_solar", "price_evening")]).to_csv(T / "market_association.csv", index=False)
    pd.DataFrame([dict(price=p, term="sunlight", coef=b, se=.1, lo=b - .2, hi=b + .2, n_days=500, r2=.4) for p, b in (("price_solar", -.3), ("price_evening", .05))]).to_csv(T / "market_regression.csv", index=False)
    pd.DataFrame([dict(model="Past prices", n_days=150, mae_rs_per_mwh=240, minus_sunlight_model=-5, lo=-14, hi=2),
                  dict(model="Past prices + forecast sunlight", n_days=150, mae_rs_per_mwh=245)]).to_csv(T / "market_prediction.csv", index=False)


def write_artifacts(root, weather=True, days=21, drop=(), extra=True):
    """Contract-shaped synthetic artifacts. The last day has no weather; the first has flagged readings."""
    rng = np.random.default_rng(0)
    (root / "tables").mkdir(parents=True)
    ts = pd.date_range("2025-01-01", periods=24 * days, freq="h")
    d = pd.DataFrame({"target_ts": ts, "target_date": ts.normalize(), "hour": ts.hour})
    d["issue_ts"] = d.target_date - pd.Timedelta(hours=6)
    d["daylight"] = d.hour.between(6, 18)
    shape = np.clip(np.sin((d.hour - 5.5) / 13 * np.pi), 0, None).where(d.hour.between(6, 18), 0) * 45000
    d["y_raw"] = shape * (1 + rng.normal(0, 0.06, len(d)))
    for f in ("negative", "night_implausible", "stuck", "spike"):
        d[f] = False
    d.loc[2, ["y_raw", "negative"]] = [-12.0, True]
    d.loc[11, "stuck"] = True
    d["eligible"] = ~(d.negative | d.stuck)
    d["has_weather"] = weather & (d.target_date < d.target_date.max())
    d["latest_obs_ts"] = d.target_date - pd.Timedelta(hours=25)
    if weather:
        d["weather_run_utc"] = (d.target_date - pd.Timedelta(days=1)).dt.tz_localize("UTC").where(d.has_weather)
        d["weather_available_utc"] = d.weather_run_utc + pd.Timedelta(hours=4)
    for m, s in {"persistence": .12, "median7": .1, "scaled_persistence": .11, "ridge_lag": .09, "hgb_lag": .08,
                 "ridge_wx": .07, "hgb_wx": .05, "hgb_wx8": .05}.items():
        wx = "_wx" in m
        if wx and not weather:
            continue
        ok = d.has_weather | (not wx)
        d[f"p__{m}"] = (shape * (1 + rng.normal(0, s, len(d)))).where(ok)
        if m in ("hgb_lag", "hgb_wx"):
            for q, z in Q.items():
                d[f"q__{m}__{q}"] = (d[f"p__{m}"] + z * s * shape).clip(lower=0)
    d.drop(columns=[c for c in d if c.endswith(tuple(drop))] if drop else []).to_parquet(root / "test_predictions.parquet")
    d.to_csv(root / "test_predictions.csv", index=False)

    ms = [c[3:] for c in d if c.startswith("p__")]
    T, sets = root / "tables", ["all", "common"] if weather else ["all"]
    pairs = [(s, m) for s in sets for m in ms if s == "common" or "_wx" not in m]
    if extra:
        write_extra(root, d)
    pd.DataFrame([dict(rows_set=s, hours=h, model=m, n=200, n_days=20, mae=1000 + 10 * i, rmse=1500, bias=-20, ramp_mae=700,
                       skill=np.nan if m == "ridge_lag" else 0.1)
                  for i, (s, m) in enumerate(pairs) for h in ("daylight", "all")]).to_csv(T / "point_metrics.csv", index=False)
    pd.DataFrame([dict(rows_set=s, model=m, hour=h, n=20, mae=900 + h, bias=1) for s, m in pairs for h in range(6, 19)]).to_csv(T / "metrics_by_hour.csv", index=False)
    pd.DataFrame([dict(rows_set=s, model=m, month=h, n=20, mae=900, bias=1) for s, m in pairs for h in ("2025-01", "2025-02")]).to_csv(T / "metrics_by_month.csv", index=False)
    comp = [("median7", "ridge_lag", "all")] + ([("ridge_lag", "ridge_wx", "common"), ("median7", "ridge_wx", "common")] if weather else [])
    pd.DataFrame([dict(a=a, b=b, rows_set=s, block_days=k, mean_diff_mw=100, lo=30, hi=220, skill=.1, skill_lo=-.02,
                       skill_hi=.2, reps=5000, n_days=20) for a, b, s in comp for k in (7, 3, 14)]).to_csv(T / "bootstrap.csv", index=False)
    qp = [(s, m) for s, m in pairs if m in ("hgb_lag", "hgb_wx")]
    pd.DataFrame([dict(rows_set=s, model=m, calibrated=k, **{f"pinball_{q}": 300 for q in Q}, pinball_mean=300, coverage80=.78, width80_mean=5000,
                       crossings_raw=2, n=200) for s, m in qp for k in (True, False)]).to_csv(T / "quantile_metrics.csv", index=False)
    qmods = sorted({m for _, m in qp})
    pd.DataFrame([dict(model=m, calibrated=k, nominal=t, empirical=min(t + .02 * (not k), 1), n=200) for m in qmods for k in (True, False)
                  for t in (.1, .2, 1 / 3, .5, .9)]).to_csv(T / "reliability.csv", index=False)
    pd.DataFrame([dict(model=m, by=b, key=k, coverage80=.8, width80=5000, n=20) for m in qmods
                  for b, ks in (("hour", range(6, 19)), ("month", ("2025-01", "2025-02"))) for k in ks]).to_csv(T / "coverage_by.csv", index=False)
    pd.DataFrame([dict(ratio=r, tau=1 / (1 + r), schedule=s, rows_set="common", mean_loss=900, short_loss=400, excess_loss=500, reduction_vs_baseline=.1,
                       lo=.01, hi=.2, n=200) for r in (1, 2, 4) for s in ("baseline (scaled_persistence)", "hgb_lag optimal quantile")]).to_csv(T / "scheduling.csv", index=False)
    pd.DataFrame([dict(check="core hours", model="hgb_lag", n=100, mae=900, skill=.1, note="")]).to_csv(T / "sensitivity.csv", index=False)
    (root / "summary.json").write_text(json.dumps(dict(baseline="median7", weather_gate="passed" if weather else "not available")))
    return d


MON = "monsoon (June-September)"
BLIND_GAINS = {("ridge_lag", "ridge_wx"): (300, 200, 400), ("hgb_lag", "hgb_wx"): (250, 150, 350), ("median7", "winner"): (200, 100, 300),
               ("median7", "ridge_wx"): (100, -50, 250), ("median7", "ridge_lag"): (-200, -300, -100)}


def write_blind(root, gains=BLIND_GAINS, days=130):
    """Contract-shaped blind folder beside the results folder, from 25 June 2025, plus weather for all but the last day."""
    B, rng = root.parent / "blind", np.random.default_rng(3)
    (B / "tables").mkdir(parents=True)
    ts = pd.date_range("2025-06-25", periods=24 * days, freq="h")
    d = pd.DataFrame({"target_ts": ts, "target_date": ts.normalize(), "hour": ts.hour})
    d["issue_ts"], d["latest_obs_ts"] = d.target_date - pd.Timedelta(hours=6), d.target_date - pd.Timedelta(hours=25)
    d["daylight"] = d.hour.between(6, 18)
    shape = np.clip(np.sin((d.hour - 5.5) / 13 * np.pi), 0, None).where(d.daylight, 0) * 60000
    d["y_raw"] = shape * (1 + rng.normal(0, .06, len(d)))
    for f in ("negative", "night_implausible", "stuck", "spike"):
        d[f] = False
    d.loc[24 * 3 + 12, "y_raw"] = np.nan
    d["implausible"], d["eligible"] = d.y_raw.isna(), d.y_raw.notna()
    d["has_weather"] = d["availability_evidenced"] = d.target_date != d.target_date.max()
    d["weather_run_utc"] = (d.target_date - pd.Timedelta(days=1)).dt.tz_localize("UTC").where(d.has_weather)
    for m in ("persistence", "median7", "scaled_persistence"):
        d[f"p__{m}"] = shape * (1 + rng.normal(0, .1, len(d)))
    for v, k in (("original", 1.5), ("corrected", 1.0)):
        for m, e in {"ridge_lag": .09, "ridge_wx": .06, "hgb_lag": .09, "hgb_wx": .06, "hgb_wx8": .06, "winner": .05}.items():
            x = shape * (1 + rng.normal(0, e * k, len(d)))
            d[f"p__{m}@{v}"] = x.where(d.has_weather | m.endswith("_lag"))
            if m in ("hgb_lag", "hgb_wx"):
                for q, z in Q.items():
                    d[f"q__{m}__{q}@{v}"] = (d[f"p__{m}@{v}"] + z * e * shape).clip(lower=0)
                    d[f"qraw__{m}__{q}@{v}"] = (d[f"p__{m}@{v}"] + .7 * z * e * shape).clip(lower=0)
    d["p__winner_monthly@corrected"] = d["p__winner@corrected"]
    d.to_parquet(B / "predictions.parquet")
    ms = [c[3:] for c in d if c.startswith("p__")]
    pd.DataFrame([dict(rows_set=s, model=m, n=100, n_days=9, mae=(4000 if "original" in m else 2000) + 10 * i, rmse=3000, bias=5, ramp_mae=700, skill=.1, mae_share=.05 + .001 * i,
                       mean_output=40000) for s in ("all", MON, "other months", "2025Q2", "2025Q3") for i, m in enumerate(ms)]).to_csv(B / "tables/point_metrics.csv", index=False)
    rows = [("x", a if a == "median7" else f"{a}@{v}", f"{b}@{v}", *g) for v in ("original", "corrected") for (a, b), g in gains.items()]
    rows += [("c", f"{m}@original", f"{m}@corrected", 50, lo, 90) for m, lo in (("ridge_wx", 10), ("hgb_wx", -10))] + [("secondary", "winner@corrected", "winner_monthly@corrected", 5, -5, 9)]
    pd.DataFrame([dict(group=g, a=a, b=b, block_days=k, mean_diff_mw=m, lo=lo, hi=hi, skill=m / 2000, skill_lo=lo / 2000, skill_hi=hi / 2000, reps=9, n_days=129)
                  for g, a, b, m, lo, hi in rows for k in (7, 3, 14)]).to_csv(B / "tables/bootstrap.csv", index=False)
    pd.DataFrame([dict(variant=v, model=m, calibrated=k, pinball_mean=300 + 10 * k, coverage80=(.75 if v == "corrected" else .1) + .07 * k, width80_mean=5000 + 900 * k, below10=.1, above90=.1, n=9)
                  for v in ("original", "corrected") for m in ("hgb_lag", "hgb_wx") for k in (True, False)]).to_csv(B / "tables/quantile_metrics.csv", index=False)
    pd.DataFrame([dict(model=m, label=m, n_days=80, energy=e, variogram=1, mean_crps=1200, mean_cover80=a, ramp_crps=900, ramp_cover80=b)
                  for m, e, a, b in (("independent", 7000, .5, .3), ("ou", 6500, .8, .7))]).to_csv(B / "tables/paths_scores.csv", index=False)
    pd.DataFrame([dict(model="ou", score=s, block_days=7, mean_diff_mw=100, lo=50, hi=150, skill=.09, skill_lo=.01, skill_hi=.1) for s in ("energy", "mean_crps", "ramp_crps")]
                 ).to_csv(B / "tables/paths_vs_independent.csv", index=False)
    (B / "summary.json").write_text(json.dumps(dict(first="2025-06-25", last=str(d.target_date.max().date()), days=days, days_scored=days - 1, hours_scored=(days - 1) * 13 - 1,
                                                    max_output_mw=60000, mean_output_mw=40000)))
    w = d[d.hour.between(5, 19) & (d.has_weather)][["target_ts"]]
    W = pd.concat([w.assign(site=s, dswrf_c=k * (w.target_ts.dt.hour - 5) * 10.0) for s, k in (("rajasthan", 1), ("gujarat", 2), ("tamil_nadu", 3), ("other", 99))])
    for c in ("dswrf_prev", "dswrf_next", "tcdc", "t2m_c"):
        W[c] = W.dswrf_c
    (root / "weather").mkdir()
    W.to_parquet(root / "weather" / "blind_hourly.parquet")
    return d


@pytest.fixture
def art(tmp_path, monkeypatch):
    def make(blind=False, **kw):
        root = tmp_path / "art"
        d = write_artifacts(root, **kw)
        if blind:
            write_blind(root, **(blind if isinstance(blind, dict) else {}))
        monkeypatch.setenv("ISF_WEATHER", str(root / "weather"))
        monkeypatch.setenv("ISF_ARTIFACTS", str(root))
        monkeypatch.setenv("ISF_DOCS", str(root / "docs"))
        return root, d
    return make


def go(view="story"):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    if view != "story":
        at = at.switch_page(f"app_lib/views/{view}.py").run()
    ok(at)
    return at


def ok(at):
    assert not at.exception, [e.value for e in at.exception]


def text(at):
    return "\n".join(str(e.value) for k in ("title", "header", "subheader", "markdown", "caption", "info", "warning", "success", "error") for e in getattr(at, k))


@pytest.mark.parametrize("weather,blind", [(True, False), (False, False), (True, True), (False, True)])
@pytest.mark.parametrize("view", VIEWS)
def test_every_page_renders(art, view, weather, blind):
    art(weather=weather, blind=blind)
    at = go(view)
    assert at.title[0].value == TITLES[view]
    assert "Sources: generation from" in text(at)
    assert "not available yet" not in text(at)


@pytest.mark.parametrize("view", VIEWS)
def test_missing_results_give_one_line_messages(tmp_path, monkeypatch, view):
    monkeypatch.setenv("ISF_ARTIFACTS", str(tmp_path / "nothing"))
    monkeypatch.setenv("ISF_DOCS", str(tmp_path / "nothing"))
    monkeypatch.setenv("ISF_WEATHER", str(tmp_path / "nothing"))
    at = go(view)
    assert at.title[0].value == TITLES[view]
    assert "not available yet" in text(at) and "Sources: generation from" in text(at)
    assert not at.metric and not at.get("plotly_chart")


@pytest.mark.parametrize("view", VIEWS)
def test_only_the_original_tables(art, view):
    art(extra=False)
    go(view)


def test_story_has_one_chart_per_step_and_computed_claims(art):
    root, d = art()
    at = go()
    t = text(at)
    assert len(at.get("plotly_chart")) == 3
    assert [c.value for c in at.caption if c.value.startswith("STEP")] == [f"STEP {k}" for k in range(1, 6)]
    assert "cuts the average error by 100 MW" in t and "reads too high" in t and "35 W/m² too high" in t
    s = d[d.daylight & d.eligible].groupby("target_date").y_raw.mean()
    assert at.metric[0].value == f"{s.mean():,.0f}"
    b = pd.read_csv(root / "tables/bootstrap.csv")
    b.loc[b.a == "ridge_lag", ["lo", "hi"]] = [-50, 60]
    b.to_csv(root / "tables/bootstrap.csv", index=False)
    assert "no clear effect" in text(go())


@pytest.mark.parametrize("lo,hi,word", [(1, 2, "cuts"), (-2, -1, "raises"), (-1, 1, "no clear effect")])
def test_heading_follows_the_interval(lo, hi, word):
    assert word in words.works(dict(mean_diff_mw=(lo + hi) / 2, skill=.1, lo=lo, hi=hi))


def test_hours_are_shown_as_ranges():
    assert words.hours([2, 11, 12, 13, 20, 21]) == "02:00, 11:00–13:00, 20:00, 21:00"


def test_sunlight_heading_cases():
    h = words.sun_heading
    assert "better" in h(True, True) and "too low" in h(False, True, -5) and "does not beat" in h(False, False) and "no closer" in h(False, None)


def test_day_scores_match_a_direct_calculation(art):
    _, d = art()
    at = go("day")
    at.date_input[0].set_value(pd.Timestamp("2025-01-01").date()).run()
    ok(at)
    x = d[(d.target_date == "2025-01-01") & d.daylight & d.eligible]
    got = {m.label: m.value for m in at.metric}
    assert got["Average error of the forecast"] == f"{(x.p__hgb_wx - x.y_raw).abs().mean():,.0f} MW"
    assert got["Average error of the simple rule"] == f"{(x.p__median7 - x.y_raw).abs().mean():,.0f} MW"
    inside = ((x.y_raw >= x.q__hgb_wx__10) & (x.y_raw <= x.q__hgb_wx__90)).sum()
    assert got["Hours inside the 80% band"] == f"{inside} of 12"
    t = text(at)
    assert "31 Dec 2024, 18:00" in t and "19 hours old" in t and "NOAA run of 31 Dec, 00:00 UTC" in t
    assert "2 flagged readings" in t and "stuck (repeats its neighbour exactly) at 11:00" in t
    assert len(at.get("plotly_chart")) == 2


def test_day_without_weather_uses_past_output_only(art):
    _, d = art()
    at = go("day")
    at.date_input[0].set_value(d.target_date.max().date()).run()
    assert "none stored, so past output only" in text(at)


def test_date_picker_is_limited_to_the_test_period(art):
    _, d = art()
    p = go("day").date_input[0]
    assert (p.min, p.max) == (d.target_date.min().date(), d.target_date.max().date())


def test_day_with_every_reading_flagged(art):
    root, d = art()
    d.loc[d.target_date == d.target_date.max(), "eligible"] = False
    d.to_parquet(root / "test_predictions.parquet")
    at = go("day")
    at.date_input[0].set_value(d.target_date.max().date()).run()
    ok(at)
    assert not at.metric and "not scored" in text(at)


def test_experiment_outcome_is_computed(art):
    root, _ = art()
    t = text(go("evidence"))
    assert "**Average** (+ weather at 8 places) had the lowest validation error" in t
    assert "ranked 2 of 5" in t and "cannot be told from zero" in t
    assert "2 cannot be told apart from the chosen model" in t and "2 have clearly higher error" in t and "none have clearly lower error" in t
    assert t.count("follow-up comparison") == 1
    lb = pd.read_csv(root / "tables/experiment_leaderboard.csv")
    lb.loc[0, "test_mae"] = 1000
    lb.to_csv(root / "tables/experiment_leaderboard.csv", index=False)
    assert "also had the lowest error of all 5 entries" in text(go("evidence"))


def test_simulated_days_claims(art):
    art()
    t = text(go("evidence"))
    assert "energy score) improves by 7%" in t and "largest hourly change improves by 7%" in t
    assert "daily average is not clearly better: the interval includes zero" in t


def test_evidence_switches(art):
    art()
    at = go("evidence")
    for k in ("lags", "weather3"):
        at.button_group(key="inputs").set_value(k).run()
        ok(at)
    at.button_group(key="by").set_value("month").run()
    ok(at)
    assert not [b for b in at.button_group if b.key == "rows_set"]  # identical sets: no switch


def test_row_set_switch_appears_only_when_the_sets_differ(art):
    root, _ = art()
    p = root / "tables/metrics_by_hour.csv"
    t = pd.read_csv(p)
    t.loc[t.rows_set == "all", "mae"] += 50
    t.to_csv(p, index=False)
    at = go("evidence")
    at.button_group(key="rows_set").set_value("all").run()
    ok(at)


@pytest.mark.parametrize("ratio,q", [(1, "50"), (2, "33"), (4, "20")])
def test_losses_and_shares(art, ratio, q):
    _, d = art()
    at = go("limits")
    at.button_group(key="ratio").set_value(ratio).run()
    at.slider(key="alpha_short").set_value(25).run()
    at.slider(key="alpha_excess").set_value(100).run()
    ok(at)
    x = d[d.daylight & d.eligible & d.has_weather]
    e = x[f"q__hgb_wx__{q}"] - x.y_raw
    short, exc = (ratio * e.clip(lower=0)).mean(), (-e).clip(lower=0).mean()
    m = [float(v.value.replace(",", "")) for v in at.metric]
    assert np.allclose(m, [.25 * short + exc, .75 * short, short + exc], atol=0.51)
    assert "add up to the total" in text(at)
    at.button_group(key="scope").set_value("day").run()
    ok(at)


def test_blind_test_leads_the_story(art):
    root, _ = art(blind=True)
    at = go()
    t = text(at)
    assert "cuts the average error by 300 MW" in t and "25 June to 1 November 2025, a period used for no choice" in t
    assert "The chosen model (average, picked on late-2024 data) is 10% better than the simple rule: 200 MW less error" in t
    assert "of average output" in t and "monsoon months" in t
    assert [e.label for e in at.expander] == ["Earlier test, 1 January to 21 January 2025, with perfect sunlight"]
    assert at.expander[0].markdown[0].value.startswith("Forecast sunlight cuts the average error by 100 MW")
    b = pd.read_parquet(root.parent / "blind/predictions.parquet")
    s = b[b.daylight & b.eligible & b.has_weather].groupby("target_date").y_raw.mean()
    assert at.metric[0].value == f"{s.mean():,.0f}"


@pytest.mark.parametrize("ridge,trees,rule,head,said", [
    ((-300, -400, -200), (-300, -400, -200), (-200, -300, -100), "raises the average error by 300 MW", "10% worse than the simple rule: 200 MW more error"),
    ((50, -100, 200), (50, -100, 200), (50, -100, 200), "no clear effect", "cannot be told apart from the simple rule"),
    ((300, 200, 400), (50, -100, 200), (200, 100, 300), "depends on the model", "10% better")])
def test_blind_wording_follows_the_result(art, ridge, trees, rule, head, said):
    art(blind=dict(gains={("ridge_lag", "ridge_wx"): ridge, ("hgb_lag", "hgb_wx"): trees, ("median7", "winner"): rule}))
    assert head in text(go()) and said in text(go()) and said in text(go("evidence"))
    h = go("evidence").header[1].value
    assert {"raises": "raises the error", "no": "mixed or unclear", "depends": "mixed or unclear"}[head.split()[0]] in h


def test_blind_evidence(art):
    root, _ = art(blind=True)
    at = go("evidence")
    t = text(at)
    assert at.header[0].value.startswith("In the blind test the chosen model beats the simple rule by 10%")
    assert at.header[1].value == "Forecast weather lowers the error in the blind test"
    assert "clearly lower error for 1 of 2 models" in t and "no clear difference for 1" in t
    assert "from 75.0% to 82.0%" in t and "improves by 9%" in t
    at.button_group(key="by").set_value("month").run()
    ok(at)


def test_lead_by_quarter_wording():
    def q(fixed, refit, days):
        return data.quarters(pd.DataFrame([dict(rows_set=r, model=m, skill=v, n_days=n) for m, vs in (("winner", fixed), ("winner_monthly", refit))
                                           for r, v, n in zip(("2025Q3", "2025Q4", "2026Q1", "2026Q2"), vs, days)]))
    g = dict(lo=1, hi=9, skill=.1, mean_diff_mw=5)
    a = q((.2, .1, .05, -.1), (.2, .2, .1, .05), (90, 90, 90, 30))
    assert "lead shrinks" in words.lead_heading(g, a) and a.partial.tolist() == [False, False, False, True]
    t = words.lead_over_time(a, .15)
    assert "trails the simple rule in Q2 2026 (30 days only)" in t and "ahead in every quarter and gives a lead of 15% overall" in t
    b = q((.1, .1, .2, .2), (.1, -.1, .1, .1), (90, 90, 90, 90))
    assert "shrinks" not in words.lead_heading(g, b) and "does not shrink" in words.lead_over_time(b) and "still leaves it behind in Q4 2025" in words.lead_over_time(b)
    assert "worse" in words.lead_heading(dict(lo=-9, hi=-1, skill=-.1, mean_diff_mw=-5), a) and "told apart" in words.lead_heading(dict(lo=-1, hi=1, skill=.1, mean_diff_mw=1), a)


def test_blind_rows_are_counted_by_the_plan(art, monkeypatch):
    root, _ = art(blind=True)
    T = data.test(data.predictions())
    assert T.blind and len(T.rows) == json.loads((root.parent / "blind/summary.json").read_text())["hours_scored"]
    d = pd.DataFrame({"target_date": np.repeat(pd.date_range("2025-07-01", periods=20).date, 13), "daylight": True, "y_raw": 1.0})
    d.loc[d.target_date.between(pd.Timestamp("2025-07-05").date(), pd.Timestamp("2025-07-08").date()), "y_raw"] = np.nan
    assert sorted(d.target_date[data._thin(d)].unique()) == [pd.Timestamp(f"2025-07-{k:02d}").date() for k in range(10, 14)]


def test_day_covers_both_periods(art):
    _, d = art(blind=True)
    at = go("day")
    p = at.date_input[0]
    assert (p.min, p.max) == (d.target_date.min().date(), pd.Timestamp("2025-11-01").date())
    at.date_input[0].set_value(pd.Timestamp("2025-06-28").date()).run()
    ok(at)
    t = text(at)
    assert "Blind test" in t and "no usable reading at 12:00" in t and len(at.get("plotly_chart")) == 2
    sun = data.sunlight(pd.Timestamp("2025-06-28").date())
    assert list(sun.hour) == list(range(5, 20)) and sun.set_index("hour").sun_forecast[8] == pytest.approx(70)  # mean of 08:00 and 09:00, mean of three places
    at.date_input[0].set_value(pd.Timestamp("2025-11-01").date()).run()
    ok(at)
    t = text(at)
    assert "not part of the blind test score" in t and "Hourly sunlight for this day: not available yet" in t
    at.date_input[0].set_value(pd.Timestamp("2025-01-05").date()).run()
    assert "Earlier test" in text(at)


def test_blind_folder_is_ignored_until_scored(art):
    root, _ = art(blind=True)
    (root.parent / "blind/summary.json").unlink()
    assert "blind test" not in text(go()).lower()


def test_only_modelled_ratios_are_offered(art):
    art(drop=("__20",))
    assert list(go("limits").button_group(key="ratio").options) == ["1 to 1", "2 to 1"]


def test_limits_page_statements(art):
    art()
    t = text(go("limits"))
    for w in ("Jain, T. (2026)", "pp. 3–5", "pp. 5–8", "pp. 8–9", "pp. 10–11", "10.17632/y58jknpgs8.2", "CC BY 4.0", "not shown to reduce the harms", "Meaning of a reading",
              "Publication delay", "No live forecast"):
        assert w in t, w


def test_price_page_claims(art):
    root, _ = art()
    at = go("price")
    t = text(at)
    assert len(at.get("plotly_chart")) == 2
    for w in ("cheaper than evening", "2.4 times", "look unrelated", "about 3% lower", "but not lower evening prices", "does not improve", "not investment advice"):
        assert w in t, w
    r = pd.read_csv(root / "tables/market_regression.csv")
    r["hi"] = 1.0
    r.to_csv(root / "tables/market_regression.csv", index=False)
    assert "do not clearly have lower" in text(go("price"))


def test_extensions_and_literature_search(art):
    art()
    at = go("extensions")
    assert "proposals, not results" in text(at)
    assert [e.value for e in at.subheader] == ["National", "States", "Single plants"]
    at.text_input(key="find").set_value("clouds").run()
    assert len(at.dataframe[0].value) == 1


@pytest.mark.parametrize("blind", [False, True])
@pytest.mark.parametrize("view", VIEWS)
def test_wording_is_third_person_and_has_no_code_names(art, view, blind):
    art(blind=blind)
    t = text(go(view))
    assert not re.search(r"\b(I|we|We|our|Our|you|You|your|Your)\b|!", re.sub(r"\]\(.*?\)", "]", t))
    assert not re.search(r"hgb|_wx|_lag|@|supervise|endorse|assumed to be Indian|\.pdf|\bnan\b", t)


def test_fixture_never_points_at_real_artifacts(art):
    root, _ = art()
    assert os.environ["ISF_ARTIFACTS"] == str(root) and not str(root).startswith(str(ROOT))


@pytest.mark.skipif(not (ROOT / "artifacts" / "corrected" / "summary.json").exists(), reason="pipeline not run")
@pytest.mark.parametrize("view", VIEWS)
def test_pages_on_real_artifacts(view, monkeypatch):
    monkeypatch.delenv("ISF_ARTIFACTS", raising=False)
    monkeypatch.delenv("ISF_DOCS", raising=False)
    monkeypatch.delenv("ISF_WEATHER", raising=False)
    at = go(view)
    if view != "extensions":
        assert "not available yet" not in text(at)
