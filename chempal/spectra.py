"""Illustrative electronic transitions and UV-visible absorption bands."""
from dataclasses import dataclass
from math import isfinite

import numpy as np
from manim import (
    Arrow, Create, Dot, DOWN, FadeIn, LEFT, Line, MoveAlongPath, RIGHT,
    Text, UP, VGroup,
)

from ._compat import curve, layer
from .drawing import DEFAULT, _Draw, xyz

TRANSITIONS = {
    "LMCT": ("Ligand donor", "Metal acceptor", "#57DFCB"),
    "MLCT": ("Metal donor", "Ligand π*", "#BC9EFF"),
    "d-d": ("Metal t₂g", "Metal eg", "#FFBD78"),
}


@dataclass(frozen=True)
class Band:
    """Gaussian band with center and standard deviation in nm, relative peak height."""

    kind: str
    wavelength: float
    sigma: float
    height: float

    def __post_init__(self):
        if self.kind not in TRANSITIONS:
            raise ValueError(f"Use a transition from {tuple(TRANSITIONS)}")
        if not all(isfinite(x) and x > 0 for x in (self.wavelength, self.sigma, self.height)):
            raise ValueError("Band center, width and height must be positive and finite")

    def absorbance(self, nm):
        return self.height * np.exp(-0.5 * ((np.asarray(nm) - self.wavelength) / self.sigma)**2)


class AbsorptionSpectrum(VGroup):
    """Sum of user-defined absorption bands. No automatic spectral assignments."""

    def __init__(self, bands, *, limits=(200, 800), width=7.4, height=3.3, theme=DEFAULT):
        super().__init__()
        self.bands = tuple(bands)
        lo, hi = limits
        if (not self.bands or lo >= hi or width <= 0 or height <= 0
                or any(not lo <= b.wavelength <= hi for b in self.bands)):
            raise ValueError("Use positive dimensions and at least one band inside the wavelength range")
        wavelengths = np.unique(np.r_[np.linspace(lo, hi, 601), [b.wavelength for b in self.bands]])
        data = self.absorbance(wavelengths)
        ymax = max(data) * 1.2

        def pos(nm, y):
            return xyz((width * ((nm-lo) / (hi-lo) - 0.5), height * (y / ymax - 0.5)))

        origin = pos(lo, 0)
        font = dict(font_size=17, font=theme.font, color=theme.bond)
        self.axes = VGroup(Line(origin, pos(hi, 0), stroke_width=2, color=theme.bond),
                           Line(origin, origin + height * UP, stroke_width=2, color=theme.bond))
        for nm in np.linspace(lo, hi, 5):
            p = pos(nm, 0)
            self.axes.add(Line(p, p + 0.08 * DOWN, color=theme.bond, stroke_width=2),
                          Text(f"{nm:g}", **font).next_to(p, DOWN, buff=0.16))
        self.axes.add(Text("Wavelength (nm)", **font).next_to(self.axes, DOWN, buff=0.18))
        self.axes.add(Text("Absorbance (a.u.)", **font).rotate(np.pi/2)
                      .next_to(self.axes[1], LEFT, buff=0.25))
        self.curve = curve(stroke_width=3.6, stroke_color=theme.ink)
        self.curve.set_points_as_corners([pos(nm, y) for nm, y in zip(wavelengths, data)])
        self.peaks = VGroup()
        for b in self.bands:
            color = TRANSITIONS[b.kind][2]
            dot = Dot(pos(b.wavelength, self.absorbance(b.wavelength)), radius=0.07, color=color)
            label = Text(b.kind, font_size=19, color=color, font=theme.font).next_to(dot, UP, buff=0.13)
            self.peaks.add(VGroup(dot, label))
        self.add(self.axes, self.curve, self.peaks)

    def absorbance(self, nm):
        return sum(b.absorbance(nm) for b in self.bands)

    def draw(self):
        return _Draw(self, FadeIn(self.axes), Create(self.curve), FadeIn(self.peaks))


class ElectronicTransition(VGroup):
    """A one-electron excitation between schematic donor and acceptor levels."""

    def __init__(self, kind, *, gap=2.25, theme=DEFAULT):
        super().__init__()
        if kind not in TRANSITIONS or gap <= 0:
            raise ValueError("Choose LMCT, MLCT or d-d and a positive gap")
        low, high, color = TRANSITIONS[kind]
        for sign, label in [(-1, low), (1, high)]:
            p = sign * UP * gap / 2
            line = Line(p - 1.24 * RIGHT, p + 1.24 * RIGHT, color=theme.ink, stroke_width=3)
            title = Text(label, color=theme.ink, font=theme.font, font_size=22)
            self.add(line, title.next_to(line, sign * UP, buff=0.32))
        self.path = Arrow(gap / 2 * DOWN + UP * 0.16, gap / 2 * UP + UP * 0.16,
                          color=color, stroke_width=3, buff=0, tip_length=0.16)
        self.electron = layer(Dot(self.path.get_start(), color=theme.electron, radius=0.098), 5)
        self.add(self.path, self.electron)

    def excite(self, **kwargs):
        # Arrow's shaft ends at the base of its tip. Travel all the way to the tip.
        track = Line(self.path.get_start(), self.path.get_end())
        return MoveAlongPath(self.electron, track, **kwargs)
