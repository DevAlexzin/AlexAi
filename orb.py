"""Esfera animada de AlexAi."""

from math import cos, pi, sin, sqrt, tau
from tkinter import Canvas


def mix(start, end, amount):
    channels = (round(a + (b - a) * amount) for a, b in zip(start, end))
    return "#" + "".join(f"{value:02x}" for value in channels)


class Orb(Canvas):
    def __init__(self, parent, background):
        super().__init__(parent, height=265, background=background, highlightthickness=0)
        self.background_rgb = tuple(int(background[i:i + 2], 16) for i in (1, 3, 5))
        self.phase = 0.0
        self.energy = 0.0
        self.halo = [self.create_oval(0, 0, 0, 0, outline="") for _ in range(22)]
        self.rim = self.create_oval(0, 0, 0, 0, outline="", width=1.5)
        self.core = [self.create_oval(0, 0, 0, 0, outline="") for _ in range(35)]
        self.threads = [
            self.create_line(0, 0, 0, 0, width=1.2, smooth=True, capstyle="round")
            for _ in range(12)
        ]

    def draw(self, state, level):
        width, height = self.winfo_width(), self.winfo_height()
        if min(width, height) < 20:
            return
        paused = state == "paused"
        target = level if state in ("listening", "standby") else (0.58 if state == "speaking" else 0.25)
        self.energy += ((0 if paused else target) - self.energy) * 0.24
        energy = self.energy
        if not paused:
            self.phase = (self.phase + 0.055 + energy * 0.15) % tau
        cx, cy = width / 2, height / 2
        radius = min(height * 0.33, width * 0.26) * (1 + energy * 0.15)
        rim = (50, 72, 108) if paused else (49, 115, 244)
        outer = (13, 24, 43) if paused else (13, 40, 116)
        inner = (32, 47, 70) if paused else (16, 105, 231)
        for index, shape in enumerate(self.halo):
            fraction = index / len(self.halo)
            span = radius * (1.48 - fraction * 0.48)
            self.coords(shape, cx - span, cy - span, cx + span, cy + span)
            self.itemconfigure(shape, fill=mix(self.background_rgb, rim, fraction ** 2 * (0.21 + energy * 0.1)))
        self.coords(self.rim, cx - radius, cy - radius, cx + radius, cy + radius)
        self.itemconfigure(self.rim, fill=mix(outer, rim, 0.5), outline=mix(self.background_rgb, rim, 0.85))
        for index, shape in enumerate(self.core):
            fraction = index / len(self.core)
            span = radius * (0.975 - fraction * 0.94)
            x = cx - radius * fraction * 0.18
            y = cy - radius * fraction * 0.27
            self.coords(shape, x - span, y - span, x + span, y + span)
            self.itemconfigure(shape, fill=mix(outer, inner, fraction ** 0.8))
        for index, shape in enumerate(self.threads):
            fraction = index / (len(self.threads) - 1)
            points = []
            for step in range(43):
                x = 1.86 * step / 42 - 0.93
                edge = sqrt(1 - x * x)
                turn = self.phase + fraction * 1.6
                wave = sin(x * pi * (1.22 + energy * 0.28) + turn)
                sweep = (fraction - 0.5) * 1.02 + wave * (0.28 + 0.27 * energy)
                sweep += 0.12 * cos(x * pi * 2 - self.phase * 2)
                points.extend((cx + radius * x, cy + radius * edge * sweep))
            light = (123, 158, 204) if paused else (143, 227, 255)
            self.coords(shape, *points)
            self.itemconfigure(shape, fill=mix(rim, light, (sin(fraction * pi) ** 2) * (0.85 + energy * 0.15)))
