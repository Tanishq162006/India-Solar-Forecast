"""GFS weather for the blind-test period, with the same integrity and published-before-issue checks as the main download.

    .venv/bin/python scripts/fetch_blind_weather.py

Writes data/weather/blind_hourly.parquet and blind_runs.parquet; the files of the main study are not touched.
"""
import json, sys, time
from datetime import date, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from isf import WX, load_config, weather as wx

FIRST, LAST = date(2025, 6, 25), date(2026, 11, 2)

if __name__ == "__main__":
    cfg, t0, targets = load_config(), time.time(), wx.target_days(FIRST, LAST); sites = wx.all_sites(cfg)
    for attempt in range(1, 4):
        todo = [t for t in targets if not wx.is_complete(cfg, wx.load_cache(t - timedelta(days=1), sites))]
        print(f"pass {attempt}: {len(todo)} of {len(targets)} runs to fetch", flush=True)
        if not todo: break
        wx.fetch_targets(cfg, todo, progress=lambda s: print(s, flush=True))
    _, runs, hourly, diag, prov = wx.build(cfg, targets, write=False)
    runs.to_parquet(WX / "blind_runs.parquet", index=False); hourly.to_parquet(WX / "blind_hourly.parquet", index=False); prov.to_parquet(WX / "blind_provenance.parquet", index=False)
    out = dict(days=len(runs), complete=int(runs.complete.sum()), published_before_issue=int(runs.availability_evidenced.sum()), incomplete={str(r.target_date)[:10]: r.reason for r in runs[~runs.complete].itertuples()},
               field_bytes=int(prov.bytes.sum()), seconds=round(time.time() - t0), physical=wx.physical_checks(hourly, diag))
    (WX / "blind_checks.json").write_text(json.dumps(out, indent=1, default=str)); print(json.dumps(out, indent=1, default=str))
