"""Public scene-authoring API."""

from .camera import Camera2D, DepthBuffer, PerspectiveCamera, Point3D, ProjectedPoint
from .colors import RGB, RGBA, Color, ColorInput, Gradient
from .frame import Frame, FrameEffect, GlyphSize, Ink, Layer
from .layout import Layout, Point
from .randomness import RandomKey, RandomSource
from .runtime import (
    Context,
    DrawingOptionsChanged,
    GridResized,
    InputEnabled,
    Key,
    Loaded,
    Message,
    Pointer,
    PointerButton,
    Scene,
    SceneEvent,
    Tick,
    Transition,
    ViewportResized,
)
from .sprites import Sprite
from .text import TextStyle, styled_text
from .timeline import Keyframe, Timeline
from .tone import GlyphCycle, paint_intensity

__all__ = [
    "Camera2D",
    "DepthBuffer",
    "PerspectiveCamera",
    "Point3D",
    "ProjectedPoint",
    "Point",
    "Sprite",
    "Keyframe",
    "Timeline",
    "RGB",
    "RGBA",
    "Color",
    "ColorInput",
    "Gradient",
    "RandomKey",
    "RandomSource",
    "GlyphSize",
    "Layout",
    "TextStyle",
    "styled_text",
    "FrameEffect",
    "GlyphCycle",
    "paint_intensity",
    "ViewportResized",
    "SceneEvent",
    "PointerButton",
    "GridResized",
    "Context",
    "DrawingOptionsChanged",
    "Frame",
    "Ink",
    "InputEnabled",
    "Key",
    "Layer",
    "Loaded",
    "Message",
    "Pointer",
    "Scene",
    "Tick",
    "Transition",
]
