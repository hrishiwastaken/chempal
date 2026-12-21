import av
import numpy as np
from manim import (
    LEFT, OUT, RIGHT, UP, AnimationGroup, Circle, Create, FadeIn, FadeOut,
    MovingCameraScene, Rotate, Square, Succession, Text, VGroup, tempconfig,
)

from chempal import (
    AbsorptionSpectrum, Band, Diagram, ElectronArrow, Element, EnergyProfile,
    Equation, ReactionPlayer, atom,
)
from examples.reactions import homolysis


class MixedAnimations(MovingCameraScene):
    def assert_drawn(self, *objects):
        # A native AnimationGroup may wrap animated objects in its own Group.
        expected = {part for obj in objects for part in obj.family_members_with_points()}
        actual = {part for obj in self.mobjects for part in obj.family_members_with_points()}
        actual.discard(self.camera.frame)
        assert actual == expected

    def construct(self):
        self.camera.background_color = "#102031"
        original, split, join = homolysis()
        title = Text("Manim and ChemPal").to_edge(UP)
        marker = Square(0.45).shift(LEFT * 4)
        self.play(Create(marker), FadeIn(title), run_time=0.35)

        # Both kinds of animation can share an AnimationGroup and a Succession.
        drawings = [
            Element("Cl", pairs="R"),
            Diagram(original),
            ElectronArrow((-2, 0), (2, 0)),
            Equation("Cl₂", "2 Cl·"),
            EnergyProfile([0, 2, 0]),
            AbsorptionSpectrum([Band("LMCT", 340, 25, 1)]),
        ]
        for drawing in drawings:
            self.play(Succession(
                AnimationGroup(drawing.draw(), marker.animate.shift(RIGHT * 0.1)),
                Rotate(marker, 0.2),
            ), run_time=0.4)
            assert drawing in self.get_mobject_family_members()
            self.assert_drawn(title, marker, drawing)
            self.play(drawing.animate.scale(0.85).shift(UP * 0.3), run_time=0.2)
            self.play(FadeOut(drawing), run_time=0.2)
            self.assert_drawn(title, marker)

        player = ReactionPlayer(self, original, captions=False)
        player.draw(run_time=0.4)
        diagram = player.diagram
        panel = VGroup(Circle(0.16).shift(RIGHT * 4), diagram)
        self.add(panel)
        self.play(self.camera.frame.animate.scale(0.9),
                  panel.animate.rotate(0.4, axis=OUT).scale(0.8).shift(UP * 0.45),
                  run_time=0.5)
        before = {key: diagram.anchor(atom(key)) for key in original.atoms}
        player.highlight("a", run_time=0.25)
        timing = dict(draw_time=0.3, travel_time=0.3, change_time=0.45, hold=0)
        player.step(split, **timing)
        assert player.diagram is diagram and diagram in panel
        self.assert_drawn(title, marker, panel)
        assert np.linalg.norm(diagram.anchor(atom("a")) - before["a"]) > 0.3
        player.step(join, **timing)
        for name, position in before.items():
            np.testing.assert_allclose(diagram.anchor(atom(name)), position, atol=1e-7)
        self.play(FadeOut(panel), FadeOut(marker), run_time=0.35)
        self.assert_drawn(title)
        self.play(title.animate.move_to([0, 0, 0]), run_time=0.4)
        self.wait(0.4)


def test_native_and_chempal_animations_render_to_the_same_video(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with tempconfig({
        "renderer": "cairo", "write_to_movie": True, "dry_run": False,
        "save_last_frame": False, "format": "mp4", "output_file": "mixed",
        "media_dir": "media", "pixel_width": 480, "pixel_height": 270,
        "frame_rate": 15, "progress_bar": "none", "verbosity": "ERROR",
    }):
        scene = MixedAnimations()
        scene.render()
        movie = scene.renderer.file_writer.movie_file_path

    with av.open(str(movie)) as container:
        frames = list(container.decode(video=0))
        assert len(frames) > 75
        assert (frames[0].width, frames[0].height) == (480, 270)
        assert np.any(frames[18].to_ndarray(format="rgb24") != frames[-1].to_ndarray(format="rgb24"))
