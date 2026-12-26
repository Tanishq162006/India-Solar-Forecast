import pandas as pd
import streamlit as st

from app_lib import data, theme, words
from isf.scheduling import allocate, loss_components, optimal_quantile

st.title("Who pays & limits", anchor=False)
c, base, df = theme.pal(), data.baseline(), data.predictions(stop=False)
T = data.test(df)
RATIO = {1: "50", 2: "33", 4: "20"}  # suggested quantile for each cost ratio; offered only if it was modelled


def losses(s, cols, ratio):
    out = {}
    for k, col in cols.items():
        sh, ex = loss_components(s[col], s.y_raw, ratio, 1)
        out[k] = (float(sh.mean()), float(ex.mean()))
    return out


def simulator():
    model = next((m for m in ("hgb_wx", "hgb_lag") if f"q__{m}__50" in df and df[f"q__{m}__50"].notna().any()), None)
    ratios = [r for r, q in RATIO.items() if model and f"q__{model}__{q}" in df]
    if not ratios:
        st.warning("No forecast bands are stored, so no schedule can be suggested.")
        return
    a, b, d = st.columns(3)
    ratio = a.segmented_control("Cost of 1 MW short against 1 MW extra", ratios, default=2 if 2 in ratios else ratios[0], required=True,
                                format_func=lambda r: f"{r} to 1", key="ratio")
    scope = b.segmented_control("Period", ["all", "day"], default="all", required=True, key="scope", format_func={"all": f"Whole {T.name}", "day": "One day"}.get)
    tau = optimal_quantile(ratio, 1)
    cols = {"Suggested": f"q__{model}__{RATIO[ratio]}", "Middle of the band": f"q__{model}__50", "Simple rule": f"p__{base}"}
    if ratio == 1:
        del cols["Middle of the band"]  # identical to the suggestion
    cols = {k: v for k, v in cols.items() if v in df}
    every = df[df.counts].dropna(subset=list(cols.values()))
    whole = every[every.test == ("blind" if T.blind else "early")]
    s = whole
    if scope == "day":
        with d:
            day = data.pick_day(df, "sched_day")
        s = every[every.target_date == day]
    if s.empty:
        st.info("No daylight hours are scored for this selection.", icon=":material/flag:")
        return
    loss, full = losses(s, cols, ratio), losses(whole, cols, ratio)
    total = {k: sum(v) for k, v in loss.items()}

    left, right = st.columns([1, 1.35], gap="large")
    with left:
        st.write(f"At {ratio} to 1, the expected loss is smallest when the schedule sits at the {tau:.0%} level of the forecast"
                 + (", its middle, because both errors cost the same." if ratio == 1 else ", below its middle, because promising too much costs more."))
        worse = [k for k in cols if k != "Suggested" and sum(full["Suggested"]) > sum(full[k])]
        if worse:
            st.warning(f"Over the whole {T.name} the suggested schedule lost more than the {words.joined(k.lower() for k in worse)}. "
                       "The rule needs accurate bands; see Evidence for how these performed.", icon=":material/report:")
    with right:
        ks = list(cols)[::-1]
        f = theme.figure(70 + 44 * len(ks), x="Average loss (weighted MW)", hover="closest", legend=False)
        f.add_bar(y=ks, x=[total[k] for k in ks], orientation="h", width=0.45, marker=dict(color=[theme.color(model) if k == "Suggested" else c["rule"] for k in ks]),
                  text=[f"{total[k]:,.0f}" for k in ks], textposition="outside", cliponaxis=False, textfont=dict(color=c["ink"]), customdata=[loss[k] for k in ks],
                  hovertemplate="<b>%{x:,.0f}</b> weighted MW<br>Too little delivered: %{customdata[0]:,.0f}<br>Extra delivered: %{customdata[1]:,.0f}<extra></extra>")
        f.update_xaxes(tickformat=",.0f", showgrid=True, range=[0, max(max(total.values()) * 1.16, 1)])
        f.update_yaxes(showgrid=False)
        theme.show(f, "loss")

    st.subheader("A sharing rule moves the loss; it does not shrink it", anchor=False)
    short, exc = loss["Suggested"]
    x, y = st.columns(2, gap="large")
    a_s = x.slider("Developer's share when too little is delivered", 0, 100, 50, 5, key="alpha_short", format="%d%%") / 100
    a_e = y.slider("Developer's share when extra is delivered", 0, 100, 50, 5, key="alpha_excess", format="%d%%") / 100
    try:
        r = {k: float(v) for k, v in allocate(short, exc, a_s, a_e).items()}
    except (AssertionError, ValueError) as e:
        st.error(f"The split could not be computed: {e}")
        return
    m = st.columns(3)
    m[0].metric("Developer", f"{r['developer']:,.0f}", border=True)
    m[1].metric("Buyer or grid", f"{r['buyer_grid']:,.0f}", border=True)
    m[2].metric("Total, suggested schedule", f"{r['total']:,.0f}", border=True)
    if abs(r["developer"] + r["buyer_grid"] - (short + exc)) <= 1e-6 * max(1, short + exc):
        st.caption(f":material/check: The two shares add up to the total: {r['developer']:,.1f} + {r['buyer_grid']:,.1f} = {r['total']:,.1f} weighted MW.")
    else:
        st.error("The two shares do not add up to the total.")

    with st.expander(f"Results with uncertainty, {data.test(df, 'early').span}"):
        t = data.table("scheduling", ["ratio", "schedule", "mean_loss"])
        t = None if t is None else t[pd.to_numeric(t.ratio, errors="coerce") == ratio]
        if t is None or t.empty:
            data.missing("Stored scheduling results", "tables/scheduling.csv")
            return
        names = {"schedule": "Schedule", "mean_loss": "Average loss", "short_loss": "Too little delivered", "excess_loss": "Extra delivered",
                 "reduction_vs_baseline": "Reduction against simple rule", "lo": "Low", "hi": "High"}
        t = t.reindex(columns=list(names)).copy()

        def label(n):
            hit = next((k for k in (*data.MODELS, *data.RULES) if k in n), None)
            return n if hit is None else data.name(hit) + ("" if "baseline" in n else ", middle" if "median" in n else ", suggested level")

        t["schedule"] = t.schedule.map(label)
        pc = ["reduction_vs_baseline", "lo", "hi"]
        t[pc] = t[pc].apply(pd.to_numeric, errors="coerce") * 100
        t = t.round({k: 0 for k in ("mean_loss", "short_loss", "excess_loss")}).rename(columns=names)
        st.dataframe(t, hide_index=True, column_config={names[k]: theme.number("%.1f%%") for k in pc}
                     | {names[k]: theme.number() for k in ("mean_loss", "short_loss", "excess_loss")})
        ph = data.table("posthoc_raw_schedule", ["ratio", "schedule", "reduction_vs_baseline", "lo", "hi"])
        ph = None if ph is None else ph[(ph.ratio == ratio) & (ph.schedule == "raw quantile")]
        if ph is not None and len(ph):
            p = ph.iloc[0]
            st.caption(f"With the unadjusted bands, the suggested level would have changed the loss by {-p.reduction_vs_baseline:+.0%} against the simple rule "
                       f"(95% interval {-p.hi:+.0%} to {-p.lo:+.0%}). This diagnostic was added after the scores were seen.")


# ---- 1. who pays
st.header("What does a wrong forecast cost, and to whom?", anchor=False)
st.write("A schedule promises an amount of solar power for each hour. Delivering less can cost more than delivering extra. The costs here are "
         "hypothetical weights on MW, averaged per daylight hour, not rupees, energy or the terms of any real contract.")
if T.rows is None:
    data.missing("The simulator", "test_predictions.parquet")
else:
    simulator()

# ---- 2. the paper
st.header("The wider question: solar expansion and climate justice", anchor=False)
st.write("The questions about risk and rules come from Jain, T. (2026), *Solar Expansion and Climate Justice in India: Who Benefits, Who Bears the Costs?*, "
         "unpublished manuscript. **Better forecasts are not shown to reduce the harms that paper describes.**")
LINKS = [
    ("Contracts and risk", "pp. 3–5", "Long-term power purchase agreements give developers steadier revenue.",
     "The sliders show that a sharing rule matters separately from forecast quality. No contract or tariff data are used."),
    ("Land and livelihoods", "pp. 5–8", "At Bhadla and Fatehgarh, people without formal title could be left out of compensation. At Pavagada, landowners "
     "received lease income while landless workers had nothing to lease.", "A national series holds nothing on parks, ownership, income or caste."),
    ("Water and ecology", "pp. 8–9", "Solar parks are tied to water stress, lost grazing land and changed local ecosystems.",
     "A better schedule is an operational result, not an environmental one."),
    ("Rules as a leverage point", "pp. 10–11", "Changing the rules matters most: recognising land use, sharing benefits, including the people affected.",
     "Forecast error is one small, measurable part of that system. The simulator illustrates a rule and proposes none."),
]
for box, (title, pages, paper, here) in zip(st.columns(2) + st.columns(2), LINKS):
    with box.container(border=True, height="stretch"):
        st.markdown(f"**{title}** ({pages})  \n{paper}")
        st.caption(here)

# ---- 3. limits
st.header("What is not verified", anchor=False)
end = f"{df.target_date.max():%-d %B %Y}" if df is not None else "the last test day"
peak = {k: g.y_raw.max() for k, g in df[df.counts].groupby("test")} if df is not None else {}
if {"early", "blind"} <= set(peak):
    scope = (f"- **Growth.** The models were fitted on 2024 only, while the highest hourly output {'rose' if peak['blind'] > peak['early'] else 'moved'} from {peak['early']:,.0f} MW in the "
             f"earlier test to {peak['blind']:,.0f} MW in the blind test. No capacity figures are used.\n")
else:
    scope = f"- **Season.** The test runs from {T.span or 'the first to the last test day'} and contains no complete monsoon.\n"
st.markdown(
    "- **Publication delay.** It is unknown when each reading became public. The replay assumes a delay and uses complete days only.\n"
    "- **Meaning of a reading.** The publisher does not define it. Matching against 15-minute Grid-India readings indicates the average of the hour that starts at the label, "
    "in Indian Standard Time. That match covers November 2024 to June 2025; earlier readings are assumed to follow the same rule.\n"
    "- **Weather coverage.** A few equally weighted places stand in for the whole country.\n"
    + scope +
    f"- **No live forecast.** The generation data stop on {end}, and no live feed with a known delay is available."
)

st.header("Data citations", anchor=False)
st.markdown(
    "- Mukherjee, D., Kalita, K., & Kumar, S. (2025). *Electricity Demand, Solar and Wind Generation Data (September 2021–June 2025) of India at 1-hour "
    "interval*, version 2. Mendeley Data. Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Used unchanged; unreliable readings are flagged, not altered.\n"
    + ("- Grid-India daily reports, 15-minute national solar readings compiled in the public repository [insightLegion/india-renewable-power-research](https://github.com/insightLegion/india-renewable-power-research). Used for the blind test, averaged to hours. The repository states no licence, "
       "so the file is not redistributed.\n" if T.blind else "") +
    "- NOAA Global Forecast System, 0.25°, 00 UTC run. [NOAA open data archive](https://registry.opendata.aws/noaa-gfs-bdp-pds/).\n"
    "- NASA POWER hourly surface sunlight, based on CERES. [power.larc.nasa.gov](https://power.larc.nasa.gov/).\n"
    "- Ullah et al. (2025). Day-ahead prices of the Indian Energy Exchange in 15-minute blocks. Mendeley Data. [doi:10.17632/s54n4tyyz4.3](https://doi.org/10.17632/s54n4tyyz4.3). "
    "Licence: CC BY 4.0. Averaged to hours."
)
