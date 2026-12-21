import av
import numpy as np
import pytest
from manim import LEFT, RIGHT, Dot, FadeIn, Line, Scene, VGroup, config, linear, tempconfig

from chempal import AtomicOrbital, CrystalField, EnergyProfile, ReactionPlayer
from chempal import __main__ as cli
from chempal._gpu import (
    FrameConverter, GraphicsUnavailable, MovieRenderer, _ContinuousWriter, open_context,
)
from examples.reactions import homolysis


def test_unavailable_device_and_cpu_override(monkeypatch):
    def unavailable():
        raise RuntimeError("no device")

    monkeypatch.setattr(cli, "open_context", unavailable)
    assert cli.select_context("auto") is None
    with pytest.raises(SystemExit, match="no device"):
        cli.select_context("opengl")
    monkeypatch.setattr(cli, "open_context", lambda: pytest.fail("unexpected GPU probe"))
    assert cli.select_context("cairo") is None


def test_software_opengl_falls_back_and_releases_context(monkeypatch):
    class Software:
        info = {"GL_RENDERER": "llvmpipe (LLVM)", "GL_VERSION": "4.5"}
        released = False

        def release(self):
            self.released = True

    context = Software()
    monkeypatch.setattr(cli, "open_context", lambda: context)
    assert cli.select_context("auto") is None
    assert context.released


def test_encoder_probe_falls_back_to_cpu_only_in_auto(tmp_path, monkeypatch):
    attempts = []
    start = _ContinuousWriter._start_encoder

    def probe(self, codec):
        attempts.append(codec)
        if codec != "libx264":
            raise ValueError("encoder unavailable")
        start(self, codec)

    monkeypatch.setattr(_ContinuousWriter, "_start_encoder", probe)
    monkeypatch.chdir(tmp_path)
    with tempconfig({"renderer": "opengl", "media_dir": "media", "write_to_movie": True,
                     "format": "mp4", "pixel_width": 320, "pixel_height": 180}):
        renderer = MovieRenderer(None)
        writer = _ContinuousWriter(renderer, "Demo")
        renderer.file_writer = writer
        renderer.encoder = "h264_nvenc"
        with pytest.raises(RuntimeError, match="h264_nvenc"):
            writer.open_partial_movie_stream("forced.mp4")
        assert attempts == ["h264_nvenc"]
        attempts.clear()
        renderer.encoder = "auto"
        try:
            writer.open_partial_movie_stream(str(tmp_path / "fallback.mp4"))
            writer.write_frame(np.zeros((180, 320, 4), np.uint8), num_frames=3)
            writer.finish()
        finally:
            renderer.release()
        assert attempts == ["h264_nvenc", "h264_qsv", "libx264"]
        with av.open(str(writer.movie_file_path)) as movie:
            assert len(list(movie.decode(video=0))) == 3


def test_launcher_falls_back_before_constructing_scene(monkeypatch, tmp_path):
    events = []

    class Device:
        def release(self):
            events.append("release")

    class Demo(Scene):
        def construct(self):
            events.append(config.renderer.value)

    def fail_probe(self):
        raise GraphicsUnavailable("failed test")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "select_context", lambda renderer: Device())
    monkeypatch.setattr(cli, "scene_classes_from_file", lambda path: [Demo])
    monkeypatch.setattr(MovieRenderer, "init_scene", lambda self, scene: fail_probe(self))
    with tempconfig({}):
        cli.main(["render", "-ql", "--dry_run", "example.py", "Demo"])
    assert events == ["cairo", "release"]


@pytest.fixture(scope="module")
def context():
    try:
        ctx = open_context()
    except RuntimeError as exc:
        pytest.skip(f"No OpenGL context ({exc})")
    yield ctx
    ctx.release()


@pytest.fixture(autouse=True)
def restore_renderer():
    # tempconfig restores the config dictionary but not Manim's dynamic bases.
    original = config.renderer
    yield
    config.renderer = original


def test_compute_luma_chroma_orientation_and_partial_workgroups(context):
    if context.version_code < 430:
        pytest.skip("Compute shaders require OpenGL 4.3")
    rgba = np.random.default_rng(9).integers(0, 256, (18, 72, 4), dtype=np.uint8)
    # Compare to PyAV's full-resolution BT.601 conversion with our 2x2 box
    # filter. Swscale's default 420 filter also samples neighboring blocks.
    y, u, v = av.VideoFrame.from_ndarray(rgba, format="rgba").to_ndarray(format="yuv444p")
    chroma = [plane.reshape(9, 2, 36, 2).mean(axis=(1, 3)).ravel() for plane in (u, v)]
    expected = np.concatenate([y.ravel(), *chroma]).reshape(27, 72)
    texture = context.texture((72, 18), 4, rgba[::-1].tobytes())
    converter = FrameConverter(context, texture)
    try:
        np.testing.assert_allclose(converter.read(), expected, atol=1)
        # The hardware encoder expects interleaved UV. Two asynchronous
        # submissions must retain both their original colors and repeat counts.
        converter.shader["nv12"].value = True
        assert converter.submit(3) is None
        texture.write(bytes(72 * 18 * 4))
        frame, count = converter.submit(1)
        assert count == 3
        np.testing.assert_allclose(frame[:18], y, atol=1)
        np.testing.assert_allclose(frame[18:].reshape(-1, 2), np.stack(chroma, axis=1), atol=1)
        last, count = converter.drain()
        assert count == 1 and converter.drain() is None
        assert np.all(last[:18] == 16) and np.all(last[18:] == 128)
    finally:
        converter.release()
        texture.release()


def test_opengl_mobjects(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with tempconfig({"renderer": "opengl", "media_dir": "media"}):
        field = CrystalField(electrons=2)
        assert len(field) == len(list(field))
        assert field[0] is field.reference
        field.split().begin()
        assert EnergyProfile([1, 3, 0]).curve.has_points()
        orbital = AtomicOrbital("pz", resolution=32)
        assert len(orbital) == 1
        assert len(orbital[0].get_triangulation()) > 1000
        assert orbital.width > 0


@pytest.mark.parametrize("compute,stream", [(False, True), (True, True), (True, False)])
def test_accelerated_movie(context, tmp_path, monkeypatch, compute, stream):
    monkeypatch.chdir(tmp_path)

    class Demo(Scene):
        def construct(self):
            orbital = AtomicOrbital("px", resolution=12).shift(LEFT * 4)
            self.add(orbital)
            dot = Dot(radius=0.22).shift(RIGHT * 4)
            self.add(dot)
            self.play(dot.animate.shift(RIGHT * 1.5), run_time=0.6)
            original, split, _ = homolysis()
            player = ReactionPlayer(self, original, captions=False)
            player.draw(run_time=0.2)
            player.step(split, draw_time=0.2, travel_time=0.2, change_time=0.5, hold=0.4)
            assert player.diagram in self.get_mobject_family_members()

    with tempconfig({
        "renderer": "opengl", "format": "mp4", "write_to_movie": True,
        "media_dir": "media", "pixel_width": 320, "pixel_height": 180, "frame_rate": 5,
        "disable_caching": stream, "progress_bar": "none", "verbosity": "ERROR",
    }):
        renderer = MovieRenderer(context, compute=compute)
        try:
            Demo(renderer=renderer).render()
            movie = renderer.file_writer.movie_file_path
            assert len(renderer.file_writer.partial_movie_files) == (1 if stream else 7)
            if not compute:
                assert renderer.converter is None
        finally:
            renderer.release()

    with av.open(str(movie)) as video:
        frames = [f.to_ndarray(format="rgb24") for f in video.decode(video=0)]
    assert len(frames) >= 10
    assert frames[0].shape == (180, 320, 3)
    assert all(frame[:, :100].max() > 80 for frame in frames)
    assert not np.array_equal(frames[0][:, 220:], frames[2][:, 220:])
    # The horizontal Cl-Cl stroke crosses the center before homolysis.
    assert frames[4][88:92, 155:165].max() > 40
    assert frames[-1][:, 100:220].max() > 80


def test_retained_vertices_match_manim_and_updaters_still_run(context, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    class Motion(Scene):
        def construct(self):
            dots = VGroup(Dot(LEFT, radius=0.3), Dot(RIGHT, radius=0.3), Line(LEFT, RIGHT))
            self.play(FadeIn(dots), run_time=0.5)
            origin = dots.get_center().copy()
            self.play(dots.animate.shift(RIGHT * 2), rate_func=linear, run_time=0.5)
            np.testing.assert_allclose(dots.get_center(), origin + RIGHT * 2, atol=1e-6)
            old_count = self.renderer.transform_frames
            calls = []
            dots.add_updater(lambda mob, dt: calls.append(dt))
            self.play(dots.animate.shift(LEFT), run_time=0.5)
            assert self.renderer.transform_frames == old_count
            assert calls

    results = []
    with tempconfig({"renderer": "opengl", "pixel_width": 320, "pixel_height": 180,
                     "frame_rate": 8, "dry_run": True, "disable_caching": True,
                     "progress_bar": "none", "verbosity": "ERROR"}):
        for retained in (False, True):
            renderer = MovieRenderer(context)
            try:
                scene = Motion(renderer=renderer)
                frames = []
                renderer.file_writer.write_frame = lambda r: frames.append(r.get_frame())
                supported = renderer.pipeline.transforms_enabled
                if not retained:
                    renderer.pipeline.transforms_enabled = False
                    renderer.pipeline.draw = lambda *args: False
                scene.render()
                assert renderer.transform_frames == (8 if supported and retained else 0)
                assert len(frames) == 12
                results.append(np.asarray(frames, dtype=float))
            finally:
                renderer.release()
    assert results[1][4, :, :, :3].max() > 100
    assert np.abs(results[0] - results[1]).mean(axis=(1, 2, 3)).max() < 0.5
