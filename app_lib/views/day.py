import pandas as pd
import streamlit as st

from app_lib import data, theme, words

st.title("Explore a day", anchor=False)
df = data.predictions()
base, c = data.baseline(), theme.pal()
SITES = {"sun_rajasthan": "Rajasthan", "sun_gujarat": "Gujarat", "sun_tamil_nadu": "Tamil Nadu"}

a, b = st.columns([1, 3], vertical_alignment="bottom", gap="large")
with a:
    day = data.pick_day(df, "replay_day")
rows = df[df.target_date == day].copy()
model = data.headline(rows)
if model is None:
    st.warning("No complete forecast exists for this day.")
    raise data.Halt

rows["forecast"], rows["low"], rows["high"] = rows[f"p__{model}"], rows[f"q__{model}__10"], rows[f"q__{model}__90"]
rows["simple"] = rows[f"p__{base}"] if f"p__{base}" in rows else float("nan")
rows["flag"] = [data.flag_text(r) for r in rows.to_dict("records")]
flagged = rows[rows.flag != ""]

# ---- what was known at issue time, in one line
first = rows.iloc[0]
issue, latest = first.issue_ts, first.get("latest_obs_ts", pd.NaT)
blind = first.get("test") == "blind"
bits = [":blue-badge[Blind test]" if blind else ":gray-badge[Earlier test]", f"**issued** {issue:%-d %b %Y, %H:%M}"]
if pd.notna(latest):
    bits.append(f"**newest reading used** {latest:%-d %b, %H:%M} ({(issue - latest) / pd.Timedelta(hours=1):.0f} hours old)")
run, avail = first.get("weather_run_utc", pd.NaT), first.get("weather_available_utc", pd.NaT)
if model != "hgb_wx":
    bits.append("**weather** none stored, so past output only")
elif pd.notna(run):
    late = ""
    if pd.notna(avail):
        h = (issue - avail.tz_convert("Asia/Kolkata").tz_localize(None)) / pd.Timedelta(hours=1)
        late = f", archived {h:.0f} hours before issue" if h >= 0 else ", :material/warning: archived only after issue"
    bits.append(f"**weather** NOAA run of {run:%-d %b, %H:%M} UTC{late}")
bits.append("**model** boosted trees, the one with uncertainty bands")
b.markdown(" · ".join(bits))
if blind and not rows.counts.any():
    st.caption("This day is not part of the blind test score: a usable reading, a complete weather run or enough recent history is missing.")

# ---- tiles: daylight hours with a usable reading only
s = data.scored(rows)
err = (s.forecast - s.y_raw).abs().mean()
simple = (s.simple - s.y_raw).abs().mean() if s.simple.notna().all() else float("nan")
inside = ((s.y_raw >= s.low) & (s.y_raw <= s.high)).sum()
t = st.columns(3)
if len(s):
    t[0].metric("Average error of the forecast", f"{err:,.0f} MW", border=True, height="stretch")
    t[1].metric("Average error of the simple rule", f"{simple:,.0f} MW" if pd.notna(simple) else "Unavailable", border=True, height="stretch")
    t[2].metric("Hours inside the 80% band", f"{inside} of {len(s)}", border=True, height="stretch",
                help="About 80% is expected over many days. A single day can differ widely.")
else:
    st.info("Every daylight reading on this day is flagged as unreliable, so the day is not scored.", icon=":material/flag:")

# ---- two charts, one hour axis
hours = dict(range=[4.6, 19.4], tickvals=list(range(6, 20, 3)), ticktext=[f"{h:02d}:00" for h in range(6, 20, 3)])
LEFT = 64  # same fixed margin in both charts keeps the hours aligned
sun = data.sunlight(day)
h1, h2 = st.columns([2, 1], vertical_alignment="center")
h1.markdown("**Sunlight**, average of three places (W/m²)")
if sun is None or sun.empty:
    data.missing("Hourly sunlight for this day", "tables/sunlight_hourly.csv")
else:
    by_site = all(x in sun for x in SITES) and h2.toggle("Show each place", key="by_site")
    f = theme.figure(230)
    if by_site:
        for (col, lab), dash in zip(SITES.items(), ("dot", "dash", "dashdot")):
            theme.line(f, sun.hour, sun[col], lab, c["sun"], unit=" W/m²", line=dict(dash=dash))
    theme.line(f, sun.hour, sun.sun_forecast, "NOAA forecast", c["sun"], unit=" W/m²")
    if sun.sun_satellite.notna().any():
        theme.line(f, sun.hour, sun.sun_satellite, "Satellite estimate", c["sat"], unit=" W/m²", mode="lines+markers", marker=theme.dots(c["sat"]))
    f.update_xaxes(**hours)
    f.update_yaxes(rangemode="tozero", automargin=False, tickformat=",.0f")
    f.update_layout(margin_l=LEFT)
    theme.show(f, "sun_day")

st.markdown("**Solar power**, all India (MW)")
v = rows[rows.hour.between(5, 19)]
col = theme.color(model)
f = theme.figure(360, x="Hour starting")
theme.line(f, v.hour, v.low, "Band, low", col, showlegend=False, opacity=0.4)
theme.line(f, v.hour, v.high, "Band, high", col, showlegend=False, opacity=0.4, fill="tonexty", fillcolor=theme.wash(col, 0.15))
f.data[0].line.width = f.data[1].line.width = 0.5
f.add_scatter(x=[None], y=[None], name="80% band", mode="markers", marker=dict(symbol="square", size=13, color=theme.wash(col, 0.3)))
if v.simple.notna().any():
    theme.line(f, v.hour, v.simple, "Simple rule", c["rule"])
theme.line(f, v.hour, v.forecast, "Forecast", col)
theme.line(f, v.hour, v.y_raw, "Recorded", c["ink"], mode="lines+markers", marker=theme.dots(c["ink"]))
shown = v[(v.flag != "") & v.y_raw.notna()]
if len(shown):
    f.add_scatter(x=shown.hour, y=shown.y_raw, mode="markers", name="Flagged reading", customdata=shown.flag, hovertemplate="<b>%{customdata}</b>",
                  marker=dict(symbol="x", size=12, color=c["flag"], line=dict(width=2, color=c["surface"])))
f.update_xaxes(**hours)
f.update_yaxes(tickformat="~s", rangemode="tozero", automargin=False)
f.update_layout(margin_l=LEFT)
theme.show(f, "power_day")

if len(flagged):
    why = {}
    for r in flagged.itertuples():
        for reason in r.flag.split("; "):
            why.setdefault(reason, []).append(r.hour)
    st.markdown(f":material/flag: **{len(flagged)} flagged reading{'s' * (len(flagged) > 1)}, not scored:** "
                + "; ".join(f"{k[:1].lower() + k[1:]} at {words.hours(h)}" for k, h in why.items()) + ".")

with st.expander("Hourly table and downloads"):
    tab = pd.DataFrame({
        "Hour starting": rows.target_ts.dt.strftime("%H:%M"), "Recorded (MW)": rows.y_raw, "Forecast (MW)": rows.forecast, "Band, low (MW)": rows.low,
        "Band, high (MW)": rows.high, "Simple rule (MW)": rows.simple, "Flag": rows.flag})
    if sun is not None and not sun.empty:
        for name, x in (("Sunlight forecast (W/m²)", "sun_forecast"), ("Satellite (W/m²)", "sun_satellite")):
            if sun[x].notna().any():
                tab[name] = rows.hour.map(sun.drop_duplicates("hour").set_index("hour")[x])
    num = [x for x in tab if "(" in x]
    st.dataframe(tab.round({x: 0 for x in num}), hide_index=True, height=320, column_config={x: theme.number() for x in num})
    out = rows.drop(columns=["forecast", "low", "high", "simple", "flag", "test", "counts"])
    if blind:  # the source of these readings states no licence, so they are shown but not handed out
        out = out.drop(columns="y_raw")
        st.caption("The downloads leave out recorded output for this period, because its source states no licence.")
    d1, d2 = st.columns(2)
    d1.download_button("This day (CSV)", out.to_csv(index=False).encode(), f"solar_forecast_{day}.csv", "text/csv", icon=":material/download:", width="stretch")
    d2.download_button(f"Whole {'blind' if blind else 'earlier'} test (CSV)", lambda: df.loc[df.test == rows.test.iloc[0], out.columns].to_csv(index=False).encode(),
                       f"{'blind' if blind else 'earlier'}_test.csv", "text/csv", icon=":material/download:", width="stretch")
