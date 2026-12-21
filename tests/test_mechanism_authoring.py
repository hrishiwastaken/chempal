import math

import numpy as np
import pytest
from manim import Scene, tempconfig

from chempal import Diagram, Element, Molecule, ReactionPlayer, Step, atom, bond, pair
from examples.mechanism_authoring import carbonyl_addition


def test_polar_geometry_and_component_edits():
    start = (Molecule().atom("a", "C", (0, 0))
             .attach("a", "b", "C", angle=60, length=2)
             .attach("b", "h", "H", angle="R", length=1))
    assert start.atoms["b"].pos == pytest.approx((1, math.sqrt(3)))
    assert start.component("h") == ("a", "b", "h")
    broken = (Step().unbond("a", "b").shift_component("h", (2, -1))
              .move_relative("h", "b", angle="D", length=1.2).apply(start))
    assert broken.atoms["a"].pos == (0, 0)
    assert broken.atoms["b"].pos == pytest.approx((3, math.sqrt(3) - 1))
    assert broken.atoms["h"].pos == pytest.approx((3, math.sqrt(3) - 2.2))
    assert broken.component("h") == ("b", "h")
    assert start.atoms["b"].pos == pytest.approx((1, math.sqrt(3)))

    isolated = Molecule().atom("ion", "Na")
    assert isolated.shift_component("ion", (1, 2)).atoms["ion"].pos == (1, 2)
    with pytest.raises(ValueError):
        start.attach("a", "x", "C", order=4)
    assert "x" not in start.atoms


def test_fusion_preserves_shared_bond_and_picks_open_side():
    scaffold = Molecule().ring("abcdef", center=(0, 0), radius=1.35, start_angle=-30,
                               orders=[2, 1, 2, 1, 2, 1])
    starting_bond = scaffold.bonds["a", "b"]
    scaffold.fuse("a", "b", ["p", "q", "r"], orders=[1, 2, 1, 1])
    assert scaffold.bonds["a", "b"] == starting_bond
    assert scaffold.bonds["p", "q"].order == 2
    assert scaffold.atoms["q"].pos[0] > scaffold.atoms["a"].pos[0]
    edge = math.dist(scaffold.atoms["a"].pos, scaffold.atoms["b"].pos)
    names = ["a", "b", "p", "q", "r", "a"]
    for left, right in zip(names, names[1:]):
        assert math.dist(scaffold.atoms[left].pos, scaffold.atoms[right].pos) == pytest.approx(edge)
    before = scaffold.copy()
    with pytest.raises(ValueError):
        scaffold.fuse("a", "b", ["duplicate", "duplicate"])
    assert scaffold.atoms == before.atoms and scaffold.bonds == before.bonds
    upper = Molecule().atom("u", "", (0, 0)).atom("v", "", (2, 0)).bond("u", "v")
    assert upper.copy().fuse("u", "v", ["w"], side="left").atoms["w"].pos[1] > 0
    assert upper.copy().fuse("u", "v", ["w"], side="right").atoms["w"].pos[1] < 0
    with pytest.raises(ValueError, match="either rotation or start_angle"):
        Molecule().ring("uvw", rotation=30, start_angle=60)


def test_automatic_lone_pairs_and_charge_follow_occupied_directions():
    oxygen = (Molecule().atom("o", "O", pairs=2, charge=-1, charge_at="auto")
              .attach("o", "h", "H", angle="R", length=1.5)
              .atom("nearby", "Na", (0, 1.4)))
    first = Diagram(oxygen)
    source = pair("o", index=0)
    center = first.anchor(atom("o"))
    assert first.anchor(source)[0] < center[0]  # On the far side of the right-hand bond.
    assert first.elements["o"].charge_mark.get_y() < center[1]
    moved = oxygen.copy().move_relative("h", "o", angle="L")
    second = Diagram(moved)
    assert second.anchor(source)[0] > second.anchor(atom("o"))[0]
    assert len(Element("O", pairs=2, charge=-1, charge_at="auto").sites) == 2


def test_automatic_pairs_participate_in_transfers_and_apply_stays_atomic():
    reactants, step = carbonyl_addition()
    product = step.apply(reactants)
    assert len(reactants.atoms["oxygen"].pairs) == 2
    assert len(product.atoms["oxygen"].pairs) == 3
    assert product.atoms["oxygen"].charge == -1
    assert product.atoms["hydroxide"].charge == 0
    assert product.charge == reactants.charge
    assert product.bonds["carbonyl", "oxygen"].order == 1
    assert product.bonds["carbonyl", "hydroxide"].order == 1
    assert Diagram(product).parts[pair("oxygen", index=2).key]
    with pytest.raises(ValueError, match="Missing source"):
        Step().transfer(pair("oxygen", index=3), atom("carbonyl")).apply(reactants)
    double_donation = (Step().transfer(pair("oxygen", index=0), atom("carbonyl"))
                       .transfer(pair("oxygen", index=1), atom("hydrogen")))
    assert not double_donation.apply(reactants).atoms["oxygen"].pairs


def test_visual_arrow_accepts_labels_and_aiming_without_applying_changes():
    before, _ = carbonyl_addition()
    preview = Step().arrow(pair("hydroxide"), bond("hydroxide", "carbonyl"),
                           label="Preview", aim_at=atom("carbonyl"))
    assert preview.flows[0].aim_at == atom("carbonyl")
    assert preview.flows[0].label == "Preview"
    assert preview.apply(before).atoms == before.atoms
    assert preview.apply(before).bonds == before.bonds


def test_visual_arrow_ends_at_aim_at_in_the_diagram():
    class Demo(Scene):
        def construct(self):
            before, _ = carbonyl_addition()
            player = ReactionPlayer(self, before)
            source = pair("hydroxide")
            target = bond("hydroxide", "carbonyl")
            aim = atom("carbonyl", "UL")
            preview = Step().arrow(source, target, aim_at=aim)
            diagram = player.diagram
            arrow = player._arrow(preview.flows[0], diagram)
            np.testing.assert_allclose(arrow.path.get_start(), diagram.anchor(source))
            np.testing.assert_allclose(arrow.path.get_end(), diagram.anchor(aim))
            assert not np.allclose(arrow.path.get_end(), diagram.anchor(target))

    with tempconfig({"dry_run": True, "progress_bar": "none", "verbosity": "ERROR"}):
        Demo(skip_animations=True).render()


@pytest.mark.parametrize(("stagger", "labels", "flow_counts"), [
    (None, True, [1, 1]),
    (True, False, [1, 1]),
    (False, True, [2]),
    (None, False, [2]),
])
def test_staggered_preview_and_one_commit(stagger, labels, flow_counts):
    class RecordingPlayer(ReactionPlayer):
        def __init__(self, scene, molecule):
            super().__init__(scene, molecule)
            self.events = []

        def _caption(self, label):
            self.events.append(label)
            super()._caption(label)

        def _animate_flows(self, flows, arrows, placement, draw_time, travel_time):
            assert self.state.atoms == original.atoms and self.state.bonds == original.bonds
            if flows[0].aim_at is not None:
                view = self._diagram(original)
                endpoint = view.anchor(flows[0].aim_at, toward=view.anchor(flows[0].source))
                np.testing.assert_allclose(arrows[0].path.get_end(), endpoint, atol=1e-7)
            self.events.append(len(flows))
            return super()._animate_flows(flows, arrows, placement, draw_time, travel_time)

    class Demo(Scene):
        def construct(self):
            player = RecordingPlayer(self, original)
            player.show().step(step, stagger=stagger, arrow_hold=0, hold=0)
            assert [event for event in player.events if isinstance(event, int)] == flow_counts
            if stagger is None and labels:
                assert player.events == [step.label, step.flows[0].label, 1,
                                         step.flows[1].label, 1, step.label]
            assert player.state.atoms == step.apply(original).atoms
            assert set(self.mobjects) == {player.diagram, player.caption}

    original, sample = carbonyl_addition()
    step = sample if labels else Step(sample.label)
    if not labels:
        for flow in sample.flows:
            step.transfer(flow.source, flow.target, bend=flow.bend, aim_at=flow.aim_at)
    with tempconfig({"dry_run": True, "quality": "low_quality", "progress_bar": "none",
                     "disable_caching": True, "verbosity": "ERROR"}):
        Demo(skip_animations=True).render()
