"""NASA POWER (CERES SYN1deg) hourly surface shortwave at the weather sites. A check on the sunlight forecast
and an after-the-fact oracle; never an input to a forecast. Hour stamps are UTC hour beginnings."""
import json, time
import pandas as pd
from . import WX

URL = "https://power.larc.nasa.gov/api/temporal/hourly/point"


def fetch(cfg, start="20231231", end="20250625"):
    import requests
    rows = []
    for site, (lat, lon) in {**cfg["weather"]["sites_primary"], **cfg["weather"]["sites_extended"]}.items():
        for k in range(4):
            r = requests.get(URL, params={"parameters": "ALLSKY_SFC_SW_DWN", "community": "RE", "latitude": lat, "longitude": lon, "start": start, "end": end, "format": "JSON", "time-standard": "UTC"}, timeout=180)
            if r.status_code == 200: break
            time.sleep(5 * (k + 1))
        r.raise_for_status(); j = r.json()
        assert j["header"]["time_standard"] == "UTC" and j["parameters"]["ALLSKY_SFC_SW_DWN"]["units"] == "Wh/m^2"
        s = pd.Series(j["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"])
        s = s.where(s > -900)
        rows.append(pd.DataFrame({"utc_start": pd.to_datetime(s.index, format="%Y%m%d%H"), "site": site, "sun_satellite": s.to_numpy()}))
        print(site, len(s), "missing", int(s.isna().sum()), flush=True)
    d = pd.concat(rows, ignore_index=True)
    d["target_ts"] = d.utc_start + pd.Timedelta(hours=6)     # bin centred on the IST label = UTC hour starting 6 h earlier
    d.to_parquet(WX / "satellite.parquet", index=False)
    return d
