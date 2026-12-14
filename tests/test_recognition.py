"""Logic tests with synthetic embeddings (no real faces, no Supabase needed). Run: python tests/test_recognition.py"""
import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import numpy as np
from src.face import recognition as rec

rng = np.random.default_rng(0)
centres = {1: rng.normal(0, .3, 128), 2: rng.normal(0, .3, 128), 3: rng.normal(0, .3, 128)}
def rows(ids, n=4):
    return [{"student_id": i, "face_embedding": (centres[i] + rng.normal(0, .01, 128)).tolist()}
            for i in ids for _ in range(n)]
BOX = (0, 0, 10, 10)
def run(db_rows, faces):
    rec.get_all_students = lambda: db_rows
    rec.detect_faces = lambda img: [(BOX, f) for f in faces]
    rec.get_trained_model.clear()
    return rec.recognise(None)

# known student accepted
r, known = run(rows([1, 2, 3]), [centres[2] + rng.normal(0, .01, 128)])
assert known == [1, 2, 3] and r[0]["predicted_id"] == 2 and r[0]["accepted"], r
# unknown person: SVC assigns someone, distance check rejects
r, _ = run(rows([1, 2, 3]), [rng.normal(0, .3, 128)])
assert not r[0]["accepted"] and r[0]["distance"] > 0.6, r
# multiple faces
r, _ = run(rows([1, 2, 3]), [centres[1], centres[3]])
assert [x["predicted_id"] for x in r] == [1, 3] and all(x["accepted"] for x in r)
# single student: classifier bypassed, threshold still protects
r, _ = run(rows([1]), [centres[1], rng.normal(0, .3, 128)])
assert r[0]["accepted"] and not r[1]["accepted"]
# min-distance over all embeddings (fix for 'first embedding' limitation)
far_first = [{"student_id": 1, "face_embedding": (centres[1] + 5).tolist()},
             {"student_id": 1, "face_embedding": centres[1].tolist()}] + rows([2])
r, _ = run(far_first, [centres[1]])
assert r[0]["predicted_id"] == 1 and r[0]["accepted"], r
# empty db / no embeddings / no faces
assert run([], [centres[1]])[0][0]["accepted"] is False and run([], [])[1] == []
assert rec.get_trained_model() is None
rec.get_all_students = lambda: [{"student_id": 1, "face_embedding": None}]
rec.get_trained_model.clear(); assert rec.get_trained_model() == 0
# predict_attendance wrapper keeps the report's return shape
rec.get_all_students = lambda: rows([1, 2]); rec.get_trained_model.clear()
rec.detect_faces = lambda img: [(BOX, centres[2])]
d, known, n = rec.predict_attendance(None)
assert d == {2: True} and known == [1, 2] and n == 1
print("all recognition tests passed")
