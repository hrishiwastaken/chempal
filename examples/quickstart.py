from manim import Scene

from chempal import Molecule, ReactionPlayer, presets


class ChlorineHomolysis(Scene):
    def construct(self):
        chlorine = (
            Molecule()
            .atom("left", "Cl", (-1.4, 0), pairs=("U", "L", "D"))
            .atom("right", "Cl", (1.4, 0), pairs=("U", "R", "D"))
            .bond("left", "right")
        )
        split = (
            presets.homolysis("left", "right", label="Light splits the Cl–Cl bond")
            .move("left", (-2.4, 0))
            .move("right", (2.4, 0))
        )
        ReactionPlayer(self, chlorine).draw().step(split, hold=1.5)
