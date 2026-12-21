"""Render with python -m manim -qm examples/electronic.py -a"""
from manim import FadeIn, FadeOut, Indicate, Scene

from chempal import (
    AbsorptionSpectrum, Band, CoordinationSphere, CrystalField, ElectronicTransition,
    Hybridization,
)
from examples.geometry import caption
from examples.reactions import heading


class HybridOrbitals(Scene):
    def construct(self):
        heading(self, "CHEMICAL BONDING", "Hybridization", "Orbital phases shown in two colors")
        for kind, title in [("sp", "Two sp hybrids   /   180°"),
                            ("sp2", "Three sp² hybrids   /   120°"),
                            ("sp3", "Four sp³ hybrids   /   109.5°")]:
            h = Hybridization(kind).move_to([0, -0.4, 0])
            label = caption(title)
            self.play(FadeIn(h), FadeIn(label), run_time=0.65)
            self.play(h.generate(), run_time=1.9)
            self.wait(1.2)
            self.play(FadeOut(h), FadeOut(label), run_time=0.5)


class OctahedralSplitting(Scene):
    def construct(self):
        heading(self, "CRYSTAL FIELD THEORY", "Octahedral splitting", "[Co(NH₃)₆]³⁺   /   low spin d⁶")
        sphere = CoordinationSphere("Co³⁺", ["NH₃"] * 6, radius=1.88, approach=1.46)
        sphere.at([-3.62, -0.55, 0])
        field = CrystalField("octahedral", electrons=6, high_spin=False).shift([3.0, -0.65, 0])
        self.play(FadeIn(sphere), FadeIn(field))
        self.wait(0.65)
        self.play(sphere.attach(stagger=0.08), field.split(), run_time=3.2)
        self.play(field.fill(), FadeIn(caption("Six electrons fill the three lower orbitals")),
                  run_time=2.5)
        self.wait(1.5)


class AbsorptionBands(Scene):
    def construct(self):
        heading(self, "UV–VISIBLE SPECTROSCOPY", "Electronic transitions", "Illustrative bands")
        bands = [Band("LMCT", 310, 31, 1), Band("MLCT", 466, 39, 0.65), Band("d-d", 675, 43, 0.12)]
        chart = AbsorptionSpectrum(bands).shift([2.48, -0.12, 0])
        self.play(chart.draw(), run_time=2.3)
        names = ["Ligand-to-metal charge transfer", "Metal-to-ligand charge transfer",
                 "Excitation between metal d levels"]
        for i, (band, name) in enumerate(zip(bands, names)):
            diagram = ElectronicTransition(band.kind, gap=2.72 * 310 / band.wavelength)
            diagram.shift([-4.15, -0.3, 0])
            label = caption(name)
            self.play(FadeIn(diagram), FadeIn(label), run_time=0.4)
            self.play(diagram.excite(), Indicate(chart.peaks[i], scale_factor=1.28), run_time=1.65)
            self.wait(0.7)
            if i != len(bands)-1:
                self.play(FadeOut(diagram), FadeOut(label), run_time=0.4)
