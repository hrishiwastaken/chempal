"""Visual annotations for polarization, intermolecular forces and delocalization."""
from weakref import ref

import numpy as np
from manim import (
    Arrow, Create, Dot, FadeIn, Line, Text, VGroup, UpdateFromAlphaFunc,
)

from ._compat import layer
from .drawing import DEFAULT, ElectronArrow, _Draw, normalized, perpendicular
from .model import Flow, Site, atom


def _site(value):
    return atom(value) if isinstance(value, str) else value


def _anchors(diagram, first, second):
    a, b = diagram.anchor(first), diagram.anchor(second)
    if np.linalg.norm(b - a) < 1e-6:
        return a, a
    left, right = diagram.anchor(first, toward=b), diagram.anchor(second, toward=a)
    if (right - left) @ (b - a) <= 0:
        center = (a + b) / 2
        return center, center
    return left, right


class _Annotation(VGroup):
    def __init__(self, diagram, theme):
        super().__init__()
        self._diagram = ref(diagram)
        self.theme = theme or diagram.theme
        layer(self, 8)

    def _listen(self):
        layer(self, 8)
        self.add_updater(self._update, call_updater=True)

    @staticmethod
    def _update(annotation):
        diagram = annotation._diagram()
        if diagram is not None:
            annotation._reposition(diagram)

    def _text(self, label, color, size=25):
        return Text(label, color=color, font=self.theme.font, font_size=size, weight="BOLD")

    def draw(self):
        return FadeIn(self)


class Dipole(_Annotation):
    """Chemical dipole arrow from its positive end to its negative end."""

    def __init__(self, diagram, positive, negative, *, offset=0.62, strength=1,
                 show_density=False, theme=None, color=None):
        super().__init__(diagram, theme)
        self.positive, self.negative = _site(positive), _site(negative)
        self.offset = offset
        self.color = color or self.theme.accent
        self.arrow = Arrow(buff=0, tip_length=0.17, color=self.color, stroke_width=3.1)
        self.cross = Line(color=self.color, stroke_width=3.1)
        self.charges = VGroup(self._text("δ+", self.color), self._text("δ−", self.color))
        self.density = VGroup()
        if show_density:
            for i in range(8):
                self.density.add(Dot(radius=0.065 - 0.004 * abs(i - 3.5),
                                     color=self.theme.electron))
        self.add(self.arrow, self.cross, self.charges, self.density)
        self.set_strength(strength)
        self._listen()

    def _reposition(self, diagram):
        a, b = _anchors(diagram, self.positive, self.negative)
        if np.linalg.norm(b - a) < 1e-6:
            for element in self:
                element.set_opacity(0)
            return
        direction = normalized(b - a)
        side = perpendicular(direction) * self.offset
        center = (a + b) / 2 + side
        half = (b - a) * (0.17 + 0.33 * self.strength)
        self.arrow.put_start_and_end_on(center - half, center + half)
        tail = self.arrow.get_start()
        tick = perpendicular(direction) * 0.09
        self.cross.put_start_and_end_on(tail - tick, tail + tick)
        for mark, position in zip(self.charges, (a, b)):
            mark.move_to(position + side + perpendicular(direction) * np.sign(self.offset) * 0.23)
        for i, dot in enumerate(self.density):
            position = 0.17 + 0.09 * i + 0.15 * self.strength
            dot.move_to(a + (b - a) * position + 0.51 * side)
            dot.set_opacity(0.48 + self.strength * (0.07 * i - 0.24))
        for element in (self.arrow, self.cross, self.charges):
            element.set_opacity(self.strength)

    def set_strength(self, strength):
        if not 0 <= strength <= 1:
            raise ValueError("Dipole strength must be between 0 and 1")
        self.strength = strength
        self._update(self)
        return self

    def polarize(self, to=1, **kwargs):
        """Animate a normalized qualitative strength, including density displacement."""
        if not 0 <= to <= 1:
            raise ValueError("Dipole strength must be between 0 and 1")
        start = self.strength
        return UpdateFromAlphaFunc(self, lambda m, t: m.set_strength(start + t * (to - start)), **kwargs)


class InducedDipole(Dipole):
    """A polarizable target whose nearest side is opposite the inducing charge."""

    def __init__(self, diagram, near, far, *, inducing_sign=1, **kwargs):
        if inducing_sign not in (-1, 1):
            raise ValueError("inducing_sign is +1 or -1")
        positive, negative = (far, near) if inducing_sign == 1 else (near, far)
        kwargs.setdefault("strength", 0)
        kwargs.setdefault("show_density", True)
        super().__init__(diagram, positive, negative, **kwargs)


class Contact(_Annotation):
    """Dotted noncovalent contact between sites in a Diagram or MolecularAssembly."""

    def __init__(self, diagram, first, second, *, label="", dots=13,
                 color=None, theme=None):
        super().__init__(diagram, theme)
        if not isinstance(dots, int) or dots < 2:
            raise ValueError("Use at least two dots for a contact")
        self.first, self.second = _site(first), _site(second)
        color = color or self.theme.accent
        self.dots = VGroup(*(Dot(radius=0.036, color=color) for _ in range(dots)))
        self.label = self._text(label, color, 20) if label else None
        self._collapsed = False
        self.add(self.dots)
        if self.label is not None:
            self.add(self.label)
        self._listen()

    def _reposition(self, diagram):
        a, b = _anchors(diagram, self.first, self.second)
        collapsed = np.linalg.norm(b - a) < 1e-6
        if collapsed != self._collapsed:
            self.set_opacity(0 if collapsed else 1)
            self._collapsed = collapsed
        if collapsed:
            return
        for dot, t in zip(self.dots, np.linspace(0.07, 0.93, len(self.dots))):
            dot.move_to(a + t * (b - a))
        if self.label is not None:
            self.label.move_to((a + b) / 2 + 0.34 * perpendicular(normalized(b - a)))

    def draw(self):
        return FadeIn(self, suspend_mobject_updating=False)


class HydrogenBond(Contact):
    """Dotted H···acceptor connector. Supply the donor's hydrogen atom ID."""

    def __init__(self, diagram, hydrogen, acceptor, *, label="H bond", **kwargs):
        super().__init__(diagram, hydrogen, acceptor, label=label, **kwargs)


class InductiveEffect(_Annotation):
    """Qualitative polarization along a path ordered from substituent to reaction site."""

    def __init__(self, diagram, path, kind="-I", *, offset=0.47, attenuation=0.7,
                 label=None, theme=None, color=None):
        super().__init__(diagram, theme)
        if kind not in ("+I", "-I") or not 0 < attenuation <= 1:
            raise ValueError("Choose +I or -I and an attenuation in (0, 1]")
        self.path = tuple(path)
        if len(self.path) < 2 or len(set(self.path)) != len(self.path):
            raise ValueError("Supply at least two distinct atom IDs in order")
        for a, b in zip(self.path, self.path[1:]):
            if ("bond", *sorted((a, b))) not in diagram.parts:
                raise ValueError(f"Inductive path needs a bond between {a!r} and {b!r}")
        self.kind, self.offset, self.attenuation = kind, offset, attenuation
        color = color or (self.theme.accent if kind == "+I" else "#FF9F83")
        self.arrows = VGroup(*(Arrow(buff=0, tip_length=0.17, color=color, stroke_width=3.5)
                               for _ in self.path[1:]))
        self.label = self._text(label if label is not None else kind.replace("-", "−"), color)
        self.add(self.arrows, self.label)
        self._listen()

    def _reposition(self, diagram):
        for index, (arrow, left, right) in enumerate(zip(self.arrows, self.path, self.path[1:])):
            a, b = _anchors(diagram, atom(left), atom(right))
            if np.linalg.norm(b - a) < 1e-6:
                arrow.set_opacity(0)
                if not index:
                    self.label.set_opacity(0)
                continue
            direction = normalized(b - a)
            side = perpendicular(direction) * self.offset
            center = (a + b) / 2 + side
            weight = self.attenuation ** index
            half = (b - a) * (0.23 + 0.21 * weight)
            if self.kind == "-I":
                half = -half
            arrow.put_start_and_end_on(center - half, center + half)
            arrow.set_opacity(0.22 + 0.78 * weight)
            if not index:
                self.label.set_opacity(1).move_to(
                    center + perpendicular(direction) * np.sign(self.offset) * 0.31)

    def draw(self):
        return _Draw(self, *(Create(arrow) for arrow in self.arrows), FadeIn(self.label),
                     lag_ratio=0.43)


class ResonanceEffect(_Annotation):
    """Curved arrows representing delocalization without updating the Lewis structure."""

    def __init__(self, diagram, moves, kind="+R", *, label=None, theme=None, color=None):
        super().__init__(diagram, theme)
        if kind not in {"+R", "-R", "hyperconjugation", "resonance"}:
            raise ValueError("Choose +R, -R, resonance or hyperconjugation")
        self.flows = tuple(f if isinstance(f, Flow) else Flow(*f) for f in moves)
        if not self.flows:
            raise ValueError("Supply at least one source and target")
        self.color = color or (self.theme.accent if kind == "+R" else "#C4A3FF")
        self.arrows = VGroup()
        self.label = self._text(label if label is not None else kind.replace("-", "−"), self.color, 23)
        for f in self.flows:
            arrow = self._make_arrow(diagram, f)
            if arrow is None:
                raise ValueError("A resonance arrow needs distinct visible endpoints")
            self.arrows.add(arrow)
        self.add(self.arrows, self.label)
        self._listen()

    def _make_arrow(self, diagram, flow):
        a, b = _anchors(diagram, flow.source, flow.aim_at or flow.target)
        if np.linalg.norm(b - a) < 1e-6:
            return None
        return ElectronArrow(a, b, flow.electrons, flow.bend, color=flow.color or self.color,
                             theme=self.theme)

    def _reposition(self, diagram):
        for current, f in zip(self.arrows, self.flows):
            updated = self._make_arrow(diagram, f)
            if updated is None:
                current.set_opacity(0)
                continue
            current.path.set_points(updated.path.points)
            current.tip.set_points(updated.tip.points)
            current.path.set_stroke(opacity=1)
            if f.electrons == 2:
                current.tip.set_fill(opacity=1)
            else:
                current.tip.set_stroke(opacity=1)
        x = self.arrows.get_center()
        x[1] = self.arrows.get_top()[1] + 0.29
        self.label.move_to(x)

    def draw(self):
        return _Draw(self, *(Create(arrow) for arrow in self.arrows), FadeIn(self.label),
                     lag_ratio=0.45)


class Hyperconjugation(ResonanceEffect):
    """Show donation between two user-specified orbitals, commonly σ → p."""

    def __init__(self, diagram, donor: Site, acceptor: Site, *, bend=0.75,
                 label="Hyperconjugation  σ → p", **kwargs):
        super().__init__(diagram, [Flow(donor, acceptor, bend=bend)],
                         kind="hyperconjugation", label=label, **kwargs)
