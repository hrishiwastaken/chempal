"""Subshell occupations and animated orbital box diagrams."""
import re
from collections.abc import Mapping
from numbers import Integral

from manim import Arrow, Create, DOWN, FadeIn, LEFT, RIGHT, Square, Text, UP, VGroup

from .drawing import DEFAULT, _Draw

SYMBOLS = (
    "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn "
    "Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba "
    "La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi "
    "Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds "
    "Rg Cn Nh Fl Mc Lv Ts Og"
).split()
ORDER = "1s 2s 2p 3s 3p 4s 3d 4p 5s 4d 5p 6s 4f 5d 6p 7s 5f 6d 7p".split()
ORBITALS = {"s": 1, "p": 3, "d": 5, "f": 7}
CAPACITY = {shell: 2 * ORBITALS[shell[-1]] for shell in ORDER}
NOBLE = {"He": 2, "Ne": 10, "Ar": 18, "Kr": 36, "Xe": 54, "Rn": 86}
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
EXCEPTIONS = {
    "Cr": {"4s": 1, "3d": 5}, "Cu": {"4s": 1, "3d": 10},
    "Nb": {"5s": 1, "4d": 4}, "Mo": {"5s": 1, "4d": 5},
    "Ru": {"5s": 1, "4d": 7}, "Rh": {"5s": 1, "4d": 8},
    "Pd": {"5s": 0, "4d": 10}, "Ag": {"5s": 1, "4d": 10},
    "La": {"4f": 0, "5d": 1}, "Ce": {"4f": 1, "5d": 1},
    "Gd": {"4f": 7, "5d": 1}, "Pt": {"6s": 1, "5d": 9}, "Au": {"6s": 1, "5d": 10},
    "Ac": {"5f": 0, "6d": 1}, "Th": {"5f": 0, "6d": 2}, "Pa": {"5f": 2, "6d": 1},
    "U": {"5f": 3, "6d": 1}, "Np": {"5f": 4, "6d": 1}, "Cm": {"5f": 7, "6d": 1},
    "Lr": {"6d": 0, "7p": 1},
}


def _fill(count):
    result = {}
    for shell, capacity in CAPACITY.items():
        if not count:
            break
        result[shell] = min(count, capacity)
        count -= result[shell]
    return result


def electron_configuration(element, charge=0):
    """Subshell counts for a neutral element or a textbook shell-removal ion model."""
    if isinstance(element, Integral) and not isinstance(element, bool):
        if not 1 <= element <= len(SYMBOLS):
            raise ValueError("Atomic number must be 1–118")
        element = SYMBOLS[element - 1]
    if (not isinstance(element, str) or element not in SYMBOLS
            or not isinstance(charge, Integral) or isinstance(charge, bool)):
        raise ValueError("Supply an element symbol and an integer charge")
    number = SYMBOLS.index(element) + 1
    if not 0 <= number - charge <= sum(CAPACITY.values()):
        raise ValueError("Charge is outside the supported electron count")
    counts = _fill(number)
    counts.update(EXCEPTIONS.get(element, {}))
    if charge > 0:
        # Ionization removes electrons from the highest occupied principal shell first.
        outermost = sorted(counts, key=lambda s: (int(s[:-1]), ORBITALS[s[-1]]), reverse=True)
        for shell in outermost:
            remove = min(counts[shell], charge)
            counts[shell] -= remove
            charge -= remove
    elif charge < 0:
        for shell, capacity in CAPACITY.items():
            add = min(capacity - counts.get(shell, 0), -charge)
            counts[shell] = counts.get(shell, 0) + add
            charge += add
            if not charge:
                break
    return {shell: counts[shell] for shell in ORDER if counts.get(shell, 0)}


def _occupations(value):
    if isinstance(value, Mapping):
        counts = dict(value)
    else:
        tokens = value.translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")).split()
        counts = {}
        if tokens and tokens[0].startswith("["):
            token = tokens.pop(0)
            core = token[1:-1]
            if not token.endswith("]") or core not in NOBLE:
                raise ValueError("Use a recognized noble-gas core, such as [Ar]")
            counts.update(_fill(NOBLE[core]))
        for token in tokens:
            match = re.fullmatch(r"(\d[spdf])\^?(\d+)", token)
            if not match or match[1] in counts:
                raise ValueError(f"Invalid or duplicate subshell {token!r}")
            counts[match[1]] = int(match[2])
    for shell, amount in counts.items():
        if shell not in CAPACITY or not isinstance(amount, Integral) or not 0 <= amount <= CAPACITY[shell]:
            raise ValueError(f"Invalid occupancy for {shell!r}")
    return {s: counts[s] for s in ORDER if s in counts}


class ElectronConfiguration(VGroup):
    """Display subshell notation and individual spin arrows in degenerate orbital boxes."""

    def __init__(self, element=None, charge=0, *, occupations=None, shorthand=False,
                 max_width=12, theme=DEFAULT):
        super().__init__()
        if not max_width > 0:
            raise ValueError("Maximum width must be positive")
        self.occupations = (_occupations(occupations) if occupations is not None
                            else electron_configuration(element, charge))
        core, visible = "", self.occupations.copy()
        if shorthand:
            for name, electrons in reversed(NOBLE.items()):
                inner = _fill(electrons)
                if sum(visible.values()) > electrons and all(visible.get(k) == v for k, v in inner.items()):
                    core = f"[{name}]"
                    visible = {shell: count for shell, count in visible.items() if shell not in inner}
                    break
        parts = [shell + str(count).translate(SUPERSCRIPT) for shell, count in visible.items() if count]
        self.notation = "  ".join(filter(None, [core, *parts])) or "No electrons"
        self.text = Text(self.notation, font=theme.font, font_size=29, color=theme.ink)
        self.boxes, self.spins = VGroup(), VGroup()
        self.shells = {}
        for shell, count in visible.items():
            n = ORBITALS[shell[-1]]
            boxes = VGroup(*(Square(0.49, stroke_width=1.7, color=theme.bond) for _ in range(n)))
            boxes.arrange(RIGHT, buff=0.04)
            label = Text(shell, font=theme.font, font_size=19, color=theme.accent)
            group = VGroup(boxes, label.next_to(boxes, DOWN, buff=0.11))
            self.shells[shell] = boxes
            self.boxes.add(group)
            for order in range(count):
                box = boxes[order % n]
                spin = 1 if order < n else -1
                p = box.get_center() - RIGHT * spin * 0.095
                arrow = Arrow(p - spin * UP * 0.148, p + spin * UP * 0.148,
                              buff=0, tip_length=0.086, stroke_width=1.8, color=theme.electron)
                box.add(arrow)
                self.spins.add(arrow)
        if len(self.boxes):
            rows = VGroup(*(VGroup(*self.boxes[i:i+4]).arrange(RIGHT, buff=0.3)
                            for i in range(0, len(self.boxes), 4)))
            rows.arrange(DOWN, buff=0.27)
            self.text.next_to(rows, UP, buff=0.32)
        self.add(self.text, self.boxes).center()
        if self.width > max_width:
            self.scale_to_fit_width(max_width)
        for arrow in self.spins:
            arrow.set_opacity(0)

    def draw(self):
        return _Draw(self, FadeIn(self.text), *([Create(self.boxes)] if len(self.boxes) else []),
                     lag_ratio=0.4)

    def fill(self, *, lag_ratio=0.15):
        """Reveal spin arrows left to right, pairing only after the first pass."""
        animations = [arrow.animate.set_opacity(1) for arrow in self.spins]
        if not animations:
            return FadeIn(self)
        return _Draw(self, *animations, lag_ratio=lag_ratio)
