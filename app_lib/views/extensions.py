import pandas as pd
import streamlit as st

from app_lib import data

st.title("Extensions", anchor=False)

# ---- what exists
st.header("Prior work", anchor=False)
lit = data.doc("literature.csv", ["theme", "citation", "finding"])
if lit is None:
    data.missing("The literature review", "docs/literature.csv")
else:
    lit = lit.fillna("")
    n = lit.groupby("theme", sort=False).size()
    st.write(f"{len(lit)} sources in {len(n)} themes. Each entry records what was read: the full text, the abstract or only the catalogue record.")
    with st.expander("Search the literature"):
        a, b = st.columns(2)
        th = a.selectbox("Theme", ["All themes", *n.index], key="theme")
        find = b.text_input("Search all columns", key="find")
        t = lit if th == "All themes" else lit[lit.theme == th]
        if find.strip():
            hay = t.astype(str).agg(" ".join, axis=1).str.lower()
            t = t[[all(w in h for w in find.lower().split()) for h in hay]]
        cols = {"theme": "Theme", "citation": "Source", "finding": "Finding", "relevance": "Relevance", "checked": "Read", "url": "Link"}
        st.dataframe(t.reindex(columns=list(cols)).rename(columns=cols), hide_index=True, row_height=128, height=500,
                     column_config={"Link": st.column_config.LinkColumn(display_text="Open", width="small"),
                                    **{k: st.column_config.TextColumn(width=w) for k, w in
                                       (("Theme", "small"), ("Source", "medium"), ("Finding", "medium"), ("Relevance", "medium"), ("Read", "small"))}})
        st.caption(f"{len(t)} of {len(lit)} sources shown.")

# ---- proposals
st.header("From one national number to states and single plants", anchor=False)
ext = data.doc("extensions.csv", ["extension", "scale"])
if ext is None:
    data.missing("The list of extensions", "docs/extensions.csv")
else:
    ext = ext.fillna("")
    st.write("These are proposals, not results.")
    if "rank" in ext:
        ext = ext.sort_values("rank", key=lambda s: pd.to_numeric(s, errors="coerce"))
    FIELDS = {"what_changes": "What changes", "data_needed": "Data needed", "data_status": "Data status", "evidence": "Evidence elsewhere",
              "expected_benefit": "Expected benefit", "effort": "Effort"}
    level = ext.scale.str.strip().str.lower()
    order = [s for s in ("national", "state", "plant") if (level == s).any()]
    for scale in order + [s for s in level.unique() if s not in order]:
        st.subheader({"national": "National", "state": "States", "plant": "Single plants"}.get(scale, scale.capitalize()), anchor=False)
        for r in ext[level == scale].to_dict("records"):
            with st.expander(str(r["extension"])):
                st.markdown("\n\n".join(f"**{lab}.** {r[k]}" for k, lab in FIELDS.items() if r.get(k)))
