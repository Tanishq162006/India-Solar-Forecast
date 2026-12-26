import json

import pandas as pd
import streamlit as st

from app_lib import data, theme, words

st.title("Evidence", anchor=False)
c, base, df = theme.pal(), data.baseline(), data.predictions(stop=False)
T = data.test(df)
MW = theme.number()
INPUTS = {"none": "Simple rule", "lags": "Past output only", "weather3": "+ weather at 3 places", "weather8": "+ weather at 8 places"}


def stages():
    """The stage table of docs/experiment_plan.md as (stage, dates, use) rows."""
    out, on = [], False
    for ln in (data.doc("experiment_plan.md") or "").splitlines():
        cells = [x.strip() for x in ln.strip().strip("|").split("|")]
        if ln.startswith("|") and len(cells) == 3:
            on = on or cells[0] == "Stage"
            if on and cells[0] != "Stage" and set(cells[0]) - set("-: "):
                out.append(cells)
        elif on:
            break
    return out


def settings(p):
    try:
        p = json.loads(p)
        return ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in p.items()) if isinstance(p, dict) else ""
    except (TypeError, ValueError):
        return "" if pd.isna(p) else str(p)


def outcome(lb):
    """How the validation winner fared on 2025, in words computed from the leaderboard and its intervals."""
    w = lb[lb.selected].iloc[0]
    best = lb.loc[lb.test_mae.idxmin()]
    place = int((lb.test_mae < w.test_mae).sum()) + 1
    txt = (f"**{w.label}** ({w.inputs.lower()}) had the lowest validation error, {w.valid_mae:,.0f} MW, and is the chosen model. ")
    if place == 1:
        txt += f"It also had the lowest error of all {len(lb)} entries in January to June 2025, {w.test_mae:,.0f} MW."
    else:
        txt += (f"In January to June 2025 it ranked {place} of {len(lb)} at {w.test_mae:,.0f} MW. The lowest was {best.label} ({best.inputs.lower()}) at {best.test_mae:,.0f} MW")
        if pd.notna(best.lo):
            txt += (f", but that gap cannot be told from zero (95% interval {words.span(best.lo, best.hi)})." if best.lo <= 0 <= best.hi else
                    f", a clear gap (95% interval {words.span(best.lo, best.hi)}).")
        else:
            txt += "."
    o = lb[~lb.selected].dropna(subset=["lo", "hi"])
    if len(o):
        tie, less, more = ((o.lo <= 0) & (o.hi >= 0)).sum(), (o.hi < 0).sum(), (o.lo > 0).sum()
        txt += (f" Of the other {len(o)} entries, {tie} cannot be told apart from the chosen model on that period, {more} {'has' if more == 1 else 'have'} clearly higher error "
                f"and {less or 'none'} {'has' if less == 1 else 'have'} clearly lower error.")
    return txt


# ---- 1. the leading test
PAIRS = [("ridge_lag", "ridge_wx"), ("hgb_lag", "hgb_wx"), (base, "winner"), (base, "ridge_wx"), (base, "hgb_wx"), (base, "ridge_lag"), (base, "hgb_lag")]
WHAT = {"hgb": "Boosted trees", "ridge": "Linear model", "winner": "Chosen model"}


def pair_label(a, b):
    m = WHAT[b.split("_")[0]]
    return (f"{m}: adding NOAA weather" if a != base else f"{m} {'' if b == 'winner' else 'with weather' if '_wx' in b else 'on past output'}<br>against the simple rule").replace(" <br>", "<br>")


def pairs(boot, key):
    """Dots with intervals for the fixed list of comparisons, and a note if the block length changes a reading."""
    q = [(a, b, r) for a, b in PAIRS if (r := data.interval(boot, a, b))][::-1]
    if not q:
        data.missing("Paired comparisons", "tables/bootstrap.csv")
        return
    f = theme.figure(70 + 48 * len(q), x="Error removed (MW)", hover="closest", legend=False)
    theme.zero(f)
    for a, b, r in q:
        cc, d = theme.color(b), r["mean_diff_mw"]
        f.add_scatter(x=[d], y=[pair_label(a, b)], mode="markers", marker=theme.dots(cc, 12),
                      error_x=dict(type="data", symmetric=False, array=[r["hi"] - d], arrayminus=[d - r["lo"]], color=cc, thickness=2, width=0),
                      hovertemplate=f"<b>{d:+,.0f} MW</b><br>95% interval {words.span(r['lo'], r['hi'])}<extra></extra>")
    f.update_xaxes(tickformat="+,.0f", showgrid=True)
    f.update_yaxes(showgrid=False, range=[-0.6, len(q) - 0.4])
    theme.show(f, key)
    turn = [pair_label(a, b).replace("<br>", " ") for a, b, _ in q[::-1]
            if len({words.verdict(x.lo, x.hi) for x in boot[(boot.a == a) & (boot.b == b)].itertuples()}) > 1]
    if turn:
        st.write(f"The reading changes with the resampling block length ({words.joined(f'{x:g}' for x in sorted(boot.block_days.unique()))} days) for "
                 f"{words.joined(t[0].lower() + t[1:] for t in turn)}, so that evidence is weaker.")


if T.blind:
    g, quarter = data.interval(T.boot, base, "winner"), data.quarters(T.points)
    st.header(words.lead_heading(g, quarter), anchor=False)
    info = data.record(blind=True)
    st.write(f"The blind test covers {T.span}. No forecast, setting or choice had used this period, and it was scored once"
             + (f": {info['hours_scored']:,} daylight hours on {info['days_scored']:,} of {info['days']:,} days." if {"hours_scored", "days_scored", "days"} <= set(info) else ".")
             + (" " + words.against(g, "The chosen model, picked on late-2024 data in the comparison below,", "the simple rule") if g else ""))
    if quarter is not None and len(quarter):
        st.write(words.lead_over_time(quarter, data.refit_skill(T.points)))
        x = [r.label + (f"<br>{r.n_days:.0f} days only" if r.partial else "") for r in quarter.itertuples()]
        f = theme.figure(280, y="Lead over simple rule")
        f.add_hline(y=0, line=dict(color=c["ink2"], width=1.5, dash=theme.DASH))
        for col, lab, dash in (("winner", "Fixed on 2024 data", "solid"), ("winner_monthly", "Refitted every month", "dot")):
            theme.line(f, x, quarter[col], lab, c["wx"], mode="lines+markers", line=dict(dash=dash), marker=theme.dots(c["wx"], 10, hollow=dash == "dot"),
                       hovertemplate="<b>%{y:+.1%}</b>")
        f.update_yaxes(tickformat=".0%")
        f.update_xaxes(type="category")
        theme.show(f, "quarters")
        st.caption("Share of the simple rule's error that is removed; below zero the rule was better. Quarters have no intervals here, so single points are uncertain. "
                   "Model age cannot be separated from season and added capacity.")

adds = {words.verdict(r["lo"], r["hi"]) for a, b in PAIRS[:2] if (r := data.interval(T.boot, a, b))}
st.header("How large are the differences?" if not adds else f"The effect of forecast weather in the {T.name} is mixed or unclear" if adds not in ({"better"}, {"worse"}) else
          f"Forecast weather {'lowers' if adds == {'better'} else 'raises'} the error in the {T.name}", anchor=False)
if not T.blind and T.span:
    st.write(f"The test covers {T.span}. The models were fitted on 2024 data only.")
if T.boot is None:
    data.missing("Paired comparisons", "tables/bootstrap.csv")
else:
    st.write("Each dot compares two forecasts on the same days; the line is the 95% interval from resampling whole weeks. A line that crosses zero settles nothing.")
    pairs(T.boot, "pairs")

if T.blind and T.points is not None and "mae_share" in T.points:
    w = T.points.pivot_table(index="model", columns="rows_set", values="mae_share") * 100
    level = T.points.drop_duplicates("rows_set").set_index("rows_set").mean_output
    mon = next((k for k in w if k.startswith("monsoon")), None)
    if mon and {"all", "other months"} <= set(w) and base in w.index and "winner" in w.index:
        less = {k: w.loc["winner", k] < w.loc[base, k] for k in (mon, "other months")}
        st.subheader(f"The chosen model has {'a lower' if less[mon] else 'no lower'} error than the simple rule in the monsoon"
                     + (f", and {'a lower' if less['other months'] else 'no lower'} one in other months" if less[mon] != less["other months"] else " and in other months"), anchor=False)
    st.write("Output changes with the season and as solar capacity is added, so errors are also given as a share of average output.")
    order = [m for m in (*data.RULES, *data.MODELS) if m in w.index]
    order = [base, *(m for m in order if m != base)] if base in order else order
    a = T.points[T.points.rows_set == "all"].drop_duplicates("model").set_index("model")
    t = pd.DataFrame({"Forecast": [data.name(m) for m in order], "Average error (MW)": a.mae.reindex(order).round(0).to_numpy(), "Share of output": w["all"].reindex(order).to_numpy()})
    if mon:
        t["Monsoon months"], t["Other months"] = w[mon].reindex(order).to_numpy(), w["other months"].reindex(order).to_numpy()
    pc = theme.number("%.1f%%")
    st.dataframe(t, hide_index=True, column_config={"Average error (MW)": MW, "Share of output": pc, "Monsoon months": pc, "Other months": pc})
    if mon:
        st.caption(f"Monsoon months are June to September. Average output was {level[mon]:,.0f} MW in them and {level['other months']:,.0f} MW in the others.")
    qs = sorted(k for k in w if len(k) == 6 and k[4] == "Q")
    if qs:
        with st.expander("Error by quarter, as a share of output"):
            t = w.loc[order, qs].rename(index=data.name, columns=lambda k: f"{k[:4]} {k[4:]}").rename_axis("Forecast")
            st.dataframe(t, column_config={x: pc for x in t})
with st.expander("All paired comparisons and block lengths"):
    raw = data.table("bootstrap", data.BOOT, T.blind)
    if raw is None:
        data.missing("Paired comparisons", "tables/bootstrap.csv")
    else:
        dm = None if T.blind else data.table("dm_hac", ["a", "b", "dm_p"])
        t = raw if dm is None else raw.merge(dm[["a", "b", "dm_p"]].drop_duplicates(["a", "b"]), on=["a", "b"], how="left")
        cols = {"b": "Forecast", "a": "Compared with", "block_days": "Block (days)", "mean_diff_mw": "Error removed (MW)", "lo": "Low", "hi": "High",
                "skill": "Relative", "dm_p": "Diebold–Mariano p", "n_days": "Days"}
        t = t.reindex(columns=list(cols)).dropna(axis=1, how="all")
        t["a"], t["b"], t["skill"] = t.a.map(data.name), t.b.map(data.name), t.skill * 100
        t = t.round({"mean_diff_mw": 0, "lo": 0, "hi": 0, "dm_p": 3}).rename(columns=cols)
        st.dataframe(t, hide_index=True, column_config={"Relative": theme.number("%.1f%%"), "Error removed (MW)": MW, "Low": MW, "High": MW})

# ---- 2. model experiment
st.header("How was the model chosen?", anchor=False)
lb = data.table("experiment_leaderboard", ["model", "label", "features", "valid_mae", "selected", "test_mae"])
if lb is None:
    data.missing("The model experiment", "tables/experiment_leaderboard.csv")
else:
    plan = stages()
    if plan and T.blind:
        plan.append(["Blind test", T.span, "score once, choose nothing"])
    if plan:
        for box, (stage, dates, use) in zip(st.columns(len(plan)), plan):
            with box.container(border=True, height="stretch"):
                st.markdown(f"**{stage}**  \n{dates.replace('-', '–')}")
                st.caption(use[:1].upper() + use[1:])
    lb["features"] = lb.features.fillna("none")
    lb["selected"] = lb.selected.astype(str).str.lower().isin(["true", "1", "1.0"])
    lb["inputs"] = lb.features.map(INPUTS).fillna(lb.features)
    vs = data.table("experiment_vs_winner", ["model", "features", "other_minus_winner_mw", "lo", "hi"])
    gap = ["other_minus_winner_mw", "lo", "hi"]
    if vs is None:
        lb[gap] = float("nan")
    else:
        lb = lb.merge(vs.assign(features=vs.features.fillna("none"))[["model", "features", *gap]], on=["model", "features"], how="left")
    lb = lb.sort_values("valid_mae").reset_index(drop=True)
    if lb.selected.any():
        st.write(outcome(lb))
    st.write("Scores for some models on January to June 2025 were known before this experiment, so that period is a follow-up comparison here, not a blind test. Nothing was chosen from it.")

    sets = [k for k in INPUTS if k != "none" and (lb.features == k).any()]
    if sets:
        won = lb.features[lb.selected]
        first = won.iloc[0] if len(won) and won.iloc[0] in sets else sets[-1]
        pick = st.segmented_control("Inputs", sets, default=first, required=True, format_func=INPUTS.get, key="inputs")
        q = lb[lb.features.isin([pick, "none"])].dropna(subset=["valid_mae", "test_mae"]).iloc[::-1]
        y = [r.label + ("<br><b>chosen on validation</b>" if r.selected else "") for r in q.itertuples()]
        col = [c["rule"] if k == "none" else c["lag"] if k == "lags" else c["wx"] for k in q.features]
        f = theme.figure(90 + 34 * len(q), x="Average error (MW)", hover="closest")
        for a, b, yy, cc in zip(q.valid_mae, q.test_mae, y, col):
            f.add_scatter(x=[a, b], y=[yy, yy], mode="lines", line=dict(color=theme.wash(cc, 0.4), width=2), showlegend=False, hoverinfo="skip")
        for x, lab, hollow in ((q.valid_mae, "Validation, late 2024", True), (q.test_mae, "Follow-up, early 2025", False)):
            f.add_scatter(x=x, y=y, mode="markers", showlegend=False,
                          marker=dict(size=11, color=c["surface"] if hollow else col, line=dict(width=2, color=col if hollow else c["surface"])),
                          hovertemplate="<b>%{x:,.0f} MW</b><br>" + lab + "<extra></extra>")
            f.add_scatter(x=[None], y=[None], mode="markers", name=lab, marker=theme.dots(c["ink2"], 11, hollow))
        f.update_xaxes(tickformat=",.0f", showgrid=True)
        f.update_yaxes(showgrid=False, range=[-0.6, len(q) - 0.4])
        theme.show(f, "experiment")
        st.caption("Grey entries are simple rules that need no model.")

    cols = {"label": "Model", "inputs": "Inputs", "valid_mae": "Validation error", "test_mae": "Early 2025 error", "other_minus_winner_mw": "Gap to chosen",
            "lo": "Gap, low", "hi": "Gap, high", "test_skill": "Better than simple rule", "test_mae_refit": "Early 2025 error, refitted monthly",
            "cv_mae": "Tuning error", "params": "Settings"}
    t = lb.reindex(columns=list(cols)).copy()
    t["label"] = t.label.where(~lb.selected, t.label + " (chosen)")
    t["test_skill"] = pd.to_numeric(t.test_skill, errors="coerce") * 100
    t["params"] = t.params.map(settings)
    t = t.dropna(axis=1, how="all")
    mw = [k for k in ("valid_mae", "test_mae", *gap, "test_mae_refit", "cv_mae") if k in t]
    t = t.round({k: 0 for k in mw}).rename(columns=cols)
    st.dataframe(t, hide_index=True, placeholder="–", height=min(35 * (len(t) + 1) + 3, 388),
                 column_config={cols[k]: MW for k in mw} | {cols["test_skill"]: theme.number("%.1f%%")})
    st.caption("Errors and gaps in MW, sorted by validation error. The gap is each entry's early 2025 error minus the chosen model's, with a 95% interval. "
               "With this many comparisons, a few intervals can exclude zero by chance.")

# ---- 3. where the errors fall
st.header("When is the forecast wrong?", anchor=False)
shown = (base, "ridge_lag", "ridge_wx", *(["winner"] if T.blind else []))
if T.blind:
    by = {} if T.rows is None else {k: data.errors_by(T.rows, k, (*data.RULES, *data.MODELS)) for k in ("hour", "month")}
else:
    by = {"hour": data.table("metrics_by_hour", ["rows_set", "model", "hour", "mae"]), "month": data.table("metrics_by_month", ["rows_set", "model", "month", "mae"])}
have = [k for k, t in by.items() if t is not None]
if not have:
    data.missing("Errors by hour and month", "tables/metrics_by_hour.csv")
else:
    x1, x2 = st.columns(2)
    key = x1.segmented_control("Group by", have, default=have[0], required=True, key="by", format_func={"hour": "Hour of day", "month": "Month"}.get)
    t = by[key]
    rs = "common" if (t.rows_set == "common").any() else "all"
    if data.differs(t, [key]):
        rs = x2.segmented_control("Days", ["common", "all"], default=rs, required=True, key="rows_set",
                                  format_func={"common": "With weather data", "all": "All scored"}.get)
    t = t[t.rows_set == rs]
    f = theme.figure(320, x="Hour starting" if key == "hour" else None, y="Average error (MW)")
    for m in shown:
        g = t[t.model == m].sort_values(key)
        if len(g):
            theme.line(f, g[key], g.mae, data.name(m), theme.color(m), mode="lines+markers", marker=theme.dots(theme.color(m), hollow=m == "winner"),
                       line=dict(dash="dot" if m == "winner" else "solid"))
    f.update_yaxes(rangemode="tozero", tickformat=",.0f")
    f.update_xaxes(**(dict(dtick=3, tick0=0) if key == "hour" else dict(type="date", tickformat="%b<br>%Y", hoverformat="%b %Y")))
    theme.show(f, "errors_by")
    with st.expander("Table for every model"):
        w = t.pivot_table(index=key, columns="model", values="mae", observed=True)
        w = w[[m for m in (*data.RULES, *data.MODELS) if m in w]].rename(columns=data.name).round(0)
        st.dataframe(w, column_config={x: MW for x in w})

# ---- 4. bands
qm = T.quant
if not T.blind:
    rel = data.table("reliability", ["model", "calibrated", "nominal", "empirical"])
else:
    rel = None if T.rows is None else data.reliability(T.rows, "hgb_wx")
hm = next((m for m in ("hgb_wx", "hgb_lag") for t in (rel, qm) if t is not None and (t.model == m).any()), None)
qh = None if qm is None else qm[qm.model == hm].drop_duplicates("calibrated").set_index("calibrated")
both = qh is not None and {True, False} <= set(qh.index)
worse = both and qh.pinball_mean[True] > qh.pinball_mean[False]
low = rel is not None and (lambda r: len(r) and (r.empirical < r.nominal).all())(rel[(rel.model == hm) & rel.calibrated & (rel.nominal <= 0.5)])
st.header("Can the uncertainty bands be trusted?" if not both else
          f"Adjusting the uncertainty bands {'made them worse' if worse else 'did not make them worse'} overall", anchor=False)
left, right = st.columns([1, 1.3], gap="large")
with left:
    if not both:
        data.missing("Band scores", "tables/quantile_metrics.csv")
    else:
        st.write("A stated 20% chance of falling below a level should come true 20% of the time. An adjustment learned on "
                 f"late-2024 errors moved the share of readings inside the 80% band from {qh.coverage80[False]:.1%} to {qh.coverage80[True]:.1%}.")
        st.write(f"The overall band score (pinball loss, lower is better) went from {qh.pinball_mean[False]:,.0f} to {qh.pinball_mean[True]:,.0f} MW."
                 + (" The late-2024 errors did not repeat in the test, so the correction pushed the lower and middle levels too low." if worse and low else ""))
        st.write("Coverage is measured, not guaranteed: neighbouring days are related, which breaks the assumption behind the usual guarantee.")
with right:
    if rel is None or hm is None:
        data.missing("Reliability", "tables/reliability.csv")
    else:
        f = theme.figure(340, x="Stated share below the level", y="Actual share", hover="closest")
        f.add_scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect match", line=dict(color=c["ink2"], width=1.5, dash=theme.DASH), hoverinfo="skip")
        for k in (False, True):
            g = rel[(rel.model == hm) & (rel.calibrated == k)].sort_values("nominal")
            if len(g):
                theme.line(f, g.nominal, g.empirical, "After adjustment" if k else "Before adjustment", theme.color(hm), mode="lines+markers",
                           line=dict(dash="solid" if k else "dot"), marker=theme.dots(theme.color(hm), 9, hollow=not k),
                           hovertemplate="Stated %{x:.0%}, actual <b>%{y:.0%}</b>")
        f.update_xaxes(tickformat=".0%", range=[0, 1], showgrid=True)
        f.update_yaxes(tickformat=".0%", range=[0, 1])
        theme.show(f, "rel")
cov = None if T.blind else data.table("coverage_by", ["model", "by", "key", "coverage80"])
if qm is not None or cov is not None:
    with st.expander("Band scores by model" + ("" if cov is None else ", hour and month")):
        if qm is not None:
            cols = {"model": "Model", "calibrated": "Adjusted", "coverage80": "Inside 80% band", "width80_mean": "Average width (MW)", "pinball_mean": "Band score (MW)",
                    "crossings_raw": "Hours with levels out of order"}
            t = qm.drop_duplicates(["model", "calibrated"]).reindex(columns=list(cols)).copy()
            t["model"], t["calibrated"], t["coverage80"] = t.model.map(data.name), t.calibrated.map({True: "Yes", False: "No"}), t.coverage80 * 100
            st.dataframe(t.round({"width80_mean": 0, "pinball_mean": 0}).rename(columns=cols), hide_index=True,
                         column_config={"Inside 80% band": theme.number("%.1f%%"), "Average width (MW)": MW, "Band score (MW)": MW})
        if cov is not None:
            st.caption("Share of readings inside the adjusted 80% band")
            for box, k in zip(st.columns(2), ("hour", "month")):
                g = cov[cov.by == k].copy()
                g["key"] = pd.to_numeric(g.key) if k == "hour" else g.key
                g = (g.pivot_table(index="key", columns="model", values="coverage80") * 100).rename(columns=data.name).rename_axis(k.capitalize())
                box.dataframe(g, column_config={x: theme.number("%.0f%%") for x in g})

# ---- 5. whole days
paths = data.table("paths_scores", ["period", "model", "label", "energy", "mean_cover80", "ramp_cover80", "selected"])
gains = data.table("paths_vs_independent", ["period", "model", "score", "gain", "lo", "hi", "gain_share"])
test = None if paths is None else paths[paths.period == "test"]
best = None if test is None else next(iter(test.model[test.selected.astype(str).str.lower() == "true"]), None)  # chosen on late 2024, before either test
if T.blind:
    new, g = data.table("paths_scores", ["model", "label", "energy", "mean_cover80", "ramp_cover80"], True), data.table("paths_vs_independent", ["model", "score", "lo", "hi"], True)
    if new is not None:
        test, gains = new, None if g is None else g.rename(columns={"skill": "gain_share", "mean_diff_mw": "gain"}).assign(period="test")
chosen = None if test is None else test[test.model == best]
solo = None if test is None else test[test.model == "independent"]
st.header("Simulating the whole day", anchor=False)
if chosen is None or chosen.empty or solo.empty:
    data.missing("Simulated days", "tables/paths_scores.csv")
else:
    p, i = chosen.iloc[0], solo.iloc[0]
    left, right = st.columns([1, 1.3], gap="large")
    with left:
        st.write("The bands above treat one hour at a time. A day's average output or its steepest hourly change depends on how errors persist, so whole days were "
                 "simulated. The process chosen on validation is a mean-reverting random process: errors drift back toward the forecast over a few hours"
                 + (", and their spread is updated from recent errors." if "updated" in p.label else "."))

        def gain_text(score, subject):
            g = None if gains is None else gains[(gains.period == "test") & (gains.model == p.model) & (gains.score == score)]
            if g is None or g.empty:
                return ""
            g = g.iloc[0]
            rng = f"95% interval {words.span(g.lo, g.hi)}"
            return {"better": f"{subject} improves by {g.gain_share:.0%} ({rng}).", "worse": f"{subject} gets worse by {-g.gain_share:.0%} ({rng}).",
                    "unclear": f"{subject} is not clearly better: the interval includes zero ({rng})."}[words.verdict(g.lo, g.hi)]

        st.write(" ".join(filter(None, ["Against hours drawn independently:", gain_text("energy", "the score for the whole day (energy score)"),
                                        gain_text("ramp_crps", "The score for the largest hourly change"), gain_text("mean_crps", "The score for the daily average")])))
    with right:
        y = ["Largest hourly change", "Daily average"]
        f = theme.figure(250, x="Share of days inside the 80% band", hover="closest")
        f.add_vline(x=0.8, line=dict(color=c["ink2"], width=1.5, dash=theme.DASH), annotation_text="Target 80%", annotation_position="top",
                    annotation_font=dict(color=c["ink2"], size=12))
        for r, lab, cc in ((i, "Hours independent", c["rule"]), (p, "Mean-reverting process", c["wx"])):
            f.add_scatter(x=[r.ramp_cover80, r.mean_cover80], y=y, mode="markers+text", name=lab, marker=theme.dots(cc, 13), cliponaxis=False,
                          text=[f"{v:.0%}" for v in (r.ramp_cover80, r.mean_cover80)], textposition=[f"middle {'right' if v >= 0.8 else 'left'}" for v in (r.ramp_cover80, r.mean_cover80)], textfont=dict(color=c["ink2"]),
                          hovertemplate="<b>%{x:.0%}</b><br>%{y}<extra>" + lab + "</extra>")
        f.update_xaxes(tickformat=".0%", range=[0, 1.02], showgrid=True)
        f.update_yaxes(showgrid=False, range=[-0.7, 1.6])
        f.update_layout(margin_t=64, legend_y=1.14)
        theme.show(f, "paths")
    with st.expander("All simulation methods"):
        cols = {"label": "Method", "energy": "Energy score", "mean_crps": "Daily average, score", "mean_cover80": "Daily average, inside 80% band",
                "ramp_crps": "Largest change, score", "ramp_cover80": "Largest change, inside 80% band"}
        t = test.sort_values("energy").reindex(columns=list(cols)).copy()
        t["label"] = t.label.where(t.label != p.label, t.label + " (chosen)")
        t[["mean_cover80", "ramp_cover80"]] *= 100
        t = t.round({k: 0 for k in ("energy", "mean_crps", "ramp_crps")}).rename(columns=cols)
        st.dataframe(t, hide_index=True, column_config={v: theme.number("%.0f%%" if "cover" in k else "localized") for k, v in cols.items() if k != "label"})
        st.caption(f"{i.n_days:,.0f} complete days of the {T.name}. Scores in MW, lower is better.")

# ---- 6. robustness
def sensitivity():
    sens = data.table("sensitivity", ["check", "model", "mae"])
    return None if sens is None else sens.pivot_table(index="check", columns="model", values="mae", sort=False).reindex(
        columns=[base, "ridge_lag", "ridge_wx", "hgb_lag", "hgb_wx"]).dropna(axis=1, how="all")


def other_measures(pts, rows_set, title):
    p = None if pts is None else pts[pts.rows_set == rows_set]
    if p is not None and len(p):
        with st.expander(title):
            cols = {"model": "Forecast", "mae": "Average error", "rmse": "Root mean square error", "bias": "Bias", "ramp_mae": "Error in hourly change", "n": "Hours"}
            t = p.reindex(columns=list(cols)).sort_values("mae").round(0)
            t["model"] = t.model.map(data.name)
            st.dataframe(t.rename(columns=cols), hide_index=True, column_config={x: MW for x in list(cols.values())[1:]})
            st.caption("MW, daylight hours. Positive bias means the forecast was too high on average.")


w = sensitivity()
if w is None:
    st.header("Do the scoring choices matter?", anchor=False)
    data.missing("Robustness checks", "tables/sensitivity.csv")
else:
    rk = w.rank(axis=1)
    same = int((rk == rk.iloc[0]).all(axis=1).sum())
    st.header("The ranking holds under every scoring rule tried" if same == len(w) else f"The ranking holds under {same} of {len(w)} scoring rules", anchor=False)
    st.write("Unreliable readings were flagged by rules set on 2024 data. The scores for January to June 2025 were repeated with those rules relaxed, and with other hours and days.")
    with st.expander("Average error (MW) under each scoring rule"):
        st.dataframe(w.round(0).rename(columns=data.name).rename_axis("Scoring rule"), column_config={data.name(m): MW for m in w})
if T.blind:
    raw = data.table("bootstrap", [*data.BOOT, "group"], True)
    g = None if raw is None else raw[(raw.group == "c") & (raw.block_days == 7)]
    if g is not None and len(g):
        v = [words.verdict(x.lo, x.hi) for x in g.itertuples()]
        n = {k: v.count(k) for k in ("better", "worse", "unclear")}
        st.write("The study first read each hour as centred on its label. Grid-India's 15-minute readings showed that a label marks the start of the hour, so every model was retrained. "
                 f"In the blind test the corrected version has clearly lower error for {n['better']} of {len(g)} models, clearly higher error for {n['worse']} and no clear difference for {n['unclear']}.")
other_measures(T.points, "all" if T.blind else "common" if T.points is not None and (T.points.rows_set == "common").any() else "all", f"Other error measures for the {T.name}")
if T.blind:
    old = data.test(df, "early")
    if old.boot is not None:
        with st.expander(f"Earlier test{', ' + old.span if old.span else ''}"):
            pairs(old.boot, "pairs_early")
