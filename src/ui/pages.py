import hashlib

import altair as alt
import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw, ImageFont

from src.config import departments, face_threshold
from src.database import db
from src.face import recognition as rec
from src.utils.auth import hash_password, verify_password
from src.utils.qr import student_qr_png

MAX_PHOTOS, MIN_PHOTOS = 5, 3


# ----------------------------------------------------------------- login
def login_screen():
    st.title("AI Attendance System")
    if db.count_users() == 0:
        st.info("No accounts exist yet. Create the first administrator account.")
        with st.form("first_admin"):
            u = st.text_input("Username")
            p = st.text_input("Password (min 8 characters)", type="password")
            if st.form_submit_button("Create administrator", type="primary"):
                if not u.strip() or len(p) < 8:
                    st.error("Enter a username and a password of at least 8 characters.")
                else:
                    db.create_user(u.strip(), hash_password(p), "admin")
                    st.success("Administrator created. Sign in below.")
                    st.rerun()
        return
    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            user = db.get_user(u.strip())
            if user and verify_password(p, user["password_hash"]):
                st.session_state.user = {"username": user["username"], "role": user["role"]}
                st.rerun()
            else:
                st.error("Wrong username or password.")


# ------------------------------------------------------------------ home
def home():
    st.title("Home")
    students = db.get_students()
    today = db.now_local().date()
    att = db.get_attendance(today)
    c1, c2, c3 = st.columns(3)
    c1.metric("Registered students", len(students))
    c2.metric("Marked present today", att["student_id"].nunique() if len(att) else 0)
    c3.metric("Match threshold", f"{face_threshold():.2f}")
    st.write("Register students first (3 to 5 clear frontal photos each), then use **Take Attendance**.")
    st.caption("Recognition is probabilistic. Always review the detected list before saving.")


# ---------------------------------------------------------- registration
def _add_photo(file):
    img = Image.open(file)
    arr = rec.prepare_image(img)
    encs = rec.get_face_embeddings(arr)
    if len(encs) != 1:
        return f"{file.name if hasattr(file, 'name') else 'Photo'}: found {len(encs)} faces; need exactly 1."
    ss = st.session_state
    ss.reg_embs.append(encs[0])
    thumb = img.convert("RGB")
    thumb.thumbnail((160, 160))
    ss.reg_imgs.append(thumb)
    ss.cam_n += 1
    return None


def registration():
    st.title("Student Registration")
    st.caption("Enter student details and capture face images")
    ss = st.session_state
    ss.setdefault("reg_embs", [])
    ss.setdefault("reg_imgs", [])
    ss.setdefault("cam_n", 0)
    ss.setdefault("flash", None)
    left, right = st.columns(2)
    with left:
        name = st.text_input("Name")
        roll = st.text_input("Roll number")
        dept = st.selectbox("Department", departments())
        consent = st.checkbox("The student has been informed about, and consents to, the use of their face data for attendance.")
    with right:
        st.subheader(f"Captured images ({len(ss.reg_embs)}/{MAX_PHOTOS})")
        if ss.reg_imgs:
            st.image(ss.reg_imgs, width=90)
        if ss.flash:
            st.warning(ss.flash)
            ss.flash = None
        if len(ss.reg_embs) < MAX_PHOTOS:
            t_cam, t_up = st.tabs(["Webcam", "Upload"])
            with t_cam:
                shot = st.camera_input("Face the camera", key=f"cam_{ss.cam_n}")
                if shot and st.button("Use this photo", key="use_cam"):
                    ss.flash = _add_photo(shot)
                    st.rerun()
            with t_up:
                files = st.file_uploader("JPG or PNG, one face per photo", type=["jpg", "jpeg", "png"],
                                         accept_multiple_files=True, key=f"up_{ss.cam_n}")
                if files and st.button("Use uploaded photos", key="use_up"):
                    msgs = []
                    for f in files:
                        if len(ss.reg_embs) >= MAX_PHOTOS:
                            break
                        m = _add_photo(f)
                        if m:
                            msgs.append(m)
                    ss.flash = "\n\n".join(msgs) or None
                    st.rerun()
        if ss.reg_embs and st.button("Clear photos"):
            ss.reg_embs, ss.reg_imgs = [], []
            st.rerun()

    ready = bool(name.strip() and roll.strip() and consent and len(ss.reg_embs) >= MIN_PHOTOS)
    if st.button("Register student", type="primary", disabled=not ready):
        try:
            with st.spinner("Saving and retraining the classifier..."):
                db.add_student(name.strip(), roll.strip(), dept, ss.reg_embs)
                rec.train_classifier()
            st.success(f"Registered {name.strip()} ({roll.strip()}).")
            ss.reg_embs, ss.reg_imgs = [], []
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            st.error("That roll number is already registered." if "duplicate" in msg.lower() or "23505" in msg
                     else f"Could not register: {msg}")
    if not ready:
        st.caption(f"Needs name, roll number, consent and at least {MIN_PHOTOS} photos.")


# ----------------------------------------------------------- attendance
def _annotate(img: Image.Image, results, label_of):
    img = img.convert("RGB").copy()
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=max(14, img.width // 55))
    except TypeError:
        font = ImageFont.load_default()
    for r in results:
        l, t, rr, b = r["box"]
        colour = "#2ecc71" if r["accepted"] else "#e74c3c"
        d.rectangle([l, t, rr, b], outline=colour, width=max(2, img.width // 300))
        text = label_of(r)
        d.text((l, max(0, t - font.size - 4)), text, fill=colour, font=font)
    return img


def take_attendance():
    st.title("Take Attendance")
    st.caption("Live face detection and recognition using webcam")
    students = {s["student_id"]: s for s in db.get_students()}
    if not students:
        st.info("Register students first.")
        return
    c1, c2 = st.columns([2, 1])
    session_label = c2.text_input("Session", value="Lecture")
    day = c2.date_input("Date", value=db.now_local().date())
    source = c1.radio("Image source", ["Webcam", "Upload photo"], horizontal=True)
    if source == "Webcam":
        file = c1.camera_input("Capture the class")
    else:
        file = c1.file_uploader("Class photo", type=["jpg", "jpeg", "png"])
    if not file:
        return
    digest = hashlib.md5(file.getvalue()).hexdigest()
    ss = st.session_state
    if ss.get("att_key") != digest:
        with st.spinner("Detecting and recognising faces..."):
            img = Image.open(file)
            arr = rec.prepare_image(img)
            results, known = rec.recognise(arr)
        ss.att_key, ss.att_res, ss.att_img = digest, results, Image.fromarray(arr)
    results, base = ss.att_res, ss.att_img

    def label(r):
        s = students.get(r["predicted_id"])
        return f"{s['name']} ({r['distance']:.2f})" if s and r["accepted"] else "Unknown"

    st.image(_annotate(base, results, label), caption=f"{len(results)} face(s) detected")
    if not results:
        st.warning("No face found. Retake the photo with faces front-on and well lit.")
        return
    rows = [{"Face": i + 1,
             "Predicted": (students[r["predicted_id"]]["name"] if r["predicted_id"] in students else "-"),
             "Distance": None if r["distance"] is None else round(r["distance"], 3),
             "Decision": "Accepted" if r["accepted"] else f"Rejected (> {face_threshold():.2f})"}
            for i, r in enumerate(results)]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    accepted = sorted({r["predicted_id"] for r in results if r["accepted"]})
    st.subheader("Review before saving")
    chosen = st.multiselect("Mark these students present", options=list(students),
                            default=accepted, key=f"sel_{digest}",
                            format_func=lambda i: f"{students[i]['roll_number']} - {students[i]['name']}")
    if st.button("Mark attendance", type="primary", disabled=not chosen):
        n = db.mark_attendance(chosen, day, session_label.strip() or "Lecture")
        skipped = len(chosen) - n
        st.success(f"Attendance marked for {n} student(s)." +
                   (f" {skipped} already marked for this session." if skipped else ""))


# -------------------------------------------------------------- records
def records():
    st.title("Attendance Records")
    c1, c2 = st.columns(2)
    day = c1.date_input("Select date", value=db.now_local().date())
    dept = c2.selectbox("Department", ["All"] + departments())
    df = db.get_attendance(day, dept)
    if df.empty:
        st.info("No attendance recorded for this selection.")
        return
    view = df.drop(columns=["student_id"])
    st.dataframe(view, hide_index=True, width="stretch")
    st.download_button("Download CSV", view.to_csv(index=False).encode(),
                       file_name=f"attendance_{day}.csv", mime="text/csv")


# --------------------------------------------------------------- QR code
def qr_page():
    st.title("Generate QR Code")
    students = db.get_students()
    if not students:
        st.info("Register students first.")
        return
    s = st.selectbox("Student", students, format_func=lambda s: f"{s['roll_number']} - {s['name']}")
    png = student_qr_png(s["roll_number"], s["name"])
    st.image(png, width=240, caption=f"{s['name']} ({s['roll_number']})")
    st.download_button("Download QR code", png, file_name=f"qr_{s['roll_number']}.png", mime="image/png")
    st.caption("The QR code identifies the student. It does not prove presence.")


# --------------------------------------------------------------- reports
def reports():
    st.title("Attendance Report")
    c1, c2 = st.columns(2)
    day = c1.date_input("Select date", value=db.now_local().date(), key="rep_date")
    dept = c2.selectbox("Department", ["All"] + departments(), key="rep_dept")
    roster = db.get_students(dept)
    if not roster:
        st.info("No students in this department.")
        return
    att = db.get_attendance(day, dept)
    present_ids = set(att["student_id"]) if len(att) else set()
    total = len(roster)
    present = len([s for s in roster if s["student_id"] in present_ids])
    absent = total - present
    m = st.columns(4)
    m[0].metric("Total students", total)
    m[1].metric("Present", present)
    m[2].metric("Absent", absent)
    m[3].metric("Attendance rate", f"{present / total:.0%}")
    data = pd.DataFrame({"Status": ["Present", "Absent"], "Students": [present, absent]})
    scale = alt.Scale(domain=["Present", "Absent"], range=["#2ecc71", "#e74c3c"])
    b, p = st.columns(2)
    b.altair_chart(alt.Chart(data).mark_bar().encode(
        x=alt.X("Status", sort=None), y="Students", color=alt.Color("Status", scale=scale, legend=None)),
        width="stretch")
    p.altair_chart(alt.Chart(data).mark_arc(innerRadius=50).encode(
        theta="Students", color=alt.Color("Status", scale=scale)), width="stretch")
    if absent:
        st.subheader("Absent")
        st.dataframe(pd.DataFrame([{"Roll Number": s["roll_number"], "Name": s["name"],
                                    "Department": s["department"]}
                                   for s in roster if s["student_id"] not in present_ids]),
                     hide_index=True, width="stretch")


# ---------------------------------------------------------------- manage
def manage():
    st.title("Manage")
    st.subheader("Classifier")
    model = rec.get_trained_model()
    if not model:
        st.write("No trained model yet.")
    else:
        st.write(f"{len(model['classes'])} student(s), {len(model['y'])} stored embeddings. "
                 + ("Linear SVC trained." if model["clf"] is not None else
                    "SVC not used (one student or training failed): nearest-embedding matching."))
        if model["fit_error"]:
            st.error(f"Training error: {model['fit_error']}")
    if st.button("Retrain classifier"):
        st.success("Retrained." if rec.train_classifier() else "Nothing to train on yet.")

    st.subheader("Delete a student")
    students = db.get_students()
    if students:
        s = st.selectbox("Student", students, key="del_sel",
                         format_func=lambda s: f"{s['roll_number']} - {s['name']}")
        if st.checkbox("I understand this permanently deletes the student's face data and attendance."):
            if st.button("Delete student", type="primary"):
                db.delete_student(s["student_id"])
                rec.train_classifier()
                st.success("Deleted.")
                st.rerun()

    st.subheader("Accounts")
    st.dataframe(pd.DataFrame(db.list_users()), hide_index=True, width="stretch")
    with st.form("new_user", clear_on_submit=True):
        u = st.text_input("Username")
        p = st.text_input("Password (min 8 characters)", type="password")
        role = st.selectbox("Role", ["teacher", "admin"])
        if st.form_submit_button("Create account"):
            if not u.strip() or len(p) < 8:
                st.error("Enter a username and a password of at least 8 characters.")
            else:
                try:
                    db.create_user(u.strip(), hash_password(p), role)
                    st.success("Account created.")
                except Exception:  # noqa: BLE001
                    st.error("That username already exists.")
