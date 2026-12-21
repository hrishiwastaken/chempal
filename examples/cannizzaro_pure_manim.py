"""The supplied Cannizzaro scene using only Manim and its NumPy dependency.

Render with: python -m manim -qm examples/cannizzaro_pure_manim.py CannizzaroReaction
"""
from dataclasses import dataclass, replace
from math import radians

import numpy as np
from manim import (
    BLUE, DOWN, GRAY_B, LEFT, ORIGIN, RIGHT, UP, YELLOW, Animation, AnimationGroup,
    Arrow, Create, CubicBezier, Dot, FadeIn, FadeOut, GrowFromCenter, Indicate,
    LaggedStart, Line, MoveAlongPath, Polygon, Scene, Text, Transform, VGroup, VMobject,
    Write, config,
)


INK = "#EAF1FA"
ELECTRON = "#FFD478"
ACCENT = "#57DFCB"
BOND = "#B7C7DE"
OXYGEN = "#FF857A"
SCALE = 0.95
OFFSET = np.array([0.0, -0.25, 0.0])
ANGLES = {"R": 0, "UR": 45, "U": 90, "L": 180, "DL": 225, "D": 270}


@dataclass(frozen=True)
class AtomDrawing:
    symbol: str
    position: tuple[float, float]
    pairs: tuple[str, ...] = ()
    charge: str = ""
    charge_position: str = "UR"


@dataclass(frozen=True)
class MechanismStage:
    caption: str
    transfers: tuple
    atom_changes: dict
    bond_changes: dict
    hold: float


ATOMS = {
    "ph1": AtomDrawing("Ph", (-4.4, 0.4)),
    "c1": AtomDrawing("C", (-2.8, 0.4)),
    "o1": AtomDrawing("O", (-2.8, 1.9), ("L", "U")),
    "h1": AtomDrawing("H", (-1.3, 0.4)),
    "oh_o": AtomDrawing("O", (-2.8, -1.7), ("U", "L", "D"), "−", "DL"),
    "oh_h": AtomDrawing("H", (-1.5, -1.7)),
    "c2": AtomDrawing("C", (2.6, 0.4)),
    "o2": AtomDrawing("O", (2.6, 1.9), ("U", "R")),
    "ph2": AtomDrawing("Ph", (4.2, 0.4)),
    "h2": AtomDrawing("H", (2.6, -1.1)),
}
BONDS = {
    ("ph1", "c1"): 1, ("c1", "o1"): 2, ("c1", "h1"): 1, ("oh_o", "oh_h"): 1,
    ("c2", "o2"): 2, ("c2", "ph2"): 1, ("c2", "h2"): 1,
}

# Each intermediate specifies its Lewis drawing directly. Transfers describe
# only the arrow and the electron-pair path seen on screen.
STAGES = (
    MechanismStage(
        "Step 1: HO⁻ attacks the electrophilic carbonyl carbon",
        (
            (("pair", "oh_o", "U"), ("atom", "c1"), -0.35),
            (("bond", "c1", "o1"), ("pair", "o1", "R"), -0.5),
        ),
        {
            "o1": dict(pairs=("L", "U", "R"), charge="−"),
            "oh_o": dict(pairs=("L", "D"), charge="", position=(-2.8, -1.1)),
            "oh_h": dict(position=(-1.5, -1.4)),
            "ph1": dict(position=(-4.3, 0.7)),
            "h1": dict(position=(-1.3, 0.0)),
        },
        {("c1", "o1"): 1, ("c1", "oh_o"): 1},
        2.0,
    ),
    MechanismStage(
        "Step 2 (Key): Collapse expels a hydride (H⁻) to the 2nd aldehyde",
        (
            (("pair", "o1", "R"), ("bond", "c1", "o1"), -0.45),
            (("bond", "c1", "h1"), ("atom", "c2"), -0.45),
            (("bond", "c2", "o2"), ("pair", "o2", "L"), 0.5),
        ),
        {
            "o1": dict(pairs=("L", "U"), charge=""),
            "o2": dict(pairs=("U", "R", "L"), charge="−"),
            "ph1": dict(position=(-4.4, 0.4)),
            "h1": dict(position=(1.2, -0.2)),
            "ph2": dict(position=(4.1, 0.6)),
            "h2": dict(position=(2.6, -1.2)),
        },
        {("c1", "o1"): 2, ("c1", "h1"): 0, ("c2", "o2"): 1, ("c2", "h1"): 1},
        2.5,
    ),
    MechanismStage(
        "Step 3: Fast H⁺ transfer locks in the carboxylate salt & alcohol",
        (
            (("pair", "o2", "L"), ("atom", "oh_h"), -0.4),
            (("bond", "oh_h", "oh_o"), ("pair", "oh_o", "R"), -0.5),
        ),
        {
            "o2": dict(pairs=("U", "R"), charge=""),
            "oh_o": dict(pairs=("L", "D", "R"), charge="−"),
            "oh_h": dict(position=(1.3, 1.9)),
        },
        {("oh_o", "oh_h"): 0, ("o2", "oh_h"): 1},
        2.5,
    ),
)


class Reveal(AnimationGroup):
    """Animate children in sequence while keeping their group in the scene."""

    def __init__(self, group, *animations):
        super().__init__(*animations, group=group, lag_ratio=1, introducer=True)

    def _setup_scene(self, scene):
        Animation._setup_scene(self, scene)


def xyz(position):
    return np.array([*position, 0.0], dtype=float)


def direction(name):
    angle = radians(ANGLES[name])
    return np.array([np.cos(angle), np.sin(angle), 0.0])


def unit(vector):
    return vector / np.linalg.norm(vector)


def perpendicular(vector):
    return np.array([-vector[1], vector[0], 0.0])


def label_edge(label, axis):
    return min(label.width / (2 * max(abs(axis[0]), 1e-8)),
               label.height / (2 * max(abs(axis[1]), 1e-8)))


def bond_key(a, b):
    return ("bond", *sorted((a, b)))


def electron_pair(side, color=ELECTRON):
    tangent = perpendicular(direction(side))
    return VGroup(*(Dot(tangent * i * 0.045 * 1.65, radius=0.045, color=color)
                    for i in (-1, 1))).set_z_index(4)


class LewisDrawing(VGroup):
    def __init__(self, atoms, bonds):
        super().__init__()
        self.parts = {}
        self.atoms = {}
        for name, atom in atoms.items():
            label = Text(atom.symbol, font_size=37, weight="BOLD",
                         color=OXYGEN if atom.symbol == "O" else INK).set_z_index(3)
            pieces = VGroup(label)
            self.parts["atom", name] = label
            pairs = {}
            for side in atom.pairs:
                axis = direction(side)
                dots = electron_pair(side).move_to(axis * (label_edge(label, axis) + 0.16))
                pairs["pair", name, side] = dots
                pieces.add(dots)
            if atom.charge:
                axis = direction(atom.charge_position)
                space = 0.20 + (0.24 if atom.charge_position in atom.pairs else 0)
                charge = Text(atom.charge, font_size=37 * 0.56, weight="BOLD", color=INK)
                charge.move_to(axis * (label_edge(label, axis) + space)).set_z_index(3)
                pieces.add(charge)
                self.parts["charge", name] = charge
            self.parts.update(pairs)
            pieces.shift(xyz(atom.position))
            self.atoms[name] = pieces

        for (first, second), order in bonds.items():
            a = self.parts["atom", first]
            b = self.parts["atom", second]
            axis = unit(b.get_center() - a.get_center())
            start = a.get_center() + axis * (label_edge(a, axis) + 0.105)
            end = b.get_center() - axis * (label_edge(b, -axis) + 0.105)
            side = perpendicular(unit(end - start))
            lines = VGroup()
            for i in range(order):
                shift = (i - (order - 1) / 2) * 0.115 * side
                lines.add(Line(start + shift, end + shift, color=BOND, stroke_width=3.6))
            self.parts[bond_key(first, second)] = lines
        self.add(*self.parts.values()).scale(SCALE, about_point=ORIGIN).shift(OFFSET)

    def anchor(self, site, toward=None):
        kind, name, *arguments = site
        if kind == "bond":
            return self.parts[bond_key(name, arguments[0])].get_center()
        if site in self.parts and kind == "pair":
            return self.parts[site].get_center()
        label = self.parts["atom", name]
        center = label.get_center()
        if toward is None and kind == "atom":
            return center
        axis = direction(arguments[0]) if arguments else unit(toward - center)
        return center + axis * (label_edge(label, axis) + 0.16 * SCALE)

    def draw(self):
        batches = (
            (("atom",), Write), (("bond",), Create),
            (("pair", "charge"), GrowFromCenter),
        )
        return Reveal(self, *(LaggedStart(*(animation(part) for key, part in self.parts.items()
                                             if key[0] in kinds), lag_ratio=0.13)
                              for kinds, animation in batches))


def electron_arrow(structure, source, target, bend):
    a = structure.anchor(source, toward=structure.anchor(target))
    b = structure.anchor(target, toward=structure.anchor(source))
    displacement = b - a
    bow = perpendicular(unit(displacement)) * (bend * SCALE) * 4 / 3
    c1, c2 = a + displacement * 0.32 + bow, b - displacement * 0.32 + bow
    path = CubicBezier(a, c1, c2, b, color=ELECTRON, stroke_width=3.1)
    tangent = unit(b - c2)
    size = min(0.20, np.linalg.norm(displacement) * 0.32)
    wing = (1 if bend >= 0 else -1) * perpendicular(tangent) * size * 0.48
    base = b - tangent * size
    tip = Polygon(b, base + wing, base - wing, stroke_width=0,
                  fill_color=ELECTRON, fill_opacity=1)
    return VGroup(path, tip).set_z_index(5)


def carbonyl_dipole(structure):
    positive, negative = ("atom", "c1"), ("atom", "o1")
    arrow = Arrow(buff=0, tip_length=0.17, color=ACCENT, stroke_width=3.1)
    cross = Line(color=ACCENT, stroke_width=3.1)
    signs = VGroup(*(Text(sign, color=ACCENT, font_size=25, weight="BOLD")
                     for sign in ("δ+", "δ−")))
    dipole = VGroup(arrow, cross, signs)

    def follow_carbonyl(group):
        a = structure.anchor(positive, toward=structure.anchor(negative))
        b = structure.anchor(negative, toward=structure.anchor(positive))
        normal = perpendicular(unit(b - a))
        offset = normal * 0.62
        center = (a + b) / 2 + offset
        half = (b - a) * 0.5
        current_arrow, current_cross, current_signs = group
        current_arrow.put_start_and_end_on(center - half, center + half)
        tail = current_arrow.get_start()
        current_cross.put_start_and_end_on(tail - normal * 0.09, tail + normal * 0.09)
        for sign, point in zip(current_signs, (a, b)):
            sign.move_to(point + offset + normal * 0.23)
        for part in group:
            part.set_opacity(1)

    follow_carbonyl(dipole)
    return dipole.set_z_index(8).add_updater(follow_carbonyl, call_updater=True)


def overview_equation():
    reactants = VGroup(Text("2 Ph–CHO", font_size=37, color=INK),
                       Text("+", font_size=30, color=BOND),
                       Text("HO⁻", font_size=37, color=INK)).arrange(RIGHT, buff=0.32)
    products = VGroup(Text("Ph–COO⁻  +  Ph–CH₂OH", font_size=37, color=INK))
    arrow = VGroup(Arrow(1.05 * LEFT, 1.05 * RIGHT, buff=0, color=ACCENT,
                         stroke_width=3, tip_length=0.18))
    arrow.add(Text("conc. base", font_size=21, color=INK).next_to(arrow, UP, buff=0.14))
    reactants.next_to(arrow, LEFT, buff=0.4).set_y(0)
    products.next_to(arrow, RIGHT, buff=0.4).set_y(0)
    equation = VGroup(reactants, arrow, products).center()
    if equation.width > 12.5:
        equation.scale_to_fit_width(12.5)
    equation.shift(DOWN * 0.2)
    return equation, Reveal(equation, Write(reactants), Create(arrow), Write(products))


def energy_diagram():
    names = ("Reactants", "TS 1", "Tet. Int.", "TS 2 (H⁻)", "Acid + RO⁻", "COO⁻ + ROH")
    levels = np.array([1.0, 3.2, 1.8, 4.5, 1.2, -1.5])
    energies = (levels - (levels.max() + levels.min()) / 2) * 2.6 / np.ptp(levels)
    points = [xyz(point) for point in zip(np.linspace(-3.3, 3.3, len(levels)), energies)]
    origin = xyz((-4.5, -1.8))
    opts = dict(color=BOND, buff=0, tip_length=0.16, stroke_width=2)
    x_axis = Arrow(origin, origin + 9 * RIGHT, **opts)
    y_axis = Arrow(origin, origin + 3.6 * UP, **opts)
    font = dict(font_size=20, color=INK)
    axes = VGroup(x_axis, y_axis, Text("Reaction coordinate", **font).next_to(x_axis, DOWN, buff=0.23),
                  Text("Energy", **font).rotate(np.pi / 2).next_to(y_axis, LEFT, buff=0.23))

    curve = VMobject(stroke_color=ACCENT, stroke_width=4)
    curve.start_new_path(points[0])
    for a, b in zip(points, points[1:]):
        handle = RIGHT * (b[0] - a[0]) * 0.45
        curve.add_cubic_bezier_curve_to(a + handle, b - handle, b)
    labels = VGroup()
    for i, (name, point) in enumerate(zip(names, points)):
        valley = 0 < i < len(points) - 1 and energies[i] < min(energies[i-1], energies[i+1])
        side = DOWN if valley and energies[i] > -1.8 + 0.68 else UP
        label = Text(name, **font).next_to(point, side, buff=0.23)
        if i == 0:
            label.shift(LEFT * label.width * 0.27)
        if i == len(points) - 1:
            label.shift(RIGHT * label.width * 0.27)
        labels.add(label)
    marker = Dot(points[0], radius=0.092, color=ELECTRON).set_z_index(4)
    profile = VGroup(axes, curve, labels, marker).shift(DOWN * 0.4)
    return Reveal(profile, FadeIn(axes), Create(curve), FadeIn(labels), FadeIn(marker)), marker, curve


class CannizzaroReaction(Scene):
    def construct(self):
        title = Text("The Cannizzaro Reaction", font_size=38, color=BLUE).to_edge(UP)
        subtitle = Text("Base-induced disproportionation of aldehydes with NO α-hydrogens",
                        font_size=21, color=GRAY_B).next_to(title, DOWN, buff=0.18)
        self.play(Write(title), FadeIn(subtitle))

        equation, draw_equation = overview_equation()
        takeaway = Text("One molecule is oxidized (acid salt) and one is reduced (alcohol)",
                        font_size=22, color=YELLOW).to_edge(DOWN, buff=0.8)
        self.play(draw_equation)
        self.play(FadeIn(takeaway))
        self.wait(2.2)
        self.play(FadeOut(equation), FadeOut(takeaway))

        atoms, bonds = ATOMS.copy(), BONDS.copy()
        diagram = LewisDrawing(atoms, bonds)
        self.play(diagram.draw(), run_time=1.6)
        self.play(AnimationGroup(Indicate(diagram.atoms["oh_o"], color=ACCENT),
                                 Indicate(diagram.atoms["c1"], color=ACCENT), group=diagram),
                  run_time=0.8)
        dipole = carbonyl_dipole(diagram)
        self.play(FadeIn(dipole))
        self.wait(1.2)
        self.play(FadeOut(dipole))

        caption = None
        for stage in STAGES:
            next_caption = Text(stage.caption, font_size=27, color=INK)
            if next_caption.width > config.frame_width - 1.2:
                next_caption.scale_to_fit_width(config.frame_width - 1.2)
            next_caption.to_edge(DOWN, buff=0.56)
            previous_caption = [] if caption is None else [FadeOut(caption)]
            self.play(*previous_caption, FadeIn(next_caption), run_time=0.32)
            caption = next_caption

            # Use the geometry at the start of each stage for every arrow.
            initial = LewisDrawing(atoms, bonds)
            arrows, electrons = self.show_transfers(diagram, initial, stage.transfers)
            next_atoms = {key: replace(atom, **stage.atom_changes.get(key, {}))
                          for key, atom in atoms.items()}
            for key, order in stage.bond_changes.items():
                if order:
                    bonds[key] = order
                else:
                    del bonds[key]
            stationary = {key: replace(atom, position=atoms[key].position)
                          for key, atom in next_atoms.items()}
            self.change_diagram(diagram, LewisDrawing(stationary, bonds), 0.85 * 0.4,
                                [FadeOut(mob) for mob in [*arrows, *electrons]])
            self.change_diagram(diagram, LewisDrawing(next_atoms, bonds), 0.85 * 0.6, [])
            atoms = next_atoms
            self.wait(stage.hold)

        self.play(FadeOut(diagram), FadeOut(caption), run_time=0.5)
        final_caption = Text("Irreversible proton transfer (Step 3) drives the reaction forward",
                             font_size=24, color=YELLOW).next_to(subtitle, DOWN, buff=0.35)
        draw_profile, marker, curve = energy_diagram()
        self.play(Write(final_caption), draw_profile)
        self.play(MoveAlongPath(marker, curve), run_time=5)
        self.wait(2.5)

    def show_transfers(self, diagram, initial, transfers):
        arrows = [electron_arrow(initial, *transfer) for transfer in transfers]
        electrons = []
        for (source, _, _), arrow in zip(transfers, arrows):
            side = source[2] if source[0] == "pair" else "R"
            dots = electron_pair(side, ACCENT).scale(SCALE * 1.28).move_to(arrow[0].get_start())
            electrons.append(dots.set_z_index(6))
        self.play(*(Reveal(arrow, Create(arrow[0], run_time=0.85),
                           FadeIn(arrow[1], run_time=0.15)) for arrow in arrows), run_time=0.65)
        for source, _, _ in transfers:
            if source[0] == "pair":
                diagram.parts[source].set_opacity(0)
        self.play(*(MoveAlongPath(dots, arrow[0]) for dots, arrow in zip(electrons, arrows)),
                  run_time=0.85)
        return arrows, electrons

    def change_diagram(self, diagram, target, duration, cleanup):
        previous = diagram.parts
        appearances = {"bond": Create, "pair": GrowFromCenter}
        changes = []
        for key, part in previous.items():
            if key in target.parts:
                changes.append(Transform(part, target.parts[key]))
            else:
                changes.append(Transform(part, part.copy().set_opacity(0)))
        for key, part in target.parts.items():
            if key not in previous:
                diagram.add(part)
                changes.append(appearances.get(key[0], FadeIn)(part))
        self.play(*changes, *cleanup, run_time=duration)
        diagram.remove(*previous.values()).add(*target.parts.values())
        diagram.parts, diagram.atoms = target.parts, target.atoms
