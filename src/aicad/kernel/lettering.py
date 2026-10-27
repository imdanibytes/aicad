"""Lettering (the drill housing, 2026-10-27; the tire's open gap): `Extrude(Sketch.text(...), ...)`.

A text sketch is one face per glyph (OCCT's font builder through build123d's `Text`, in DejaVu from matplotlib's
fonts, so a build reads the same on every machine), laid in the sketch frame's (u, v) plane, centred on its origin and
reading along +u. Each glyph is swept as its own prism and the prisms join the body (or leave it) in one boolean.
Tags: every glyph's sketch face `start`, its far face `end`, every other face `side` (a glyph's edges have no keys).

A glyph cannot be tapered (drafted letters for a mould): OCCT's draft sweep (`BRepOffsetAPI_MakeDraft`) raises
`Standard_OutOfRange` on some font outlines (DejaVu's "C") and its 2D offset fails on others ("S", "D"), OCCT-200; a
letter's sides stand square to the face, and a moulding's draft lint reads them so."""
import importlib.util
import os
from collections.abc import Hashable
from functools import lru_cache

from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.gp import gp_Ax3, gp_Trsf, gp_Vec
from OCP.TopoDS import TopoDS

from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.frames import Frame
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable

FONT_FILES = {"sans-bold": "DejaVuSans-Bold.ttf", "sans": "DejaVuSans.ttf", "serif": "DejaVuSerif.ttf",
              "mono": "DejaVuSansMono.ttf"}


def font_path(font: str) -> str:
    """The .ttf file of a `Sketch.text` font: matplotlib's copy of DejaVu (a dependency of sectionproperties)."""
    spec = importlib.util.find_spec("matplotlib")
    if spec is None or not spec.submodule_search_locations:
        raise KernelOpError("lettering", "lettering needs matplotlib's fonts (DejaVu), and matplotlib is not installed")
    path = os.path.join(list(spec.submodule_search_locations)[0], "mpl-data", "fonts", "ttf", FONT_FILES[font])
    if not os.path.exists(path):
        raise KernelOpError("lettering", f"lettering's font {path} is missing")
    return path


@lru_cache(maxsize=64)
def _glyphs_xy(text: str, size: float, font: str) -> tuple:
    """The glyph faces of `text` in the XY plane, centred on the origin, reading along +x."""
    from build123d import (
        Align,
        Text,
    )

    made = Text(text, size, font_path=font_path(font), align=(Align.CENTER, Align.CENTER))
    return tuple(f.wrapped for f in made.faces())


def glyph_faces(text: str, size: float, font: str, frame: Frame) -> list:
    """The glyph faces of `text` laid in `frame`'s (u, v) plane, centred on its origin, reading along +u."""
    trsf = gp_Trsf()
    trsf.SetTransformation(frame.ax3(), gp_Ax3())
    return [TopoDS.Face(BRepBuilderAPI_Transform(f, trsf, True).Shape()) for f in _glyphs_xy(text, size, font)]


def glyph_prism(feature: Hashable, face, frame: Frame, length: float, taper: float, direction: int,
                index: int | None, head: str) -> TaggedShape:
    """One glyph swept `length` along `direction`·n, tagged start / end / side (the module's docstring); a `taper` is
    refused (OCCT-200)."""
    n = tuple(direction * c for c in frame.n)
    start, end, side = (Tag(feature, r, index=index) for r in ("start", "end", "side"))
    if not taper:
        op = BRepPrimAPI_MakePrism(face, gp_Vec(*(length * c for c in n)))
        op.Build()
        shape = op.Shape()
        first, last = FaceKey(TopoDS.Face(op.FirstShape())), FaceKey(TopoDS.Face(op.LastShape()))
        table = {FaceKey(f): frozenset({start if FaceKey(f) == first else end if FaceKey(f) == last else side})
                 for f in faces_of(shape)}
        return TaggedShape(shape, TagTable(table))
    raise KernelOpError(feature, head).explained(
        head, "lettering cannot be tapered: OCCT's draft sweep and 2D offset fail on font outlines (OCCT-200)")
