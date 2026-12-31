import streamlit as st

import look

st.set_page_config(page_title="Class marks", page_icon=":material/fact_check:", layout="wide")
look.style()
st.navigation([st.Page("views/marks.py", title="Class marks", icon=":material/fact_check:", default=True),
               st.Page("views/who_leaves.py", title="Who leaves college?", url_path="who-leaves", icon=":material/query_stats:")], position="top").run()
