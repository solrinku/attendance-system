# AI-Based Attendance Management System with Facial Recognition

Streamlit + Supabase + Dlib + scikit-learn. Implements the pipeline from the project report:
Dlib HOG detector -> landmarks -> 128-D embedding -> linear SVC -> Euclidean distance <= 0.6.

## Structure
```
app.py                    entry point: config check, login, sidebar navigation
src/config.py             secrets/env settings (threshold, timezone, departments)
src/database/schema.sql   tables (run once in Supabase)
src/database/db.py        all Supabase queries (get_all_students() etc.)
src/face/recognition.py   detection, embeddings, SVC, distance check
src/utils/auth.py         bcrypt hashing        src/utils/qr.py  Segno QR codes
src/ui/pages.py           Home, Registration, Take Attendance, Records, QR, Reports, Manage
tests/                    logic test, app smoke test, UI walkthrough (fake DB)
```

## Run locally
1. Supabase: create a project, open SQL Editor, run `src/database/schema.sql`.
2. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, fill in the project URL and the **service_role** key (Project Settings > API).
3. `python -m venv venv && source venv/bin/activate` then `pip install -r requirements.txt`
4. `streamlit run app.py` and create the first administrator on the login screen.

## Deploy on Streamlit Community Cloud
1. Push this folder to a GitHub repo (`secrets.toml` is git-ignored).
2. share.streamlit.io > New app > pick repo, main file `app.py`.
3. Advanced settings: Python 3.11, paste the contents of your secrets file into Secrets.
4. Deploy. Browser webcam access requires HTTPS, which Streamlit Cloud provides.

## Changes from the code in the report
| Report limitation | Here |
|---|---|
| Compared only with the first stored embedding | Uses the minimum distance over all stored embeddings of the predicted student |
| `ValueError` on fit silently ignored | Caught; falls back to nearest-embedding matching and the error is shown in Manage |
| `probability=True` unused | `probability=False` |
| Threshold hard-coded | `FACE_THRESHOLD` setting, default 0.6 |
| No duplicate prevention | Unique (student, date, session) in the DB |
| No human review | Teacher reviews and edits the recognised list before saving |

Still open (as in the report): no liveness/anti-spoofing, threshold not calibrated on your classroom, no measured accuracy.
Run `python tests/test_recognition.py`, `python tests/smoke_test.py`, `python tests/ui_test.py` to verify the code.
