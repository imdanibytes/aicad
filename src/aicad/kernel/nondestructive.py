"""Every boolean aicad runs: `nd_common`, `nd_cut`, `nd_fuse`, `nd_split`, `nd_close`, `section_of`. Each leaves its arguments as they were
and either gives a finished result or raises `BooleanFailed`.

- Non-destructive (OCCT-082): OCCT's booleans store in their arguments' edges the pcurves they computed on the other
  argument's faces. A pattern's instances share one `TShape` within a build, and a feature's body before it is held by
  its cached step, so what one boolean adds every holder of the shape would have. So they run on copies of the
  arguments' topology, not in OCCT's own non-destructive mode, which can miss an intersection and report success (a
  bevel that takes nothing off a thread: OCCT-900).
- Checked: a boolean that did not finish says nothing about its arguments. Read as an empty result it is a false pass
  (no overlap, an open oil hole: #204), so no caller sees one: `BooleanFailed` fails the check or the feature it is
  raised in, by its own message. A caller that can go on without the result catches it and says what it means there.
- Believed only where it can be: OCCT loses the intersection of two rounds of one radius whose centre lines meet, and
  reports success (OCCT-1110: two bent rods through each other, read as apart). The points `equal_rounds.crossings`
  gives are each in or out of the result by what they are in; a result that has one wrong is made again with the tools
  moved by `NUDGE`, and one still wrong at every nudge is `BooleanFailed`.

Each returns the finished `Boolean` (`Shape`, `Modified`, `IsDeleted`). Nothing else in aicad makes a boolean
(`tests/architecture/test_booleans.py`)."""
from dataclasses import dataclass

from OCP.BOPAlgo import BOPAlgo_PaveFiller
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import (BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Defeaturing, BRepAlgoAPI_Fuse,
                               BRepAlgoAPI_Section, BRepAlgoAPI_Splitter)
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Trsf, gp_Vec
from OCP.TopAbs import TopAbs_COMPOUND
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS_Compound, TopoDS_Iterator

from aicad.errors import AicadError
from aicad.kernel.equal_rounds import clear_of, crossings, held
from aicad.kernel.faces import exact_volume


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


class _Copies:
    """`shapes`' topology copied (their geometry shared), all in one, so what they share their copies share too."""

    def __init__(self, shapes):
        whole, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(whole)
        for shape in shapes:
            free = shape.Free()
            builder.Add(whole, shape)
            shape.Free(free)  # `Add` marks what it is given as held by another shape
        self._copier = BRepBuilderAPI_Copy(whole, False, False)

    def of(self, shape):
        """The copy of `shape`, one of the shapes copied or a face or edge of one."""
        return self._copier.ModifiedShape(shape)

    def known(self, shape):
        """The copy of `shape`, None for a shape that is no part of those copied."""
        try:
            return self.of(shape)
        except Exception:  # Standard_NoSuchObject, whatever class the platform gives it (OCCT-064)
            return None

    def all_of(self, shapes) -> List_TopoDS_Shape:
        return _shapes(self.of(shape) for shape in shapes)


class _Shifted(_Copies):
    """The copies of a boolean's shapes with those of its tools moved by `shift`."""

    def __init__(self, copies: _Copies, tools: _Copies, shift: TopLoc_Location):
        self._all, self._tools, self._shift = copies, tools, shift

    def of(self, shape):
        copy = self._all.of(shape)
        return copy if self._tools.known(shape) is None else copy.Moved(self._shift)


class Boolean:
    """A finished boolean: its `Shape()`, and its history asked by the shapes the caller gave. OCCT ran on copies of
    them, so a face it left whole is in the result as its copy, which `Modified` gives. As in OCCT, a shape that was
    never in the boolean has no history: nothing made of it, and not deleted."""

    def __init__(self, op, copies: _Copies):
        self._op, self._copies = op, copies

    def Shape(self):
        return self._op.Shape()

    def taken(self, shape):
        """`shape` as the boolean took it: its copy, or of a compound of the shapes given, their copies. A boolean of
        that and the result knows the faces they share; of `shape` itself it finds coincident ones, less surely."""
        copy = self._copies.known(shape)
        if copy is None and shape.ShapeType() == TopAbs_COMPOUND:
            copy = TopoDS_Compound()
            BRep_Builder().MakeCompound(copy)
            children = TopoDS_Iterator(shape)
            while children.More():
                BRep_Builder().Add(copy, self.taken(children.Value()))
                children.Next()
        return shape if copy is None else copy

    def left_whole(self, shape) -> bool:
        """Whether the result holds `shape` as it was."""
        copy = self._copies.known(shape)
        return copy is not None and not self._op.IsDeleted(copy) and not self._op.Modified(copy).Size()

    def IsDeleted(self, shape) -> bool:
        copy = self._copies.known(shape)
        return copy is not None and self._op.IsDeleted(copy)

    def Modified(self, shape) -> List_TopoDS_Shape:
        copy = self._copies.known(shape)
        if copy is None:
            return _shapes(())
        return _shapes([copy]) if self.left_whole(shape) else self._op.Modified(copy)

    def Generated(self, shape) -> List_TopoDS_Shape:
        copy = self._copies.known(shape)
        return _shapes(()) if copy is None else self._op.Generated(copy)


@dataclass
class Intersection:
    """Two shapes' intersection already made, and the copies it was made on (`intersected`)."""

    filler: BOPAlgo_PaveFiller
    copies: _Copies


NUDGE = 1e-4  # mm: how far a boolean's tools are moved off the place OCCT loses their intersection at
NUDGES = ((0.6, 0.48, 0.64), (-0.48, 0.64, 0.6), (0.64, -0.6, 0.48),  # unit directions, along no usual axis
          (-0.6, -0.48, -0.64), (0.48, -0.64, -0.6), (-0.64, 0.6, -0.48))
# what a boolean's result holds, by whether its arguments and its tools hold it
HOLDS = {BRepAlgoAPI_Common: lambda a, b: a and b, BRepAlgoAPI_Cut: lambda a, b: a and not b,
         BRepAlgoAPI_Fuse: lambda a, b: a or b, BRepAlgoAPI_Splitter: lambda a, b: a}


def _run(kind, what: str, arguments, tools, pave: Intersection | None = None, **how) -> Boolean:
    """The boolean `kind` of `arguments` and `tools` (shapes), finished and believed (the module docstring). `pave`
    (`intersected`) is the two's intersection, already made."""
    copies = pave.copies if pave is not None else None
    made = _made(kind, what, arguments, tools, copies, pave, **how)
    points = crossings(arguments, tools)
    if not points:
        return made
    want = [HOLDS[kind](a, b) for a, b in zip(held(arguments, points), held(tools, points))]

    def believed(result) -> bool:
        return not any(w != g and clear_of((*arguments, *tools), p)
                       for p, w, g in zip(points, want, held((result.Shape(),), points)))

    if believed(made):
        return made
    for way in NUDGES:
        shift = gp_Trsf()
        shift.SetTranslation(gp_Vec(*(NUDGE * c for c in way)))
        copies = _Shifted(_Copies((*arguments, *tools)), _Copies(tools), TopLoc_Location(shift))
        made = _made(kind, what, arguments, tools, copies, **how)
        if believed(made):
            return made
    raise BooleanFailed(what)


def _made(kind, what: str, arguments, tools, copies: _Copies | None = None, pave: Intersection | None = None,
          fuzzy: float | None = None, parallel: bool = False) -> Boolean:
    """The boolean `kind` as OCCT gives it, run on `copies` of its shapes, made here where None."""
    try:
        copies = _Copies((*arguments, *tools)) if copies is None else copies
        op = kind() if pave is None else kind(pave.filler)
        op.SetArguments(copies.all_of(arguments))
        op.SetTools(copies.all_of(tools))
        if fuzzy is not None:
            op.SetFuzzyValue(fuzzy)
        op.SetRunParallel(parallel)
        op.Build()
    except Exception as err:  # OCCT's own exceptions, whatever class the platform gives them (OCCT-064)
        raise BooleanFailed(what) from err
    return Boolean(_finished(op, what), copies)


def _finished(op, what: str):
    if not op.IsDone():
        raise BooleanFailed(what)
    return op


def intersected(a, b) -> Intersection | None:
    """The intersection of `a` and `b`, for several booleans of the two to share (`pave=`): each would redo it (1.5s
    of a gear ring's cut) for the same result, bit for bit. None when it fails: each then intersects on its own."""
    copies, filler = _Copies((a, b)), BOPAlgo_PaveFiller()
    filler.SetArguments(copies.all_of((a, b)))
    filler.Perform()
    return None if filler.HasErrors() else Intersection(filler, copies)


def nd_common(a, *tools, **how) -> Boolean:
    """What `a` shares with `tools`."""
    return _run(BRepAlgoAPI_Common, "find what two shapes share", (a,), tools, **how)


def nd_cut(a, *tools, **how) -> Boolean:
    """`a` less every one of `tools`."""
    return _run(BRepAlgoAPI_Cut, "cut one shape by another", (a,), tools, **how)


def nd_fuse(a, *tools, **how) -> Boolean:
    """`a` joined with every one of `tools`."""
    return _run(BRepAlgoAPI_Fuse, "join two shapes", (a,), tools, **how)


def nd_close(shape, faces) -> tuple:
    """`(closed, left)`: `shape` without the hollows `faces` are the walls of, the faces round each closing over it, and
    those of `faces` it still has (OpenCascade closes no hollow it finds no one way to: one through an edge)."""
    copies, op = _Copies((shape,)), BRepAlgoAPI_Defeaturing()
    op.SetShape(copies.known(shape))
    for face in faces:
        op.AddFaceToRemove(copies.known(face))
    try:
        op.Build()
    except Exception as err:  # as `_run`'s
        raise BooleanFailed("close a shape's hollows") from err
    closed = Boolean(_finished(op, "close a shape's hollows"), copies)
    return closed.Shape(), [f for f in faces if not closed.IsDeleted(f)]


def nd_split(a, *tools, **how) -> Boolean:
    """`a` in the pieces the faces or solids `tools` split it into."""
    return _run(BRepAlgoAPI_Splitter, "split a shape", (a,), tools, **how)


def nd_filled(shape, faces) -> Boolean:
    """`shape` without `faces` (a round's, a hole's): those beside them carried on till they meet."""
    copies, op = _Copies((shape,)), BRepAlgoAPI_Defeaturing()
    op.SetShape(copies.of(shape))
    for face in faces:
        op.AddFaceToRemove(copies.of(face))
    op.SetToFillHistory(True)
    op.Build()
    return Boolean(_finished(op, "take faces off a shape"), copies)


def section_of(own, plane) -> BRepAlgoAPI_Section:
    """The edges the `gp_Pln` `plane` crosses `own` in, with their curves on its faces, to split those faces along:
    `own` is the caller's own copy, as its edges are fitted to the section's ends."""
    what = "cut a plane through a shape"
    try:
        op = BRepAlgoAPI_Section(own, plane, False)
        op.Approximation(True)
        op.ComputePCurveOn1(True)
        op.Build()
    except Exception as err:  # as `_run`'s
        raise BooleanFailed(what) from err
    return _finished(op, what)


def nd_each(kind: str, shapes, other) -> Boolean:
    """`"cut"`: each of `shapes` less `other`; `"common"`: what each shares with it; in one boolean, whose history
    (`Modified`, `IsDeleted`) gives each one's own pieces."""
    op = {"cut": BRepAlgoAPI_Cut, "common": BRepAlgoAPI_Common}[kind]
    return _run(op, "compare several shapes with one", shapes, (other,))


def shared_volume(a, b) -> float:
    """The volume (mm³) `a` and `b` share, exact on freeform faces."""
    return max(exact_volume(nd_common(a, b).Shape()), 0.0)
