"""Strict workbook ingestion, audit and target-eligibility flags. Raw values are never altered."""
import hashlib, json
from datetime import datetime
import numpy as np, openpyxl, pandas as pd
from . import RAW

FOOTER = {"Minimum", "Maximum", "Average", "Sum", "Timestamp"}
COLS = ["demand_mw", "wind_mw", "solar_mw", "total_mw"]


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def parse_rows(rows):
    """Header + data rows -> (frame, footer rows). Any unrecognised row raises."""
    rows = iter(rows)
    header = next(rows)
    if tuple(header[:4]) != ("Timestamp", "Demand (MW)", "Wind (MW)", "Solar (MW)"):
        raise ValueError(f"unexpected header {header}")
    out, footer = [], []
    for r in rows:
        if r[0] in FOOTER:
            footer.append(r)
            continue
        if footer:
            raise ValueError(f"data row after footer: {r}")
        if not isinstance(r[0], str):
            raise ValueError(f"non-text timestamp {r[0]!r}")
        out.append((datetime.strptime(r[0], "%d-%m-%Y %H:%M:%S"), *map(float, r[1:5])))
    return pd.DataFrame(out, columns=["ts", *COLS]).set_index("ts"), footer


def load_raw(path=None, verify=True):
    path = path or RAW / "raw_2024_2025.xlsx"
    if verify:
        want = json.load(open(RAW / "manifest.json"))["target_sha256"]
        if sha256(path) != want:
            raise ValueError("raw workbook checksum mismatch")
    ws = openpyxl.load_workbook(path, read_only=True)["Report"]
    df, footer = parse_rows(ws.iter_rows(values_only=True))
    full = pd.date_range(df.index[0], df.index[-1], freq="h")
    if not df.index.equals(full.rename("ts")):
        raise ValueError("missing, duplicate or unordered hours")
    if df.solar_mw.isna().any():
        raise ValueError("missing solar readings")
    df.attrs["footer_rows"] = len(footer)
    return df


def flag_targets(y, cfg):
    """Boolean flags per reading. The spike rule only looks backwards."""
    e = cfg["eligibility"]
    f = pd.DataFrame(index=y.index)
    f["negative"] = y < 0
    f["night_implausible"] = y.index.hour.isin(e["night_hours"]) & (y > e["night_max_mw"])
    run = (y != y.shift()).cumsum()
    f["stuck"] = (y.groupby(run).transform("size") >= e["stuck_min_run"]) & (y > e["stuck_min_mw"])
    bad = (f.night_implausible | f.stuck).to_numpy()
    # sequential, so that flagged spikes never enter a later ceiling
    clean = y.where(~bad).to_numpy(copy=True)
    spike, w = np.zeros(len(y), bool), e["spike_window_days"]
    for i in range(len(y)):
        prev = clean[[j for j in range(i - 24 * w, i, 24) if j >= 0]] if i >= 24 else np.array([])
        prev = prev[~np.isnan(prev)]
        if len(prev) >= 5 and y.iloc[i] > e["spike_ratio"] * max(prev.max(), 0) + e["spike_offset_mw"]:
            spike[i], clean[i] = True, np.nan
    f["spike"] = spike
    f["implausible"] = f.night_implausible | f.stuck | f.spike
    f["eligible"] = ~f.implausible & ~(f.negative if e["negative"] == "exclude" else False)
    return f


def load_target(cfg):
    raw = load_raw()
    return raw.join(flag_targets(raw.solar_mw, cfg))
