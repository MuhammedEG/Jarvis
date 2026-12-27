"""Her ekranda el imleci: köşede üstte duran kamera penceresi, parmakları dokundurunca tıklar.
Kapatmak için: kamera penceresinde Q, pencerenin X düğmesi ya da aynı düğmeye tekrar basmak."""
import math
import pathlib
import sys
import threading
import time
import urllib.request

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/1/hand_landmarker.task")
MODEL_FILE = pathlib.Path.home() / ".jarvis_hand.task"
BUNDLED = pathlib.Path(getattr(sys, "_MEIPASS", pathlib.Path(__file__).parent)) / "hand_landmarker.task"
WINDOW = "JARVIS kamera (Q: kapat)"
stop = threading.Event()
thread = None


def toggle():
    global thread
    if thread and thread.is_alive():
        stop.set()
        return "El imleci kapatıldı bayım."
    import cv2, mediapipe, pyautogui  # eksikse hata burada görünsün
    if not BUNDLED.exists() and not MODEL_FILE.exists():
        tmp = MODEL_FILE.with_suffix(".indiriliyor")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(MODEL_FILE)
    stop.clear()
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return "El imleci açıldı bayım. Parmaklarınızı dokundurunca tıklar."


class Pinch:
    """Parmaklar 3 kare üst üste değince bir kez True; tekrarı için önce ayrılmalı."""

    def __init__(self):
        self.down, self.frames, self.last = True, 0, 0.0

    def update(self, ratio, now):
        if self.down:
            if ratio > 0.45:
                self.down, self.frames = False, 0
            return False
        if ratio >= 0.25:
            self.frames = 0
            return False
        self.frames += 1
        if self.frames < 3:
            return False
        self.down, self.frames = True, 0
        if now - self.last < 0.8:
            return False
        self.last = now
        return True


def run():
    import cv2
    import mediapipe as mp
    import pyautogui

    vision = mp.tasks.vision
    options = vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=(BUNDLED if BUNDLED.exists() else MODEL_FILE).read_bytes()),
        running_mode=vision.RunningMode.VIDEO, num_hands=1)
    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    width, height = pyautogui.size()
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, 240, 180)
    cv2.moveWindow(WINDOW, width - 260, 20)
    cv2.setWindowProperty(WINDOW, cv2.WND_PROP_TOPMOST, 1)
    x, y, pinch, start = width / 2, height / 2, Pinch(), time.monotonic()
    try:
        with vision.HandLandmarker.create_from_options(options) as landmarker:
            while not stop.is_set():
                ok, frame = camera.read()
                if not ok:
                    break
                frame = cv2.flip(frame, 1)  # ayna görüntüsü
                image = mp.Image(image_format=mp.ImageFormat.SRGB,
                                 data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                now = time.monotonic()
                result = landmarker.detect_for_video(image, int((now - start) * 1000))
                if result.hand_landmarks:
                    hand = result.hand_landmarks[0]
                    h, w = frame.shape[:2]
                    dist = lambda a, b: math.hypot((hand[a].x - hand[b].x) * w, (hand[a].y - hand[b].y) * h)
                    mx, my = (hand[4].x + hand[8].x) / 2, (hand[4].y + hand[8].y) / 2
                    # köşelere rahat ulaşmak için büyüt; ekran köşesine tam değme
                    tx = min(max((0.5 + (mx - 0.5) * 1.6) * width, 5), width - 6)
                    ty = min(max((0.5 + (my - 0.5) * 1.6) * height, 5), height - 6)
                    x, y = x + (tx - x) * 0.5, y + (ty - y) * 0.5
                    pyautogui.moveTo(int(x), int(y), _pause=False)
                    if pinch.update(dist(4, 8) / max(dist(0, 9), 1), now):
                        pyautogui.click(_pause=False)
                    cv2.circle(frame, (int(mx * w), int(my * h)), 14, (71, 181, 255), 3)
                else:
                    pinch.down, pinch.frames = True, 0
                cv2.imshow(WINDOW, frame)
                if cv2.waitKey(1) & 0xFF == ord("q") or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
    finally:
        camera.release()
        cv2.destroyAllWindows()
