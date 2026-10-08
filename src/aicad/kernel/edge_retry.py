"""Naming the edges a fillet or chamfer fails on (L1 spec §5). OCCT says which contour of a fillet failed (and its
`StripeStatus` can segfault, OCCT-002) and nothing at all for a chamfer (OCCT-041), so on a failure, and only then,
aicad retries: edge by edge, to name each edge that fails alone; then the edges that work alone, together, halving
a set that fails until each piece works (those fail only together, and are reported so: OCCT-041, an edge can
fail alone and work among its neighbours); then it bisects the size on a 0.01mm grid, at most 8 tries, for the
largest that works on every edge. Every build counts toward `MAX_OPS`, the bisection's tries kept back from the
edges; past it, the report says so and gives what it found. The builds are the op's own (`ops.chamfer(...,
trial=True)`), so a crash in one is in the frames the fuzz harness knows (`tests/kernel/fuzz_isolation.py`
`KNOWN_SITES`)."""
import math
from collections.abc import Callable
from dataclasses import dataclass, field

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap

from aicad.diagnostics import coord_text, point_text
from aicad.kernel.explain import face_name
from aicad.kernel.faces import FaceKey
from aicad.kernel.history import shapes_of
from aicad.refs.tags import most_specific

MAX_OPS = 64  # builds per failure (spec §5)
MAX_TRIES = 8  # bisection steps for the size (spec §5)
GRID = 0.01  # mm: the sizes the bisection tries
_SHOWN = 6  # failing edges named in full, then "and N more"
_LEAVE_OUT = 4  # face pairs offered to leave out


@dataclass(frozen=True)
class EdgeInfo:
    """One edge: its midpoint (by parameter, in the part's own frame), its length and the two faces it joins."""

    mid: tuple[float, float, float]
    length: float
    faces: tuple[str, str]

    def text(self) -> str:
        return f"{point_text(self.mid)}, {coord_text(self.length)}mm long, between {self.faces[0]} and {self.faces[1]}"


@dataclass
class EdgeReport:
    """What the retries found (see the module docstring)."""

    total: int
    failing: list = field(default_factory=list)  # EdgeInfo: each fails alone
    together: list = field(default_factory=list)  # lists of EdgeInfo: each list fails only together
    untried: int = 0  # edges the cap left untried
    works: float | None = None  # the largest size tried that works on every edge
    smallest_failed: float | None = None  # the smallest size tried that did not
    leave_out: list = field(default_factory=list)  # (a, b): face pairs whose every edge works
    ops: int = 0
    capped: bool = False

    def text(self, head: str, cause: str | None) -> str:
        n = self.total
        k = len(self.failing) + sum(len(group) for group in self.together)
        named = "; ".join(e.text() for e in self.failing[:_SHOWN])
        if len(self.failing) > _SHOWN:
            named += f"; and {len(self.failing) - _SHOWN} more"
        edges = f"edge{'' if n == 1 else 's'}"
        on = f"on {k} of {n} {edges}" if k else f"on {n} {edges}"  # nothing found before the cap
        parts = [f"{head} {on}" + (f": {named}" if named else "")]
        for group in self.together:
            parts.append(f"these {len(group)} fail only together: " + "; ".join(e.text() for e in group[:_SHOWN]))
        if cause:
            parts.append(cause)
        if self.works is not None:
            parts.append(f"{coord_text(self.works)}mm works on all {n}")
        elif self.smallest_failed is not None:
            parts.append(f"no size down to {coord_text(self.smallest_failed)}mm works on all {n}")
        if self.leave_out:
            parts.append("or leave them out: " + ", ".join(f"edges_between=({a}, {b})" for a, b in self.leave_out))
        text = "; ".join(parts)
        if self.capped:
            untried = f": {self.untried} edges not tried" if self.untried else ""
            text += f" (stopped at {MAX_OPS} operations{untried})"
        return text


def named_tags(feature) -> tuple:
    """The face tags a fillet or chamfer `feature` picks its edges by (`edges_of`, `edges_between`): the name a
    face carrying several tags goes by in its report (the rim of a body whose bosses' tops merged into its top is
    the body's top, as the feature named it). Empty for a feature that is not one (a kernel test's string)."""
    refs = [getattr(feature, "edges_of", None), *(getattr(feature, "edges_between", None) or ())]
    tags = []
    for ref in refs:
        try:
            tags.append(ref.tag)
        except Exception:  # no ref, or one with no plain tag (a selector)
            continue
    return tuple(tags)


def _face_name(table, face, named: tuple) -> str:
    tags = table.faces.get(FaceKey(face), ())
    chosen = most_specific([t for t in tags if any(q.matches(t) for q in named)])
    return str(chosen) if chosen is not None else face_name(table, face) or "(untagged)"


def _info(edge, table, ancestors, named: tuple) -> EdgeInfo:
    curve = BRepAdaptor_Curve(edge)
    p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(edge, props)
    faces = [_face_name(table, f, named) for f in shapes_of(ancestors.FindFromKey(edge))][:2]
    while len(faces) < 2:
        faces.append("(untagged)")
    return EdgeInfo((p.X(), p.Y(), p.Z()), props.Mass(), (faces[0], faces[1]))


def edge_report(target, edges: list, size: float, works: Callable[[list, float], bool],
                named: tuple = ()) -> EdgeReport:
    """Retry a failed fillet or chamfer of `size` on `edges` of `target` (a `TaggedShape`), each build one call of
    `works(edges, size) -> bool`; a face is named by its tag among `named` (`named_tags`) when it has one. See the
    module docstring."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    infos = [_info(e, target.table, ancestors, named) for e in edges]
    report = EdgeReport(total=len(edges))
    reserve = min(MAX_TRIES, MAX_OPS // 2)  # builds kept back for the size

    def trial(indices: list[int], s: float, keep: int = 0) -> bool | None:
        if report.ops >= MAX_OPS - keep:
            report.capped = True
            return None
        report.ops += 1
        return works([edges[i] for i in indices], s)

    bad: list[int] = []
    alone: list[int] = []  # each works alone
    together: list[list[int]] = []
    untried: list[int] = []

    def search(group: list[int], known_to_fail: bool) -> None:
        if not known_to_fail:
            ok = trial(group, size, reserve)
            if ok is None:
                untried.extend(group)
                return
            if ok:
                return
        if len(group) == 1:
            bad.append(group[0])
            return
        before = len(bad) + len(together) + len(untried)
        half = len(group) // 2
        search(group[:half], False)
        search(group[half:], False)
        if len(bad) + len(together) + len(untried) == before:  # each half works: they fail only together
            together.append(group)

    for i in range(len(edges)):
        ok = trial([i], size, reserve)
        if ok is None:
            untried.append(i)
        else:
            (alone if ok else bad).append(i)
    if not untried:
        if not bad:
            search(alone, True)  # every edge works alone, yet not all of them
        elif alone:
            search(alone, False)
    lo, hi = 0.0, size
    for _ in range(MAX_TRIES):
        mid = round(math.floor((lo + hi) / 2 / GRID + 1e-9) * GRID, 6)
        if mid <= lo + 1e-9:
            break
        ok = trial(list(range(len(edges))), mid)
        if ok is None:
            break
        if ok:
            lo, report.works = mid, mid
        else:
            hi = mid
    report.smallest_failed = hi if hi < size else None
    bad.sort()
    report.failing = [infos[i] for i in bad]
    report.together = [[infos[i] for i in group] for group in together]
    report.untried = len(untried)
    unsure = set(bad) | {i for group in together for i in group} | set(untried)
    if unsure and len(unsure) < len(edges):
        pairs: dict = {}
        for i, info in enumerate(infos):
            pairs.setdefault(tuple(sorted(info.faces)), []).append(i)
        report.leave_out = [pair for pair, members in pairs.items()
                            if not unsure & set(members) and "(untagged)" not in pair][:_LEAVE_OUT]
    return report
