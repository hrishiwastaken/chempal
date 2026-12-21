"""Animation sequencing for plain Manim scenes."""
from __future__ import annotations

import numpy as np
from manim import (
    DOWN, ORIGIN, AnimationGroup, Create, FadeIn, FadeOut, GrowFromCenter, Indicate,
    MoveAlongPath, Scene, Text, Transform, VectorizedPoint, config,
)

from .drawing import DEFAULT, Diagram, ElectronArrow, ElectronDots, Theme
from .model import Molecule, Step


class ReactionPlayer:
    """Owns the current structure, its diagram and optional caption inside a Scene."""

    def __init__(self, scene: Scene, molecule: Molecule, *, theme: Theme = DEFAULT,
                 offset=(0, 0), scale=1.0, captions=True):
        if scale <= 0:
            raise ValueError("Scale must be positive")
        self.scene = scene
        self.state = molecule.copy()
        self.theme = theme
        self.offset = offset
        self.scale = scale
        self.captions = captions
        self.caption = None
        self.diagram = self._diagram(self.state)
        # Invisible reference points follow native Manim shifts, scales and rotations.
        self._origin = self.diagram.get_center()
        self._reference_length = 0.001
        self._frame = [VectorizedPoint(self._origin)]
        self._frame.extend(VectorizedPoint(self._origin + self._reference_length * axis)
                           for axis in np.eye(3))
        self.diagram.add(*self._frame)

    def _diagram(self, state):
        return Diagram(state, theme=self.theme, offset=self.offset, scale=self.scale)

    def _placement(self):
        origin, *axes = [point.get_center() for point in self._frame]
        matrix = (np.array(axes) - origin) / self._reference_length
        return lambda points: (points - self._origin) @ matrix + origin

    def draw(self, run_time=1.6):
        self.scene.play(self.diagram.draw(), run_time=run_time)
        return self

    def show(self):
        if self.diagram not in self.scene.get_mobject_family_members():
            self.scene.add(self.diagram)
        return self

    def highlight(self, *names, run_time=0.8):
        self.state._require(*names)
        if names:
            self.scene.play(AnimationGroup(
                *(Indicate(self.diagram.elements[name], color=self.theme.accent) for name in names),
                group=self.diagram,
            ), run_time=run_time)
        return self

    def _caption(self, label):
        if not self.captions:
            return
        new = None
        changes = []
        if self.caption is not None:
            changes.append(FadeOut(self.caption))
        if label:
            new = Text(label, font=self.theme.font, font_size=27, color=self.theme.ink)
            if new.width > config.frame_width - 1.2:
                new.scale_to_fit_width(config.frame_width - 1.2)
            new.to_edge(DOWN, buff=0.56)
            changes.append(FadeIn(new))
        if changes:
            self.scene.play(*changes, run_time=0.32)
        self.caption = new

    def _arrow(self, flow, d):
        target = flow.aim_at or flow.target
        start, end = d.anchor(flow.source), d.anchor(target)
        a = d.anchor(flow.source, toward=end)
        b = d.anchor(target, toward=start)
        return ElectronArrow(a, b, flow.electrons, flow.bend * self.scale,
                             theme=self.theme, color=flow.color)

    def _animate_flows(self, flows, arrows, placement, draw_time, travel_time):
        particles = []
        for f, arrow in zip(flows, arrows):
            direction = f.source.direction if f.source.direction is not None else 0
            dots = ElectronDots(f.electrons, direction,
                                theme=self.theme, color=f.color or self.theme.accent)
            dots.scale(self.scale * 1.28).move_to(arrow.path.get_start())
            particles.append(dots.apply_points_function_about_point(placement, about_point=ORIGIN)
                             .set_z_index(6))
            arrow.apply_points_function_about_point(placement, about_point=ORIGIN)
        self.scene.play(*(arrow.draw() for arrow in arrows), run_time=draw_time)
        for f in flows:
            src = f.source
            if f.automatic and src.kind in ("pair", "radical"):
                self.diagram.parts[src.kind, src.a, src.direction].set_opacity(0)
        self.scene.play(*(MoveAlongPath(dots, arrow.path)
                          for dots, arrow in zip(particles, arrows)), run_time=travel_time)
        return particles

    def _transition(self, new, arrows, particles, duration):
        old_parts, new_parts = self.diagram.parts, new.parts
        changes = []
        for key, obj in old_parts.items():
            if key not in new_parts:
                changes.append(Transform(obj, obj.copy().set_opacity(0)))
            else:
                changes.append(Transform(obj, new_parts[key]))
        for key, obj in new_parts.items():
            if key not in old_parts:
                entry = {"bond": Create, "pair": GrowFromCenter, "radical": GrowFromCenter}
                self.diagram.add(obj)
                changes.append(entry.get(key[0], FadeIn)(obj))
        changes.extend(FadeOut(arrow) for arrow in arrows)
        changes.extend(FadeOut(dot) for dot in particles)
        if changes:
            self.scene.play(*changes, run_time=duration)
        self.diagram.remove(*old_parts.values()).add(*new_parts.values())
        self.diagram.parts = new.parts
        self.diagram.elements = new.elements

    def step(self, step: Step, *, draw_time=0.65, travel_time=0.85,
             change_time=0.85, hold=0.55, effects=()):
        """Show concurrent flows, animate the graph edit, then hold the product."""
        after = step.apply(self.state)
        placement = self._placement()
        new = self._diagram(after).apply_points_function_about_point(placement, about_point=ORIGIN)
        initial = self._diagram(self.state) if step.flows else None
        arrows = [self._arrow(f, initial) for f in step.flows]
        self.show()
        self._caption(step.label)
        effects = tuple(effects)
        if effects:
            self.scene.play(*(effect.draw() for effect in effects), run_time=draw_time)
        particles = (self._animate_flows(step.flows, arrows, placement, draw_time, travel_time)
                     if arrows else [])
        moving = any(a.pos != after.atoms[k].pos for k, a in self.state.atoms.items())
        if moving and (step.flows or self.state.bonds.keys() != after.bonds.keys()):
            # Form the product at the reaction site before moving its fragments.
            # This keeps newly created bonds and lone pairs attached during motion.
            intermediate = after.copy()
            for k, a in self.state.atoms.items():
                intermediate.edit(k, pos=a.pos)
            try:
                stationary = self._diagram(intermediate)
            except ValueError:
                # A new label or bond may only fit at the destination.
                stationary = None
            if stationary is not None:
                stationary.apply_points_function_about_point(placement, about_point=ORIGIN)
                self._transition(stationary, arrows, particles, change_time * 0.4)
                arrows, particles = [], []
                change_time *= 0.6
        self._transition(new, arrows, particles, change_time)
        self.state = after
        if hold:
            self.scene.wait(hold)
        if effects:
            self.scene.play(*(FadeOut(effect) for effect in effects), run_time=0.35)
        return self

    def play(self, *steps: Step, **timing):
        """Check the entire sequence before playing its first step."""
        preview = self.state
        for step in steps:
            preview = step.apply(preview)
        for step in steps:
            self.step(step, **timing)
        return self

    def clear(self, run_time=0.5):
        objects = [self.diagram]
        if self.caption is not None:
            objects.append(self.caption)
        self.scene.play(*(FadeOut(obj) for obj in objects), run_time=run_time)
        self.caption = None
        return self
