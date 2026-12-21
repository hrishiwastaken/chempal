"""Retained vertex buffers for Manim's quadratic Bezier renderer."""
from contextlib import ExitStack

import moderngl as gl
import numpy as np
from manim import FadeIn, FadeOut, Scene, Transform, config
from manim.animation.transform import _MethodAnimation
from manim.mobject.opengl.opengl_vectorized_mobject import OpenGLVMobject
from manim.renderer.shader import SHADER_FOLDER, Shader, get_shader_code_from_file
from manim.utils.paths import straight_path


FILL = "quadratic_bezier_fill"
STROKE = "quadratic_bezier_stroke"


def _layout(array):
    # ModernGL can skip inactive attributes while retaining their byte offsets.
    # This avoids Manim's per-draw filtered copy of the entire structured array.
    return " ".join(f"{array.dtype[name].itemsize // 4}f" for name in array.dtype.names)


def _uniforms(program, values):
    for name, value in values.items():
        if name in program:
            program[name].value = value


def _same_uniforms(left, right):
    return left.keys() == right.keys() and all(
        np.array_equal(value, right[name]) for name, value in left.items()
    )


class _Mesh:
    """A VAO and its storage. Dynamic draws reuse the same allocations."""

    def __init__(self, context, program, data, indexed, resources, target=None):
        self.program = program
        self.buffer = context.buffer(reserve=data.nbytes, dynamic=True)
        resources.callback(self.buffer.release)
        self.indices = None
        if indexed:
            self.indices = context.buffer(reserve=4, dynamic=True)
            resources.callback(self.indices.release)
        layout = _layout(data)
        names = data.dtype.names
        bindings = [(self.buffer, layout, *names)]
        if target is not None:
            inputs = [name if name == "vert_index" else "start_" + name for name in names]
            bindings = [(self.buffer, layout, *inputs)]
            end = self.buffer
            if target is not data:
                end = context.buffer(target)
                resources.callback(end.release)
            bindings.append((end, layout, *("end_" + name for name in names)))
        self.vao = context.vertex_array(program, bindings, index_buffer=self.indices,
                                        skip_errors=True)
        resources.callback(self.vao.release)

    @staticmethod
    def _upload(buffer, data):
        if data.nbytes > buffer.size:
            buffer.orphan(max(data.nbytes, buffer.size * 2))
        buffer.write(data)

    def upload(self, data, indices):
        self._upload(self.buffer, data)
        self.count = len(data)
        if indices is not None:
            self._upload(self.indices, np.ascontiguousarray(indices, dtype=np.int32))
            self.count = len(indices)

    def draw(self, uniforms, camera):
        _uniforms(self.program, uniforms)
        _uniforms(self.program, camera)
        self.vao.render(mode=gl.TRIANGLES, vertices=self.count)


class VectorPipeline:
    """Draw Manim's vector data directly, preserving its stroke and fill shaders."""

    def __init__(self, context):
        self.context = context
        self.resources = ExitStack()
        self.streams = {}
        self.programs = {}
        self.transforms_enabled = True

    def accepts(self, obj):
        return (isinstance(obj, OpenGLVMobject) and obj.render_primitive == gl.TRIANGLES
                and not config.use_projection_stroke_shaders
                and not config.use_projection_fill_shaders)

    def draw(self, obj, camera):
        if not self.accepts(obj):
            return False
        wrappers = obj.get_shader_wrapper_list()
        if any(str(w.shader_folder) not in (FILL, STROKE) or w.texture_paths
               for w in wrappers):
            return False
        for wrapper in wrappers:
            data, indices = wrapper.vert_data, wrapper.vert_indices
            if not len(data) or (indices is not None and not len(indices)):
                continue
            key = (wrapper.shader_folder, indices is not None, data.dtype)
            if key not in self.streams:
                program = Shader(self.context, name=str(wrapper.shader_folder)).shader_program
                self.streams[key] = _Mesh(self.context, program, data, indices is not None,
                                          self.resources)
            mesh = self.streams[key]
            if wrapper.depth_test:
                self.context.enable(gl.DEPTH_TEST)
            else:
                self.context.disable(gl.DEPTH_TEST)
            mesh.upload(data, indices)
            mesh.draw(wrapper.uniforms, camera)
        return True

    def _morph_program(self, folder):
        if folder not in self.programs:
            # Feed the original Manim shader interpolated attributes. Its
            # projection, antialiasing, joints and lighting remain unchanged.
            def source(stage):
                return get_shader_code_from_file(SHADER_FOLDER / folder / f"{stage}.glsl")

            vertex = source("vert").replace("void main()", "void manim_vertex()")
            fields = dict(point="vec3", unit_normal="vec3", color="vec4")
            if folder == STROKE:
                fields.update(prev_point="vec3", next_point="vec3", stroke_width="float")
            # The original shader inputs are read-only. Bind the two buffers
            # under distinct names and keep local variables for Manim's code.
            for name, kind in fields.items():
                declaration = f"in {kind} {name};"
                if declaration not in vertex:
                    raise gl.Error("Incompatible Manim vertex layout")
                vertex = vertex.replace(declaration, f"in {kind} start_{name};\n"
                                        f"in {kind} end_{name};\n{kind} {name};")
            body = [f"{name} = mix(start_{name}, end_{name}, progress);" for name in fields]
            vertex += "\nuniform float progress;\nvoid main(){\n" + "\n".join(body)
            vertex += "\n    manim_vertex();\n}\n"
            program = self.context.program(vertex_shader=vertex, geometry_shader=source("geom"),
                                           fragment_shader=source("frag"))
            self.resources.callback(program.release)
            self.programs[folder] = program
        return self.programs[folder]

    def compile(self, scene, resources):
        """Prepare straight-path transforms with identical endpoint topology."""
        if (not self.transforms_enabled or not scene.animations or scene.updaters
                or scene.always_update_mobjects or scene.meshes or scene.camera.has_updaters
                or scene.stop_condition or scene.skip_animation_preview
                or type(scene).update_to_time is not Scene.update_to_time
                or type(scene).update_mobjects is not Scene.update_mobjects
                or type(scene).update_self is not Scene.update_self
                or type(scene).play_internal is not Scene.play_internal
                or any(not self.accepts(m) or m.has_updaters for m in scene.mobjects)):
            return None
        first = scene.animations[0]
        endpoints = {}
        for anim in scene.animations:
            if (type(anim) not in (FadeIn, FadeOut, Transform, _MethodAnimation)
                    or anim.lag_ratio or anim.path_func is not straight_path()
                    or anim.run_time != first.run_time or anim.rate_func is not first.rate_func
                    or anim.reverse_rate_function != first.reverse_rate_function
                    or anim.mobject is scene.camera or anim.target_copy.has_updaters):
                return None
            for obj, start, end in anim.get_all_families_zipped():
                if obj in endpoints or not isinstance(obj, OpenGLVMobject):
                    return None
                endpoints[obj] = (start, end)

        # Only merge neighboring draws with matching state, preserving painter order.
        draws = []
        for root in scene.mobjects:
            if not root.should_render:
                continue
            groups = [[], [], []]  # strokes behind fills, fills, foreground strokes
            for part in root.family_members_with_points():
                a, b = endpoints.get(part, (part, part))
                if (part.depth_test or part.locked_data_keys or part.has_updaters
                        or len(a.points) != len(b.points)
                        or a.fill_shader_folder != FILL or a.stroke_shader_folder != STROKE
                        or (a is not b and not _same_uniforms(a.uniforms, b.uniforms))):
                    return None
                if a.has_fill() or b.has_fill():
                    indices = a.get_triangulation()
                    if a is not b and not np.array_equal(indices, b.get_triangulation()):
                        # Translating a glyph may change ear clipping tie breaks,
                        # but the source triangles remain valid for every frame.
                        delta = b.points - a.points
                        if not np.allclose(delta, delta[0], rtol=0, atol=1e-9):
                            return None
                    groups[1].append((a, b, indices))
                if a.has_stroke() or b.has_stroke():
                    groups[0 if a.draw_stroke_behind_fill else 2].append((a, b, None))
            for group, folder in zip(groups, (STROKE, FILL, STROKE)):
                if not group:
                    continue
                obj = group[0][0]
                uniforms = obj.get_fill_uniforms() if folder == FILL else obj.get_stroke_uniforms()
                if draws and draws[-1][0] == folder and _same_uniforms(draws[-1][1], uniforms):
                    draws[-1][2].extend(group)
                else:
                    draws.append((folder, uniforms, group))
        batches = []
        for folder, uniforms, group in draws:
            mesh = self._batch(group, folder, resources)
            if mesh:
                batches.append((mesh, uniforms))
        return batches or None

    def _batch(self, group, folder, resources):
        fill = folder == FILL
        start, end, indices = [], [], []
        offset = 0
        for a, b, triangles in group:
            if fill:
                start.append(a.get_fill_shader_data())
                end.append(b.get_fill_shader_data())
                indices.append(triangles + offset)
            else:
                start.append(a.get_stroke_shader_data())
                end.append(b.get_stroke_shader_data())
            offset += len(a.points)
        indices = np.concatenate(indices) if fill else None
        if fill and not len(indices):
            return None
        program = self._morph_program(folder)
        data = np.concatenate(start)
        target = data if all(a is b for a, b, _ in group) else np.concatenate(end)
        mesh = _Mesh(self.context, program, data, fill, resources, target)
        mesh.upload(data, indices)
        return mesh
