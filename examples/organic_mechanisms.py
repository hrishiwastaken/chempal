"""Render E2Elimination, Cannizzaro, or AldolAddition with Manim.

The scenes are teaching diagrams. AldolAddition starts from a carbon-centered
enolate contributor, and Cannizzaro shows hydride transfer directly between
the two partners.
"""
from manim import Scene

from chempal import Molecule, ReactionPlayer, Step, atom, bond, pair
from examples.reactions import heading


def e2_elimination():
    substrate = (
        Molecule()
        .atom("base", "O", (-3.65, 1.03), pairs=("U", "R", "D"), charge=-1, charge_at="UL")
        .atom("ethyl", "Et", (-5.05, 1.03))
        .atom("beta", "CH₂", (-1.05, -0.3))
        .atom("alpha", "CH", (1.05, -0.3))
        .atom("h", "H", (-1.65, 1.03))
        .atom("br", "Br", (1.65, -1.63), pairs=("U", "R", "D"))
        .atom("methyl", "CH₃", (2.7, 0.67))
        .bond("ethyl", "base")
        .bond("beta", "alpha")
        .bond("beta", "h")
        .bond("alpha", "br")
        .bond("alpha", "methyl")
    )
    eliminate = (
        Step("In one concerted step, the base takes H and bromide leaves")
        .transfer(pair("base", "R"), bond("base", "h"), aim_at=atom("h", "L"), bend=0.64)
        .transfer(bond("beta", "h"), bond("beta", "alpha"), bend=0.55)
        .transfer(bond("alpha", "br"), pair("br", "L"), aim_at=atom("br", "UL"), bend=-0.55)
        .move("h", (-2.38, 1.03))
        .move("br", (3.98, -1.33))
    )
    return substrate, eliminate


class E2Elimination(Scene):
    def construct(self):
        heading(self, "ORGANIC MECHANISMS", "E2 elimination", "2-bromopropane → propene")
        substrate, eliminate = e2_elimination()
        player = ReactionPlayer(self, substrate, offset=(0.45, -0.22))
        player.draw()
        player.step(eliminate, draw_time=1.0, travel_time=1.05, change_time=1.0, hold=1.8)


def cannizzaro():
    reactants = (
        Molecule()
        .atom("ph1", "Ph", (-4.4, 0.38))
        .atom("c1", "C", (-2.8, 0.38))
        .atom("o1", "O", (-2.8, 1.82), pairs=("L", "U"), charge_at="UL")
        .atom("h1", "H", (-1.3, 0.38))
        .bond("ph1", "c1").bond("c1", "o1", order=2).bond("c1", "h1")
        .atom("base", "O", (-2.8, -1.72), pairs=("U", "L", "D"), charge=-1, charge_at="DL")
        .atom("proton", "H", (-1.5, -1.72)).bond("base", "proton")
        .atom("c2", "C", (2.65, 0.38))
        .atom("o2", "O", (2.65, 1.82), pairs=("U", "R"))
        .atom("ph2", "Ph", (4.25, 0.38))
        .atom("h2", "H", (2.65, -1.12))
        .bond("c2", "o2", order=2).bond("c2", "ph2").bond("c2", "h2")
    )
    addition = (
        Step("Hydroxide adds to one aldehyde")
        .transfer(pair("base", "U"), bond("base", "c1"), aim_at=atom("c1"), bend=-0.35)
        .transfer(bond("c1", "o1"), pair("o1", "R"), bend=-0.48)
        .move("base", (-2.8, -1.1))
        .move("proton", (-1.5, -1.4))
        .move("ph1", (-4.3, 0.66))
        .move("h1", (-1.3, -0.02))
    )
    reduction = (
        Step("Hydride transfers directly to the second aldehyde")
        .transfer(pair("o1", "R"), bond("c1", "o1"), bend=-0.45)
        .transfer(bond("c1", "h1"), bond("h1", "c2"), aim_at=atom("c2"), bend=-0.45)
        .transfer(bond("c2", "o2"), pair("o2", "L"), bend=0.50)
        .move("ph1", (-4.4, 0.38))
        .move("h1", (1.15, -0.2))
        .move("h2", (2.65, -1.25))
        .move("ph2", (4.2, 0.65))
    )
    neutralization = (
        Step("Proton transfer gives benzoate and benzyl alcohol")
        .transfer(pair("o2", "L"), bond("o2", "proton"), aim_at=atom("proton"), bend=-0.40)
        .transfer(bond("proton", "base"), pair("base", "R"), bend=-0.50)
        .move("proton", (1.23, 1.82))
    )
    return reactants, (addition, reduction, neutralization)


class Cannizzaro(Scene):
    def construct(self):
        heading(self, "ORGANIC MECHANISMS", "Cannizzaro reaction", "Benzaldehyde disproportionation")
        reactants, steps = cannizzaro()
        player = ReactionPlayer(self, reactants, scale=0.95, offset=(0, -0.3))
        player.draw().play(*steps, hold=1.15, draw_time=0.8, travel_time=1.05)
        self.wait(1)


def aldol_addition():
    reactants = (
        Molecule()
        .atom("formyl", "CHO", (-5.17, -0.26))
        .atom("enolate", "CH₂", (-3.24, -0.26), pairs=("R",), charge=-1, charge_at="UL")
        .bond("formyl", "enolate")
        .atom("carbonyl", "C", (0.3, -0.28))
        .atom("oxygen", "O", (1.61, 0.90), pairs=("U", "L"))
        .atom("methyl", "CH₃", (2.24, -0.72))
        .atom("aldehyde_h", "H", (-0.05, -1.77))
        .bond("carbonyl", "oxygen", order=2)
        .bond("carbonyl", "methyl")
        .bond("carbonyl", "aldehyde_h")
        .atom("water", "O", (4.69, 0.98), pairs=("R", "D"), charge_at="UR")
        .atom("proton", "H", (3.53, 1.61))
        .atom("water_h", "H", (5.58, 0.19))
        .bond("water", "proton").bond("water", "water_h")
    )
    addition = (
        Step("The enolate carbon adds to the second ethanal")
        .transfer(pair("enolate", "R"), bond("enolate", "carbonyl"),
                  aim_at=atom("carbonyl"), bend=0.61)
        .transfer(bond("carbonyl", "oxygen"), pair("oxygen", "R"),
                  aim_at=atom("oxygen", "UR"), bend=-0.51)
        .move("enolate", (-1.31, -0.28))
        .move("formyl", (-3.24, -0.28))
    )
    protonation = (
        Step("Water protonates the alkoxide to give a β-hydroxy aldehyde")
        .transfer(pair("oxygen", "R"), bond("oxygen", "proton"),
                  aim_at=atom("proton"), bend=0.53)
        .transfer(bond("proton", "water"), pair("water", "U"), bend=0.46)
        .move("proton", (2.78, 1.85))
        .shift_component("water", (0.26, -0.34))
    )
    return reactants, (addition, protonation)


class AldolAddition(Scene):
    def construct(self):
        heading(self, "ORGANIC MECHANISMS", "Aldol addition", "Ethanal → 3-hydroxybutanal")
        reactants, steps = aldol_addition()
        player = ReactionPlayer(self, reactants, scale=0.93, offset=(0, -0.31))
        player.draw().play(*steps, hold=1.35, draw_time=0.85, travel_time=1.05)
        self.wait(1)
