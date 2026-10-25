"""Booleans that leave their arguments as they were (OCCT-082, M6c Task 3b).

OCCT's booleans run destructive by default: they store in their arguments' edges the pcurves they computed on the
other argument's faces. A boolean that only reads two built bodies (a check's overlap, a measure, a lint, a meeting,
an export's overlap) must not change them: within a build the instances of a pattern share one `TShape`, so what
one check adds every instance would hold. `nd_common`, `nd_cut` and `nd_fuse` run the op with
`SetNonDestructive(True)` and return it built, as `BRepAlgoAPI_Common(a, b)` and the like would (`IsDone`, `Shape`,
`Modified` read the same). Feature application (`kernel/ops.py`, `helix`, `sweeps`) builds new shapes from shapes it
owns and keeps OCCT's default."""
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.collections import List_TopoDS_Shape


def non_destructive(op, arguments, tools, fuzzy: float | None = None):
    """`op` (an unbuilt `BRepAlgoAPI_BooleanOperation`) on `arguments` and `tools` (shapes), non-destructive, with
    `fuzzy` as its fuzzy value when given, built."""
    a, t = List_TopoDS_Shape(), List_TopoDS_Shape()
    for shape in arguments:
        a.Append(shape)
    for shape in tools:
        t.Append(shape)
    op.SetArguments(a)
    op.SetTools(t)
    if fuzzy is not None:
        op.SetFuzzyValue(fuzzy)
    op.SetNonDestructive(True)
    op.Build()
    return op


def nd_common(a, b) -> BRepAlgoAPI_Common:
    """`BRepAlgoAPI_Common(a, b)`, leaving `a` and `b` as they were."""
    return non_destructive(BRepAlgoAPI_Common(), (a,), (b,))


def nd_cut(a, b) -> BRepAlgoAPI_Cut:
    """`BRepAlgoAPI_Cut(a, b)`, leaving `a` and `b` as they were."""
    return non_destructive(BRepAlgoAPI_Cut(), (a,), (b,))


def nd_fuse(a, b) -> BRepAlgoAPI_Fuse:
    """`BRepAlgoAPI_Fuse(a, b)`, leaving `a` and `b` as they were."""
    return non_destructive(BRepAlgoAPI_Fuse(), (a,), (b,))
