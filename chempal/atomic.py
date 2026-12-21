"""Phase-colored angular orbital surfaces and qualitative orbital overlap."""
import numpy as np
from manim import DOWN, FadeIn, LEFT, Line, ManimColor, Polygon, RIGHT, Text, VGroup
from manim.mobject.opengl.opengl_vectorized_mobject import OpenGLVMobject

from .drawing import DEFAULT
from .spatial import rotation

# Real angular factors evaluated on the unit sphere. Radial dependence is omitted.
ANGULAR = {
    "s": lambda x, y, z: np.ones_like(x),
    "px": lambda x, y, z: x,
    "py": lambda x, y, z: y,
    "pz": lambda x, y, z: z,
    "dxy": lambda x, y, z: x * y,
    "dxz": lambda x, y, z: x * z,
    "dyz": lambda x, y, z: y * z,
    "dz2": lambda x, y, z: 3 * z**2 - 1,
    "dx2-y2": lambda x, y, z: x**2 - y**2,
    "fz3": lambda x, y, z: z * (5 * z**2 - 3),
    "fxz2": lambda x, y, z: x * (5 * z**2 - 1),
    "fyz2": lambda x, y, z: y * (5 * z**2 - 1),
    "fxyz": lambda x, y, z: x * y * z,
    "fz(x2-y2)": lambda x, y, z: z * (x**2 - y**2),
    "fx(x2-3y2)": lambda x, y, z: x * (x**2 - 3 * y**2),
    "fy(3x2-y2)": lambda x, y, z: y * (3 * x**2 - y**2),
}


class _OrbitalMesh(OpenGLVMobject):
    """Batch depth-sorted quads into one Manim fill instead of thousands of polygons."""

    def __init__(self, faces, colors, opacity):
        super().__init__(fill_color="#FFFFFF", fill_opacity=opacity, stroke_width=0)
        # Store four straight quadratic segments per face so standard Manim
        # transforms still operate on complete curves. Only draw the interiors.
        ends = np.roll(faces, -1, axis=1)
        points = np.stack((faces, (faces + ends) / 2, ends), axis=2)
        self.set_points(points.reshape(-1, 3))
        self.face_colors = colors
        offsets = 12 * np.arange(len(faces), dtype=np.int32)[:, None]
        self.indices = (offsets + np.array([0, 3, 6, 0, 6, 9], dtype=np.int32)).ravel()

    def get_triangulation(self, normal_vector=None):
        if hasattr(self, "indices") and len(self.points) == len(self.indices) * 2:
            return self.indices
        return super().get_triangulation(normal_vector)

    def get_fill_shader_data(self):
        data = super().get_fill_shader_data()
        if hasattr(self, "face_colors") and len(data) == 12 * len(self.face_colors):
            # Keep the phase colors separate from Manim's animated opacity.
            data["color"].reshape(-1, 12, 4)[:, :, :3] = self.face_colors[:, None, :]
        return data


class AtomicOrbital(VGroup):
    """Orthographic rendering of a real angular orbital, shaded by phase and depth."""

    def __init__(self, orbital="pz", *, radius=1.18, phase=1, view=None,
                 resolution=18, opacity=1, theme=DEFAULT):
        super().__init__()
        key = orbital.strip().lower().replace("_", "").replace("²", "2").replace("³", "3")
        key = key.lstrip("0123456789").replace("−", "-")
        if key not in ANGULAR:
            raise ValueError(f"Choose an orbital from {tuple(ANGULAR)}")
        if (not np.isfinite(radius) or radius <= 0 or phase not in (-1, 1) or
                not isinstance(resolution, int) or not 8 <= resolution <= 64 or not 0 < opacity <= 1):
            raise ValueError("Use a positive radius, phase ±1, opacity in (0, 1] and resolution 8–64")
        if view is None:
            view = rotation((1, 0, 0), -57) @ rotation((0, 0, 1), -17)
        view = np.asarray(view, dtype=float)
        if view.shape != (3, 3) or not np.allclose(view @ view.T, np.eye(3)):
            raise ValueError("Supply an orthogonal 3 by 3 view matrix")
        latitude = np.linspace(0, np.pi, resolution + 1)
        longitude = np.linspace(0, 2 * np.pi, 2 * resolution + 1)
        t, p = np.meshgrid(latitude, longitude, indexing="ij")
        sphere = np.stack((np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)), axis=-1)
        angular = ANGULAR[key](*np.moveaxis(sphere, -1, 0))
        vertices = (sphere @ view.T) * (radius * abs(angular) / np.max(abs(angular)))[..., None]
        bright = np.array([ManimColor(c).to_rgb() for c in (theme.accent, "#B398F8")])
        shade = ManimColor("#182640").to_rgb()
        light = np.array([-0.35, 0.55, 0.76])
        # The sampling order gives outward normals. Reject the back of each lobe.
        i, j = np.indices((resolution, 2 * resolution)).reshape(2, -1, 1)
        corners = (i + [0, 1, 1, 0], j + [0, 0, 1, 1])
        faces = vertices[corners]
        normals = np.cross(faces[:, 2] - faces[:, 0], faces[:, 3] - faces[:, 1])
        sizes = np.linalg.norm(normals, axis=1)
        visible = np.flatnonzero((sizes >= 1e-9) & (normals[:, 2] > 0))
        depth = faces[visible, :, 2].mean(axis=1)
        order = visible[np.argsort(depth, kind="stable")]
        faces = faces[order]
        faces[:, :, 2] = 0
        sign = phase * angular[corners].sum(axis=1)[order]
        tint = 0.36 + 0.62 * np.maximum(0, (normals[order] / sizes[order, None]) @ light)
        colors = shade + tint[:, None] * (bright[(sign < 0).astype(int)] - shade)
        self.orbital = key
        if isinstance(self, OpenGLVMobject):
            self.add(_OrbitalMesh(faces, colors, opacity))
        else:
            self.add(*(Polygon(*face, color=ManimColor(rgb), stroke_width=0.41,
                               stroke_opacity=opacity, fill_opacity=opacity)
                       for face, rgb in zip(faces, colors)))

    def draw(self):
        return FadeIn(self)


class OrbitalOverlap(VGroup):
    """In-phase or out-of-phase p-orbital alignment for σ or π overlap."""

    def __init__(self, kind="sigma", *, antibonding=False, spacing=1.65, theme=DEFAULT):
        super().__init__()
        if kind not in ("sigma", "pi") or not np.isfinite(spacing) or spacing <= 0:
            raise ValueError("Choose sigma or pi and positive spacing")
        direction = "px" if kind == "sigma" else "py"
        # Facing px lobes have opposite phases before one orbital is phase-flipped.
        right_phase = (-1 if kind == "sigma" else 1) * (-1 if antibonding else 1)
        radius = spacing * (1.14 if kind == "pi" else 0.62)
        phase = dict(view=np.eye(3), opacity=0.68, theme=theme, radius=radius)
        left = AtomicOrbital(direction, **phase).shift(LEFT * spacing / 2)
        right = AtomicOrbital(direction, phase=right_phase, **phase).shift(RIGHT * spacing / 2)
        axis = Line(LEFT * (spacing / 2 + 0.28), RIGHT * (spacing / 2 + 0.28),
                    color=theme.bond, stroke_width=1.4, stroke_opacity=0.45)
        symbol = "σ" if kind == "sigma" else "π"
        title = Text(symbol + ("*  Out of phase" if antibonding else "  In phase"),
                     font=theme.font, font_size=25, color=theme.ink)
        self.add(axis, left, right)
        self.add(title.next_to(self, DOWN, buff=0.25))

    def draw(self):
        return FadeIn(self)
