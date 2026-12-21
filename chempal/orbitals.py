"""Qualitative hybridization and crystal-field diagrams."""
import numpy as np
from manim import (
    Arrow, Circle, Dot, Ellipse, Line, RIGHT, UP, Text, Transform,
    UpdateFromAlphaFunc, VGroup,
)

from ._compat import layer, order_layers
from .drawing import DEFAULT, xyz
from .spatial import directions, rotation


# Levels from low to high. The square-planar pattern is one common schematic.
FIELDS = {
    "octahedral": [
        ("t₂g", -0.4, ("dxy", "dxz", "dyz")),
        ("eg", 0.6, ("dz²", "dx²−y²")),
    ],
    "tetrahedral": [
        ("e", -0.6, ("dz²", "dx²−y²")),
        ("t₂", 0.4, ("dxy", "dxz", "dyz")),
    ],
    "square_planar": [
        ("", -0.5, ("dxz", "dyz")), ("", -0.15, ("dz²",)),
        ("", 0.25, ("dxy",)), ("", 0.9, ("dx²−y²",)),
    ],
}


def filling_order(field, count, high_spin):
    """(orbital index, spin) in energy order. +1 denotes spin up."""
    if not isinstance(count, int) or not 0 <= count <= 10 or field not in FIELDS:
        raise ValueError("Choose a known field and a d-electron count from 0 to 10")
    groups = []
    start = 0
    for _, _, names in FIELDS[field]:
        groups.append(range(start, start + len(names)))
        start += len(names)
    if high_spin:
        groups = [range(5)]
    return [(i, spin) for indices in groups for spin in (1, -1) for i in indices][:count]


class CrystalField(VGroup):
    """Five degenerate orbitals that split and fill on command."""

    # OpenGLMobject implements these operations through split(), which is
    # already the public name of the crystal-field animation.
    def __len__(self):
        return len(self.submobjects)

    def __iter__(self):
        return iter(self.submobjects)

    def __getitem__(self, key):
        items = self.submobjects[key]
        return VGroup(*items) if isinstance(key, slice) else items

    def __init__(self, field="octahedral", electrons=0, *, high_spin=None, theme=DEFAULT):
        super().__init__()
        if high_spin is None:
            high_spin = field == "tetrahedral"
        self.occupancy = filling_order(field, electrons, high_spin)
        self.field = field
        self.orbitals, self.spins, self.level_names = [], [], []
        self.targets = []
        self.reference = Line(xyz((-3.45, 0)), xyz((3.45, 0)), stroke_width=1.2,
                              stroke_opacity=0.38, color=theme.bond)
        self.add(self.reference)
        gap = 3.05 if field == "square_planar" else 2.65
        for label, energy, names in FIELDS[field]:
            y = gap * energy
            if label:
                name = Text(label, font=theme.font, font_size=24, color=theme.accent)
                self.level_names.append(name.move_to(xyz((-3, y))).set_opacity(0))
            for i, symbol in enumerate(names):
                x = (i - (len(names)-1)/2) * 1.35
                self.targets.append(xyz((x, y)))
                level = Line(-0.52 * RIGHT, 0.52 * RIGHT, color=theme.ink, stroke_width=3)
                title = Text(symbol, font=theme.font, font_size=18, color=theme.bond)
                group = VGroup(level, title.move_to(0.28 * -UP))
                group.shift((len(self.orbitals)-2) * 1.35 * RIGHT)
                self.orbitals.append(group)
        for i, spin in self.occupancy:
            center = self.orbitals[i][0].get_center() + UP * 0.29 - spin * RIGHT * 0.14
            arrow = Arrow(center - spin * 0.23 * UP, center + spin * 0.23 * UP, buff=0,
                          color=theme.electron, stroke_width=2.6, tip_length=0.1)
            self.spins.append(arrow.set_opacity(0))
            self.orbitals[i].add(arrow)
        self.add(*self.orbitals, *self.level_names)

    def split(self, **kwargs):
        start = np.array([g[0].get_center() for g in self.orbitals])
        targets = self.reference.get_center() + np.array(self.targets) * self.reference.width / 6.9

        def update(m, t):
            for group, a, b in zip(m.orbitals, start, targets):
                group.shift(a + t * (b-a) - group[0].get_center())
            for label in m.level_names:
                label.set_opacity(t)

        return UpdateFromAlphaFunc(self, update, **kwargs)

    def fill(self, **kwargs):
        def update(m, t):
            for i, arrow in enumerate(m.spins):
                arrow.set_opacity(np.clip(t * len(m.spins) - i, 0, 1))

        return UpdateFromAlphaFunc(self, update, **kwargs)


class Hybridization(VGroup):
    """Schematic s and p input orbitals transforming into equivalent hybrid axes."""

    def __init__(self, kind="sp3", *, theme=DEFAULT, view=None):
        super().__init__()
        shapes = {"sp": "linear", "sp2": "trigonal_planar", "sp3": "tetrahedral"}
        if kind not in shapes:
            raise ValueError("Use sp, sp2 or sp3")
        self.axes3d = directions(shapes[kind])
        if kind == "sp3" and view is None:
            view = rotation((0, 1, 0), 21) @ rotation((1, 0, 0), 9)
        self.view = np.eye(3) if view is None else np.asarray(view, dtype=float)
        self.theme = theme
        for i in range(len(self.axes3d)):
            if not i:
                orbital = VGroup(Circle(radius=0.57, color=theme.accent, fill_opacity=0.42))
            else:
                orbital = self._lobes([0, 1], 0.92, 0.92).rotate([0, 0, np.pi/2, np.pi/4][i])
            label = Text(("s", "px", "py", "pz")[i], font_size=22, font=theme.font, color=theme.ink)
            self.add(VGroup(orbital, label.move_to(1.32 * -UP)))
        self.arrange(RIGHT, buff=0.78)

    def _lobes(self, vector, major, minor):
        angle = np.arctan2(vector[1], vector[0])
        lobes = VGroup()
        for size, sign, color in [(major, 1, self.theme.accent), (minor, -1, "#A99BFF")]:
            lobe = Ellipse(width=size, height=0.6 * size, color=color, stroke_width=2,
                           fill_opacity=0.43)
            lobes.add(lobe.shift(sign * RIGHT * size / 2))
        return lobes.rotate(angle, about_point=np.zeros(3))

    def generate(self, **kwargs):
        """Play once after introducing the atomic orbitals."""
        result = VGroup()
        for axis in self.axes3d:
            v = self.view @ axis
            extent = np.linalg.norm(v[:2])
            result.add(layer(self._lobes(v, 2.1 * extent, 0.53 * extent), 2 + v[2]))
        result.add(layer(Dot(radius=0.095, color=self.theme.ink), 5))
        order_layers(result)
        scale = self[0][0].width / 1.14
        result.scale(scale, about_point=np.zeros(3)).shift(self.get_center())
        return Transform(self, result, **kwargs)
