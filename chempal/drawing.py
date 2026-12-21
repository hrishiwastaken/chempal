"""Composable Manim mobjects. No TeX installation is needed."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import radians

import numpy as np
from manim import (
    Animation, AnimationGroup, Arrow, Create, CubicBezier, DashedLine, Dot, FadeIn,
    GrowFromCenter, LaggedStart, Line, ORIGIN, Polygon, RIGHT, Text, UP,
    VectorizedPoint, VGroup, Write,
)

from ._compat import layer, order_layers
from .model import Atom, Molecule, Site, angle, pair, point


@dataclass(frozen=True)
class Theme:
    ink: str = "#EAF1FA"
    electron: str = "#FFD478"
    accent: str = "#57DFCB"
    bond: str = "#B7C7DE"
    font: str = ""
    font_size: float = 37
    stroke: float = 3.6
    dot_radius: float = 0.045
    elements: dict[str, str] = field(default_factory=lambda: {
        "O": "#FF857A", "N": "#89B7FF", "Cl": "#80DFAB", "Br": "#FFA670",
        "F": "#96F4CF", "I": "#C5A1FF", "S": "#FFDC81", "P": "#FFBD80",
        "Cu": "#67D1E7", "Fe": "#FFAC85", "Na": "#BEACFF",
    })


DEFAULT = Theme()


class _Draw(AnimationGroup):
    """Reveal parts in order while introducing their owning mobject as a unit."""

    def __init__(self, owner, *animations, lag_ratio=1):
        super().__init__(*animations, group=owner, lag_ratio=lag_ratio, introducer=True)

    def _setup_scene(self, scene):
        # Children are already in the owner. Only register the owner with Manim.
        Animation._setup_scene(self, scene)


class _Write(Write):
    def interpolate_submobject(self, submobject, starting_submobject, outline, alpha):
        # OpenGL shortens partial outlines. A large time step (including a
        # cached animation) can jump to the fill phase before all points return.
        if alpha >= 0.5 and len(submobject.points) != len(outline.points):
            submobject.set_points(outline.points.copy())
        super().interpolate_submobject(submobject, starting_submobject, outline, alpha)


def xyz(pos):
    return np.array([*point(pos), 0.0])


def unit(deg):
    t = radians(angle(deg))
    return np.array([np.cos(t), np.sin(t), 0.0])


def perpendicular(v):
    return np.array([-v[1], v[0], 0.0])


def normalized(v):
    norm = np.linalg.norm(v)
    if norm < 1e-7:
        raise ValueError("Endpoints coincide. Separate them or change the electron site.")
    return v / norm


def edge_distance(label, direction):
    if isinstance(label, VectorizedPoint):
        return 0.0
    return min(
        label.width / (2 * max(abs(direction[0]), 1e-8)),
        label.height / (2 * max(abs(direction[1]), 1e-8)),
    )


def charge_text(charge):
    return (str(abs(charge)) if abs(charge) > 1 else "") + ("+" if charge > 0 else "−")


class ElectronDots(VGroup):
    def __init__(self, count=2, at="U", *, theme=DEFAULT, color=None):
        if count not in (1, 2):
            raise ValueError("Draw one electron or a pair")
        tangent = perpendicular(unit(at))
        super().__init__(*(Dot(tangent * i * theme.dot_radius * 1.65,
                              radius=theme.dot_radius, color=color or theme.electron)
                           for i in ([0] if count == 1 else [-1, 1])))
        layer(self, 4)


class Element(VGroup):
    """A standalone atom with a label, optional charge and Lewis electrons."""

    def __init__(self, symbol, *, pairs=(), radicals=(), charge=0, charge_at="UR",
                 color=None, theme=DEFAULT):
        super().__init__()
        spec = Atom(symbol, (0, 0), charge=charge, pairs=pairs, radicals=radicals,
                    charge_at=charge_at)
        pairs, charge_at = spec._electron_layout()
        self.label = (Text(symbol, font=theme.font, font_size=theme.font_size,
                           weight="BOLD", color=color or theme.elements.get(symbol, theme.ink))
                      if symbol else VectorizedPoint())
        layer(self.label, 3)
        self.add(self.label)
        self.sites = {}
        self.charge_mark = None
        spacing = theme.font_size / 37
        for kind, directions, count in (("pair", pairs, 2), ("radical", spec.radicals, 1)):
            for d in directions:
                v = unit(d)
                dots = ElectronDots(count, d, theme=theme)
                dots.move_to(v * (edge_distance(self.label, v) + 0.16 * spacing))
                self.sites[(kind, angle(d))] = dots
                self.add(dots)
        if charge:
            v = unit(charge_at)
            mark = Text(charge_text(charge), font=theme.font, font_size=theme.font_size * 0.56,
                        color=theme.ink, weight="BOLD")
            distance = edge_distance(self.label, v) + 0.20 * spacing
            if any(d == angle(charge_at) for _, d in self.sites):
                distance += 0.24 * spacing
            self.charge_mark = layer(mark.move_to(v * distance), 3)
            self.add(mark)

    def draw(self):
        return _Draw(self, _Write(self.label), *(GrowFromCenter(s) for s in self.sites.values()),
                     *([FadeIn(self.charge_mark)] if self.charge_mark is not None else []),
                     lag_ratio=0.28)


class ChemicalBond(VGroup):
    """Draw a bond between two already clipped points. Direction is a to b."""

    def __init__(self, start, end, order=1, style="solid", *, theme=DEFAULT):
        super().__init__()
        a, b = xyz(start), xyz(end)
        n = perpendicular(normalized(b - a))
        opts = dict(color=theme.bond, stroke_width=theme.stroke)
        if style == "solid" and order in (1, 2, 3):
            for i in range(order):
                delta = (i - (order - 1) / 2) * 0.115 * n
                self.add(Line(a + delta, b + delta, **opts))
        elif order != 1:
            raise ValueError("Only solid bonds can be double or triple")
        elif style == "dashed":
            self.add(DashedLine(a, b, dash_length=0.112, **opts))
        elif style == "dative":
            self.add(Arrow(a, b, buff=0, tip_length=0.19, **opts))
        elif style == "wedge":
            self.add(Polygon(a, b + n * 0.14, b - n * 0.14, stroke_width=0,
                             fill_color=theme.bond, fill_opacity=1))
        elif style == "hashed":
            for f in np.linspace(0.08, 1, 8):
                p = a + f * (b - a)
                self.add(Line(p - n * f * 0.14, p + n * f * 0.14, **opts))
        else:
            raise ValueError(f"Unknown bond style {style!r}")


class Diagram(VGroup):
    """A molecule with individually addressable Manim parts."""

    def __init__(self, mol: Molecule, *, theme=DEFAULT, scale=1.0, offset=(0, 0)):
        super().__init__()
        self.theme = theme
        self.unit_scale = scale
        self.parts = {}
        self.elements = {}
        self._model = mol.copy()
        self._pair_bearings = {}
        for name, a in mol.atoms.items():
            if "auto" in a.pairs or a.charge_at == "auto":
                bearings, charge_at = mol._electron_layout(name)
            else:
                bearings, charge_at = a.pairs, a.charge_at
            el = Element(a.symbol, pairs=bearings, radicals=a.radicals, charge=a.charge,
                         charge_at=charge_at, color=a.color, theme=theme)
            el.shift(xyz(a.pos))
            self.elements[name] = el
            self.parts["atom", name] = el.label
            if el.charge_mark is not None:
                self.parts["charge", name] = el.charge_mark
            slot = 0
            for choice, bearing in zip(a.pairs, bearings):
                key = pair(name, choice, index=slot if choice == "auto" else 0).key
                self.parts[key] = el.sites["pair", bearing]
                self._pair_bearings[key] = bearing
                if choice == "auto":
                    slot += 1
            for bearing in a.radicals:
                self.parts["radical", name, bearing] = el.sites["radical", bearing]
        for key, link in mol.bonds.items():
            a, b = self.elements[link.a].label, self.elements[link.b].label
            v = normalized(b.get_center() - a.get_center())
            start = a.get_center() + v * self._gap(a, v)
            end = b.get_center() - v * self._gap(b, -v)
            if np.dot(end - start, v) <= 0:
                raise ValueError(f"Move {key} further apart to fit their labels")
            self.parts[("bond", *key)] = ChemicalBond(start, end, link.order, link.style, theme=theme)
        self.add(*self.parts.values())
        order_layers(self)
        self.scale(scale, about_point=ORIGIN).shift(xyz(offset))

    def _gap(self, label, v):
        return 0 if isinstance(label, VectorizedPoint) else edge_distance(label, v) + 0.105

    def anchor(self, site: Site, toward=None, *, incoming=False):
        """Locate a dot, atom edge or bond midpoint, including a prospective bond."""
        label = self.elements[site.a].label
        center = label.get_center()
        if site.kind == "bond":
            part = self.parts.get(("bond", *site.names))
            if part is not None:
                return part.get_center()
            return (center + self.elements[site.b].label.get_center()) / 2
        if site.kind == "atom" and site.direction is None and toward is None:
            return center
        automatic_pair = site.kind == "pair" and site.index is not None
        dots = self.parts.get(site.key) if site.kind in ("pair", "radical") else None
        if incoming and automatic_pair:
            dots = None
        if dots is not None:
            return dots.get_center()
        bearing = site.direction
        if automatic_pair:
            bearings, _ = self._model._electron_layout(site.a, extra_pair=True)
            bearing = bearings[-1]
        v = unit(bearing) if bearing is not None else normalized(toward - center)
        return center + v * (edge_distance(label, v) + 0.16 * self.unit_scale)

    def draw(self):
        groups = []
        for kinds, animation in [(("atom",), _Write), (("bond",), Create),
                                 (("pair", "radical", "charge"), GrowFromCenter)]:
            batch = [animation(part) for key, part in self.parts.items()
                     if key[0] in kinds and not isinstance(part, VectorizedPoint)]
            if batch:
                groups.append(LaggedStart(*batch, lag_ratio=0.13))
        if not groups:
            raise ValueError("Nothing visible to draw")
        return _Draw(self, *groups)


class ElectronArrow(VGroup):
    """Curved full or fishhook arrow. Bend is a signed displacement in scene units."""

    def __init__(self, start, end, electrons=2, bend=0.8, *, theme=DEFAULT, color=None):
        super().__init__()
        a, b = xyz(start), xyz(end)
        if electrons not in (1, 2):
            raise ValueError("Use 1 or 2 electrons")
        v = normalized(b - a)
        n = perpendicular(v)
        side = 1 if bend >= 0 else -1
        h = n * bend * 4 / 3
        c1, c2 = a + (b - a) * 0.32 + h, b - (b - a) * 0.32 + h
        color = color or theme.electron
        self.path = CubicBezier(a, c1, c2, b, color=color, stroke_width=3.1)
        tangent = normalized(b - c2)
        size = min(0.20, np.linalg.norm(b - a) * 0.32)
        wing = side * perpendicular(tangent) * size * 0.48
        base = b - tangent * size
        if electrons == 2:
            self.tip = Polygon(b, base + wing, base - wing, stroke_width=0,
                               fill_color=color, fill_opacity=1)
        else:
            self.tip = Line(b, base + wing, color=color, stroke_width=3.1)
        layer(self.add(self.path, self.tip), 5)

    def draw(self):
        return _Draw(self, Create(self.path, run_time=0.85), FadeIn(self.tip, run_time=0.15))


class ReactionArrow(VGroup):
    def __init__(self, condition="", *, reversible=False, length=2.1, theme=DEFAULT):
        super().__init__()
        a, b = xyz((-length / 2, 0)), xyz((length / 2, 0))
        opts = dict(buff=0, color=theme.accent, stroke_width=3, tip_length=0.18)
        dy = UP * (0.075 if reversible else 0)
        self.add(Arrow(a + dy, b + dy, **opts))
        if reversible:
            self.add(Arrow(b - dy, a - dy, **opts))
        if condition:
            self.add(Text(condition, color=theme.ink, font_size=21,
                          font=theme.font).next_to(self, UP, buff=0.14))


class Equation(VGroup):
    """An equation assembled from Unicode formula strings or Molecule instances."""

    def __init__(self, reactants, products, *, condition="", reversible=False,
                 theme=DEFAULT, max_width=12.5):
        super().__init__()

        def side(items):
            group = VGroup()
            if isinstance(items, (str, Molecule)):
                items = [items]
            for item in items:
                if len(group):
                    group.add(Text("+", font=theme.font, font_size=30, color=theme.bond))
                if isinstance(item, Molecule):
                    group.add(Diagram(item, theme=theme))
                else:
                    group.add(Text(item, font=theme.font, font_size=theme.font_size, color=theme.ink))
            if not len(group):
                raise ValueError("Both sides of an equation need at least one term")
            return group.arrange(RIGHT, buff=0.32)

        self.reactants = side(reactants)
        self.products = side(products)
        self.arrow = ReactionArrow(condition, reversible=reversible, theme=theme)
        self.reactants.next_to(self.arrow, -RIGHT, buff=0.4).set_y(0)
        self.products.next_to(self.arrow, RIGHT, buff=0.4).set_y(0)
        self.add(self.reactants, self.arrow, self.products).center()
        if self.width > max_width:
            self.scale_to_fit_width(max_width)

    def draw(self):
        return _Draw(self, _Write(self.reactants), Create(self.arrow), _Write(self.products))
