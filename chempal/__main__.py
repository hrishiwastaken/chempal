"""Render a Manim scene using hardware acceleration when available."""
import argparse
from pathlib import Path
import sys

from manim import config, tempconfig
from manim.cli.render.commands import render
from manim.utils.module_ops import scene_classes_from_file

from ._gpu import GraphicsUnavailable, MovieRenderer, open_context, software_renderer


def select_context(renderer):
    if renderer == "cairo":
        return None
    try:
        ctx = open_context()
    except RuntimeError as exc:
        if renderer == "opengl":
            raise SystemExit(f"Cannot initialize OpenGL ({exc})") from exc
        print(f"OpenGL unavailable ({exc})", file=sys.stderr)
        return None
    name = ctx.info["GL_RENDERER"]
    print(f"ChemPal OpenGL device - {name} ({ctx.info['GL_VERSION']})", flush=True)
    if renderer == "auto" and software_renderer(name):
        print("Software OpenGL detected", file=sys.stderr)
        ctx.release()
        return None
    return ctx


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m chempal",
        usage="%(prog)s [render] [options] [Manim options] FILE [SCENE ...]",
        description=__doc__, allow_abbrev=False,
        epilog="Use Manim options such as -qh, -a, -o, --fps and --media_dir.",
    )
    parser.add_argument("--renderer", choices=("auto", "opengl", "cairo"), default="auto",
                        help="Default to hardware OpenGL with Cairo fallback.")
    parser.add_argument("--gpu-info", action="store_true", help="Show the selected device and exit.")
    parser.add_argument("--no-compute", action="store_true", help="Use standard Manim frame readback.")
    parser.add_argument("--fast", action="store_true",
                        help="Skip the disk cache and stream the entire MP4 through one encoder.")
    parser.add_argument("--encoder", choices=("auto", "h264_nvenc", "h264_qsv", "libx264"),
                        default="auto", help="Select a single-pass MP4 encoder (implies --fast).")
    options, args = parser.parse_known_args(argv)
    if args[:1] == ["render"]:
        args.pop(0)
    if not args and not options.gpu_info:
        parser.error("Supply a scene file or use --gpu-info")

    ctx = select_context(options.renderer)
    try:
        if ctx is None:
            print("ChemPal using Cairo (CPU)", flush=True)
        if options.gpu_info:
            print(f"Python executable - {getattr(sys, '_base_executable', sys.executable)}")
            print("OpenGL 4.3 compute available" if ctx and ctx.version_code >= 430
                  else "OpenGL 4.3 compute unavailable")
            return

        # Manim's notebook mode returns parsed arguments without running a scene.
        backend = "opengl" if ctx else "cairo"
        parsed = render.main(args=["--jupyter", "--renderer", backend, "--write_to_movie", *args],
                             standalone_mode=False)
        config.digest_args(parsed)
        if options.fast or options.encoder != "auto":
            config.disable_caching = True
        if options.encoder != "auto" and (ctx is None or config.save_sections
                or config.transparent or config.format not in (None, "mp4")
                or config.dry_run or config.save_last_frame):
            parser.error("--encoder requires OpenGL and opaque MP4 video without --save_sections")
        for scene_type in scene_classes_from_file(Path(config.input_file)):
            with tempconfig({}):
                if ctx is not None:
                    renderer = MovieRenderer(ctx, compute=not options.no_compute,
                                             encoder=options.encoder)
                    try:
                        scene = scene_type(renderer=renderer)
                    except GraphicsUnavailable as exc:
                        if options.renderer == "opengl" or options.encoder != "auto":
                            raise SystemExit(f"OpenGL unavailable ({exc})") from exc
                        print(f"ChemPal falling back to Cairo ({exc})", file=sys.stderr)
                    else:
                        scene.render()
                        continue
                    finally:
                        renderer.release()
                config.renderer = "cairo"
                scene_type().render()
                config.renderer = backend
    finally:
        if ctx is not None:
            ctx.release()


if __name__ == "__main__":
    main()
