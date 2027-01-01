"""Stream time-aligned stereo AAC input blocks. Retain at most a short input history."""

from collections import deque
from time import perf_counter

import numpy as np

RATE = 48000
BLOCK = 1024
TONES = {
    "Soft pop": (690, 0.014),
    "Bright ping": (1520, 0.035),
    "Wood tap": (430, 0.009),
    "Tiny tick": (2400, 0.005),
}


def tone(name, pitch, volume):
    f, decay = TONES[name]
    t = np.arange(round(RATE * decay * 6)) / RATE
    phase = 2 * np.pi * f * pitch * t
    wave = np.sin(phase) + 0.22 * np.sin(phase * 2.12)
    return (
        wave * np.exp(-t / decay) * np.minimum(1, t * 1600) * volume * 0.006
    ).astype("float32")


class Mixer:
    def __init__(self, cfg):
        self.devices = []
        self.pa = None
        self.pending = deque()
        self.offset = 0
        self.effect = tone(cfg["sound"], cfg["pitch"], cfg["volume"])
        if cfg["system"] or cfg["mic"]:
            import pyaudiowpatch as pa

            self.pa = pa.PyAudio()
            try:
                if cfg["system"]:
                    self.open(pa, self.pa.get_default_wasapi_loopback())
                if cfg["mic"]:
                    self.open(pa, self.pa.get_default_input_device_info())
            except Exception as e:
                self.close()
                raise RuntimeError(
                    f"Audio device unavailable. Check Windows defaults or turn off its switch. {e}"
                ) from e

    def open(self, pa, info):
        rate = int(info["defaultSampleRate"])
        channels = int(info["maxInputChannels"])
        q = deque(maxlen=64)

        def callback(data, count, timing, status):
            if data:
                q.append((perf_counter() - count / rate, data))
            return None, pa.paContinue

        stream = self.pa.open(
            format=pa.paFloat32,
            channels=channels,
            rate=rate,
            input=True,
            input_device_index=info["index"],
            frames_per_buffer=round(rate * 0.02),
            stream_callback=callback,
        )
        self.devices.append((stream, q, channels, rate, [None]))

    def click(self, seconds, pan):
        gain = np.sqrt([1 - pan, pan]).astype("float32")
        self.pending.append((round(seconds * RATE), self.effect[:, None] * gain))

    def read(self, start):
        # Place buffers using their initial timestamp, then count samples to avoid jitter.
        for _, queue, channels, rate, clock in self.devices:
            while queue:
                at, raw = queue.popleft()
                data = np.frombuffer(raw, "<f4").reshape(-1, channels)[:, :2]
                if rate != RATE:
                    x = np.arange(round(len(data) * RATE / rate)) * rate / RATE
                    data = np.stack(
                        [np.interp(x, np.arange(len(data)), col) for col in data.T],
                        axis=1,
                    )
                tick = round((at - start) * RATE)
                if clock[0] is not None and abs(tick - clock[0]) < RATE * 0.055:
                    tick = clock[0]
                clock[0] = tick + len(data)
                self.pending.append(
                    (tick, data * (0.62 if len(self.devices) > 1 else 0.9))
                )

    def blocks(self, until, start, finish=False):
        self.read(start)
        target = round(until * RATE)
        while self.offset + BLOCK <= target or (finish and self.offset < target):
            end = min(target, self.offset + BLOCK)
            out = np.zeros((end - self.offset, 2), dtype="float32")
            for _ in range(len(self.pending)):
                tick, data = self.pending.popleft()
                a, b = max(self.offset, tick), min(end, tick + len(data))
                if a < b:
                    out[a - self.offset : b - self.offset] += data[a - tick : b - tick]
                if tick + len(data) > end:
                    self.pending.append((tick, data))
            yield self.offset, np.clip(out, -1, 1).T.copy()
            self.offset = end

    def close(self):
        for stream, *_ in self.devices:
            stream.close()
        if self.pa:
            self.pa.terminate()
