import streamlit as st

st.set_page_config(page_title="AI Attendance System", page_icon="🎓", layout="wide")

from src.config import is_configured  # noqa: E402
from src.ui import styles  # noqa: E402

styles.inject()

if not is_configured():
    st.error("Supabase is not configured.")
    st.write("Add `SUPABASE_URL` and `SUPABASE_KEY` to `.streamlit/secrets.toml` "
             "(see `.streamlit/secrets.toml.example`) or to your host's secrets, then reload.")
    st.stop()

from src.ui import pages  # noqa: E402

user = st.session_state.get("user")
if not user:
    pages.login_screen()
    st.stop()

NAV = {
    "Home": pages.home,
    "Student Registration": pages.registration,
    "Take Attendance": pages.take_attendance,
    "View Records": pages.records,
    "Generate QR Code": pages.qr_page,
    "Reports": pages.reports,
}
if user["role"] == "admin":
    NAV["Manage"] = pages.manage

with st.sidebar:
    st.markdown("### 🎓 AI Attendance System")
    choice = st.radio("Navigate", list(NAV), label_visibility="collapsed")
    st.caption(f"Signed in as {user['username']} ({user['role']})")
    if st.button("Logout"):
        st.session_state.clear()
        st.rerun()

NAV[choice]()
