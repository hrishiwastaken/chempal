"""Render with python -m manim -qm examples/interactions.py -a."""
import numpy as np
from manim import Circle, DOWN, FadeIn, FadeOut, LaggedStart, LEFT, RIGHT, Scene, Text, VGroup

from chempal import (
    AtomicOrbital, Contact, Diagram, Dipole, ElectronConfiguration,
    HydrogenBond, Hyperconjugation, InducedDipole, InductiveEffect, MolecularAssembly,
    Molecule, OrbitalOverlap, ReactionPlayer, ResonanceEffect, ResonanceForms, Step, atom, bond, pair,
)

from examples.reactions import MINT, MUTED, heading


def note(text):
    return Text(text, font_size=23, color=MUTED).to_edge(DOWN, buff=0.61)


def acetate():
    structure = (Molecule().atom("m", "CH₃", (-1.8, 0)).atom("c", "C", (0, 0))
                 .atom("a", "O", (1.55, 0.95), pairs=("U", "R"))
                 .atom("b", "O", (1.55, -0.95), charge=-1, pairs=("R", "D", "L"))
                 .bond("m", "c").bond("c", "a", 2).bond("c", "b"))
    shift = (Step().transfer(pair("b", "L"), bond("b", "c"))
             .transfer(bond("c", "a"), pair("a", "L")))
    return structure, shift.apply(structure)


class ResonanceContributors(Scene):
    def construct(self):
        heading(self, "ELECTRON DELOCALIZATION", "Two contributors, one hybrid", "Acetate")
        forms = ResonanceForms(*acetate()).shift(0.03 * DOWN)
        self.play(forms.draw(), run_time=2.1)
        self.wait(0.6)
        hybrid = forms.hybrid()
        hybrid.shift(0.20 * DOWN)
        caption = note("The two C–O bonds are equivalent in the resonance hybrid")
        self.play(FadeOut(forms), FadeIn(hybrid), FadeIn(caption), run_time=1.15)
        self.wait(1.1)


class SubstituentEffects(Scene):
    def construct(self):
        heading(self, "ELECTRONIC EFFECTS", "Donation and withdrawal", "+I   /   −I   /   +R   /   −R")
        frames = [
            (Molecule().atom("a", "CH₃", (-2.8, 0)).atom("b", "CH₂", (0, 0), charge=1).bond("a", "b"),
             lambda d: InductiveEffect(d, ["a", "b"], "+I"), "+I   Alkyl donation"),
            (Molecule().atom("a", "Cl", (-3, 0)).atom("b", "CH₂", (0, 0))
             .atom("c", "CH₃", (2.7, 0)).bond("a", "b").bond("b", "c"),
             lambda d: InductiveEffect(d, ["a", "b", "c"], "-I"), "−I   Chlorine withdrawal"),
            (Molecule().atom("a", "O", (-3, 0), pairs=("R", "D")).atom("b", "CH", (0, 0))
             .atom("c", "CH₂", (2.7, 0)).bond("a", "b").bond("b", "c", 2),
             lambda d: ResonanceEffect(d, [(pair("a", "R"), bond("a", "b")),
                                            (bond("b", "c"), atom("c", "U"))], "+R", label="+R"),
             "+R   Lone-pair donation from the methoxy oxygen"),
            (Molecule().atom("a", "CH₂", (-3, 0)).atom("b", "CH", (-0.85, 0))
             .atom("c", "CH", (1.4, 0)).atom("d", "O", (3.55, 0), pairs=("R", "D"))
             .bond("a", "b", 2).bond("b", "c").bond("c", "d", 2),
             lambda d: ResonanceEffect(d, [(bond("a", "b"), bond("b", "c")),
                                            (bond("c", "d"), atom("d", "U"))], "-R", label="−R"),
             "−R   Withdrawal into a conjugated carbonyl"),
        ]
        frames[2][0].atom("m", "CH₃", (-4.75, -0.75)).bond("m", "a")
        for molecule, make_effect, label in frames:
            diagram = Diagram(molecule, offset=(0, -0.57))
            footer = note(label)
            self.play(FadeIn(diagram), FadeIn(footer), run_time=0.4)
            effect = make_effect(diagram)
            self.play(effect.draw(), run_time=0.92)
            self.wait(0.75)
            self.play(FadeOut(diagram), FadeOut(effect), FadeOut(footer), run_time=0.35)


class HyperconjugativeMechanism(Scene):
    def construct(self):
        heading(self, "ELECTRONIC EFFECTS", "Stabilizing a carbocation", "σ → p donation")
        reactant = (Molecule().atom("h", "H", (-4.0, -0.35))
                    .atom("m", "CH₂", (-2.15, 0)).atom("c", "CH₂", (0.45, 0), charge=1)
                    .atom("o", "O", (3.7, 0), charge=-1, pairs=("L", "U", "R"))
                    .atom("oh", "H", (5.12, 0)).bond("h", "m").bond("m", "c").bond("o", "oh"))
        player = ReactionPlayer(self, reactant, offset=(0, -0.55))
        player.draw()
        hyper = Hyperconjugation(player.diagram, bond("h", "m"), atom("c", "U"), bend=0.8)
        attack = (Step("The hydroxide lone pair forms a C–O bond")
                  .transfer(pair("o", "L"), bond("c", "o"), bend=0.76, aim_at=atom("c", "R"))
                  .shift(("o", "oh"), (-1.1, 0)))
        self.play(hyper.draw(), run_time=1.0)
        self.wait(1.15)
        self.play(FadeOut(hyper))
        player.step(attack, hold=1.2)


def water(orientation=0):
    c, s = np.cos(orientation), np.sin(orientation)
    def position(x, y):
        return c*x - s*y, s*x + c*y
    turns = np.rad2deg(orientation)
    return (Molecule().atom("o", "O", (0, 0), pairs=(135 + turns, 225 + turns))
            .atom("a", "H", position(0.85, 0.95)).atom("b", "H", position(0.85, -0.95))
            .bond("o", "a").bond("o", "b"))


class Hydration(Scene):
    def construct(self):
        heading(self, "INTERMOLECULAR FORCES", "A hydration shell", "Na⁺ in water")
        views = {"ion": Molecule().atom("na", "Na", charge=1)}
        for i, angle in enumerate(np.deg2rad([11, 131, 250])):
            direction = np.array([np.cos(angle), np.sin(angle), 0])
            views[f"w{i}"] = Diagram(water(angle), scale=0.77)
            views[f"w{i}"].shift(direction * 2.57 + 0.39 * DOWN)
        assembly = MolecularAssembly(views)
        assembly.fragments["ion"].shift(0.39 * DOWN)
        self.play(assembly.draw(), run_time=1.85)
        contacts = [Contact(assembly, f"w{i}.o", "ion.na", dots=8, color=MINT) for i in range(3)]
        self.play(*[contact.draw() for contact in contacts], run_time=0.7)
        self.play(*[assembly.approach(f"w{i}.o", "ion.na", distance=1.74, path_arc=0.14)
                    for i in range(3)], run_time=2.1)
        self.play(FadeIn(note("The oxygen ends point toward the ion")), run_time=0.65)
        self.wait(1.0)


class PolarInteractions(Scene):
    def construct(self):
        heading(self, "INTERMOLECULAR FORCES", "Dipoles and hydrogen bonds", "Polarization")
        water_left = Diagram(water(), offset=(-3.88, -0.75))
        water_right = Diagram(water(), offset=(1.75, 0.45))
        waters = MolecularAssembly({"left": water_left, "right": water_right})
        self.play(waters.draw(), run_time=1.55)
        connection = HydrogenBond(waters, "left.a", "right.o", label="O–H···O")
        self.play(connection.draw(), waters.approach("right.o", "left.a", distance=1.72),
                  run_time=1.55)
        self.wait(0.55)
        self.play(FadeOut(connection), FadeOut(waters))

        hcl = Molecule().atom("cl", "Cl", (-4.5, -0.45)).atom("h", "H", (-2.65, -0.45)).bond("cl", "h")
        iodine = Molecule().atom("near", "I", (1.2, -0.45)).atom("far", "I", (4.1, -0.45)).bond("near", "far")
        system = MolecularAssembly({"polar": hcl, "target": iodine})
        permanent = Dipole(system, "polar.h", "polar.cl", strength=0, offset=-0.75, show_density=True)
        induced = InducedDipole(system, "target.near", "target.far", offset=-0.75)
        self.play(system.draw(), run_time=1.45)
        self.add(permanent, induced)
        self.play(permanent.polarize(), run_time=1.0)
        self.play(induced.polarize(to=0.8), system.approach("target.near", "polar.h", distance=2.2),
                  run_time=1.8)
        self.play(FadeIn(note("The positive end of HCl pulls electron density toward the near end of I₂")))
        self.wait(1.3)


class MicelleAssembly(Scene):
    def construct(self):
        heading(self, "MOLECULAR ASSEMBLY", "Surfactants around oil", "Micelle schematic")
        center = np.array([0, -0.48, 0])
        oil = Circle(radius=0.91, fill_color="#ECAF68", fill_opacity=0.21,
                     stroke_width=2.0, color="#ECAF68").move_to(center)
        oil_label = Text("Oil", color="#F4C680", font_size=25).move_to(center)
        surfactant = Molecule().atom("head", "●", (0, 0), color=MINT)
        previous = "head"
        for i in range(1, 5):
            key = f"t{i}"
            surfactant.atom(key, "", (-i * 0.30, 0.12 * (-1)**i)).bond(previous, key)
            previous = key
        fragments, moves = {}, []
        for i, angle in enumerate(np.arange(9) * 2 * np.pi / 9 + 0.18):
            direction = np.array([np.cos(angle), np.sin(angle), 0])
            diagram = Diagram(surfactant, scale=0.94).rotate(angle + 0.38 * (-1)**i,
                                                          about_point=np.zeros(3))
            diagram.shift(center + direction * (2.7 + 0.65 * abs(direction[0])))
            fragments[f"s{i}"] = diagram
            moves.append((diagram, angle, direction))
        group = MolecularAssembly(fragments)
        self.play(FadeIn(oil), FadeIn(oil_label), group.draw(), run_time=1.7)
        animations = []
        for i, (diagram, angle, direction) in enumerate(moves):
            head = diagram.anchor(atom("head"))
            shift = center + direction * 2.17 - head
            animations.append(diagram.animate.rotate(-0.38 * (-1)**i, about_point=head).shift(shift))
        self.play(LaggedStart(*animations, lag_ratio=0.14), run_time=2.5)
        self.play(FadeIn(note("Hydrophilic heads face the water while tails surround the oil")))
        self.wait(1.3)


class OrbitalsAndConfiguration(Scene):
    def construct(self):
        heading(self, "ATOMIC ORBITALS", "Orbital phases and occupancy", "Nitrogen")
        gallery = VGroup()
        for kind, label in [("s", "s"), ("pz", "p"), ("dz2", "d"), ("fxyz", "f")]:
            orbital = AtomicOrbital(kind, radius=0.87, resolution=22)
            tag = Text(label, font_size=23, color=MINT).next_to(orbital, DOWN, buff=0.24)
            gallery.add(VGroup(orbital, tag))
        gallery.arrange(RIGHT, buff=0.92).shift(0.10 * DOWN)
        self.play(LaggedStart(*[FadeIn(m) for m in gallery], lag_ratio=0.3), run_time=1.85)
        self.wait(0.7)
        config = ElectronConfiguration("N").scale(1.48).shift(0.35 * DOWN)
        self.play(FadeOut(gallery))
        self.play(config.draw(), run_time=1.15)
        self.play(config.fill(), run_time=1.6)
        self.play(FadeIn(note("The three 2p orbitals fill singly before pairing")))
        self.wait(1.1)


class Overlap(Scene):
    def construct(self):
        heading(self, "ATOMIC ORBITALS", "Phase and overlap", "p–p π overlap")
        good = OrbitalOverlap("pi").shift(LEFT * 3.15 + DOWN * 0.35)
        bad = OrbitalOverlap("pi", antibonding=True).shift(RIGHT * 3.15 + DOWN * 0.35)
        self.play(good.draw(), run_time=1.15)
        self.play(bad.draw(), run_time=1.15)
        self.wait(1.4)
