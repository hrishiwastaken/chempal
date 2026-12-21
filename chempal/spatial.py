"""Orthographic projections of animated 3D bond vectors for ordinary Manim Scenes."""
from __future__ import annotations

import numpy as np
from manim import (
    Circle, DecimalNumber, Line, RIGHT, Text, UpdateFromAlphaFunc, VGroup,
)

from ._compat import curve, layer, order_layers
from .drawing import DEFAULT, ElectronDots
from .model import Molecule


def _unit(v):
    v = np.asarray(v, dtype=float)
    size = np.linalg.norm(v)
    if v.shape != (3,) or not np.isfinite(size) or size < 1e-9:
        raise ValueError("Expected a finite, nonzero 3D vector")
    return v / size


def rotation(axis, degrees):
    """Right-handed rotation matrix, with a column-vector convention."""
    x, y, z = _unit(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    t = np.deg2rad(degrees)
    return np.eye(3) + np.sin(t) * k + (1 - np.cos(t)) * (k @ k)


def _circle(n):
    t = np.arange(n) * 2 * np.pi / n
    return np.column_stack((np.cos(t), np.sin(t), np.zeros(n)))


def directions(shape):
    """Unit directions for electron domains or ligand positions."""
    if not isinstance(shape, str):
        return np.array([_unit(v) for v in shape])
    xy = _circle(4)
    poles = [[0, 0, 1], [0, 0, -1]]
    shapes = {
        "linear": [[1, 0, 0], [-1, 0, 0]],
        "trigonal_planar": _circle(3),
        "tetrahedral": [[1, 1, 1], [-1, -1, 1], [1, -1, -1], [-1, 1, -1]],
        "square_planar": xy,
        "trigonal_bipyramidal": np.vstack((_circle(3), poles)),
        "square_pyramidal": np.vstack((xy, poles[0])),
        "octahedral": np.vstack((xy, poles)),
    }
    if shape not in shapes:
        raise ValueError(f"Choose one of {tuple(shapes)} or supply 3D vectors")
    return directions(shapes[shape])


def bent_domains(angle=104.5, lone_pair_angle=109.47122):
    """Two in-plane bonds followed by two out-of-plane lone-pair axes."""
    if not 0 < angle < 180 or not 0 < lone_pair_angle < 180:
        raise ValueError("Domain angles must lie between 0 and 180 degrees")
    a, b = np.deg2rad([angle, lone_pair_angle]) / 2
    return np.array([[s * np.sin(a), -np.cos(a), 0] for s in (-1, 1)] +
                    [[0, np.cos(b), s * np.sin(b)] for s in (-1, 1)])


def _interpolate(a, b, alpha):
    dot = np.clip(a @ b, -1, 1)
    if dot > 1 - 1e-8:
        return _unit((1 - alpha) * a + alpha * b)
    if dot < -1 + 1e-8:
        axis = np.cross(a, np.eye(3)[np.argmin(abs(a))])
        return rotation(axis, alpha * 180) @ a
    t = np.arccos(dot)
    return (np.sin((1 - alpha) * t) * a + np.sin(alpha * t) * b) / np.sin(t)


def _node(label, theme, core=False):
    if label == "LP":
        halo = Circle(radius=0.26, fill_color=theme.electron, fill_opacity=0.13,
                      stroke_width=1.5, stroke_color=theme.electron)
        return VGroup(halo, ElectronDots(theme=theme).scale(1.35))
    text = Text(label, font=theme.font, font_size=25 if core else 21, weight="BOLD",
                color=theme.ink)
    radius = max(0.4 if core else 0.32, text.width / 2 + 0.095)
    color = theme.elements.get(label, theme.accent if core else theme.bond)
    disc = Circle(radius=radius, fill_color="#15273D", fill_opacity=1,
                  stroke_width=2.6, stroke_color=color)
    return VGroup(disc, text)


class MolecularGeometry(VGroup):
    """A central atom, surrounding sites and optional lone pairs designated by LP.

    Vectors are 3D. The view matrix maps them into screen x, y and depth.
    Use turn() for physical rotation and morph() for a geometry change.
    """

    def __init__(self, center, sites, shape="tetrahedral", *, radius=1.95,
                 view=None, theme=DEFAULT):
        super().__init__()
        self.labels = tuple(sites)
        self.vectors = directions(shape)
        if len(self.vectors) != len(self.labels) or radius <= 0 or not self.labels:
            raise ValueError("Supply one label per direction and a positive radius")
        self.radius = radius
        if view is None and isinstance(shape, str):
            if shape == "octahedral":
                view = rotation((1, 0, 0), 35.26439) @ rotation((0, 1, 0), 45)
            elif shape in ("trigonal_bipyramidal", "square_pyramidal"):
                twist = 0 if shape == "trigonal_bipyramidal" else 45
                view = rotation((1, 0, 0), 39) @ rotation((0, 0, 1), twist)
        self.view = np.eye(3) if view is None else np.array(view, dtype=float)
        if self.view.shape != (3, 3) or not np.allclose(self.view.T @ self.view, np.eye(3)):
            raise ValueError("The view must be an orthogonal 3 by 3 matrix")
        self.core = _node(center, theme, True)
        self._base_width = self.core.width
        self.nodes = [_node(s, theme) for s in self.labels]
        self.links = [Line(color=theme.electron if s == "LP" else theme.bond)
                      for s in self.labels]
        self.lengths = np.array([0.69 if s == "LP" else 1.0 for s in self.labels])
        self.strengths = np.ones(len(self.labels))
        self.add(*self.links, self.core, *self.nodes)
        self.refresh()

    def at(self, point):
        """Place the central atom at a Manim point."""
        return self.shift(np.asarray(point) - self.core.get_center())

    def refresh(self):
        origin = self.core.get_center()
        scale = self.core.width / self._base_width
        for i, (node, link) in enumerate(zip(self.nodes, self.links)):
            dx, dy, depth = self.view @ self.vectors[i]
            diff = np.array([dx, dy, 0]) * self.radius * self.lengths[i] * scale
            dist = np.linalg.norm(diff)
            node.move_to(origin + diff)
            layer(node, 10 + depth * 5)
            v = diff / max(dist, 1e-9)
            start = origin + v * self.core.width / 2
            end = origin + diff - v * node.width / 2
            visible = dist > (self.core.width + node.width) / 2
            link.set_points_as_corners([start, end])
            lp = self.labels[i] == "LP"
            link.set_stroke(width=(1.6 if lp else 5 + 2.8 * depth) * scale,
                            opacity=self.strengths[i] * (0.38 if lp else 1) * visible)
            layer(link, 2 + depth)
        layer(self.core, 10)
        order_layers(self)
        return self

    def angle(self, i, j):
        return float(np.rad2deg(np.arccos(np.clip(self.vectors[i] @ self.vectors[j], -1, 1))))

    def descriptor(self, priorities):
        """R/S for four site indices in descending CIP priority, supplied by the caller."""
        ids = list(priorities)
        if len(set(ids)) != 4 or len(ids) != 4 or any(i not in range(len(self.nodes)) for i in ids):
            raise ValueError("Supply four different site indices in order of priority")
        vectors = self.vectors[ids] @ self.view.T
        sign = np.linalg.det(vectors[:3] - vectors[3])
        if abs(sign) < 1e-8:
            raise ValueError("Coplanar directions have no tetrahedral handedness")
        return "R" if sign < 0 else "S"

    def angle_display(self, i, j, *, color=DEFAULT.electron, radius=0.8):
        """Live 3D angle and projected circular arc between two named-by-index sites."""
        arc = curve(stroke_color=color, stroke_width=2.2)
        number = DecimalNumber(self.angle(i, j), num_decimal_places=1,
                               mob_class=Text, font_size=22, color=color)
        degree = Text("°", font_size=22, color=color)
        display = VGroup(arc, number, degree)

        def update(_):
            a, b = self.vectors[i], self.vectors[j]
            center = self.core.get_center()
            path = np.array([self.view @ _interpolate(a, b, t) for t in np.linspace(0, 1, 31)])
            path[:, 2] = 0
            arc.set_points_as_corners(center + radius * path)
            number.set_value(self.angle(i, j)).move_to(center + (radius + 0.34) * path[15])
            degree.next_to(number, RIGHT, buff=0.035).align_to(number, [0, 1, 0])
            layer(display, 18)

        display.add_updater(update, call_updater=True)
        return display

    def mirrored(self, axis=0):
        """Reflect through a plane normal to a screen axis, preserving site identity."""
        clone = self.copy()
        clone.view[axis] *= -1
        return clone.refresh()

    def turn(self, degrees=360, axis=(0, 1, 0), **kwargs):
        initial = self.view.copy()

        def update(m, t):
            m.view = rotation(axis, t * degrees) @ initial
            m.refresh()

        return UpdateFromAlphaFunc(self, update, **kwargs)

    def morph(self, shape, **kwargs):
        start, end = self.vectors.copy(), directions(shape)
        if start.shape != end.shape:
            raise ValueError("A morph needs the same number of sites at each end")

        def update(m, t):
            m.vectors = np.array([_interpolate(a, b, t) for a, b in zip(start, end)])
            m.refresh()

        return UpdateFromAlphaFunc(self, update, **kwargs)


class Inversion(MolecularGeometry):
    """Three retained groups, an incoming group at -x and a leaving group at +x."""

    def __init__(self, center, retained, incoming, leaving, **kwargs):
        if len(retained) != 3:
            raise ValueError("Inversion needs three retained groups")
        kwargs.setdefault("view", rotation((0, 1, 0), 32))
        super().__init__(center, [*retained, incoming, leaving], self.configuration(0), **kwargs)
        self.set_progress(0)

    @staticmethod
    def configuration(t):
        x = (2 * t - 1) / 3
        r = np.sqrt(1 - x*x)
        ring = [[x, r * np.cos(a), r * np.sin(a)] for a in np.arange(3) * 2 * np.pi / 3]
        return np.array([*ring, [-1, 0, 0], [1, 0, 0]])

    def set_progress(self, t):
        if not 0 <= t <= 1:
            raise ValueError("Progress must be between 0 and 1")
        self.vectors = self.configuration(t)
        self.lengths[3:] = [1 + 1.45 * (1-t)**2, 1 + 1.45 * t**2]
        self.strengths[3:] = [t, 1-t]
        self.progress = t
        return self.refresh()

    def invert(self, to=1, **kwargs):
        start = self.progress
        return UpdateFromAlphaFunc(self, lambda m, t: m.set_progress(start + t * (to-start)), **kwargs)


class CoordinationSphere(MolecularGeometry):
    """Ligands in a fixed site order with independent attachment fractions."""

    def __init__(self, metal, ligands, shape="octahedral", *, attached=False,
                 approach=1.6, **kwargs):
        if not np.isfinite(approach) or approach < 1:
            raise ValueError("The approach distance factor must be at least one")
        super().__init__(metal, ligands, shape, **kwargs)
        self.approach = approach
        self.strengths[:] = float(attached)
        self._position()

    def _position(self):
        self.lengths = 1 + (1 - self.strengths) * (self.approach - 1)
        return self.refresh()

    def _change(self, indices, target, stagger, kwargs):
        ids = list(indices or range(len(self.nodes)))
        start = self.strengths.copy()
        if stagger < 0 or len(set(ids)) != len(ids) or any(i not in range(len(start)) for i in ids):
            raise ValueError("Check ligand indices and stagger")

        def update(m, t):
            for k, i in enumerate(ids):
                local = np.clip(t * (1 + stagger * (len(ids)-1)) - k * stagger, 0, 1)
                m.strengths[i] = start[i] + local * (target - start[i])
            m._position()

        return UpdateFromAlphaFunc(self, update, **kwargs)

    def attach(self, *indices, stagger=0.2, **kwargs):
        return self._change(indices, 1, stagger, kwargs)

    def detach(self, *indices, stagger=0.2, **kwargs):
        return self._change(indices, 0, stagger, kwargs)


def alkene(left, right, *, same_side=True):
    """Draw a planar alkene with the first entry of each pair on the specified side."""
    if len(left) != 2 or len(right) != 2:
        raise ValueError("Supply two substituents on each carbon")
    m = Molecule().atom("a", "C", (-0.9, 0)).atom("b", "C", (0.9, 0)).bond("a", "b", 2)
    for key, groups, x, sign in [("a", left, -2, 1), ("b", right, 2, 1 if same_side else -1)]:
        for i, label in enumerate(groups):
            name = key + str(i)
            m.atom(name, label, (x, (1 - 2*i) * sign * 1.22)).bond(key, name)
    return m
