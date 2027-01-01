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
