"""Screen-independent Lewis structures. Coordinates are in Manim scene units."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import cos, isfinite, pi, radians, sin
from typing import Iterable, Literal

Point = tuple[float, float]
Direction = float | str
DIRECTIONS = dict(zip(("R", "UR", "U", "UL", "L", "DL", "D", "DR"), range(0, 360, 45)))
STYLES = {"solid", "dashed", "wedge", "hashed", "dative"}


def angle(value: Direction) -> float:
    if isinstance(value, str):
        if value.upper() not in DIRECTIONS:
            raise ValueError(f"Use degrees or one of {tuple(DIRECTIONS)}, got {value!r}")
        return DIRECTIONS[value.upper()]
    if not isfinite(value):
        raise ValueError("Angles must be finite")
    return value % 360


def point(xy) -> Point:
    x, y, *z = xy
    if (z and z != [0]) or not all(map(isfinite, (x, y))):
        raise ValueError("Use a finite 2D position")
    return float(x), float(y)


@dataclass(frozen=True)
class Atom:
    symbol: str
    pos: Point
    charge: int = 0
    pairs: tuple[Direction, ...] = ()
    radicals: tuple[Direction, ...] = ()
    charge_at: Direction = "UR"
    color: str | None = None

    def __post_init__(self):
        if not isinstance(self.charge, int):
            raise ValueError("Formal charge must be an integer")
        object.__setattr__(self, "pos", point(self.pos))
        for key in ("pairs", "radicals"):
            vals = getattr(self, key)
            if isinstance(vals, str):
                vals = (vals,)
            object.__setattr__(self, key, tuple(map(angle, vals)))
        object.__setattr__(self, "charge_at", angle(self.charge_at))
        sites = self.pairs + self.radicals
        if len(set(sites)) != len(sites):
            raise ValueError("Electron sites must have distinct angles")


@dataclass(frozen=True)
class Bond:
    a: str
    b: str
    order: int = 1
    style: str = "solid"

    def __post_init__(self):
        if self.a == self.b:
            raise ValueError("A bond needs two different atoms")
        if self.order not in (1, 2, 3) or not isinstance(self.order, int):
            raise ValueError("Use bond order 1, 2 or 3")
        if self.style not in STYLES or (self.style != "solid" and self.order != 1):
            raise ValueError(f"Invalid bond style or order: {self.style}, {self.order}")

    @property
    def key(self):
        return tuple(sorted((self.a, self.b)))


class Molecule:
    """One or more fragments with stable atom IDs. Empty labels are skeletal vertices."""

    def __init__(self):
        self.atoms: dict[str, Atom] = {}
        self.bonds: dict[tuple[str, str], Bond] = {}

    def copy(self):
        result = Molecule()
        result.atoms = self.atoms.copy()
        result.bonds = self.bonds.copy()
        return result

    @property
    def charge(self):
        return sum(atom.charge for atom in self.atoms.values())

    def atom(self, name: str, symbol: str, pos: Point = (0, 0), **kwargs):
        if not isinstance(name, str) or not name or name in self.atoms:
            raise ValueError(f"Expected a unique nonempty atom ID, got {name!r}")
        self.atoms[name] = Atom(symbol, pos, **kwargs)
        return self

    def _require(self, *names):
        for name in names:
            if name not in self.atoms:
                raise ValueError(f"Unknown atom {name!r}")

    def edit(self, name, **changes):
        self._require(name)
        self.atoms[name] = replace(self.atoms[name], **changes)
        return self

    def bond(self, a, b, order=1, style="solid"):
        self._require(a, b)
        link = Bond(a, b, order, style)
        self.bonds[link.key] = link
        return self

    def unbond(self, a, b):
        key = tuple(sorted((a, b)))
        if key not in self.bonds:
            raise ValueError(f"No bond between {a!r} and {b!r}")
        del self.bonds[key]
        return self

    def shift(self, offset: Point, names: Iterable[str] | None = None):
        dx, dy = point(offset)
        for name in self.atoms if names is None else names:
            self._require(name)
            x, y = self.atoms[name].pos
            self.edit(name, pos=(x + dx, y + dy))
        return self

    def add(self, other: Molecule, offset=(0, 0), prefix=""):
        """Merge a translated copy, optionally namespacing every atom ID."""
        fragment = other.copy().shift(offset)
        if any(prefix + key in self.atoms for key in fragment.atoms):
            raise ValueError("Duplicate ID while merging fragments. Supply a prefix.")
        self.atoms.update({prefix + key: val for key, val in fragment.atoms.items()})
        for b in fragment.bonds.values():
            self.bond(prefix + b.a, prefix + b.b, b.order, b.style)
        return self

    def ring(self, names, center=(0, 0), radius=1.35, rotation=0, symbol="", orders=None):
        """Add a regular ring, numbered counterclockwise from rotation in degrees."""
        names = tuple(names)
        n = len(names)
        orders = (1,) * n if orders is None else tuple(orders)
        if n < 3 or len(orders) != n or radius <= 0:
            raise ValueError("A ring needs at least 3 vertices, positive radius and one order per edge")
        fragment = Molecule()
        for i, key in enumerate(names):
            t = radians(rotation) + i * 2 * pi / n
            fragment.atom(key, symbol, (radius * cos(t), radius * sin(t)))
        for i, key in enumerate(names):
            fragment.bond(key, names[(i + 1) % n], orders[i])
        return self.add(fragment, center)


@dataclass(frozen=True)
class Site:
    kind: Literal["atom", "pair", "radical", "bond"]
    a: str
    b: str | None = None
    direction: float | None = None

    @property
    def names(self):
        return (self.a,) if self.b is None else (self.a, self.b)


def atom(name: str, at: Direction | None = None):
    """Atom edge, or an implicit electron reservoir for a redox step."""
    return Site("atom", name, direction=None if at is None else angle(at))


def pair(name: str, at: Direction):
    return Site("pair", name, direction=angle(at))


def radical(name: str, at: Direction):
    return Site("radical", name, direction=angle(at))


def bond(a: str, b: str):
    return Site("bond", *Bond(a, b).key)


@dataclass(frozen=True)
class Flow:
    source: Site
    target: Site
    electrons: int = 2
    bend: float = 0.8
    automatic: bool = True
    color: str | None = None
    aim_at: Site | None = None

    def __post_init__(self):
        if self.electrons not in (1, 2) or not isfinite(self.bend):
            raise ValueError("Use 1 or 2 electrons and a finite bend")
        if self.source == self.target:
            raise ValueError("Flow endpoints must differ")


@dataclass
class Step:
    """Concurrent flows and structural changes, applied atomically to a copy."""

    label: str = ""
    flows: list[Flow] = field(default_factory=list, init=False)
    _changes: list = field(default_factory=list, init=False, repr=False)

    def transfer(self, source: Site, target: Site, electrons=2, bend=0.8, color=None, *, aim_at=None):
        """Move electrons and infer the resulting Lewis structure and formal charges."""
        self.flows.append(Flow(source, target, electrons, bend, True, color, aim_at))
        return self

    def arrow(self, source: Site, target: Site, electrons=2, bend=0.8, color=None):
        """Illustrate electron movement only. Make any desired edits explicitly."""
        self.flows.append(Flow(source, target, electrons, bend, False, color))
        return self

    def edit(self, name, **changes):
        self._changes.append(("edit", (name,), changes))
        return self

    def move(self, name, pos):
        return self.edit(name, pos=point(pos))

    def shift(self, names, offset):
        self._changes.append(("shift", (point(offset), tuple(names)), {}))
        return self

    def bond(self, a, b, order=1, style="solid"):
        self._changes.append(("bond", (a, b, order, style), {}))
        return self

    def unbond(self, a, b):
        self._changes.append(("unbond", (a, b), {}))
        return self

    def apply(self, before: Molecule) -> Molecule:
        after = before.copy()
        for flow in self.flows:
            before._require(*flow.source.names, *flow.target.names)
            if flow.aim_at is not None:
                before._require(*flow.aim_at.names)
            src = flow.source
            if src.kind == "bond" and src.names not in before.bonds:
                raise ValueError(f"Missing source bond {src.names}")
            if src.kind in ("pair", "radical") and src.direction not in getattr(
                before.atoms[src.a], src.kind + "s"
            ):
                raise ValueError(f"Missing source {src}")
        # Debit all sources first, so a concerted step can refill a vacated site.
        for sign in (-1, 1):
            counts = {}
            for f in self.flows:
                if not f.automatic:
                    continue
                site = f.source if sign < 0 else f.target
                counts[site] = counts.get(site, 0) + f.electrons
            for site, count in counts.items():
                _change_occupancy(after, site, count, sign)
        for method, args, kwargs in self._changes:
            getattr(after, method)(*args, **kwargs)
        return after


def _change_occupancy(mol, site, count, sign):
    """Ownership is half the bonding electrons and all nonbonding electrons."""
    if site.kind == "bond":
        if count % 2:
            raise ValueError("A bond needs two electrons. Combine both fishhooks in one Step.")
        previous = mol.bonds.get(site.names)
        order = (previous.order if previous else 0) + sign * count // 2
        if order == 0:
            mol.unbond(*site.names)
        else:
            mol.bond(*site.names, order)
    elif site.kind in ("pair", "radical"):
        capacity = 2 if site.kind == "pair" else 1
        if count != capacity:
            raise ValueError(f"A {site.kind} site requires {capacity} electron(s)")
        attr = site.kind + "s"
        angles = list(getattr(mol.atoms[site.a], attr))
        if sign < 0:
            angles.remove(site.direction)
        else:
            angles.append(site.direction)
        mol.edit(site.a, **{attr: angles})
    for name in site.names:
        delta = sign * count // len(site.names)
        mol.edit(name, charge=mol.atoms[name].charge - delta)
