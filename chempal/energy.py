"""Qualitative reaction-coordinate diagrams."""
import numpy as np
from manim import (
    DOWN, LEFT, RIGHT, UP, Arrow, Create, Dot, FadeIn, MoveAlongPath,
    Text, VGroup,
)

from ._compat import curve, layer
from .drawing import DEFAULT, _Draw, xyz


class EnergyProfile(VGroup):
    """Smooth curve through relative energies with horizontal tangents at each level."""

    def __init__(self, levels, labels=None, *, width=9, height=3.6, theme=DEFAULT,
                 y_label="Energy", x_label="Reaction coordinate"):
        super().__init__()
        levels = np.asarray(levels, dtype=float)
        if levels.ndim != 1 or len(levels) < 2 or not np.isfinite(levels).all():
            raise ValueError("Supply at least two finite energy levels")
        if labels is not None and len(labels) != len(levels):
            raise ValueError("Supply one label per energy level")
        if width <= 1.5 or height <= 1:
            raise ValueError("Profile is too small for the axes")
        opts = dict(color=theme.bond, buff=0, tip_length=0.16, stroke_width=2)
        origin = xyz((-width / 2, -height / 2))
        x = Arrow(origin, origin + width * RIGHT, **opts)
        y = Arrow(origin, origin + height * UP, **opts)
        font = dict(font_size=20, color=theme.ink, font=theme.font)
        self.axes = VGroup(x, y, Text(x_label, **font).next_to(x, DOWN, buff=0.23),
                           Text(y_label, **font).rotate(np.pi / 2).next_to(y, LEFT, buff=0.23))
        inset = min(1.2, width * 0.2)
        xs = np.linspace(-width / 2 + inset, width / 2 - inset, len(levels))
        ys = (levels - (levels.max() + levels.min()) / 2) * (height - 1.0) / (np.ptp(levels) or 1)
        points = [xyz(p) for p in zip(xs, ys)]
        self.curve = curve(stroke_color=theme.accent, stroke_width=4)
        self.curve.start_new_path(points[0])
        for a, b in zip(points, points[1:]):
            handle = RIGHT * (b[0] - a[0]) * 0.45
            self.curve.add_cubic_bezier_curve_to(a + handle, b - handle, b)
        self.labels = VGroup()
        if labels is not None:
            for i, (text, p) in enumerate(zip(labels, points)):
                if text:
                    valley = 0 < i < len(points) - 1 and ys[i] < min(ys[i-1], ys[i+1])
                    direction = DOWN if valley and ys[i] > -height / 2 + 0.68 else UP
                    label = Text(text, **font).next_to(p, direction, buff=0.23)
                    if i == 0:
                        label.shift(LEFT * label.width * 0.27)
                    if i == len(points) - 1:
                        label.shift(RIGHT * label.width * 0.27)
                    self.labels.add(label)
        self.marker = layer(Dot(points[0], radius=0.092, color=theme.electron), 4)
        self.add(self.axes, self.curve, self.labels, self.marker)

    def draw(self):
        return _Draw(self, FadeIn(self.axes), Create(self.curve),
                     FadeIn(self.labels), FadeIn(self.marker))

    def trace(self, **kwargs):
        return MoveAlongPath(self.marker, self.curve, **kwargs)
