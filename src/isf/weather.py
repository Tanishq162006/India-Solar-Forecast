"""Archived operational NOAA GFS 0.25 deg forecasts reduced to site values.

One 00 UTC run of day D supplies every weather value for the local (IST, assumed) target day D+1.
Only byte ranges of the needed GRIB messages are transferred and no GRIB is stored: each message is
validated, decoded, sampled at the nearest grid cell of every site, and dropped. SHA-256, byte
range, ETag and S3 Last-Modified are kept for each message.

Lead arithmetic: label h IST on D+1 is UTC lead 18.5 + h, so the window centred on the label,
[h-30min, h+30min], is exactly the GFS hour bin [18+h, 19+h].
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import numpy as np
import pandas as pd

from . import WX

CACHE = WX / "cache"
FAILURES = WX / "failures.jsonl"
FIRST_TARGET, LAST_TARGET = date(2024, 1, 2), date(2025, 6, 24)
ISSUE_UTC = timedelta(hours=12, minutes=30)      # 18:00 IST on day D
HOURS = range(5, 20)
LABEL_LEAD0 = 18.5                               # UTC lead of label 00:00 IST on D+1
MAX_THREADS = 24
RUNS_IN_FLIGHT = 3
MAX_ATTEMPTS = 6
NEG_TOL = 1.0                                    # W/m2: a derived bin below -NEG_TOL is flagged
SUN_HORIZON = -0.833                             # deg, refraction plus solar radius
SCHEMA = 1

# GRIB identity of each variable, and the matching .idx names
VARS = {
    "dswrf": dict(idx=("DSWRF", "surface"), kind="ave", param=(0, 4, 192), pdt=8,
                  surface=1, level=0, units="W m**-2", valid=(0.0, 1400.0)),
    "tcdc": dict(idx=("TCDC", "entire atmosphere"), kind="inst", param=(0, 6, 1), pdt=0,
                 surface=10, level=0, units="%", valid=(0.0, 100.0)),
    "t2m": dict(idx=("TMP", "2 m above ground"), kind="inst", param=(0, 0, 0), pdt=0,
                surface=103, level=2, units="K", valid=(243.15, 333.15)),   # -30..60 degC
}


class FieldError(Exception):
    """A field failed an integrity check. Never replaced by other data."""


class PermanentError(FieldError):
    """Retrying cannot help (missing object, wrong inventory)."""


# --------------------------------------------------------------------------- .idx inventory
@dataclass(frozen=True)
class IdxEntry:
    start: int
    end: int | None        # inclusive last byte; None for the last message of the file
    run: str               # YYYYMMDDHH
    var: str
    level: str
    kind: str              # inst | ave | other
    step_start: int | None
    step_end: int | None
    line: str


def parse_step(text):
    """'25 hour fcst' -> ('inst', 25, 25); '18-24 hour ave fcst' -> ('ave', 18, 24)."""
    if text == "anl":
        return "inst", 0, 0
    m = re.fullmatch(r"(\d+) hour fcst", text)
    if m:
        return "inst", int(m[1]), int(m[1])
    m = re.fullmatch(r"(\d+)-(\d+) hour ave fcst", text)
    if m:
        return "ave", int(m[1]), int(m[2])
    return "other", None, None


def parse_idx(text):
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        p = line.split(":")
        if len(p) < 7 or not p[1].isdigit() or not p[2].startswith("d="):
            raise PermanentError(f"unparseable idx line: {line[:80]!r}")
        rows.append((int(p[1]), p[2][2:], p[3], p[4], p[5], line))
    if not rows:
        raise PermanentError("empty idx")
    starts = sorted({r[0] for r in rows})
    nxt = dict(zip(starts, starts[1:]))
    return [IdxEntry(s, nxt[s] - 1 if s in nxt else None, run, var, level, *parse_step(step), line)
            for s, run, var, level, step, line in rows]


def expected_window(var, lead):
    """(step_start, step_end). GFS averages restart every 6 h: f023 = 18-23, f024 = 18-24, f025 = 24-25."""
    return (6 * ((lead - 1) // 6), lead) if VARS[var]["kind"] == "ave" else (lead, lead)


def select_field(entries, var, lead, run_date):
    v = VARS[var]
    hits = [e for e in entries if (e.var, e.level) == v["idx"] and e.kind == v["kind"]]
    if len(hits) != 1:
        raise PermanentError(f"{var} f{lead:03d}: {len(hits)} idx matches, need 1")
    e = hits[0]
    if e.run != f"{run_date:%Y%m%d}00":
        raise PermanentError(f"{var} f{lead:03d}: idx run {e.run}")
    if (e.step_start, e.step_end) != expected_window(var, lead):
        raise PermanentError(f"{var} f{lead:03d}: idx window {e.step_start}-{e.step_end}")
    if e.end is None:
        raise PermanentError(f"{var} f{lead:03d}: open-ended byte range")
    return e


# --------------------------------------------------------------------------- GRIB decoding
_decode_lock = threading.Lock()     # ecCodes is not guaranteed to be built thread-safe


def nearest_index(lat, lon):
    """Row-major index on the 0.25 deg grid that starts at 90N 0E and runs south, then east."""
    return int(round((90 - lat) / 0.25)) * 1440 + int(round((lon % 360) / 0.25)) % 1440


def decode_field(msg, var, step_start, step_end, run_date, sites):
    """Validate one GRIB2 message completely, then sample it. Raises FieldError on any mismatch."""
    import eccodes as ec
    v = VARS[var]
    if len(msg) < 16 or msg[:4] != b"GRIB" or msg[-4:] != b"7777":
        raise FieldError("GRIB start/end marker missing")
    if msg[7] != 2 or int.from_bytes(msg[8:16], "big") != len(msg):
        raise FieldError("GRIB edition or section-0 length mismatch")
    with _decode_lock:
        try:
            h = ec.codes_new_from_message(msg)
        except Exception as e:
            raise FieldError(f"ecCodes cannot open message: {e}") from e
        try:
            def g(k, t=None):
                return ec.codes_get(h, k, t) if t else ec.codes_get(h, k)
            want = {
                "centre": "kwbc", "productionStatusOfProcessedData": 0, "typeOfProcessedData": "fc",
                "typeOfGeneratingProcess": 2, "generatingProcessIdentifier": 96,   # 96 = GFS
                "dataDate": int(f"{run_date:%Y%m%d}"), "dataTime": 0,
                "productDefinitionTemplateNumber": v["pdt"],
                "gridType": "regular_ll", "Ni": 1440, "Nj": 721, "scanningMode": 0,
                "latitudeOfFirstGridPointInDegrees": 90.0, "longitudeOfFirstGridPointInDegrees": 0.0,
                "latitudeOfLastGridPointInDegrees": -90.0, "longitudeOfLastGridPointInDegrees": 359.75,
                "iDirectionIncrementInDegrees": 0.25, "jDirectionIncrementInDegrees": 0.25,
                "units": v["units"], "startStep": step_start, "endStep": step_end,
                "numberOfMissing": 0,
            }
            if v["kind"] == "ave":
                want["typeOfStatisticalProcessing"] = 0          # average
            bad = {k: g(k) for k in want if g(k) != want[k]}
            if g("stepUnits", int) != 1:
                bad["stepUnits"] = g("stepUnits", int)
            param = tuple(g(k, int) for k in ("discipline", "parameterCategory", "parameterNumber"))
            if param != v["param"]:
                bad["parameter"] = param
            if g("typeOfFirstFixedSurface", int) != v["surface"] or g("level", int) != v["level"]:
                bad["surface"] = (g("typeOfFirstFixedSurface", int), g("level", int))
            if bad:
                raise FieldError(f"GRIB metadata mismatch: {bad}")
            vals = ec.codes_get_values(h)
        except FieldError:
            raise
        except Exception as e:
            raise FieldError(f"ecCodes decode failed: {e}") from e
        finally:
            ec.codes_release(h)
    if vals.size != 1440 * 721 or not np.isfinite(vals).all():
        raise FieldError("decoded array has wrong size or non-finite values")
    out = {s: float(vals[nearest_index(*xy)]) for s, xy in sites.items()}
    lo, hi = v["valid"]
    off = {s: x for s, x in out.items() if not lo <= x <= hi}
    if off:
        raise FieldError(f"site values outside [{lo}, {hi}] {v['units']}: {off}")
    return out, (float(vals.min()), float(vals.max()))


# --------------------------------------------------------------------------- transfer
_local = threading.local()
_log_lock = threading.Lock()


def _session():
    if not hasattr(_local, "s"):
        import requests
        _local.s = requests.Session()
        _local.s.headers.update({"Accept-Encoding": "identity", "User-Agent": "gfs-range-client"})
    return _local.s


def log_failure(**kw):
    with _log_lock:
        FAILURES.parent.mkdir(parents=True, exist_ok=True)
        with open(FAILURES, "a") as f:
            f.write(json.dumps({"at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), **kw}) + "\n")


def http_get(url, byte_range=None, check=None, session=None, sleep=time.sleep, tag=""):
    """GET with bounded retries. Returns (body, headers, check(body)). A range must give 206 and exact length."""
    import requests
    headers = {"Range": "bytes=%d-%d" % byte_range} if byte_range else {}
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            r = (session or _session()).get(url, headers=headers, timeout=(10, 60))
            if r.status_code in (403, 404, 416):
                raise PermanentError(f"HTTP {r.status_code}")
            if r.status_code != (206 if byte_range else 200):
                raise FieldError(f"HTTP {r.status_code}, need {206 if byte_range else 200}")
            body = r.content
            if byte_range:
                a, b = byte_range
                if len(body) != b - a + 1:
                    raise FieldError(f"got {len(body)} bytes, need {b - a + 1}")
                if not r.headers.get("Content-Range", "").startswith(f"bytes {a}-{b}/"):
                    raise FieldError(f"Content-Range {r.headers.get('Content-Range')!r}")
            elif "Content-Length" in r.headers and int(r.headers["Content-Length"]) != len(body):
                raise FieldError("short body")
            return body, r.headers, check(body) if check else None
        except (FieldError, requests.RequestException) as e:
            final = isinstance(e, PermanentError) or attempt == MAX_ATTEMPTS
            log_failure(url=url, tag=tag, attempt=attempt, final=final, error=f"{type(e).__name__}: {e}"[:400])
            if final:
                raise e if isinstance(e, FieldError) else FieldError(f"{type(e).__name__}: {e}") from e
            sleep(min(30, 2 ** (attempt - 1)) * (0.5 + random.random()))


# --------------------------------------------------------------------------- one run
def all_sites(cfg):
    w = cfg["weather"]
    return {**w["sites_primary"], **w["sites_extended"]}


def required_fields(cfg):
    w = cfg["weather"]
    return ([("dswrf", k) for k in w["dswrf_leads"]] + [("tcdc", k) for k in w["inst_leads"]]
            + [("t2m", k) for k in w["inst_leads"]])


def run_url(cfg, run_date, lead):
    return f"{cfg['weather']['base_url']}/gfs.{run_date:%Y%m%d}/00/atmos/gfs.t00z.pgrb2.0p25.f{lead:03d}"


def http_date(s):
    return parsedate_to_datetime(s).astimezone(timezone.utc).replace(tzinfo=None)


def cache_path(run_date):
    return CACHE / f"{run_date:%Y%m%d}.json"


def load_cache(run_date, sites):
    try:
        c = json.loads(cache_path(run_date).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    same = c.get("schema") == SCHEMA and {k: list(v) for k, v in sites.items()} == c.get("sites")
    return c if same else None


def _save_cache(run_date, c):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = cache_path(run_date)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(c))
    os.replace(tmp, p)


def fetch_run(cfg, run_date, pool):
    """Fetch what the cache lacks for one run. Returns the cache record; complete only if every field passed."""
    sites, need = all_sites(cfg), required_fields(cfg)
    c = load_cache(run_date, sites) or dict(schema=SCHEMA, run_date=str(run_date), fields={},
                                            sites={k: list(v) for k, v in sites.items()})
    todo = [(v, k) for v, k in need if f"{v}_f{k:03d}" not in c["fields"]]
    if not todo:
        return c
    t0, errors = time.time(), {}

    def get_idx(lead):
        body, hd, entries = http_get(run_url(cfg, run_date, lead) + ".idx", tag=f"{run_date} f{lead:03d}.idx",
                                     check=lambda b: parse_idx(b.decode("ascii")))
        return entries, hd.get("Last-Modified"), len(body)

    def get_field(var, lead):
        entries, idx_lm, idx_bytes = idx[lead].result()
        e = select_field(entries, var, lead, run_date)
        url = run_url(cfg, run_date, lead)
        body, hd, (vals, (lo, hi)) = http_get(
            url, (e.start, e.end), tag=f"{run_date} {var} f{lead:03d}",
            check=lambda b: decode_field(b, var, e.step_start, e.step_end, run_date, sites))
        return dict(var=var, lead=lead, step_start=e.step_start, step_end=e.step_end, values=vals,
                    global_min=lo, global_max=hi, url=url, byte_start=e.start, byte_end=e.end,
                    bytes=len(body), sha256=hashlib.sha256(body).hexdigest(), etag=hd["ETag"],
                    last_modified_utc=http_date(hd["Last-Modified"]).isoformat(), idx_line=e.line,
                    idx_last_modified_utc=http_date(idx_lm).isoformat(), idx_bytes=idx_bytes)

    idx = {k: pool.submit(get_idx, k) for k in sorted({k for _, k in todo})}
    for f in idx.values():
        f.exception()                    # wait here, so field tasks never block a pool thread on an index
    for (var, lead), f in [((v, k), pool.submit(get_field, v, k)) for v, k in todo]:
        try:
            c["fields"][f"{var}_f{lead:03d}"] = f.result()
        except Exception as e:           # any failure leaves the run incomplete, with its reason
            errors[f"{var}_f{lead:03d}"] = f"{type(e).__name__}: {e}"[:300]
    for lead in {k for _, k in need}:    # all messages of one file must come from one object version
        keys = [f"{v}_f{k:03d}" for v, k in need if k == lead and f"{v}_f{k:03d}" in c["fields"]]
        if len({c["fields"][k]["etag"] for k in keys}) > 1:
            for k in keys:
                errors[k] = "object version (ETag) changed between requests"
                del c["fields"][k]
    c["errors"] = errors
    c["seconds"] = round(c.get("seconds", 0) + time.time() - t0, 2)
    _save_cache(run_date, c)
    return c


def is_complete(cfg, c):
    return c is not None and all(f"{v}_f{k:03d}" in c["fields"] for v, k in required_fields(cfg))


def target_days(first=FIRST_TARGET, last=LAST_TARGET):
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def fetch_targets(cfg, targets, progress=print):
    """Fetch the runs (target - 1 day) with at most MAX_THREADS requests at a time. Resumable."""
    done = []
    with ThreadPoolExecutor(MAX_THREADS) as pool, ThreadPoolExecutor(RUNS_IN_FLIGHT) as outer:
        jobs = [(t, outer.submit(fetch_run, cfg, t - timedelta(days=1), pool)) for t in targets]
        for i, (t, j) in enumerate(jobs, 1):
            c = j.result()
            done.append(c)
            ok = is_complete(cfg, c)
            if progress and (not ok or i % 10 == 0 or i == len(jobs)):
                progress(f"{datetime.now():%H:%M:%S} {i}/{len(jobs)} target {t} "
                         + ("ok" if ok else f"INCOMPLETE {c.get('errors')}"))
    return done


# --------------------------------------------------------------------------- time alignment
def label_lead(hour):
    """UTC lead (h) of label `hour` IST on the day after the 00 UTC run."""
    return LABEL_LEAD0 + hour


def label_ts(run_date, hour):
    """Naive IST label."""
    return datetime.combine(run_date, datetime.min.time()) + timedelta(days=1, hours=hour)


def bin_mean(averages, k):
    """Mean over lead bin [k-1, k] from {lead: (start, end, average)}; None if a needed lead is absent.

    Nested means with a common start s: (k-s) a_k = (k-1-s) a_{k-1} + m, so m = n a_n - (n-1) a_{n-1}.
    """
    if k not in averages:
        return None
    s, e, a = averages[k]
    if e != k or s >= e:
        raise ValueError(f"window {s}-{e} does not end at lead {k}")
    n = e - s
    if n == 1:
        return a
    if k - 1 not in averages:
        return None
    s0, e0, a0 = averages[k - 1]
    if s0 != s or e0 != k - 1:
        raise ValueError(f"windows {s0}-{e0} and {s}-{e} are not nested from one start")
    return n * a - (n - 1) * a0


def interp_inst(points, lead):
    """Linear interpolation of instantaneous values, only between bracketing leads of the same run."""
    if lead in points:
        return points[lead]
    lo = [k for k in points if k < lead]
    hi = [k for k in points if k > lead]
    if not lo or not hi:
        raise ValueError(f"lead {lead} is not bracketed")
    a, b = max(lo), min(hi)
    return points[a] + (points[b] - points[a]) * (lead - a) / (b - a)


# --------------------------------------------------------------------------- solar geometry
def sun(t_utc, lat, lon):
    """sin(elevation) and top-of-atmosphere normal irradiance (W/m2), low-precision almanac formulas."""
    t = np.asarray(t_utc, dtype="datetime64[s]")
    d = (t - np.datetime64("2000-01-01T12:00:00")).astype(float) / 86400
    g = np.radians(357.529 + 0.98560028 * d)
    q = 280.459 + 0.98564736 * d
    lam = np.radians(q + 1.915 * np.sin(g) + 0.020 * np.sin(2 * g))
    eps = np.radians(23.439 - 3.6e-7 * d)
    ra = np.arctan2(np.cos(eps) * np.sin(lam), np.cos(lam))
    dec = np.arcsin(np.sin(eps) * np.sin(lam))
    gmst = np.radians((18.697374558 + 24.06570982441908 * d) * 15)
    ha = gmst + np.radians(lon) - ra
    s = np.sin(np.radians(lat)) * np.sin(dec) + np.cos(np.radians(lat)) * np.cos(dec) * np.cos(ha)
    r = 1.00014 - 0.01671 * np.cos(g) - 0.00014 * np.cos(2 * g)
    return s, 1361.0 / r ** 2


def bin_sun(run_date, k, lat, lon):
    """(sun below the horizon for the whole bin [k-1, k], mean top-of-atmosphere horizontal irradiance)."""
    t0 = np.datetime64(datetime.combine(run_date, datetime.min.time()), "s")
    s, s0 = sun(t0 + np.arange((k - 1) * 60, k * 60 + 1) * np.timedelta64(60, "s"), lat, lon)
    return bool(s.max() < np.sin(np.radians(SUN_HORIZON))), float((np.clip(s, 0, None) * s0).mean())


# --------------------------------------------------------------------------- derived tables
def derive_day(c):
    """Hourly rows and per-bin diagnostics for one complete run."""
    run = date.fromisoformat(c["run_date"])
    run_utc = datetime.combine(run, datetime.min.time())
    F = c["fields"].values()
    rows, diag = [], []
    for site, (lat, lon) in c["sites"].items():
        av = {f["lead"]: (f["step_start"], f["step_end"], f["values"][site]) for f in F if f["var"] == "dswrf"}
        inst = {v: {f["lead"]: f["values"][site] for f in F if f["var"] == v} for v in ("tcdc", "t2m")}
        bins = {}
        for k in range(18 + HOURS[0], 21 + HOURS[-1]):
            raw = bin_mean(av, k)
            dark, toa = bin_sun(run, k, lat, lon)
            # an unfetched bin is 0 only when geometry proves it dark
            bins[k] = (0.0 if dark else np.nan) if raw is None else max(raw, 0.0)
            diag.append(dict(run_date=run_utc, site=site, bin_end=k, raw=np.nan if raw is None else raw,
                             fetched=raw is not None, dark=dark, toa=toa))
        for h in HOURS:
            k = 19 + h
            rows.append(dict(target_ts=label_ts(run, h), site=site, dswrf_c=bins[k], dswrf_prev=bins[k - 1],
                             dswrf_next=bins[k + 1], tcdc=interp_inst(inst["tcdc"], label_lead(h)),
                             t2m_c=interp_inst(inst["t2m"], label_lead(h)) - 273.15, run_utc=run_utc))
    return rows, diag


def build(cfg, targets=None, write=True):
    """Assemble the contract tables from the cache. Returns (points, runs, hourly, diagnostics, provenance)."""
    sites, need = all_sites(cfg), required_fields(cfg)
    pts, runs, hourly, diag, prov = [], [], [], [], []
    for t in targets or target_days():
        run = t - timedelta(days=1)
        run_utc = datetime.combine(run, datetime.min.time())
        c = load_cache(run, sites)
        fields = c["fields"] if c else {}
        for f in fields.values():
            lm = datetime.fromisoformat(f["last_modified_utc"])
            base = dict(run_date=run_utc, lead=f["lead"], var=f["var"], step_start=f["step_start"],
                        step_end=f["step_end"])
            tail = dict(last_modified_utc=lm, sha256=f["sha256"], bytes=f["bytes"])
            pts += [{**base, "site": s, "value": x, **tail} for s, x in f["values"].items()]
            prov.append({**base, **tail, **{k: f[k] for k in ("url", "byte_start", "byte_end", "etag", "idx_line",
                                                              "idx_bytes", "global_min", "global_max")},
                         "idx_last_modified_utc": datetime.fromisoformat(f["idx_last_modified_utc"])})
        missing = [f"{v}_f{k:03d}" for v, k in need if f"{v}_f{k:03d}" not in fields]
        reason = ""
        if c is None:
            reason = "run not fetched"
        elif missing:
            reason = "; ".join(f"{m}: {c.get('errors', {}).get(m, 'missing')}" for m in missing)
        else:
            try:
                h, d = derive_day(c)
                hourly += h
                diag += d
            except ValueError as e:
                reason = f"derivation: {e}"
        mx = max((datetime.fromisoformat(f["last_modified_utc"]) for f in fields.values()), default=pd.NaT)
        issue = run_utc + ISSUE_UTC
        runs.append(dict(target_date=pd.Timestamp(t), run_utc=run_utc, issue_utc=issue, complete=not reason,
                         reason=reason, max_last_modified_utc=mx,
                         availability_evidenced=bool(not reason and mx <= issue)))
    out = [pd.DataFrame(x) for x in (pts, runs, hourly, diag, prov)]
    if write:
        for name, df in zip(("gfs_points", "runs", "hourly", "bin_diagnostics", "provenance"), out):
            df.to_parquet(WX / f"{name}.parquet", index=False)
    return out


def physical_checks(hourly, diag):
    """Counts of physically implausible derived values. dark = sun below the horizon for the whole bin."""
    d = diag[diag.fetched]
    lit = d[d.toa > 50]
    pk = hourly.loc[hourly.groupby([hourly.target_ts.dt.date, "site"]).dswrf_c.idxmax()].target_ts.dt.hour
    return dict(
        bins=int(len(d)), negative_bins=int((d.raw < 0).sum()), min_raw_bin=float(d.raw.min()),
        flagged_negative_bins=int((d.raw < -NEG_TOL).sum()), max_bin=float(d.raw.max()),
        bins_over_1400=int((d.raw > 1400).sum()),
        dark_bins=int(d.dark.sum()), max_dark_bin=float(d[d.dark].raw.max()) if d.dark.any() else 0.0,
        dark_bins_over_1=int((d.dark & (d.raw > 1)).sum()),
        max_clearness_toa_over_50=float((lit.raw / lit.toa).max()), bins_above_toa=int((lit.raw > lit.toa).sum()),
        unfetched_bins=int((~diag.fetched).sum()), unfetched_not_dark=int((~diag.fetched & ~diag.dark).sum()),
        peak_hour_min=int(pk.min()), peak_hour_max=int(pk.max()),
        tcdc_min=float(hourly.tcdc.min()), tcdc_max=float(hourly.tcdc.max()),
        t2m_c_min=float(hourly.t2m_c.min()), t2m_c_max=float(hourly.t2m_c.max()),
        hourly_rows=int(len(hourly)), hourly_nan=int(hourly.isna().sum().sum()))
