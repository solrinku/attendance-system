"""Supabase data-access helpers. All DB calls in the app go through this module."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
from supabase import create_client

from src.config import get_setting, timezone_name

PAGE = 1000  # PostgREST default page size


@st.cache_resource
def _client():
    url, key = get_setting("SUPABASE_URL"), get_setting("SUPABASE_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL / SUPABASE_KEY are not configured.")
    return create_client(url, key)


def _fetch_all(table, columns="*", **eq):
    out, start = [], 0
    while True:
        q = _client().table(table).select(columns)
        for k, v in eq.items():
            q = q.eq(k, v)
        rows = q.range(start, start + PAGE - 1).execute().data
        out += rows
        if len(rows) < PAGE:
            return out
        start += PAGE


def now_local() -> datetime:
    return datetime.now(ZoneInfo(timezone_name()))


# ---------------------------------------------------------------- students
def add_student(name, roll_number, department, embeddings):
    sb = _client()
    res = sb.table("students").insert(
        {"name": name, "roll_number": roll_number, "department": department}
    ).execute()
    student = res.data[0]
    rows = [{"student_id": student["student_id"], "embedding": [float(v) for v in e]}
            for e in embeddings]
    try:
        sb.table("face_embeddings").insert(rows).execute()
    except Exception:
        sb.table("students").delete().eq("student_id", student["student_id"]).execute()
        raise
    return student


def get_students(department=None) -> list:
    rows = _fetch_all("students")
    if department and department != "All":
        rows = [r for r in rows if r["department"] == department]
    return sorted(rows, key=lambda r: r["roll_number"])


def delete_student(student_id):
    _client().table("students").delete().eq("student_id", student_id).execute()


def get_all_students() -> list:
    """Training rows used by the classifier: one record per stored embedding,
    each exposing `student_id` and `face_embedding` (the contract in the report)."""
    rows = _fetch_all("face_embeddings", "student_id, embedding")
    return [{"student_id": r["student_id"], "face_embedding": r["embedding"]} for r in rows]


# -------------------------------------------------------------- attendance
def mark_attendance(student_ids, day, session_label="Lecture", status="Present") -> int:
    """Insert one row per student; existing (student, date, session) rows are kept."""
    ids = sorted({int(i) for i in student_ids})
    if not ids:
        return 0
    existing = {r["student_id"] for r in _fetch_all(
        "attendance", "student_id", att_date=str(day), session_label=session_label)}
    new_ids = [i for i in ids if i not in existing]
    if new_ids:
        t = now_local().strftime("%H:%M:%S")
        rows = [{"student_id": i, "att_date": str(day), "att_time": t,
                 "status": status, "session_label": session_label} for i in new_ids]
        _client().table("attendance").insert(rows).execute()
    return len(new_ids)


def get_attendance(day, department=None) -> pd.DataFrame:
    rows = _fetch_all("attendance", "*", att_date=str(day))
    students = {s["student_id"]: s for s in _fetch_all("students")}
    recs = []
    for r in rows:
        s = students.get(r["student_id"])
        if not s or (department and department != "All" and s["department"] != department):
            continue
        recs.append({"student_id": r["student_id"], "Name": s["name"],
                     "Roll Number": s["roll_number"], "Department": s["department"],
                     "Date": r["att_date"], "Time": r["att_time"],
                     "Session": r["session_label"], "Status": r["status"]})
    cols = ["student_id", "Name", "Roll Number", "Department", "Date", "Time", "Session", "Status"]
    df = pd.DataFrame(recs, columns=cols)
    return df.sort_values(["Time"]).reset_index(drop=True) if len(df) else df


# ------------------------------------------------------------------- users
def count_users() -> int:
    return len(_fetch_all("app_users", "id"))


def create_user(username, password_hash, role="teacher"):
    _client().table("app_users").insert(
        {"username": username, "password_hash": password_hash, "role": role}).execute()


def get_user(username):
    rows = _client().table("app_users").select("*").eq("username", username).limit(1).execute().data
    return rows[0] if rows else None


def list_users() -> list:
    return _fetch_all("app_users", "id, username, role, created_at")
