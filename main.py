import json
import os
import sys
from pathlib import Path
from threading import Event
from time import perf_counter

import mss
from PySide6.QtCore import QRect, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import windows
from recorder import (
    CREDIT,
    DEFAULTS,
    RATIOS,
    Focus,
    effective,
    record,
    render,
    screenshot,
)
from settings import FPS, QUALITY, RES, Settings
from style import CSS, LOGO, Switch, button, combo, device, label, row

CONFIG = Path(os.getenv("LOCALAPPDATA", Path.home())) / "ScreenPro" / "settings.json"


def load():
    cfg = dict(DEFAULTS, low=windows.small_memory())
    try:
        saved = json.loads(CONFIG.read_text(encoding="utf8"))
        for key, val in cfg.items():
            if type(saved.get(key)) is type(val):
                cfg[key] = saved[key]
    except (OSError, ValueError, AttributeError):
        pass
    if cfg["ratio"] == "1:1 / 4:4":
        cfg["ratio"] = "1:1"
    if cfg["ratio"] not in RATIOS:
        cfg["ratio"] = "Original"
    for k in ("zoom_speed", "pan_speed"):
        cfg[k] = max(25, min(250, cfg[k]))
    return cfg


class Region(QDialog):
    def __init__(self, screen, box):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.setWindowOpacity(0.42)
        self.setCursor(Qt.CrossCursor)
        self.box = box
        self.start = None
        self.rect_sel = QRect()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#051330"))
        p.setPen(Qt.white)
        p.drawText(self.rect(), Qt.AlignCenter, "Drag to select   •   Esc to cancel")
        p.setPen(QPen(QColor("#278dff"), 5))
        p.fillRect(self.rect_sel, QColor("#bbddff"))
        p.drawRect(self.rect_sel)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.start = e.position().toPoint()
        else:
            self.reject()

    def mouseMoveEvent(self, e):
        if self.start is not None:
            self.rect_sel = (
                QRect(self.start, e.position().toPoint())
                .normalized()
                .intersected(self.rect())
            )
            self.update()

    def mouseReleaseEvent(self, e):
        r = self.rect_sel
        if min(r.width(), r.height()) >= 64:
            x, y, w, h = self.box
            sx, sy = w / self.width(), h / self.height()
            self.selection = (
                x + round(r.x() * sx),
                y + round(r.y() * sy),
                round(r.width() * sx),
                round(r.height() * sy),
            )
            self.accept()


class Worker(QThread):
    began = Signal(float)

    def __init__(self, cfg, box, handle):
        super().__init__()
        self.args = (cfg, box, handle)
        self.stop = Event()
        self.error = ""
        self.file = None

    def run(self):
        try:
            self.file = record(*self.args, self.stop, self.began.emit)
        except Exception as e:  # noqa: BLE001 - report backend errors at thread boundary
            self.error = str(e) or type(e).__name__


class Main(QWidget):
    def __init__(self, monitors=None):
        super().__init__()
        self.setWindowTitle("ScreenPro")
        self.setWindowFlags(
            Qt.Window
            | Qt.CustomizeWindowHint
            | Qt.WindowTitleHint
            | Qt.WindowMinimizeButtonHint
            | Qt.WindowCloseButtonHint
        )
        self.cfg = load()
        self.worker = None
        self.tray = QSystemTrayIcon(QIcon(str(LOGO)), self)
        self.menu = QMenu(self)
        self.menu.addAction("Stop recording   F9", self.stop_tray)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("ScreenPro • Recording • F9 to stop")
        self.started = None
        self.f9 = False
        self.handle = None
        self.mode = 0
        self.screen_grab = None
        self.real_capture = monitors is None
        if monitors is None:
            self.screen_grab = mss.mss()
            monitors = [
                (m["left"], m["top"], m["width"], m["height"])
                for m in self.screen_grab.monitors[1:]
            ]
        self.monitors = monitors
        self.display = next((i for i, m in enumerate(monitors) if m[:2] == (0, 0)), 0)
        self.area = monitors[self.display]
        self.setFixedWidth(
            min(680, max(585, self.screen().availableGeometry().width() - 60))
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 10, 18, 11)
        root.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(QIcon(str(LOGO)).pixmap(31, 31))
        gear = button("", self.settings, "gear")
        gear.setToolTip("Settings")
        gear.setAccessibleName("Settings")
        self.source = button(f"Display {self.display + 1}  ▾", self.select)
        self.source.setMaximumWidth(215)
        self.controls = [gear, self.source]
        root.addLayout(row(logo, label("ScreenPro", "brand"), None, self.source, gear))
        self.tabs = QButtonGroup(self)
        modes = []
        for i, (title, key) in enumerate(
            [("Full screen", "display"), ("Window", "window"), ("Region", "region")]
        ):
            b = button("  " + title, key=key)
            b.setCheckable(True)
            b.setFixedHeight(47)
            self.tabs.addButton(b, i)
            modes.append(b)
        modes[0].setChecked(True)
        self.tabs.idClicked.connect(self.select)
        root.addLayout(row(*modes))
        self.controls.extend(modes)
        self.preview = label("Screen preview", "preview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.preview.setFixedHeight(
            min(340, max(118, self.screen().availableGeometry().height() - 428))
        )
        root.addWidget(self.preview)
        self.video = {}
        for key, options in [
            ("resolution", RES),
            ("fps", [f"{v} FPS" for v in FPS]),
            ("quality", QUALITY),
        ]:
            item = combo(options, options[0])
            item.setToolTip(key.title())
            item.activated.connect(self.update_video)
            self.video[key] = item
        root.addLayout(row(*self.video.values()))
        self.ratio = combo(list(RATIOS), self.cfg["ratio"])
        self.ratio.setFixedWidth(126)
        self.ratio.setAccessibleName("Aspect ratio")
        self.ratio.activated.connect(
            lambda: self.change("ratio", self.ratio.currentText())
        )
        self.follow = Switch(self.cfg["follow"], "Follow mouse")
        self.typing = Switch(self.cfg["typing"], "Follow typing")
        self.follow.clicked.connect(lambda on: self.change("follow", on))
        self.typing.clicked.connect(lambda on: self.change("typing", on))
        self.controls.extend([self.ratio, self.follow, self.typing])
        root.addLayout(
            row(
                label("Aspect ratio"),
                self.ratio,
                None,
                label("Follow mouse"),
                self.follow,
                None,
                label("Follow typing"),
                self.typing,
            )
        )
        tiles = []
        self.switches = {}
        for key, name in [
            ("system", "System audio"),
            ("mic", "Microphone"),
            ("webcam", "Webcam"),
        ]:
            sw = Switch(self.cfg[key], name)
            sw.toggled.connect(lambda on, k=key: self.change(k, on))
            tiles.append(device(key, name, sw))
            self.switches[key] = sw
        self.controls.extend(tiles)
        root.addLayout(row(*tiles))
        self.action = button("●   Start recording", self.toggle, name="record")
        self.action.setFixedHeight(53)
        folder = button("", self.folder, "folder")
        folder.setToolTip("Open recordings")
        folder.setAccessibleName("Open recordings")
        folder.setFixedSize(60, 53)
        self.controls.append(folder)
        root.addLayout(row(self.action, folder))
        self.status = label("Ready", "muted")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        credit_row = row(self.status, label(CREDIT, "credit"))
        credit_row.setStretch(0, 1)
        root.addLayout(credit_row)
        self.refresh()
        self.setFixedHeight(self.sizeHint().height())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

    def refresh(self):
        self.ratio.setCurrentText(self.cfg["ratio"])
        self.follow.setChecked(self.cfg["follow"])
        self.typing.setChecked(self.cfg["typing"])
        self.preview_focus = Focus(self.cfg)
        self.next_preview = 0
        cfg = effective(self.cfg)
        for k, item in self.video.items():
            item.setCurrentText(str(cfg[k]) + (" FPS" if k == "fps" else ""))
            item.setEnabled(not cfg["low"] and self.worker is None)
        if cfg["low"]:
            self.status.setText("Low memory mode • 480p / 15 FPS")
        else:
            self.status.setText("Ready")

    def save(self):
        try:
            CONFIG.parent.mkdir(parents=True, exist_ok=True)
            CONFIG.write_text(json.dumps(self.cfg, indent=2), encoding="utf8")
        except OSError as e:
            QMessageBox.warning(self, "Cannot save preferences", str(e))

    def change(self, key, value):
        self.cfg[key] = value
        self.preview_focus = Focus(self.cfg)
        self.next_preview = 0
        self.save()

    def update_video(self):
        for k, item in self.video.items():
            value = item.currentText()
            self.cfg[k] = int(value.split()[0]) if k == "fps" else value
        self.save()

    def settings(self):
        dialog = Settings(self, self.cfg)
        if dialog.exec():
            self.cfg = dialog.values()
            self.refresh()
            self.save()
        dialog.deleteLater()

    def folder(self):
        path = Path(self.cfg["folder"])
        try:
            path.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        except OSError as e:
            QMessageBox.warning(self, "Folder error", str(e))

    def select(self, mode):
        if type(mode) is bool:
            mode = self.mode
        self.tabs.button(self.mode).setChecked(True)
        area, handle = self.monitors[self.display], None
        if mode == 0:
            if len(self.monitors) > 1:
                names = [
                    f"Display {i + 1}  •  {w} × {h}"
                    for i, (_, _, w, h) in enumerate(self.monitors)
                ]
                val, ok = QInputDialog.getItem(
                    self, "ScreenPro", "Select a display", names, self.display, False
                )
                if not ok:
                    return
                self.display = names.index(val)
                area = self.monitors[self.display]
            title = f"Display {self.display + 1}"
        elif mode == 1:
            items = windows.windows()
            if not items:
                QMessageBox.information(self, "Window", "Open a visible window first.")
                return
            names = [f"{i + 1}. {text[:65]}" for i, (text, h) in enumerate(items)]
            val, ok = QInputDialog.getItem(
                self,
                "ScreenPro",
                "Keep this window visible and unobstructed",
                names,
                0,
                False,
            )
            if not ok:
                return
            title, handle = items[names.index(val)]
            title = title[:19]
        else:
            screen = next(
                (
                    s
                    for s in QApplication.screens()
                    if (s.geometry().x(), s.geometry().y()) == area[:2]
                ),
                self.screen(),
            )
            dialog = Region(screen, area)
            self.hide()
            ok = dialog.exec()
            self.show()
            if not ok:
                return
            area = dialog.selection
            title = f"{area[2]} × {area[3]}"
        self.mode, self.area, self.handle = mode, area, handle
        self.source.setText(title + "  ▾")
        self.tabs.button(mode).setChecked(True)
        self.preview_focus = Focus(self.cfg)
        self.next_preview = 0

    def toggle(self):
        if self.worker:
            self.worker.stop.set()
            self.action.setEnabled(False)
            self.action.setText("Saving…")
            return
        self.worker = Worker(self.cfg.copy(), self.area, self.handle)
        self.worker.began.connect(self.began)
        self.worker.finished.connect(self.complete)
        for control in self.controls + list(self.video.values()):
            control.setEnabled(False)
        self.action.setText("■   Stop recording   (F9)")
        self.preview.setText("Starting…")
        self.status.setText("Press F9 to stop")
        if self.screen_grab:
            self.screen_grab.close()
            self.screen_grab = None
        self.showMinimized()
        QTimer.singleShot(350, self.worker.start)

    def stop_tray(self):
        if self.worker:
            self.toggle()

    def began(self, start):
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.started = start

    def complete(self):
        self.tray.hide()
        worker = self.worker
        self.worker = self.started = None
        for control in self.controls:
            control.setEnabled(True)
        self.action.setEnabled(True)
        self.action.setText("●   Start recording")
        self.refresh()
        if self.real_capture:
            self.screen_grab = mss.mss()
        self.showNormal()
        self.activateWindow()
        if worker.error:
            QMessageBox.warning(self, "Recording stopped", worker.error)
        elif worker.file:
            self.status.setText("Saved • " + worker.file.name)
        worker.deleteLater()

    def tick(self):
        t = perf_counter()
        key = windows.pressed(0x78) if self.worker else False
        if key and not self.f9 and self.worker and not self.worker.stop.is_set():
            self.toggle()
        self.f9 = key
        if self.worker and self.started and not self.isMinimized():
            sec = int(t - self.started)
            self.preview.setText(
                f"●   Recording    {sec // 60:02d}:{sec % 60:02d}    •    F9 to stop"
            )
        if (
            self.worker
            or not self.screen_grab
            or self.isMinimized()
            or not self.isVisible()
            or t < self.next_preview
            or QApplication.activeModalWidget()
        ):
            return
        # Preserve the motion state between preview ticks, just as in the encoder.
        self.next_preview = t + (1 / 12 if self.cfg["low"] else 1 / 32)
        try:
            box = windows.bounds(self.handle) if self.handle else self.area
            mouse = windows.pointer()
            focus = self.preview_focus
            focus.move(t, box, mouse)
            crop = focus.crop(t, box)
            _shot, image = screenshot(self.screen_grab, box)
            rect = self.preview.contentsRect()
            fit = min(rect.width() / crop[2], rect.height() / crop[3])
            dim = (max(1, round(crop[2] * fit)), max(1, round(crop[3] * fit)))
            small = render(image, dim, crop, box, focus, t, mouse)
            self.preview.setPixmap(QPixmap.fromImage(small))
        except Exception as e:  # noqa: BLE001 - report backend errors at thread boundary
            self.preview.setText(str(e))

    def closeEvent(self, event):
        if self.worker:
            event.ignore()
            self.toggle()
        elif self.screen_grab:
            self.screen_grab.close()


if __name__ == "__main__":
    windows.dpi()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(CSS)
    app.setWindowIcon(QIcon(str(LOGO)))
    main = Main()
    main.show()
    windows.exclude(main)
    sys.exit(app.exec())
