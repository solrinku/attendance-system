import streamlit as st

CSS = """
<style>
[data-testid="stSidebar"] {background:#0a1020; border-right:1px solid #1b2742;}
[data-testid="stSidebar"] .stRadio label {padding:.35rem .5rem; border-radius:8px;}
h1 {letter-spacing:-.01em;}
.stMetric {background:#111b30; border:1px solid #1b2742; padding:.8rem 1rem; border-radius:10px;}
.badge-ok {background:#0f5132;color:#d1f5df;padding:2px 10px;border-radius:999px;font-size:.8rem;}
.badge-no {background:#5c1a1a;color:#ffd9d9;padding:2px 10px;border-radius:999px;font-size:.8rem;}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)
