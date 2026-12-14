"""Central place for settings: Streamlit secrets first, then environment variables."""
import os
import streamlit as st

DEFAULT_DEPARTMENTS = (
    "Artificial Intelligence & ML,Information Technology,Computer Science,"
    "Electronics & Communication,Mechanical,Civil"
)


def get_setting(key, default=None):
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:  # no secrets file present
        pass
    return os.environ.get(key, default)


def face_threshold() -> float:
    return float(get_setting("FACE_THRESHOLD", 0.6))


def timezone_name() -> str:
    return str(get_setting("TIMEZONE", "Asia/Kolkata"))


def departments() -> list:
    raw = str(get_setting("DEPARTMENTS", DEFAULT_DEPARTMENTS))
    return [d.strip() for d in raw.split(",") if d.strip()]


def is_configured() -> bool:
    return bool(get_setting("SUPABASE_URL") and get_setting("SUPABASE_KEY"))
