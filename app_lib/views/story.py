import pandas as pd
import streamlit as st

from app_lib import data, theme, words

EVIDENCE, LIMITS = "app_lib/views/evidence.py", "app_lib/views/limits.py"
c = theme.pal()
df = data.predictions(stop=False)
T, early, base = data.test(df), data.test(df, "early"), data.baseline()
gain, trees = data.interval(T.boot, "ridge_lag", "ridge_wx"), data.interval(T.boot, "hgb_lag", "hgb_wx")


def step(n, heading, ratio=(1, 1.35)):
    """A numbered step: heading across the page, then text beside at most one chart."""
    st.divider()
    st.caption(f"STEP {n}")
    st.subheader(heading, anchor=False)
    return st.columns(ratio, gap="large") if ratio else None


st.title("How much solar power will India generate tomorrow?", anchor=False)
st.markdown("##### Forecast the sunlight, convert it into electricity, then check the result against what was recorded.")
if df is None:
    data.missing("Forecasts for the test period", "test_predictions.parquet")

# ---- 1. why
step(1, "Tomorrow's power supply is planned before tomorrow's sunlight is known", None)
issue = f" The project fixes every forecast at {df.issue_ts.iloc[0]:%H:%M} the evening before." if df is not None else ""
st.write("Electricity supply must match demand at every moment, so other power plants have to be ready to cover whatever solar does not "
         "deliver. Much of that is arranged a day ahead." + issue)
if T.rows is not None:
    s = T.rows.groupby("target_date").y_raw.agg(["mean", "count"])
    s = s[s["count"] >= 0.75 * s["count"].max()]["mean"]
    s.index = pd.to_datetime(s.index)
    if len(s):
        change = s.asfreq("D").diff(2).abs().mean()
        k = st.columns(4)
        k[0].metric("Average output", f"{s.mean():,.0f}", border=True, height="stretch")
        k[1].metric("Weakest day", f"{s.min():,.0f}", border=True, height="stretch")
        k[2].metric("Strongest day", f"{s.max():,.0f}", border=True, height="stretch")
        k[3].metric("2-day change", f"{change:,.0f}" if pd.notna(change) else "Unavailable", border=True, height="stretch",
                    help="Average size of the change in daily output over two days. The newest complete day of readings assumed to be "
                         "available at issue time is two days before the forecast day.")
        st.caption(f"Daily averages over daylight hours in MW, all India, {T.span}.")

# ---- 2. sunlight
daily = data.table("sunlight_daily", ["target_date", "period", "sun_forecast", "sun_satellite", "gen_rel", "sun_rel"])
if daily is not None:
    daily = daily[daily.period == "test"].assign(target_date=lambda d: pd.to_datetime(d.target_date)).sort_values("target_date")
skill = data.table("sunlight_skill", ["site", "period", "method", "mae", "bias"])
anom = data.table("sunlight_anomaly", ["period", "method", "corr", "mae_wm2"])


def two(t):
    """(GFS row, persistence row) for the test period, or None."""
    if t is None:
        return None
    t = t[t.period == "test"]
    if "site" in t:
        t = t[t.site == "mean of 3"]
    g, p = t[t.method.str.startswith("GFS")], t[t.method.str.startswith("persistence")]
    return None if g.empty or p.empty else (g.iloc[0], p.iloc[0])


raw, chg = two(skill), two(anom)
change_better = None if chg is None else bool(chg[0].mae_wm2 < chg[1].mae_wm2 and chg[0]["corr"] > chg[1]["corr"])
left, right = step(2, words.sun_heading(bool(raw[0].mae < raw[1].mae), change_better, raw[0].bias) if raw else "First, forecast the sunlight")
with left:
    st.write("The sunlight forecast comes from GFS, the weather model run by the US agency NOAA. The project does not produce it. It is read at "
             "three places in Rajasthan, Gujarat and Tamil Nadu, and checked against a satellite estimate, which is itself not exact.")
    if raw:
        g, p = raw
        st.write(f"**Level.** GFS reads {abs(g.bias):,.0f} W/m² too {'high' if g.bias > 0 else 'low'} on average. Its average error is "
                 f"{g.mae:,.0f} W/m², {'against' if g.mae < p.mae else 'worse than'} {p.mae:,.0f} for repeating the satellite value from two days earlier.")
    if chg:
        g, p = chg
        st.write(f"**Change.** The models use how much sunnier or duller a day will be than the last week. There GFS "
                 + (f"is the better guide: average error {g.mae_wm2:,.0f} against {p.mae_wm2:,.0f} W/m²" if change_better else
                    f"is not clearly the better guide: average error {g.mae_wm2:,.0f} against {p.mae_wm2:,.0f} W/m²")
                 + f", and correlation with the satellite {g['corr']:.2f} against {p['corr']:.2f}.")
    st.caption(f"The sunlight checks in steps 2 and 3 cover {early.span or 'the earlier test'}. Like the perfect-sunlight bar in step 4, they were added after that period had been scored. "
               "They describe the results and changed no model.")
with right:
    if daily is None or daily.empty:
        data.missing("Daily sunlight", "tables/sunlight_daily.csv")
    else:
        f = theme.figure(330, y="Average daylight sunlight (W/m²)")
        d = daily.set_index("target_date").asfreq("D")
        theme.line(f, d.index, d.sun_forecast, "NOAA forecast", c["sun"], unit=" W/m²")
        theme.line(f, d.index, d.sun_satellite, "Satellite estimate", c["sat"], unit=" W/m²")
        f.update_xaxes(tickformat="%b %Y", dtick="M1", hoverformat="%-d %b %Y")
        theme.show(f, "sun")

# ---- 3. sunlight to energy
link = data.table("sunlight_link", ["period", "corr", "slope", "lo", "hi"])
row = {} if link is None else {r["period"]: r for r in link.to_dict("records")}
t, dev = row.get("test"), row.get("development")
left, right = step(3, words.link_heading(t["lo"], t["hi"]) if t else "Then turn the sunlight into electricity")
with left:
    st.write("Each dot is one day. Further right means more forecast sunlight than in the last week; higher up means more power than in the last week.")
    if t:
        st.write(f"The link is {words.strength(t['corr'])}: correlation {t['corr']:.2f} (95% interval {t['lo']:.2f} to {t['hi']:.2f}). "
                 f"A day forecast to be 10% sunnier went with {abs(t['slope']) * 10:.0f}% {'more' if t['slope'] > 0 else 'less'} power."
                 + (f" In 2024 the correlation was {dev['corr']:.2f}." if dev else ""))
    st.write("Sunlight at three places cannot explain the whole country, so the models combine it with cloud, temperature, "
             "the hour and recent output.")
with right:
    if daily is None or daily.empty:
        data.missing("Sunlight against power", "tables/sunlight_daily.csv")
    else:
        d = daily.dropna(subset=["sun_rel", "gen_rel"])
        x, y = (d.sun_rel - 1) * 100, (d.gen_rel - 1) * 100
        f = theme.figure(350, x="Forecast sunlight compared with the last week", y="Power compared with the last week", hover="closest", legend=False)
        ref = dict(color=c["axis"], width=1)
        f.add_hline(y=0, line=ref)
        f.add_vline(x=0, line=ref)
        f.add_scatter(x=x, y=y, mode="markers", marker=dict(size=9, color=c["sun"], opacity=0.75, line=dict(width=1, color=c["surface"])),
                      customdata=d.target_date.dt.strftime("%-d %b %Y"),
                      hovertemplate="<b>%{y:+.0f}%</b> power<br><b>%{x:+.0f}%</b> sunlight<br>%{customdata}<extra></extra>")
        if t:
            ends = [x.min(), x.max()]
            f.add_scatter(x=ends, y=[y.mean() + t["slope"] * (e - x.mean()) for e in ends], mode="lines", hoverinfo="skip",
                          line=dict(color=c["ink2"], width=1.5, dash=theme.DASH))
        f.update_xaxes(ticksuffix="%", showgrid=True)
        f.update_yaxes(ticksuffix="%")
        theme.show(f, "link")

# ---- 4. does it work
def bars(rungs, key):
    """Horizontal error bars, first rung on top; rungs are (label, colour, error, possible in practice)."""
    q = rungs[::-1]
    f = theme.figure(70 + 62 * len(q), x="Average error (MW)", hover="closest", legend=False)
    f.add_bar(y=[r[0] for r in q], x=[r[2] for r in q], orientation="h", width=0.42,
              marker=dict(color=[r[1] if r[3] else theme.wash(r[1], 0.18) for r in q], line=dict(width=[0 if r[3] else 1.5 for r in q], color=[r[1] for r in q])),
              text=[f"{r[2]:,.0f}" for r in q], textposition="outside", cliponaxis=False, textfont=dict(color=c["ink"]),
              hovertemplate="<b>%{x:,.0f} MW</b><br>%{y}<extra></extra>")
    f.update_xaxes(tickformat=",.0f", showgrid=True, range=[0, max(r[2] for r in q) * 1.14])
    f.update_yaxes(showgrid=False)
    theme.show(f, key)


ladder = data.table("sunlight_ladder", ["step", "model_family", "mae"])
old = {} if ladder is None else ladder[ladder.model_family == "ridge"].set_index("step").mae.to_dict()
mae = {}
if T.points is not None:
    q = T.points[T.points.rows_set == ("all" if T.blind else "common" if (T.points.rows_set == "common").any() else "all")]
    mae = q.drop_duplicates("model").set_index("model").mae.to_dict()
RUNGS = [("Simple rule", c["rule"], mae.get(base), True), ("Past output only", c["lag"], mae.get("ridge_lag"), True),
         ("Plus NOAA forecast", c["wx"], mae.get("ridge_wx"), True)]
if T.blind:
    RUNGS.append(("Chosen model", c["wx"], mae.get("winner"), True))
perfect = ("Plus perfect sunlight<br>(impossible in practice)", c["sat"], old.get("lags_perfect_sun"), False)
RUNGS = [r for r in RUNGS + ([] if T.blind else [perfect]) if r[2] is not None and pd.notna(r[2])]


def remains(x):
    return (f"Even with satellite sunlight for the day itself, which nobody could have in advance, an error of {x:,.0f} MW would remain. "
            "Better sunlight forecasts at these places can remove only part of the error.")


left, right = step(4, words.works(gain, trees))
with left:
    st.write("**Average error** is the typical gap, in MW, between forecast and recorded output over daylight hours (mean absolute error, MAE). ")
    if T.blind:
        st.write(f"The results come from a blind test: {T.span}, a period used for no choice in the study and scored once. "
                 "Every model was fitted on 2024 data and fixed beforehand.")
    if gain:
        st.write(f"One linear model was given better and better information. The NOAA forecast adds sunlight, cloud and temperature. Over {gain['n_days']:,.0f} days, "
                 f"resampling whole weeks puts the error it removes at {words.span(gain['lo'], gain['hi'])} (95% interval)."
                 + (f" With boosted trees, a second type of model, the figure is {words.span(trees['lo'], trees['hi'])}." if trees else ""))
    board = data.table("experiment_leaderboard", ["label", "selected"])
    pick = [] if board is None else board.label[board.selected.astype(str).str.lower().isin(["true", "1", "1.0"])].tolist()
    chosen = "The chosen model" + (f" ({pick[0][:1].lower() + pick[0][1:]}, picked on late-2024 data)" if pick else "")
    rule = [(data.interval(T.boot, base, m), n) for m, n in (("winner", chosen), ("ridge_wx", "The linear model with the NOAA forecast"))]
    rule = next(((g, n) for g, n in rule if g), None)
    if alone := data.interval(T.boot, base, "ridge_lag"):
        st.write({"better": "Past output alone already beats the simple rule.", "worse": "Past output alone does worse than the simple rule.",
                  "unclear": "Past output alone is not clearly better than the simple rule."}[words.verdict(alone["lo"], alone["hi"])])
    if rule:
        st.write(words.against(rule[0], rule[1], "the simple rule") + f" That rule takes {data.rule_text()}.")
    if T.blind and rule and (late := words.lead_over_time(data.quarters(T.points), data.refit_skill(T.points))):
        st.write(late)
with right:
    if not RUNGS:
        data.missing("Average error by step", "tables/point_metrics.csv")
    else:
        bars(RUNGS, "ladder")
        if T.blind and "mae_share" in T.points and (T.points.model == "winner").any():
            w = T.points[T.points.model == "winner"].drop_duplicates("rows_set").set_index("rows_set").mae_share
            mon = next((k for k in w.index if k.startswith("monsoon")), None)
            st.caption(f"The chosen model's error is {w['all']:.1%} of average output"
                       + (f": {w[mon]:.1%} in the monsoon months, June to September, and {w['other months']:.1%} in the others." if mon and "other months" in w else "."))
        if not T.blind and "lags_perfect_sun" not in old:
            st.caption("The perfect-sunlight comparison is not available yet (`tables/sunlight_ladder.csv` is missing).")
if not T.blind and "lags_perfect_sun" in old:
    left.write(remains(old["lags_perfect_sun"]))
if T.blind and early.rows is not None:
    g = data.interval(early.boot, "ridge_lag", "ridge_wx")
    with st.expander(f"Earlier test, {early.span}, with perfect sunlight"):
        x, y = st.columns((1, 1.35), gap="large")
        if g:
            x.write(f"{words.works(g)} (95% interval {words.span(g['lo'], g['hi'])}). Some of these scores were known while later parts of the study were designed.")
        if "lags_perfect_sun" in old:
            x.write(remains(old["lags_perfect_sun"]))
            with y:
                bars([(n, k, old[s], ok) for n, k, s, ok in (("Simple rule", c["rule"], "baseline", True), ("Past output only", c["lag"], "lags", True),
                      ("Plus NOAA forecast", c["wx"], "lags_forecast_sun", True), (*perfect[:2], "lags_perfect_sun", False)) if s in old], "ladder_early")

# ---- 5. limits
step(5, "What the forecast does not settle", None)
qm = T.quant
k = st.columns(3, gap="large")
with k[0]:
    st.markdown("**How sure to be**")
    q = None if qm is None else qm[qm.model == ("hgb_wx" if (qm.model == "hgb_wx").any() else "hgb_lag")].drop_duplicates("calibrated").set_index("calibrated")
    if q is not None and {True, False} <= set(q.index):
        w = q.width80_mean[True] / q.width80_mean[False] - 1
        st.write(f"Bands meant to hold 80% of readings held {q.coverage80[False]:.0%}. After adjustment they held {q.coverage80[True]:.0%}, "
                 f"with bands {abs(w):.0%} {'wider' if w > 0 else 'narrower'}.")
    else:
        st.write("Uncertainty bands need their own test.")
    st.page_link(EVIDENCE, label="Evidence", icon=":material/arrow_forward:")
with k[1]:
    st.markdown("**Who pays when it is wrong**")
    st.write("A better forecast can shrink the total cost of errors. Who carries that cost is set by rules, not by the forecast.")
    st.page_link(LIMITS, label="Who pays", icon=":material/arrow_forward:")
with k[2]:
    st.markdown("**What happens on the ground**")
    st.write("One national number says nothing about land, water, jobs or any single solar park.")
    st.page_link(LIMITS, label="Limits", icon=":material/arrow_forward:")
