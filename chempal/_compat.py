"""Small differences between Manim's Cairo and OpenGL mobjects."""
from manim import ORIGIN, VMobject, config
from manim.constants import RendererType
from manim.mobject.opengl.opengl_vectorized_mobject import OpenGLVMobject


def curve(**style):
    # Bare VMobject, unlike Line and VGroup, doesn't switch bases with the renderer.
    cls = OpenGLVMobject if config.renderer == RendererType.OPENGL else VMobject
    return cls(**style)


def layer(obj, index):
    if isinstance(obj, OpenGLVMobject):
        # OpenGL draws in family order. Keep depth for sorting overlapping groups.
        obj.z_index = index
    else:
        obj.set_z_index(index)
    return obj


def order_layers(group):
    if isinstance(group, OpenGLVMobject):
        group.sort(submob_func=lambda obj: getattr(obj, "z_index", 0))
        group.assemble_family()


def place(obj, transform):
    if isinstance(obj, OpenGLVMobject):
        return obj.apply_points_function(transform, about_point=ORIGIN)
    return obj.apply_points_function_about_point(transform, about_point=ORIGIN)
