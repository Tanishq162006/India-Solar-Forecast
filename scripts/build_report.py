"""Render docs/report.md, docs/report.pdf and README.md from saved artifacts.

Nothing here computes a model score: results are looked up in artifacts/, formatted, and cross-checked.
A missing file, table row, template variable, figure or finite number stops the build.

    .venv/bin/python scripts/build_report.py                      # docs/ and README.md
    .venv/bin/python scripts/build_report.py --out DIR --artifacts DIR --weather DIR   # scratch render
"""
import argparse, json, math, os, re, subprocess, sys, tempfile
from datetime import date
from pathlib import Path
import jinja2, pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from isf import ART, ROOT, WX, load_config

AUTHOR = "Tanishq Jain"
NAMES = {"persistence": "Persistence", "median7": "7-day median", "scaled_persistence": "Scaled persistence",
         "ridge_lag": "Ridge, lags only", "ridge_wx": "Ridge + weather", "hgb_lag": "Boosted trees, lags only",
         "hgb_wx": "Boosted trees + weather", "hgb_wx8": "Boosted trees + weather, 8 points"}
SIMPLE = ["persistence", "median7", "scaled_persistence"]
HEADER = r"""\usepackage{etoolbox,titling,fancyhdr}
% copyright line at the foot of the first page
\fancypagestyle{firstpage}{\fancyhf{}\renewcommand{\headrulewidth}{0pt}%
  \fancyfoot[L]{\footnotesize\textcopyright\ 2026 Tanishq Jain. All rights reserved.}\fancyfoot[C]{\thepage}}
\AtBeginDocument{\apptocmd{\maketitle}{\thispagestyle{firstpage}}{}{}}
\setlength{\droptitle}{-4.5em}
\AtBeginEnvironment{enumerate}{\footnotesize}
\makeatletter
\def\fps@figure{!htb}
% Centre long figure captions as well as single-line ones.
\long\def\@makecaption#1#2{\vskip\abovecaptionskip
  {\centering #1: #2\par}\vskip\belowcaptionskip}
\makeatother
\renewcommand{\topfraction}{.85}\renewcommand{\bottomfraction}{.7}\renewcommand{\textfraction}{.1}\renewcommand{\floatpagefraction}{.8}
% start a new page only when less than #1 is left (\penalty0 first lets a full page finish); \needspace also breaks early, before a page is full
\newcommand{\keepspace}[1]{\par\penalty0\relax\ifdim\dimexpr\pagegoal-\pagetotal\relax<#1\relax\break\fi}
\AtBeginDocument{\setlength{\abovedisplayskip}{5pt plus 2pt}\setlength{\belowdisplayskip}{5pt plus 2pt}%
  \setlength{\abovedisplayshortskip}{3pt plus 2pt}\setlength{\belowdisplayshortskip}{5pt plus 2pt}}
\AtBeginEnvironment{longtable}{\footnotesize\setlength{\tabcolsep}{3.2pt}}
\newsavebox{\figbox}
\AtBeginDocument{\renewcommand{\pandocbounded}[1]{\sbox{\figbox}{#1}%
  \ifdim\ht\figbox>5.2cm\sbox{\figbox}{\resizebox{!}{5.2cm}{\usebox{\figbox}}}\fi
  \ifdim\wd\figbox>\linewidth\resizebox{\linewidth}{!}{\usebox{\figbox}}\else\usebox{\figbox}\fi}}
\setlength{\LTpre}{2pt}\setlength{\LTpost}{0pt}
\setlength{\abovecaptionskip}{3pt}\setlength{\textfloatsep}{6pt}\setlength{\intextsep}{6pt}
"""


class ReportError(RuntimeError):
    pass


# ---------- formatting: every number passes through one of these, so None/NaN cannot be printed ----------
def finite(x):
    if x is None or isinstance(x, (str, bool)) or not math.isfinite(float(x)):
        raise ReportError(f"missing or non-numeric value: {x!r}")
    return float(x)


def num(x, d=0, sign=False, tex=False):
    s = f"{finite(x):{'+' if sign else ''},.{d}f}"
    if float(s.replace(",", "")) == 0:
        s = s.lstrip("+-")
    return s.replace(",", "{,}") if tex else s.replace("-", "−")


def mw(x, sign=False): return num(x, 0, sign)


def pct(x):
    if finite(x) > 1:
        raise ReportError(f"expected a fraction, got {x}")
    return num(100 * float(x), 1) + "%"


def day(x):
    t = pd.Timestamp(x)
    return f"{t.day} {t:%B %Y}"


def stamp(x): return f"{day(x)}, {pd.Timestamp(x):%H:%M}"


def hours(hs): return f"{hs[0]:02d}:00–{hs[-1]:02d}:00"


def months(ms):
    t = [pd.Timestamp(m + "-01") for m in ms]
    if any(a.year != t[0].year for a in t):
        raise ReportError("validation months span years; extend months()")
    return f"{t[0]:%B} to {t[-1]:%B %Y}"


def sites(d): return ", ".join(k.replace("_", " ").title() for k in d)


def name(m):
    if m not in NAMES:
        raise ReportError(f"no display name for model {m!r}; add it to NAMES")
    return NAMES[m]


def md_table(head, rows, left=(0,)):
    rows = [[str(c) for c in r] for r in rows]
    if not rows:
        raise ReportError(f"empty table: {head}")
    w = [max(len(r[i]) for r in [head, *rows]) for i in range(len(head))]
    line = lambda r: "| " + " | ".join(c.ljust(k) for c, k in zip(r, w)) + " |"
    rule = "|" + "|".join((":" + "-" * (k + 1)) if i in left else ("-" * (k + 1) + ":") for i, k in enumerate(w)) + "|"
    return "\n".join([line(head), rule, *map(line, rows)])


class Report:
    def __init__(self, art, wx_dir, out):
        self.art, self.out = Path(art), Path(out)
        self.cfg = load_config()
        self.audit, self.freeze, self.summary = (self.js(f) for f in ("audit.json", "freeze.json", "summary.json"))
        self.wx = self.summary["weather_gate"] == "passed"
        self.baseline = self.summary["baseline"]
        self.common = "common" if self.wx else "all"
        self.t = {k: self.csv(k) for k in ("point_metrics", "bootstrap", "quantile_metrics", "scheduling", "allocation", "sensitivity")}
        self.stuck = self.longest_stuck(self.csv("flagged_readings"))
        self.weather = self.weather_counts(Path(wx_dir)) if self.wx else None
        self.base_dir, self.tables = self.out, []
        self.check()

    def path(self, rel):
        p = self.art / rel
        if not p.is_file() or p.stat().st_size == 0:
            raise ReportError(f"missing or empty artifact: {p}")
        return p

    def js(self, f): return json.loads(self.path(f).read_text())
    def csv(self, k): return pd.read_csv(self.path(f"tables/{k}.csv"))

    def check(self):
        """Artifacts must come from one frozen run and agree with each other."""
        f, s = self.freeze, self.summary
        for k in ("baseline", "models_sha256", "config_sha256"):
            if f[k] != s[k]:
                raise ReportError(f"freeze.json and summary.json disagree on {k}")
        if f["weather"] != self.wx:
            raise ReportError("freeze.json and summary.json disagree on the weather gate")
        if self.baseline not in SIMPLE:
            raise ReportError(f"unexpected baseline {self.baseline!r}")
        p = self.t["point_metrics"]
        p = p[p.hours == "daylight"]
        if (p.groupby("rows_set").n.nunique() != 1).any():
            raise ReportError("models in one rows_set were scored on different numbers of rows")
        if p[p.rows_set == "all"].n.iloc[0] != s["test_eligible_daylight"]:
            raise ReportError("point_metrics n differs from summary.test_eligible_daylight")
        a = self.t["allocation"]
        if ((a.developer + a.buyer_grid - a.total).abs() > 1e-6 * a.total.abs().clip(lower=1)).any():
            raise ReportError("allocation does not conserve total loss")

    # ---------- lookups ----------
    def one(self, table, **kv):
        d = self.t[table]
        for k, v in kv.items():
            d = d[d[k] == v]
        if len(d) != 1:
            raise ReportError(f"{table}: expected one row for {kv}, found {len(d)}")
        return d.iloc[0].to_dict()

    def point(self, model, rows_set, hrs="daylight"): return self.one("point_metrics", model=model, rows_set=rows_set, hours=hrs)
    def quant(self, model, rows_set, calibrated): return self.one("quantile_metrics", model=model, rows_set=rows_set, calibrated=calibrated)

    def dm(self, a, b):
        d = self.csv("dm_hac")
        d = d[(d.a == a) & (d.b == b)]
        if len(d) != 1: raise ReportError(f"dm_hac {a} vs {b}: {len(d)} matches")
        return d.iloc[0].to_dict()

    def posthoc(self, ratio, schedule):
        d = self.csv("posthoc_raw_schedule")
        d = d[(d.ratio == ratio) & (d.schedule == schedule)]
        if len(d) != 1: raise ReportError(f"posthoc row {ratio}, {schedule}: {len(d)} matches")
        return d.iloc[0].to_dict()

    def boot(self, a, b, rows_set, block=None):
        return self.one("bootstrap", a=a, b=b, rows_set=rows_set, block_days=block or self.cfg["bootstrap"]["block_days"])

    @staticmethod
    def longest_stuck(d):
        d = d[d.stuck].copy()
        d["ts"] = pd.to_datetime(d.ts)
        new = (d.ts.diff() != pd.Timedelta(hours=1)) | (d.solar_mw != d.solar_mw.shift())
        g = d.groupby(new.cumsum()).agg(start=("ts", "first"), hours=("ts", "size"), mw=("solar_mw", "first"))
        return g.loc[g.hours.idxmax()].to_dict()

    @staticmethod
    def weather_counts(wx):
        p = wx / "runs.parquet"
        if not p.is_file():
            raise ReportError(f"weather gate passed but {p} is missing")
        r = pd.read_parquet(p)
        ok = r.complete.eq(True)
        return dict(days=len(r), complete=int(ok.sum()), evidenced=int((ok & r.availability_evidenced.eq(True)).sum()))

    # ---------- blocks ----------
    def caption(self, key, text):
        if key not in self.tables:
            self.tables.append(key)
        return f"**Table {self.tabno(key)}.** {text}\n\n"

    def tabno(self, key):
        if key not in self.tables:
            raise ReportError(f"table {key!r} is cited before it appears")
        return self.tables.index(key) + 1

    def fig(self, stem, caption, run=""):
        p = self.path(f"{run}figures/{stem}.png")
        return f"![{caption}]({Path(os.path.relpath(p, self.base_dir)).as_posix()})"

    def models(self, rows_set):
        have = list(self.t["point_metrics"].query("rows_set == @rows_set and hours == 'daylight'").model)
        for m in have:
            name(m)
        want = SIMPLE + ["ridge_lag", "hgb_lag"] + (["ridge_wx", "hgb_wx"] if rows_set == "common" else [])
        if miss := set(want) - set(have):
            raise ReportError(f"point_metrics ({rows_set}) lacks {sorted(miss)}")
        return [m for m in NAMES if m in have]

    # ---------- sunlight chain and model experiment ----------
    def cor(self, k):
        """Tables added after the first test come from the timing-corrected variant."""
        p = self.art / "corrected" / "tables" / f"{k}.csv"
        if not p.is_file(): raise ReportError(f"missing artifact: {p}")
        return pd.read_csv(p)

    def corjs(self, k): return json.loads((self.art / "corrected" / k).read_text())

    def sun(self, table, **kv):
        d = self.cor(table)
        for k, v in kv.items():
            d = d[d[k] == v]
        if len(d) != 1: raise ReportError(f"{table}: {len(d)} rows for {kv}")
        return d.iloc[0].to_dict()

    def exp(self):
        L, V = self.cor("experiment_leaderboard"), self.cor("experiment_vs_winner")
        w, b = L[L.selected], L[L.test_mae == L.test_mae.min()]
        if len(w) != 1 or len(b) != 1: raise ReportError("experiment needs exactly one winner and one test leader")
        w, b = w.iloc[0].to_dict(), b.iloc[0].to_dict()
        text = lambda r: ("the " if r["model"] == "average" else "") + r["label"][0].lower() + r["label"][1:] + {"weather8": " with weather at eight places", "weather3": " with weather at three places"}.get(r["features"], "")
        learned = ~L.model.isin(SIMPLE + ["sun_rule", "average"])
        lags = L[(L.features == "lags")]
        base = L[L.model == self.baseline].iloc[0]
        if w["features"] != "weather8" or w["model"] != "average" or (lags.test_mae < base.test_mae).any():
            raise ReportError("experiment prose assumes the 8-place average won and no lag-only model beat the baseline")
        if b["model"] != w["model"] and not (V[(V.model == b["model"]) & (V.features == b["features"])].hi > 0).all():
            raise ReportError("experiment prose assumes the test leader is not separable from the winner")
        t = V[(V.features == "weather8") & (V.model != "sun_rule")]
        return dict(winner=w, best=b, winner_text=text(w), best_text=text(b), n=len(L), n_types=L[learned].model.nunique(), n_wx8=len(t) + 1,
                    n_tied=int(((t.lo <= 0) & (t.hi >= 0)).sum()), avg3=float(L[(L.model == "average") & (L.features == "weather3")].test_mae.iloc[0]))

    def table_experiment(self):
        L = self.cor("experiment_leaderboard")
        ref = L[L.model == self.baseline].iloc[0]
        P = L[L.features != "none"].pivot(index="label", columns="features", values=["valid_mae", "test_mae"])
        order = P[("valid_mae", "weather8")].sort_values().index
        cell = lambda k, c, m: "-" if pd.isna(P.loc[m, (k, c)]) else mw(P.loc[m, (k, c)])
        rows = [[m, *[cell(k, c, m) for k in ("valid_mae", "test_mae") for c in ("lags", "weather3", "weather8")]] for m in order]
        rows.append([f"{name(self.baseline)} (no inputs to choose)", mw(ref.valid_mae), "-", "-", mw(ref.test_mae), "-", "-"])
        return self.caption("experiment", f"Model experiment, daylight MAE in MW. Validation: {num(ref.n_valid)} hours, November-December 2024. 2025: {num(ref.n_test)} hours. Sorted by validation error with eight weather places.") + md_table(["Model", "2024: output only", "3 places", "8 places", "2025: output only", "3 places", "8 places"], rows)

    def path_gain(self, model, score): return self.sun("paths_vs_independent", period="test", model=model, score=score)

    def paths(self):
        p = self.corjs("paths.json"); g = lambda k: self.path_gain(p["selected"], k)
        if p["selected"] != "ou_adaptive" or p["regime_kept"] or not (g("energy")["lo"] > 0 and g("ramp_crps")["lo"] > 0 and g("mean_crps")["lo"] < 0 < g("mean_crps")["gain"]):
            raise ReportError("path results changed; the prose of section 6.4 must be rewritten")
        return p

    def table_paths(self):
        T = self.cor("paths_scores"); v, t = (T[T.period == k].set_index("model") for k in ("valid", "test"))
        short = {"ou_adaptive": "Mean-reverting, recent-error spread", "ou_regime": "Mean-reverting, two regimes", "tree_copula": "Gaussian copula, boosted trees"}  # the full labels are too wide for the page
        rows = [[short.get(m, t.label[m]), mw(v.energy[m]), mw(t.energy[m]), num(t.variogram[m]), mw(t.mean_crps[m]), pct(t.mean_cover80[m]), mw(t.ramp_crps[m]), pct(t.ramp_cover80[m])] for m in t.index]
        return self.caption("paths", f"Simulated daylight paths. Energy score on {v.n_days.iloc[0]} days of November-December 2024 (used to choose), then results on {t.n_days.iloc[0]} days of 2025. Lower scores are better; coverage (cov.) should be near 80%. Mean = daylight average; ramp = largest hour-to-hour change.") + md_table(["Simulation", "Energy 2024", "Energy 2025", "Variogram", "Mean CRPS", "Mean cov.", "Ramp CRPS", "Ramp cov."], rows)

    # ---------- blind test ----------
    def blind(self): return self.js("blind/summary.json")
    def bcsv(self, k): return pd.read_csv(self.path(f"blind/tables/{k}.csv"))

    def pick(self, d, **kv):
        for k, v in kv.items(): d = d[d[k] == v]
        if len(d) != 1: raise ReportError(f"blind test: {len(d)} rows for {kv}")
        return d.iloc[0].to_dict()

    def bp(self, model, rows="all"): return self.pick(self.bcsv("point_metrics"), model=model, rows_set=rows)
    def bb(self, a, b, block=7): return self.pick(self.bcsv("bootstrap"), a=a, b=b, block_days=block)
    def bq(self, model, cal): return self.pick(self.bcsv("quantile_metrics"), variant="corrected", model=model, calibrated=cal)
    def bpath(self, model): return self.pick(self.bcsv("paths_scores"), model=model)
    def corpoint(self, model): return self.pick(self.cor("point_metrics"), model=model, rows_set="common", hours="daylight")
    def corboot(self, a, b): return self.pick(self.cor("bootstrap"), a=a, b=b, rows_set="common", block_days=7)

    SYSTEMS = [("scaled_persistence", "Scaled persistence (simple rule)"), ("persistence", "Persistence"), ("median7", "7-day median"), ("ridge_lag", "Ridge, past output only"), ("hgb_lag", "Boosted trees, past output only"),
               ("ridge_wx", "Ridge + weather, 3 places"), ("hgb_wx", "Boosted trees + weather, 3 places"), ("hgb_wx8", "Boosted trees + weather, 8 places"), ("winner", "Average of eight models + weather, 8 places"), ("winner_monthly", "The same, refitted monthly (secondary)")]

    def table_blind(self):
        P = self.bcsv("point_metrics"); P = P[P.rows_set == "all"].set_index("model"); rows = []
        for m, l in self.SYSTEMS:
            o, c = (m, m) if m in P.index else (f"{m}@original", f"{m}@corrected"); r = P.loc[c]
            rows.append([l, mw(P.mae[o]) if o in P.index else "-", mw(r.mae), mw(r.bias, True), "reference" if m == "scaled_persistence" else pct(r.skill) + self.blind_range(c), pct(r.mae_share)])
        self.blind_guard()
        return self.caption("blind", f"Blind test, {num(r.n)} daylight hours on {num(r.n_days)} days. Errors in MW. The last three columns use corrected timing; skill is against scaled persistence, with 95% block-bootstrap intervals for the comparisons named in advance.") + md_table(["System", "Original MAE", "Corrected MAE", "Bias", "Skill", "MAE / mean output"], rows)

    def blind_range(self, m):
        B = self.bcsv("bootstrap"); has = ((B.a == "scaled_persistence") & (B.b == m)).any()
        b = self.bb("scaled_persistence", m) if has else None
        return f" ({pct(b['skill_lo'])} to {pct(b['skill_hi'])})" if has else ""

    def blind_guard(self):
        """The prose of the blind-test section states these facts; stop if the numbers no longer support them."""
        b, p = self.bb, self.bp; sk = lambda m, q: p(m, q)["skill"]
        P = self.bcsv("point_metrics"); f = P[(P.rows_set == "all") & P.model.str.endswith("@corrected") & ~P.model.str.contains("monthly")]; qs = [q for q in P.rows_set.unique() if q[:2] == "20"]
        ok = [b(f"{k}_lag@{v}", f"{k}_wx@{v}")["lo"] > 0 for k in ("ridge", "hgb") for v in ("original", "corrected")] + [b("scaled_persistence", "winner@corrected")["lo"] > 0, f.loc[f.mae.idxmin(), "model"] == "winner@corrected",
              sk("winner@corrected", "2026Q2") < 0, sk("winner@corrected", "2026Q4") < 0, min(sk("winner_monthly@corrected", q) for q in qs) > 0, b("winner@corrected", "winner_monthly@corrected")["lo"] > 0]
        ok += [b("scaled_persistence", f"{k}_lag@{v}")["lo"] < 0 < b("scaled_persistence", f"{k}_lag@{v}")["hi"] for k in ("ridge", "hgb") for v in ("original", "corrected")]
        if not all(ok): raise ReportError(f"blind-test prose no longer matches the results: {ok}")

    def market_ready(self): return (self.art / "corrected/market.json").is_file()

    def market(self):
        m = self.corjs("market.json"); r = lambda y: self.sun("market_regression", price=y, term="sunlight")
        q = self.sun("market_prediction", model="Past prices"); a = self.sun("market_association", period="all", price="price_solar", driver="sun")
        if not (r("price_solar")["hi"] < 0 and r("price_evening")["lo"] < 0 < r("price_evening")["hi"] and q["lo"] < 0 < q["hi"] and a["lo"] < 0 < a["hi"] and m["weather_ready_by_10_ist"] == 1):
            raise ReportError("market results changed; the prose in the price section must be rewritten")
        return m

    def table_points(self, all_rows=False):
        def rows(s):
            for m in self.models(s):
                r = self.point(m, s)
                yield [name(m), mw(r["mae"]), mw(r["rmse"]), mw(r["bias"], True), mw(r["ramp_mae"]), "reference" if m == self.baseline else pct(r["skill"])]
        head = ["Model", "MAE", "RMSE", "Bias", "Ramp MAE", "Skill"]
        r = self.point(self.baseline, self.common)
        text = f"Test-period daylight errors in MW, {num(r['n'])} hours on {num(r['n_days'])} days"
        out = self.caption("points", text + (" with scorable readings and weather data. All models use the same rows." if self.wx else ".")) + md_table(head, rows(self.common))
        if self.wx and all_rows and self.point(self.baseline, "all")["n"] != r["n"]:
            r = self.point(self.baseline, "all")
            out += "\n\n" + self.caption("points_all", f"The same for models without weather on all {num(r['n'])} eligible daylight hours ({num(r['n_days'])} days).") + md_table(head, rows("all"))
        return out

    def table_boot(self):
        b = self.baseline
        pairs = [(b, "ridge_lag", "all"), (b, "hgb_lag", "all")]
        if self.wx:
            pairs = [("hgb_lag", "hgb_wx", "common"), ("ridge_lag", "ridge_wx", "common"), (b, "ridge_wx", "common"), (b, "hgb_wx", "common")] + pairs
        rng = lambda r: f"{mw(r['lo'], True)} to {mw(r['hi'], True)}"
        blocks = self.cfg["bootstrap"]["sensitivity_blocks"]
        rows = []
        for a, c, s in pairs:
            r = self.boot(a, c, s)
            rows.append([f"{name(a)} vs {name(c)}", s, mw(r["mean_diff_mw"], True), rng(r), *[rng(self.boot(a, c, s, k)) for k in blocks]])
        head = ["Comparison (A vs B)", "Rows", "A − B", *[f"{k}-day blocks" for k in [self.cfg["bootstrap"]["block_days"], *blocks]]]
        return self.caption("boot", "Paired differences in daylight MAE, in MW, with 95% bootstrap intervals for three block lengths. Positive values favour B. \"Common\" rows are days with weather data." if self.wx else "Paired differences in daylight MAE, in MW, with 95% bootstrap intervals for three block lengths. Positive values favour B.") + md_table(head, rows, (0, 1))

    def table_quantiles(self):
        rows = []
        for m, s in ([("hgb_lag", "common"), ("hgb_wx", "common")] if self.wx else [("hgb_lag", "all")]):
            for c in (False, True):
                r = self.quant(m, s, c)
                rows.append([name(m), "yes" if c else "no", mw(r["pinball_mean"]), pct(r["coverage80"]), mw(r["width80_mean"]), num(r["crossings_raw"])])
        return self.caption("quantiles", f"Quantile forecasts on {num(r['n'])} daylight hours. Pinball loss is averaged over the five levels; the 10–90% interval is nominally 80%. Pinball and width are in MW. Crossings are counted before sorting.") + md_table(["Model", "Calibrated", "Pinball", "Coverage", "Width", "Hours with crossing"], rows)

    def sched_name(self, s):
        if s == f"baseline ({self.baseline})":
            return f"{name(self.baseline)} (baseline)"
        m, _, kind = s.partition(" ")
        if kind not in ("median", "optimal quantile"):
            raise ReportError(f"unknown schedule {s!r}")
        return f"{name(m)}: {kind}"

    def table_scheduling(self):
        rows = []
        for r in self.t["scheduling"].sort_values("ratio", kind="stable").to_dict("records"):
            base = r["schedule"].startswith("baseline")
            if r["ratio"] == 1 and r["schedule"].endswith("optimal quantile"):
                continue  # identical to the median schedule at equal costs
            rows.append([f"{r['ratio']}:1", self.sched_name(r["schedule"]), mw(r["mean_loss"]), mw(r["short_loss"]), mw(r["excess_loss"]),
                         "reference" if base else f"{pct(r['reduction_vs_baseline'])} ({pct(r['lo'])} to {pct(r['hi'])})"])
        return self.caption("scheduling", f"Mean hypothetical loss per daylight hour in weighted MW ({num(r['n'])} hours). Ratios are shortfall to excess cost. The last column is the reduction against the baseline with a 95% block-bootstrap interval; negative values mean a larger loss. At 1:1 the median is the optimal quantile.") + md_table(["Ratio", "Schedule", "Loss", "Shortfall", "Excess", "Reduction"], rows, (0, 1))

    def alloc(self, short, excess, ratio=2):
        """One fixed schedule (the calibrated quantile for this ratio), so only the sharing rule varies."""
        return self.one("allocation", ratio=ratio, schedule=f"{'hgb_wx' if self.wx else 'hgb_lag'} optimal quantile", alpha_short=short, alpha_excess=excess)

    # ---------- rendering ----------
    def render(self, template, target):
        self.base_dir, self.tables = target.parent, []
        env = jinja2.Environment(undefined=jinja2.StrictUndefined, keep_trailing_newline=True,
                                 loader=jinja2.FileSystemLoader([self.out, ROOT / "docs", ROOT]))
        env.globals.update({k: getattr(self, k) for k in dir(self) if not k.startswith("_") and k not in ("t", "tables", "render")},
                           num=num, mw=mw, pct=pct, day=day, stamp=stamp, hours=hours, months=months, sites=sites, name=name,
                           author=AUTHOR, build_date=day(date.today()))
        text = env.get_template(template).render()
        target.write_text(text)
        return target


def pdf(md):
    out = md.with_suffix(".pdf")
    # Keep PDF pagination hints invisible in the Markdown report.
    text = md.read_text().replace("<!-- page break -->", r"\clearpage")
    text = re.sub(r"^<!-- keep (\d+) lines -->$", r"\\keepspace{\1\\baselineskip}", text, flags=re.M)
    # Centre the Markdown captions above each table without affecting its columns.
    text = re.sub(r"^(\*\*Table \d+\.\*\* .+)$",
                  r"\\keepspace{9\\baselineskip}\n\n\\begingroup\\centering\n\n\1\n\n\\par\\endgroup",
                  text, flags=re.M)
    text = re.sub(r"(?<=[^\n])\n\n(?=\$\$)", "\n", text)  # an equation continues its paragraph, so no blank line above it
    with tempfile.NamedTemporaryFile("w", suffix=".tex") as h:
        h.write(HEADER); h.flush()
        # --fail-if-warnings turns missing glyphs and missing images into errors
        subprocess.run(["pandoc", "-f", "markdown", "-o", out.name, "--pdf-engine=tectonic", "--fail-if-warnings", "--columns=170", "-H", h.name,
                        "-V", "geometry:margin=1.6cm", "-V", "papersize=a4", "-V", "fontsize=10pt", "-V", "colorlinks=true"], cwd=md.parent, input=text, text=True, check=True)
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--artifacts", type=Path, default=ART)
    a.add_argument("--weather", type=Path, default=WX)
    a.add_argument("--out", type=Path, help="write everything here, and read results_prose.md from here first (default: docs/ and README.md)")
    a.add_argument("--no-pdf", action="store_true")
    o = a.parse_args()
    out = (o.out or ROOT / "docs").resolve()
    out.mkdir(parents=True, exist_ok=True)
    r = Report(o.artifacts.resolve(), o.weather.resolve(), out)
    done = [r.render("report.template.md", out / "report.md"), r.render("README.template.md", (out if o.out else ROOT) / "README.md")]
    if not o.no_pdf:
        done.append(pdf(done[0]))
    print(*done, sep="\n")


if __name__ == "__main__":
    try:
        main()
    except (ReportError, jinja2.TemplateError, KeyError, subprocess.CalledProcessError) as e:
        sys.exit(f"report build failed: {type(e).__name__}: {e}")
