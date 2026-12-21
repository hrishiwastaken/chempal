import pytest

from chempal import Molecule, Step, atom, bond, pair, presets, radical
from examples.reactions import homolysis, substitution


def test_displacement_tracks_electrons_and_charge():
    mol, step = substitution()
    product = step.apply(mol)
    assert ("br", "c") not in product.bonds
    assert ("c", "o") in product.bonds
    assert product.atoms["o"].charge == 0
    assert product.atoms["br"].charge == -1
    assert len(product.atoms["o"].pairs) == 2
    assert len(product.atoms["br"].pairs) == 4
    assert product.charge == mol.charge == -1
    assert mol.atoms["o"].charge == -1 and ("br", "c") in mol.bonds


def test_radical_cycle_round_trip():
    mol, split, join = homolysis()
    radicals = split.apply(mol)
    assert not radicals.bonds
    assert [a.radicals for a in radicals.atoms.values()] == [(0,), (180,)]
    product = join.apply(radicals)
    assert product.bonds == mol.bonds
    assert product.atoms == mol.atoms


def test_proton_transfer():
    m = (Molecule().atom("base", "NH₃", (-3, 0), pairs=["R"])
         .atom("h", "H").atom("acid", "Cl", (2, 0)).bond("acid", "h"))
    result = presets.proton_transfer("base", "h", "acid").move("h", (-1.4, 0)).apply(m)
    assert result.atoms["base"].charge == 1
    assert result.atoms["acid"].charge == -1
    assert result.atoms["h"].charge == 0
    assert result.atoms["h"].pos == (-1.4, 0)


def test_addition_changes_bond_order():
    m = (Molecule().atom("n", "N", (-2, 0), pairs=["R"])
         .atom("c", "C").atom("o", "O", (2, 0)).bond("c", "o", 2))
    result = presets.displacement("n", "c", "o", to_side="D").apply(m)
    assert result.bonds["c", "o"].order == 1
    assert result.bonds["c", "n"].order == 1
    assert result.atoms["n"].charge == 1
    assert result.atoms["o"].charge == -1


def test_implicit_electron_transfer():
    ions = Molecule().atom("a", "Fe", charge=2).atom("b", "Ce", (2, 0), charge=4)
    result = presets.redox("a", "b").apply(ions)
    assert [a.charge for a in result.atoms.values()] == [3, 3]


def test_skeletal_ring_resonance():
    ids = list("abcdef")
    mol = Molecule().ring(ids, orders=[2, 1] * 3)
    step = Step()
    for i in range(0, 6, 2):
        step.transfer(bond(ids[i], ids[i+1]), bond(ids[i+1], ids[(i+2) % 6]))
    other = step.apply(mol)
    assert [b.order for b in other.bonds.values()] == [1, 2] * 3
    assert all(a.charge == 0 for a in other.atoms.values())


def test_visual_arrow_does_not_change_state():
    mol = Molecule().atom("a", "A").atom("b", "B", (1, 0))
    result = Step().arrow(atom("a"), atom("b")).apply(mol)
    assert result.atoms == mol.atoms and not result.bonds


def test_fragment_copy_and_explicit_edits():
    fragment = Molecule().atom("o", "O").atom("h", "H", (1, 0)).bond("h", "o")
    m = fragment.copy().add(fragment, (3, 0), prefix="other_")
    assert len(m.bonds) == 2
    assert m.atoms["other_h"].pos == (4, 0)
    product = (Step().unbond("o", "h").bond("o", "other_h", style="dashed")
               .edit("h", charge=1).apply(m))
    assert product.bonds["o", "other_h"].style == "dashed"
    assert m.atoms["h"].charge == 0
    with pytest.raises(ValueError):
        m.add(fragment)


@pytest.mark.parametrize("step", [
    Step().transfer(pair("o", "D"), atom("h")),
    Step().transfer(bond("o", "h"), radical("h", "R"), 1),
    Step().transfer(atom("o"), atom("missing")),
    Step().transfer(atom("h"), pair("o", "U")),
    Step().transfer(pair("o", "U"), atom("h")).transfer(pair("o", "U"), atom("h")),
    Step().transfer(bond("a", "b"), atom("h")),
    Step().unbond("a", "b"),
])
def test_invalid_steps_leave_original_intact(step):
    m = Molecule().atom("o", "O", pairs=["U"]).atom("h", "H", (2, 0)).bond("o", "h")
    original = m.copy()
    with pytest.raises(ValueError):
        step.apply(m)
    assert m.atoms == original.atoms and m.bonds == original.bonds
