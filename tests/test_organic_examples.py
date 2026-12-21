import numpy as np

from chempal import Diagram, atom, pair
from examples.organic_mechanisms import aldol_addition, cannizzaro, e2_elimination


def intermediates(reactants, steps):
    """Apply all arrows and confirm each resulting Lewis diagram can be built."""
    product = reactants
    for step in steps:
        product = step.apply(product)
        assert product.charge == reactants.charge
        Diagram(product)
        yield product


def test_e2_uses_opposing_beta_h_and_leaving_group_and_one_step():
    reactants, eliminate = e2_elimination()
    beta_to_h = np.subtract(reactants.atoms["h"].pos, reactants.atoms["beta"].pos)
    alpha_to_br = np.subtract(reactants.atoms["br"].pos, reactants.atoms["alpha"].pos)
    np.testing.assert_allclose(beta_to_h, -alpha_to_br)
    assert len(eliminate.flows) == 3
    assert not any(flow.label for flow in eliminate.flows)
    product, = intermediates(reactants, [eliminate])
    assert product.bonds["alpha", "beta"].order == 2
    assert ("beta", "h") not in product.bonds
    assert ("alpha", "br") not in product.bonds
    assert ("base", "h") in product.bonds
    assert product.atoms["br"].charge == -1
    assert product.atoms["base"].charge == 0


def test_cannizzaro_transfers_hydride_and_yields_benzoate_and_alcohol():
    reactants, steps = cannizzaro()
    addition, reduced, product = intermediates(reactants, steps)
    assert addition.atoms["o1"].charge == -1
    assert reduced.bonds["c1", "o1"].order == 2
    assert ("c1", "h1") not in reduced.bonds
    assert ("c2", "h1") in reduced.bonds
    assert reduced.atoms["h1"].charge == 0 and reduced.atoms["o2"].charge == -1
    assert product.atoms["base"].charge == -1
    assert product.bonds["base", "c1"].order == 1
    assert product.bonds["c2", "o2"].order == 1
    assert ("o2", "proton") in product.bonds
    assert product.atoms["o2"].charge == 0


def test_aldol_addition_retains_carbonyl_and_protonates_product():
    reactants, steps = aldol_addition()
    alkoxide, product = intermediates(reactants, steps)
    assert ("carbonyl", "enolate") in alkoxide.bonds
    assert alkoxide.atoms["oxygen"].charge == -1
    assert product.bonds["carbonyl", "oxygen"].order == 1
    assert ("enolate", "formyl") in product.bonds
    assert ("oxygen", "proton") in product.bonds
    assert product.atoms["oxygen"].charge == 0 and product.atoms["water"].charge == -1
    # The carbon-bound pair used in the first arrow is the fixed R lone pair.
    assert steps[0].flows[0].source == pair("enolate", "R")
    assert steps[0].flows[0].aim_at == atom("carbonyl")
