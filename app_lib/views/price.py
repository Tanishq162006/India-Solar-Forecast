import streamlit as st

from app_lib import data, theme, words

SOLAR, EVENING = range(10, 16), range(18, 24)  # hour groups fixed in docs/market_plan.md
c = theme.pal()
prof = data.table("market_profile", ["year", "hour", "mean"])
assoc = data.table("market_association", ["period", "price", "driver", "corr", "lo", "hi"])
reg = data.table("market_regression", ["price", "term", "coef", "lo", "hi"])
pred = data.table("market_prediction", ["model", "mae_rs_per_mwh", "minus_sunlight_model", "lo", "hi"])

st.title("Electricity price", anchor=False)
st.write("Solar output also reaches the electricity market. The price here is the day-ahead clearing price on the Indian Energy Exchange (IEX), which covers "
         "only part of India's electricity and caps its prices. The analysis shows association, not cause. It is not investment advice, and no trading strategy is tested.")
if all(t is None for t in (prof, assoc, reg, pred)):
    data.missing("The price analysis", "tables/market_profile.csv")
    raise data.Halt

# ---- 1. by hour
if prof is None:
    data.missing("Price by hour", "tables/market_profile.csv")
else:
    last = prof[prof.year == prof.year.max()].set_index("hour")["mean"]
    day, eve = last.reindex(SOLAR).mean(), last.reindex(EVENING).mean()
    st.header("Midday power is cheaper than evening power" if day < eve else "Midday power is not cheaper than evening power", anchor=False)
    left, right = st.columns([1, 1.6], gap="large")
    with left:
        st.write(f"In {prof.year.max()} the average price from 10:00 to 16:00 was {day:,.0f} rupees per MWh. From 18:00 to midnight it was {eve:,.0f}, "
                 f"or {eve / day:.1f} times as much.")
        st.write("Many things differ between midday and evening, so this gap alone does not show what solar does to the price.")
    with right:
        f = theme.figure(320, x="Hour starting", y="Average price (Rs/MWh)")
        f.add_vrect(x0=SOLAR[0] - 0.5, x1=SOLAR[-1] + 0.5, fillcolor=theme.wash(c["sun"], 0.13), line_width=0, layer="below",
                    annotation_text="Solar hours", annotation_position="top left", annotation_font=dict(color=c["ink2"], size=12))
        years = sorted(prof.year.unique())
        for y in years:
            g, new = prof[prof.year == y].sort_values("hour"), y == years[-1]
            theme.line(f, g.hour, g["mean"], str(y), c["price"], unit=" Rs/MWh", line=dict(dash="solid" if new else "dot"), opacity=1 if new else 0.75)
        f.update_xaxes(tickvals=list(range(0, 24, 3)), ticktext=[f"{h:02d}:00" for h in range(0, 24, 3)])
        f.update_yaxes(rangemode="tozero", tickformat=",.0f")
        theme.show(f, "price_hour")


# ---- 2. day to day
def sun_term(price):
    r = None if reg is None else reg[(reg.price == price) & (reg.term == "sunlight")]
    return None if r is None or r.empty else r.iloc[0]


def raw(price):
    r = None if assoc is None else assoc[(assoc.period.astype(str) == "all") & (assoc.price == price) & (assoc.driver == "sun")]
    return None if r is None or r.empty else r.iloc[0]


s, e = sun_term("price_solar"), sun_term("price_evening")
if s is None or e is None:
    data.missing("The link between sunlight and price", "tables/market_regression.csv")
else:
    lower = s.hi < 0
    st.header("At equal demand, sunnier days have lower solar-hour prices" + ("" if e.hi < 0 else ", but not lower evening prices") if lower else
              "Sunnier days do not clearly have lower solar-hour prices", anchor=False)
    left, right = st.columns([1, 1.6], gap="large")
    with left:
        a, b = raw("price_solar"), raw("price_evening")
        if a is not None:
            none = a.lo <= 0 <= a.hi
            st.write(f"Compared directly from day to day, forecast sunlight and the solar-hour price {'look unrelated' if none else 'move together'}: "
                     f"correlation {a['corr']:.2f} (95% interval {a.lo:.2f} to {a.hi:.2f})."
                     + (f" For the evening price it is {b['corr']:.2f} ({b.lo:.2f} to {b.hi:.2f})." if b is not None else ""))
        st.write(f"With demand, wind and weekends held fixed, 10% more sunlight than the last week goes with a solar-hour price about {abs(s.coef) * 10:.0f}% "
                 f"{'lower' if s.coef < 0 else 'higher'}. The evening price is the comparison: "
                 + ("no clear change." if e.lo <= 0 <= e.hi else f"about {abs(e.coef) * 10:.0f}% {'lower' if e.coef < 0 else 'higher'}."))
    with right:
        f = theme.figure(210, x="Price change (%) per 1% more sunlight", hover="closest", legend=False)
        theme.zero(f)
        for lab, r in (("Evening price", e), ("Solar-hour price", s)):
            f.add_scatter(x=[r.coef], y=[lab], mode="markers", marker=theme.dots(c["price"], 12),
                          error_x=dict(type="data", symmetric=False, array=[r.hi - r.coef], arrayminus=[r.coef - r.lo], color=c["price"], thickness=2, width=0),
                          hovertemplate=f"<b>{r.coef:+.2f}%</b><br>95% interval {r.lo:+.2f} to {r.hi:+.2f}<extra></extra>")
        ticks = [k / 5 for k in range(int(min(s.lo, e.lo) * 5) - 1, int(max(s.hi, e.hi) * 5) + 2)]
        f.update_xaxes(tickvals=ticks, ticktext=[f"{k:+.1f}".replace("-", "−") if k else "0" for k in ticks], showgrid=True)
        f.update_yaxes(showgrid=False, range=[-0.6, 1.6])
        theme.show(f, "price_sun")

# ---- 3. prediction
if pred is None:
    data.missing("The price prediction test", "tables/market_prediction.csv")
else:
    base = pred[pred.model == "Past prices"].dropna(subset=["lo", "hi"])
    sun = pred[pred.minus_sunlight_model.isna()]
    if len(base) and len(sun):
        b, v = base.iloc[0], words.verdict(base.lo.iloc[0], base.hi.iloc[0])
        st.header({"better": "Forecast sunlight improves the next-day price prediction", "worse": "Forecast sunlight makes the next-day price prediction worse",
                   "unclear": "Forecast sunlight does not improve the next-day price prediction"}[v], anchor=False)
        ready = data.record("market").get("weather_ready_by_10_ist")
        st.write("Bids for the next day close at 11:00, so the project's 18:00 forecast comes too late for this auction. The test therefore uses the morning weather run and past prices only"
                 + (f"; the archive shows that run complete by 10:00 on {ready:.0%} of days." if ready is not None else "."))
        st.write(f"A model using past prices alone missed the 2025 solar-hour price by {b.mae_rs_per_mwh:,.0f} rupees per MWh on average. Adding forecast sunlight "
                 f"gave {sun.mae_rs_per_mwh.iloc[0]:,.0f}, a change of {-b.minus_sunlight_model:+,.0f} (95% interval {words.span(-b.hi, -b.lo, '')}).")
st.caption("Electricity futures in India began trading only after these data end, and shares of the exchange follow trading volume and rules more than price, so neither is analysed.")
with st.expander("Price tables"):
    if pred is not None:
        cols = {"model": "Prediction model", "mae_rs_per_mwh": "Average error (Rs/MWh)", "minus_sunlight_model": "Improvement from sunlight model", "lo": "Low", "hi": "High", "n_days": "Days"}
        st.dataframe(pred.reindex(columns=list(cols)).round(0).rename(columns=cols), hide_index=True, placeholder="–", column_config={x: theme.number() for x in list(cols.values())[1:]})
    if reg is not None:
        cols = {"price": "Price", "term": "Term", "coef": "Coefficient", "lo": "Low", "hi": "High", "n_days": "Days", "r2": "R²"}
        t = reg.reindex(columns=list(cols)).round(2)
        t["price"] = t.price.map({"price_solar": "Solar hours", "price_evening": "Evening"}).fillna(t.price)
        st.dataframe(t.rename(columns=cols), hide_index=True)
    if assoc is not None:
        cols = {"period": "Period", "price": "Price", "driver": "Compared with", "corr": "Correlation", "lo": "Low", "hi": "High", "n_days": "Days"}
        t = assoc.reindex(columns=list(cols)).round(2)
        t["price"] = t.price.map({"price_solar": "Solar hours", "price_evening": "Evening", "discount": "Midday discount"}).fillna(t.price)
        t["driver"] = t.driver.map({"sun": "Forecast sunlight", "solar": "Recorded output"}).fillna(t.driver)
        st.dataframe(t.rename(columns=cols), hide_index=True)
