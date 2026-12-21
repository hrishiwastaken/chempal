import numpy as np
import pytest
from manim import Scene, tempconfig

from chempal import (
    ChemicalBond, Diagram, ElectronArrow, Element, EnergyProfile, Equation, Molecule, ReactionArrow,
    ReactionPlayer, atom, bond, pair,
)
from examples.reactions import homolysis


def test_scaled_anchors():
    mol = (Molecule().atom("a", "O", (-2, 0), pairs=["R"])
           .atom("b", "C", (2, 0)).bond("a", "b", 2))
    view = Diagram(mol, offset=(1, -1), scale=1.5)
    np.testing.assert_allclose(view.anchor(atom("a")), [-2, -1, 0], atol=1e-6)
    np.testing.assert_allclose(view.anchor(pair("a", "R")), view.parts["pair", "a", 0].get_center())
    assert -2 < view.anchor(bond("b", "a"))[0] < 4
    assert len(view.parts["bond", "a", "b"]) == 2


def test_bond_variants_and_arrows():
    for style in ("solid", "dashed", "wedge", "hashed", "dative"):
        assert ChemicalBond((-1, 0), (1, 0), style=style).width > 0
    assert len(ReactionArrow("heat", reversible=True)) == 3
    with pytest.raises(ValueError):
        ChemicalBond((0, 0), (0, 0))
    arrow = ElectronArrow((-1, 0), (1, 0), 1, bend=-0.7)
    np.testing.assert_allclose(arrow.path.point_from_proportion(0.5), [0, -0.7, 0], atol=1e-6)
    assert len(Element("N", charge=1, pairs=["U"], radicals=["D"]).sites) == 2


def test_diagram_rejects_collisions():
    m = Molecule().atom("a", "Cl").atom("b", "Cl", (0.1, 0)).bond("a", "b")
    with pytest.raises(ValueError, match="further apart"):
        Diagram(m)


def test_equation_with_structures_and_formulas():
    gas, split, _ = homolysis()
    eq = Equation(gas, ["Cl·", "Cl·"], reversible=True, condition="light", max_width=5)
    assert eq.width == pytest.approx(5)
    assert len(eq.products) == 3
    assert eq.reactants.get_y() == pytest.approx(eq.products.get_y())
    assert eq.draw().run_time > 0
    assert split.apply(gas).charge == gas.charge


def test_player_scene_lifecycle():
    class Demo(Scene):
        def construct(self):
            original, split, join = homolysis()
            p = ReactionPlayer(self, original)
            p.draw().highlight("a").play(split, join, hold=0)
            assert p.state.atoms == original.atoms
            assert set(self.mobjects) == {p.diagram, p.caption}
            p.clear()
            assert not self.mobjects
            # An invalid second step should not play the valid first one.
            with pytest.raises(ValueError):
                p.play(split, split)
            assert p.state.atoms == original.atoms
            profile = EnergyProfile([1, 3, 0])
            self.play(profile.draw())
            self.play(profile.trace())
            np.testing.assert_allclose(profile.marker.get_center(), profile.curve.get_end(), atol=1e-6)

    with tempconfig({"dry_run": True, "quality": "low_quality", "progress_bar": "none",
                     "disable_caching": True, "verbosity": "ERROR"}):
        Demo(skip_animations=True).render()
