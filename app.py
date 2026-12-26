"""India Solar Forecast dashboard. Start with: streamlit run app.py (works offline from artifacts/ and docs/)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for p in (ROOT, ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import streamlit as st

from app_lib import data

st.set_page_config(page_title="India Solar Forecast", page_icon=":material/solar_power:", layout="wide")
st.html("<style>.stMainBlockContainer{max-width:1120px;padding-top:5rem;padding-bottom:2.5rem}"
        "h1{font-size:2.1rem!important;padding:0 0 .5rem!important}h2{font-size:1.5rem!important;padding-top:1.5rem!important}h3{font-size:1.3rem!important;padding-top:0!important}hr{margin:.5rem 0!important}"
        "@media(max-width:640px){.stMainBlockContainer{padding-top:4.25rem}h1{font-size:1.75rem!important}.stHorizontalBlock{gap:1rem!important}}</style>")

V = "app_lib/views"
page = st.navigation(
    [
        st.Page(f"{V}/story.py", title="The story", default=True),
        st.Page(f"{V}/day.py", title="Explore a day"),
        st.Page(f"{V}/evidence.py", title="Evidence"),
        st.Page(f"{V}/limits.py", title="Who pays & limits"),
        st.Page(f"{V}/price.py", title="Electricity price"),
        st.Page(f"{V}/extensions.py", title="Extensions"),
    ],
    position="top",
)
try:
    page.run()
except data.Halt:  # a page that cannot go on has already said why; the footer still follows
    pass
st.divider()
st.caption(
    "Sources: generation from Mukherjee, Kalita & Kumar (2025), [doi:10.17632/y58jknpgs8.2](https://doi.org/10.17632/y58jknpgs8.2), "
    "CC BY 4.0" + (", and Grid-India daily reports for the blind test" if data.blind_dir() else "") + "; weather forecasts from NOAA GFS; satellite estimates from NASA POWER; exchange prices from Ullah et al. (2025), CC BY 4.0. Historical replay, not a live service. "
    "Times are Indian Standard Time, and an hour is named by its start."
)
