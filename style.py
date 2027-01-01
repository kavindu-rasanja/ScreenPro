from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

LOGO = Path(__file__).with_name("logo.svg")
PATHS = {
    "display": "M3 4h18v13H3z M12 17v4 M8 21h8",
    "window": "M3 4h18v16H3z M3 9h18 M6 6.5h1",
    "region": "M3 8V3h5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M3 12h.1 M12 3h.1 M21 12h.1 M12 21h.1",
    "folder": "M2 6q0-2 2-2h6l2 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z",
    "mic": "M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0z M5 11a7 7 0 0 0 14 0 M12 18v4 M9 22h6",
    "webcam": "M3 10a9 9 0 1 1 18 0a9 9 0 1 1-18 0 M9 10a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M6 22h12",
    "system": "M2 9h4l5-4v14l-5-4H2z M15 8q4 4 0 8 M18 5q7 7 0 14",
    "gear": "M9 4l1-2h4l1 2 2 1 2-.3 2 3.6-1.6 1.8v3.8l1.6 1.8-2 3.6-2-.3-2 1-1 2h-4l-1-2-2-1-2 .3-2-3.6 1.6-1.8v-3.8L3 8.3l2-3.6 2 .3z M8.5 12a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0-7 0",
    "focus": "M2 10a8 8 0 1 1 16 0a8 8 0 1 1-16 0 M16 16l6 6 M6 10h8 M10 6v8",
    "info": "M2 12a10 10 0 1 1 20 0a10 10 0 1 1-20 0 M12 11v6 M12 7v.4",
    "click": "M5 3l16 10-8 1 4 7-3 1-4-7-5 5z",
}
CSS = """
QWidget {color:#101c35;font:14px "Segoe UI"; background:#ffffff;}
QLabel {background:transparent}
#brand {font-size:22px;font-weight:700;letter-spacing:-1px}
#heading {font-size:23px;font-weight:700}
#muted {color:#50617b;font-size:12px}
#credit {font-size:12px;font-weight:600;color:#41577a}
#preview {background:#eaf2ff;border:1px solid #c5d9f4;border-radius:10px;color:#284673}
QPushButton,QComboBox,QDoubleSpinBox,#tile {border:1px solid #c4cede;border-radius:8px;padding:7px 10px;background:#fff;}
QPushButton:hover,QComboBox:hover {background:#f3f7ff;border-color:#88aaff}
QPushButton:checked {background:#e2efff;border-color:#1463ff;color:#004adc;font-weight:600}
QPushButton:disabled,QComboBox:disabled {color:#8793ab;background:#f5f7fb}
QComboBox::drop-down {border:none;width:26px}
QComboBox QAbstractItemView {selection-background-color:#e3efff;selection-color:#004adc}
#record {background:#ef3039;color:white;border:0;font-size:18px;font-weight:600}
#record:hover {background:#d82330}
#primary {background:#0959ec;color:white;border:0;padding:10px 19px;font-weight:600}
#primary:hover {background:#0146c9}
#nav {text-align:left;border:none;padding:12px;background:transparent}
#nav:checked {background:#dceaff;color:#064fdc}
#nav:hover {background:#e8f1ff}
#side {background:#f6f9ff;border-right:1px solid #dde6f4}
QSlider::groove:horizontal {height:5px;background:#d9e5f8;border-radius:2px}
QSlider::sub-page:horizontal {background:#1763ff}
QSlider::handle:horizontal {background:#135bfb;width:16px;margin:-6px 0;border-radius:8px}
"""


def icon(key):
    result = QIcon()
    for state, color in [(QIcon.Off, "#152644"), (QIcon.On, "#075aff")]:
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" d="{PATHS[key]}"/></svg>'
        pix = QPixmap(64, 64)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        QSvgRenderer(svg.encode()).render(p)
        p.end()
        result.addPixmap(pix, QIcon.Normal, state)
    return result


def label(title, name=""):
    obj = QLabel(title)
    obj.setObjectName(name)
    return obj


def button(title, action=None, key=None, name=""):
    obj = QPushButton(title)
    obj.setCursor(Qt.PointingHandCursor)
    obj.setObjectName(name)
    if key:
        obj.setIcon(icon(key))
        obj.setIconSize(QSize(21, 21))
    if action:
        obj.clicked.connect(action)
    return obj


class DropDown(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        from PySide6.QtGui import QPen

        p.setPen(QPen(QColor("#485977"), 1.6))
        x, y = self.width() - 17, self.height() // 2
        p.drawLine(x - 5, y - 2, x, y + 3)
        p.drawLine(x, y + 3, x + 5, y - 2)
        p.end()


def combo(choices, current):
    obj = DropDown()
    obj.addItems([str(c) for c in choices])
    obj.setCurrentText(str(current))
    return obj


def row(*widgets):
    layout = QHBoxLayout()
    layout.setSpacing(10)
    for w in widgets:
        if w is None:
            layout.addStretch()
        else:
            layout.addWidget(w)
    return layout


class Switch(QCheckBox):
    def __init__(self, on, title):
        super().__init__()
        self.setFixedSize(39, 24)
        self.setChecked(on)
        self.setAccessibleName(title)
        self.setCursor(Qt.PointingHandCursor)

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#075eff" if self.isChecked() else "#a7b4c8"))
        p.drawRoundedRect(QRectF(1, 2, 37, 20), 10, 10)
        p.setBrush(Qt.white)
        p.drawEllipse(QRectF(20 if self.isChecked() else 3, 4, 16, 16))
        if self.hasFocus():
            p.setPen(QColor("#234abb"))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(0, 1, 39, 22), 11, 11)
        p.end()


def device(key, title, switch):
    tile = QWidget()
    tile.setObjectName("tile")
    glyph = QLabel()
    glyph.setPixmap(icon(key).pixmap(20, 20))
    line = row(glyph, label(title), None, switch)
    line.setSpacing(6)
    line.setContentsMargins(10, 6, 10, 6)
    tile.setLayout(line)
    return tile
