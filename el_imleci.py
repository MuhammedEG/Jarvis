"""Her ekranda el imleci: köşede üstte duran kamera penceresi, iki parmak tıklar, üç parmak kaydırır.
Kapatmak için: kamera penceresinde Q, pencerenin X düğmesi ya da aynı düğmeye tekrar basmak."""
import ctypes
import math
import os
import pathlib
import sys
import threading
import time
import urllib.request
import webbrowser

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
    return "El imleci açıldı bayım. İki parmak tıklar, üç parmak kaydırır."


class Jest:
    """İki parmak: dokun (parmaklar ayrılınca tıklar). Üç parmak: tutup kaydır."""

    def __init__(self):
        self.last_click = -9.0
        self.reset()

    def reset(self):
        self.ready, self.mode, self.frames, self.three, self.open = False, None, 0, 0, 0
        self.x = self.y = self.t0 = 0.0

    def update(self, index, middle, x, y, now):
        """index/middle: başparmağa uzaklık oranı. Dönüş: None, ("tik", x, y) ya da ("kaydir", dy)."""
        two = index < 0.25
        three = index < 0.32 and middle < 0.3
        apart = index > 0.45 and (self.mode != "kaydir" or middle > 0.45)
        if not self.mode:
            if not self.ready:
                self.ready = index > 0.45
                return None
            if not (two or three):
                self.frames = self.three = 0
                return None
            if not self.frames:
                self.x, self.y, self.t0 = x, y, now
            self.three = self.three + 1 if three else 0
            self.frames += 1
            if self.frames < 3:
                return None
            self.mode, self.frames = "tik", 0
        else:
            self.three = self.three + 1 if three else 0
        if self.mode != "kaydir" and self.three >= 2:
            self.mode, self.x, self.y = "kaydir", x, y
        if apart:
            self.open += 1
            if self.open < 2:
                return None
            click = self.mode == "tik" and now - self.t0 < 1.2 and now - self.last_click > 0.8
            self.mode, self.open, self.three = None, 0, 0
            if click:
                self.last_click = now
                return ("tik", self.x, self.y)
            return None
        self.open = 0
        if self.mode == "tik" and math.hypot(x - self.x, y - self.y) > 0.06:
            self.mode = "iptal"
        if self.mode == "kaydir" and abs(y - self.y) > 0.012:
            dy, self.y = y - self.y, y
            return ("kaydir", dy)
        return None


class Cift:
    """İki el de çimdik yapıp uçlar bitişik tutulur, sonra ayrılır: menü."""

    def __init__(self):
        self.n, self.open, self.last, self.x, self.y = 0, 0, -9.0, 0.0, 0.0

    def update(self, hands, now):
        """hands: [(çimdik oranı, x, y, el boyu)] piksel. Menü açılacaksa (x, y) döner."""
        if len(hands) == 2:
            (a, ax, ay, s1), (b, bx, by, s2) = hands
            if a < 0.4 and b < 0.4 and math.hypot(ax - bx, ay - by) < 1.1 * (s1 + s2) / 2:
                self.n, self.open = self.n + 1, 0
                self.x, self.y = (ax + bx) / 2, (ay + by) / 2
                return None
        if self.n < 3:
            self.n = 0
            return None
        self.open += 1
        if self.open < 2:
            return None
        self.n, self.open = 0, 0
        if now - self.last < 1.5:
            return None
        self.last = now
        return self.x, self.y


MENU = "JARVIS menu"
ITEMS = [("Masaüstü", ("win", "d")), ("Geri", ("alt", "left")), ("Açık pencereler", ("win", "tab")),
         ("Tüm uygulamalar", ("win",)), ("Tarayıcı", "https://www.google.com"), ("Not Defteri", "notepad"),
         ("Hesap Makinesi", "calc"), ("Dosyalar", "explorer"), ("Kapat", None)]
ROW = 52


def menu_image():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    image = Image.new("RGB", (280, ROW * len(ITEMS)), (6, 18, 28))
    draw = ImageDraw.Draw(image)
    for i, (label, _) in enumerate(ITEMS):
        draw.rectangle((4, i * ROW + 3, 276, (i + 1) * ROW - 3), outline=(63, 216, 255))
        draw.text((18, i * ROW + 13), label, font=font, fill=(205, 244, 255))
    return np.array(image)[:, :, ::-1].copy()  # OpenCV BGR ister


def foreground(window=None):
    """Windows: öndeki pencereyi al; window verilirse onu tekrar öne getir."""
    if not hasattr(ctypes, "windll"):
        return None
    if window:
        ctypes.windll.user32.SetForegroundWindow(window)
    return ctypes.windll.user32.GetForegroundWindow()


def run_item(action):
    import pyautogui
    if isinstance(action, tuple):
        pyautogui.hotkey(*action)
    elif action and action.startswith("http"):
        webbrowser.open(action)
    elif action and hasattr(os, "startfile"):
        os.startfile(action)


def smooth(x, y, tx, ty):
    """Titreme önleme (değerler ekran oranı): küçük oynamalar yok sayılır."""
    d = math.hypot(tx - x, ty - y)
    if d < 0.012:
        return x, y
    a = min(0.6, max(0.08, (d - 0.012) * 3))  # Windows'ta kare hızı yüksek
    return x + (tx - x) * a, y + (ty - y) * a


def run():
    import cv2
    import mediapipe as mp
    import pyautogui

    vision = mp.tasks.vision
    options = vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=(BUNDLED if BUNDLED.exists() else MODEL_FILE).read_bytes()),
        running_mode=vision.RunningMode.VIDEO, num_hands=2)
    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    width, height = pyautogui.size()
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW, 240, 180)
    cv2.moveWindow(WINDOW, width - 260, 20)
    cv2.setWindowProperty(WINDOW, cv2.WND_PROP_TOPMOST, 1)
    x, y, jest, start = width / 2, height / 2, Jest(), time.monotonic()
    cift, menu = Cift(), {"open": False, "pick": None, "back": None}

    def clicked(event, mx, my, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            menu["pick"] = min(my // ROW, len(ITEMS) - 1)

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
                h, w = frame.shape[:2]
                hands = []
                for lm in result.hand_landmarks:
                    px = lambda i: (lm[i].x * w, lm[i].y * h)
                    size = max(math.dist(px(0), px(9)), 1)
                    hands.append((math.dist(px(4), px(8)) / size, (lm[4].x + lm[8].x) / 2 * w,
                                  (lm[4].y + lm[8].y) / 2 * h, size))
                spot = cift.update(hands, now)
                if spot:
                    sx = min(max((0.5 + (spot[0] / w - 0.5) * 1.35) * width, 0), width)
                    sy = min(max((0.5 + (spot[1] / h - 0.5) * 1.35) * height, 0), height)
                    menu["back"], menu["open"], menu["pick"] = foreground(), True, None
                    picture = menu_image()
                    cv2.namedWindow(MENU, cv2.WINDOW_AUTOSIZE)
                    cv2.imshow(MENU, picture)
                    mh, mw = picture.shape[:2]
                    cv2.moveWindow(MENU, int(min(max(sx - mw / 2, 0), width - mw)),
                                   int(min(max(sy - mh / 2, 0), height - mh - 80)))
                    cv2.setWindowProperty(MENU, cv2.WND_PROP_TOPMOST, 1)
                    cv2.setMouseCallback(MENU, clicked)
                if len(hands) > 1 or cift.n:
                    jest.reset()  # iki el: tıklama ve kaydırma yok
                elif result.hand_landmarks:
                    hand = result.hand_landmarks[0]
                    dist = lambda a, b: math.hypot((hand[a].x - hand[b].x) * w, (hand[a].y - hand[b].y) * h)
                    mx, my = (hand[4].x + hand[8].x) / 2, (hand[4].y + hand[8].y) / 2
                    # köşelere rahat ulaşmak için büyüt; ekran köşesine tam değme
                    tx = min(max((0.5 + (mx - 0.5) * 1.35) * width, 5), width - 6)
                    ty = min(max((0.5 + (my - 0.5) * 1.35) * height, 5), height - 6)
                    sx, sy = smooth(x / width, y / height, tx / width, ty / height)
                    x, y = sx * width, sy * height
                    if jest.mode != "kaydir":  # kaydırırken fare olduğu yerde kalır
                        pyautogui.moveTo(int(x), int(y), _pause=False)
                    size = max(dist(0, 9), 1)
                    action = jest.update(dist(4, 8) / size, dist(4, 12) / size, x / width, y / height, now)
                    if action and action[0] == "tik":
                        pyautogui.click(int(action[1] * width), int(action[2] * height), _pause=False)
                    elif action:
                        pyautogui.scroll(int(action[1] * 3000), _pause=False)  # el aşağı = sayfa aşağı kayar
                    cv2.circle(frame, (int(mx * w), int(my * h)), 14, (71, 181, 255), 3)
                else:
                    jest.reset()
                cv2.imshow(WINDOW, frame)
                if menu["pick"] is not None:
                    action = ITEMS[menu["pick"]][1]
                    menu["open"], menu["pick"] = False, None
                    cv2.destroyWindow(MENU)
                    cv2.waitKey(1)
                    foreground(menu["back"])  # tuşlar önceki pencereye gitsin
                    time.sleep(0.15)
                    run_item(action)
                if cv2.waitKey(1) & 0xFF == ord("q") or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
    finally:
        camera.release()
        cv2.destroyAllWindows()
