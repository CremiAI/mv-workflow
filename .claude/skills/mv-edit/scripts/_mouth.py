"""Per-frame mouth opening of a clip: YuNet finds the largest face (and tracks it), MediaPipe FaceLandmarker reads the
inner lip gap (landmarks 13–14) divided by the face height (10–152) in a tight crop around the face. Ported from the R5
research measurement script (2026-11-26).

The models ship with the skill (`../models/`): YuNet 2023mar (OpenCV Zoo, MIT) · face_landmarker.task (MediaPipe, Apache 2.0).
Needs `opencv-python-headless` + `mediapipe` in the repo .venv (requirements.txt).
"""
import os

import numpy as np

MODELS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")
YUNET = os.path.join(MODELS, "face_detection_yunet_2023mar.onnx")
LANDMARKER = os.path.join(MODELS, "face_landmarker.task")


class MouthTracker:
    def __init__(self):
        import cv2
        import mediapipe as mp
        from mediapipe.tasks import python as mpp
        from mediapipe.tasks.python import vision
        self.cv2, self.mp = cv2, mp
        self.lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=mpp.BaseOptions(model_asset_path=LANDMARKER), num_faces=4, min_face_detection_confidence=0.4,
            min_face_presence_confidence=0.4, running_mode=vision.RunningMode.IMAGE))
        self.det, self.box = None, None

    def _faces_in_crop(self, frame, x0, y0, x1, y1, target=384):
        cv2, mp = self.cv2, self.mp
        crop = frame[y0:y1, x0:x1]
        if crop.size == 0:
            return []
        s = target / max(crop.shape[:2])
        crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
        h, w = crop.shape[:2]
        rgb = np.ascontiguousarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        out = []
        for f in self.lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)).face_landmarks:
            p = np.array([[q.x * w, q.y * h] for q in f])
            fh, fw = float(np.linalg.norm(p[152] - p[10])), float(np.linalg.norm(p[454] - p[234]))
            if fh < 8 or not 0.5 <= fw / fh <= 1.2:
                continue
            out.append(dict(cx=x0 + float(p[:, 0].mean()) / s, cy=y0 + float(p[:, 1].mean()) / s, fh=fh / s,
                            gap=float(np.linalg.norm(p[14] - p[13]) / fh)))
        return out

    def step(self, frame):
        """(lip gap / face height, face height / frame height), or None when no face is found."""
        cv2 = self.cv2
        H, W = frame.shape[:2]
        s = 960 / W
        small = cv2.resize(frame, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        if self.det is None:
            self.det = cv2.FaceDetectorYN.create(YUNET, "", (small.shape[1], small.shape[0]), 0.6, 0.3, 50)
        self.det.setInputSize((small.shape[1], small.shape[0]))
        _, found = self.det.detect(small)
        cands = [((x + w / 2) / s, (y + h / 2) / s, h / s) for x, y, w, h in
                 ((float(v) for v in f[:4]) for f in (found if found is not None else [])) if h / s >= 12]
        if not cands:
            self.box = None
            return None
        pick = max(cands, key=lambda c: c[2])
        if self.box is not None:  # keep the tracked face unless another face is clearly larger
            cx, cy, bh = self.box
            same = [c for c in cands if np.hypot(c[0] - cx, c[1] - cy) < 0.8 * bh]
            if same and pick[2] < 1.3 * max(c[2] for c in same):
                pick = max(same, key=lambda c: c[2])
        self.box = pick
        cx, cy, bh = pick
        half = int(max(40, 1.1 * bh))
        near = [f for f in self._faces_in_crop(frame, max(0, int(cx) - half), max(0, int(cy) - half),
                                               min(W, int(cx) + half), min(H, int(cy) + half))
                if np.hypot(f["cx"] - cx, f["cy"] - cy) < 0.7 * bh]
        if not near:
            return None
        best = min(near, key=lambda f: np.hypot(f["cx"] - cx, f["cy"] - cy))
        return best["gap"], best["fh"] / H


def read_clip(path):
    """(lip gap per frame, face height per frame, fps). NaN = frame without a face."""
    import cv2
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    m, gap, fh = MouthTracker(), [], []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        r = m.step(frame)
        gap.append(np.nan if r is None else r[0])
        fh.append(np.nan if r is None else r[1])
    cap.release()
    return np.array(gap, np.float64), np.array(fh, np.float64), float(fps)
