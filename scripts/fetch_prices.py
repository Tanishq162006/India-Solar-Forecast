"""Download public Indian day-ahead electricity prices and tidy them.

Sources
  1. Ullah et al., "Global Day-Ahead Electricity Price Dataset", Mendeley Data
     v3, doi:10.17632/s54n4tyyz4.3, CC BY 4.0. Files India_IEX_2024.csv and
     India_IEX_2025.csv hold 15-minute IEX day-ahead prices.
  2. CERC Market Monitoring Cell monthly reports, January 2024 to June 2025
     (Excel copies). CERC: "The content from the report(s) can be freely used
     with due acknowledgement to CERC."

iexindia.com is not contacted: its terms of use do not allow content to be
downloaded or extracted without authorisation.

Usage
  python scripts/fetch_prices.py            # download what is missing, then build
  python scripts/fetch_prices.py --offline  # rebuild from data/raw/prices only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import openpyxl
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "prices"
OUT = ROOT / "data" / "prices"
START, END = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-06-24")
PAUSE_S = 3

MENDELEY_API = "https://data.mendeley.com/public-api/datasets/s54n4tyyz4"
MENDELEY_FILES = [
    "India_IEX_2024.csv",
    "India_IEX_2025.csv",
    "Additional_Information_by_Country.csv",
]
CERC = "https://cercind.gov.in/"
CERC_INDEX = {2024: "report_MM-2024.html", 2025: "report_MM-2025.html"}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
# PDFs kept for the check against the published version, which CERC treats as final.
PDF_MONTHS = {"2024-01", "2024-06", "2024-10", "2025-03", "2025-05"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get(url: str) -> bytes:
    time.sleep(PAUSE_S)
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    return r.content


def month_of(name: str, year: int) -> str | None:
    m = re.search(r"(" + "|".join(MONTHS) + r")[a-z]*\s*" + str(year), name.lower())
    return f"{year}-{MONTHS.index(m.group(1)) + 1:02d}" if m else None


def save(name: str, url: str, licence: str, manifest: dict, expected: str | None = None) -> None:
    path = RAW / name
    if path.exists() and name in manifest:
        return
    path.write_bytes(get(url))
    digest = sha256(path)
    if expected and digest != expected:
        raise ValueError(f"{name}: SHA-256 differs from the publisher's value")
    manifest[name] = {
        "url": url,
        "accessed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bytes": path.stat().st_size,
        "sha256": digest,
        "licence": licence,
    }


def download() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    mpath = RAW / "manifest.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}

    meta = json.loads(get(MENDELEY_API))
    files = {f["filename"]: f["content_details"] for f in meta["files"]}
    for name in MENDELEY_FILES:
        d = files[name]
        save(name, d["download_url"], "CC BY 4.0, doi:10.17632/s54n4tyyz4.3",
             manifest, d["sha256_hash"])

    lic = "CERC: free use with due acknowledgement to CERC"
    for year, index in CERC_INDEX.items():
        page = get(CERC + index).decode("latin-1")
        for href in re.findall(r'href="([^"]+\.(?:xlsx|pdf))"', page):
            month = month_of(href.rsplit("/", 1)[-1], year)
            if not month or "Comparison" in href or not "2024-01" <= month <= "2025-06":
                continue
            ext = href.rsplit(".", 1)[-1]
            if ext == "pdf" and month not in PDF_MONTHS:
                continue
            save(f"cerc_mmc_{month}.{ext}", CERC + quote(href), lic, manifest)
            mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True))
    mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True))


def tidy_blocks() -> pd.DataFrame:
    """15-minute IEX day-ahead prices, naive IST label at the start of each block."""
    parts = [pd.read_csv(RAW / f"India_IEX_{y}.csv") for y in (2024, 2025)]
    df = pd.concat(parts, ignore_index=True)
    df.columns = ["ts", "mcp_rs_per_mwh"]
    df["ts"] = pd.to_datetime(df["ts"])
    df = df[(df.ts >= START) & (df.ts < END + pd.Timedelta(days=1))]
    df["source"] = "Mendeley s54n4tyyz4 v3 (IEX)"
    return df.sort_values("ts").reset_index(drop=True)


def tidy_hourly(blocks: pd.DataFrame) -> pd.DataFrame:
    priced = blocks.dropna(subset=["mcp_rs_per_mwh"])
    g = priced.groupby(priced.ts.dt.floor("h"))["mcp_rs_per_mwh"]
    out = g.agg(["mean", "count"]).reset_index()
    out.columns = ["ts", "mcp_rs_per_mwh", "n_blocks"]
    out["n_blocks"] = out["n_blocks"].astype("int64")
    out["source"] = "Mendeley s54n4tyyz4 v3 (IEX)"
    return out


def day_rows(rows: list[tuple], n: int) -> pd.DataFrame:
    """Rows whose first cell is a date, first n further cells as numbers."""
    recs = [r[: n + 1] for r in rows if isinstance(r[0], datetime)]
    df = pd.DataFrame(recs).rename(columns={0: "date"})
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    return df.apply(lambda c: c if c.name == "date" else pd.to_numeric(c, errors="coerce"))


def tidy_daily() -> pd.DataFrame:
    """Daily IEX prices and volumes from the CERC monthly workbooks."""
    kinds = {
        "PRICE OF DAY AHEAD": "dam",
        "PRICE OF GREEN DAY AHEAD": "gdam",
        "PRICE OF REAL TIME": "rtm",
    }
    months = []
    for path in sorted(RAW.glob("cerc_mmc_*.xlsx")):
        book = openpyxl.load_workbook(path, data_only=True)
        month = None
        for sheet in book:
            rows = list(sheet.iter_rows(values_only=True))
            title = re.sub(r"\s+", " ", str(rows[0][0])).upper()
            if "(DAY-WISE)" not in title:
                continue
            part = None
            for text, tag in kinds.items():
                if text in title:
                    part = day_rows(rows, 3)
                    part.columns = ["date"] + [f"{tag}_{k}" for k in ("min", "max", "wavg")]
                    part.iloc[:, 1:] *= 1000  # Rs/kWh to Rs/MWh
            if "VOLUME OF" in title and "TRANSACTIONS" in title:
                heads = [str(c).strip() if c else "" for c in rows[1]]
                cols = {
                    next(i for i, h in enumerate(heads) if h.startswith(name)): tag
                    for name, tag in (("Day Ahead", "dam_volume_mu"),
                                      ("Green Day", "gdam_volume_mu"),
                                      ("Real Time", "rtm_volume_mu"))
                }
                if any(str(rows[2][i]).strip() != "IEX" for i in cols):
                    raise ValueError(f"{path.name}: volume table layout changed")
                part = day_rows(rows, max(cols))[["date", *cols]].rename(columns=cols)
            if part is not None:
                month = part if month is None else month.merge(part, on="date", how="outer")
        months.append(month)
    df = pd.concat(months, ignore_index=True)
    df = df[(df.date >= START) & (df.date <= END)].sort_values("date").reset_index(drop=True)
    df = df.rename(columns={"dam_wavg": "mcp_rs_per_mwh"})
    df["source"] = "CERC MMC monthly report"
    first = ["date", "mcp_rs_per_mwh"]
    return df[first + [c for c in df if c not in first]]


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    blocks = tidy_blocks()
    blocks.to_parquet(OUT / "dam_blocks.parquet", index=False)
    tidy_hourly(blocks).to_parquet(OUT / "dam_hourly.parquet", index=False)
    tidy_daily().to_parquet(OUT / "dam_daily.parquet", index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--offline", action="store_true")
    if not ap.parse_args().offline:
        download()
    build()
