import numpy as np
import pytest
from manim import RIGHT

from chempal import (
    AtomicOrbital, Contact, Diagram, Dipole, ElectronConfiguration, HydrogenBond,
    Hyperconjugation, InducedDipole, InductiveEffect, MolecularAssembly, Molecule,
    OrbitalOverlap, ResonanceEffect, ResonanceForms, atom, bond, electron_configuration, pair,
)
from examples.interactions import acetate, water


def finish(animation):
    animation.begin()
    animation.interpolate(1)
    animation.finish()


def test_live_assembly_contact_and_approach():
    system = MolecularAssembly({
        "water": Diagram(water()).shift(3 * RIGHT),
        "ion": Molecule().atom("na", "Na", charge=1),
    })
    contact = Contact(system, "water.o", "ion.na", label="Ion–dipole")
    old_points = [m.get_center() for m in contact.dots]
    finish(system.approach("water.o", "ion.na", distance=1.8, path_arc=0.25).build())
    contact.update()
    a, b = (system.anchor(atom(key)) for key in ("water.o", "ion.na"))
    assert np.linalg.norm(a - b) == pytest.approx(1.8)
    assert not np.allclose(old_points, [m.get_center() for m in contact.dots])
    system.fragments["water"].shift(-a + b)
    contact.update()
    assert contact.dots[0].get_fill_opacity() == 0
    system.fragments["water"].shift(2.5 * RIGHT)
    contact.update()
    assert contact.dots[0].get_fill_opacity() == 1
    with pytest.raises(ValueError, match="different fragments"):
        system.approach("water.o", "water.a")
    assert isinstance(HydrogenBond(system, "water.a", "ion.na"), Contact)


def test_dipole_formation_and_direction():
    diatomic = Diagram(Molecule().atom("a", "Cl", (-2, 0)).atom("b", "Cl", (2, 0)).bond("a", "b"))
    dipole = InducedDipole(diatomic, "a", "b", inducing_sign=1)
    assert dipole.strength == 0 and len(dipole.density) == 8
    finish(dipole.polarize(to=0.85))
    assert dipole.strength == pytest.approx(0.85)
    assert dipole.arrow.get_end()[0] < dipole.arrow.get_start()[0]
    reverse = Dipole(diatomic, "a", "b")
    assert reverse.arrow.get_end()[0] > reverse.arrow.get_start()[0]


def test_inductive_direction_and_visual_attenuation():
    chain = Diagram(Molecule().atom("a", "Cl", (-3, 0)).atom("b", "CH₂")
                    .atom("c", "CH₃", (3, 0)).bond("a", "b").bond("b", "c"))
    draw = InductiveEffect(chain, ["a", "b", "c"], "-I")
    assert draw.arrows[0].get_start()[0] > draw.arrows[0].get_end()[0]
    assert draw.arrows[0].get_stroke_opacity() > draw.arrows[1].get_stroke_opacity()
    donation = InductiveEffect(chain, ["a", "b", "c"], "+I")
    assert donation.arrows[0].get_start()[0] < donation.arrows[0].get_end()[0]
    with pytest.raises(ValueError, match="needs a bond"):
        InductiveEffect(chain, ["a", "c"])


def test_resonance_contributors_and_overlay():
    left, right = acetate()
    figures = ResonanceForms(left, right)
    for oxygen in ["a", "b"]:
        assert figures.average_bond_order("c", oxygen) == pytest.approx(1.5)
    assert len(figures.hybrid()) == 5
    with pytest.raises(ValueError, match="same atoms"):
        ResonanceForms(left, right.copy().unbond("c", "a"))
    diagram = Diagram(left)
    effects = [
        ResonanceEffect(diagram, [(pair("b", "L"), bond("c", "b"))], "+R"),
        Hyperconjugation(diagram, bond("c", "m"), atom("a")),
    ]
    starts = [effect.arrows[0].path.get_start() for effect in effects]
    diagram.shift(RIGHT)
    for effect, start in zip(effects, starts):
        assert effect.draw().mobject is effect
        effect.update()
        np.testing.assert_allclose(effect.arrows[0].path.get_start(), start + RIGHT)


def test_configurations_and_hund_filling():
    assert electron_configuration("Fe", 2)["3d"] == 6
    assert "4s" not in electron_configuration("Fe", 2)
    assert electron_configuration("Cr")["3d"] == 5
    assert electron_configuration("Pd")["4d"] == 10
    assert electron_configuration("Lr")["7p"] == 1
    for number in range(1, 119):
        assert sum(electron_configuration(number).values()) == number
    config = ElectronConfiguration(occupations="[He] 2s2 2p⁴", shorthand=True)
    assert config.notation == "[He]  2s²  2p⁴"
    assert len(config.shells["2p"]) == 3
    directions = [int(np.sign(arrow.get_end()[1] - arrow.get_start()[1])) for arrow in config.spins]
    assert directions == [1, -1, 1, 1, 1, -1]
    finish(config.fill())
    assert all(arrow.get_stroke_opacity() == 1 for arrow in config.spins)
    with pytest.raises(ValueError, match="occupancy"):
        ElectronConfiguration(occupations="2p7")


@pytest.mark.parametrize("kind", ["s", "px", "3dz²", "dx2-y2", "fxyz"])
def test_orbital_models_have_visible_geometry(kind):
    view = AtomicOrbital(kind, resolution=8)
    assert len(view) > 20 and view.width > 0 and view.height > 0
    assert view.draw().mobject is view


def test_overlap_diagram():
    view = OrbitalOverlap("pi", antibonding=True)
    assert view.width > 2.5
    assert view.draw().mobject is view
