"""Screen-independent Lewis structures. Coordinates are in Manim scene units."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import atan2, cos, degrees, hypot, isfinite, pi, radians, sin, tan
from numbers import Integral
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


def _open_direction(occupied: list[float]) -> float:
    bearings = sorted(set(occupied))
    if not bearings:
        return 90.0
    edges = [*bearings, bearings[0] + 360]
    start, end = max(zip(edges, edges[1:]), key=lambda gap: round(gap[1] - gap[0], 9))
    return (start + (end - start) / 2) % 360


def _polar_offset(bearing: Direction, length: float) -> Point:
    if not isfinite(length) or length <= 0:
        raise ValueError("Length must be positive and finite")
    theta = radians(angle(bearing))
    return length * cos(theta), length * sin(theta)


@dataclass(frozen=True)
class Atom:
    symbol: str
    pos: Point
    charge: int = 0
    pairs: tuple[Direction, ...] | int = ()
    radicals: tuple[Direction, ...] = ()
    charge_at: Direction = "UR"
    color: str | None = None

    def __post_init__(self):
        if not isinstance(self.charge, int):
            raise ValueError("Formal charge must be an integer")
        object.__setattr__(self, "pos", point(self.pos))
        pairs = self.pairs
        if isinstance(pairs, Integral):
            if isinstance(pairs, bool) or pairs < 0:
                raise ValueError("The lone-pair count must be a nonnegative integer")
            pairs = ("auto",) * pairs
        elif isinstance(pairs, str):
            pairs = (pairs,)
        pairs = tuple("auto" if site == "auto" else angle(site) for site in pairs)
        radicals = (self.radicals,) if isinstance(self.radicals, str) else self.radicals
        radicals = tuple(map(angle, radicals))
        object.__setattr__(self, "pairs", pairs)
        object.__setattr__(self, "radicals", radicals)
        if self.charge_at != "auto":
            object.__setattr__(self, "charge_at", angle(self.charge_at))
        sites = tuple(site for site in pairs if site != "auto") + radicals
        if len(set(sites)) != len(sites):
            raise ValueError("Electron sites must have distinct angles")

    def _electron_layout(self, bearings=(), *, extra_pair=False):
        occupied = [*bearings, *self.radicals, *(site for site in self.pairs if site != "auto")]
        if self.charge and self.charge_at != "auto":
            occupied.append(self.charge_at)
        pairs = []
        for site in self.pairs:
            if site == "auto":
                site = _open_direction(occupied)
                occupied.append(site)
            pairs.append(site)
        charge = self.charge_at if self.charge_at != "auto" else _open_direction(occupied)
        if extra_pair:
            if self.charge and self.charge_at == "auto":
                occupied.append(charge)
            pairs.append(_open_direction(occupied))
        return tuple(pairs), charge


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

    def relative_position(self, anchor_id: str, *, angle: Direction = "R", length: float = 1.5) -> Point:
        """Return a polar position relative to an atom without editing the molecule."""
        self._require(anchor_id)
        x, y = self.atoms[anchor_id].pos
        dx, dy = _polar_offset(angle, length)
        return x + dx, y + dy

    def attach(self, anchor_id: str, new_id: str, label: str, *, angle: Direction = "R",
               length: float = 1.5, order: int = 1, style: str = "solid", **atom_options):
        """Place a new atom or group relative to an anchor and bond them."""
        position = self.relative_position(anchor_id, angle=angle, length=length)
        link = Bond(anchor_id, new_id, order, style)
        self.atom(new_id, label, position, **atom_options)
        self.bonds[link.key] = link
        return self

    def move_relative(self, name: str, anchor_id: str, *, angle: Direction = "R", length: float = 1.5):
        """Reposition an existing atom relative to another without changing bonds."""
        if name == anchor_id:
            raise ValueError("The moving atom and its anchor must be different")
        return self.edit(name, pos=self.relative_position(anchor_id, angle=angle, length=length))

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

    def component(self, seed_id: str) -> tuple[str, ...]:
        """Return the IDs connected to seed_id, in molecule order."""
        self._require(seed_id)
        neighbors = {name: [] for name in self.atoms}
        for link in self.bonds.values():
            neighbors[link.a].append(link.b)
            neighbors[link.b].append(link.a)
        visited = {seed_id}
        pending = [seed_id]
        while pending:
            for neighbor in neighbors[pending.pop()]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    pending.append(neighbor)
        return tuple(name for name in self.atoms if name in visited)

    def shift_component(self, seed_id: str, offset: Point):
        """Translate the full fragment containing the seed atom."""
        return self.shift(offset, self.component(seed_id))

    def _electron_layout(self, name, *, extra_pair=False):
        origin = self.atoms[name]
        neighbors = {b if a == name else a for a, b in self.bonds if name in (a, b)}
        x, y = origin.pos
        bearings = []
        for other_name, other in self.atoms.items():
            if other_name == name:
                continue
            dx, dy = other.pos[0] - x, other.pos[1] - y
            distance = hypot(dx, dy)
            if distance > 1e-8 and (other_name in neighbors or distance <= 1.85):
                bearings.append(degrees(atan2(dy, dx)) % 360)
        return origin._electron_layout(bearings, extra_pair=extra_pair)

    def add(self, other: Molecule, offset=(0, 0), prefix=""):
        """Merge a translated copy, optionally namespacing every atom ID."""
        fragment = other.copy().shift(offset)
        if any(prefix + key in self.atoms for key in fragment.atoms):
            raise ValueError("Duplicate ID while merging fragments. Supply a prefix.")
        self.atoms.update({prefix + key: val for key, val in fragment.atoms.items()})
        for b in fragment.bonds.values():
            self.bond(prefix + b.a, prefix + b.b, b.order, b.style)
        return self

    def ring(self, names, center=(0, 0), radius=1.35, rotation=0, symbol="", orders=None,
             *, start_angle=None):
        """Add a regular ring, numbered counterclockwise from rotation or start_angle."""
        names = tuple(names)
        n = len(names)
        orders = (1,) * n if orders is None else tuple(orders)
        if n < 3 or len(orders) != n or not isfinite(radius) or radius <= 0:
            raise ValueError("A ring needs at least 3 vertices, positive radius and one order per edge")
        if start_angle is not None and angle(rotation) != 0:
            raise ValueError("Choose either rotation or start_angle")
        start = radians(angle(rotation if start_angle is None else start_angle))
        fragment = Molecule()
        for i, key in enumerate(names):
            t = start + i * 2 * pi / n
            fragment.atom(key, symbol, (radius * cos(t), radius * sin(t)))
        for i, key in enumerate(names):
            fragment.bond(key, names[(i + 1) % n], orders[i])
        return self.add(fragment, center)

    def fuse(self, bond_a: str, bond_b: str, new_ids: Iterable[str], *, side="auto",
             symbol="", orders=None):
        """Add a regular ring along an existing edge, walking from bond_b through new_ids."""
        key = tuple(sorted((bond_a, bond_b)))
        if key not in self.bonds:
            raise ValueError("Fusing a ring requires an existing bond")
        names = tuple(new_ids)
        n = len(names) + 2
        orders = (1,) * (n - 1) if orders is None else tuple(orders)
        if not names or len(orders) != n - 1 or side not in ("auto", "left", "right"):
            raise ValueError("Provide new atom IDs, one order per new edge, and auto, left or right")
        if len(set(names)) != len(names) or any(name in self.atoms for name in names):
            raise ValueError("Fused ring atom IDs must be new and unique")
        ax, ay = self.atoms[bond_a].pos
        bx, by = self.atoms[bond_b].pos
        dx, dy = bx - ax, by - ay
        if hypot(dx, dy) < 1e-8:
            raise ValueError("The shared bond must have distinct endpoints")

        def vertices(sign):
            factor = sign / (2 * tan(pi / n))
            cx, cy = (ax + bx) / 2 - dy * factor, (ay + by) / 2 + dx * factor
            radius = hypot(bx - cx, by - cy)
            start = atan2(by - cy, bx - cx)
            bearings = [start + sign * 2 * pi * i / n for i in range(1, n - 1)]
            return [(cx + radius * cos(t), cy + radius * sin(t)) for t in bearings]

        if side == "auto":
            others = [atom.pos for name, atom in self.atoms.items() if name not in key]

            def clearance(points):
                return min((hypot(x - ox, y - oy) for x, y in points for ox, oy in others),
                           default=float("inf"))

            positions = max((vertices(1), vertices(-1)), key=clearance)
        else:
            positions = vertices(1 if side == "left" else -1)
        path = (bond_b, *names, bond_a)
        links = [Bond(a, b, order) for a, b, order in zip(path, path[1:], orders)]
        fragment = Molecule()
        for name, position in zip(names, positions):
            fragment.atom(name, symbol, position)
        self.atoms.update(fragment.atoms)
        self.bonds.update({link.key: link for link in links})
        return self


@dataclass(frozen=True)
class Site:
    kind: Literal["atom", "pair", "radical", "bond"]
    a: str
    b: str | None = None
    direction: float | None = None
    index: int | None = None

    @property
    def names(self):
        return (self.a,) if self.b is None else (self.a, self.b)

    @property
    def key(self):
        if self.kind == "pair" and self.index is not None:
            return self.kind, self.a, "auto", self.index
        if self.kind in ("pair", "radical"):
            return self.kind, self.a, self.direction
        return self.kind, *self.names


def atom(name: str, at: Direction | None = None):
    """Atom edge, or an implicit electron reservoir for a redox step."""
    return Site("atom", name, direction=None if at is None else angle(at))


def pair(name: str, at: Direction = "auto", *, index: int = 0):
    """Identify a lone pair by direction or by its zero-based automatic slot."""
    if not isinstance(index, int) or isinstance(index, bool) or index < 0:
        raise ValueError("Automatic pair indices must be nonnegative integers")
    if at == "auto":
        return Site("pair", name, index=index)
    if index:
        raise ValueError("index only applies to automatic lone pairs")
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
    label: str = ""

    def __post_init__(self):
        if self.electrons not in (1, 2) or not isfinite(self.bend):
            raise ValueError("Use 1 or 2 electrons and a finite bend")
        if self.source == self.target:
            raise ValueError("Flow endpoints must differ")
        if not isinstance(self.label, str):
            raise ValueError("An arrow label must be a string")


@dataclass
class Step:
    """Concurrent flows and structural changes, applied atomically to a copy."""

    label: str = ""
    flows: list[Flow] = field(default_factory=list, init=False)
    _changes: list = field(default_factory=list, init=False, repr=False)

    def transfer(self, source: Site, target: Site, electrons=2, bend=0.8, color=None, *,
                 aim_at: Site | None = None, label: str = ""):
        """Move electrons and infer the resulting Lewis structure and formal charges."""
        self.flows.append(Flow(source, target, electrons, bend, True, color, aim_at, label))
        return self

    def arrow(self, source: Site, target: Site, electrons=2, bend=0.8, color=None, *,
              aim_at: Site | None = None, label: str = ""):
        """Illustrate electron movement only. Make any desired edits explicitly."""
        self.flows.append(Flow(source, target, electrons, bend, False, color, aim_at, label))
        return self

    def edit(self, name, **changes):
        self._changes.append(("edit", (name,), changes))
        return self

    def move(self, name, pos):
        return self.edit(name, pos=point(pos))

    def move_relative(self, name: str, anchor_id: str, *, angle: Direction = "R", length: float = 1.5):
        self._changes.append(("move_relative", (name, anchor_id), {"angle": angle, "length": length}))
        return self

    def shift(self, names, offset):
        self._changes.append(("shift", (point(offset), tuple(names)), {}))
        return self

    def shift_component(self, seed_id: str, offset: Point):
        """Move the connected fragment as it exists after transfers and preceding edits."""
        self._changes.append(("shift_component", (seed_id, point(offset)), {}))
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
            if src.kind in ("pair", "radical"):
                sites = getattr(before.atoms[src.a], src.kind + "s")
                exists = (src.index < sites.count("auto") if src.index is not None
                          else src.direction in sites)
                if not exists:
                    raise ValueError(f"Missing source {src}")
        # Debit all sources first, so a concerted step can refill a vacated site.
        for sign in (-1, 1):
            counts = {}
            for f in self.flows:
                if not f.automatic:
                    continue
                site = f.source if sign < 0 else f.target
                counts[site] = counts.get(site, 0) + f.electrons
            entries = counts.items()
            if sign < 0 and any(site.index is not None for site in counts):
                # Debiting higher slots first keeps the starting indices valid.
                entries = sorted(entries, key=lambda item: -(item[0].index or 0))
            for site, count in entries:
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
            if site.index is None:
                angles.remove(site.direction)
            else:
                automatic = [i for i, bearing in enumerate(angles) if bearing == "auto"]
                del angles[automatic[site.index]]
        else:
            angles.append("auto" if site.index is not None else site.direction)
        mol.edit(site.a, **{attr: angles})
    for name in site.names:
        delta = sign * count // len(site.names)
        mol.edit(name, charge=mol.atoms[name].charge - delta)
