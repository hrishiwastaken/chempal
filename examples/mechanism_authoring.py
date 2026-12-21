"""Render with python -m manim -qm examples/mechanism_authoring.py -a."""
from manim import DOWN, FadeIn, Scene, Text

from chempal import Diagram, Molecule, ReactionPlayer, Step, atom, bond, pair
from examples.reactions import MUTED, heading


def carbonyl_addition():
    reactants = (
        Molecule()
        .atom("carbonyl", "C", (0.25, 0))
        .attach("carbonyl", "oxygen", "O", angle="R", length=1.8, order=2,
                pairs=2, charge_at="auto")
        .attach("carbonyl", "alkyl", "CH₃", angle=120, length=1.48)
        .attach("carbonyl", "hydrogen", "H", angle=240, length=1.48)
        .atom("hydroxide", "O", (-3.28, -0.10), charge=-1, pairs=3, charge_at="auto")
        .attach("hydroxide", "hydroxide_h", "H", angle="L", length=1.28)
    )
    attack = (
        Step("Addition gives the tetrahedral intermediate")
        .transfer(pair("hydroxide"), bond("hydroxide", "carbonyl"), bend=0.60,
                  aim_at=atom("carbonyl"), label="The hydroxide lone pair attacks carbon")
        .transfer(bond("carbonyl", "oxygen"), pair("oxygen"), bend=0.46,
                  aim_at=atom("oxygen", "UL"),
                  label="The C=O π electrons move onto oxygen")
        .move_relative("hydroxide", "carbonyl", angle=185, length=1.56)
        .move_relative("hydroxide_h", "hydroxide", angle=200, length=1.20)
        .move_relative("alkyl", "carbonyl", angle=110, length=1.58)
        .move_relative("hydrogen", "carbonyl", angle=260, length=1.58)
    )
    return reactants, attack


class SequentialAddition(Scene):
    def construct(self):
        heading(self, "MECHANISM AUTHORING", "Two arrows, one reaction step", "Carbonyl addition")
        reactants, attack = carbonyl_addition()
        player = ReactionPlayer(self, reactants, offset=(0.52, -0.34))
        player.draw()
        player.step(attack, stagger=True, arrow_hold=1.0, hold=1.6)


class FusedRings(Scene):
    def construct(self):
        heading(self, "MOLECULAR LAYOUT", "Fusing a five-membered ring", "Phthalimide")
        scaffold = Molecule().ring(
            ["a", "b", "c", "d", "e", "f"], center=(-1.12, -0.06), radius=1.38,
            start_angle=-30, orders=[1, 2, 1, 2, 1, 2],
        )
        ring = scaffold.copy().fuse("a", "b", ["carbonyl_top", "n", "carbonyl_bottom"])
        ring.edit("n", symbol="NH")
        ring.attach("carbonyl_top", "oxygen_top", "O", angle=67, length=1.23, order=2)
        ring.attach("carbonyl_bottom", "oxygen_bottom", "O", angle=-67, length=1.23, order=2)
        first = Diagram(scaffold, offset=(0, -0.34))
        final = Diagram(ring, offset=(0, -0.34))
        shared_edge = first.parts["bond", "a", "b"]
        marker = Text("The existing bond becomes the shared edge", color=MUTED, font_size=23)
        marker.to_edge(DOWN, buff=0.67)
        self.play(first.draw(), run_time=1.5)
        self.play(shared_edge.animate.set_color("#57DFCB"), FadeIn(marker), run_time=0.68)
        self.remove(first)
        self.play(final.draw(), run_time=2.2)
        self.wait(1.15)
