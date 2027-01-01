"""Physical screen coordinates. Only mouse buttons and the F9 shortcut are polled."""

import ctypes as c
import os
import threading
import time
from collections import deque
from ctypes import wintypes as w

if os.name == "nt":
    user = c.WinDLL("user32")
    user.GetForegroundWindow.restype = w.HWND
    user.GetAsyncKeyState.restype = c.c_short
    user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
    user.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
    user.ClientToScreen.argtypes = [w.HWND, c.POINTER(w.POINT)]
    user.IsIconic.argtypes = [w.HWND]
    user.IsWindowVisible.argtypes = [w.HWND]
    user.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
    user.SetWindowDisplayAffinity.argtypes = [w.HWND, w.DWORD]


def dpi():
    if os.name == "nt":
        user.SetProcessDpiAwarenessContext(c.c_void_p(-4))


def exclude(widget):
    if os.name == "nt":
        user.SetWindowDisplayAffinity(int(widget.winId()), 0x11)


def pressed(code):
    return os.name == "nt" and bool(user.GetAsyncKeyState(code) & 0x8000)


def pointer():
    p = w.POINT()
    if user.GetCursorPos(c.byref(p)):
        return p.x, p.y


def bounds(hwnd):
    r = w.RECT()
    if (
        not user.IsWindowVisible(hwnd)
        or user.IsIconic(hwnd)
        or not user.GetWindowRect(hwnd, c.byref(r))
    ):
        raise RuntimeError("Selected window was minimized or closed.")
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def windows():
    items = []
    if os.name != "nt":
        return items

    @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(h, unused):
        pid = w.DWORD()
        user.GetWindowThreadProcessId(h, c.byref(pid))
        title = c.create_unicode_buffer(512)
        if pid.value != os.getpid() and user.GetWindowTextW(h, title, 512):
            try:
                if min(bounds(h)[2:]) >= 80:
                    items.append((title.value, h))
            except RuntimeError:
                pass
        return True

    user.EnumWindows(visit, 0)
    return items


class GUIInfo(c.Structure):
    _fields_ = (
        [("size", w.DWORD), ("flags", w.DWORD)]
        + [
            (key, w.HWND)
            for key in ("active", "focus", "capture", "menu", "move", "caret")
        ]
        + [("rect", w.RECT)]
    )


def caret_point():
    info = GUIInfo()
    info.size = c.sizeof(info)
    if user.GetGUIThreadInfo(0, c.byref(info)) and info.caret:
        r = info.rect
        p = w.POINT(r.left, (r.top + r.bottom) // 2)
        if user.ClientToScreen(info.caret, c.byref(p)):
            return p.x, p.y


def accessible_caret(auto):
    # Geometry only. Never request a text range's contents.
    focus = auto.GetFocusedControl()
    if focus and not focus.IsPassword:
        pattern = focus.GetPattern(auto.PatternId.TextPattern)
        if pattern:
            selection = pattern.GetSelection()
            if selection:
                rects = selection[-1].GetBoundingRectangles()
                if rects:
                    r = rects[-1]
                    return int(r.right), int((r.top + r.bottom) / 2)


class Tracking:
    def __init__(self, stop, typing):
        self.events = deque(maxlen=256)
        self.stop = stop
        threading.Thread(target=self.mouse, daemon=True).start()
        if typing:
            threading.Thread(target=self.caret, daemon=True).start()

    def mouse(self):
        keys = (1, 2, 4, 5, 6)
        before = {k for k in keys if pressed(k)}
        while not self.stop.wait(0.008):
            down = {k for k in keys if pressed(k)}
            if down - before:
                self.events.append((time.perf_counter(), "click", pointer()))
            before = down

    def caret(self):
        ole = c.windll.ole32
        ole.CoInitialize(None)
        try:
            self.follow()
        finally:
            ole.CoUninitialize()

    def follow(self):
        auto = None
        old = None
        while not self.stop.wait(0.075):
            pos = caret_point()
            if pos is None:
                try:
                    if auto is None:
                        import uiautomation as auto
                    pos = accessible_caret(auto)
                except Exception:  # noqa: BLE001 - accessibility providers can disappear
                    pos = None
            if pos and old and pos != old:
                self.events.append((time.perf_counter(), "type", pos))
            old = pos


def small_memory():
    if os.name == "nt":
        kb = c.c_ulonglong()
        if c.windll.kernel32.GetPhysicallyInstalledSystemMemory(c.byref(kb)):
            return kb.value <= 2 * 1024 * 1024
    return False
