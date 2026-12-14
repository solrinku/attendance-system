"""Recognition core: Dlib detection -> landmarks -> 128-D embedding -> linear SVC -> distance check.

Differences from the version in the report (all listed in README):
  * distance is the MINIMUM over every stored embedding of the predicted student
    (the report compared with only the first one);
  * a failed SVC fit no longer passes silently: we fall back to nearest-embedding matching;
  * probability=False (the probabilities were never used);
  * the threshold is configurable (default 0.6).
"""
import dlib
import face_recognition_models
import numpy as np
import streamlit as st
from PIL import Image
from sklearn.svm import SVC

from src.config import face_threshold
from src.database.db import get_all_students


@st.cache_resource
def load_dlib_models():
    detector = dlib.get_frontal_face_detector()
    sp = dlib.shape_predictor(face_recognition_models.pose_predictor_model_location())
    facerec = dlib.face_recognition_model_v1(face_recognition_models.face_recognition_model_location())
    return detector, sp, facerec


def prepare_image(img: Image.Image, max_side: int = 1280) -> np.ndarray:
    """PIL -> RGB uint8 array, downscaled so very large photos don't take minutes."""
    img = img.convert("RGB")
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    return np.array(img)


def detect_faces(image_np):
    """Return [(box, embedding)] with box = (left, top, right, bottom)."""
    detector, sp, facerec = load_dlib_models()
    out = []
    for rect in detector(image_np, 1):
        shape = sp(image_np, rect)
        enc = np.array(facerec.compute_face_descriptor(image_np, shape, 1))  # 128-D
        out.append(((rect.left(), rect.top(), rect.right(), rect.bottom()), enc))
    return out


def get_face_embeddings(image_np):
    return [enc for _, enc in detect_faces(image_np)]


@st.cache_resource(show_spinner=False)
def get_trained_model():
    """None -> no students, 0 -> students but no embeddings, dict -> usable model."""
    rows = get_all_students()
    if not rows:
        return None
    X, y = [], []
    for r in rows:
        emb = r.get("face_embedding")
        if emb:
            X.append(np.array(emb, dtype=float))
            y.append(int(r["student_id"]))
    if not X:
        return 0
    X, y = np.array(X), np.array(y)
    classes = sorted(set(y.tolist()))
    clf, fit_error = None, None
    if len(classes) >= 2:  # an SVC cannot be trained on a single class
        try:
            clf = SVC(kernel="linear", class_weight="balanced")
            clf.fit(X, y)
        except Exception as e:  # noqa: BLE001
            clf, fit_error = None, str(e)
    return {"clf": clf, "X": X, "y": y, "classes": classes, "fit_error": fit_error}


def train_classifier() -> bool:
    """Call after registering or deleting a student."""
    get_trained_model.clear()
    return bool(get_trained_model())


def recognise(image_np, threshold=None):
    """Return (results, known_ids). Each result: box, predicted_id, distance, accepted."""
    thr = face_threshold() if threshold is None else threshold
    faces = detect_faces(image_np)
    model = get_trained_model()
    if not model:
        return ([{"box": b, "predicted_id": None, "distance": None, "accepted": False}
                 for b, _ in faces], [])
    clf, X, y, classes = model["clf"], model["X"], model["y"], model["classes"]
    results = []
    for box, enc in faces:
        if clf is not None:
            pid = int(clf.predict([enc])[0])
        elif len(classes) == 1:
            pid = int(classes[0])                      # single-student case
        else:                                          # SVC fit failed -> nearest neighbour
            pid = int(y[int(np.argmin(np.linalg.norm(X - enc, axis=1)))])
        dist = float(np.min(np.linalg.norm(X[y == pid] - enc, axis=1)))
        results.append({"box": box, "predicted_id": pid, "distance": dist,
                        "accepted": dist <= thr})
    return results, classes


def predict_attendance(class_image_np):
    """API from the report: (accepted-ID dict, sorted known IDs, number of faces)."""
    results, known = recognise(class_image_np)
    detected = {r["predicted_id"]: True for r in results if r["accepted"]}
    return detected, known, len(results)
