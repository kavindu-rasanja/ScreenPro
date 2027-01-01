"""Portable offline checks. No real screen, audio or camera devices are opened."""

import tempfile
import threading
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import av
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

import main
import recorder as r
from sound import TONES, Mixer, tone


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(main.CSS)

    def test_zoom(self):
        box = (-1920, 0, 1920, 1080)
        cfg = dict(r.DEFAULTS, hold=1.0, clicks=False)
        z = r.Focus(cfg)
        self.assertIsNone(r.relative(box, (10, 10)))
        z.event(0, "click", r.relative(box, (-1920, 0)), None)
        for i in range(15):
            x, y, w, h = z.crop(i / 30, box)
        self.assertEqual((x, y), (-1920, 0))
        self.assertLessEqual(w, 970)
        z.event(0.6, "type", (0.99, 0.97), None)
        for i in range(15, 44):
            x, y, w, h = z.crop(i / 30, box)
        self.assertEqual(x + w, 0)
        self.assertLess(h, 550)
        for i in range(44, 90):
            full = z.crop(i / 30, box)
        self.assertEqual(full, box)

    def test_crop_and_camera(self):
        img = QImage(100, 100, QImage.Format_RGB32)
        img.fill(QColor("blue"))
        for y in range(50, 100):
            for x in range(50, 100):
                img.setPixelColor(x, y, QColor("green"))
        cam = QImage(40, 30, QImage.Format_RGB32)
        cam.fill(QColor("yellow"))
        out = r.render(
            img,
            (100, 100),
            (50, 50, 50, 50),
            (0, 0, 100, 100),
            r.Focus(r.DEFAULTS),
            0,
            None,
            cam,
        )
        self.assertEqual(out.pixelColor(20, 20), QColor("green"))
        self.assertEqual(out.pixelColor(75, 80), QColor("yellow"))

    def test_mixer(self):
        for name in TONES:
            self.assertAlmostEqual(
                float(max(tone(name, 1, 80))),
                2 * float(max(tone(name, 1, 40))),
                places=5,
            )
            self.assertFalse(tone(name, 2, 0).any())
            self.assertFalse(np.array_equal(tone(name, 1, 50), tone(name, 1.5, 50)))
        mix = Mixer(r.DEFAULTS)
        mix.click(0.1, 0)
        data = np.concatenate([b for i, b in mix.blocks(0.3, 0, True)], axis=1)
        self.assertEqual(data.shape, (2, 14400))
        self.assertFalse(data[1].any())
        self.assertFalse(data[0, :4800].any())
        self.assertGreater(abs(data[0]).max(), 0.1)

    def test_audio_input_timing(self):
        raw = np.ones(882, dtype="float32") * 0.25
        mix = Mixer(r.DEFAULTS)
        mix.devices.append((None, deque([(10.0, raw.tobytes())]), 1, 44100, [None]))
        block = next(iter(mix.blocks(0.02, 10, True)))[1]
        self.assertEqual(block.shape, (2, 960))
        np.testing.assert_allclose(block, 0.225, atol=0.0001)

    def test_settings(self):
        with patch.object(main, "load", return_value=r.DEFAULTS.copy()):
            w = main.Main([(0, 0, 1280, 720)])
        s = main.Settings(w, w.cfg)
        for obj in [w, s]:
            self.assertFalse(obj.windowFlags() & Qt.WindowMaximizeButtonHint)
            self.assertEqual(obj.minimumSize(), obj.maximumSize())
        self.assertEqual(s.values(), r.DEFAULTS)
        s.fields["low"].click()
        s.fields["hold"].setValue(5)
        cfg = r.effective(s.values())
        self.assertEqual(
            (cfg["hold"], cfg["fps"], cfg["quality"]), (5.0, 15, "Economy")
        )
        self.assertEqual(r.size((0, 0, 1920, 1080), cfg), (852, 480))
        s.reset()
        self.assertEqual(s.values(), r.DEFAULTS)
        s.close()
        w.close()

    def test_follow_switches(self):
        with patch.object(main, "load", return_value=r.DEFAULTS.copy()):
            w = main.Main([(0, 0, 1920, 1080)])
        with patch.object(w, "save"):
            w.ratio.setCurrentText("9:16")
            w.ratio.activated.emit(1)
            w.follow.click()
            w.typing.click()
            self.assertEqual(w.cfg["ratio"], "9:16")
            self.assertFalse(w.cfg["follow"])
            self.assertFalse(w.cfg["typing"])
            dialog = main.Settings(w, w.cfg)
            self.assertFalse(dialog.fields["move_zoom"].isEnabled())
            self.assertEqual(dialog.values(), w.cfg)
            dialog.close()
        w.close()

    def test_follow_priority(self):
        box = (-1920, 0, 1920, 1080)
        z = r.Focus(dict(r.DEFAULTS, ratio="9:16", clicks=False, hold=0.5))
        z.move(0, box, (-1900, 100))
        self.assertEqual(z.crop(0, box)[0], -1920)
        z.move(1 / 30, box, (-10, 100))
        x, y, w, h = z.crop(1 / 30, box)
        self.assertGreater(x, -1920)
        self.assertLess(x + w, 0)  # A distant pointer jump pans over multiple frames.
        for i in range(2, 11):
            x, y, w, h = z.crop(i / 30, box)
        self.assertEqual(x + w, 0)
        z.event(0.4, "type", (0.02, 0.95), None)
        z.move(0.45, box, (-20, 100))
        self.assertEqual(z.target, (0.02, 0.95))
        for i in range(13, 25):
            x, y, w, h = z.crop(i / 30, box)
        self.assertEqual(x, -1920)
        self.assertEqual(y + h, 1080)
        self.assertLess(h, 560)
        z.move(1, box, (-30, 100))
        self.assertGreater(z.target[0], 0.95)
        z.event(1.1, "type", (0.02, 0.1), None)
        z.event(1.2, "click", (0.9, 0.8), None)
        self.assertEqual(z.target, (0.9, 0.8))
        z.cfg.update(follow=False, typing=False)
        z.move(2, box, (-1800, 100))
        z.event(2, "type", (0.01, 0.02), None)
        self.assertEqual(z.target, (0.9, 0.8))

    def test_movement_zoom(self):
        box = (0, 0, 1280, 720)
        z = r.Focus(dict(r.DEFAULTS, move_zoom=True))
        z.move(0, box, (100, 100))
        self.assertEqual(z.crop(0, box), box)
        z.move(0.1, box, (1100, 500))
        self.assertLess(z.crop(0.1, box)[2], 1280)
        for i in range(1, 35):
            z.move(i / 10, box, (1100, 500))
            crop = z.crop(i / 10, box)
        self.assertEqual(crop, box)

    def test_speed_controls(self):
        box = (0, 0, 1920, 1080)
        for fps in (15, 30, 60):
            zooms = []
            pans = []
            for speed in (25, 100, 250):
                f = r.Focus(
                    dict(
                        r.DEFAULTS,
                        ratio="3:4",
                        zoom_speed=speed,
                        pan_speed=speed,
                        clicks=False,
                    )
                )
                f.crop(0, box)
                f.event(0, "click", (0.56, 0.5), None)
                for i in range(1, fps // 15 + 1):
                    f.crop(i / fps, box)
                zooms.append(f.zoom)
                pans.append(f.x)
                if fps == 15 and speed == 100:
                    baseline = f.zoom, f.x
                if speed == 100:
                    np.testing.assert_allclose([f.zoom, f.x], baseline)
            self.assertTrue(zooms[0] < zooms[1] < zooms[2])
            self.assertTrue(pans[0] < pans[1] < pans[2])

    def test_pan_is_continuous(self):
        box = (-1920, 40, 1920, 1080)
        for ratio in ("9:16", "3:4", "4:3", "1:1"):
            z = r.Focus(dict(r.DEFAULTS, ratio=ratio))
            z.move(0, box, (-1850, 100))
            positions = [z.crop(0, box)[0]]
            for i in range(1, 61):
                z.move(i / 60, box, (-5, 100))
                x, y, w, h = z.crop(i / 60, box)
                self.assertTrue(-1920 <= x <= -w and 40 <= y <= 1120 - h)
                positions.append(x)
            self.assertEqual(positions, sorted(positions))
            self.assertGreater(len(set(positions)), 3)
            self.assertEqual(positions[-1], -w)

    def test_settings_migration(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text('{"ratio":"1:1 / 4:4","follow":false}')
            with patch.object(main, "CONFIG", path):
                cfg = main.load()
            self.assertEqual(cfg["ratio"], "1:1")
            self.assertFalse(cfg["follow"])
            self.assertEqual(cfg["pan_speed"], 100)
            dialog = main.Settings(None, cfg)
            dialog.fields["zoom_speed"].setValue(150)
            dialog.fields["pan_speed"].setValue(65)
            self.assertEqual(dialog.values()["zoom_speed"], 150)
            self.assertEqual(dialog.values()["pan_speed"], 65)
            dialog.reset()
            self.assertEqual(dialog.values()["zoom_speed"], 100)
            dialog.close()

    def test_output_ratios(self):
        box = (0, 0, 1920, 1080)
        expected = {
            "9:16": (1080, 1920),
            "4:3": (1440, 1080),
            "3:4": (810, 1080),
            "1:1": (1080, 1080),
            "16:9": (1920, 1080),
        }
        with tempfile.TemporaryDirectory() as folder:
            for ratio, hd in expected.items():
                cfg = dict(r.DEFAULTS, ratio=ratio, resolution="1080p", low=True)
                self.assertEqual(r.size(box, cfg), hd)
                cfg = r.effective(cfg)
                dim = r.size(box, cfg)
                self.assertEqual(dim[0] * hd[1], dim[1] * hd[0])
                self.assertEqual(dim[1], 468 if ratio == "16:9" else 480)
                img = QImage(*dim, QImage.Format_RGB32)
                img.fill(QColor("green"))
                path = Path(folder) / "ratio.mp4"
                writer = r.Writer(path, dim, cfg, False)
                writer.frame(img, 0)
                writer.close()
                with av.open(str(path)) as stream:
                    frame = next(stream.decode(video=0))
                    self.assertEqual((frame.width, frame.height), dim)

    def test_record(self):
        class FakeScreen:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def grab(self, info):
                self.frames += 1
                if self.frames == 7:
                    stop.set()
                return SimpleNamespace(raw=bytearray([110, 20, 30, 255]) * 320 * 180)

        def started(t):
            events.append((t, "click", (100, 100)))

        for clicks in [True, False]:
            with tempfile.TemporaryDirectory() as folder:
                cfg = dict(r.DEFAULTS, folder=folder, clicks=clicks, low=True)
                stop = threading.Event()
                screen = FakeScreen()
                screen.frames = 0
                events = deque()
                with (
                    patch.object(r.mss, "mss", return_value=screen),
                    patch.object(
                        r.windows,
                        "Tracking",
                        return_value=SimpleNamespace(events=events),
                    ),
                    patch.object(r.windows, "pointer", return_value=(80, 40)),
                ):
                    path = r.record(cfg, (0, 0, 320, 180), None, stop, started)
                self.assertTrue(Path(path).is_file())
                with av.open(str(path)) as f:
                    self.assertEqual(f.metadata["comment"], r.CREDIT)
                    self.assertEqual(len(f.streams.audio), int(clicks))
                    self.assertEqual(sum(1 for _ in f.decode(video=0)), 7)
                if clicks:
                    with av.open(str(path)) as f:
                        self.assertTrue(
                            any(
                                np.abs(b.to_ndarray()).max() > 0.01
                                for b in f.decode(audio=0)
                            )
                        )
