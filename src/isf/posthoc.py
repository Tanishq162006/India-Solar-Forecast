"""Diagnostics added AFTER the 2025 scores were seen. They explain results; nothing was selected or changed from them."""
import json
import pandas as pd
from . import ART
from .evaluate import paired_bootstrap
from .scheduling import loss_components


def run(cfg):
    P, base = pd.read_parquet(ART / "test_predictions.parquet"), json.load(open(ART / "summary.json"))["baseline"]
    m = "hgb_wx" if "p__hgb_wx" in P else "hgb_lag"
    d = P[P.eligible & P.daylight & (P.has_weather if m == "hgb_wx" else True)]
    out = []
    for r, q in ((1, "50"), (2, "33"), (4, "20")):
        L0 = sum(loss_components(d["p__" + base], d.y_raw, r, 1))
        for label, col in (("raw median", f"qraw__{m}__50"), ("raw quantile", f"qraw__{m}__{q}"), ("calibrated quantile", f"q__{m}__{q}")):
            a, b = loss_components(d[col], d.y_raw, r, 1)
            t = paired_bootstrap(d.target_date, L0, a + b, cfg["bootstrap"]["block_days"], cfg["bootstrap"]["reps"], cfg["seed"], cfg["bootstrap"]["level"])
            out.append(dict(ratio=r, model=m, schedule=label, mean_loss=(a + b).mean(), reduction_vs_baseline=t["skill"], lo=t["skill_lo"], hi=t["skill_hi"], n=len(d)))
    pd.DataFrame(out).to_csv(ART / "tables/posthoc_raw_schedule.csv", index=False)
    print(pd.DataFrame(out).round(3).to_string())
