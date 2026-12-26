"""Static report figures, drawn only from saved artifacts."""
import json
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, pandas as pd
from . import ART

INK, SUB, GRID = "#191919", "#666666", "#e6e6e6"
COL = {"base": "#6a4ce2", "hgb_lag": "#f47230", "hgb_wx": "#257de0", "ridge_lag": "#f2a600", "ridge_wx": "#00b894"}
NAME = {"persistence": "Persistence", "median7": "7-day median", "scaled_persistence": "Scaled persistence", "ridge_lag": "Ridge, lags", "ridge_wx": "Ridge, lags + weather",
        "hgb_lag": "Boosted trees, lags", "hgb_wx": "Boosted trees, lags + weather", "hgb_wx8": "Boosted trees, lags + 8-site weather"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": INK, "axes.labelcolor": SUB, "xtick.color": SUB, "ytick.color": SUB, "axes.edgecolor": GRID,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": .7, "axes.axisbelow": True, "lines.linewidth": 2, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left"})


def save(f, n):
    f.savefig(ART / "figures" / f"{n}.png", dpi=200, bbox_inches="tight"); f.savefig(ART / "figures" / f"{n}.pdf", bbox_inches="tight"); plt.close(f)


def make_all(cfg):
    T = lambda n: pd.read_csv(ART / "tables" / f"{n}.csv")
    P, S = pd.read_parquet(ART / "test_predictions.parquet"), json.load(open(ART / "summary.json"))
    base, wx = S["baseline"], "p__hgb_wx" in P
    rs, head = ("common", "hgb_wx") if wx else ("all", "hgb_lag")
    ms = ["hgb_lag"] + (["hgb_wx"] if wx else [])
    # 1 example week: first seven complete-weather days of April (fixed by calendar, not by score)
    d = P[P.target_ts.between("2025-04-01", "2025-04-07 23:00")]
    f, a = plt.subplots(figsize=(7.2, 2.7))
    a.fill_between(d.target_ts, d[f"q__{head}__10"] / 1e3, d[f"q__{head}__90"] / 1e3, color="#cce3fd", lw=0, label="80% band")
    a.plot(d.target_ts, d["p__" + base] / 1e3, color=COL["base"], lw=1.2, label=NAME[base]); a.plot(d.target_ts, d["p__" + head] / 1e3, color=COL["hgb_wx"], lw=1.8, label=NAME[head])
    a.plot(d.target_ts, d.y_raw / 1e3, color=INK, lw=1.2, label="Observed"); a.set_ylabel("GW"); a.set_ylim(0); a.set_title("Day-ahead forecasts, 1-7 April 2025 (week fixed in advance)")
    a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b")); a.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(.5, -.12)); save(f, "example_week")
    # 2 MAE by model
    m = T("point_metrics"); m = m[(m.rows_set == rs) & (m.hours == "daylight")].sort_values("mae", ascending=False)
    f, a = plt.subplots(figsize=(6.4, 2.8)); c = [COL["hgb_wx"] if "wx" in x else "#b9b9b9" for x in m.model]
    a.barh([NAME[x] for x in m.model], m.mae, color=c, height=.6); a.grid(axis="y", visible=False)
    for i, v in enumerate(m.mae): a.text(v, i, f" {v:,.0f}", va="center", color=INK)
    a.set_xlabel("Daylight MAE, MW" + (" (blue uses weather forecasts)" if wx else "")); a.set_title(f"Test error, {int(m.n.iloc[0]):,} daylight hours, Jan-Jun 2025"); save(f, "mae_by_model")
    # 3 paired differences
    b = T("bootstrap"); b = b[b.block_days == cfg["bootstrap"]["block_days"]].iloc[::-1]
    f, a = plt.subplots(figsize=(6.4, .32 * len(b) + 1)); y = range(len(b))
    a.axvline(0, color=SUB, lw=1); a.hlines(y, b.lo, b.hi, color=COL["hgb_wx"], lw=2); a.plot(b.mean_diff_mw, y, "o", color=COL["hgb_wx"], ms=7, mec="white")
    a.set_yticks(list(y), [f"{NAME[p]} \u2192 {NAME[q]}" for p, q in zip(b.a, b.b)], fontsize=8); a.grid(axis="y", visible=False)
    a.set_xlabel("MAE reduction, MW (right of zero: second model is better)"); a.set_title("Paired differences, 95% block-bootstrap intervals"); save(f, "paired_differences")
    # 4 by hour and month
    f, ax = plt.subplots(1, 2, figsize=(7.2, 2.7), sharey=True)
    for a, k in zip(ax, ("hour", "month")):
        t = T(f"metrics_by_{k}"); t = t[t.rows_set == rs]
        for x, c in [(base, COL["base"])] + [(q, COL[q]) for q in ms]:
            r = t[t.model == x]; a.plot(r[k].astype(str) if k == "hour" else pd.to_datetime(r[k]).dt.strftime("%b"), r.mae, "-o", color=c, ms=4, label=NAME[x])
        a.set_title(f"By {k}"); a.tick_params(axis="x", labelsize=7.5)
    ax[0].set_ylim(0); ax[0].set_ylabel("Daylight MAE, MW"); ax[0].legend(frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(0, -.14)); save(f, "mae_hour_month")
    # 5 reliability
    r = T("reliability"); f, ax = plt.subplots(1, len(ms), figsize=(3.4 * len(ms), 3.1), sharey=True, squeeze=False)
    for a, x in zip(ax[0], ms):
        a.plot([0, 1], [0, 1], color=SUB, lw=1, ls="--")
        for cal, c, l in ((False, "#f47230", "Raw"), (True, "#257de0", "Calibrated")):
            t = r[(r.model == x) & (r.calibrated == cal)]; a.plot(t.nominal, t.empirical, "-o", color=c, ms=5, label=l)
        a.set_title(NAME[x]); a.set_xlabel("Nominal level"); a.set_xlim(0, 1); a.set_ylim(0, 1)
    ax[0][0].set_ylabel("Share of readings at or below"); ax[0][0].legend(frameon=False); save(f, "reliability")
    # 6 scheduling
    s = T("scheduling"); g = {f"baseline ({base})": (NAME[base], COL["base"]), f"{head} median": ("Median schedule", "#84b9f3"), f"{head} optimal quantile": ("Quantile schedule", "#1b64be")}
    f, a = plt.subplots(figsize=(6.4, 2.8)); R = sorted(s.ratio.unique())
    for i, (k, (l, c)) in enumerate(g.items()):
        v = [s[(s.ratio == q) & (s.schedule == k)].mean_loss.iloc[0] for q in R]; x = np.arange(len(R)) + (i - 1) * .27
        a.bar(x, v, .25, color=c, label=l); [a.text(p, q, f"{q:,.0f}", ha="center", va="bottom", fontsize=7.5) for p, q in zip(x, v)]
    a.set_xticks(range(len(R)), [f"{q}:1" for q in R]); a.grid(axis="x", visible=False); a.set_xlabel("Shortfall-to-excess cost ratio (hypothetical)"); a.set_ylabel("Weighted MW per hour"); a.set_title("Simulated scheduling loss"); a.legend(frameon=False, ncol=3, loc="upper left", bbox_to_anchor=(0, -.2)); save(f, "scheduling_loss")
    print("figures:", len(list((ART / "figures").glob("*.png"))))
    # 7 model experiment
    if (ART / "tables/experiment_leaderboard.csv").exists():
        L = T("experiment_leaderboard"); f, a = plt.subplots(figsize=(6.4, 3.4))
        for k, c, l in (("lags", COL["hgb_lag"], "Past output only"), ("weather3", COL["ridge_wx"], "+ weather, 3 places"), ("weather8", COL["hgb_wx"], "+ weather, 8 places"), ("none", COL["base"], "Simple rules")):
            t = L[L.features == k]; a.scatter(t.valid_mae, t.test_mae, s=46, color=c, edgecolor="white", lw=1, label=l, zorder=3)
        w = L[L.selected].iloc[0]; lo = min(L.valid_mae.min(), L.test_mae.min())
        a.set_ylim(bottom=lo - 170); a.annotate("chosen on validation", (w.valid_mae, w.test_mae), xytext=(w.valid_mae, lo - 100), ha="left", va="center", fontsize=8, color=INK,
                                                arrowprops=dict(arrowstyle="-", color=SUB, lw=.8, shrinkA=1, shrinkB=4, relpos=(0, 1)))  # below every dot
        a.set_xlabel("Validation MAE, Nov-Dec 2024 (MW)"); a.set_ylabel("2025 MAE (MW)"); a.set_title("Lower left is better: weather inputs separate the groups"); a.legend(frameon=False, fontsize=8, loc="upper left"); save(f, "experiment")
    # 8 blind test by quarter
    q = ART.parent / "blind/tables/point_metrics.csv" if ART.name == "corrected" else ART / "blind/tables/point_metrics.csv"
    if q.exists():
        B = pd.read_csv(q); B = B[B.rows_set.str.match(r"20\d\dQ\d")]; f, a = plt.subplots(figsize=(6.4, 2.3)); a.axhline(0, color=SUB, lw=1)
        for m, c, l in (("winner@corrected", COL["hgb_wx"], "Fitted once on 2024"), ("winner_monthly@corrected", COL["ridge_wx"], "Refitted each month")):
            t = B[B.model == m].sort_values("rows_set"); x = t.rows_set.str.replace("Q", " Q"); a.plot(x, 100 * t.skill, color=c, label=l); part = t.n < 900
            for k, w in ((~part, c), (part, "white")): a.plot(x[k], 100 * t.skill[k], "o", ms=7, color=c, mfc=w, mew=1.5, ls="")
        a.set_ylabel("Error below simple rule, %"); a.set_title("Above zero: better than the simple rule"); a.legend(frameon=False, ncol=2); save(f, "blind_quarters")
