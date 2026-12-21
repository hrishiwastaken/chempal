"""Independently movable molecules with a shared set of named interaction sites."""
from dataclasses import replace

import numpy as np
from manim import VGroup

from .drawing import DEFAULT, Diagram, _Draw, normalized
from .model import Site, atom


class MolecularAssembly(VGroup):
    """Group of Diagrams addressed as fragment.atom, with native Manim motion."""

    def __init__(self, fragments, *, theme=DEFAULT):
        super().__init__()
        if not fragments or any(not isinstance(name, str) or not name or "." in name
                                for name in fragments):
            raise ValueError("Provide a mapping with nonempty fragment names without dots")
        self.theme = theme
        self.fragments = {name: value if isinstance(value, Diagram) else Diagram(value, theme=theme)
                          for name, value in fragments.items()}
        self.add(*self.fragments.values())

    @property
    def parts(self):
        return {
            (kind, f"{name}.{keys[0]}",
             *([f"{name}.{keys[1]}"] if kind == "bond" else keys[1:])): mob
            for name, view in self.fragments.items()
            for (kind, *keys), mob in view.parts.items()
        }

    def anchor(self, site: Site, toward=None):
        fragment, atom_id = self._split(site.a)
        if site.b is not None:
            second, other_id = self._split(site.b)
            if second != fragment:
                if site.kind != "bond":
                    raise ValueError("Use a single atom or an intramolecular bond")
                return (self.fragments[fragment].anchor(atom(atom_id))
                        + self.fragments[second].anchor(atom(other_id))) / 2
            site = replace(site, b=other_id)
        return self.fragments[fragment].anchor(replace(site, a=atom_id), toward=toward)

    def _split(self, name):
        fragment, sep, local = name.partition(".")
        if not sep or fragment not in self.fragments or local not in self.fragments[fragment].elements:
            raise ValueError(f"Unknown assembly site {name!r}. Use fragment.atom")
        return fragment, local

    def draw(self, *, lag_ratio=0.18):
        return _Draw(self, *(view.draw() for view in self.fragments.values()), lag_ratio=lag_ratio)

    def approach(self, mobile, target, *, distance=1, path_arc=0):
        """Translate the molecule containing mobile to an atom-to-atom separation."""
        if not np.isfinite(distance) or distance <= 0:
            raise ValueError("Approach distance must be positive and finite")
        moving, _ = self._split(mobile)
        target_fragment, _ = self._split(target)
        if moving == target_fragment:
            raise ValueError("Choose sites on two different fragments")
        a, b = self.anchor(atom(mobile)), self.anchor(atom(target))
        destination = b + distance * normalized(a - b)
        return self.fragments[moving].animate(path_arc=path_arc).shift(destination - a)
