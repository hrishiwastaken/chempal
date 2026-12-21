"""Render with python -m manim -qm examples/reactions.py -a"""
from manim import (
    DOWN, LEFT, RIGHT, UP, Line, Scene, Text, VGroup,
)

from chempal import (
    EnergyProfile, Equation, Molecule, ReactionPlayer, presets,
)

INK = "#EAF1FA"
MUTED = "#A8BDD4"
MINT = "#57DFCB"


def heading(scene, field, title, formula):
    scene.camera.background_color = "#0C1626"
    small = Text(field, font_size=17, color=MINT, weight="BOLD")
    name = Text(title, font_size=34, weight="BOLD", color=INK)
    head = VGroup(small, name).arrange(DOWN, aligned_edge=LEFT, buff=0.15)
    head.to_corner(UP + LEFT, buff=0.58)
    eq = Text(formula, font_size=23, color=MUTED).to_edge(RIGHT, buff=0.58)
    eq.set_y(name.get_y())
    line = Line([-6.52, 2.25, 0], [6.52, 2.25, 0], color="#33475F", stroke_width=1.5)
    scene.add(head, eq, line)


def substitution():
    reactants = (
        Molecule()
        .atom("h", "H", (-5.15, 0))
        .atom("o", "O", (-3.65, 0), charge=-1, pairs=("U", "R", "D"), charge_at="UL")
        .atom("c", "C", (0, 0))
        .atom("br", "Br", (2.65, 0), pairs=("U", "R", "D"))
        .atom("h1", "H", (-0.46, 1.63))
        .atom("h2", "H", (-1.18, -1.25))
        .atom("h3", "H", (0.39, -1.65))
        .bond("h", "o").bond("c", "br").bond("c", "h1")
        .bond("c", "h2", style="wedge").bond("c", "h3", style="hashed")
    )
    attack = (
        presets.displacement("o", "c", "br", bends=(0.86, 0.71),
                             label="Oxygen donates a pair as the C–Br bond breaks")
        .shift(["h", "o"], (1.68, 0)).move("br", (3.88, 0))
        .move("h1", (0.46, 1.63)).move("h2", (-0.39, -1.65)).move("h3", (1.18, -1.25))
    )
    return reactants, attack


class Substitution(Scene):
    def construct(self):
        heading(self, "ORGANIC CHEMISTRY", "Backside attack", "HO⁻ + CH₃Br  →  CH₃OH + Br⁻")
        reactants, attack = substitution()
        player = ReactionPlayer(self, reactants, offset=(0.55, -0.3), scale=1.1)
        player.draw().highlight("o").step(attack, draw_time=1, travel_time=1.1,
                                          change_time=1.25, hold=1.8)


class Redox(Scene):
    def construct(self):
        heading(self, "INORGANIC CHEMISTRY", "Electron transfer", "Fe²⁺ + Ce⁴⁺  →  Fe³⁺ + Ce³⁺")
        ions = Molecule().atom("fe", "Fe", (-2, 0), charge=2).atom("ce", "Ce", (2, 0), charge=4)
        oxidation = presets.redox("fe", "ce", bend=-0.92,
                                  label="Iron loses one electron and cerium gains it")
        ReactionPlayer(self, ions, scale=1.6, offset=(0, 0.1)).draw().step(oxidation, hold=1.8)


def homolysis():
    chlorine = (Molecule().atom("a", "Cl", (-1.45, 0), pairs=("U", "L", "D"))
                .atom("b", "Cl", (1.45, 0), pairs=("U", "R", "D")).bond("a", "b"))
    split = (presets.homolysis("a", "b", label="Light splits the bond evenly between the atoms")
             .move("a", (-2.45, 0)).move("b", (2.45, 0)))
    join = (presets.coupling("a", "b", label="The radicals recombine to form a shared pair")
            .move("a", (-1.45, 0)).move("b", (1.45, 0)))
    return chlorine, split, join


class RadicalCycle(Scene):
    def construct(self):
        heading(self, "RADICAL CHEMISTRY", "Homolysis and recombination", "Cl₂  ⇌  2 Cl·")
        chlorine, split, join = homolysis()
        player = ReactionPlayer(self, chlorine, scale=1.55, offset=(0, -0.45))
        player.draw().play(split, join, hold=1.45)


class ReactionEnergy(Scene):
    def construct(self):
        heading(self, "PHYSICAL CHEMISTRY", "A two-step reaction", "Relative energy")
        profile = EnergyProfile([0, 4, 0.25, 2.7, -2.2],
                                ["Reactants", "TS 1", "Intermediate", "TS 2", "Products"],
                                width=10.7, height=4.2)
        profile.move_to([0, -0.66, 0])
        self.play(profile.draw(), run_time=2.2)
        self.play(profile.trace(), run_time=4.2)
        self.wait(1.2)


class Equilibrium(Scene):
    def construct(self):
        heading(self, "PHYSICAL CHEMISTRY", "A reversible reaction", "Gas phase")
        equation = Equation(["N₂ (g)", "3 H₂ (g)"], "2 NH₃ (g)",
                            condition="Fe", reversible=True)
        equation.scale(1.4).shift(DOWN * 0.6)
        self.play(equation.draw(), run_time=3.6)
        self.wait(1.5)
