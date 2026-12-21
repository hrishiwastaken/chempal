import numpy as np
import pytest

from chempal import (
    AbsorptionSpectrum, Band, CoordinationSphere, CrystalField, ElectronicTransition,
    Hybridization, Inversion, MolecularGeometry, alkene, bent_domains, directions,
    filling_order, rotation,
)


def advance(animation, t=1):
    animation.begin()
    animation.interpolate(t)
    if t == 1:
        animation.finish()


@pytest.mark.parametrize(("shape", "n"), [
    ("linear", 2), ("trigonal_planar", 3), ("square_planar", 4), ("tetrahedral", 4),
    ("trigonal_bipyramidal", 5), ("square_pyramidal", 5), ("octahedral", 6),
])
def test_site_counts(shape, n):
    vectors = directions(shape)
    assert vectors.shape == (n, 3)
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1)
    m = MolecularGeometry("M", ["L"] * n, shape)
    centers = [m.core.get_center()] + [node.get_center() for node in m.nodes]
    for i, center in enumerate(centers):
        assert all(np.linalg.norm(center - other) > 0.72 for other in centers[:i])


def test_enantiomers_have_opposite_handedness():
    m = MolecularGeometry("C", ["H", "F", "Br", "Cl"])
    other = m.mirrored()

    def handedness(obj):
        v = obj.vectors @ obj.view.T
        return np.linalg.det(v[1:] - v[0])

    assert abs(handedness(m)) > 1
    assert {m.descriptor([2, 3, 1, 0]), other.descriptor([2, 3, 1, 0])} == {"R", "S"}
    assert handedness(m) == pytest.approx(-handedness(other))
    advance(m.turn(111, axis=(1, 2, 3)))
    assert handedness(m) == pytest.approx(-handedness(other))
    assert m.angle(0, 1) == pytest.approx(109.4712, abs=0.001)


def test_clockwise_with_fourth_away_is_r():
    m = MolecularGeometry("C", ["Br", "Cl", "F", "H"],
                          [[0, 1, 0.5], [1, -1, 0.5], [-1, -1, 0.5], [0, 0, -1]])
    assert m.descriptor(range(4)) == "R"
    assert m.mirrored().descriptor(range(4)) == "S"


def test_continuous_inversion():
    m = Inversion("C", ["H", "D", "CH₃"], "Nu", "X")
    before = m.vectors[:3].copy()
    origin = m.links[0].get_end()
    m.set_progress(0.5)
    assert np.linalg.det(m.vectors[:3]) == pytest.approx(0, abs=1e-12)
    assert m.angle(0, 1) == pytest.approx(120)
    assert m.angle(3, 4) == pytest.approx(180)
    assert not np.allclose(origin, m.links[0].get_end())
    np.testing.assert_allclose(m.strengths[3:], 0.5)
    advance(m.invert())
    assert np.linalg.det(m.vectors[:3]) == pytest.approx(-np.linalg.det(before))
    np.testing.assert_allclose(m.strengths[3:], [1, 0])
    assert m.angle(0, 3) == pytest.approx(109.4712, abs=0.001)


def test_alkene_positions():
    labels = ["Br", "H"]
    cis = alkene(labels, labels)
    trans = alkene(labels, labels, same_side=False)
    assert cis.atoms["a0"].pos[1] == cis.atoms["b0"].pos[1]
    assert trans.atoms["a0"].pos[1] == -trans.atoms["b0"].pos[1]


def test_bond_and_lone_pair_angles():
    m = MolecularGeometry("O", ["H", "H", "LP", "LP"], bent_domains(109.47),
                          view=rotation((0, 1, 0), 30))
    display = m.angle_display(0, 1)
    advance(m.morph(bent_domains(104.5, 114)))
    display.update()
    assert display[1].get_value() == pytest.approx(104.5)
    assert m.angle(2, 3) == pytest.approx(114)


def test_ligands_move_independently():
    sphere = CoordinationSphere("Co", ["L"]*6)
    initial = sphere.nodes[1].get_center()
    advance(sphere.attach(0, 2))
    np.testing.assert_allclose(sphere.strengths, [1, 0, 1, 0, 0, 0])
    np.testing.assert_allclose(sphere.nodes[1].get_center(), initial)
    advance(sphere.attach())
    advance(sphere.detach(1))
    np.testing.assert_allclose(sphere.strengths, [1, 0, 1, 1, 1, 1])
    assert sphere.angle(0, 2) == pytest.approx(180)


def test_fields_and_spin():
    assert filling_order("octahedral", 6, False) == [
        (0, 1), (1, 1), (2, 1), (0, -1), (1, -1), (2, -1)]
    assert sum(s for _, s in filling_order("octahedral", 6, True)) == 4
    for kind in ("octahedral", "tetrahedral", "square_planar"):
        d = CrystalField(kind, 8)
        advance(d.split())
        advance(d.fill())
        levels = [g[0].get_y() for g in d.orbitals]
        assert levels == sorted(levels)
        assert sum(levels) == pytest.approx(0, abs=1e-7)
        assert len(d.spins) == 8


@pytest.mark.parametrize("kind,n", [("sp", 2), ("sp2", 3), ("sp3", 4)])
def test_hybrid_axes(kind, n):
    hybrid = Hybridization(kind)
    assert len(hybrid.axes3d) == n
    np.testing.assert_allclose(hybrid.axes3d.sum(axis=0), 0, atol=1e-8)
    advance(hybrid.generate())


def test_spectral_bands():
    b = Band("LMCT", 340, 20, 1.3)
    assert b.absorbance(340) == pytest.approx(1.3)
    assert b.absorbance(320) == pytest.approx(b.absorbance(360))
    chart = AbsorptionSpectrum([b, Band("d-d", 660, 35, 0.08)])
    assert chart.absorbance(340) > chart.absorbance(660)
    with pytest.raises(ValueError):
        Band("LMCT", 400, 0, 1)
    for kind in ["LMCT", "MLCT", "d-d"]:
        diagram = ElectronicTransition(kind)
        advance(diagram.excite())
        np.testing.assert_allclose(diagram.electron.get_center(), diagram.path.get_end(), atol=1e-7)
