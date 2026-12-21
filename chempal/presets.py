"""Reusable mechanisms. Each builder returns a Step that can be edited or sequenced."""
from .model import Step, atom, bond, pair, radical


def donation(donor, acceptor, *, from_side="R", bend=0.8, label=""):
    """Donate a lone pair to make a bond or increase an existing bond's order."""
    return Step(label).transfer(pair(donor, from_side), bond(donor, acceptor),
                                bend=bend, aim_at=atom(acceptor))


def heterolysis(a, b, *, to_side="L", bend=0.8, label=""):
    """Send one bonding pair to b."""
    return Step(label).transfer(bond(a, b), pair(b, to_side), bend=bend)


def displacement(donor, center, leaving, *, from_side="R", to_side="L",
                 bends=(0.8, 0.65), label=""):
    """Simultaneous donation and leaving-group departure or pi-bond shift."""
    return (donation(donor, center, from_side=from_side, bend=bends[0], label=label)
            .transfer(bond(center, leaving), pair(leaving, to_side), bend=bends[1]))


def proton_transfer(base, hydrogen, acid, **kwargs):
    """Move the specified H from acid to base. Use .move() to position the H."""
    return displacement(base, hydrogen, acid, **kwargs)


def homolysis(a, b, *, sides=("R", "L"), bends=(-0.75, 0.75), label=""):
    """Split a shared pair into two radicals."""
    return (Step(label)
            .transfer(bond(a, b), radical(a, sides[0]), 1, bends[0])
            .transfer(bond(a, b), radical(b, sides[1]), 1, bends[1]))


def coupling(a, b, *, sides=("R", "L"), bends=(0.75, 0.75), label=""):
    """Combine two radical electrons into a bond."""
    return (Step(label)
            .transfer(radical(a, sides[0]), bond(a, b), 1, bends[0])
            .transfer(radical(b, sides[1]), bond(a, b), 1, bends[1]))


def redox(donor, acceptor, *, electrons=1, bend=0.8, label=""):
    """Exchange one or two implicit electrons between two atom labels."""
    return Step(label).transfer(atom(donor), atom(acceptor), electrons, bend)
