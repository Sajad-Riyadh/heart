"""Play a 13-second multilingual text heart. Space replays, F11 toggles fullscreen."""

import math
import tkinter as tk
from dataclasses import dataclass
from time import perf_counter
from tkinter import font as tkfont

from heart_layout import CUES, Cue


DESIGN_SIZE = 800
ANIMATION_DURATION = 13.0
FRAME_RATE = 60
RISE_DURATION = 0.42
GLINT_RADIUS = 0.24
RED = (247, 77, 73)
LIT_RED = (255, 161, 151)
HALO = ((-2, 0, 0.055), (2, 0, 0.055), (0, -2, 0.055), (0, 2, 0.055),
        (-1, -1, 0.13), (1, -1, 0.13), (-1, 1, 0.13), (1, 1, 0.13))


def ink(opacity, light=0.0):
    channels = (round((base + (hot - base) * light) * opacity)
                for base, hot in zip(RED, LIT_RED))
    return "#%02x%02x%02x" % tuple(channels)


def glint_at(seconds, peaks):
    for peak_ms in peaks:
        distance = abs(seconds - peak_ms / 1000)
        if distance < GLINT_RADIUS:
            return 0.5 + 0.5 * math.cos(math.pi * distance / GLINT_RADIUS)
    return 0.0


@dataclass
class Lettering:
    cue: Cue
    tag: str
    face: int
    trail: int
    halo: tuple[int, ...]
    offset: float = 0.0
    appearance: tuple[float, float] | None = None


class LoveHeart:
    def __init__(self, root):
        self.root = root
        root.title("Love Heart")
        root.geometry(f"{DESIGN_SIZE}x{DESIGN_SIZE}")
        root.minsize(500, 500)
        self.canvas = tk.Canvas(root, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        families = tkfont.families(root)
        family = "Arial" if "Arial" in families else tkfont.nametofont("TkDefaultFont").actual("family")
        self.fonts = [tkfont.Font(root, family=family, size=-size, weight="bold")
                      for size in range(10, 20)]
        self.labels = []
        self.started_at = None
        self.job = None
        self.canvas.bind("<Configure>", self.resize)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<Motion>", self.hover)
        root.bind("<space>", self.play)
        root.bind("<F11>", lambda event: root.attributes("-fullscreen", not root.attributes("-fullscreen")))
        root.bind("<Escape>", lambda event: root.destroy())

    def resize(self, event):
        first_draw = not self.labels
        self.scale = min(event.width, event.height) / DESIGN_SIZE
        self.origin = (event.width / 2, event.height / 2 + 28 * self.scale)
        for size, font in enumerate(self.fonts, start=10):
            font.configure(size=-max(1, round(size * self.scale)))

        self.canvas.delete("all")
        self.labels.clear()
        widths = {}
        is_windows = self.root.tk.call("tk", "windowingsystem") == "win32"
        for index, cue in enumerate(CUES):
            # Explicit visual forms handle the right-to-left phrase on Windows Tk.
            text = "\u202dﻚﺒﺣﺃ\u202c" if is_windows and cue.text == "أحبك" else cue.text
            if text not in widths:
                widths[text] = [(font, font.measure(text)) for font in reversed(self.fonts)]
            font = next((font for font, width in widths[text]
                         if width <= cue.width * self.scale), self.fonts[0])
            x = self.origin[0] + cue.x * self.scale
            y = self.origin[1] + cue.y * self.scale
            tag = f"phrase{index}"
            options = dict(text=text, font=font, state="hidden")
            halo = tuple(self.canvas.create_text(x + dx * self.scale, y + dy * self.scale,
                                                 tags=(tag, "halo"), **options)
                         for dx, dy, _ in HALO)
            trail = self.canvas.create_text(x, y + 3 * self.scale, tags=(tag, "trail"), **options)
            face = self.canvas.create_text(x, y, tags=(tag, "face"), **options)
            self.labels.append(Lettering(cue, tag, face, trail, halo))
        self.canvas.tag_lower("halo")
        self.canvas.tag_lower("trail")
        if first_draw:
            self.job = self.root.after_idle(self.play)
        elif self.started_at is not None:
            self.draw_frame(perf_counter() - self.started_at)

    def draw_frame(self, seconds):
        for label in self.labels:
            age = seconds - label.cue.start_ms / 1000
            if age < 0:
                if label.appearance is not None:
                    self.canvas.itemconfigure(label.tag, state="hidden")
                    label.appearance = None
                continue

            progress = min(1.0, age / RISE_DURATION)
            eased = progress * progress * (3 - 2 * progress)
            arrival = math.sin(math.pi * eased ** 2) ** 2 if progress < 1 else 0.0
            light = max(arrival, glint_at(seconds, label.cue.glints_ms))
            if label.appearance == (eased, light):
                continue
            if label.appearance is None:
                self.canvas.itemconfigure(label.tag, state="normal")
            label.appearance = (eased, light)

            offset = 7 * (1 - eased) * self.scale
            if offset != label.offset:
                self.canvas.move(label.tag, 0, offset - label.offset)
                label.offset = offset
            resting = label.cue.brightness / 100
            opacity = eased * (resting + (1 - resting) * light)
            self.canvas.itemconfigure(label.face, fill=ink(opacity, light))
            for item, (_, _, strength) in zip(label.halo, HALO):
                self.canvas.itemconfigure(item, fill=ink(strength * opacity * (1 + 1.8 * light)))
            if progress < 1:
                self.canvas.itemconfigure(label.trail, state="normal", fill=ink(0.48 * eased * (1 - eased)))
            else:
                self.canvas.itemconfigure(label.trail, state="hidden")

    def animate(self):
        seconds = perf_counter() - self.started_at
        self.draw_frame(min(seconds, ANIMATION_DURATION))
        self.job = None
        if seconds < ANIMATION_DURATION:
            deadline = min(ANIMATION_DURATION, (math.floor(seconds * FRAME_RATE) + 1) / FRAME_RATE)
            delay = max(1, math.ceil((self.started_at + deadline - perf_counter()) * 1000))
            self.job = self.root.after(delay, self.animate)

    def play(self, event=None):
        if not self.labels:
            return
        if self.job is not None:
            self.root.after_cancel(self.job)
        self.started_at = perf_counter()
        self.animate()

    def contains(self, event):
        x = (event.x - self.origin[0]) / self.scale
        y = (event.y - self.origin[1]) / self.scale
        return any(abs(y - cue.y) <= 11.5 and abs(x - cue.x) <= cue.width / 2 + 6 for cue in CUES)

    def hover(self, event):
        self.canvas.configure(cursor="hand2" if self.contains(event) else "")

    def click(self, event):
        if self.contains(event):
            self.play()


def main():
    root = tk.Tk()
    LoveHeart(root)
    root.mainloop()


if __name__ == "__main__":
    main()
