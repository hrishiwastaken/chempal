"""Side-by-side resonance contributors and an optional hybrid view."""
from collections import Counter
from dataclasses import replace

import numpy as np
from manim import Arrow, Create, LEFT, RIGHT, Text, VGroup

from .drawing import DEFAULT, ChemicalBond, Diagram, _Draw, normalized, perpendicular, unit


class ResonanceForms(VGroup):
    """Resonance contributors with stable atom IDs, joined by double-headed arrows."""

    def __init__(self, *forms, weights=None, theme=DEFAULT, max_width=12.4):
        super().__init__()
        if len(forms) < 2 or not np.isfinite(max_width) or max_width <= 0:
            raise ValueError("Supply at least two forms and a positive maximum width")
        self.theme = theme
        self.forms = tuple(form.copy() for form in forms)
        baseline = forms[0]
        atoms = {key: a.symbol for key, a in baseline.atoms.items()}
        for form in forms[1:]:
            if ({key: a.symbol for key, a in form.atoms.items()} != atoms or
                    form.bonds.keys() != baseline.bonds.keys() or form.charge != baseline.charge):
                raise ValueError("Contributors need the same atoms, connectivity and total charge")
        weights = np.ones(len(forms)) if weights is None else np.asarray(weights, dtype=float)
        if (weights.shape != (len(forms),) or not np.isfinite(weights).all()
                or np.any(weights < 0) or not np.any(weights)):
            raise ValueError("Supply one nonnegative weight per form with a positive total")
        self.weights = weights / weights.sum()
        self.contributors = []
        self.arrows = []
        for i, form in enumerate(forms):
            if i:
                arrow = Arrow(LEFT * 0.48, RIGHT * 0.48, buff=0, tip_length=0.14,
                              stroke_width=2.7, color=theme.accent)
                arrow.add_tip(at_start=True, tip_length=0.14)
                self.arrows.append(arrow)
                self.add(arrow)
            diagram = Diagram(form, theme=theme)
            self.contributors.append(diagram)
            self.add(diagram)
        self.arrange(RIGHT, buff=0.32)
        if self.width > max_width:
            self.scale_to_fit_width(max_width)

    def draw(self):
        animations = [Create(item) if item in self.arrows else item.draw() for item in self]
        return _Draw(self, *animations, lag_ratio=0.38)

    def average_bond_order(self, a, b):
        key = tuple(sorted((a, b)))
        return float(sum(w * form.bonds[key].order for w, form in zip(self.weights, self.forms)))

    def hybrid(self):
        """Draw fixed bonds, dashed delocalization and qualitative partial charges."""
        active = [(weight, form) for weight, form in zip(self.weights, self.forms) if weight > 0]
        base = active[0][1].copy()
        delocalized = {}
        for key, link in base.bonds.items():
            minimum = min(form.bonds[key].order for _, form in active)
            extra = self.average_bond_order(*key) - minimum
            if extra > 1e-7:
                delocalized[key] = extra
                base.bond(link.a, link.b, minimum)
        partial = {}
        for key, atom in base.atoms.items():
            choices = [form.atoms[key] for _, form in active]
            mean_charge = float(sum(w * form.atoms[key].charge for w, form in active))
            changes = {}
            for field in ("pairs", "radicals"):
                common = Counter(getattr(atom, field))
                for other in choices[1:]:
                    common &= Counter(getattr(other, field))
                changes[field] = tuple(common.elements())
            if any(other.charge != atom.charge for other in choices):
                changes["charge"] = 0
                if abs(mean_charge) > 1e-7:
                    partial[key] = mean_charge
            base.edit(key, **changes)

        view = Diagram(base, theme=self.theme)
        result = VGroup(view)
        dashed_theme = replace(self.theme, bond=self.theme.accent)
        for key, magnitude in delocalized.items():
            bond = view.parts["bond", *key]
            first = bond[0]
            a, b = first.get_start(), first.get_end()
            side = perpendicular(normalized(b - a)) * -0.17
            dash = ChemicalBond(a + side, b + side, style="dashed", theme=dashed_theme)
            result.add(dash.set_opacity(min(1, 0.36 + 0.95 * magnitude)))
        for key, charge in partial.items():
            label = view.elements[key].label
            _, charge_angle = base._electron_layout(key)
            mark = Text("δ+" if charge > 0 else "δ−", font=self.theme.font,
                        font_size=self.theme.font_size * 0.53, color=self.theme.accent)
            mark.next_to(label, unit(charge_angle), buff=0.07)
            result.add(mark)
        return result
