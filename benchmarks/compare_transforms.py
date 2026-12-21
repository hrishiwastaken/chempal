"""Run with python -m benchmarks.compare_transforms from the checkout."""
from time import perf_counter

import av
from manim import ORANGE, RIGHT, TEAL, Dot, Scene, VGroup, config, linear, tempconfig

from chempal._gpu import MovieRenderer, open_context


def main():
    ctx = open_context()
    print(ctx.info["GL_RENDERER"])
    original = config.renderer
    try:
        with tempconfig({
            "renderer": "opengl", "pixel_width": 1920, "pixel_height": 1080,
            "frame_rate": 30, "media_dir": "media/benchmark", "disable_caching": True,
            "progress_bar": "none", "verbosity": "ERROR", "write_to_movie": True,
            "format": "mp4", "save_sections": False,
        }):
            template = VGroup(*(
                Dot([x * 0.56, y * 0.56, 0], radius=0.16 if (x+y) % 2 else 0.1,
                    color=TEAL if (x+y) % 2 else ORANGE)
                for x in range(-10, 11) for y in range(-5, 6)
            ))

            class Lattice(Scene):
                def construct(self):
                    lattice = template.copy()
                    self.add(lattice)
                    self.play(lattice.animate.shift(RIGHT * 0.65).scale(0.8),
                              run_time=2, rate_func=linear)

            for mode in ("manim", "retained"):
                config.output_file = mode
                renderer = MovieRenderer(ctx)
                try:
                    scene = Lattice(renderer=renderer)
                    if mode == "manim":
                        # Keep the same context, readback and encoder for both trials.
                        renderer.pipeline.transforms_enabled = False
                        renderer.pipeline.draw = lambda *args: False
                    started = perf_counter()
                    scene.render()
                    elapsed = perf_counter() - started
                    with av.open(str(renderer.file_writer.movie_file_path)) as video:
                        frames = sum(1 for _ in video.decode(video=0))
                    if frames != 60:
                        raise RuntimeError(f"Expected 60 frames, decoded {frames}")
                    print(f"{mode} took {elapsed:.2f}s for {frames} frames "
                          f"({renderer.transform_frames} interpolated on the GPU)")
                finally:
                    renderer.release()
    finally:
        config.renderer = original
        ctx.release()


if __name__ == "__main__":
    main()
