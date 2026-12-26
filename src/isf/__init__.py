"""India Solar Forecast: day-ahead national solar forecasting experiment."""
import os
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
VARIANT = os.environ.get("ISF_VARIANT", "")      # "" = original frozen study, "corrected" = hour-beginning labels
ART = ROOT / "artifacts" / VARIANT
CONFIG = ROOT / "config" / ("experiment_corrected.yaml" if VARIANT == "corrected" else "experiment.yaml")
WX = ROOT / "data" / "weather"


def load_config(path=None):
    return yaml.safe_load(open(path or CONFIG))
