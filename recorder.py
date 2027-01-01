import threading
from contextlib import ExitStack
from datetime import datetime
from fractions import Fraction
from math import exp
from pathlib import Path
from time import perf_counter as now

import av
import mss
import numpy as np
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygon

import windows
from sound import RATE, Mixer

CREDIT = "Developed by Kavindu Rasanja"
RATIOS = {
    "Original": None,
    "9:16": (9, 16),
    "4:3": (4, 3),
    "3:4": (3, 4),
    "1:1": (1, 1),
    "16:9": (16, 9),
}
DEFAULTS = {
    "ratio": "Original",
    "follow": True,
    "move_zoom": False,
    "zoom_speed": 100,
    "pan_speed": 100,
    "resolution": "720p",
    "fps": 30,
    "quality": "Balanced",
    "low": False,
    "cursor": True,
    "zoom": True,
    "typing": True,
    "scale": 2.0,
    "hold": 2.0,
    "clicks": True,
    "sound": "Soft pop",
    "pitch": 1.0,
    "volume": 45,
    "system": False,
    "mic": False,
    "webcam": False,
    "folder": str(Path.home() / "Videos" / "ScreenPro"),
}


def effective(cfg):
    if cfg["low"]:
        return dict(cfg, resolution="480p", fps=15, quality="Economy")
    return cfg.copy()


def framing(box, cfg):
    """Largest rectangle with the requested shape that fits in the source."""
    w, h = box[2:]
    aspect = RATIOS.get(cfg["ratio"])
    if not aspect:
        return w, h
    a, b = aspect
    unit = min(w / a, h / b)
    return round(a * unit), round(b * unit)


def size(box, cfg):
    w, h = box[2:]
    if min(w, h) < 32:
        raise ValueError("Select a larger area.")
    aspect = RATIOS.get(cfg["ratio"])
    if aspect:
        a, b = aspect
        # 9:16 uses the short side for HD presets. Keep 480p lightweight.
        pixels = int(cfg["resolution"][:-1])
        unit = pixels // (a if (a, b) == (9, 16) and pixels >= 720 else b)
        unit -= unit % 2
        return a * unit, b * unit
    factor = min(1, int(cfg["resolution"][:-1]) / h, 3840 / w)
    return int(w * factor) // 2 * 2, int(h * factor) // 2 * 2


def relative(box, point):
    if point:
        x, y = point[0] - box[0], point[1] - box[1]
        if 0 <= x < box[2] and 0 <= y < box[3]:
            return x / box[2], y / box[3]


def smooth(current, velocity, target, rate, dt):
    """Exact critically damped step for a stationary target over dt seconds."""
    offset = current - target
    impulse = velocity + rate * offset
    decay = exp(-rate * dt)
    return target + (offset + impulse * dt) * decay, (
        velocity - rate * impulse * dt
    ) * decay


class Focus:
    def __init__(self, cfg):
        self.cfg = cfg
        self.last = self.until = self.ring = -10
        self.x = self.y = 0.5
        self.target = (0.5, 0.5)
        self.zoom = 1.0
        self.vx = self.vy = self.vz = 0.0
        self.mark = None
        self.mouse = None
        self.typing_until = -1

    def move(self, t, box, mouse):
        point = relative(box, mouse)
        previous, self.mouse = self.mouse, mouse
        if (
            not self.cfg["follow"]
            or not point
            or previous == mouse
            or t < self.typing_until
        ):
            return
        self.target = point
        if previous is not None and self.cfg["move_zoom"]:
            self.until = t + self.cfg["hold"]

    def event(self, t, kind, point, mixer):
        if kind == "click":
            self.typing_until = -1
            self.ring, self.mark = t, point
            if self.cfg["clicks"]:
                mixer.click(t, point[0])
            if not self.cfg["zoom"]:
                if self.cfg["follow"]:
                    self.target = point
                return
        elif not self.cfg["typing"]:
            return
        else:
            self.typing_until = t + self.cfg["hold"]
        self.target = point
        self.until = t + self.cfg["hold"]

    def crop(self, t, box):
        first_frame = self.last < 0
        dt = 0 if first_frame else min(0.15, max(0, t - self.last))
        self.last = t
        desired = self.cfg["scale"] if t < self.until else 1.0
        fw, fh = framing(box, self.cfg)
        zoom_rate = 18 * self.cfg["zoom_speed"] / 100
        self.zoom, self.vz = smooth(self.zoom, self.vz, desired, zoom_rate, dt)
        if abs(desired - self.zoom) < 0.001 and abs(self.vz) < 0.02:
            self.zoom, self.vz = desired, 0.0
        left, top, w, h = box
        cw, ch = round(fw / self.zoom), round(fh / self.zoom)
        # Ease between reachable camera centers so edge-to-edge pans use
        # the same time curve as short moves, even on wide crops.
        mx, my = cw / (2 * w), ch / (2 * h)
        tx = max(mx, min(1 - mx, self.target[0]))
        ty = max(my, min(1 - my, self.target[1]))
        if first_frame:
            self.x, self.y = tx, ty
        # Accelerate on long jumps instead of snapping the crop to the pointer.
        # Distance is measured in visible frame widths, including zoom.
        distance = max(abs(tx - self.x) * w / cw, abs(ty - self.y) * h / ch)
        pan_rate = (
            31
            * self.cfg["pan_speed"]
            / 100
            * min(2.5, 1 + max(0, distance - 0.32) * 0.7)
        )
        self.x, self.vx = smooth(self.x, self.vx, tx, pan_rate, dt)
        self.y, self.vy = smooth(self.y, self.vy, ty, pan_rate, dt)
        if abs(tx - self.x) * w < 1.5 and tx in (mx, 1 - mx):
            self.x, self.vx = tx, 0.0
        if abs(ty - self.y) * h < 1.5 and ty in (my, 1 - my):
            self.y, self.vy = ty, 0.0
        return (
            left + min(w - cw, max(0, round(w * self.x - cw / 2))),
            top + min(h - ch, max(0, round(h * self.y - ch / 2))),
            cw,
            ch,
        )


def screenshot(screen, box):
    x, y, w, h = box
    shot = screen.grab({"left": x, "top": y, "width": w, "height": h})
    # Caller retains the ScreenShot while QImage borrows its BGRA memory.
    return shot, QImage(shot.raw, w, h, w * 4, QImage.Format_RGB32)


def render(src, dim, crop, box, focus, t, mouse, cam=None):
    w, h = dim
    output = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(output)
    try:
        p.setRenderHint(QPainter.SmoothPixmapTransform, not focus.cfg["low"])
        p.drawImage(
            output.rect(),
            src,
            QRect(crop[0] - box[0], crop[1] - box[1], crop[2], crop[3]),
        )
        p.setRenderHint(QPainter.Antialiasing)

        def project(coords):
            return QPoint(
                round((coords[0] - crop[0]) * w / crop[2]),
                round((coords[1] - crop[1]) * h / crop[3]),
            )

        if focus.cfg["cursor"]:
            if focus.mark and 0 <= t - focus.ring < 0.38:
                k = (t - focus.ring) / 0.38
                center = project(
                    (box[0] + focus.mark[0] * box[2], box[1] + focus.mark[1] * box[3])
                )
                p.setPen(QPen(QColor(30, 144, 255, int(245 * (1 - k))), 3))
                radius = int((0.012 + 0.042 * k) * h)
                p.drawEllipse(center, radius, radius)
            if mouse:
                pos = project(mouse)
                p.setPen(QPen(QColor("black"), 1.4))
                p.setBrush(QColor("white"))
                s = max(0.8, h / 800)
                p.drawPolygon(
                    QPolygon(
                        [
                            pos + QPoint(round(a * s), round(b * s))
                            for a, b in [
                                (0, 0),
                                (0, 21),
                                (5, 16),
                                (9, 25),
                                (13, 23),
                                (9, 15),
                                (16, 15),
                            ]
                        ]
                    )
                )
        if cam is not None:
            cw = w // 5
            ch = round(cw * cam.height() / cam.width())
            dst = QRect(w - cw - 14, h - ch - 14, cw, ch)
            p.setPen(QPen(QColor("white"), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRect(dst)
            p.drawImage(dst, cam)
    finally:
        p.end()
    return output


class Webcam:
    def __init__(self):
        self.stop = threading.Event()
        self.ready = threading.Event()
        self.image = None
        self.error = None
        threading.Thread(target=self.worker, daemon=True).start()

    def worker(self):
        cap = None
        try:
            import cv2

            cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
            while not self.stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError(
                        "Webcam unavailable. Check permissions or disable Webcam."
                    )
                h, w = frame.shape[:2]
                self.image = QImage(
                    frame.data, w, h, frame.strides[0], QImage.Format_BGR888
                ).copy()
                self.ready.set()
        except Exception as e:  # noqa: BLE001 - report backend errors at thread boundary
            self.error = e
        finally:
            if cap is not None:
                cap.release()
            self.ready.set()


class Writer:
    def __init__(self, file, dim, cfg, audio):
        self.out = av.open(
            str(file),
            "w",
            format="mp4",
            options={"movflags": "frag_keyframe+empty_moov+default_base_moof"},
        )
        self.out.metadata["comment"] = CREDIT
        self.fps = cfg["fps"]
        self.video = self.out.add_stream("libx264", rate=self.fps)
        self.video.width, self.video.height = dim
        self.video.pix_fmt = "yuv420p"
        self.video.codec_context.thread_count = 1 if cfg["low"] else 2
        self.video.codec_context.gop_size = self.fps * 2
        self.video.options = {
            "preset": "ultrafast",
            "tune": "zerolatency",
            "crf": {"Economy": "30", "Balanced": "23", "High": "18", "Ultra": "15"}[
                cfg["quality"]
            ],
        }
        self.audio = None
        if audio:
            self.audio = self.out.add_stream("aac", rate=RATE)
            self.audio.layout = "stereo"
            self.audio.bit_rate = 128000
        self.out.start_encoding()

    def frame(self, img, index):
        pixels = np.frombuffer(img.constBits(), np.uint8).reshape(
            img.height(), img.width(), 4
        )
        frame = av.VideoFrame.from_ndarray(pixels, format="bgra")
        frame.pts, frame.time_base = index, Fraction(1, self.fps)
        self.out.mux(self.video.encode(frame))

    def samples(self, blocks):
        for pts, data in blocks:
            frame = av.AudioFrame.from_ndarray(data, format="fltp", layout="stereo")
            frame.sample_rate = RATE
            frame.pts, frame.time_base = pts, Fraction(1, RATE)
            self.out.mux(self.audio.encode(frame))

    def close(self):
        try:
            self.out.mux(self.video.encode())
            if self.audio:
                self.out.mux(self.audio.encode())
        finally:
            self.out.close()


def record(settings, area, hwnd, stop, started):
    cfg = effective(settings)
    folder = Path(cfg["folder"])
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / datetime.now().strftime("ScreenPro_%Y%m%d_%H%M%S_%f.mp4")
    fps = cfg["fps"]
    focus = Focus(cfg)
    with ExitStack() as stack:
        stack.callback(stop.set)
        screen = stack.enter_context(mss.mss())
        camera = Webcam() if cfg["webcam"] else None
        if camera:
            stack.callback(camera.stop.set)
            if not camera.ready.wait(10):
                raise RuntimeError("Camera timed out.")
            if camera.error:
                raise camera.error
        if stop.is_set():
            return None
        box = windows.bounds(hwnd) if hwnd else area
        dim = size(box, cfg)
        mixer = Mixer(cfg) if cfg["system"] or cfg["mic"] or cfg["clicks"] else None
        if mixer:
            stack.callback(mixer.close)
        writer = Writer(path, dim, cfg, bool(mixer))
        stack.callback(writer.close)
        track = windows.Tracking(stop, cfg["typing"])
        start = now()
        started(start)
        index = 0
        while True:
            if hwnd:
                box = windows.bounds(hwnd)
            if camera and camera.error:
                raise camera.error
            t = now() - start
            while track.events:
                stamp, kind, point = track.events.popleft()
                pt = relative(box, point)
                if pt and stamp >= start:
                    focus.event(stamp - start, kind, pt, mixer)
            mouse = windows.pointer()
            focus.move(t, box, mouse)
            crop = focus.crop(t, box)
            shot, src = screenshot(screen, box)
            img = render(
                src,
                dim,
                crop,
                box,
                focus,
                t,
                mouse,
                camera.image if camera else None,
            )
            del src, shot
            writer.frame(img, index)
            del img
            if mixer:
                writer.samples(mixer.blocks(t - 0.12, start))
            # Drop late frames instead of building up a queue in memory.
            index = max(index + 1, round((now() - start) * fps))
            if stop.wait(max(0, start + index / fps - now())):
                break
        if mixer:
            while track.events:
                stamp, kind, point = track.events.popleft()
                pt = relative(box, point)
                if pt and stamp >= start:
                    focus.event(stamp - start, kind, pt, mixer)
            writer.samples(mixer.blocks(now() - start, start, True))
    return path
