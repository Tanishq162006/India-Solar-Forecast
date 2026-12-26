"""Colours and shared Plotly styling. A hue belongs to one thing on every page:
amber = sunlight forecast, violet = satellite, blue = forecast with weather, aqua = forecast from past output only,
grey = simple rule, ink = recorded output, magenta = electricity price."""
import plotly.graph_objects as go
import streamlit as st

LIGHT = dict(surface="#ffffff", ink="#191919", ink2="#666666", grid="#e7e7e7", axis="#c2c2c2", flag="#dc3c3d", rule="#8c8c8c",
             wx="#257de0", lag="#00b894", sun="#f2a600", sat="#6a4ce2", price="#ee7fac")
DARK = dict(surface="#191919", ink="#efefef", ink2="#9c9c9c", grid="#303030", axis="#474747", flag="#dc3c3d", rule="#8c8c8c",
            wx="#338ced", lag="#00a888", sun="#d28e05", sat="#9887ef", price="#e24d8b")
DASH = "6px,4px"


def pal():
    return DARK if st.context.theme.type == "dark" else LIGHT


def color(model):
    c = pal()
    return c["wx"] if "_wx" in model or "winner" in model else c["lag"] if "_lag" in model else c["rule"]


def wash(hex_, a):
    return "rgba({},{},{},{})".format(*(int(hex_[i:i + 2], 16) for i in (1, 3, 5)), a)


def figure(height=340, x=None, y=None, hover="x unified", legend=True):
    c = pal()
    axis = dict(gridcolor=c["grid"], linecolor=c["axis"], zeroline=False, tickfont=dict(color=c["ink2"]),
                title_font=dict(color=c["ink2"], size=13), automargin=True, fixedrange=True)
    f = go.Figure()
    f.update_layout(
        height=height, margin=dict(l=8, r=16, t=36 if legend else 12, b=16), hovermode=hover, showlegend=legend, dragmode=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", bargap=0.45,
        font=dict(family='system-ui, -apple-system, "Segoe UI", sans-serif', color=c["ink"], size=13),
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(color=c["ink2"])),
        hoverlabel=dict(bgcolor=c["surface"], bordercolor=c["axis"], font=dict(color=c["ink"])),
        xaxis=dict(title=x, showgrid=False, **axis), yaxis=dict(title=y, **axis),
    )
    return f


def line(fig, x, y, name, color, unit=" MW", **kw):
    fig.add_scatter(x=x, y=y, name=name, mode=kw.pop("mode", "lines"),
                    line=dict(color=color, width=2, **kw.pop("line", {})),
                    hovertemplate=kw.pop("hovertemplate", "<b>%{y:,.0f}</b>" + unit), **kw)


def dots(color, size=8, hollow=False):
    s = pal()["surface"]
    return dict(size=size, color=s if hollow else color, line=dict(width=2, color=color if hollow else s))


def zero(fig):
    fig.add_vline(x=0, line=dict(color=pal()["ink2"], width=1.5, dash=DASH))


def show(fig, key):
    st.plotly_chart(fig, theme=None, key=key, config={"displayModeBar": False}, width="stretch")


def number(fmt="localized", **kw):
    return st.column_config.NumberColumn(format=fmt, **kw)
