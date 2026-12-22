"""Every boolean aicad runs: `nd_common`, `nd_cut`, `nd_fuse`, `nd_split`, `nd_section`. Each leaves its arguments as they were
and either gives a finished result or raises `BooleanFailed`.

- Non-destructive (OCCT-082): by default OCCT's booleans store in their arguments' edges the pcurves they computed on
  the other argument's faces. A pattern's instances share one `TShape` within a build, and a feature's body before it
  is held by its cached step, so what one boolean adds every holder of the shape would have.
- Checked: a boolean that did not finish says nothing about its arguments. Read as an empty result it is a false pass
  (no overlap, an open oil hole: #204), so no caller sees one: `BooleanFailed` fails the check or the feature it is
  raised in, by its own message. A caller that can go on without the result catches it and says what it means there.

Each returns the finished builder (`Shape`, `Modified`, `IsDeleted`). Nothing else in aicad makes a boolean
(`tests/architecture/test_booleans.py`)."""
from OCP.BOPAlgo import BOPAlgo_PaveFiller
from OCP.BRepAlgoAPI import (BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse, BRepAlgoAPI_Section,
                               BRepAlgoAPI_Splitter)
from OCP.collections import List_TopoDS_Shape

from aicad.errors import AicadError
from aicad.kernel.faces import volume_props


class BooleanFailed(AicadError):
    """OpenCascade did not finish a boolean, so nothing can be read from it."""

    code = "feature-failed"

    def __init__(self, what: str):
        super().__init__(f"OpenCascade could not {what}, so nothing can be said about the result", code=self.code)


def _shapes(shapes) -> List_TopoDS_Shape:
    out = List_TopoDS_Shape()
    for shape in shapes:
        out.Append(shape)
    return out


def _run(kind, what: str, arguments, tools, pave=None, fuzzy: float | None = None, parallel: bool = False):
    """The boolean `kind` of `arguments` and `tools` (shapes), finished. `pave` (`intersected`) is the two's
    intersection, already made."""
    def made():
        op = kind() if pave is None else kind(pave)
        op.SetArguments(_shapes(arguments))
        op.SetTools(_shapes(tools))
        if fuzzy is not None:
            op.SetFuzzyValue(fuzzy)
        op.SetRunParallel(parallel)
        return op

    return _finished(made, what)


def _finished(made, what: str):
    """The boolean `made()` sets up, run non-destructive to its end."""
    try:
        op = made()
        op.SetNonDestructive(True)
        op.Build()
    except Exception as err:  # OCCT's own exceptions, whatever class the platform gives them (OCCT-064)
        raise BooleanFailed(what) from err
    if not op.IsDone():
        raise BooleanFailed(what)
    return op


def intersected(a, b):
    """The intersection of `a` and `b`, for several booleans of the two to share (`pave=`): each would redo it (1.5s
    of a gear ring's cut) for the same result, bit for bit. None when it fails: each then intersects on its own."""
    pave = BOPAlgo_PaveFiller()
    pave.SetArguments(_shapes((a, b)))
    pave.SetNonDestructive(True)
    pave.Perform()
    return None if pave.HasErrors() else pave


def nd_common(a, *tools, **how) -> BRepAlgoAPI_Common:
    """What `a` shares with `tools`."""
    return _run(BRepAlgoAPI_Common, "find what two shapes share", (a,), tools, **how)


def nd_cut(a, *tools, **how) -> BRepAlgoAPI_Cut:
    """`a` less every one of `tools`."""
    return _run(BRepAlgoAPI_Cut, "cut one shape by another", (a,), tools, **how)


def nd_fuse(a, *tools, **how) -> BRepAlgoAPI_Fuse:
    """`a` joined with every one of `tools`."""
    return _run(BRepAlgoAPI_Fuse, "join two shapes", (a,), tools, **how)


def nd_split(a, *tools, **how) -> BRepAlgoAPI_Splitter:
    """`a` in the pieces the faces or solids `tools` split it into."""
    return _run(BRepAlgoAPI_Splitter, "split a shape", (a,), tools, **how)


def nd_section(a, plane) -> BRepAlgoAPI_Section:
    """The edges the `gp_Pln` `plane` crosses `a` in, with their curves on `a`'s faces."""
    def made():
        op = BRepAlgoAPI_Section(a, plane, False)
        op.Approximation(True)
        op.ComputePCurveOn1(True)
        return op

    return _finished(made, "cut a plane through a shape")


def nd_each(kind: str, shapes, other):
    """`"cut"`: each of `shapes` less `other`; `"common"`: what each shares with it; in one boolean, whose history
    (`Modified`, `IsDeleted`) gives each one's own pieces."""
    op = {"cut": BRepAlgoAPI_Cut, "common": BRepAlgoAPI_Common}[kind]
    return _run(op, "compare several shapes with one", shapes, (other,))


def shared_volume(a, b) -> float:
    """The volume (mm³) `a` and `b` share, exact on freeform faces."""
    return max(volume_props(nd_common(a, b).Shape()).Mass(), 0.0)
