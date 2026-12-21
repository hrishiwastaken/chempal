"""Render with python -m manim -qm examples/geometry.py -a"""
from manim import DashedLine, FadeIn, Scene, Text, linear

from chempal import (
    CoordinationSphere, Diagram, Inversion, MolecularGeometry, alkene, bent_domains, rotation,
)
from examples.reactions import MINT, heading


def caption(label, x=0):
    return Text(label, color=MINT, font_size=24).move_to([x, -3.32, 0])


class WaldenInversion(Scene):
    def construct(self):
        heading(self, "STEREOCHEMISTRY", "Walden inversion", "SN2   /   axial attack")
        m = Inversion("C", ["H", "CH₃", "D"], "Nu", "X", radius=2.22).at([0, -0.62, 0])
        self.play(FadeIn(m))
        self.play(m.invert(to=0.5), run_time=2.1)
        label = caption("The three retained groups lie in one plane with carbon")
        self.play(FadeIn(label))
        self.wait(1)
        self.remove(label)
        self.play(m.invert(), run_time=2.1)
        self.play(FadeIn(caption("The tetrahedral center has inverted")))
        self.wait(1.2)


class Enantiomers(Scene):
    def construct(self):
        heading(self, "OPTICAL ISOMERISM", "Mirror images", "CHBrClF")
        left = MolecularGeometry("C", ["H", "Br", "Cl", "F"], radius=2.23,
                                 view=rotation((0, 0, 1), 12)).at([-3.45, -0.47, 0])
        right = left.mirrored().at([3.45, -0.47, 0])
        mirror = DashedLine([0, 1.85, 0], [0, -2.9, 0], color="#7C95AF", dash_length=0.11)
        self.play(FadeIn(left), FadeIn(mirror))
        priority = [1, 2, 3, 0]  # Br, Cl, F, H
        self.play(FadeIn(right), FadeIn(caption(f"({left.descriptor(priority)})-CHBrClF", -3.45)),
                  FadeIn(caption(f"({right.descriptor(priority)})-CHBrClF", 3.45)))
        self.play(left.turn(90), right.turn(-90), run_time=4.5, rate_func=linear)
        self.wait()


class GeometricIsomers(Scene):
    def construct(self):
        heading(self, "STEREOCHEMISTRY", "Geometric isomers", "1,2-dichloroethene")
        groups = ["Cl", "H"]
        for x, same, title in [(-3.4, True, "Z   /   same side"), (3.4, False, "E   /   opposite sides")]:
            m = Diagram(alkene(groups, groups, same_side=same), offset=(x, -0.4), scale=1.16)
            self.play(m.draw(), FadeIn(caption(title, x)), run_time=1.8)
        self.wait(1.5)


class BondAngles(Scene):
    def construct(self):
        heading(self, "ELECTRON DOMAINS", "Bond angle in water", "Two bonds   /   two lone pairs")
        m = MolecularGeometry("O", ["H", "H", "LP", "LP"], bent_domains(109.47122),
                              radius=2.35, view=rotation((0, 1, 0), 30)).at([0, -0.44, 0])
        self.play(FadeIn(m))
        measure = m.angle_display(0, 1, radius=0.92)
        self.add(measure, caption("From ideal tetrahedral geometry to the H–O–H angle"))
        self.wait(0.75)
        self.play(m.morph(bent_domains(104.5, 114)), run_time=3.2)
        self.wait(1.3)


class LigandAttachment(Scene):
    def construct(self):
        heading(self, "COORDINATION CHEMISTRY", "Building a coordination sphere", "[Co(NH₃)₆]³⁺")
        sphere = CoordinationSphere("Co³⁺", ["NH₃"] * 6, radius=1.94, approach=1.5)
        sphere.at([0, -0.7, 0])
        self.play(FadeIn(sphere))
        self.play(sphere.attach(0, 2, 1, 3, 4, 5, stagger=0.62), run_time=4)
        self.play(FadeIn(caption("Six donor sites form an octahedron")))
        self.play(sphere.turn(45, axis=(0, 0, 1)), run_time=1.8)
        self.wait(1)
