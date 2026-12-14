"""Walks every page with an in-memory fake DB. Run: python tests/ui_test.py"""
import os, sys, warnings, datetime as dt
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.update(SUPABASE_URL="http://x", SUPABASE_KEY="x")
import pandas as pd
from src.database import db
from src.utils.auth import hash_password
S = [{"student_id": 1, "name": "Rinku", "roll_number": "AIML001", "department": "Artificial Intelligence & ML"},
     {"student_id": 2, "name": "Aman", "roll_number": "AIML002", "department": "Artificial Intelligence & ML"}]
A = pd.DataFrame([{"student_id": 1, "Name": "Rinku", "Roll Number": "AIML001", "Department": "Artificial Intelligence & ML",
                   "Date": "2026-12-14", "Time": "10:00:00", "Session": "Lecture", "Status": "Present"}])
db.count_users = lambda: 1
db.get_students = lambda d=None: S
db.get_attendance = lambda day, d=None: A
db.list_users = lambda: [{"id": 1, "username": "admin", "role": "admin", "created_at": "x"}]
db.get_user = lambda u: {"username": "admin", "role": "admin", "password_hash": hash_password("password123")}
from src.face import recognition as rec
rec.get_all_students = lambda: []
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("../app.py", default_timeout=30).run()
at.text_input[0].set_value("admin"); at.text_input[1].set_value("wrong"); at.button[0].click().run()
assert any("Wrong" in e.value for e in at.error)
at.text_input[1].set_value("password123"); at.button[0].click().run()
assert at.session_state["user"]["role"] == "admin" and not at.exception
for page in ["Home", "Student Registration", "Take Attendance", "View Records", "Generate QR Code", "Reports", "Manage"]:
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, (page, at.exception)
    print("ok:", page)
