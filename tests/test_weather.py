"""Offline tests: packaged GRIB/idx files, synthetic arrays, and a fake HTTP session."""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import numpy as np
import pytest
import requests

from isf import RAW, load_config, weather as wx

GATE = RAW / "operational_gate"
RUN = date(2024, 7, 1)
CFG = load_config()
SITES = wx.all_sites(CFG)
MSG = (GATE / "gfsrange.grib2").read_bytes()
IDX = {k: (GATE / f"gfs_{k:03d}.idx").read_text() for k in (24, 25)}


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(wx, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(wx, "FAILURES", tmp_path / "failures.jsonl")


# ---- idx
def test_idx_selects_exact_message():
    e = wx.select_field(wx.parse_idx(IDX[25]), "dswrf", 25, RUN)
    assert (e.start, e.end, e.end - e.start + 1) == (467977572, 468785694, len(MSG))
    assert (e.kind, e.step_start, e.step_end) == ("ave", 24, 25)


def test_idx_average_and_instantaneous_not_confused():
    es = wx.parse_idx(IDX[24])
    assert wx.select_field(es, "dswrf", 24, RUN).step_start == 18
    t = wx.select_field(es, "tcdc", 24, RUN)
    assert (t.kind, t.start) == ("inst", 452440646)
    assert wx.select_field(es, "t2m", 24, RUN).start == 423775813


@pytest.mark.parametrize("var,lead,run", [("dswrf", 25, RUN), ("dswrf", 24, date(2024, 7, 2))])
def test_idx_wrong_lead_or_run_rejected(var, lead, run):
    with pytest.raises(wx.PermanentError):
        wx.select_field(wx.parse_idx(IDX[24]), var, lead, run)


def test_idx_missing_or_malformed():
    with pytest.raises(wx.PermanentError):
        wx.select_field([e for e in wx.parse_idx(IDX[24]) if e.var != "DSWRF"], "dswrf", 24, RUN)
    for text in ("", "<html>error</html>"):
        with pytest.raises(wx.PermanentError):
            wx.parse_idx(text)


def test_step_strings_and_windows():
    assert wx.parse_step("25 hour fcst") == ("inst", 25, 25)
    assert wx.parse_step("18-24 hour ave fcst") == ("ave", 18, 24)
    assert wx.parse_step("18-24 hour acc fcst")[0] == "other"
    assert [wx.expected_window("dswrf", k) for k in (23, 24, 25, 30, 31, 36, 37, 39)] == [
        (18, 23), (18, 24), (24, 25), (24, 30), (30, 31), (30, 36), (36, 37), (36, 39)]
    assert wx.expected_window("t2m", 27) == (27, 27)


# ---- GRIB
def test_packaged_field_reproduces_published_values():
    assert hashlib.sha256(MSG).hexdigest().startswith("884f1b8bf41fadfd")
    v, _ = wx.decode_field(MSG, "dswrf", 24, 25, RUN, SITES)
    assert [round(v[s], 2) for s in CFG["weather"]["sites_primary"]] == [10.18, 0.42, 0.66]


def test_nearest_index_matches_grid_coordinates():
    ec = pytest.importorskip("eccodes")
    h = ec.codes_new_from_message(MSG)
    lat, lon = ec.codes_get_array(h, "latitudes"), ec.codes_get_array(h, "longitudes")
    ec.codes_release(h)
    for la, lo in SITES.values():
        dist = np.hypot(lat - la, (lon - lo) * np.cos(np.radians(la)))
        assert wx.nearest_index(la, lo) == int(dist.argmin())


@pytest.mark.parametrize("bad", [
    MSG[:-1], MSG[:len(MSG) // 2], MSG[1:], b"", MSG + b"7777", MSG[:-4] + b"0000",
    MSG[:1000] + MSG[2000:],                       # hole, but both end markers intact
])
def test_truncated_or_corrupt_message_rejected(bad):
    with pytest.raises(wx.FieldError):
        wx.decode_field(bad, "dswrf", 24, 25, RUN, SITES)


@pytest.mark.parametrize("args", [
    ("dswrf", 18, 25, RUN), ("dswrf", 24, 26, RUN), ("dswrf", 24, 25, date(2024, 7, 2)), ("tcdc", 24, 25, RUN)])
def test_metadata_mismatch_rejected(args):
    with pytest.raises(wx.FieldError, match="metadata"):
        wx.decode_field(MSG, *args, SITES)


def test_out_of_range_value_rejected(monkeypatch):
    monkeypatch.setitem(wx.VARS, "dswrf", {**wx.VARS["dswrf"], "valid": (0.0, 5.0)})
    with pytest.raises(wx.FieldError, match="outside"):
        wx.decode_field(MSG, "dswrf", 24, 25, RUN, SITES)


# ---- nested averages
def nested(hourly):
    """{lead: mean of (k-1, k]} -> GFS-style running averages from 6-hour starts."""
    out = {}
    for k in hourly:
        s = wx.expected_window("dswrf", k)[0]
        if all(j in hourly for j in range(s + 1, k + 1)):
            out[k] = (s, k, np.mean([hourly[j] for j in range(s + 1, k + 1)]))
    return out


def test_nested_subtraction_recovers_hourly_means():
    truth = {k: float(x) for k, x in zip(range(19, 40), np.random.default_rng(0).uniform(0, 900, 21))}
    av = {k: v for k, v in nested(truth).items() if k >= 23}
    for k in range(24, 40):
        assert wx.bin_mean(av, k) == pytest.approx(truth[k])
    assert wx.bin_mean(av, 25) == av[25][2]        # one-hour window is used directly
    assert wx.bin_mean(av, 23) is None             # needs lead 22, never fetched


def test_wrong_start_rejected():
    with pytest.raises(ValueError, match="nested"):
        wx.bin_mean({25: (24, 25, 10.0), 26: (18, 26, 30.0)}, 26)
    with pytest.raises(ValueError):
        wx.bin_mean({25: (24, 26, 10.0)}, 25)


# ---- time alignment
def test_half_hour_mapping():
    ist = timedelta(hours=5, minutes=30)
    for h in wx.HOURS:
        label = wx.label_ts(RUN, h)
        lead = (label - ist - datetime(2024, 7, 1)).total_seconds() / 3600
        assert lead == wx.label_lead(h) == 18.5 + h
        k = 19 + h                                  # centred bin [k-1, k]
        lo = datetime(2024, 7, 1) + timedelta(hours=k - 1) + ist
        assert (lo, lo + timedelta(hours=1)) == (label - timedelta(minutes=30), label + timedelta(minutes=30))
    assert wx.label_ts(RUN, 5) == datetime(2024, 7, 2, 5)


def test_interpolation_needs_brackets():
    p = {24: 10.0, 27: 40.0}
    assert wx.interp_inst(p, 24) == 10
    assert wx.interp_inst(p, 25.5) == pytest.approx(25)
    for lead in (23.5, 27.5):
        with pytest.raises(ValueError, match="bracketed"):
            wx.interp_inst(p, lead)


def test_solar_geometry():
    s, toa = wx.sun(np.datetime64("2024-06-20T06:52"), 23.44, 77.0)     # solstice noon on the tropic
    assert s > 0.9999 and 1310 < toa < 1330
    # New Delhi sunrise in early July is about 05:27 IST (23:57 UTC)
    m = np.datetime64("2024-07-01T23:30") + np.arange(60) * np.timedelta64(1, "m")
    up = m[wx.sun(m, 28.61, 77.21)[0] > np.sin(np.radians(wx.SUN_HORIZON))][0]
    assert abs((up - np.datetime64("2024-07-01T23:57")).astype(int)) <= 2
    assert wx.bin_sun(RUN, 23, 24.5, 81.6)[0] and not wx.bin_sun(RUN, 25, 24.5, 81.6)[0]


# ---- one run from cache to tables
def fake_cache(night=0.0):
    truth = {k: (0.0 if k <= 24 or k >= 38 else 100.0 * (k - 24)) for k in range(19, 40)}
    truth[24] = night
    f = {}
    for var, k in wx.required_fields(CFG):
        s, e = wx.expected_window(var, k)
        x = nested(truth)[k][2] if var == "dswrf" else {"tcdc": 50.0, "t2m": 273.15 + k}[var]
        f[f"{var}_f{k:03d}"] = dict(
            var=var, lead=k, step_start=s, step_end=e, values={n: x for n in SITES}, global_min=0, global_max=1,
            url=f"u{k}", byte_start=0, byte_end=9, bytes=10, sha256="0", etag="e", idx_line="", idx_bytes=1,
            last_modified_utc="2024-07-01T03:44:23", idx_last_modified_utc="2024-07-01T03:44:30")
    return dict(schema=wx.SCHEMA, run_date=str(RUN), sites={k: list(v) for k, v in SITES.items()}, fields=f), truth


def test_build_aligns_bins_and_marks_availability():
    c, truth = fake_cache()
    wx._save_cache(RUN, c)
    pts, runs, hourly, *_ = wx.build(CFG, [date(2024, 7, 2)], write=False)
    r = runs.iloc[0]
    assert r.complete and r.availability_evidenced and r.issue_utc == datetime(2024, 7, 1, 12, 30)
    assert len(pts) == 31 * 8 and len(hourly) == 15 * 8
    g = hourly[hourly.site == "gujarat"].set_index(hourly[hourly.site == "gujarat"].target_ts.dt.hour)
    for h in wx.HOURS:
        assert g.dswrf_c[h] == pytest.approx(truth[19 + h], abs=1e-6)
        assert g.dswrf_next[h] == pytest.approx(truth[20 + h], abs=1e-6)
        assert g.t2m_c[h] == pytest.approx(18.5 + h)
    assert g.dswrf_prev[5] == 0                    # unfetched bin, dark by geometry


def test_unfetched_bin_is_nan_when_sun_may_be_up(monkeypatch):
    monkeypatch.setattr(wx, "bin_sun", lambda *a: (False, 0.0))
    rows, _ = wx.derive_day(fake_cache()[0])
    assert all(np.isnan(r["dswrf_prev"]) == (r["target_ts"].hour == 5) for r in rows)


def test_missing_field_or_late_file():
    c, _ = fake_cache()
    c["fields"]["t2m_f039"]["last_modified_utc"] = "2024-07-01T12:30:01"
    wx._save_cache(RUN, c)
    _, runs, hourly, *_ = wx.build(CFG, [date(2024, 7, 2)], write=False)
    assert runs.complete[0] and not runs.availability_evidenced[0]
    del c["fields"]["t2m_f039"]
    wx._save_cache(RUN, c)
    _, runs, hourly, *_ = wx.build(CFG, [date(2024, 7, 2), date(2024, 7, 3)], write=False)
    assert not runs.complete.any() and not runs.availability_evidenced.any() and hourly.empty
    assert "t2m_f039" in runs.reason[0] and runs.reason[1] == "run not fetched"


# ---- transfer
class Fake:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), 0

    def get(self, url, headers, timeout):
        self.calls += 1
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        status, body, hd = r
        out = requests.Response()
        out.status_code, out._content = status, body
        out.headers.update(hd)
        return out


OK = (206, b"x" * 10, {"Content-Range": "bytes 0-9/100"})


def test_transient_errors_retried_then_succeed():
    s = Fake((503, b"", {}), requests.ConnectionError("reset"), (206, b"x" * 4, {"Content-Range": "bytes 0-9/100"}), OK)
    assert wx.http_get("u", (0, 9), session=s, sleep=lambda _: None)[0] == b"x" * 10
    assert s.calls == 4 and len(wx.FAILURES.read_text().splitlines()) == 3


@pytest.mark.parametrize("reply,calls", [
    ((200, b"x" * 100, {}), wx.MAX_ATTEMPTS), ((404, b"", {}), 1),
    ((206, b"x" * 10, {"Content-Range": "bytes 5-14/100"}), wx.MAX_ATTEMPTS)])
def test_bad_replies_fail_within_bound(reply, calls):
    s = Fake(*[reply] * 10)
    with pytest.raises(wx.FieldError):
        wx.http_get("u", (0, 9), session=s, sleep=lambda _: None)
    assert s.calls == calls


def test_failed_run_stays_incomplete_then_resumes(monkeypatch):
    good, _ = fake_cache()
    wx._save_cache(RUN, {**good, "fields": {k: v for k, v in good["fields"].items() if k != "dswrf_f025"}})
    seen = []

    def get(url, byte_range=None, check=None, tag=""):
        seen.append(tag)
        if not byte_range:
            return b"", {"Last-Modified": "Mon, 01 Jul 2024 03:44:30 GMT"}, check(IDX[25].encode())
        if fail:
            raise wx.FieldError("boom")
        return MSG, {"ETag": "e", "Last-Modified": "Mon, 01 Jul 2024 03:44:23 GMT"}, check(MSG)

    monkeypatch.setattr(wx, "http_get", get)
    with ThreadPoolExecutor(2) as pool:
        fail = True
        c = wx.fetch_run(CFG, RUN, pool)
        assert not wx.is_complete(CFG, c) and "boom" in c["errors"]["dswrf_f025"]
        fail = False
        c = wx.fetch_run(CFG, RUN, pool)
        assert wx.is_complete(CFG, c) and not c["errors"] and len(seen) == 4      # only the missing field
        assert c["fields"]["dswrf_f025"]["values"]["rajasthan"] == pytest.approx(10.18, abs=.005)
        wx.fetch_run(CFG, RUN, pool)
        assert len(seen) == 4
