"""Acquire archived GFS forecasts in gated steps: gate -> sample -> full -> build.

    PYTHONPATH=src .venv/bin/python scripts/fetch_weather.py {gate|sample|full|build}

Each step refuses to run until the one before it has passed (data/weather/gate_results.json).
"""
import argparse
import hashlib
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from isf import RAW, WX, load_config, weather as wx  # noqa: E402

RESULTS = WX / "gate_results.json"
GATE_SHA = "884f1b8bf41fadfd5118df6efcd92b89f6e4052c3a29948bd39ecd69ddc8cde9"
GATE_VALUES = {"rajasthan": 10.18, "gujarat": 0.42, "tamil_nadu": 0.66}
GATE_RANGE = (467977572, 468785694)
GATE_TARGET = date(2024, 7, 2)
SAMPLE_TARGETS = [date(2024, m, d) for m, d in      # fixed in advance; development period only
                  [(1, 2), (2, 10), (3, 15), (4, 20), (5, 25), (6, 15), (8, 10), (9, 20), (10, 15), (12, 25)]]


def results():
    return json.loads(RESULTS.read_text()) if RESULTS.exists() else {}


def record(key, value):
    r = results()
    r[key] = value
    WX.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(r, indent=2, default=str) + "\n")
    print(json.dumps({key: value}, indent=2, default=str))


def require(*keys):
    r = results()
    bad = [k for k in keys if not r.get(k, {}).get("passed")]
    if bad:
        sys.exit(f"blocked: {bad} not passed")


def day_checks(cfg, targets):
    _, runs, hourly, diag, prov = wx.build(cfg, targets, write=False)
    out = dict(days=len(runs), complete=int(runs.complete.sum()),
               incomplete={str(r.target_date.date()): r.reason for r in runs[~runs.complete].itertuples()},
               availability_evidenced=int(runs.availability_evidenced.sum()),
               fields=len(prov), field_bytes=int(prov.bytes.sum()),
               idx_bytes=int(prov.drop_duplicates("url").idx_bytes.sum()),
               latest_last_modified_minus_run_h=round(float(
                   ((prov.last_modified_utc - prov.run_date).dt.total_seconds() / 3600).max()), 2))
    p = wx.physical_checks(hourly, diag) if len(hourly) else {}
    ok = bool(p) and out["complete"] == out["days"] and not any(
        p[k] for k in ("flagged_negative_bins", "bins_over_1400", "dark_bins_over_1", "bins_above_toa",
                       "unfetched_not_dark", "hourly_nan")) and p["hourly_rows"] == 15 * 8 * out["days"]
    return out, p, ok, hourly


def cmd_gate(cfg):
    run, sites = GATE_TARGET - timedelta(days=1), wx.all_sites(cfg)
    # gate 1: packaged message, then the same message found through the live index
    local = (RAW / "operational_gate" / "gfsrange.grib2").read_bytes()
    v_local, _ = wx.decode_field(local, "dswrf", 24, 25, run, sites)
    url = wx.run_url(cfg, run, 25)
    entry = wx.select_field(wx.http_get(url + ".idx", check=lambda b: wx.parse_idx(b.decode()))[2], "dswrf", 25, run)
    body, hd, (v_live, _) = wx.http_get(url, (entry.start, entry.end),
                                        check=lambda b: wx.decode_field(b, "dswrf", 24, 25, run, sites))
    sha = [hashlib.sha256(b).hexdigest() for b in (local, body)]
    near = {s: [round(v_local[s], 2), round(v_live[s], 2), x] for s, x in GATE_VALUES.items()}
    ok = (sha == [GATE_SHA] * 2 and (entry.start, entry.end) == GATE_RANGE
          and all(a == b == c for a, b, c in near.values()))
    record("gate1_field", dict(passed=ok, sha256_local_live=sha, byte_range=[entry.start, entry.end],
                               bytes=len(body), last_modified=hd["Last-Modified"], local_live_published=near))
    if not ok:
        sys.exit("gate 1 failed")
    # gate 2: the complete development day
    t0 = time.time()
    wx.fetch_targets(cfg, [GATE_TARGET])
    out, phys, ok, hourly = day_checks(cfg, [GATE_TARGET])
    ok = ok and 10 <= phys["peak_hour_min"] and phys["peak_hour_max"] <= 15
    record("gate2_day", dict(passed=ok, target=str(GATE_TARGET), seconds=round(time.time() - t0, 1), **out, physical=phys))
    print(hourly[hourly.site.isin(GATE_VALUES)].round(2).to_string())
    if not ok:
        sys.exit("gate 2 failed")


def cmd_sample(cfg):
    require("gate1_field", "gate2_day")
    t0 = time.time()
    wx.fetch_targets(cfg, SAMPLE_TARGETS)
    out, phys, ok, _ = day_checks(cfg, SAMPLE_TARGETS)
    record("gate3_sample", dict(passed=ok, targets=[str(t) for t in SAMPLE_TARGETS],
                                seconds=round(time.time() - t0, 1), **out, physical=phys))
    if not ok:
        sys.exit("gate 3 failed: inspect before a full download")


def cmd_full(cfg):
    require("gate1_field", "gate2_day", "gate3_sample")
    t0, targets = time.time(), wx.target_days()
    sites = wx.all_sites(cfg)
    for attempt in range(1, 4):                 # later passes only revisit incomplete runs
        todo = [t for t in targets if not wx.is_complete(cfg, wx.load_cache(t - timedelta(days=1), sites))]
        print(f"pass {attempt}: {len(todo)} of {len(targets)} runs to fetch", flush=True)
        if not todo:
            break
        wx.fetch_targets(cfg, todo, progress=lambda s: print(s, flush=True))
    r = results().get("full", {})
    record("full", dict(wall_seconds=round(r.get("wall_seconds", 0) + time.time() - t0, 1)))
    cmd_build(cfg)


def cmd_build(cfg):
    _, runs, hourly, diag, prov = wx.build(cfg)
    bad = runs[~runs.complete]
    fails = [json.loads(x) for x in wx.FAILURES.read_text().splitlines()] if wx.FAILURES.exists() else []
    lag = (runs.max_last_modified_utc - runs.run_utc).dt.total_seconds() / 3600
    record("build", dict(
        target_days=len(runs), complete=int(runs.complete.sum()),
        incomplete={str(r.target_date.date()): r.reason for r in bad.itertuples()},
        availability_evidenced=int(runs.availability_evidenced.sum()),
        availability_share_of_complete=round(float(runs[runs.complete].availability_evidenced.mean()), 4),
        not_evidenced=[str(r.target_date.date()) for r in runs[runs.complete & ~runs.availability_evidenced].itertuples()],
        last_modified_lag_h={q: round(float(lag.quantile(p)), 2) for q, p in
                             (("min", 0), ("median", .5), ("p99", .99), ("max", 1))},
        fields=len(prov), field_bytes=int(prov.bytes.sum()),
        idx_bytes=int(prov.drop_duplicates("url").idx_bytes.sum()),
        failed_attempts_logged=len(fails), final_failures_logged=sum(f["final"] for f in fails),
        physical=wx.physical_checks(hourly, diag)))
    fl = diag[(diag.raw < -wx.NEG_TOL) | (diag.dark & (diag.raw > 1)) | ((diag.toa > 50) & (diag.raw > diag.toa))]
    fl.to_csv(WX / "flagged_bins.csv", index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["gate", "sample", "full", "build"])
    globals()["cmd_" + ap.parse_args().step](load_config())
