import io
import wave

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from recorder import CREDIT, DEFAULTS, RATIOS
from sound import RATE, TONES, tone
from style import Switch, button, combo, label, row

RES = ["480p", "720p", "1080p", "1440p", "2160p"]
FPS = [15, 24, 30, 60]
QUALITY = ["Economy", "Balanced", "High", "Ultra"]


class Settings(QDialog):
    def __init__(self, parent, cfg):
        super().__init__(parent)
        self.setWindowTitle("ScreenPro   /   Settings")
        self.setWindowFlags(
            Qt.Dialog
            | Qt.WindowTitleHint
            | Qt.WindowCloseButtonHint
            | Qt.CustomizeWindowHint
        )
        self.setFixedSize(660, 480)
        self.cfg = cfg.copy()
        self.fields = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 14)
        body = QHBoxLayout()
        root.addLayout(body, 1)
        side = QWidget()
        side.setObjectName("side")
        side.setFixedWidth(178)
        nav = QVBoxLayout(side)
        nav.setContentsMargins(12, 18, 12, 12)
        nav.addWidget(label("  Settings", "brand"))
        nav.addSpacing(15)
        body.addWidget(side)
        self.stack = QStackedWidget()
        body.addWidget(self.stack)
        self.group = QButtonGroup(self)
        for i, (title, key) in enumerate(
            [
                ("Video", "display"),
                ("Auto zoom", "focus"),
                ("Click sound", "click"),
                ("General", "gear"),
                ("About", "info"),
            ]
        ):
            b = button("  " + title, key=key, name="nav")
            b.setCheckable(True)
            self.group.addButton(b, i)
            nav.addWidget(b)
            if not i:
                b.setChecked(True)
            page = QWidget()
            self.stack.addWidget(page)
            self.layout_page = QVBoxLayout(page)
            layout = self.layout_page
            layout.setContentsMargins(21, 20, 28, 10)
            layout.setSpacing(11)
            layout.addWidget(label(title, "heading"))
            layout.addSpacing(4)
            if i == 0:
                self.choice("Aspect ratio", "ratio", list(RATIOS))
                self.choice("Resolution", "resolution", RES)
                self.choice("Frame rate (FPS)", "fps", FPS)
                self.choice("Quality", "quality", QUALITY)
                self.toggle("Show cursor and click ring", "cursor")
                self.toggle("Low memory mode", "low")
                self.fields["low"].toggled.connect(self.lock)
                self.lock()
                self.note(
                    "Low memory mode overrides video settings with 480p, 15 FPS and Economy. Output is H.264 MP4."
                )
            elif i == 1:
                layout.setSpacing(7)
                self.toggle("Follow mouse", "follow")
                self.toggle("Zoom while moving", "move_zoom")
                self.fields["follow"].toggled.connect(
                    self.fields["move_zoom"].setEnabled
                )
                self.fields["move_zoom"].setEnabled(cfg["follow"])
                self.toggle("Zoom on mouse click", "zoom")
                self.toggle("Follow typing cursor", "typing")
                self.spin("Magnification", "scale", 1.2, 4, 0.1, " ×")
                self.spin("Hold after last action", "hold", 0.5, 15, 0.5, " s")
                self.speed("Zoom speed", "zoom_speed")
                self.speed("Follow speed", "pan_speed")
                self.note(
                    "100% is the default. Lower values ease in more slowly. Typing takes priority until the hold ends or you click."
                )
            elif i == 2:
                self.toggle("Add clicks to video", "clicks")
                self.choice("Sound", "sound", list(TONES))
                self.spin("Pitch", "pitch", 0.5, 2, 0.1, " ×")
                vol = QSlider(Qt.Horizontal)
                vol.setRange(0, 100)
                val = label("")
                vol.valueChanged.connect(lambda v, target=val: target.setText(f"{v}%"))
                vol.setValue(cfg["volume"])
                val.setText(str(cfg["volume"]) + "%")
                self.fields["volume"] = vol
                layout.addLayout(row(label("Volume"), vol, val))
                layout.addWidget(button("Preview sound", self.listen, "system"))
                self.note(
                    "Clicks pan left or right with their screen position. The sound is added to the video, even with both audio inputs off."
                )
            elif i == 3:
                self.note("Save recordings to")
                self.dest = label(cfg["folder"])
                self.dest.setWordWrap(True)
                layout.addWidget(self.dest)
                layout.addWidget(button("Choose folder", self.folder, "folder"))
                self.note(
                    "Press F9 to stop a recording from another app. The recorder minimizes when capture starts."
                )
            else:
                layout.addWidget(label("ScreenPro   1.3.1", "brand"))
                layout.addWidget(label(CREDIT, "credit"))
                self.note(
                    "Windows desktop recorder • H.264 / AAC\nBuilt with PySide6, PyAV, FFmpeg and MSS."
                )
            layout.addStretch()
        nav.addStretch()
        self.group.idClicked.connect(self.stack.setCurrentIndex)
        foot = row(
            button("Reset defaults", self.reset),
            None,
            button("Cancel", self.reject),
            button("Save changes", self.accept, name="primary"),
        )
        foot.setContentsMargins(15, 7, 19, 0)
        root.addLayout(foot)

    def lock(self):
        for key in ("resolution", "fps", "quality"):
            self.fields[key].setEnabled(not self.fields["low"].isChecked())

    def note(self, text):
        info = label(text, "muted")
        info.setWordWrap(True)
        self.layout_page.addWidget(info)

    def field(self, title, key, widget):
        self.fields[key] = widget
        self.layout_page.addLayout(row(label(title), None, widget))

    def choice(self, title, key, options):
        item = combo(options, self.cfg[key])
        item.setFixedWidth(166)
        self.field(title, key, item)

    def toggle(self, title, key):
        self.field(title, key, Switch(self.cfg[key], title))

    def speed(self, title, key):
        slider = QSlider(Qt.Horizontal)
        slider.setAccessibleName(title)
        slider.setRange(25, 250)
        slider.setSingleStep(5)
        slider.setPageStep(25)
        slider.setFixedWidth(190)
        value = label("")
        value.setFixedWidth(49)
        slider.valueChanged.connect(lambda v: value.setText(f"{v}%"))
        slider.setValue(self.cfg[key])
        value.setText(f"{slider.value()}%")
        self.fields[key] = slider
        self.layout_page.addLayout(row(label(title), None, slider, value))

    def spin(self, title, key, lo, hi, step, suffix):
        item = QDoubleSpinBox()
        item.setRange(lo, hi)
        item.setSingleStep(step)
        item.setDecimals(1)
        item.setSuffix(suffix)
        item.setValue(self.cfg[key])
        item.setFixedWidth(94)
        item.setButtonSymbols(QDoubleSpinBox.NoButtons)
        less = button("−", item.stepDown)
        more = button("+", item.stepUp)
        less.setFixedWidth(36)
        more.setFixedWidth(36)
        less.setAutoRepeat(True)
        more.setAutoRepeat(True)
        less.setAccessibleName("Decrease " + title)
        more.setAccessibleName("Increase " + title)
        self.fields[key] = item
        self.layout_page.addLayout(row(label(title), None, less, item, more))

    def folder(self):
        dest = QFileDialog.getExistingDirectory(
            self, "Save recordings", self.dest.text()
        )
        if dest:
            self.dest.setText(dest)

    def values(self):
        out = dict(self.cfg, folder=self.dest.text())
        for key, widget in self.fields.items():
            if isinstance(widget, Switch):
                out[key] = widget.isChecked()
            elif hasattr(widget, "value"):
                out[key] = widget.value()
            else:
                out[key] = type(DEFAULTS[key])(widget.currentText())
        return out

    def reset(self):
        for key, item in self.fields.items():
            if isinstance(item, Switch):
                item.setChecked(DEFAULTS[key])
            elif hasattr(item, "setValue"):
                item.setValue(DEFAULTS[key])
            else:
                item.setCurrentText(str(DEFAULTS[key]))
        self.dest.setText(DEFAULTS["folder"])

    def listen(self):
        import winsound

        cfg = self.values()
        data = tone(cfg["sound"], cfg["pitch"], cfg["volume"])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as f:
            f.setparams((1, 2, RATE, 0, "NONE", ""))
            f.writeframes((data * 32767).astype(np.int16).tobytes())
        winsound.PlaySound(buf.getvalue(), winsound.SND_MEMORY)
