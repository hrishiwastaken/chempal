"""Headless OpenGL rendering and optional GPU conversion for Manim's MP4 writer."""
from contextlib import ExitStack
from queue import Queue
import sys
from threading import Thread
import time

import av
import moderngl as gl
import numpy as np
from manim import AnimationGroup, Create, Line, MoveAlongPath, Transform, Write, config
from manim.mobject.opengl.opengl_vectorized_mobject import OpenGLVMobject
from manim.renderer.opengl_renderer import OpenGLRenderer
from manim.renderer.shader import SHADER_FOLDER, get_shader_code_from_file, shader_program_cache
from manim.scene.scene_file_writer import SceneFileWriter
from manim.utils.caching import handle_caching_play
from manim.utils.file_ops import write_to_movie

from ._pipeline import VectorPipeline


class GraphicsUnavailable(RuntimeError):
    """The device could not initialize a usable offscreen renderer."""


def open_context():
    """Prefer compute support, then try plain OpenGL, including headless EGL."""
    errors = []
    for version in (430, 330):
        for options in ({}, {"backend": "egl"}):
            try:
                return gl.create_standalone_context(require=version, **options)
            except Exception as exc:
                # glcontext's native backends can raise plain Exception.
                errors.append(str(exc))
    raise RuntimeError(" / ".join(dict.fromkeys(errors)))


def software_renderer(name):
    return any(token in name.lower() for token in (
        "llvmpipe", "softpipe", "swrast", "software rasterizer", "swiftshader",
        "gdi generic", "microsoft basic render driver",
    ))


# Each invocation converts an 8x2 tile to planar, limited-range BT.601.
# Four bytes per uint avoids requiring 8-bit storage extensions. Flip OpenGL's
# bottom-up input here, before the transfer to the video encoder.
_YUV420 = """
#version 430
layout(local_size_x=8, local_size_y=8) in;
layout(rgba8, binding=0) readonly uniform image2D source;
layout(std430, binding=0) writeonly buffer Output { uint words[]; };
uniform bool nv12;

float luma(vec3 rgb) {
    return (16.0 + 219.0 * dot(rgb, vec3(0.299, 0.587, 0.114))) / 255.0;
}

void main() {
    ivec2 pos = ivec2(gl_GlobalInvocationID.xy) * ivec2(8, 2);
    ivec2 size = imageSize(source);
    if (any(greaterThanEqual(pos, size))) return;
    int y = (pos.y * size.x + pos.x) / 4;
    int plane = size.x * size.y / 4;
    int uv = plane + (pos.y / 2 * size.x + pos.x) / 8;
    vec4 u, v;
    for (int i = 0; i < 2; ++i) {
        vec4 top, bottom;
        for (int j = 0; j < 2; ++j) {
            int k = i * 2 + j;
            ivec2 p = ivec2(pos.x + 2*k, size.y - 1 - pos.y);
            vec3 a = imageLoad(source, p).rgb;
            vec3 b = imageLoad(source, p + ivec2(1, 0)).rgb;
            vec3 c = imageLoad(source, p + ivec2(0, -1)).rgb;
            vec3 d = imageLoad(source, p + ivec2(1, -1)).rgb;
            top[2*j] = luma(a);
            top[2*j+1] = luma(b);
            bottom[2*j] = luma(c);
            bottom[2*j+1] = luma(d);
            vec3 rgb = (a+b+c+d) * 0.25;
            u[k] = (128.0 + 224.0 * dot(rgb, vec3(-0.168736,-0.331264,0.5))) / 255.0;
            v[k] = (128.0 + 224.0 * dot(rgb, vec3(0.5,-0.418688,-0.081312))) / 255.0;
        }
        words[y+i] = packUnorm4x8(top);
        words[y+size.x/4+i] = packUnorm4x8(bottom);
    }
    if (nv12) {
        int base = plane + 2 * (uv - plane);
        words[base] = packUnorm4x8(vec4(u.x, v.x, u.y, v.y));
        words[base+1] = packUnorm4x8(vec4(u.z, v.z, u.w, v.w));
    } else {
        words[uv] = packUnorm4x8(u);
        words[uv+plane/4] = packUnorm4x8(v);
    }
}
"""


class FrameConverter:
    def __init__(self, context, texture):
        self.context = context
        self.texture = texture
        width, height = texture.size
        if width % 8 or height % 2:
            raise ValueError("GPU conversion needs multiples of 8 by 2 pixels")
        self.shader = context.compute_shader(_YUV420)
        self.buffers = []
        try:
            for _ in range(2):
                self.buffers.append(context.buffer(reserve=width * height * 3 // 2))
        except Exception:
            self.release()
            raise
        self.pending = None
        self.index = 0

    def submit(self, count=1):
        """Dispatch the next frame before reading back the previous one."""
        width, height = self.texture.size
        self.texture.bind_to_image(0, read=True, write=False)
        buffer = self.buffers[self.index]
        buffer.bind_to_storage_buffer(0)
        self.shader.run((width + 63) // 64, (height + 15) // 16)
        self.context.memory_barrier(gl.BUFFER_UPDATE_BARRIER_BIT)
        previous = self.drain()
        self.pending = buffer, count
        self.index ^= 1
        return previous

    def drain(self):
        if self.pending is None:
            return None
        buffer, count = self.pending
        width, height = self.texture.size
        frame = np.frombuffer(buffer.read(), np.uint8).reshape(height * 3 // 2, width)
        self.pending = None
        return frame, count

    def read(self):
        self.submit()
        return self.drain()[0]

    def release(self):
        for buffer in self.buffers:
            buffer.release()
        self.shader.release()


class _MovieWriter(SceneFileWriter):
    frame_format = "yuv420p"

    def open_partial_movie_stream(self, file_path=None):
        self._encoder_error = None
        super().open_partial_movie_stream(file_path)
        # Apply backpressure before the first frame. A 4K RGBA frame is 32 MiB.
        self.queue.maxsize = 4
        codec = self.video_stream.codec_context
        if codec.name == "libx264":
            options = dict(codec.options)
            options.pop("an", None)
            codec.options = {**options, "preset": "veryfast"}

    def listen_and_write(self):
        try:
            super().listen_and_write()
        except Exception as exc:
            # Let the producer finish even if it was blocked on a full queue.
            self._encoder_error = exc
            while self.queue.get()[1] is not None:
                pass

    def close_partial_movie_stream(self):
        if self.renderer.converter:
            self._enqueue(self.renderer.converter.drain())
        try:
            super().close_partial_movie_stream()
        finally:
            if self._encoder_error:
                raise self._encoder_error

    def _enqueue(self, result):
        if result is not None:
            frame, count = result
            super().write_frame(frame, count)

    def write_frame(self, frame_or_renderer, num_frames=1):
        if getattr(self, "_encoder_error", None):
            raise self._encoder_error
        converter = self.renderer.converter
        if converter is not None and frame_or_renderer is self.renderer:
            try:
                self._enqueue(converter.submit(num_frames))
                return
            except (gl.Error, RuntimeError) as exc:
                # Preserve order if dispatch failed while an older frame was pending.
                self._enqueue(converter.drain())
                print(f"ChemPal GPU conversion failed, using RGBA for remaining frames ({exc})",
                      file=sys.stderr)
                converter.release()
                self.renderer.converter = None
        super().write_frame(frame_or_renderer, num_frames)

    def encode_and_write_frame(self, frame, num_frames):
        if frame.ndim != 2:
            return super().encode_and_write_frame(frame, num_frames)
        for _ in range(num_frames):
            video_frame = av.VideoFrame.from_ndarray(frame, format=self.frame_format)
            for packet in self.video_stream.encode(video_frame):
                self.video_container.mux(packet)


class _ContinuousWriter(_MovieWriter):
    """One bounded producer/consumer stream per uncached, opaque MP4 scene."""

    _active = False

    def _start_encoder(self, codec):
        from manim.scene.scene_file_writer import to_av_frame_rate

        options = {
            "h264_nvenc": {"preset": "p4", "rc": "vbr", "cq": "20", "b": "0"},
            "h264_qsv": {"preset": "fast", "global_quality": "20"},
            "libx264": {"preset": "veryfast", "crf": "23"},
        }
        container = av.open(str(self.partial_movie_file_path), mode="w")
        try:
            stream = container.add_stream(codec, rate=to_av_frame_rate(config.frame_rate),
                                          options=options[codec])
            encoder = stream.codec_context
            encoder.width, encoder.height = config.pixel_width, config.pixel_height
            encoder.pix_fmt = "nv12" if codec == "h264_qsv" else "yuv420p"
            # Codec registration alone doesn't imply a working hardware device.
            container.start_encoding()
        except Exception:
            container.close()
            raise
        self.video_container, self.video_stream = container, stream
        self.frame_format = encoder.pix_fmt
        if self.renderer.converter:
            self.renderer.converter.shader["nv12"].value = self.frame_format == "nv12"

    def open_partial_movie_stream(self, file_path=None):
        if self._active:
            return
        self.partial_movie_file_path = file_path or self.partial_movie_files[self.renderer.num_plays]
        requested = self.renderer.encoder
        codecs = ("h264_nvenc", "h264_qsv", "libx264") if requested == "auto" else (requested,)
        for codec in codecs:
            try:
                self._start_encoder(codec)
                break
            except (av.error.FFmpegError, ValueError) as exc:
                if codec == codecs[-1]:
                    raise RuntimeError(f"Cannot start {codec} ({exc})") from exc
        print(f"ChemPal single-pass video encoder - {codec} ({self.frame_format})", flush=True)
        self.queue = Queue(maxsize=4)
        self._encoder_error = None
        self.writer_thread = Thread(target=self.listen_and_write)
        self.writer_thread.start()
        self._active = True

    def close_partial_movie_stream(self):
        # Leave the encoder and queued frames alive across Scene.play calls.
        pass

    def finish(self):
        if self._active:
            super().close_partial_movie_stream()
            self._active = False
            # Preserve Manim's normal sound, metadata and subtitle handling.
            self.partial_movie_files = [self.partial_movie_file_path]
        super().finish()


def _static_prefix(scene):
    """Only cache complete, stationary layers behind known Manim animations."""
    if (not scene.animations or scene.updaters or scene.meshes or scene.always_update_mobjects
            or scene.camera.has_updaters or any(obj.has_updaters for obj in scene.mobjects)):
        return ()
    moving = set()
    pending = list(scene.animations)
    while pending:
        animation = pending.pop()
        if isinstance(animation, AnimationGroup):
            pending.extend(animation.animations)
        elif isinstance(animation, (Transform, Create, MoveAlongPath, Write)):
            moving.update(animation.mobject.get_family())
        else:
            return ()
    if scene.camera in moving:
        return ()
    layers = []
    for obj in scene.mobjects:
        if (not isinstance(obj, OpenGLVMobject) or not obj.should_render
                or not moving.isdisjoint(obj.get_family())
                or any(part.depth_test for part in obj.get_family())):
            break
        layers.append(obj)
    return tuple(layers)


_STROKE = "quadratic_bezier_stroke"


def _pixel_stroke_program(context, size):
    """Work around drivers that return a constant UV per geometry-shader triangle."""
    def source(stage):
        return get_shader_code_from_file(SHADER_FOLDER / _STROKE / f"{stage}.glsl")

    # Preserve Manim's line joins and analytic curve coverage. Move just the
    # coordinate transform to the fragment stage, where pixel positions are exact.
    geometry = source("geom").replace("out vec2 uv_coords;", "flat out mat3 pixel_to_uv;")
    geometry = geometry.replace("uv_coords = (xy_to_uv * vec3(corners[i], 1.0)).xy;",
                                "pixel_to_uv = xy_to_uv;")
    fragment = source("frag").replace("in vec2 uv_coords;",
                                      "flat in mat3 pixel_to_uv; uniform vec2 resolution;")
    fragment = fragment.replace("void main() {", """
    void main() {
        vec2 shape = (bool(is_fixed_in_frame) && !bool(is_fixed_orientation))
            ? vec2(128.0 / 9.0, 8.0) : frame_shape;
        vec2 point = (gl_FragCoord.xy / resolution - 0.5) * shape;
        vec2 uv_coords = (pixel_to_uv * vec3(point, 1.0)).xy;
    """)
    program = context.program(vertex_shader=source("vert"), geometry_shader=geometry,
                              fragment_shader=fragment)
    program["resolution"].value = size
    return program


class MovieRenderer(OpenGLRenderer):
    """Use the probed context for every scene, including on dual-GPU laptops."""

    def __init__(self, context, compute=True, encoder="auto"):
        super().__init__()
        self.context = context
        self.compute = compute
        self.encoder = encoder
        self.converter = None
        self._background = None
        self._cache_key = None
        self._stroke_program = None
        self.pipeline = VectorPipeline(context)
        self.transform_frames = 0

    def init_scene(self, scene):
        # Manim normally creates a new GL 3.3 context here, even on 4.3 hardware.
        self.scene = scene
        self.partial_movie_files = []
        writer_type = _MovieWriter if hasattr(SceneFileWriter, "encode_and_write_frame") else SceneFileWriter
        mp4 = (write_to_movie() and config.movie_file_extension == ".mp4" and not config.transparent
               and config.format in (None, "mp4") and writer_type is _MovieWriter)
        if mp4 and config.disable_caching and not config.save_sections:
            writer_type = _ContinuousWriter
        self.file_writer = writer_type(self, type(scene).__name__)
        ctx = self.context
        try:
            self.frame_buffer_object = self.get_frame_buffer_object(ctx, 0)
            self.frame_buffer_object.use()
            ctx.enable(gl.BLEND)
            ctx.wireframe = config.enable_wireframe
            ctx.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE
            if not ctx.wireframe and not config.use_projection_stroke_shaders:
                self._check_strokes()
            self.pipeline.transforms_enabled = self._stroke_program is None and not ctx.wireframe
        except (gl.Error, KeyError, OSError) as exc:
            raise GraphicsUnavailable(str(exc)) from exc
        if self.compute and ctx.version_code >= 430 and mp4 and sys.byteorder == "little":
            try:
                self.converter = FrameConverter(ctx, self.frame_buffer_object.color_attachments[0])
            except (ValueError, gl.Error, RuntimeError) as exc:
                print(f"ChemPal using standard frame readback ({exc})", file=sys.stderr)
        if self.converter is not None:
            print("ChemPal GPU compute enabled for 4:2:0 frame conversion", flush=True)

    def _check_strokes(self):
        fbo = self.frame_buffer_object
        width, height = fbo.size
        self.refresh_perspective_uniforms(self.camera)
        line = Line(stroke_width=800 * config.frame_height / height)

        def visible():
            fbo.clear()
            super(MovieRenderer, self).render_mobject(line)
            return max(fbo.read(viewport=(width // 2, height // 2, 1, 1))) > 100

        if not visible():
            self._original_stroke = shader_program_cache.get(_STROKE)
            self._stroke_program = _pixel_stroke_program(self.context, fbo.size)
            shader_program_cache[_STROKE] = self._stroke_program
            if not visible():
                raise GraphicsUnavailable("OpenGL failed the bond drawing check")
        fbo.clear(*self.background_color)

    @handle_caching_play
    def play(self, scene, *animations, **kwargs):
        """Manim's headless play lifecycle with a retained GPU path after alignment."""
        self.animation_start_time = time.time()
        self.file_writer.begin_animation(not self.skip_animations)
        scene.compile_animation_data(*animations, **kwargs)
        scene.begin_animations()
        if scene.is_current_animation_frozen_frame():
            if not self.skip_animations:
                self.update_frame(scene)
                self.file_writer.write_frame(self, num_frames=int(config.frame_rate * scene.duration))
            self.animation_elapsed_time = scene.duration
        elif self.skip_animations or not self._play_transforms(scene):
            scene.play_internal()
        self.file_writer.end_animation(not self.skip_animations)
        self.time += scene.duration
        self.num_plays += 1

    def _play_transforms(self, scene):
        with ExitStack() as resources:
            try:
                batches = self.pipeline.compile(scene, resources)
            except gl.Error as exc:
                self.pipeline.transforms_enabled = False
                print(f"Using standard Manim transforms ({exc})", file=sys.stderr)
                return False
            if not batches:
                return False
            if hasattr(scene.camera, "background_color"):
                self.background_color = scene.camera.background_color
            self.refresh_perspective_uniforms(scene.camera)
            self.context.disable(gl.DEPTH_TEST)
            anim = scene.animations[0]
            scene.duration = scene.get_run_time(scene.animations)
            scene.time_progression = scene._get_animation_time_progression(scene.animations,
                                                                           scene.duration)
            try:
                for t in scene.time_progression:
                    scene.last_t = t
                    alpha = float(anim.get_sub_alpha(t / anim.run_time, 0, 1))
                    self.frame_buffer_object.clear(*self.background_color)
                    for mesh, uniforms in batches:
                        mesh.program["progress"].value = alpha
                        mesh.draw(uniforms, self.perspective_uniforms)
                    self.file_writer.write_frame(self)
                    self.transform_frames += 1
            finally:
                scene.time_progression.close()
            # Commit the original Manim objects once, including removers and
            # replacement transforms, before construct() resumes.
            for animation in scene.animations:
                animation.finish()
                animation.clean_up_from_scene(scene)
            scene.update_mobjects(0)
            self.animation_elapsed_time = time.time() - self.animation_start_time
            return True

    def update_frame(self, scene):
        if hasattr(scene.camera, "background_color"):
            self.background_color = scene.camera.background_color
        key = (self.num_plays, tuple(scene.mobjects), tuple(self.background_color))
        if key != self._cache_key:
            self._cache_key = key
            self._layers = _static_prefix(scene)
            self._ready = False
        super().update_frame(scene)

    def render_mobject(self, mobject):
        cached = self._layers and mobject in self._layers
        if not cached or not self._ready:
            if not self.pipeline.draw(mobject, self.perspective_uniforms):
                super().render_mobject(mobject)
        if not cached:
            return
        if mobject is self._layers[-1]:
            if self._ready:
                self.context.copy_framebuffer(self.frame_buffer_object, self._background)
            else:
                if self._background is None:
                    self._background = self.context.simple_framebuffer(self.frame_buffer_object.size,
                                                                       components=4)
                self.context.copy_framebuffer(self._background, self.frame_buffer_object)
                self._ready = True

    def release(self):
        self.pipeline.resources.close()
        if self._stroke_program is not None:
            if self._original_stroke is None:
                shader_program_cache.pop(_STROKE, None)
            else:
                shader_program_cache[_STROKE] = self._original_stroke
            self._stroke_program.release()
        # Scene errors can interrupt play() with the encoder still waiting.
        writer = getattr(self, "file_writer", None)
        thread = getattr(writer, "writer_thread", None)
        if thread is not None and thread.is_alive():
            writer.queue.put((-1, None))
            thread.join()
            writer.video_container.close()
        if self.converter is not None:
            self.converter.release()
        for fbo in (self._background, getattr(self, "frame_buffer_object", None)):
            if fbo is None:
                continue
            for attachment in (*fbo.color_attachments, fbo.depth_attachment):
                attachment.release()
            fbo.release()
