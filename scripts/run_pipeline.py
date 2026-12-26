"""audit -> train -> evaluate -> posthoc -> sunlight -> experiment -> paths -> market -> figures. Usage: python scripts/run_pipeline.py [steps...]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from isf import ART, load_config, pipeline

STEPS = ["audit", "train", "evaluate", "posthoc", "sunlight", "experiment", "paths", "market", "figures"]
if __name__ == "__main__":
    steps = sys.argv[1:] or STEPS
    if bad := set(steps) - set(STEPS): sys.exit(f"unknown step(s): {bad}; choose from {STEPS}")
    for d in ("tables", "figures", "models"): (ART / d).mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    for s in [s for s in STEPS if s in steps]:
        print("==", s, flush=True)
        if s == "figures":
            from isf import figures; figures.make_all(cfg)
        elif s == "posthoc":
            from isf import posthoc; posthoc.run(cfg)
        elif s == "sunlight":
            from isf import WX, satellite, sunlight
            if not (WX / "satellite.parquet").exists(): satellite.fetch(cfg)
            sunlight.run(cfg)
        elif s == "experiment":
            from isf import experiment; experiment.run(cfg)
        elif s == "paths":
            from isf import paths; paths.run(cfg)
        elif s == "market":
            from isf import market
            if market.PRICES.exists(): market.run(cfg)
            else: print("no price data (scripts/fetch_prices.py); market step skipped")
        else:
            getattr(pipeline, s)(cfg)
