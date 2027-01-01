"""Generate the multi-size Windows icon from SVG and package a Windows folder."""

import os
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


def make_icon():
    svg = QSvgRenderer("logo.svg")
    if not svg.isValid():
        raise ValueError("Invalid logo.svg")
    icon = QImage(256, 256, QImage.Format_ARGB32)
    icon.fill(0)
    painter = QPainter(icon)
    svg.render(painter)
    painter.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    icon.save(buf, "PNG")
    Path("build").mkdir(exist_ok=True)
    with Image.open(BytesIO(bytes(buf.data()))) as img:
        img.save(
            "build/ScreenPro.ico",
            sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)],
        )


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    if sys.platform != "win32":
        sys.exit("Build on Windows 10/11 x64.")
    import av
    import comtypes.client
    import PyInstaller.__main__

    av.codec.Codec("libx264", "w")
    av.codec.Codec("aac", "w")
    comtypes.client.GetModule("UIAutomationCore.dll")
    make_icon()
    libs = Path(av.__file__).resolve().parent.parent / "av.libs"
    PyInstaller.__main__.run(
        [
            "--clean",
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--noupx",
            "--name=ScreenPro",
            "--icon=build/ScreenPro.ico",
            "--add-data=logo.svg;.",
            "--add-binary=" + str(libs / "*.dll") + ";av.libs",
            "--collect-all=av",
            "--collect-all=uiautomation",
            "--collect-submodules=comtypes.gen",
            "--hidden-import=PySide6.QtSvg",
            "--hidden-import=pyaudiowpatch",
            "--hidden-import=cv2",
            "--exclude-module=tkinter",
            "main.py",
        ]
    )
